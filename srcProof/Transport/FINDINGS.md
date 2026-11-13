# Transport findings

## Repair status (2026-10-26)

- Bug 1 **fixed** (`Reach.cpp`): the walk runs to a fixed point over whole
  bindings; the reproducer (`repro/reach1.sv`) reports both siblings.
- Bug 2 **fixed** (`Reach.cpp`): each signal keeps every boundary name of its
  alias class; `repro/reach2.sv` lists `a` and `b`.
- Bug 3 **fixed** (`ConnectionMap.cpp`): a same-width signedness cast on an
  output port is inverted into `port <- (T_port) net`; `repro/cast.sv` now binds
  `top.u.s` and lands `p_y` at `top.u`.
- Bug 4 **fixed** (`PropertyTransport.cpp`): arrivals are pruned only by an
  earlier one with no more stages; `repro/seq.sv` now reports 1 stage via
  `s -> a1 -> a2 -> n`.

Two further bugs were found while repairing Check bug 1:

- **B5. A transported property over an internal vector with a non-zero or
  ascending range names the wrong bit** — `src/lowering/GeneratedSpecs.cpp`
  (`bare`). The printer numbers selects from bit 0 (right for product ports,
  which are declared `[W-1:0]`), but an internal object is read as
  `u_dut.<name>` with its DECLARED range. `u_dut.wint[2]` over `wire [8:1]` was
  printed `u_dut.wint[2 - 1]`: the top property PROVED, the transported copy
  REFUTED (checked with the vendored ebmc). For a transported assume this is
  unsound. **Fixed**: such a select is printed in the shift form,
  `(1'(8'(u_dut.wint) >> 2 - 1))`, which is zero-based for any range.
- **B6. The vendored printer dropped brackets on a right operand of equal
  precedence** — `third_party/hw-cbmc/src/verilog/expr2verilog.cpp`
  (`convert_binary`). `7 - (1 - 1)`, which `lower()` builds for every bit
  select on an ascending `[lo:hi]` vector, printed `7 - 1 - 1` (= 5). This hit
  product PORTS too, not only internal reads. **Fixed** as local patch `0033`
  (recorded in `third_party/hw-cbmc/PROVENANCE.md`).

Known answers: `repro/internal-offset/` (3 true properties, all verified),
`repro/ascending-range/` (4 true, all verified; `q_msb` was refuted before B6
was fixed), `repro/negative-control/` (4 false, all refuted), `repro/port-ascending/`
(a `[1:8]` signal bound to a child port: `w[8]` now prints `a[7 - (8 - 1)]`,
i.e. `a[0]`, where B6 printed the out-of-range `a[7 - 8 - 1]`).

Models in this directory: `PackedBits.v`, `Aliases.v`, `ConnectionMap.v`,
`Reach.v`, `Sequential.v`, `Dedup.v`, `Landing.v`. Each compiles alone with
`coqc -R . VevalProof Transport/<file>.v` and has no `Admitted`/`Axiom`.
The `veval` runs quoted below used `build/veval` as built on 2026-10-26.

## Bug

1. **Reach can leave out an instance that is reachable, and the answer
   depends on instance names.** `Reach.cpp:86-128` makes one pass over the
   edges, sorted by depth only. An edge whose parent signal joins the
   frontier through a later edge at the same depth is never entered again.
   The header (`Reach.h:3-8`) says the result is an upper bound on what
   whole bindings and renames can reach.
   Input: `snd z_send(.p(in)); rcv a_recv(.q(z_send.p));` with `in` 8 bits
   and `p`, `q` 4 bits. `veval reach --top top` reports only `top.z_send`.
   Rename the instances so the receiver sorts last and it reports both.
   The trigger needs a whole binding that is not also a rename. Here that is
   the width-changing cast on `p` (see Hazard 1).
   Coq: `reach_misses_reachable`, `reach_order_dependent`.

2. **Reach's `from` list leaves out boundary signals that are aliases of
   each other.** `Reach.cpp:71` (`origin.emplace`) keeps one boundary name
   per alias class. `Reach.h:34-37` says a property that uses any other name
   does not travel. Input: `module top(input [3:0] a, output [3:0] b);
   assign b = a; kid u(.q(a));`. `veval reach --top top --to top.u` lists
   only `a`. But `b` is the same net, and transport carries a property over
   `b` because it looks names up by alias class.
   Coq: `reach_from_omits_alias`.

