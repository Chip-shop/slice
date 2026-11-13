# CLI, evaluate, experiment store, fast_refute task driver — findings

## Repair status (2026-10-27)

- B1 **fixed**: `evaluate` applies the ruling-8 gate before deciding anything
  (`Evaluation.cpp`, `VerificationCommands.cpp`); exit 2, as `prove`.
- B2 **fixed**: `--engine` accepts only k-induction, bdd, ic3, new-ic3 or bounded
  (`Invocation.cpp`).
- B3 **fixed**: `--cover-antecedent` / `--cover-bound` are refused without
  `transport --redeem`.
- B4 **fixed**: a standalone child that is not the instance is "not attempted" in
  `prove` and `evaluate` (its own bucket), never `unsupported`.
- B5 **fixed**: the SBY `--dumpfiles` list is compared as a sorted set on both sides
  (`check/Input.cpp`); six resumes of the reproducer all succeed.
- B6 **fixed** (`runtime/Sby.cpp`): `[files]` names `top.v` relative to the stage
  config, and SBY is given relative work and config names (SBY's own internal `cd`
  is unquoted, which broke every stage under a path with a space).
- B7 **fixed**: every numeric option is parsed whole, non-negative and finite, and
  the error names the option; `--bound` must be at least 1. `--config` refuses nan,
  inf and hex (`Config.cpp`).
- B8 **fixed**: the isolate lowers a cap above the inherited hard RLIMIT_AS to that
  limit and says so in the row (`evaluate/Isolate.cpp`).
- B9 **fixed**: a fast_refute stage with no budget left is a timeout at once
  (`fast_refute/TaskRun.cpp`).
- B10 **fixed**: options a command reads nothing from are refused (evaluate: --out,
  --log, --certificate, --json-out; prove: those and --json; transport: --timeout,
  --memory, --min-depth, --tainted, --entailment, --no-monolithic); an unreadable
  `--tainted` list is an error; usage text corrected.
- B11 **fixed**: filtered landings are reported as such, the count is labelled
  "landings", and the monolithic time is also given over answered attempts, which
  the closing paragraph now compares like with like.
- B12 **fixed**: `contracts` emits `always_comb label: assume (port == value);` in the
  module's own port names, over real input ports only.
- B13 **not changed**: `scripts/experiments/sqlite_pilot.py` marks unregistered SBY
  model files pruned before deleting them, so a no-op on an unregistered path is the
  intended behaviour.
- H1 **fixed**: `prove` removes each harness file once its landing is decided.


