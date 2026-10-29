# Experiment resource settings

Each verification Job gets 3,600 wall seconds, 120 GB
(120,000,000,000 bytes), and 16 physical cores with their available SMT
siblings. These follow the [HWMCC 2025 limits](https://hwmcc.github.io/2025/#setup).
Our machine may run several Jobs concurrently; this does not reproduce the
competition's exclusive-node scheduling.

`resources.sh`, `rerun_plena.sh` and `prepare_plena_upstream_verification.sh`
implement this policy for newly prepared studies. Preparation snapshots the
runner, resource settings and a small C++ CPU-affinity launcher into the study.
The frozen verification adapter and its common deadline remain in use.
Historical study snapshots are not rewritten.

## Reuse saved measurements

From the repository root:

```bash
experiment/plot-env/bin/python scripts/plot_evaluation.py
```

This only reads saved results. It writes the figures to `docs/evaluation/`
and resource accounting to `experiment/paper-resources/results.sqlite`.
Existing proved/refuted checks are retained when recorded costs fit the
thresholds, regardless of their original configured ceiling. Original CPU
allocation, concurrency and memory metrics remain disclosed. In particular,
historical maximum single-process RSS is not a process-tree peak; a saved
enclosing-pool peak can establish an additional upper bound. Early unresolved
checks are not turned into one-hour timeouts. No rerun queue is created.

## Run a newly prepared study

After inputs and backend fixes are ready, the saved runner accepts independent
machine settings, for example:

```bash
bash "$study/runner-source.sh" run "$study" \
  --workers 4 --pool-memory-gib 192 --admission-gib 22 --reserve-gib 30
```

These knobs control concurrent workers, the aggregate pool, the estimated
space needed to admit a worker, and host reserve. They do not change the
individual Job limits. Admission estimates are not reservations: a Job can
grow until its own limit, subject to available pool space. `PAUSE` stops new
admissions and lets active checks finish. No campaign-wide timeout is added.

Each active Job runs in its own container cgroup; a parent user slice enforces
the shared machine pool. Swap is disabled. The adapter's per-process virtual
address-space limit is unset because cgroups enforce actual aggregate Job
memory. The Job clock covers backend preparation and its entire proof ladder;
queue waiting and container startup are outside that clock.

An individual cgroup OOM yields an unresolved check unless a proof or
counterexample already completed. Shared-pool OOM is recorded as a scheduling
event and affected inconclusive work is retried alone. If it still cannot fit
in the pool, the failure remains a scheduling failure. CPU masks are selected
by physical core and inherited by backend descendants. Concurrent masks may
overlap; exact masks are saved, so this is not a claim of dedicated cores.

The study's SQLite `job_resources` table records limits, actual Job cgroup
peak, CPU list, and separate Job/pool OOM events. `attempts`, `pool` and
`samples` preserve attempts and scheduling costs. Solver scratch retention
continues to use the existing cleanup policy.

## Small checks

```bash
python3 test/tools/hwmcc_accounting_check.py
bash test/tools/hwmcc_resources_check.sh
```

The second command requires rootless Podman, the frozen experiment image,
user systemd/cgroup v2 memory delegation, SQLite, jq and a C++ compiler. It
uses small controlled memory workloads to exercise real cgroups, overlapping
Jobs, shared-pool recovery and CPU affinity. It also checks the production
limits without allocating large memory. No formal solver is started.
