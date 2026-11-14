# Differential findings: property rewriting and printing (transport)

## Repair status (2026-10-27)

Gaps (2026-10-27): the SBY encoder now accepts the printer's own `$signed`/`$unsigned`; `veval check` with no Tier-1 product reports the sources `not-generated` instead of failing.

Every reproducer below was replayed with `run.sh` after the repair.

- 1 **fixed** (`ModuleSpec.cpp` `bare`): the zero-based size cast now also applies when
  the select sits on an element or field of an internal object. check: `n_asc`
  refuted-below, `t_*` verified; product agrees with the oracle.
- 2 **fixed**: product ports are declared with their full bit width (`totalBits`), and a
  sentence that reads an array- or struct-typed port is kept out of Tier-1 (a flat port
  cannot be indexed by element), with the reason in its Tier-2 note. check: unknown,
  no longer verified.
- 3 **fixed** (hw-cbmc patch 0034, `convert_if`): each operand bracketed by its own
  precedence. check: `n_if` refuted, `t_if` verified.
- 4 **fixed**: the product restates the instance's parameters (`kid #(.W(8)) u_dut`).
  Localparams are excluded (patch 0034 marks them), so they are never overridden.
- 5 **fixed** (`SbyEncoding.cpp`): a property using `$past` is checked from cycle 0.
- 6 **fixed** (same as 1): products agree with the oracle; check still refuses the
  targets (observation binding), as before.
- 7 **fixed** (`TypedPrint.cpp`): a variable index into an unpacked array declared
  descending or with an offset is printed against the declared range. Products agree
  with the oracle.
- 8 **fixed** (`ModuleSpec.cpp` `designContracts`, `qualify/Product.cpp`): tie-offs are
  folded to the port width and printed as a sized literal (`t4 == 4'b1101`);
  qualification evaluates width-changing constant casts and reads sigma's
  `cast(N, unsignedbv[W])`. check: `t_y` verified, `n_y` refuted-below.
- 9 **refused** (same as Sva S7): a property sampled on another edge or a clock that
  drives no flop is refused before transport, so no product restates it.
- 10 **fixed** (patch 0034): `>>>` in an unsigned context is a logical shift.
- 11, 12 **refused** (patch 0034): a part select of a packed array, and an index into a
  packed array whose outer range has an offset or ascends, are elaboration errors instead
  of a wrong model.
- 13 **refused** (patch 0034, `verilog_synthesis.cpp`): a variable written both by a
  continuous assignment and a procedural block is an elaboration error. Plain vectors
  were mis-modelled the same way (checked: a true property refuted).
- Printing gaps: Boolean `xor`/`xnor` and `$countones` now print as SystemVerilog
  (patch 0034). The `$unsigned(...)` refusal in the SBY encoder and `check` failing when
  no module receives a Tier-1 entry remain (no wrong verdict).
- Hazard 5 (dropped implicit casts): the one new call site that fed an assumption
  (`Environment.cpp` `localText`, the reset predicate) now prints through
  `prepareTypedPrint`; the remaining sites print values whose types already agree.


Date: 2026-10-27. Binary: build/veval as rebuilt 2026-10-27 08:45 (copied
aside before use, so a concurrent rebuild could not change it mid-run).

METHOD

Each case is a small design: a boundary module with the properties and one
child `u_dut` (the shape `veval check` accepts), or two to three levels for
`veval transport`/`evaluate`. Shapes are copied from real RTL (the source file
is named in each header); the reproducers are reduced from them. Every case is
decided four ways:

  check     veval check X.sby --reuse off: the verdict veval publishes
            (product printed, re-read by Yosys, proved by SBY)
  evaluate  veval evaluate --engine k-induction: veval's own reading of the
            design and property (hw-cbmc front end, irep, no printing)
  product   veval transport --out, then the vendored ebmc on each product:
            what the printed product text says
  oracle    yosys-slang + SBY on the whole design, properties as immediate
            assertions: the truth, independent of hw-cbmc

A Bug is a wrong answer against the oracle: `verified`/`proved` where the
whole design refutes, a printed product that proves a property the design
refutes (or refutes one that holds), or an assumption stronger than the
design. run.sh replays every reproducer under repro/ (all four runs; the
expected answers are in each README).

Tags: [check] = `veval check` publishes `verified` for a false property;
[product] = the `veval transport` product text is wrong, check refuses the
target; [front end] = veval's own reading of the design (evaluate, prove,
EBMC) is wrong.

BUG
---