Hazards (2026-10-27): H6 **fixed** (`replay-ablation` labelled `isolation`). H8 **fixed** (a `--property` filter that matches nothing is an error). H3 kept deliberately: the `systemctl` calls are cleanup that must run even after the whole-command deadline, and an unbounded wait could hang forever. H2, H4, H5, H7 unchanged (watchdog-owned groups, recorded toolchain identity, fast_refute's own caps, import order).

Scope: src/main.cpp, src/cli/*.cpp, src/GenerationConfig.cpp, src/evaluate/,
src/experiments/MeasurementStore.cpp, the non-verdict parts of src/bmc/
(TaskProcess/TaskRun/TaskSupervisor/TaskWorker/Task CLI), and the CLI-facing
parts of src/workflow/ (argument parsing, resume, deadline). No Coq model: these
are argument, path and process-handling findings, each confirmed by running
build/veval (as built from the current working tree) on unit corpora, under
`ulimit -v 16000000` and `timeout 300`. No source, test or build file changed.

Reproducers: repro/<name>/run.sh, run from the repository root; each writes
only below $OUT (default: a fresh mktemp -d). The check-* ones run
`veval check` on test/workflow/sby.sby (about one minute each).

Already covered elsewhere, not repeated: the whole-design fast_refute round
keeping `refuted` against a disagreeing original check (../Verdict H4); the
verdict words of stockOutcome and the cut/confirm rule
(cut_refuted_is_confirmed); the check journal and reuse logic (../Check/).

BUGS
----

B1. evaluate skips the ruling-8 gate and grants a mislabelled assert as a premise
    src/cli/VerificationCommands.cpp:192-219, src/evaluate/Evaluation.cpp:240-300.
    prove and transport call reportReservedLabels and stop (exit 2) when an
    assert uses the reserved `reset_contract' prefix. evaluate never calls it.
    The entry becomes an "initial-state contract": it is never checked itself,
    and it is installed as an initial-state premise in the monolithic
    attempts of the other properties.
    Command:  repro/evaluate-reserved-label/run.sh
              (veval evaluate --top reset_contract_granted_unit test/tools/reset_contract_unit.sv)
    Observed: exit 0.
              "reset_contractual_quiet_request  monolithic initial-state contract 0s; 0 landed"
              Other rows show "environment in force: ... from
              `reset_contract_granted_unit.reset_contractual_quiet_request'".
    Expected: the same hard error and exit 2 as prove.

B2. --engine accepts any name and silently runs the bounded engine
    src/cli/Arguments.cpp:35-60 checks only `sby' and `bounded'.
    src/artifacts/MonitorProof.cpp:83 passes --<name> to the vendored frontend,
    which ignores unknown options, so a typo becomes a bounded run. The
    summary labels bounded-clean answers with the unknown engine name and
    prints no depth (VerificationCommands.cpp:174-176 prints the bound only
    for the empty engine). This is the silent substitution that the comment
    at Invocation.cpp:37-47 forbids.
    Command:  veval prove --top prove_verdicts_unit --engine k_induction test/tools/prove_verdicts_unit.sv
    Observed: "engine k_induction: 0 proved, 2 bounded-clean, 2 refuted, 0 unknown", exit 0
              (--engine foo gives the same result).
    Expected: refuse any name other than k-induction, bdd, ic3 and bounded.

B3. --cover-antecedent without --redeem writes property verdicts as antecedent-cover results
    src/cli/LoweringCommand.cpp:222-252, 322-330. The usage text says the
    flag belongs to `transport --redeem' (Usage.cpp:115), and the antecedent
    rewriting exists only in the redemption pass (:284-285). Without --redeem:
      - the ordinary k-induction proofs of the PROPERTIES go to cover.json,
        labelled "N antecedent-cover result(s)", where `refuted' means
        "reached";
      - --cover-bound is ignored;
      - no verdicts.json is written, and the product's proof: lines stay empty.
    Command:  repro/cover-without-redeem/run.sh
    Observed: exit 0. "p_stream_sets ... refuted (counterexample at cycle 1,
              from k-induction ...)" is followed by "wrote 6 antecedent-cover
              result(s)"; there is no verdicts.json.
    Expected: refuse --cover-antecedent and --cover-bound unless --redeem is given.

B4. A harness that is not the instance is counted as the non-verdict `unsupported'
    src/evaluate/Evaluation.cpp:419-423, src/cli/VerificationCommands.cpp:96-101.
    When the standalone harness elaborates to a different module from the
    instance (a type or string parameter, which InstanceHarness cannot
    pass), the landing is never attempted. It is still recorded as
    Verdict::Unsupported and counted as a non-verdict. Rule 7 reserves
    `unsupported' for a property no safety encoding can carry, so this
    undecided obligation disappears from `unknown'.
    Command:  repro/harness-mismatch-as-unsupported/run.sh
    Observed: "transported 0 proved, 0 refuted, 0 bounded-clean, 0 unknown, 1 unsupported";
              prove gives "non-verdicts: 1 unsupported".
    Expected: its own "not attempted: harness differs from instance" bucket,
              or unknown. Never unsupported.

B5. veval check --resume is refused at random (sby --dumpfiles order varies)
    src/workflow/SbyInput.cpp:179-183 (file written at :90-93). SBY prints the
    --dumpfiles set in Python hash order, which changes per process.
    verifyTask compares it byte for byte with task/external-files.txt.
    input-identities.json (:94-117, hashed into check_runs.inputs_sha256)
    inherits the same random order.
    Command:  repro/check-resume-file-order/run.sh (six resumes of one finished, unchanged run)
    Observed: 3 of 6 resumes exit 2 with "expanded SBY inputs changed;
              choose a new --out directory". `sby --dumpfiles
              test/workflow/sby.sby` printed both orders across 5 calls.
    Expected: compare the file sets (for example sorted lines), or run SBY
              with a fixed PYTHONHASHSEED.

B6. Every attempt fails when the veval check --out path contains a space
    src/verification/SbyRunner.cpp:226 writes "[files]\n<absolute dir>/top.v" unquoted,
    and SBY splits the line.
    Command:  repro/check-out-with-space/run.sh
    Observed: exit 2, finished-with-errors, adapter-failed=6, every source
              unknown. The engine log says "ERROR: sby file syntax error:
              '[files]' section entry expects up to 2 arguments, 3 specified".
              The same task with a space-free --out exits 0
              (p_clear_zeroes verified, p_stream_sets refuted, ...).
    Expected: name top.v relative to the stage config (it sits in dir), or
              quote the path.

B7. Out-of-range or malformed numbers are accepted and change the question
    src/cli/Arguments.cpp:62,76-78,82-84,90,100,109,115-131,147,159-161,182
    use std::stoul/std::stod with no end check and no range check;
    src/evaluate/Isolate.cpp:167-170 and :204 decide what happens next.
    All were observed with `veval evaluate --top prove_verdicts_unit ...
    test/tools/prove_verdicts_unit.sv` (repro/loose-numbers/run.sh). Every
    one exits 0.
      --timeout -1 / nan  every attempt `error' ("isolate timeout must be
                          finite and nonnegative"), counted as 3 + 4 unknown
      --memory -2 / nan   no cap, silently
      --bound -1          bound 18446744073709551615; the attempt grew past
                          15 GB RSS in 2 min
      --bound 3abc, --timeout 5x   read as 3 / 5
      --min-depth -1      every landing silently filtered out
      --bound 0           bounded-clean printed with no depth
                          (Evaluation.cpp:708,738 print the bound only when
                          non-zero), against rule 7 "bounded-clean (with its
                          depth)"
      --bound abc         "veval: stoul", which names no option
    Expected: refuse at parse (exit 1), naming the option.
    Same family in --config: Config.cpp:58-75 accepts nan, inf and hex
    (0x10 -> 16). With `symeval_timeout = nan`, the run writes
    "symeval_timeout": nan into effective_config.json (invalid JSON), then
    fails late with "veval: invalid JSON at byte 1709" (exit 1), after the
    transport work.

B8. A cap above the inherited hard RLIMIT_AS turns every attempt into an error
    src/evaluate/Isolate.cpp:204-216 sets {cap, cap} without clamping to the
    inherited rlim_max; setrlimit fails with EPERM, and the attempt becomes
    `error'. transport --prove behaves the same way with its default
    --prove-memory 32. (src/result_validation/SourceCorrespondence.cpp:44-45 clamps correctly.)
    Command:  under ulimit -v 16000000, veval evaluate --top prove_verdicts_unit --memory 20 test/tools/prove_verdicts_unit.sv
              (repro/rlimit-above-hard-limit/)
    Observed: "monolithic 0 proved, 0 refuted, 0 bounded-clean, 3 unknown",
              detail "RLIMIT_AS: Operation not permitted". The transport run
              gives "unknown (error: RLIMIT_AS: Operation not permitted; BMC
              scout also failed: error)".
    Expected: run under the stricter inherited limit and say so.

B9. A fast_refute stage started after the task budget is spent runs with no deadline
    src/bmc/RunTask.cpp:42 passes max(0, budget - elapsed), and
    src/bmc/TaskProcess.cpp:64-65 reads 0 as "no execution
    deadline". Once the SBY `timeout' budget is spent, the next stage
    (original-model confirmation, input-check, the next context round) has
    no deadline. Only systemd RuntimeMaxSec (default 1190 s) still applies.
    Command:  repro/stage-budget-exhausted/run.sh. This compiles TaskRun.cpp,
              TaskProcess.cpp and TaskIO.cpp with a 20-line driver: budget
              1 s, already spent; the stage is `sleep 3'.
    Observed: "stage returned 0 after 3.1 s"
    Expected: TaskTimeout immediately.

B10. --tainted FILE and many evaluate/transport flags are accepted and ignored
    - VerificationCommands.cpp:203-208: an unreadable --tainted file gives an
      empty set, so every verdict looks like "check not asked for", with no
      error.
    - validateInvocation (Invocation.cpp:249-291) refuses some misplaced
      flags but not others. These were observed accepted and ignored, exit 0:
        evaluate --out/--log/--certificate/--json-out: nothing is written
        prove --json: text output
        transport --timeout 1 --memory 1 --min-depth 5 --tainted /nonexistent
          --entailment --no-monolithic: none of these appears in
          effective_config.json; the attempts used --prove-timeout 60
        --cover-bound without --redeem
    - Usage text: --json-out is listed as general (Usage.cpp:40), but only
      transport writes it. The "FILE WINS over the flags" paragraph about
      --config is printed inside the --placement entry (Usage.cpp:77).

B11. evaluate text: "reached no child" printed for filtered landings, and a mixed-population comparison
    Evaluation.cpp:349,764-766: landings dropped by --min-depth (or by
    --entailment) leave row.landed empty, and the row then prints
    "(reached no child; 0 edge(s) blocked)" although it reached two
    (--min-depth 3 on prove_verdicts_unit).
    :772 labels the landing count "properties".
    :797-801 tells the reader to compare the slowest ANSWERED transported
    attempt with "the monolithic time". That printed time (:698) sums all
    monolithic attempts, including timed-out and error ones, while the
    transported side excludes those (:726-727). This compares two different
    populations bare, against rule 7.

B12. veval contracts emits assumptions that do not compile in the module
    src/cli/InspectionCommands.cpp:45-49 hard-codes `posedge clk' and prints
    the port by its full hierarchical name.
    Command:  veval contracts --top tie_top srcProof/Cli/repro/contracts-clock/tie.sv
    Observed: "sigma_tie_0: assume property (@(posedge clk) tie_top.u_leaf.mode_i == 5);"
              The clock is clk_i, and inside leaf the port is mode_i.
    Severity: low; no script calls `contracts'.

B13. consflow_experiment_store mark-pruned with an unregistered path exits 0
    src/experiments/MeasurementStore.cpp:563-569. A path matching no artifact (other than
    a result.json) updates zero rows and succeeds.
    Command:  consflow_experiment_store mark-pruned --db <scratch copy> --path no/such/file.json
    Observed: exit 0.  Expected: refuse.

HAZARDS
-------

H1. Harness files sit in a fixed /tmp with predictable names.
    InstanceHarness.cpp:48 uses /tmp/veval_harness_<pid>_<n>.sv, opened with
    ofstream (follows symlinks, truncates). prove never removes its
    harnesses (VerificationCommands.cpp:76-78): one prove run added 4 files,
    and 3,324 had accumulated in /tmp. TMPDIR is not honoured.

H2. evaluate's isolate kills only the direct child.
    Isolate.cpp:272-276 sends SIGKILL to pid, not to its process group. This
    is safe only because prove() runs in-process. The header says an
    enclosing watchdog is responsible, but `veval evaluate' has none.

H3. veval check runs control-plane commands under a fixed 10 s timeout.
    check/Process.cpp:110,113,133 run `systemctl --user show/stop' with the
    TaskProcess.h default seconds = 10. These are not compute budgets, but
    under load a slow systemctl becomes a failed stop or reconcile (124).
    The 10-24 ruling allows only the whole-command deadline.

H4. veval check --resume is refused when the shell PATH differs.
    check/Run.cpp:79-92 stores PATH, LD_*, CONSFLOW_* and PYTHON* in the run
    configuration, and Journal.cpp:29 requires equality on resume.
    Observed: `PATH=/usr/local/bin:$PATH veval check ... --resume' gives
    "run configuration changed".

H5. The fast_refute task driver has hard caps.
    Task.cpp:53-54 and TaskSpec.h:18-19: time 1..1190 s and memory up to 64
    GB, both with those defaults. TaskBackend.cpp:89-91 runs the
    original-model confirmation with the default per-query timeout of
    10000 ms (Search.h:25). Only veval-fast-refute is affected, not veval
    check. A timeout yields unknown, which is the safe direction.

H6. Store: replay jobs of the ablation arm would be labelled generation `full'.
    Store.cpp:224 tests arm == "ablation", but replay jobs arrive as
    "replay-ablation" (:382). The campaign DB has only replay-local, so no
    data is affected.

H7. Store: an operation first imported while incomplete keeps stale columns.
    Store.cpp:435-436 does not update timeout_s, memory_gb or
    command_relative. If command.json appears after the first import, the
    next import fails the equality check at :429-432. This is avoided today
    only because sync_database runs after a phase completes. The native
    consflow_process receipt (runtime/ProcessMain.cpp:42-53) has no
    timeout_s/memory_gb fields, so those columns are NULL for native runs.

H8. A --property filter that matches nothing gives a clean empty run.
    It reports "0 of 0 properties converted", exit 0.

CHECKED, NO DEFECT FOUND
------------------------

- veval check options. --wall-cap must be positive and finite; --reuse and
  --placement are validated; --resume requires --out; a fresh run refuses
  an existing --out; the out directory is locked with flock. Resuming with
  a changed option (--wall-cap 5, --reuse off) is refused.
- veval check compute stages have no internal budgets:
    transport      --prove-timeout 0 --prove-memory 0 --scout-timeout 0 (Workflow.cpp:157)
    jobs           --no-memory-limit (:185)
    qualification  budget 0, read cap 0, memory 0 (:293)
    replay         timeout 0 (:391)
  The SBY `timeout' and --wall-cap only tighten the one whole-task deadline.
- evaluate counting. Each attempt falls into exactly one bucket: proved,
  refuted, bounded-clean, unknown or unsupported. Bounded-clean is never
  folded into proved; assume-only is kept apart. Monolithic (per property)
  and transported (per landing) are printed on separate lines and never
  summed.
- The isolate answer frame is validated before any verdict is committed;
  oversized or truncated answers become `error'.
- The --config subset refuses unknown keys, duplicates, unknown tables and
  unquoted strings, and --config is refused outside transport.
- Experiment store:
    - imports run in one BEGIN IMMEDIATE transaction with rollback;
    - CSV and report outputs are written atomically;
    - re-import compares rows semantically and refuses conflicts;
    - report works on a read-only copy;
    - artifact paths are confined to the run root, and symlink escapes are refused.
- fast_refute task CLI:
    - integers are parsed strictly;
    - the output must be a new directory under experiment/;
    - commands are argv vectors (only the SBY --smtbmc shim is shell-quoted);
    - witness checks use `jq -e', so a false witness_checked fails the stage.

NOT COVERED
-----------

The escalation, redemption and premise-validation wiring in TransportCommand
beyond option plumbing; SymEvalCommands; RunMetadata content; freex and reach
output correctness; the fast_refute solver kernel (Search/Model/
SolverSession); the legacy Python runners around the store.

