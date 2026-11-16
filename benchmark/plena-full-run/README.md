# Full run on gala: PLENA (198 properties, N = 8) and Coral NPU (297 properties)

Two benchmarks, run one after the other with the same tool, the same limits and the same scripts:

| stage | `SUITE` | properties | design |
|---|---|---|---|
| 1 | `plena` (default) | 198 | PLENA, MLEN = VLEN = 8 |
| 2 | `coral` | 297 | Coral NPU RVV backend, integer subset, VLEN 128 |

Count audit on gala: **2 design benchmarks, 495 selected properties, 20 specification files**.
PLENA has 111 decode + 12 matrix + 24 System state + 51 rewritten/additional properties in 17 files;
Coral has 227 selected decode + 17 MAC + 53 RvvCore properties in 3 files. The counts use the selections in
`properties.csv`, rather than every assertion present in the source files.

For PLENA, the 198 inventory rows produce **188 landing checks + 192 baseline checks = 380 selected check
positions**. Six matrix properties are refused by the translator on both sides; four System state
properties have a baseline Job only. Generation writes 388 Jobs per engine: the eight additional targets
are intermediate instances of the same properties, excluded by the documented deepest-landing selection.
Both engine variants therefore have 380 selected Jobs each; PDR executes only when KI does not conclude.
Engine receipts (for example, the first exported 510 runs) are not additional properties.
Coral's actual runnable check counts are determined after its lowering.

The separate seven-size lowering experiment repeats the same 123-property PLENA subset at each size;
it does not add 861 independent properties to this inventory. Detailed identity and Job-target checks are
in `results-gala/benchmark-count-audit.json`.

Every property goes through three steps:

1. **lowering**: one generation per specification file, producing all landings at once;
2. **landing check**: the property checked at its deepest landing below the design top;
3. **whole-design baseline**: the same property checked directly on the whole design, one task per property.

The purpose is to cross-check the **conclusions** obtained on craftm (proved / refuted / no result within the
limit) and to show that the experiment can be reproduced on another machine. Times and memory are recorded
for reference only; the evaluation keeps craftm's measurements.

Everything this kit generates goes under `work/` (git-ignored): `work/tool`, `work/design` (PLENA),
`work/coral-design`, and one run directory per suite, `work/plena` and `work/coral`. No script deletes an
earlier run to retry it.

## 0. Is the kit frozen?

`inputs/FROZEN` must exist. It is written on craftm by `freeze/import.sh` when the PLENA benchmark is frozen,
in the same commit that adds the frozen PLENA specification files (`inputs/specs/`) and the tool patches
(`inputs/tool-patches/`). Without it the tool cannot be built and the PLENA scripts stop with "inputs are not
frozen yet". Do not work around this; wait for the freeze commit on this branch.

The Coral specification is already here (`coral/specs/`, byte copies of the frozen inputs, hashes in
`coral/SHA256SUMS`); Coral runs with the same tool, so it also starts after the freeze. Run PLENA first.

**The PLENA benchmark was frozen on 2026-11-15** (`inputs/FROZEN`). The reference tables carry craftm's
results as of the freeze; rows that were still `pending` or `no-reference` then are refreshed later on craftm
(`freeze/build_expected.py`, `coral/build_tables.py`) and committed on this branch. A refresh never changes a
specification file, a patch or a limit.

## 1. Requirements

- Linux with a systemd **user** session and cgroup v2, with the memory and cpuset controllers delegated to the
  user (`systemd-run --user -p MemoryMax=1G true` must work). Every lowering and every engine run is a
  transient user unit; its limits apply to the whole process tree, swap disabled.
- OSS CAD Suite release 2025-06-04 at `$HOME/.local/oss-cad-suite` (or set `OSS_CAD_SUITE`): Yosys with the
  slang frontend, SymbiYosys, yosys-smtbmc, Boolector, ABC.
- For the PLENA design, the yosys-slang plugin used by the plena-scaling kit (`SLANG_PLUGIN`, default
  `../plena-scaling/slang.so`).
- For the Coral design, network access to `https://github.com/google-coral/coralnpu` (public), or an existing
  clone named by `CORALNPU_CLONE`.
- Spot's `ltl2tgba` on `PATH` (`$HOME/.local/bin` is added).
- The build dependencies of this repository's tool (C++17 compiler, CMake, SQLite and OpenSSL development
  files), as for earlier gala builds of `veval`. Python 3.9 or newer.
- About 1.5 TB of memory and 64 cores for the stated parallelism (section 5).

Paths and limits are in `scripts/env.sh`; every variable there can be overridden from the environment.
`WORKSPACE` moves `work/` elsewhere.