1. [check] Select on an element of an internal unpacked array whose element
   vector has an offset or ascending range names the wrong bit. Sibling of
   Transport B5. src/lowering/GeneratedSpecs.cpp:209-229 (`bare`) inserts the
   zero-based size cast only when the select's source is a symbol; here it is
   `index(m, k)`, which is_verilog_select_target (expr2verilog.cpp:1141-1146)
   accepts, so the zero-based index is printed on a declared-range object:
   `u_dut.m2[1][7 - 0]` for `m2[1][0]` over `logic [0:7] m2 [0:3]`,
   `u_dut.m1[1][2 - 1]` for `m1[1][2]` over `logic [8:1] m1 [0:3]`. The check
   observation wire is declared with the element's range (`wire [0:7]`), so the
   wrong bit is read there too. n_asc (false) VERIFIED; t_off, t_asc (true)
   refuted-below. repro/array-element-range/

2. [check] Packed-array ports are declared 1 bit wide in the product.
   ModuleSpec.cpp:985-992 (declaredPorts): the width stays 1 unless the type
   is unsignedbv/signedbv, so `input logic [3:0][7:0] data_in` becomes
   `input logic data_in`; the child runs with 31 of 32 input bits tied to 0.
   Element reads are also printed in array syntax on that flat port
   (`data_in[unsigned'(2'(0))][2:1]`), which reads a bit, not an element.
   n_shift: (dq >> 8) == 0 (false) VERIFIED. Shape: `input T [N-1:0] data_in`
   of coral MultiFifo.sv. repro/packed-array-port/

3. [check] A conditional whose condition is itself a conditional is printed
   without brackets. third_party/hw-cbmc/src/verilog/expr2verilog.cpp:112-131
   (convert_if) brackets all three operands on `precedence > op0.p`: an op0 at
   the same precedence (another ?:) gets none, and ?: groups to the right, so
   `((c ? s0 : s1) ? a : b)` prints `c ? s0 : s1 ? a : b` =
   `c ? s0 : (s1 ? a : b)`. op1/op2 are also bracketed by op0's precedence,
   not their own (an op2 below ?: next to a high-precedence op0 loses its
   brackets). Sibling of B6. n_if (false) VERIFIED, t_if (true)
   refuted-below. repro/nested-conditional/

4. [check] The product drops the instance's parameter overrides.
   ModuleSpec.cpp:1737 writes `<module> u_dut(` only; the child is elaborated
   with its defaults (Agent.md rule 6, inside the product). The edge carries
   edge.parameters and `evaluate` uses them (src/evaluate/Evaluation.cpp:
   410-445, frontend::harness + elaborationMismatch); the product writer, and
   so `check`, does not. register_slice_wo_hs #(.DATA_WIDTH(8)) with default
   4: n_w: q < 16 (false) VERIFIED. Shape: fp_cp_mult.sv:56-95.
   repro/parameter-override/. Netlist runs are probably unaffected (Yosys
   names parameterised modules apart); SV-source `check` runs are.

5. [check] A property that uses $past is not checked in the first cycle.
   src/verification/SbyHarness.cpp:207: `result.guard = usedPast ?
   "veval_started" : "1'b1"`. A concurrent assertion is evaluated at every
   tick, the first included. n_c0: q == 0 || $past(d) != $past(d) with an
   unreset q (false in cycle 0) VERIFIED; the same property without $past is
   refuted. repro/first-cycle-past/

6. [product] Struct field with an offset range read through u_dut. Same
   mechanism as 1 (the source is a member): `u_dut.q.bits[2 - 1]`,
   `u_dut.q.bits[7:5]` for bits[8:6], `u_dut.q.op[3 - 1]`. Product: n_fb
   (false) PROVED, t_fb, t_fs, t_fo (true) REFUTED; check refuses these
   targets ("hierarchical name needs observation binding"). Shape: coral
   RvvFrontEnd.sv `inst_q[i].bits[7:5]`. repro/struct-field-range/

7. [product] Variable index into an internal unpacked array declared
   descending or with an offset. src/util/verilog/ExpressionPrinter.cpp:15-36
   (staticArrayElement) re-forms the declared index for constant indices
   only; a variable index is printed in its lowered zero-based form:
   `u_dut.md[2'b00 + 2'b00 - 2'b01 - i]` for md[i] over md[3:0] (declared
   3 - i), `u_dut.mo[3'b100 + 3'(i) - 3'b100]` for mo[4 + i] over mo[4:7]
   (out of range). Product: n_md (false) PROVED, t_md, t_mo REFUTED. check
   refuses the targets. repro/array-dynamic-index/

