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
3. **Check.** The module-level checks run with SymbiYosys. Results name the
   module and local property actually checked. The tool does not promote them
   to source-level conclusions or automatically check ancestors.

The former embedded EBMC commands (`prove`, `evaluate`, `transport --prove`,
`--validate-premises`, `--redeem`, and `check --inprocess-prove`) have been
removed. Use `veval lower` to generate reusable products, then `veval check`
or `consflow_check` to check them with SBY. Removed commands fail with a
migration message; they never silently become generation-only runs.

The bundled hw-cbmc frontend is still required for RTL elaboration and SVA
expressions. Shared SVA conversion lives in `src/frontend/sva/`; it is used by both
lowering and SBY. The separate EBMC executable adapter remains available for
external-engine jobs and regression comparisons; no EBMC model checker is
linked into `veval`.

## Repository layout

| Path | Content |
|---|---|
| [`src/`](src/README.md) | C++ tool; the linked guide explains every source file |
| `src/frontend/sva/` | shared SVA conversion, monitors, local variables and sampling checks |
| `third_party/` | bundled hw-cbmc (EBMC/CBMC) and SymbiYosys, with our patches; part of the build |
| `benchmark/` | designs and specifications: Coral NPU, PLENA, NVDLA, tiny-tpu |
| `benchmark/plena-scaling/` | PLENA scaling experiment (sizes 8 to 512) and its results |
| `test/` | unit and regression tests |
| `scripts/`, `artifact/` | current automation and retained experiment/report readers |
| `srcProof/` | Coq models of the method |
| `docs/` | archived documentation |

## Reading the code

Use [the source guide](src/README.md) for a file-by-file map. The main areas are
`frontend` (RTL and SVA), `lowering` (connections, rewriting and propagation),
`check` (local SBY checks), and `util` (command-line, storage and process support). Separate
research prototypes are in the local ignored `research-extras/` archive.
Tests live outside `src/`.

The retired embedded-solver implementation and dated N6–N9 campaign launchers
were removed on branch `clean`. Git history retains them. Existing frozen data
remain untouched. Source qualification, proof reuse and ancestor replay
helpers have been removed; historical campaigns need their frozen tool builds.

## Build

Native builds are supported on Linux and macOS. `make build` builds the
bundled hw-cbmc before configuring and building veval; no separate hw-cbmc
installation is required. Install the platform prerequisites below first.

On macOS, the native build supports `lower`, `check`, `consflow_check`,
`consflow_process`, `consflow_batch`, and property transport. Stages launched by `check` and
`lower` run in private sessions and clean up their session members, including
children that change process group. A child that deliberately starts a new
session is outside this cleanup boundary. macOS does not enforce aggregate
process-tree memory limits. Use `--memory 0` for `consflow_check` and
`consflow_batch prepare`. On Mac, batch concurrency is set by `--workers`.
The diagnostic experiment workflow (`prepare`, `run`, `report` and `tables`) uses `scripts/experiments/evaluate.sh` with `--memory 0`
on macOS. It also needs Python 3, jq, and the SQLite CLI. On Linux, ordinary
`lower`, `check`, and `consflow_check` use native child-process supervision;
they do not need systemd, a user D-Bus session, or root. Aggregate memory admission
and the HWMCC container runner require Linux.

On macOS, install the build tools and Spot with Homebrew:

```sh
brew install cmake bison flex openssl@3 spot yosys sby z3
make build
build/veval lower test/workflow/sby.sby --out /tmp/veval-lowered
build/veval check test/workflow/sby.sby --lowering /tmp/veval-lowered \
  --out /tmp/veval-check --strategy top --property p_clear_zeroes
build/veval sigma --top computed_unit test/tools/computed_unit.sv
build/veval transport test/tools/computed_unit.sv --top computed_unit \
  --placement split --out /tmp/veval-products --log /tmp/veval-log
```

The `.sby` path and output directories can contain spaces and Unicode. For
an RTL file whose path contains spaces, put the full path in an environment
variable and refer to that variable under a whitespace-free staging name.
SBY expands the variable after splitting the `[files]` entry.

```sh
export RTL_SOURCE="$PWD/RTL sources/design file.sv"
```

```ini
[files]
design.sv ${RTL_SOURCE}
```