3. **An output port whose type differs from its net has no binding at
   all.** For an output port, synthesis emits `net == typecast(port)`
   (`verilog_synthesis.cpp:1414-1418`) whenever the types differ, for
   example signed against unsigned of the same width. `owner` accepts only a
   bare symbol (`ConnectionMap.cpp:267`), so `record` drops the equality on
   both sides (`ConnectionMap.cpp:303-304`). This contradicts
   `ConnectionMap.h:20-21`, which says every binding falls into one of the
   four kinds. Input: child `output logic signed [7:0] s`, parent
   `output logic [7:0] y`, `child u(.s(y))`, and a property `y != 8'h5`.
   `veval sigma` shows no binding for `top.u.s`, and `veval transport` says
   "does not reach this instance". The same property over an unsigned output
   `x` lands. This loses transports; it does not make any unsound.
   Coq: `output_cast_binding_dropped` (contrast with
   `output_plain_binding_recorded`).

4. **The sequential search does not report the fewest clocked stages.**
   `PropertyTransport.h:772-774` and the comment at
   `PropertyTransport.cpp:1036-1039` both promise the fewest. The search is
   breadth-first by hops and marks `(name, afterClock)` as visited on the
   first arrival (`PropertyTransport.cpp:2182`). A later arrival with fewer
   stages is therefore dropped before the comparison at `:2190`. The count
   reported is the count along the path with the fewest hops, and `route`
   and `lastRegister` come from the same path. `lastRegister` decides
   CROSS-CLOCK, so the domain verdict can come from the wrong register.
   Input (checked):
   `always_ff r <= s; assign a1 = s + 1; assign a2 = a1 ^ c;
   always_ff n <= sel ? r : a2; kid u(.d(n)); assert s != 0`.
   `veval transport` prints "after 2 clocked stage(s), via
   top.s -> top.r -> top.n_aux0 -> top.n". There is also a 4-hop path
   `s -> a1 -> a2 -> n_aux0 -> n`, inside the bound, that crosses only one
   clock edge.
   Coq: `sequential_not_fewest_stages`.

## Hazard

1. **`Whole` does not mean the same bits.** `classify`
   (`ConnectionMap.cpp:99`) looks through every typecast, including ones
   that change the width. So `.p(wide)`, with a 4-bit `p` and an 8-bit
   `wide`, is `whole`; `veval sigma` prints
   `cast(top.wide, unsignedbv[4]) [whole]`. `invert` then substitutes
   `typecast(u.p, 8 bits)` for `wide` (`PropertyTransport.cpp:1515-1522`,
   whose comment says "Same bits"). This is only safe because the round
   trip refuses it: `dropWidthPreservingCasts` (`:1756`) keeps casts that
   change the width, and `Landing.cpp:52` refuses rows that fail the round
   trip. Reach does not run a round trip (Bug 1). The row still counts as
   `full`.
   Coq: `classify_whole_changes_width`.
2. **`Partial` does not mean a fixed set of bits.** A select with a
   variable index, such as `.r(bus[i])`, is `partial` (`classify`, lines
   103-110). Only the `!index.has_value()` check in `fixedMemberLayout`
   (`PropertyTransport.cpp:469`) keeps it from being rewritten.
   Coq: `classify_dynamic_select_partial`.
3. **A child's own assignments are recorded as its input bindings.** Any
   `child.w == expr` equality becomes an `in` binding of the child
   (`ConnectionMap.cpp:303`), even when `w` is not a port. For example,
   `assign k = 1'b0` inside the child shows up as
   `in top.u.k <- cast(0, B) [constant]`.
   Transport is unaffected because `parentSymbols` drops names below the
   instance (`ConnectionMap.cpp:89`). `ModuleSpec.cpp:1319` re-checks
   `is_input`, but `GraphExport.cpp:122-125` does not. So internal constant
   equalities go into `fixed_bindings`, which `qualify/Product.cpp:262`
   uses as a whitelist. `ports_bound` and `bits_bound`
   (`GraphExport.cpp:130-131`) also count internal wires as ports.
   Coq: `internal_assign_recorded_as_input`.
4. **Ties in the dedup are broken by input order.** `transportAll`'s dedup
   keys on property *name* plus instance. If two surviving rows have the
   same key and the same route depth, the first one wins
   (`PropertyTransport.cpp:2573-2600`). Within one monitor that cannot
   happen: `visited` (`:2464`, `:2482`, `:2511`) lets an instance arrive at
   most once. But nothing requires the monitor names to be distinct.
   Coq: `dedup_tie_order_dependent`.
   Not machine-checked: the same `visited` rule means a `partial` arrival
   from a shallower route stops the edge from ever being tried from its
   parent. So the "two routes disagree" warning (`:2591-2597`) can only
   ever compare blocked rows with arrivals, or rows of different monitors
   that share a name.

