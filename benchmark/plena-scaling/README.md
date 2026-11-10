# PLENA scaling experiment

This directory is a self-contained kit. It measures how the time of one formal check changes when the PLENA accelerator is configured larger.

You (the agent that picks this up) need this directory, a build of the tool from this repository, and a few public tools listed below.

## Current plan (updated 2026-11-10, night)

**Only experiment 0 is wanted on this machine now.** Experiments 1, 1b, 2 (PDR) and 3 are on hold: do not start new runs for them. Keep any results that are already in `results.csv`. Their sections stay below for reference.

Experiment 0, as it stands now:

- One property, `plena_isa_chip_matrix.m_mm__read_orientation`.
- Sizes 8, 16, 32, 64, 128, 256 and 512 (`MLEN = VLEN`).
- Two checks per size: **Top** (the property on the whole chip) and **Deepest** (the lowered property on one module).
- **No time limit.** Give `run_one.sh` a very large timeout (its fifth argument, in seconds) instead of `LIMIT=3600`. Let each check run until it finishes or has to be stopped for memory. If you stop a run by hand, record when, in which phase it was (Yosys model preparation, or the solver and at which step), and the memory peak so far.
- One large run at a time. Keep watching the free memory of the shared machine.

What we will plot for each size and each of Top and Deepest:

- `engine_s`: the time of the check itself. It covers building the model for the model checker (Yosys) and solving.
- `engine_peak_gb`: the peak memory of the check.

**The lowering time is not part of the comparison.** `lowering_s` is the analysis of the whole design that the tool does once; in real use it is shared by all properties of the design. Keep recording it in `results.csv`, but do not add it to the Deepest time.

At the large sizes the analysis of the whole design may itself take long or need a lot of memory. A Deepest check needs it once per size. If it does not finish at some size, record that as the result for Deepest at that size (time and memory reached, and the phase), exactly as for Top.

**Size 512 needs a decision before it runs.** `rtl/src/definitions/configuration.svh` says `MATRIX_SRAM_DEPTH = 1024; // must be > 2x MLEN`. At `MLEN = 512` this does not hold. Do not change other parameters on your own. Try the netlist as it is; if it fails or the constraint matters, report it and wait for an answer.

Report after each size.

## What we want

One figure for the paper.

- x axis: PLENA size, `MLEN = VLEN` = 8, 16, 32, 64.
- y axis: time of the check of one property (log scale).
- Two lines: **Top** (the property is checked on the whole chip) and **Deepest** (the property is first lowered into one module, then checked there).

We expect Top to grow with the size until it hits the one-hour limit, and Deepest to stay flat, because the decoder and the data-flow unit do not grow with `MLEN`/`VLEN`. The experiment may also show something else. Report what you measure.

The paper's main experiment used size 8. In the RTL source, the comment next to `MLEN` and `VLEN` says 64, which seems to be the real deployment size.

## What you deliver

Two files, written by `scripts/collect.py` in this directory:

- `results.csv`: one row per (size, property, strategy). Important columns:
  - `engine_verdict`: the verdict of the model checker. `status`: the verdict the tool reports (see "Reading the results").
  - `engine_s`: time of the model checker alone. **This is the number for the figure.**
  - `engine_peak_gb`: peak memory of the model checker.
  - `lowering_s`, `lowering_peak_gb`: time and memory of lowering (also interesting: how lowering itself scales).
  - `total_wall_s`: the whole command, including preparation.
- `sizes.csv`: one row per size, with netlist generation time and netlist size.

Please also write a short note with: the machine (CPU model, cores, RAM), which sizes finished, anything that failed and why, and anything surprising.

Do not change the properties, the RTL or the tool's source. Setting up and fixing the environment is up to you. If a result looks wrong, write down what happened instead of adjusting the experiment.

## What is in this directory

| Path | What it is |
|---|---|
| `rtl-template/rtl/` | PLENA RTL, upstream commit `0cb63778`, with our compatibility edits already applied. |
| `rtl-template/read.ys.in` | The Yosys script that turns the RTL into one netlist. `@ROOT@` is replaced per size. |
| `specs/` | The SVA properties: `plena_isa_chip_matrix.sv` and five `plena_isa_chip_decode_*.sv`. Each file is a wrapper module around the whole chip (`u_dut`). |
| `properties.csv` | The 14 properties for the size sweep, with what they did at size 8. |
| `properties-decode-all.csv` | All 111 decode properties, for experiment 2. |
| `properties-chip-all.csv` | All 117 chip-level properties, for experiment 1b. |
| `properties-large.csv` | Eight properties for sizes 128 and 256, for experiment 3. |
| `properties-headline.csv` | The single property of experiment 0. |
| `scripts/` | The scripts described below. `scripts/env.sh` holds every path; change paths there or with environment variables. |