## 2. Build the tool (once, for both suites)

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
  through several ports;
- `0003-unary-sized-cast.patch`: generated check files print `!1'(x)` as `!(1'(x))` (it changes the check
  files of three vector-subtraction properties only).

`build_tool.sh` extracts the commit with `git archive` into `work/tool/src` (no checkout of this branch is
changed), applies the patches, builds with CMake (Release) into `work/tool/build`, and records
`work/tool/source.txt` (commit and patch hashes) and `work/tool/binaries.sha256`. Do not build from this
branch's own `src/`: it is an older tool.

## 3. Generate and check the designs

```bash
scripts/gen_design.sh && scripts/verify_inputs.sh                         # PLENA
SUITE=coral scripts/gen_design.sh && SUITE=coral scripts/verify_inputs.sh  # Coral
```

The designs are too large for the repository; they are generated and then checked against the frozen craftm
designs. A design passes if it is byte-identical to the frozen file, or has the same order-insensitive
fingerprint (`scripts/design_fingerprint.py`). Yosys can write the items of a module in another order when it
runs from another directory; this changes the bytes, not the netlist. The fingerprint compares the same
modules, each with the same multiset of lines.

| suite | recipe | frozen sha256 | fingerprint |
|---|---|---|---|
| plena | `../plena-scaling/rtl-template` (upstream PLENA `0cb63778` with the compatibility edits), Yosys + yosys-slang, MLEN = VLEN = 8; `tl_pkg.sv` must be byte-identical (`a5256f86…`) | `00a98566…` | `c6bd39b3…` |
| coral | `../coral-npu/rtl/netlist.sh` on upstream coralnpu `7b4acab5c574859e715af07923e2cab7565d4270` (`hdl/verilog/rvv`) plus `../coral-npu/rtl/0001-rvv_backend_mul_unit.patch` | `00fb5a81…` | `5e47c0d4…` |

If neither the hash nor the fingerprint matches, stop and report the output of `gen_design.sh`; do not run
checks on a different design. `verify_inputs.sh` also checks the specification files (and, for PLENA, the
patches) against their `SHA256SUMS`.

## 4. Run

Stage 1, PLENA, then stage 2 with `SUITE=coral` in front of every command:

```bash
LOWER_JOBS=8 LOWER_THREADS=16 scripts/lower.sh      # step 1, every specification file of the suite
scripts/prepare_cases.py                            # landings and Jobs -> work/<suite>/cases.csv
scripts/run_checks.py                               # steps 2 and 3
scripts/collect.py                                  # -> work/<suite>/results.csv, lowering.csv
scripts/compare.py                                  # -> work/<suite>/comparison.csv, prints disagreements
```

Run `run_checks.py` in `tmux`/`screen`; it keeps running until no check is left. To pause,
`touch work/<suite>/PAUSE`: nothing new starts, running checks finish, and the scheduler exits. Remove the
file and run it again to resume. A finished run (it has `run.exit`) is never repeated; an interrupted run
directory is moved aside to `<dir>.interrupted-<utc>` and started again. `collect.py` and `compare.py` only
read and may be run at any time.

### Lowering (`lower.sh`)

For each specification file (`spec_id` in the property list), one `veval transport` with `--placement single-path --no-symeval
--environment-profile full`, restricted with `--assertion` to the properties of the suite's property list
(some files also contain assertions outside the benchmark, for example slot 1 of the Coral decoder; they are
not lowered). All assumptions and the reset contract are kept. Then `consflow_jobs` writes the k-induction and
PDR Jobs, including the whole-design Job (`--whole-design <module>.u_dut --whole-design-policy keep`). Output:
`work/<suite>/lowering/<spec_id>/`. Several PLENA files share a top module (for example `G4` and `G4-stall`
are both `plena_isa_chip_fp`); each file is lowered on its own. Each file runs in its own unit with the 120 GB limit; `lowering.csv`
records its wall time and cgroup peak memory.

### Checks (`run_checks.py`)

Same limits as the evaluation:

- a check is **k-induction** (smtbmc with Boolector, depths 5, 10 and 20 sharing one 3600 s budget) and,
  only when k-induction gives neither a proof nor a counterexample, **PDR** (`abc pdr`, 3600 s);
- **120,000,000,000 bytes** of memory per engine run for the whole process tree (cgroup `MemoryMax`, swap
  off); the recorded memory is the cgroup's `memory.peak`;
- each engine run is its own unit; queue waiting does not count against its time.

`prepare_cases.py` takes, for each property, the deepest instance below the design top that received it
(ties by instance path; `n_deepest` records how many deepest branches there were). A property without one is
`not-lowered` and only gets its whole-design check.

