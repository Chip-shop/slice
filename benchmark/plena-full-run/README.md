# PLENA full run, N = 8 (gala)

Run every one of the 198 PLENA properties at N = 8 (MLEN = VLEN = 8) through three steps:

1. **lowering**: one generation per specification file, producing all landings at once;
2. **landing check**: the property checked at its deepest landing below the chip;
3. **whole-chip baseline**: the same property checked directly on the whole chip, one task per property.

The purpose is to cross-check the **conclusions** obtained on craftm (proved / refuted / no result within the
limit) and to show that the experiment can be reproduced on another machine. Times and memory are recorded
for reference only; the evaluation keeps craftm's measurements.

Everything this kit generates goes under `work/` (git-ignored). No script deletes an earlier run to retry it.

## 0. Is the kit frozen?

`inputs/FROZEN` must exist. It is written on craftm by `freeze/import.sh` when the benchmark is frozen, in
the same commit that adds the frozen specification files (`inputs/specs/`) and tool patches
(`inputs/tool-patches/`). Without it every script stops with "inputs are not frozen yet". Do not work around
this; wait for the freeze commit on this branch.

Before the freeze, `properties.csv`, `expected-results.csv`, `freeze/replaces.csv` and
`freeze/reference-inputs.csv` are previews generated on 2026-11-15 from the files and craftm results of that
day. The freeze regenerates all of them.

## 1. Requirements

- Linux with a systemd **user** session and cgroup v2, with the memory and cpuset controllers delegated to the
  user (`systemd-run --user -p MemoryMax=1G true` must work). Every lowering and every engine run is a
  transient user unit; its limits apply to the whole process tree, swap disabled.
- OSS CAD Suite release 2025-06-04 at `$HOME/.local/oss-cad-suite` (or set `OSS_CAD_SUITE`): Yosys,
  SymbiYosys, yosys-smtbmc, Boolector, ABC.
- The yosys-slang plugin used by the plena-scaling kit (`SLANG_PLUGIN`, default
  `../plena-scaling/slang.so`). Only `gen_design.sh` needs it.
- Spot's `ltl2tgba` on `PATH` (`$HOME/.local/bin` is added).
- The build dependencies of this repository's tool (C++17 compiler, CMake, SQLite and OpenSSL development
  files), as for earlier gala builds of `veval`. Python 3.9 or newer.
- About 1.5 TB of memory and 64 cores for the whole run at the stated parallelism (see section 5).

Paths and limits are in `scripts/env.sh`; every variable there can be overridden from the environment.
`WORKSPACE` moves `work/` elsewhere.

## 2. Build the tool

```bash
git fetch origin main gala-full-1115     # the tool commit 355d529 is on origin/main
git checkout gala-full-1115
cd benchmark/plena-full-run
scripts/build_tool.sh 32
```

The tool is commit `355d529` of this repository plus the patches in `inputs/tool-patches/`, applied in
file-name order:

- `0001-named-property-past.patch`: the frontend resolves `$past` and other system functions inside named
  `property` declarations;
- `0002-split-port-slice-rewrite.patch`: lowering can rewrite one source word whose fields reach a child
  through several ports.

`build_tool.sh` extracts the commit with `git archive` into `work/tool/src` (no checkout of this branch is
changed), applies the patches, builds with CMake (Release) into `work/tool/build`, and records
`work/tool/source.txt` (commit and patch hashes) and `work/tool/binaries.sha256`. Do not build from this
branch's own `src/`: it is an older tool.

## 3. Generate and check the design

```bash
scripts/gen_design.sh
scripts/verify_inputs.sh
```

The design is too large for the repository. `gen_design.sh` generates it with the plena-scaling recipe
(`../plena-scaling/rtl-template`: upstream PLENA `0cb63778` with the existing compatibility edits, Yosys and
yosys-slang, MLEN = VLEN = 8) into `work/design/{design.v,tl_pkg.sv}`, then checks it against the frozen
craftm design:

- `tl_pkg.sv` must be byte-identical (sha256 `a5256f86…`);
- `design.v` must be byte-identical (sha256 `00a98566…`) **or** have the same order-insensitive fingerprint
  (`scripts/design_fingerprint.py`, `c6bd39b3…`). Yosys can write the items of a module in another order
  when it runs from another directory; this changes the bytes, not the netlist. The fingerprint compares
  the same modules, each with the same multiset of lines.

If both fail, stop and report the output of `gen_design.sh`; do not run checks on a different design.
`verify_inputs.sh` also checks every specification file and patch against `inputs/SHA256SUMS`.