## What you must set up

1. **Build the tool** from this repository. The steps are in the "Building" section of the top-level `README.md`. The result is `build/veval` and the `build/consflow_*` helpers. This commit is the source of the frozen "v8" build that the paper used.
2. **OSS CAD Suite, release 2025-06-04** (Yosys 0.53+81, SymbiYosys, Boolector), `linux-x64`, from `https://github.com/YosysHQ/oss-cad-suite-build/releases`. Put it at `~/.local/oss-cad-suite` or set `OSS_CAD_SUITE`. Use this release; the main experiment used it.
3. **The yosys-slang plugin** (`slang.so`), which reads the PLENA SystemVerilog. Build it with `scripts/experiments/build_slang_fix.sh experiment/slang-build` (it clones `github.com/povik/yosys-slang` at a pinned commit, applies our patch and builds against the OSS CAD Suite). Then set `SLANG_PLUGIN=/path/to/slang.so`, or copy the file into this directory.
4. **Spot 2.15.1** (`ltl2tgba`) and **cvc5** on `PATH`. We used cvc5 1.0.1-dev; a current release should also do, but say which one you used.
5. **A systemd user session.** The tool starts every step with `systemd-run --user` to measure time and memory. Check with `systemd-run --user --wait true`.

### Known setup problem: Yosys plugins and the C++ library

The tool builds five Yosys plugins (`build/consflow_*.so`), and `slang.so` is a sixth. Yosys from the OSS CAD Suite loads them with the suite's own `lib/libstdc++.so.6`, which is from GCC 12 (it provides symbols up to `GLIBCXX_3.4.30`). A plugin compiled with a newer GCC needs newer symbols and does not load ("version `GLIBCXX_3.4.3x' not found", or an undefined-symbol error).

On our machine everything was compiled with GCC 11.5, which is why it worked. Fixes, in order of preference:

1. Compile the plugins (the `consflow_*.so` targets and `slang.so`) with GCC 11 or 12, for example `cmake -DCMAKE_CXX_COMPILER=g++-12 ...` in a separate build directory. The other binaries may use any compiler.
2. If no older GCC is available, link the plugins with `-static-libstdc++ -static-libgcc` (set `CMAKE_MODULE_LINKER_FLAGS` and `CMAKE_SHARED_LINKER_FLAGS`). Say in your note that you did this.

Check with `objdump -T build/consflow_relations.so | grep -o 'GLIBCXX_3\.4\.[0-9]*' | sort -V | tail -1`: the result must not be above `GLIBCXX_3.4.30`. Changing compiler or link flags is setup, not a change to the tool.

## How to run

All commands are run from this directory.

```bash
# 0. quick self-test (about 10 minutes, needs about 12 GB RAM)
scripts/gen_netlist.sh 8
scripts/run_one.sh 8 plena_isa_chip_decode_m m_tmv__decode_destination deepest
python3 scripts/collect.py
# expected: status "refuted-below", engine_verdict "refuted", engine_s about 15

# 1. the whole experiment
SIZES="8 16 32 64" JOBS=2 LIMIT=3600 scripts/run_all.sh

# 2. the tables
python3 scripts/collect.py
```

`run_all.sh` can be stopped and started again. Finished runs are skipped (each run directory gets a `DONE` file). To redo one run, delete its directory under `work/sizeN/runs/`.

What the scripts do:

- `scripts/gen_netlist.sh N`: copies the RTL, sets `MLEN = VLEN = N` in `rtl/src/definitions/configuration.svh`, and runs Yosys. Output: `work/sizeN/netlist/design.v`.
- `scripts/run_one.sh N SPEC_TOP LABEL deepest|top [TIMEOUT]`: runs one property with one strategy through `veval check`. It writes a small `.sby` file and the result into `work/sizeN/runs/SPEC_TOP.LABEL.STRATEGY.ENGINE/`. `ENGINE=kind` (default) or `ENGINE=pdr`.
- `scripts/run_all.sh`: for every size, generates the netlist, runs every property with `deepest`, then with `top`.
- `scripts/collect.py`: reads all finished runs and writes `results.csv` and `sizes.csv`.