8. [product, assumption] A constant tie-off wider than its port, or a signed
   literal into a wider port, becomes an unsatisfiable assumption.
   ModuleSpec.cpp:1004-1012 (designContracts) prints the tie with plain
   expr2verilog, whose convert_typecast (expr2verilog.cpp:878-891, "just
   ignore them for now") drops the cast: `.t4(16'hABCD)` into a 4-bit port
   prints `sigma_tie_2: assume ... t4 == 16'hABCD`; `.q(4'sb1111)` into an
   8-bit port prints `q == 4'sb1111` (15; the port holds 255). Both are
   unsatisfiable, so every assertion of the product is vacuously proved (n_y
   PROVED by EBMC on the product). prove/Environment.cpp:437 skips exactly
   this type mismatch for its own premises; the product writer does not.
   `check` is saved by smtbmc --presat ("Assumptions are unsatisfiable!"):
   all the module's properties come back unknown. repro/tieoff-truncation/

9. [product] The property's clocking event is replaced. ModuleSpec.cpp:
   1590-1592, 1777, 1969: every printed property and tie is
   `@(posedge <first input whose name starts with clk>)`. `@(posedge ca)`
   (ca drives clk_a), `@(negedge ca)` and `@(posedge d[0])` all print as
   `@(posedge clk_b)`. EBMC and SBY without multiclock ignore which clock a
   flop uses, so no verdict here changes; under real clock semantics it is a
   different property. repro/clock-event/

10. [front end] `>>>` on a signed operand in an unsigned context stays
    arithmetic. third_party/hw-cbmc/src/verilog/verilog_typecheck_expr.cpp:
    581-589 (downwards_type_propagation) converts the operand to unsigned but
    keeps ID_ashr; CBMC's ashr fills with the MSB. By 1800-2017 11.8.1 the
    shift is logical there. veval evaluate/prove (and EBMC): n_ashr (false)
    PROVED, t_ashr (true) refuted. check answers right because Yosys re-reads
    the printed `unsigned'(s) >>> 3`, so check and prove disagree on the same
    property. repro/ashr-unsigned-context/

11. [front end] Part select on the outer dimension of a packed array selects
    bits, not elements. verilog_typecheck_expr.cpp:4019-4053 and
    verilog_expr.cpp:174-252 (lower) treat dq[2:1] of logic [3:0][7:0] dq as
    bits 2..1 (2 bits) instead of elements 2..1 (16 bits), in properties and
    in design logic alike ({data_in[2:0], data_in[3]} is mis-modelled the same
    way). evaluate: n_rng (false) PROVED; the transported copy carries the bit
    meaning into the product (`2'(32'({...}) >> 1)`), and check says
    `verified` (here helped by bug 2). repro/packed-range-select/

12. [front end] Index into a packed array with an offset outer dimension
    ignores the offset. logic [2:1][3:0] pko: pko[1] is read as the element at
    zero-based 1 (declared 2). EBMC/evaluate: n_lo (false) PROVED, t_lo, t_hi
    (true) refuted. Same family as 11. repro/packed-outer-offset/

13. [front end, completeness] An always_comb write to one element of a packed
    array that is also continuously assigned is dropped. `ebmc --show-trans`
    shows `stage_aux1 == (stage WITH 1:=stage[0])` and nothing driving stage,
    so stage[1] is free; evaluate refutes a true property (monolithic and
    transported). This is exactly coral barrel_shifter.sv (`assign stage[0] =
    din;` + generate `always_comb stage[j+1] = ...`): four true properties over
    it were refuted by EBMC and proved by yosys-slang. Not unsound for
    assertions (a free signal only adds behaviour); it silently changes the
    model, and an assumption over such a signal would be weakened.
    repro/packed-mixed-drivers/

Smaller printing gaps (no wrong verdict; a target or a whole product is lost):

- ID_xor/ID_xnor/ID_nand/ID_nor print as functions (expr2verilog.cpp:
  2482-2492): `a[0] ^ a[1]` on one-bit operands prints `xor(a[0], a[1])`, and
  $countones prints `popcount(...)`. A `veval transport` product containing
  one does not parse at all ("syntax error, unexpected xor"), so it claims
  nothing for any property in the file; check marks the one target
  unsupported.
- The SBY encoder rejects the printer's own `$unsigned(...)` (emitted for a
  bit select of a signed value, expr2verilog.cpp:1309) as an undeclared name
  (SbyEncoding.cpp `declared`): `t_sn: (sn < 0) == sn[3]` is unsupported.
- `veval check` resolves helpers through /proc/self/exe; when build/veval is
  replaced during a run (another agent rebuilding) the run dies with "cannot
  make canonical path ... /proc/self/exe". Seen twice.
- `veval check` stops with "failed" when no module received a Tier-1 entry
  ("no *_spec.sv under .../products") instead of reporting the sources as
  not-generated.

HAZARD
------

1. Hazard 1 (width-changing `whole`) stays a hazard. `.p(wide)` /
   `.n(narrow)` with assumptions `wide >= 16`, `narrow != 0` and assertions
   over both: every row is labelled [full, assume] but the round trip refuses
   it (`cast(top.u_dut.p, unsignedbv[8]) >= 16` would be an unsatisfiable
   child assumption if anything admitted it without the round trip). Output
   ports into wider/narrower nets: not transported.