## 4. Run

```bash
LOWER_JOBS=8 LOWER_THREADS=16 scripts/lower.sh      # step 1, all 16 specification files
scripts/prepare_cases.py                            # landings and Jobs -> work/cases.csv
scripts/run_checks.py                               # steps 2 and 3
scripts/collect.py                                  # -> work/results.csv, work/lowering.csv
scripts/compare.py                                  # -> work/comparison.csv, prints disagreements
```

Run `run_checks.py` in `tmux`/`screen`; it keeps running until no check is left. To pause, `touch work/PAUSE`:
nothing new starts, running checks finish, and the scheduler exits. Remove the file and run it again to
resume. A finished run (it has `run.exit`) is never repeated; an interrupted run directory is moved aside to
`<dir>.interrupted-<utc>` and started again. `collect.py` and `compare.py` only read and may be run at any time.

### Lowering (`lower.sh`)

For each specification file, one `veval transport` with `--placement single-path --no-symeval
--environment-profile full`, restricted with `--assertion` to the properties of `properties.csv` (two
chip-scalar files also contain assertions outside the 198; they are not lowered). All assumptions and the
reset contract are kept. Then `consflow_jobs` writes the k-induction and PDR Jobs, including the whole-chip
Job (`--whole-design <module>.u_dut --whole-design-policy keep`). Output: `work/lowering/<module>/`. Each file
runs in its own unit with the 120 GB limit; `lowering.csv` records its wall time and cgroup peak memory.

### Checks (`run_checks.py`)

Same limits as the evaluation:

- a check is **k-induction** (smtbmc with Boolector, depths 5, 10 and 20 sharing one 3600 s budget) and,
  only when k-induction gives neither a proof nor a counterexample, **PDR** (`abc pdr`, 3600 s);
- **120,000,000,000 bytes** of memory per engine run for the whole process tree (cgroup `MemoryMax`, swap
  off); the recorded memory is the cgroup's `memory.peak`;
- each engine run is its own unit; queue waiting does not count against its time.

`prepare_cases.py` takes, for each property, the deepest instance below the chip that received it (ties by
instance path; `n_deepest` records how many deepest branches there were). A property without one is
`not-lowered` and only gets its whole-chip check.

Parallelism (decided by Leiqi):

| queue | contents | admission | default CPUs |
|---|---|---|---|
| `results` | every landing check; whole-chip checks that may conclude | at most `--jobs` units (default: its CPU count) and memory | first half |
| `timeouts` | whole-chip checks with `known_timeout=yes`: on craftm both k-induction and PDR reached one hour | memory only, no count limit | second half |

The `timeouts` queue starts its checks as soon as memory allows; each takes k-induction 1 h then PDR 1 h. Its
conclusion is "no result within the limit" whatever the parallelism. The `results` queue is kept apart on its
own cores so that checks that can conclude are not slowed down by it.

Memory admission: the estimates of the running units plus the new one stay within `--pool-gib` (default 90 %
of MemTotal), and MemAvailable minus the new estimate stays above `--reserve-gib` (default 32). The estimate is
1.25 x craftm's peak for that check, or 16 GiB (landing) / 40 GiB (whole chip) without one. Every run directory
has `launch.json` with the number of units running at its start, its queue and CPU set; `results.csv` carries
it, so the actual parallelism is in the results.

Options: `--only results|timeouts`, `--side landing|top`, `--jobs`, `--cpus-results`, `--cpus-timeouts`,
`--pool-gib`, `--reserve-gib`, `--keep-work` (keeps `.sby` files and engine logs; large), `--dry-run`.

## 5. Expected time (estimates from craftm)

| step | craftm reference | estimate on gala |
|---|---|---|
| tool build | about 1 min with 8 jobs | minutes |
| design generation | 33 s, 1.7 GB | under 1 min |
| lowering, 16 files | whole PLENA chip (123 assertions) 159 s and 9.4 GiB; other files 1–3 min each | under 30 min with `LOWER_JOBS=8` |
| landing checks, about 170 | about 22 engine-hours in total; most finish in seconds to minutes; about 12 reach the limit (1 h + 1 h); peaks up to 15 GiB | about 2 h with 32 parallel |
| whole-chip, 116 known to reach the limit | 2 h each, about 24 GiB each | about 45 at a time in 1.5 TB: three waves, about 6 h |
| other whole-chip checks, about 80 | about 5 engine-hours where craftm has results; the new properties' whole-chip results are partly unknown | runs inside the same 6 h |

