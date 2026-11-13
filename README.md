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
| `third_party/` | EBMC/CBMC front end and SymbiYosys, with our patches |
| `benchmark/` | designs and specifications: Coral NPU, PLENA, NVDLA, tiny-tpu |
| `benchmark/plena-scaling/` | PLENA scaling experiment (sizes 8 to 512) and its results |
| `test/` | unit and regression tests |
| `scripts/`, `artifact/` | experiment scripts |
| `srcProof/` | Coq models of the method |
| `docs/` | archived documentation |

## Build

Needs a C++17 compiler, CMake 3.16+, SQLite3 and OpenSSL headers, flex, bison,
GNU make, curl and patch.

```sh
make -C third_party/hw-cbmc/lib/cbmc/src minisat2-download
make -C third_party/hw-cbmc/src -j2
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j2
```

The binaries are `build/veval` and `third_party/hw-cbmc/src/ebmc/ebmc`.
Running checks also needs the OSS CAD Suite (Yosys, SymbiYosys, solvers).

## Run

Check one SymbiYosys task with lowering:

```sh
build/veval check test/check/discharge.sby prove --out experiment/my-check
```

`veval lower` runs only the lowering step and stores the result for later
checks. `make test` runs the regression tests (needs Spot and the OSS CAD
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