Use `design.sv` in the `[script]` section. A completed lowering bundle can
be moved as a directory and opened with `consflow_check --bundle`.

Run `ctest --test-dir build --output-on-failure` after building. CTest
includes macOS session and Yosys integration checks on macOS, and native
process-tree checks on Linux. The optional HWMCC container tests still need
their separate container/cgroup environment. Spot is needed for property-to-automaton
conversion, including the transport example.
The macOS SBY adapter uses Z3; Linux retains its Boolector default.
Lowering uses symbolic rewriting without a solver. Several regression suites also use `boolector`, `iverilog` and `vvp` from OSS CAD Suite.
When using its solvers alongside Homebrew Yosys, keep Homebrew Yosys first
on PATH so the loaded plugins match the runtime.
The Yosys plugins are built against the development headers selected by
`yosys-config`; use the matching Yosys executable at runtime. The macOS tests
cover Homebrew Yosys 0.71 and OSS CAD Suite Yosys 0.67. The legacy Python
SBY adapter uses GNU time (`brew install gnu-time`). On macOS, use the
native SBY adapter for inherited-session cleanup.

Install these first; the repository does not contain them:

- for the bundled hw-cbmc: a C++17 compiler, GNU make, flex and bison 3.0 or
  newer (Apple's bison 2.3 is too old; Homebrew's works). These are the
  prerequisites of hw-cbmc itself: step 1 of
  [`third_party/hw-cbmc/COMPILING.md`](third_party/hw-cbmc/COMPILING.md) gives
  the package names for Debian/Ubuntu, Fedora and Amazon Linux. Its other
  steps (submodule, MiniSat download, `make`) are not needed: CBMC and MiniSat
  are already in the repository, and `make build` below builds hw-cbmc;
- for `veval` itself: CMake 3.16+ and the SQLite3 and OpenSSL development
  headers;
- for veval's Yosys plugins: the development headers matching the Yosys
  executable you will run. Put that installation's `yosys-config` on PATH.
  CMake uses `yosys-config --datdir` on both Linux and macOS. A Yosys binary
  without its development headers is insufficient; configuration stops
  with an explanation instead of silently omitting required plugins.

For a custom installation, configure with
`cmake -S . -B build -DVEVAL_YOSYS_INCLUDE=/path/to/yosys/include` before
`make build`. The directory must contain `kernel/yosys.h`.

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

Linux stages inherit the calling shell's environment, resource limits and
cgroup. The native supervisor reaps descendants even when they create new
process sessions, and cancels a stage if its caller dies. It uses `/proc`
and Linux child subreaping; the native solver runtime also uses pidfds.
`lower` and `check` add no internal memory cap. For `consflow_check`,
`--memory` is a soft limit on the sampled sum of descendant RSS plus swap,
checked every 50 ms. Shared pages can be counted more than once and brief
peaks can be missed. Receipts label this accounting explicitly. For a hard
kernel memory cap, run inside a resource-limited container or cgroup; the
native child processes inherit that cap. The optional competition/task
schedulers retain their separate Linux container/systemd requirements.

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
build/veval check test/workflow/discharge.sby prove --out experiment/my-check
```

Each property is checked at the deepest module that lowering reaches, and the
result is reported for that module, grouped under its source label. No source
verdict is inferred. Top-only properties are checked at Top. Useful options: `--strategy top`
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

## Third-party source licences

The imported RTL symbolic evaluator is in
[`src/frontend/rtl/HwCbmcVerilogSynthesis.cpp`](src/frontend/rtl/HwCbmcVerilogSynthesis.cpp).
Its author notices and complete BSD-3-Clause licence are retained alongside it.
The remaining hw-cbmc frontend uses the same licence. The pinned CBMC dependency
has a separate four-clause BSD licence, including its advertising acknowledgement.
See [source provenance](src/frontend/rtl/HwCbmcProvenance.md) and the original
[hw-cbmc](third_party/hw-cbmc/LICENSE) and
[CBMC](third_party/hw-cbmc/lib/cbmc/LICENSE) licence texts.

This product includes software developed by Daniel Kroening,
Edmund Clarke,
Computer Science Department, University of Oxford
Computer Science Department, Carnegie Mellon University
