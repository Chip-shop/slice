# Root correspondence readback

2026-10-06. User authorized task 1: repair root correspondence for the three
Tiny and fourteen PLENA saved replay results, without re-running a solver.
Astra implements C++; replay_stop_audit reviews independently.

Use the existing SystemVerilog frontend on the original source configuration
and the actual attempt's product snapshot. Compare fully scoped typed
properties, retaining disable-iff and temporal semantics. Read each distinct
source/product configuration once per qualification invocation and cache the
batch answers. Store readback evidence in SQLite. No new hand-written SV
parser, runtime hashing, solver invocation or benchmark/property changes.

The initial scope is the root product using the original wrapper name. The
generated `u_dut` must match the original DUT's module, parameters, signal
types and external connections. Property symbols keep their complete names;
this reader does not infer a rename for internal references. Constants, part-selects and
hierarchical names come from elaboration. Do not erase widths or signedness
to obtain equality. Preserve reset guards and X/Z refusals. Test wrong scope,
bit index, threshold, delay, signedness, guard and clock against real shapes.

Acceptance: native build and regression, saved-input positive/negative checks,
then fresh qualification of the 17 saved root Results with all supporting
Results retained. Preserve the old replay export and create separate updated
qualification/replay artifacts, versioned by consumer commit. Report actual
new conclusions and any remaining unsupported shapes; do not preassign 17
successful upgrades. Python may orchestrate commands only.

Implementation boundaries established by readback/review:

- The old reader still checks the source label and clock before typed fallback.
- C++ elaborates both sides; no Spot, SMT solver or EBMC verification call.
- The readback product omits assumptions solely for expression comparison.
  Environment qualification is unchanged. No source prefix is injected;
  targets needing the backend `$unit` constant bridge are explicitly unsupported.
- The typed canonicalization keeps abort guards, widths, signs and tick values.
  It handles constant unsigned zero extension in comparisons, explicit/implicit
  `$past` tick constants, and wholly in-range unsigned shift/slice spellings.
- Root bindings are read from declared ports and invariant equalities directly.
  The generated product's own aliases are never accepted as connection evidence.
- `consflow_refresh_roots` joins by exact terminal attempt, Job, Result, source
  entry and root instance. It only revisits previously unconfirmed root chains;
  old chains/costs stay in place and qualification cost is separate.