Check settings (same as the paper): SymbiYosys, `smtbmc` engine, Boolector, k-induction with k = 5, 10, 20, one hour per check.

## Things to know before you start

**Sizes.** Only 8, 16, 32 and 64 are used. Size 4 does not elaborate (the RTL needs `MLEN` larger than `BLEN`, which is 4). Sizes that are not a multiple of 4 were not tried.

**Netlist generation** (measured on our machine, AMD Threadripper 7970X):

| Size | Yosys time | Yosys memory | Netlist lines | Module instances |
|---|---|---|---|---|
| 8 | 33 s | 1.7 GB | 1.70 M | 2,225 |
| 16 | 58 s | 2.7 GB | 2.81 M | 4,330 |
| 32 | 107 s | 5.0 GB | 5.08 M | 8,794 |
| 64 | 207 s | 9.3 GB | 9.73 M | 18,232 |

**The properties work unchanged at other sizes.** We type-checked the decode properties against the size-16 netlist: all converted.

**Memory.** At size 8, the preparation steps of one run (lowering and job generation) use about 11 GB, and the model checker 6 to 8 GB at Deepest and about 22 GB at Top. Expect more at larger sizes; we have not measured size 32 and 64. Choose `JOBS` so that the runs fit in RAM. Start with `JOBS=1` for size 64.

**Time limit.** `LIMIT` is meant for the model checker. The tool only has one deadline for the whole command, which also covers lowering. So `run_all.sh` runs Deepest first, measures the preparation time, and gives the Top run `LIMIT` plus that preparation time. When you read the results, a Top run counts as a timeout if `engine_s` is at or above `LIMIT`, or if `status` is not a verdict and `capped` is true.

**Each run repeats lowering.** One `veval check` call does lowering again, even for the same size. At size 8 this is about 6 minutes per run. It is slow but simple. Do not try to share it between runs.

**What happened at size 8 in the paper's experiment** is in the `note` column of `properties.csv`. Your size-8 numbers should be close to these (same order of magnitude; the machine is different):

- 6 `read_orientation` properties: Deepest proved in about 45 to 50 s, Top proved in about 460 to 490 s.
- 6 decode properties with a counterexample: Deepest finds it in 15 to 40 s; Top reaches the one-hour limit.
- 2 decode properties without a counterexample: Deepest passes bounded model checking (the tool reports `unknown`, because k-induction does not close); Top reaches the one-hour limit.

The first group is the most important for the figure, because Top finishes at size 8 and we can watch it grow.

## Experiment 0: the headline run (do this first, before everything else)

One property, six sizes, Top and Deepest. This becomes a figure on the first pages of the paper, so it has priority over all other experiments here.

- Property: `plena_isa_chip_matrix.m_mm__read_orientation` (the only line of `properties-headline.csv`). Top proves it at sizes 8 and 16, so the figure can show how Top grows.
- Sizes: 8, 16, 32, 64, 128, 256.
- Engine: k-induction (`ENGINE=kind`, the default). Limit: one hour per check.
- One run at a time for sizes 64 and above (`JOBS=1`).

```bash
SIZES="8 16 32 64 128 256" JOBS=1 LIMIT=3600 PROPS=properties-headline.csv scripts/run_all.sh
python3 scripts/collect.py
```

For each size we need, for Top and for Deepest: the engine verdict, `engine_s` and `engine_peak_gb`. If a size cannot be done, we need to know exactly why: the netlist does not elaborate, the preparation runs out of memory, the check times out, or the check is stopped for memory. Each of these is a result for the figure. Follow the step-by-step procedure of experiment 3 for sizes 128 and 256 (netlist first, then one Deepest run, then one Top run).

**Protect the shared machine.** One Top check needs about 167 GiB at size 64 and will need much more at 128 and 256. The tool starts each step as its own systemd user service (`veval-check-*.service`), so a memory limit put on the calling shell or on a `systemd-run --scope` around the script may not apply to it. Check this once with a small run before relying on it. If it does not apply, watch the free memory during the large runs and stop the service (`systemctl --user stop 'veval-check-*'`) when the available memory falls below a floor that you choose (for example 100 GB). Record the peak that the run had reached when you stopped it.

If the one-hour limit stops Top at a size where memory was still fine, tell us; we may ask for one longer run at that size to see whether it finishes at all.

Report after each size, do not wait for the end.

