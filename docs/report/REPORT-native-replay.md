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
