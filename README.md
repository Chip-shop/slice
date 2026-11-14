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

The required hw-cbmc frontend and CBMC expression libraries live under
`src/frontend/hw_cbmc` and `src/util/cbmc`, with their original licences. Shared SVA conversion lives in `src/frontend/sva/`; it is used by both
lowering and SBY. The separate EBMC executable adapter remains available for
external-engine jobs and regression comparisons; no EBMC model checker is
linked into `veval`.

## Repository layout

| Path | Content |
|---|---|
| [`src/`](src/README.md) | C++ tool; the linked guide explains every source file |
| `src/frontend/sva/` | shared SVA conversion, monitors, local variables and sampling checks |
| `src/frontend/hw_cbmc/`, `src/util/cbmc/` | imported Verilog frontend and expression libraries; no embedded model checker |
| `third_party/sby/` | retained SymbiYosys source |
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

### Docker (Linux x86-64)

The image builds the bundled frontend and veval from source. It includes
OSS CAD Suite **2025-06-04** (Yosys **0.53+81**, commit `c21cd300a`) and
Spot **2.15.1**. Yosys and the headers used to compile veval's plugins come
from the same installation. No host Yosys, Spot, or hw-cbmc installation is
needed.

```sh
docker build -t veval:clean .
docker run --rm veval:clean bash /opt/veval/smoke.sh
docker run --rm -it -v "$PWD:/work" -w /work veval:clean bash
```

Inside the image, `veval`, `consflow_check`, `yosys`, `sby`, and `ltl2tgba`
are on PATH. The smoke test lowers a small example and checks one property;
it does not run the benchmark suite. The final image contains the tools and
this example, without the repository's experiment data or host build files.
The image runs as UID 1000; a mounted output directory must be writable by
that user, or pass `--user "$(id -u):$(id -g)"` to `docker run`.

### Native build

Native builds are supported on Linux and macOS. `make build` builds the
imported frontend and veval together through CMake; no separate hw-cbmc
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

For the tested Linux setup, use [OSS CAD Suite 2025-06-04](https://github.com/YosysHQ/oss-cad-suite-build/releases/tag/2025-06-04):
Yosys 0.53+81, commit `c21cd300a`. Put its `bin` directory on PATH **before
building**, and keep it there when running. This pins the tested toolchain;
it is not a claim that every other Yosys version is unsupported. Changing
Yosys requires rebuilding the plugins against that installation's headers.
The Docker image builds on Ubuntu 22.04: its glibc matches the suite's
bundled glibc 2.35. Plugins built on a newer distribution may require libc
symbols absent from the suite; use the image or a native Yosys installation
whose libraries match your compiler environment.

```sh
export OSS_CAD_BIN=/path/to/oss-cad-suite/bin
export PATH="$OSS_CAD_BIN:$PATH"
yosys -V
yosys-config --datdir
```

Install these first; the repository does not contain them:

- for the imported frontend: a C++17 compiler, GNU make, flex and Bison 3.0+
  (use Homebrew Bison instead of Apple's older system version);
- for `veval` itself: CMake 3.16+ and the SQLite3 and OpenSSL development
  headers;
- for veval's Yosys plugins: the development headers matching the Yosys
  executable you will run. Put that installation's `yosys-config` on PATH.
  CMake uses `yosys-config --datdir` on both Linux and macOS. A Yosys binary
  without its development headers is insufficient; configuration stops
  with an explanation instead of silently omitting required plugins;
- for lowering and checking: Spot's `ltl2tgba` on PATH (the Docker image
  uses 2.15.1), plus Yosys and SymbiYosys. Checks also need the selected
  solver; the pinned OSS CAD Suite supplies these tools together.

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

This one command builds the imported sources, `veval`, helpers and tests.
Build sources are in the repository; runtime dependencies are installed separately. `BUILD_JOBS=N` sets the
number of parallel jobs (default 8).
The tool is `build/veval`; its helpers and plugins are also in `build/`.
The runtime dependencies above must remain on PATH after building.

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

The imported source subset keeps the existing frontend patches. CMake compiles it
directly, so changes no longer require a separate upstream Make build. The old
`third_party/hw-cbmc` tree and embedded EBMC executable are removed.

```sh
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j8
```

SAT is not used by lowering or monitor construction. A separate reference
encoder in `test/support/cbmc_solver` is linked only into SVA semantic tests.
The optional external-EBMC comparison can be enabled with
`-DVEVAL_REFERENCE_EBMC=/path/to/ebmc`; CMake reports when it is not configured.
Normal `lower` and SBY `check` do not require EBMC. The optional EBMC Job
adapter uses `EBMC_BINARY` or `ebmc` on PATH.

## Run

The input is an ordinary SymbiYosys task file (`.sby`): the design files and the
properties, written at the top module. Its script must name that module with
`prep -top TOP`. The `lower` and `check` inputs support module declarations;
SystemVerilog packages are rejected.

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
Imported hw-cbmc (BSD-3-Clause), CBMC (BSD-4-Clause), test-only MiniSat
(MIT), and `third_party/sby` (ISC) retain their own licences.

## Third-party source licences

The imported RTL symbolic evaluator is in
[`src/frontend/rtl/HwCbmcVerilogSynthesis.cpp`](src/frontend/rtl/HwCbmcVerilogSynthesis.cpp).
Its author notices and complete BSD-3-Clause licence are retained alongside it.
The remaining hw-cbmc frontend uses the same licence. The pinned CBMC dependency
has a separate four-clause BSD licence, including its advertising acknowledgement.
See [source provenance](src/frontend/rtl/HwCbmcProvenance.md) and the original
[hw-cbmc](src/frontend/hw_cbmc/LICENSE) and
[CBMC](src/util/cbmc/LICENSE) licence texts.

This product includes software developed by Daniel Kroening,
Edmund Clarke,
Computer Science Department, University of Oxford
Computer Science Department, Carnegie Mellon University