Parallelism (decided by Leiqi):

| queue | contents | admission | default CPUs |
|---|---|---|---|
| `results` | every landing check; whole-design checks that may conclude | at most `--jobs` units (default: its CPU count) and memory | first half |
| `timeouts` | whole-design checks with `known_timeout=yes`: on craftm both k-induction and PDR reached one hour | memory only, no count limit | second half |

The `timeouts` queue starts its checks as soon as memory allows; each takes k-induction 1 h then PDR 1 h. Its
conclusion is "no result within the limit" whatever the parallelism. The `results` queue is kept apart on its
own cores so that checks that can conclude are not slowed down by it.

Memory admission: the estimates of the running units plus the new one stay within `--pool-gib` (default 90 %
of MemTotal), and MemAvailable minus the new estimate stays above `--reserve-gib` (default 32). The estimate is
1.25 x craftm's peak for that check, or 16 GiB (landing) / 40 GiB (whole design) without one. Every run
directory has `launch.json` with the number of units running at its start, its queue and CPU set;
`results.csv` carries it, so the actual parallelism is in the results.

Options: `--only results|timeouts`, `--side landing|top`, `--jobs`, `--cpus-results`, `--cpus-timeouts`,
`--pool-gib`, `--reserve-gib`, `--keep-work` (keeps `.sby` files and engine logs; large), `--dry-run`.

## 5. Expected time (estimates from craftm)

| step | craftm reference | estimate on gala |
|---|---|---|
| tool build | about 1 min with 8 jobs | minutes |
| designs | PLENA 33 s, 1.7 GB; Coral 8 s, 0.7 GB (plus the clone) | minutes |
| PLENA lowering, 17 files | whole PLENA chip (123 assertions) 159 s and 9.4 GiB; other files about 1 min each | under 30 min with `LOWER_JOBS=8` |
| PLENA landing checks, 188 selected | about 22 engine-hours; most finish in seconds to minutes; about 12 reach the limit (1 h + 1 h); peaks up to 15 GiB | about 2 h with 32 parallel |
| PLENA whole-chip, 117 known to reach the limit | 2 h each, about 24 GiB each | about 45 at a time in 1.5 TB: three waves, about 6 h |
| PLENA other whole-chip checks, about 80 | about 5 engine-hours where craftm has results | inside the same 6 h |
| Coral lowering, 3 files | decoder file 5.5 min and MAC 30 s even for one assertion (4 threads), RvvCore 36 s; peaks under 3 GiB; the 1,504-assertion decoder file dominates | under 30 min |
| Coral landing checks, about 290 | about 8 engine-hours; decode 10 s each | about 2 h (a few reach the limit, 1 h + 1 h) |
| Coral whole-design checks, 297 | decode about 6 min each (22 engine-hours); 9 known to reach the limit (2 h each, about 21 GiB) | about 2–3 h with 32 parallel |

PLENA overall about 6–8 hours, Coral about 3–4 hours. These are estimates; the run has no overall deadline.

## 6. Output (per suite, in `work/<suite>/`)

`results.csv`, one row per property:

- `landing`, `n_deepest`: the landing instance used;
- per side (`landing_`, `top_`) and engine (`ki_`, `pdr_`): `code` (P proved, C refuted, T time limit,
  I neither before the limit, E ended without a result, - not run), `s` (engine elapsed seconds), `peak_gib`
  (cgroup peak), `running_at_start` (units running when it started);
- `landing_conclusion`, `top_conclusion`: proved / refuted if either engine concluded so; no-result if both
  ran without one; not-lowered; error; pending.

`lowering.csv`: per specification file, wall time, cgroup peak memory, number of assertions and Jobs.

A property explicitly refused by the translator can have no baseline Job either (the six matrix
`*__read_bases` properties are such cases). It stays in `cases.csv` and `results.csv`, with
`top_status=unsupported`, `top_conclusion=unsupported`, the original refusal in `top_reason`, engine codes
`-`, and no check time or memory. No engine is launched without a Job. An unexplained missing Job, or a
Job missing for only one engine, still stops `prepare_cases.py`. These PLENA inputs contain 17 distinct
specification files/IDs.

`comparison.csv`, from `compare.py` against the suite's reference table. The comparison is on
**conclusions**:

- `landing`, `top`: **same**; **DIFFERENT** (both concluded and the conclusions differ);
  **lowering-changed** (lowered here and not on craftm, or the reverse); **reference-incomplete** (craftm has
  a k-induction no-result without PDR, this run concluded); **no-reference** (craftm's run is unfinished or
  does not exist); **pending**;
