# Automaton findings

## Repair status (2026-10-26)

- B1 **guarded (fail-closed)**: `abortWindowExact` (`BuechiMonitor.cpp`, also applied
  in `SvaMonitor.cpp`) compiles a `disable iff` property only when its body cannot be
  reported before its window ends (state predicate; `seq |-> b`, `seq |=> b`,
  `seq |-> ##k b` or `##[m:n] b`, `seq |-> s_eventually b`, `seq |-> p until q` or
  `s_until`; the requirements satisfiable over their atoms). `a |=> 1'b0` and `a |=> b ##1 !b` (the two counterexamples) are refused; all
  426 `disable iff` properties of the benchmark specs are in the accepted class
  (compiled on stubs, PLENA classified by shape). An exact encoding that would accept
  the refused shapes too is left in `docs/archive/context-20261030/PLAN.md` §4. Campaign impact: none
  (`IMPACT-disable-iff.md`).

Files: SafetyMonitor.v, AbortMonitor.v (needs SafetyMonitor.vo), LiveToSafety.v.
Build one at a time, in that order: `coqc -R . VevalProof Automaton/<file>.v`.

Hazards (2026-10-27): H1 **fixed** (`LiveToSafety.cpp` refuses `$check` cells). H3 **fixed** (a `$live` enable other than constant 1 is refused). H5 **fixed** (hw-cbmc patch 0034: `ltl_to_buechi` requires `Acceptance: 1 Inf(0)`). H2, H4 hold by construction (no multiclock; `--complete`).

## Bug

### B1. `disable iff` abort: the monitor checks C only up to the cycle where Spot detects the failure, which can come before the attempt's window ends

- Code: src/automaton/BuechiMonitor.cpp:427-440 (`error && !C`; `trans := C ? next-is-initial : trans`). The same encoding appears in src/frontend/CompileSvaMonitor.cpp:234,237.
- What the code claims: BuechiMonitor.cpp:382-385, where the error line is "the last cycle of the window"; 398-400, where an error at F means some attempt [t0,F] fails with C false throughout; and 405-410, "Sound on both kinds of entry". The same file at 181-182 reads `disable iff` as "kill the attempt if C holds at ANY cycle it occupies".
- What is proved (`abort_error_iff`, `lastStart_clean`): the error fires at F exactly when C(F) is false and the plain monitor, restarted after the last C, fails at F. So the window checked for C ends where the automaton detects the failure. Spot's minimised automata detect a failure as early as possible. That can be before the SVA attempt's window ends, either when the remaining requirements contradict each other or when overlapping attempts conflict.
- Concrete inputs. The automata are copied verbatim from Spot 2.15.1 (`ltl2tgba --sba --complete`); the HOA text is in AbortMonitor.v.
  1. `assert property (@(posedge clk) disable iff (rst) a |=> 1'b0);` with a = 1,0,0,… and rst = 0,1,0,…. SVA: the attempt at cycle 0 occupies [0,1] and rst=1 at cycle 1, so it is disabled and the property holds. Monitor: error at cycle 0. Lemma: `bug_never_property`.
  2. `assert property (@(posedge clk) disable iff (rst) a |=> b ##1 !b);` with a = 1,1,0,…, b = 0,1,0,…, rst = 0,0,1,0,…. SVA: attempt 0 passes; attempt 1 would fail at cycle 2, but rst at cycle 2 disables it, so the property holds. Monitor: error at cycle 1, because Spot's state 1 goes to the error state on a second `a`. Lemma: `bug_pulse_property`. Without the reset, the flag would be a real failure (`pulse_flag_without_abort_is_genuine`).
- Effect: for an assertion, a false counterexample. For an assumption (`invar: !error`), the environment is over-constrained, so a proof can depend on traces that the written SVA does not exclude. This is the same kind of strengthening that splitAbort (BuechiMonitor.cpp:191-202) was meant to remove; it is smaller here, but it remains.

## Hazard

- H1. LiveToSafety.cpp:39 refuses $assert and $fair but not $check. Yosys counts $check as a known cell, so a $check cell with the live, fair or assert flavor would pass through without any error. This is correct today only because the caller runs `chformal -lower` first (src/verification/SbyRunner.cpp:215).
- H2. LiveToSafety.cpp:45-46 accepts global-clock $ff cells without a domain check. The snapshot compare is correct only if every FF steps once per cycle of `clk`. That holds because the SBY config written at Sby.cpp:216 sets no `multiclock`.
- H3. LiveToSafety.cpp:80-81 reads $live(A,EN) as GF(A || !EN). This matches the only producer, SvaMonitor.cpp:245 (guard 1'b1, giving EN=1). An encoder that emits another guard in future would get a different reading.
- H4. The kept range encoding (SafetyMonitor.cpp:79) is a relational trans. It never blocks the system only because ltl_to_buechi.cpp:149 passes --complete (`complete_run_exists`).
- H5. hoa.h:39-42 `is_accepting` treats any acceptance mark as accepting. That is right only for one-set Büchi acceptance, which --sba guarantees. The `Acceptance:` header is never checked.

## Optimization

- O1. The `bad` term in `loop` (LiveToSafety.cpp:93) is not needed. `l2s_sound` assumes only armed && current==saved. Removing it does not change the depth at which a loop can be found.
- O2. $anyconst snapshot bits (LiveToSafety.cpp:49-50) always compare equal, so they could be left out of current/saved.

## Proved

SafetyMonitor.v: active_iff, subsetError_iff, flag_is_bad_prefix (no spurious flag), safety_monitor_exact (Büchi acceptance ⇔ error raised at some cycle, for safety-only automata), flag_at_cycle0, deterministic_keeps_verdict (the range encoding kept after the determinism check gives the same error as the bitmap), complete_run_exists, concat_bit_order / initial_bitmap_bits / initial_string_bits (the bitmap is not permuted).
AbortMonitor.v: abort_active_restart, abort_error_iff, lastStart_clean, abort_never_is_plain, bug_never_property, bug_pulse_property, pulse_flag_without_abort_is_genuine.
LiveToSafety.v: response_monitor_exact (the one-bit pending register is exact, with abort), response_violation_witness, l2s_sound / l2s_sound_loop (assertion failure ⇒ a real infinite lasso, with assumptions holding everywhere), l2s_complete (finite state ⇒ some save schedule finds every violation), saved_init_irrelevant, no_phase_spurious / with_phase_no_spurious (the phase bit is necessary: a save at cycle 0 gives a false loop without it).

## Modelled loosely

- The B1 automata come from running Spot here, not from a model of Spot. The SVA→LTL string was not reproduced exactly, but the SERE form `{b;!b}!` gives the identical automaton.
- SVA attempt semantics are written out separately for each property in the counterexamples.
- Word-level atoms are treated as independent booleans. The determinism check sees correlations between atoms, but both paths give the same verdict either way.