## Experiment 1b: the size sweep on all chip-level properties

`properties.csv` has 14 properties; two of them were picked by hand from the 105 decode properties that have no counterexample. To avoid any selection, the paper should use **all 117 properties whose starting design is the whole chip**: the 6 `read_orientation` properties and the 111 decode properties. They are in `properties-chip-all.csv`.

```bash
SIZES="8 16 32 64" JOBS=<n> LIMIT=3600 PROPS=properties-chip-all.csv scripts/run_all.sh
```

Runs already finished for the 14 properties are skipped. This is 936 runs in total; the 111 decode Top runs take the full hour at every size, so plan for about 4 hours per size at 30 runs in parallel. Each check is single-threaded. At sizes 8 and 16 a Top check needs about 20 to 32 GB; measure one run at sizes 32 and 64 before choosing `JOBS` there. The machine is shared, so run with `nice` and leave cores for the other users.

## Experiment 3: sizes 128 and 256

Real deployments use arrays larger than 64. At size 64 one Top check already needs about 167 GiB. We want measured points beyond 64, to show what happens to Top at a realistic size while Deepest stays small. Any outcome is useful: Top finishing, Top timing out, or Top not fitting in memory.

Use the eight properties in `properties-large.csv` (the six `read_orientation` properties and two decode properties). Do one size at a time, 128 first.

For each size:

1. **Netlist.** `scripts/gen_netlist.sh 128`. It may fail (the RTL has constraints between parameters; size 4 fails for this reason), or take long. Size 64 took 207 s and 9.3 GB on our machine. If it fails, record the error and stop for this size. Do not change other parameters to make it pass without asking.
2. **One Deepest run first**, alone: `scripts/run_one.sh 128 plena_isa_chip_matrix m_mm__read_orientation deepest 20000`. This tells you how much memory and time the preparation (the analysis of the whole design) needs at this size. Read `lowering_peak_gb` and `lowering_s` from `results.csv`.
3. **One Top run**, alone: `scripts/run_one.sh 128 plena_isa_chip_matrix m_mm__read_orientation top 20000`. Protect the shared machine as described in experiment 0 (a scope limit may not reach the tool's own services, so watch the free memory and stop the run if needed). Record whether it finishes, times out, or is stopped for memory, and the peak memory.
4. Then the rest of the list, with `JOBS` chosen from the two measurements:
   `SIZES="128" JOBS=<n> LIMIT=3600 PROPS=properties-large.csv scripts/run_all.sh`
   and, for the decode properties, also `ENGINE=pdr`.

Report for each size: netlist time and size; preparation time and memory; for every run the engine verdict, `engine_s` and `engine_peak_gb`; and every failure with its reason. A run that is killed for memory is a result, not an error: write down the limit and the size.

Only go on to 256 if 128 produced a netlist and at least the Deepest runs worked.

## Experiment 2: the PDR engine on the decode properties

Do this after experiment 1 (the size sweep above) is running or done. It uses the same scripts with two more variables.

Why: with k-induction, 105 of the 111 decode properties only pass bounded model checking at the decoder; the proof does not close. In a pilot, one of them (`m_mm__decode_operands`) is **proved in 20 s** at the decoder with `abc pdr`. We want to know how many of the 111 are proved at the decoder with PDR, and whether the whole chip (Top) can do the same within one hour.

```bash
# all 111 decode properties, PDR, at size 8 (the paper's size)
SIZES="8" JOBS=4 LIMIT=3600 ENGINE=pdr PROPS=properties-decode-all.csv scripts/run_all.sh
python3 scripts/collect.py
```

If time allows, also run the 14 properties of `properties.csv` with `ENGINE=pdr` at all four sizes, so that the size figure can show both engines.

`results.csv` has an `engine` column (`kind` or `pdr`), so both experiments go into the same file.

## Reading the results: `status` and `engine_verdict`

`results.csv` has two verdict columns.

- `engine_verdict`: what the model checker returned (`proved`, `refuted`, ...). **Use this one, with `engine_s`, for the figures.**
- `status`: what the tool reports for the source property after its own bookkeeping.

They can differ. In our pilot, the size-16 Top run was `proved` by the model checker in 535 s, but `status` is `unknown`: the tool refused to accept the result because it could not match some constant port bindings (messages about `sigma_tie_N` in `result/check.json`). This did not happen at size 8. Report such cases as they are; do not try to fix them.

## Pilot results on our machine

See `PILOT.md` in this directory.
