# Runtime — findings

## Repair status (2026-10-26)

- Bug 1 **fixed** (`Pool.cpp`, `Pool.h`, `Batch.cpp`): the charge is now what the
  group uses plus each running worker's growth still to come up to the
  estimate, with each worker measured over its own process tree from `/proc`.
  Coq: `admit_fixed_sound` (no within-estimate assumption),
  `admit_fixed_refuses_overrun`, `admit_fixed_agrees_at_estimate`.
- Bug 2 **fixed** (`Support.cpp`): cancellation while hashing throws `Expired`,
  so the attempt is recorded as cancelled and stays retryable.
- Bug 3 **fixed** (`Adapter.cpp`): every non-product input is hashed before
  solving; a mismatch stops the attempt with code `input-mismatch`.
- Bug 4 **fixed** (`Batch.cpp`): an override drops the matching
  `defaults_applied` note. The same edit rejects a unit suffix
  (`--timeout 1h`), closing that hazard.
- Bug 5 **fixed** (`Adapter.cpp`, `ProcessMain.cpp`): a positive memory request
  that rounds to zero bytes is refused.

Scope: `src/verification/{Pool,Batch,Jobs,Adapter (end-of-attempt classification),Process,ProcessMain,Contract,Constants,Support}.cpp`.
Models: `Pool.v`, `Retry.v`, `Identity.v`, `Budget.v`.

Modelled loosely: bytes are `Z` (double is exact below 2^53; fractional GiB not covered);
strings become enumerations; SHA-256 is treated as never colliding; `stod` = (value, whole
string used). Native retry is automatic: the next `consflow_batch run` re-queues
pending/running/cancelled rows (`Batch.cpp:143`; `scripts/experiments/README-artifact.md:131-132`).
The Python `--retry-failed` rule (ebc633b) is legacy and not modelled.

Hazards (2026-10-27): silent livelock **fixed** (`Pool.cpp` refuses an admission estimate that fills the limit); unreaped cancelled solver **fixed** (`Batch.cpp` is a child subreaper and kills orphaned solver sessions); late Result **fixed** (the adapter holds `adapter.lock` for its lifetime and the batch does not relaunch a locked Job); fingerprint **fixed** (same tool lookup as the adapter, vendored ebmc recorded); unit suffix **fixed**; unbounded depth **fixed** (below 2^32). `workers=1` skipping the pool and job_id coverage are design choices, unchanged.

## Bugs

1. **Admission undercounts once a worker exceeds its estimate** — `Pool.cpp:59-61`.
   `max(used, estimate*active)` assumes no worker is above the estimate; the comment at
   `:57-58` claims it never double-charges, but it also under-charges. With the campaign
   settings (8 workers, 22 GiB admission, 192 GiB pool, 30 GiB reserve), allocations
   [100,0,0,0,0,0] GiB and MemAvailable 84 GiB, a 7th worker is admitted: charge =
   max(100,132) = 132, needed = 54, 132+22 ≤ 192 and 84−30 ≥ 54 — yet the memory still owed
   is 100 + 5×22 + 22 = 232 GiB > 192. Coq: `admit_overrun_counterexample`,
   `admit_not_outstanding_safe`. Fix: charge per worker, `Σ max(used_k, estimate)`.
2. **A cleanly cancelled attempt can become final** — `Support.cpp:52` throws a plain
   `runtime_error` on cancellation while hashing; `Adapter.cpp:164` records `outcome=error`,
   code `product-mismatch` (`:143`); the cancellation override at `:165` skips error
   outcomes; `Batch.cpp:148-151` marks the row complete and resume never retries it
   (contradicts README-artifact.md:131). `check/Workflow.cpp:36-38` classifies it the same
   way. Input: Ctrl-C during product hashing. Coq: `cancelled_while_hashing_is_final`,
   `not_every_clean_cancellation_retried`. Fix: throw `Expired` (or check `cancelled()` in
   the generic catch).
3. **`verified_inputs` copies the Job's digests** — `Adapter.cpp:138-141`. Only the product
   is re-hashed (`:144`). A `design.sv` edited after `consflow_jobs` runs is solved and
   reported with its old digest. Coq: `stale_design_reported_as_verified`.
4. **Overridden budgets keep stale default notes** — `Batch.cpp:113-116` overrides
   `timeout_s`/`memory_gb` but keeps `defaults_applied` from `Jobs.cpp:29-30`. After
   `prepare --timeout 3600 --memory 192` the Job, its `job_id` and every Result
   (`Adapter.cpp:185`) still say `engine.memory_gb=32.0` and `engine.timeout_s=null`.
   This is the PLAN supplement workflow. Coq: `override_makes_notes_false`
   (`generated_notes_truthful` holds before the override).
