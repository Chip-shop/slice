# Check (`veval check`) — findings

## Repair status (2026-10-26)

- Bug 1 **fixed** (`src/workflow/ProvenAssumptions.cpp`): a binding onto an internal object
  read as `u_dut.<name>` is refused unless its declared range is zero-based
  descending (`binding-range-not-zero-based`). The reproducer now gives
  `p_z_low refuted` with reuse on (`reuse: refused=1`). The same wrong bit also
  sat in the transported property itself; see `../Transport/FINDINGS.md` B5.
- Bug 2 **fixed** (`src/workflow/ProvenAssumptions.cpp`): `true`/`false` are renamed when
  the edge has a port of that name and kept as literals otherwise. The
  reproducer now gives `p_y_needs_true refuted`.

Models: `Report.v`, `Guarantee.v`, `Workflow.v`, `Reuse.v`, `Journal.v` (compile one by
one with `coqc -R . VevalProof Check/<file>.v`; no theorem depends on an axiom).

Modelled loosely: the guarantee rename is modelled on tokens, not characters; the
wrapper's range normalisation is taken from generated product files, not derived from
transport code; the reuse BFS uses fuel (only finished answers are covered); hashes are
treated as injective; `mergeReplayState` is copied from `ReplayRules.cpp:62`
(see `../Qualify/ReplayRules.v`).

Hazards (2026-10-27): H4 **fixed** (`Workflow.cpp`: the qualification cache key carries each Result's sha256). H6 **fixed** (`Guarantee.cpp`: digits after a based literal's base, spaces allowed, stay part of the literal). H8: a negative saved `active_s` is clamped at 0; the zero charge with no deadline only affects the timing report, already marked incomplete. H9 holds by construction (attempt ids are microsecond-ordered). H1, H2, H3, H5, H7: unreachable or safe (`../Prove/FINDINGS.md` hazard table).

## Bugs

Both are soundness bugs: with `--reuse on` (the default) `veval check` reports `verified`
for a false property; the same design with `--reuse off` gives `refuted`. Both were
confirmed end to end with `build/veval`; the inputs are in `repro/`.

1. **A lifted guarantee is renamed onto the wrong bit** — `src/workflow/ProvenAssumptions.cpp:97`,
   `:107`, `:160`. The type check ignores a vector's range offset and direction, so
   `[7:0]` and `[8:1]` count as the same type. When the parent side is an internal wire
   the child port is renamed to `u_dut.<wire>`, which keeps the wire's declared range,
   while the child sentence indexes the wrapper's normalised `[W-1:0]` port.
   Input (`repro/wrong-bit/`): `leaf(input [7:0] a, output [7:0] y)` with
   `y = {a[7:2], 1'b0, a[0]}`, instantiated in `chain` on `wire [8:1] wint`, `z = wint[1]`.
   The top asserts `q_bit_low: u_dut.wint[2]==0` (true) and `p_z_low: z==0` (false:
   `z = x[0]`). The guarantee `y[2 - 1]==0` becomes `u_dut.wint[2 - 1]==0` — a different
   bit — and `p_z_low` is reported verified.
   Coq: `internal_wire_wrong_bit`, `offset_binding_usable`.
   Fix: compare ranges (offset and direction), or rewrite indices through the binding.
2. **A port named `true`/`false` is not renamed** — `src/workflow/ProvenAssumptions.cpp:25-29`,
   `:150`. These words are not reserved in SystemVerilog or in hw-cbmc's scanner, so a
   port can be named `true`, and the rename copies it unchanged — it then means the
   parent's own `true` signal.
   Input (`repro/true-port/`): in `leaf`, `y = a & true`; in `chain`, `.true(t2)`, and
   `chain` also has its own input `true`. The top asserts `q: y |-> t2` and
   `p: y |-> true` (false). `p` is reported verified.
   Coq: `rename_not_substitution`, `true_candidate_built`.
   Fix: rename every identifier token that names a port; treat literals by their
   lexical form only.

## Hazards

- **H1** — the report relies on qualification to refuse a counterexample found under a
  guarantee (`Report.cpp:23-27`); nothing in the report itself checks it.
- **H2** — the ledger groups by `original_entry` (`Ledger.cpp:26-30`), but
  `sourceDecided`, the report's `jobs[entry]` and `circularGuarantee` key on the Job's
  `source_entry`. Jobs of derived targets are never skipped as decided, and the
  circularity precheck misses a property's derived landings.
- **H3** — the report reads the first arm and `sourceDecided` reads any arm; they agree
  only because a check ledger has one arm.
- **H4** — the qualification cache key is the list of Result paths only
  (`Workflow.cpp:284`).
- **H5** — adopted Results are matched by Job id and target only, not by input hashes.
- **H6** — a space inside a based literal (`8'h ab`) would rename `ab`.
- **H7** — derived premises are matched by text alone (`Guarantee.cpp:199-201`).
- **H8** — after an unclean exit with no deadline and no usable checkpoint the gap is
  charged 0 s; a negative saved budget would give time back (`Journal.cpp:42,50`).
- **H9** — among non-completed receipts for one Job, the last in sorted path order wins.

## Optimizations

- **O1** — the one-hop check runs twice (`Reuse.cpp:119` and `Guarantee.cpp:172`); the
  first already rejects every case.
- **O2** — the proof-node map is rebuilt for every candidate (`Reuse.cpp:17`); once per
  decision is enough.
- **O3** — every `skipped-decided` Job triggers a full report rebuild
  (`Workflow.cpp:321`) although no status changed.

## Proved

- Report: `report_verified_sound`, `report_refuted_sound`, `report_conflict_sound`,
  `report_verified_stable`, `merge_comm_on_effects` (ledger-first vs replay-first does
  not matter), `counts_order_independent`, `report_row_local`, `first_decision_frozen`,
  `first_decision_is_first`.
- Guarantee: `rename_sound`, `rename_swap` (the rename is simultaneous, for ports that
  are renamed at all — see Bug 2), `circular_false_sound`, `circular_true_sound` (the
  circularity check is exact), `candidate_sound` (direct child only, not self, one hop,
  same design inputs, matching clock and edge, renamed text).
- Workflow: `answered_never_rerun`, `compare_pair_not_skipped`, `prepared_at_most_once`,
  `adopt_unique_completed` (any file order), `adopt_two_completed_refused`,
  `completed_never_replaced`, `replay_index_plain_answered`.
- Reuse: `import_never_changes`, `prepare_frozen`, `accept_result_identity`,
  `select_guarded_distinct`.
- Journal and Input: `resume_never_refunds`, `accept_shape`.