## Optimization

1. **Rule 9 shape in `transportAll`.** `PropertyTransport.cpp:2466-2482`
   loops over *all* edges for every frontier pop and filters them by
   prefix. That makes the scan O(arrivals x edges) per monitor. The edges
   come out of `connectionMap` in sorted-name order, so the descendants of
   `here.instance` form one contiguous run. `lower_bound` on
   `here.instance + '.'` would replace the scan.
2. **The comparison in `sequentialReach` is dead code.**
   `stages < seen->second` (`PropertyTransport.cpp:2190`) can never be
   reached with `seen` present: each name is recorded once, by its first
   arrival. Coq: `step_lookup_always_fresh`, `search_states_inv`.
   Delete the comparison. Alternatively, fix Bug 4 by ordering the search
   on (stages, hops) over states (name, afterClock, hops ≤ bound); that is
   the point where the comparison would start to matter.
3. **One pass in Reach is enough whenever every whole binding is also a
   rename.** In that case the frontier never grows past the boundary
   classes. Coq: `reach_exact_when_whole_is_alias`. Two fixes for Bug 1
   follow: compute reach as "edges with a whole binding whose parent class
   is a boundary class", or iterate to a fixpoint only over the bindings
   that are not renames.

## Proved

- `packedSlices_readback`: reading the MSB-first slices back, least
  significant bit first, gives exactly the input. Nothing is lost,
  duplicated or reordered.
- `packedSlices_maximal`: no two neighbouring slices could be merged, and
  no slice is empty.
- `packedSlices_minimal`: every decomposition of the input into non-empty
  slices has at least as many slices as `packedSlices` produces.
- `compress_preserves`: path compression in `find` changes no name's
  representative.
- `aliases_same_rep_iff_connected`: two names get the same representative
  exactly when the symbol=symbol equalities connect them.
- `aliases_rep_is_least`: the representative is the smallest name in its
  class.
- `aliases_idempotent`: `canonical(canonical x) = canonical x`.
- `aliases_order_independent`: the map depends only on which equalities
  exist, not on their order or repetition. Chains and self-loops are
  handled, as in `aliases_example`.
- `aliases_keys_are_nontrivial`: a name is a key of the map exactly when it
  is connected to some other name, so `aliasClasses` sees whole classes.
- `tileCheck_sound`: when `as_symbol` accepts an aggregate of slices, the
  slices are bits 0..w-1 of one signal, in order. `tileCheck_swapped`
  shows the swapped-halves case is refused. hw-cbmc lays out a packed
  struct with its first field most significant (`verilog_lowering.cpp:132`,
  `:219`), so the most-significant-first check is also right for
  `ID_struct`.
- `classify_whole_shape`: a whole binding is always a chain of casts over
  one symbol.
- `only_whole_partial_transport`: only whole and partial bindings put
  anything into the substitution maps.
- `reach_sound`: every instance Reach reports really is reachable, for any
  edge order.
- `reach_exact_when_whole_is_alias`: when every whole binding is also a
  rename, Reach reports exactly the reachable set, for any edge order.
- `dedup_one_row_per_key`, `dedup_every_key_kept`: after the dedup there is
  exactly one row per (property, instance).
- `dedup_shallowest`: the kept row is an arrival whenever any route
  arrived, and it has the least route depth among the surviving rows.
- `dedup_order_independent`: the kept row does not depend on input order
  when no two surviving rows tie on depth.
- `refusal_total`: the `logic_error` at `Landing.cpp:78` is unreachable.
- `obligation_admitted`: an admitted obligation is placed, full,
  certified, passes the round trip, is not an initial-state contract and
  is not assumed.
- `assumption_admitted`: an admitted assumption is placed, not blocked,
  certified, passes the round trip, is not an initial-state contract and
  is assumed. Partial rows are admitted here by design; see
  `partial_assumption_admitted`.
- `sequential_bound_four`: on a chain of clocked stages, nothing more than
  4 hops away is recorded.

## Modelled loosely

- Names are `nat`, and string order is the order on `nat`.
- `canonical` is an input to Reach. `Aliases.v` models where it comes from.
- The widths in `as_symbol` and `same_width` are not modelled. Only the
  tiling arithmetic is.
- `std::sort` in Reach is not stable. The model takes whatever order the
  loop visits and quantifies over orders sorted by depth.
- The dedup models the key, route depth, blocked flag and an opaque
  verdict. `placeSinglePath` is not modelled.
- `sequentialReach` does not model `byClass`, which only carries the
  recorded counts forward.
