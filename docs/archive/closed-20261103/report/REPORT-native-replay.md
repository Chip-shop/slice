# Native replay integration and step-5 launch

2026-10-05. User authorized starting step 5 in the existing tmux workflow.
Implementation is on qualification-cpp, following b6a73e4. The original
generation, local/ablation Results, release manifest and engine adapter remain
unchanged. This is a separately identified replay coordinator and qualifier.

`consflow_replay` now queries ancestors and persistent execution records in
SQLite. It invokes the frozen adapter only for missing ancestor Jobs and sends
Results to the native qualifier. It does not call Python static_map, evaluate,
or root_context. The small Python process wrapper only invokes the frozen
process supervisor, preserving owned-child cleanup, resource samples and the
30 GiB host reserve. Existing Python Job generation and adapter are reused.

The coordinator checks source/instance/label, complete Job identity, engine,
method, solver, ladder, timeout and memory. Each ancestor is an independent
check: lifted_trace remains null. Qualified proofs exclude a local
counterexample; root refutations require source-context confirmation. Unknown,
bounded-clean, solver timeouts and nondecisive Results end only their chain.
Absent Jobs are recorded and the search continues upward. Existing source
conclusions are merged with replay outcomes, including conflict detection.

Persistent session/input/Job/chain tables support continuation. A completed
adapter receipt and Result can repair the small interruption window before
the coordinator committed the Job result. Unknown process ownership or failed
cleanup refuses another launch. Each completed chain exports progress to
replay.json; the database preserves the cumulative ancestor command wall time.
The report distinguishes candidates already at the root from new ancestor
checks. No runtime hashing is added to the coordinator or qualifier.

Budget: original prove_d5 -> prove_d10 -> prove_d20; 600 s / 128 GiB per
ancestor; serial execution. The 14,400 s outer budget is per invocation/design,
matching the original runner command scope. Qualification has a cumulative
1,800 s allowance within the invocation; saved command receipts and costs
remain across explicit resume. Legacy source recovery retains the disclosed
180 s cap. This is independent replay, not the deferred direct-baseline arm.

Acceptance before the matrix:

- Build of consflow_replay and test_qualification succeeded.
- Native regression: 1,074 checks, including 16 replay classification controls.
- `test/tools/native_replay_saved.sh` reused the real handshake excluded-at
  and release-gate sby_unit root-reached evidence. Both had the expected source
  conclusion, and repeat invocations used no new solver attempts. Evidence:
  `/tmp/consflow-replay-saved-cw4ujw` and
  `test-output/qualification/native-replay-saved.txt`.
- Independent read-only review by replay_acceptance found two issues, fixed
  before execution: merge initial source states to preserve conflict detection;
  explicitly check the frozen engine settings and reused target. Review
  confirmed no-job continuation, root qualification, conditional-proof refusal,
  and solver-timeout versus infrastructure-failure separation. The recovered
  receipt window and budget scope were addressed and documented afterward.

Execution scripts and artifacts:
`/home/magna/Projects/research/veval-runs/isca-20261004-01/operator/native-replay-v1/`.
`prepare_jobs.py` composes the frozen generator command; `run.sh` runs Tiny,
Coral, then PLENA. Each design has its own job-generation receipt and replay
work directory. Tiny Jobs were prepared in 1.641 s with confirmed cleanup;
the script reuses them. All commands and outcomes append to the original
`operator/tmux-workflow.txt`; live window is `cons-exp:astra-eval`.

At this commit, integration acceptance is complete; experiment outcomes are
not yet claimed. Actual chain outcomes and costs are in the live replay
exports. The frozen runner state/summary is not silently overwritten; these
are explicit continuation artifacts. Root-cause audit, all-depth comparison
and direct baseline remain subsequent work.

## Continuation without a stage deadline (2026-10-05)

The first run completed Tiny (3 chains) and Coral (19), then stopped PLENA
after 41/94 completed chains. PLENA consumed 14,400.657 s; attempt-187 received
only 98.127 s of outer time despite a 600 s Job. Its cleanup completed, but
the cancelled Result cannot be counted as a full-budget solver outcome.
The user explicitly removed the overall cutoff and authorized continuation.

Native replay now has no overall deadline. It ignores the old manifest's
stage_timeout_s and exports the effective value as null. Ancestor Jobs retain
600 s / 128 GiB; each supervisor receives 630 s including cleanup allowance.
The per-invocation qualification allowance remains unchanged.

The interrupted command is archived transactionally in replay_interruptions,
including its original receipt directory and 98.682704444 s cost; its Job is
marked pending. Recovery requires the precise outer-deadline reason, a budget
shorter than the per-attempt allowance, confirmed cleanup, empty survivors,
no ownership/cleanup errors, and a finite nonnegative wall measurement. The
cancelled Result is never inserted into the reuse pool. Completed chains are
restored from the saved export checked against SQLite and candidate order.
Thus this continuation skips both solving and qualification for the first
41 chains and retains the existing 82 complete Jobs. Historical interruption
costs are added once, separately from completed-Job costs.

Validation:

- Native build and qualification regression: 1,086 checks passed.
- Saved handshake/root replay tests passed with a legacy stage cap of one
  microsecond. Second invocations use a nonexistent qualifier path and still
  pass; chain content is unchanged and no solver or qualifier is rerun.
- Two recovery attempts on an isolated copy of the real PLENA database
  preserve all 41 chains and 82 complete Jobs, retain one pending Job and one
  interruption, and count its cost once. Reuse-only mode stops immediately
  before the missing solver attempt. Evidence is in
  `test-output/qualification/native-replay-resume.txt` and the directory it
  names. Initial test copies filled /tmp; those copies were moved into the
  worktree's test-output on /home, restoring 5.7 GiB on the root filesystem.
  The test now creates its database copy under test-output directly.
- Independent read-only review by replay_stop_audit found no blocker. A crash
  between committing a new chain and exporting it may repeat qualification
  for that chain on recovery; completed solver Jobs are still reused.

Continuation uses `operator/native-replay-no-stage-cap-v1/resume.sh` in the
original experiment directory, retaining the pre-resume export and appending
to the original tmux workflow log. It runs only the remaining PLENA E4 chains;
completed Tiny/Coral results and the deferred direct arm are unchanged.
