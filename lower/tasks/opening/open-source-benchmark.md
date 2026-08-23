# Open-Source Large Benchmark

**Status:** Open
**Affects:** [benchmark/public/](../../benchmark/public/), [Config.yaml](../../Config.yaml),
[tasks/History.md](../History.md), public releasability of the tool

## Motivation

ConsFlow's original benchmark suite ([benchmark.md](../../benchmark/benchmark.md) —
76 opcodes across PE/ACT/DVE) is Amazon-proprietary and cannot be
distributed. On this checkout only [benchmark/public/demo/](../../benchmark/public/demo/)
remains — 6 components, 5 atomic constraints. That is enough to prove the
pipeline runs, but **not** enough to:

- stress-test the analyzer on realistic decode complexity (ternary
  implication, union overlays, partial translation — all three known
  limitations in [tasks/left/Task.md](../left/Task.md) are triggered only
  by the proprietary benchmarks);
- demonstrate the tool externally (papers, talks, open-source release);
- validate that the SBY backend ([sby-support.md](sby-support.md)) scales
  past trivial combinational cases.

Find a real, permissively-licensed SV codebase with a non-trivial
instruction decoder, port it into `benchmark/public/`, and wire it into
[Config.yaml](../../Config.yaml).

## Candidate Survey

Rank before picking — don't grab the first one.

| Candidate | License | HDL | Decode style | Fit for ConsFlow |
|---|---|---|---|---|
| **lowRISC Ibex** ([github.com/lowRISC/ibex](https://github.com/lowRISC/ibex)) | Apache-2.0 | SystemVerilog | `ibex_decoder.sv` — single function, instr[31:0] → control bundle | Strong. Pure SV, active formal work already exists. |
| **CVA6 / Ariane** ([github.com/openhwgroup/cva6](https://github.com/openhwgroup/cva6)) | Solderpad | SystemVerilog | `decoder.sv` — larger, RV64GC | Strong but heavier. Good stress test. |
| **NVDLA** ([github.com/nvdla/hw](https://github.com/nvdla/hw)) | NVIDIA open HW license | Verilog + SV | CSB command decode | Closest *domain match* (ML accel, ISA→datapath) but non-standard license. |
| **VeeR EH1/EH2** ([github.com/chipsalliance/Cores-VeeR-EH1](https://github.com/chipsalliance/Cores-VeeR-EH1)) | Apache-2.0 | SystemVerilog | `dec_decode_ctl.sv` | Solid middle ground. |
| **SERV** ([github.com/olofk/serv](https://github.com/olofk/serv)) | ISC | Verilog (no SV) | bit-serial, unusual shape | Too small and not SV-idiomatic. Skip. |
| **Gemmini** ([github.com/ucb-bar/gemmini](https://github.com/ucb-bar/gemmini)) | BSD | Chisel → Verilog | Generated, no SV source | Domain match (ML accel) but Chisel output may defeat pyslang struct parsing. |

Start with **Ibex** (recommended): smallest real-world decoder, single
SV file, matches pyslang well, and its RISC-V validity constraints are
textbook (e.g. `opcode ∈ RV32I`, reserved-bits-zero for specific formats,
`rd ≠ 0` for `JAL`, etc.).

## Scope

1. Pick one candidate from the table above and justify in this file.
2. Vendor the decoder SV file(s) under
   `benchmark/public/<name>/<name>_decode.sv`.
   Don't import the whole core — only the files transitively needed to
   parse the decoder function. For Ibex that's `ibex_pkg.sv` plus
   `ibex_decoder.sv`.
3. Write a validity function `<name>_validity.sv` by hand, encoding the
   ISA's legality constraints (for RISC-V: opcode map per spec Table 24.1).
   This is the real work — the decoder is free; the validity has to
   come from the ISA manual.
4. Add the benchmark to [Config.yaml](../../Config.yaml) under
   `benchmarks:` and confirm `python3 main.py <name>` completes without
   crashing. Expect partial failures — that's data, not a blocker.
5. Write a short results note in [tasks/History.md](../History.md):
   component count, reverse-map entries, constraint count, how many
   translated successfully, which of the three known limitations fired.

## Acceptance

- `benchmark/public/<name>/` contains decoder + validity + a short README
  explaining ISA scope (e.g. "RV32I subset, no FENCE, no SYSTEM").
- `python3 main.py <name>` writes `result/<name>/summary.txt`.
- At least one non-trivial constraint translates successfully
  (demonstrates end-to-end works beyond the toy).
- License compliance: upstream LICENSE file preserved under
  `benchmark/public/<name>/LICENSE`, with SPDX headers on modified files.
- Size target: ≥ 20 forward-map components, ≥ 10 ISA atomic constraints —
  roughly Ibex-decoder scale. Smaller than that and the tool isn't being
  exercised.

## Out of Scope

- Porting the full core. Only the decoder surface is needed. The rest
  of the pipeline (ALU, LSU, register file) is irrelevant to ConsFlow.
- Proving the translated SIMD constraints in SBY/VCF. That's the
  [sby-support.md](sby-support.md) task. This task lands at "pipeline
  completes, output files exist."
- Fixing any of the three known limitations the new benchmark exposes —
  those are tracked separately in [tasks/left/Task.md](../left/Task.md).
