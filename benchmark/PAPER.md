# Benchmark used in the paper

The paper checks 297 properties on the Coral NPU and 174 properties on PLENA.
This file says where each set is. Paths are relative to `benchmark/`.
All files are the exact inputs of the experiments in the paper.

## Coral NPU: 297 properties

| Set | Properties | Where |
|---|---:|---|
| Decoder | 227 | the entries listed in `coral-npu/spec/paper/decoder-selection.csv`, taken from `coral-npu/spec/systematic/coral_sys_dec_backend_shared_spec.sv` |
| Multiply-accumulate unit | 17 | `coral-npu/spec/paper/coral_sys_mac_backend_spec.sv` |
| RvvCore (chip level) | 53 | `coral-npu/spec/propagation/rvvcore_system_spec.sv` |

`coral-npu/spec/paper/decoder-excluded.csv` lists four decoder entries that were
left out because the rule itself was wrong.

## PLENA: 174 properties

| Set | Properties | Where |
|---|---:|---|
| Decoder, opcode group C | 14 | `plena-scaling/specs/plena_isa_chip_decode_c.sv` |
| Decoder, opcode group H | 6 | `plena-scaling/specs/plena_isa_chip_decode_h.sv` |
| Decoder, opcode group M | 27 | `plena-scaling/specs/plena_isa_chip_decode_m.sv` |
| Decoder, opcode group S | 34 | `plena-scaling/specs/plena_isa_chip_decode_s.sv` |
| Decoder, opcode group V | 30 | `plena-scaling/specs/plena_isa_chip_decode_v.sv` |
| Matrix instructions | 12 | `plena-scaling/specs/plena_isa_chip_matrix.sv` |
| Scalar integer and register files | 33 | `PLENA_full/spec/paper-datapath/plena_isa_scalar.sv` |
| Scalar floating point | 7 | `PLENA_full/spec/paper-datapath/plena_isa_scalar_fp12.sv` |
| Vector floating point | 11 | `PLENA_full/spec/paper-datapath/plena_isa_vector_fp12.sv` |

## Not part of the paper's numbers

- The other files under `coral-npu/spec/` and `PLENA_full/spec/` are earlier or
  larger rule sets.
- `PLENA_full/spec/csr-reset/` holds new PLENA rules for control registers and
  reset. They have not been checked yet.
- Netlists and experiment results are not stored in this repository.