Overall about 6–8 hours. These are estimates; the run has no overall deadline.

## 6. Output

`work/results.csv`, one row per property:

- `landing`, `n_deepest`: the landing instance used;
- per side (`landing_`, `top_`) and engine (`ki_`, `pdr_`): `code` (P proved, C refuted, T time limit,
  I neither before the limit, E ended without a result, - not run), `s` (engine elapsed seconds), `peak_gib`
  (cgroup peak), `running_at_start` (units running when it started);
- `landing_conclusion`, `top_conclusion`: proved / refuted if either engine concluded so; no-result if both
  ran without one; not-lowered; error; pending.

`work/lowering.csv`: per specification file, wall time, cgroup peak memory, number of assertions and Jobs.

`work/comparison.csv`, from `compare.py` against `expected-results.csv`, per property:

- `landing_instance`: same / DIFFERENT / no-reference;
- `landing`, `top`: **same**; **DIFFERENT** (both concluded and the conclusions differ);
  **reference-incomplete** (craftm has a k-induction no-result without PDR, gala concluded);
  **no-reference** (craftm's run is unfinished or does not exist); **gala-pending**.

`compare.py` exits 1 if any row is DIFFERENT and prints those rows.

## 7. What to send back

Copy into `benchmark/plena-full-run/results-gala/`, commit on this branch, and push only when Leiqi says so:

- `work/results.csv`, `work/lowering.csv`, `work/comparison.csv`, `work/cases.csv`, `work/run_checks.log`;
- `work/tool/source.txt`, `work/tool/binaries.sha256`, the output line of `gen_design.sh` (byte-identical or
  fingerprint);
- for every DIFFERENT row: its run directories `work/checks/<id>-<side>-<engine>/` without `engine/attempts/*/work`;
- a short `results-gala/NOTES.md`: machine (cores, memory), start and end times, the `run_checks.py` options,
  and anything that went wrong.

Do not change specifications, patches, limits or reference tables to make a row agree. A disagreement is a
result to report.

## 8. Reference results (`expected-results.csv`)

craftm's result of each property, built by `freeze/build_expected.py` from craftm's result files:

| properties | landing reference | whole-chip reference | tool of the reference |
|---|---|---|---|
| decode 111 | `plena-decode-1109-v8` (k-induction) and the 11-11 PDR runs | same | frozen v8 tool |
| matrix read 12 | `manual-rules-1108-v7`; the six `*__read_bases` rules were not lowered | `plena-top-1108` | frozen v7 tool |
| System state 24 | `csr-reset-1112` (deepest check; 4 rules not lowered) | same | frozen v8 tool |
| new 51 | `plena-chip-level-1115` | same | 355d529 and the two patches |

The 147 unchanged properties were measured on craftm with older frozen tools. The specification text is the
same (`freeze/reference-inputs.csv` checks every property against the input of its craftm run), but the tool
is not. A different landing or conclusion for one of them may come from the tool version: report it, it is
part of the cross-check. Some craftm whole-chip and landing runs of the new 51 were not finished at the
freeze; their reference is `pending` and they compare as `no-reference`.

Engine codes in `expected-results.csv` are as in `results.csv`. `*_pdr_on_craftm = no` marks a no-result for
which craftm ran only k-induction. `known_timeout` drives the `timeouts` queue.

## 9. Files

| file | content |
|---|---|
| `properties.csv` | the 198 properties: source entry, file, family, original or new, the replaced property, kind, category |
| `expected-results.csv` | craftm's reference results (section 8) |
| `inputs/specs/` | specification files added at the freeze (System state and the 51 chip-level rewrites); the decode and matrix files are `../plena-scaling/specs/` |
| `inputs/tool-patches/` | patches on 355d529, added at the freeze |
| `inputs/SHA256SUMS`, `inputs/FROZEN` | hashes of every specification file and patch; the freeze marker |
| `scripts/` | the run scripts above (`env.sh` holds paths, hashes and limits) |
| `freeze/` | craftm-only: `import.sh` (copies the frozen files from the main worktree, checks hashes, rebuilds the tables, writes `FROZEN`), `sources.tsv` (what is copied from where), `check_reference_inputs.py`, `build_properties.py`, `build_expected.py`, and their outputs |

`category` in `properties.csv` is the evaluation's three-way class: System state for the reset rules, the class
written in `replaces.csv` for the five G-new properties, otherwise Memory accesses for read/address kinds and
Execution for the rest (for a rewrite, the kind of the property it replaces).