- `craftm_instance`, `gala_instance`, `landing_moved`: a landing that moved is listed, not counted as a
  disagreement.

`compare.py` exits 1 if any conclusion is DIFFERENT and prints those rows.

## 7. What to send back

Per suite, copy into `benchmark/plena-full-run/results-gala/<suite>/`, commit on this branch, and push only
when Leiqi says so:

- `work/<suite>/{results,lowering,comparison,cases}.csv`, `work/<suite>/run_checks.log`;
- once: `work/tool/source.txt`, `work/tool/binaries.sha256`, and the output lines of both `gen_design.sh`
  runs (byte-identical or fingerprint);
- for every DIFFERENT row: its run directories `work/<suite>/checks/<id>-<side>-<engine>/` without
  `engine/attempts/*/work`;
- a short `results-gala/NOTES.md`: machine (cores, memory), start and end times of each stage, the
  `run_checks.py` options, and anything that went wrong.

Do not change specifications, patches, limits or reference tables to make a row agree. A disagreement is a
result to report.

## 8. Reference results

PLENA (`expected-results.csv`, built by `freeze/build_expected.py`):

| properties | landing reference | whole-chip reference | tool of the reference |
|---|---|---|---|
| decode 111 | `plena-decode-1109-v8` (k-induction) and the 11-11 PDR runs | same | frozen v8 tool |
| matrix read 12 | `manual-rules-1108-v7`; the six `*__read_bases` rules were not lowered | `plena-top-1108` | frozen v7 tool |
| System state 24 | `csr-reset-1112` (deepest check; 4 rules not lowered) | same | frozen v8 tool |
| new 51 | `plena-chip-level-1115`, each group from the input it ran (`inputs/specs/chip-scalar/<group>.sv`) | same | 355d529 and the patches |

Coral (`coral/expected-results.csv`, built by `coral/build_tables.py`):

| properties | landing reference | whole-design reference |
|---|---|---|
| decode 227 (slot 0, the selection of `coral-compression-1108-v7/decoder`) | `coral-compression-1108-v7/decoder` | same |
| MAC 17 | `coral-compression-1108-v7/mac` | same |
| RvvCore system 53 | `manual-rules-1108-v7/coral`; 18 were not lowered by the frozen tool and have no whole-design run | same |
| 12 of the RvvCore 53 | lowered differently by 355d529 (11 newly lowered into `backend`, 1 deeper); reference landing checks are rerun on craftm with this tool; `pending` until then; `frozen_landing` keeps the frozen landing | the frozen whole-design result where it exists |

`plena_isa_chip_scalar.c_loop_end__chip_result` has the reference pair "landing refuted, whole chip proved":
on craftm its landing counterexample was checked and found spurious. A run that gives the same pair agrees
with the reference; it is not a disagreement to report.

The specification text is the same as in each reference run (`freeze/reference-inputs.csv`,
`coral/reference-inputs.csv` check every property and every assumption against the input of its craftm run),
but most references were measured with older frozen tools. A different landing or conclusion may come from
the tool version: report it, it is part of the cross-check. `*_pdr_on_craftm = no` marks a no-result for
which craftm ran only k-induction. `known_timeout` drives the `timeouts` queue.

## 9. Files

| file | content |
|---|---|
| `properties.csv`, `expected-results.csv` | PLENA: the 198 properties (source entry, `spec_id` and file, family, original or new, the replaced property, kind, category) and craftm's references |
| `coral/properties.csv`, `coral/expected-results.csv` | Coral: the 297 properties (family, kind, `lowering_changed`) and craftm's references |
| `coral/specs/`, `coral/SHA256SUMS` | the three frozen Coral specification files |
| `inputs/specs/`, `inputs/tool-patches/` | PLENA specification files added at the freeze (System state, and one file per group of the 51 rewrites: the input that group ran on craftm) and the three tool patches; the decode and matrix files are `../plena-scaling/specs/` |
| `inputs/SHA256SUMS`, `inputs/FROZEN` | hashes of every PLENA specification file and patch; the freeze marker |
| `scripts/` | the run scripts (`env.sh` holds paths, hashes and limits; `kitpaths.py` the same for the Python scripts) |
| `freeze/`, `coral/build_tables.py` | craftm-only: copying the frozen files, checking hashes and texts, and building the tables |

`category` in `properties.csv` is the evaluation's three-way class: System state for the reset rules, the class
written in `replaces.csv` for the five G-new properties, otherwise Memory accesses for read/address kinds and
Execution for the rest (for a rewrite, the kind of the property it replaces). The Coral list carries `kind`
only.
