# Native independent ancestor replay

2026-10-05. User explicitly authorized step 5, in the original tmux session.
Root implements; replay_acceptance reviews read-only. Based on b6a73e4.

Scope: reuse frozen generation and solver Results; query ancestors from the
lowering SQLite database; execute each required ancestor Job with the frozen
adapter, engine, ladder and 600 s / 128 GiB attempt budget. Delegate all
qualification to consflow_qualify, not Python evaluate/static_map/source_sigma.
Python remains process/command orchestration at this boundary. Existing Job
generation and engine adapter are reused without modification.

Required semantics: audited refutation candidates; independent checks, no
trace lifting; qualified ancestor proof -> excluded-at; confirmed root
refutation -> source refuted; incomplete/unknown/conditional outcomes stop
only that chain; absent Job is recorded and search continues upward; conflicts
with existing source conclusions remain conflicts. Job reuse is per arm and
full Job identity. Actual target and engine/method/solver/ladder/budgets are
checked against the source protocol.

Persistent replay session/input/Job/chain tables record progress. Saved
completed Jobs are reused across restart, including recovery after a completed
adapter receipt but before the coordinator's DB update. An unfinished owned
command remains a refusal, not permission to duplicate it. No runtime hash
validation is added. Compatibility replay.json is an export of progress;
the command receipts and resource samples preserve process costs and cleanup.

Budget scope (updated by user on 2026-10-05): no overall replay wall limit.
The legacy manifest's stage_timeout_s is ignored and the effective export
records null. Each ancestor keeps 600 s / 128 GiB plus 30 s process cleanup
allowance; 1,800 s cumulative qualification remains within the invocation.
Resume begins another explicitly recorded invocation and retains saved solver
costs; it must not be reported as a pristine single-attempt timing sample.
Legacy frontend recovery uses the already disclosed 180 s cap and persistent
bindings; solver protocol is unchanged. Direct experiments remain deferred.

Acceptance: native build and branch-table controls, qualification regression,
replay of saved real excluded-at/root-reached examples where supported, then
the three Tiny candidates. Review before starting the actual pipeline.
Proceed Tiny -> Coral -> PLENA serially in cons-exp; append commands/results
to the existing operator/tmux-workflow.txt. Preserve old release files and
report new coordinator/consumer commit separately.

Continuation after the original PLENA 4-hour cutoff: retain the cancelled
command and cost in replay_interruptions, then retry only its Job. Automatic
recovery requires the exact outer-deadline reason, a shortened command budget,
confirmed cleanup, no survivors or ownership/cleanup error, and measured cost.
Other unfinished commands still refuse recovery. Complete chains are restored
from the progress export checked against SQLite and the original candidate
prefix, skipping both solver and qualifier. The existing 41 chains / 82 Jobs
must survive unchanged; the cancelled 98.682704444 s must be counted once.