5. **A tiny memory request disables the limit** — `--memory 1e-10` passes the positive
   check, truncates to 0 bytes (`Adapter.cpp:135`, `ProcessMain.cpp:43`), no `RLIMIT_AS` is
   applied (`Process.cpp:63`) and the Result says no limit was requested (`:194`).
   Coq: `tiny_positive_memory_means_unlimited`.

## Hazards

- **Silent livelock** — `Pool.cpp:46` accepts `admission == limit`, but then no worker is
  ever admitted while the group charges anything; the same when MemAvailable − reserve <
  estimate, or MemAvailable is missing (`:55`). `Batch.cpp:157-208` spins with no message.
  Input: `--workers 2 --pool-memory-gb 192 --admission-gb 192`. Coq:
  `admit_never_when_estimate_is_limit`, `constructor_accepts_unadmittable`,
  `admit_never_when_host_short`.
- **`workers=1` skips the reserve, the cgroup ceiling and option parsing** (`Pool.cpp:31`).
  Coq: `admit_serial`, `serial_skips_reserve_and_limit`, `serial_admits_with_no_host_memory`.
- **A cancelled worker with no Result is re-queued without checking its solver was reaped**
  (`Batch.cpp:192-199`; solver started under `setsid`, `Process.cpp:61`).
  Coq: `no_result_cancel_ignores_cleanup`.
- **Late Result blocks resume** — the resume scan is a snapshot; a late terminal Result from
  an orphaned adapter (PDEATHSIG, `Batch.cpp:179`) makes the next resume fail with
  "multiple terminal attempts". Coq: `late_terminal_result_blocks_resume`.
- **Not in `job_id`**: unlisted include headers (`Jobs.cpp:55-59,80-81`), tool binaries,
  `CONSFLOW_*` helpers. The fingerprint (`Batch.cpp:22-43,134-135`) guards these only within
  one output directory. Coq: `same_identity_different_input`, `unlisted_header_outside_identity`.
- **Fingerprint may hash a different binary than the one run** — with `OSS_CAD_BIN` unset
  it searches `PATH` only (`Batch.cpp:31,35`) while the adapter searches
  `$HOME/.local/oss-cad-suite/bin` first (`Adapter.cpp:20,26`). The vendored ebmc and the
  EBMC solver are not fingerprinted (`Batch.cpp:38`). Correct today only because
  `build_runtime.sh:83` sets `OSS_CAD_BIN`. Coq: `fingerprint_can_hash_another_binary`,
  `vendored_ebmc_unrecorded`.
- **Unit suffix accepted** — `Batch.cpp:114` does not check `stod` used the whole string:
  `--timeout 1h` becomes 1 s. Coq: `batch_accepts_unit_suffix`.
- **Unbounded depth** (`Jobs.cpp:41`, schema) converted to `unsigned` at `Adapter.cpp:72`
  and `Sby.cpp:207` (undefined above 2^32−1). Coq: `depth_validation_unbounded`.
- `real()` prints 0.1 as `0.10000000000000001` (`Json.cpp:33`); Python writes `0.1`, so
  native and legacy `job_id`s differ for non-integral budgets.

## Optimizations

- `job_id` includes `defaults_applied`, `generator` and `effective_config`. Default vs
  explicit `--memory 32`, or a batch override vs generating with the same budgets, give
  different ids for identical solves (lost reuse). Coq: `explicit_default_changes_identity`,
  `override_vs_generated_identity`.
- `Jobs.cpp:40` accepts rung mode `live`, which the schema enum always rejects at `:127` —
  dead code.

## Proved

`admit_below_workers`, `loop_never_exceeds_workers`; `admit_serial`,
`admit_serial_ignores_memory`; `admit_parallel_limit`; `admit_parallel_host`;
`admit_sound_within_estimate`, `admit_exact_within_estimate` (admission is safe while every
worker stays within its estimate); `admit_first`; `retry_only_clean_cancelled`;
`decided_never_retried`; `uncancelled_never_retried`; `launch_only_unfinished`,
`complete_never_relaunched`; `one_run_launches_each_job_once`; `prepare_keeps_identity`;
`identity_covers_every_field`; `stopped_and_timed_out_exclusive`; `success_is_clean`;
`whole_gib_exact`; `literal_bits_twos_complement` (`Constants.cpp:81`).