2. Hazard 2 (dynamic select `partial`) stays a hazard. `.s(w[i])`,
   `.r(w[i*2 +: 4])`: partial/computed, nothing transported.
3. Hazard 3 (child assignments as input bindings) could not be made unsound:
   every such equality (`in top.u_dut.y <- top.u_dut.r`, constant internal
   assigns) is a fact of the child module itself, so assuming it in the
   product (via fixed_bindings) adds nothing false. It does decide alias
   choices (`top.y -> top.u_dut.d` through the child's `assign y = d`), which
   is sound for the same reason.
4. Hazard 4 (dedup ties) not exercised: SV forbids duplicate labels in one
   scope, and names are instance-qualified.
5. The printer drops every implicit typecast (convert_typecast). Every call
   site that skips frontend::prepareTypedPrint prints casts as their operand.
   Bug 8 is one; prove/Environment.cpp:309 (localText), :443, :490 and
   prove/MonitorProof.cpp:131 are others. Environment guards the tie-off case
   by type; localText feeds `premise:` lines that the SBY encoder compiles
   into `assume`s when they match its `x op value (the design's own
   tie-off|... clamp)` grammar, so a dropped cast there would become an
   assumption.
6. The vendored front end has no instance arrays (`kid u[1:0]`) and no
   hierarchical references into generate blocks (`u_dut.g[1].gw`): refused at
   elaboration, not mis-modelled.

CHECKED-OK (agreed with the oracle)
-----------------------------------

t_*/n_* labels were confirmed by yosys-slang and, unless noted, EBMC on the
whole design; veval answered verified/refuted-below consistently, or did not
transport.

- Internal vectors read through u_dut with [8:1]/[0:7] ranges: bit, part
  select, +:/-:, inside $past, $rose, $fell, $stable, $changed, |=>,
  `##1 ... |=>`, disable iff; two levels down (u_dut.u_leaf.lw[2], lw[4:2],
  signed `ls < 0`, `ls >>> 7`).
- Unpacked internal arrays with descending [3:0] and offset [5:2] index,
  constant index.
- Child output ports onto part selects of a wider descending parent net (bit,
  part, indexed selects); onto offset/ascending parent nets: not transported.
- Concatenated input connections, coral rvv_backend_alu_unit_shift.sv shape
  `{src2, 4'b0}`, `{1'b0, sa}`; permuted/duplicated/interleaved
  `{a[1:0], a[3:2]}`, `{b[0], b}`, `{c[3:2], 2'b01, c[1:0], 2'b10}`: every
  bit mapped to the right port bit.
- Port expressions `.p(a + 1)`, `.q({2{b[1:0]}})`, `.r(w[i*2 +: 4])`:
  computed, not transported. Tie-offs `8'h5A`, `'1`, `1'b1` print right.
- Signedness: signed outputs into signed and same-width unsigned nets (the
  fixed Bug 3 shape), signed ports fed from unsigned nets and vice versa; <,
  >=, self-determined >>>, mixed signed/unsigned arithmetic and sign extension
  through 5'sd0, -x, x * 1 (fp_ieee_partition.sv shapes). The printed
  signed'(...)/unsigned'(...)/W'(...) casts were read identically by Yosys
  and EBMC.
- Printer precedence: a - (b - a), a << (s + 1), a == (b == b), -(a - b),
  (s ** 2) ** 1, a & (b | a), a ^ (b ^ a), /, %, relational chains,
  reductions, (c ? a : b) + 1, inside {[3:5]}, a == -1, 2 ** s, -(a ** 2),
  {a, 4'b0} >> 4. Only the nested-condition ?: (bug 3) was wrong.
- Three levels with generate-for and named instances, ##1, $past(x[3:0]),
  |=> printed as `!a or always [1:1] ...` (products decided by EBMC).
- Sequential reach: a boundary assumption reaching the child only through a
  register is blocked (no $past rewriting), so no stronger first-cycle
  assumption lands. Partial assumptions (`a != 0 || b != 0` with b not
  reaching) are not landed.
- Apart from the first cycle (bug 5), |=>, `##1 ... |=>` and $past(d, 2) are
  encoded right by SbyEncoding.

NOT COVERED
-----------

- inout ports and aliasing through them; interfaces/modports; packages and
  top-level typedefs (the check source bridge accepts module declarations
  only, so struct/enum PORTS were not reachable).
- The native SVA compiler path in check (veval_sva_* monitors) beyond the
  shapes above; [*n], s_eventually, within, liveness.
- Multi-clock semantics with a multiclock engine (bug 9 is shown on text).
- Dedup ties and placement=split.
- Full benchmark designs (Agent.md rule 2).

Sweep cases c01-c33 lived in the session scratchpad (agentB/); the
reproducers are reduced from them.

