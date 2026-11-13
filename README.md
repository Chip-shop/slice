# veval

`veval` is the implementation of SpecLadder.

It takes a formal property written at one level of a SystemVerilog design, for
example an ISA rule on the whole chip, and restates the property at the modules
below. Each module can then be checked alone, on a much smaller model.

## How it works

1. **Read the design.** `veval` elaborates the RTL and reads, for each module
   instance, its port connections and its combinational logic.
2. **Lower the properties.** Each property moves down the hierarchy as far as
   its signals can be restated. The assumptions that reach the module move
   with it.
3. **Check.** The module-level checks run with SymbiYosys. A proof at a module
   proves the original property. A counterexample at a module is checked again
   at the parent.

## Repository layout

| Path | Content |
|---|---|
| `src/` | the tool (C++) |
| `third_party/` | bundled hw-cbmc (EBMC/CBMC) and SymbiYosys, with our patches; part of the build |
| `benchmark/` | designs and specifications: Coral NPU, PLENA, NVDLA, tiny-tpu |
| `benchmark/plena-scaling/` | PLENA scaling experiment (sizes 8 to 512) and its results |
| `test/` | unit and regression tests |
| `scripts/`, `artifact/` | experiment scripts |
| `srcProof/` | Coq models of the method |
| `docs/` | archived documentation |

## Build

**Linux only.** The tool uses Linux system calls to run and supervise the
checkers, so it does not compile on macOS or Windows; use a Linux machine, a
virtual machine or a Linux container there.

Install these first; the repository does not contain them:

- for the bundled hw-cbmc: a C++17 compiler, GNU make, flex and bison 3.0 or
  newer (Apple's bison 2.3 is too old; Homebrew's works). These are the
  prerequisites of hw-cbmc itself: step 1 of
  [`third_party/hw-cbmc/COMPILING.md`](third_party/hw-cbmc/COMPILING.md) gives
  the package names for Debian/Ubuntu, Fedora and Amazon Linux. Its other
  steps (submodule, MiniSat download, `make`) are not needed: CBMC and MiniSat
  are already in the repository, and `make build` below builds hw-cbmc;
- for `veval` itself: CMake 3.16+ and the SQLite3 and OpenSSL development
  headers.

On Ubuntu:

```sh
sudo apt-get install g++ flex bison make cmake libsqlite3-dev libssl-dev
```

Then, from the repository root:

```sh
make build
```

This one command builds the bundled hw-cbmc and then `veval`. Everything it
needs is in the repository; nothing is downloaded. `BUILD_JOBS=N` sets the
number of parallel jobs (default 8).
The binaries are `build/veval` and `third_party/hw-cbmc/src/ebmc/ebmc`.
Running checks also needs the OSS CAD Suite (Yosys, SymbiYosys, solvers).

**Use the bundled hw-cbmc.** `third_party/hw-cbmc/` is a copy of hw-cbmc
(commit `1a4ffdb`), CBMC (commit `7483d0d`) and MiniSat 2.2.1, with our patches;
see [`third_party/hw-cbmc/PROVENANCE.md`](third_party/hw-cbmc/PROVENANCE.md).
`veval` links against this copy. Another hw-cbmc or CBMC installation, or a
newer upstream version, cannot replace it.

`make build` runs these steps, which also work by hand:

```sh
make -C third_party/hw-cbmc/src -j8
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j8
```

## Run

The input is an ordinary SymbiYosys task file (`.sby`): the design files and the
properties, written at the top module.

**One command.** Lower the properties and check them:

```sh
build/veval check test/check/discharge.sby prove --out experiment/my-check
```

Each property is checked at the deepest module that lowering reaches, and the
result is reported for the original property. Useful options: `--strategy top`
checks the original property on the whole design (the baseline),
`--property LABEL` checks one property, `--resume` continues a stopped run.

**Two steps**, as in the experiments of the paper: lower once, then run the
checks from the stored result.

```sh
build/veval lower design.sby --out my-bundle
build/consflow_check --bundle my-bundle --out my-run --select deepest \
    --method kind --depths 5,10,20 --timeout 3600 --memory 120
```

The outcomes are in `my-run/results.csv`. `--select top` runs the baseline
checks, and `--method pdr` uses PDR.
`veval --help`, `veval check --help` and `consflow_check --help` list all
commands. `make test` runs the regression tests (needs Spot and the OSS CAD
Suite).

## Benchmarks

- **The benchmark of the paper** (297 Coral NPU and 174 PLENA properties):
  [`benchmark/PAPER.md`](benchmark/PAPER.md) lists every file.
- PLENA scaling experiment: `benchmark/plena-scaling/README.md`, results in
  `benchmark/plena-scaling/RESULTS-gala2.md`
- Older benchmark sets: `benchmark/BENCHMARK.md`

## More documentation

- Full reference (options, strategies, internals): [`REFERENCE.md`](REFERENCE.md)
- Experiment scripts: [`scripts/experiments/README-artifact.md`](scripts/experiments/README-artifact.md)

## Licence

Original work is under the BSD 3-clause licence ([`LICENSE`](LICENSE)).
`third_party/hw-cbmc` (EBMC/CBMC, BSD 3-clause) and `third_party/sby`
(SymbiYosys, ISC) keep their own licences.
