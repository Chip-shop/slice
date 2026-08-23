# SBY Backend Support for Generated Proofs

**Status:** Open
**Affects:** [src/generator/vcf_generator.py](../../src/generator/vcf_generator.py), [Config.yaml](../../Config.yaml), [Makefile](../../Makefile)

## Motivation

The proof generator currently emits VC Formal (Synopsys) artifacts only —
`run.tcl` + a `Makefile` that calls `vcf -f run.tcl`. VCF is proprietary and
license-server bound. After moving the project to a new server (no Synopsys
tools, no `module load synopsys/vc_static`), there is no way to actually
*run* the generated proofs.

Add a parallel backend that emits **SymbiYosys (SBY)** artifacts so the
proofs can be run with the open-source YosysHQ formal flow inside the
existing Docker image (just install `yosys` + `sby` + a backend solver
like `z3` or `boolector`).

## Scope

For each of the four proof directories already produced
(`proof/{map,reverse_map,constraints,field_map}/`), additionally emit:

1. **`<name>.sby`** — SBY task file. Minimal shape:
   ```
   [tasks]
   prove

   [options]
   prove: mode prove
   prove: depth 1

   [engines]
   prove: smtbmc z3

   [script]
   read -formal <pkg files...>
   read -formal test_<name>.sv
   prep -top test_<name>

   [files]
   test_<name>.sv
   <pkg files copied or symlinked in>
   ```

2. **Makefile target** — add `sby` alongside the existing `run` target:
   ```
   sby:
       sby -f <name>.sby
   ```

3. **Driver flag** — `--backend {vcf,sby,both}` in [main.py](../../main.py),
   defaulting to `both`. Plumb into `VCFGenerator` (rename to
   `ProofGenerator`?) so the backend choice is per-run, not global.

## Design Notes

- Yosys's SV frontend is a strict subset of what slang accepts. The
  generated `test_*.sv` files use `assume property`/`assert property` —
  those are supported. The decoder/validity SV under
  [benchmark/](../../benchmark/) and [lib/](../../lib/) may not be —
  Yosys often chokes on `function automatic` returning packed structs,
  `union packed`, and complex `typedef` chains. Expect to either:
  - run Yosys with `read_verilog -sv -formal` and hope, or
  - preprocess via `sv2v` (already a YosysHQ tool) before `read`.
  Pick one early; the toy benchmark
  ([benchmark/demo/demo_decode.sv](../../benchmark/demo/demo_decode.sv))
  is a good sanity check since it's pure bit-slice SV with no structs.

- The four proofs differ in what they elaborate. `proof/map/` and
  `proof/reverse_map/` only need the decoder + lib pkgs.
  `proof/constraints/` additionally needs the validity function.
  Same dependency graph as VCF — reuse the lib_files / decoder_file
  resolution logic in `_write_tcl()`.

- Clock/reset: VCF's `create_clock clk -period 100` doesn't translate.
  In SBY's `prove` mode the proofs are combinational w.r.t. the input
  ISA word, so no clock is needed. Confirm with a dry run on
  `proof/map/` for the demo benchmark first.

## Acceptance

1. `python3 main.py demo` produces `proof/<name>/<name>.sby` alongside
   `run.tcl` for all four proof dirs.
2. From inside the container:
   `cd result/demo/proof/map && make sby` exits 0 and prints
   `PASSED` for every assertion (the demo decoder is straight bit
   copies — should be trivially provable).
3. The `sby` and `vcf` targets coexist in the generated Makefile;
   neither breaks the other.
4. Update [Dockerfile](../../Dockerfile) to install `yosys`, `sby`,
   `z3` (apt packages on Debian bookworm: `yosys`, `yosys-dev`,
   `python3-click` for sby — sby itself is pip/install from source).
5. Add a row to [tasks/History.md](../History.md) on completion.

## Out of Scope

- Replacing VCF emission. Both backends should be available.
- Proving anything currently broken in VCF (ternary implication,
  partial translation — those are tracked separately in
  [tasks/left/Task.md](../left/Task.md)).
