# Case Study: op2pe Constraint Failure

## Overview
- **Benchmark**: op2pe (MATMUL, PE engine)
- **VCF Result**: 0/1 constraint proven, 1 falsified (`simd_data_type_1`) at depth=1

## Field Map Proof Results

Auto-generated `proof/field_map/` with 71 per-field assertions. Result: **40 proven, 31 falsified**.

### All 31 Falsified Field Translations

#### Category 1: `reserved` fields (12 falsified)
| ISA Field | Why Wrong |
|-----------|-----------|
| `reserved0[0]` | Wrong SIMD mapping |
| `reserved0[1]` | Wrong SIMD mapping |
| `reserved0[2]` | Wrong SIMD mapping |
| `reserved0[3]` | Wrong SIMD mapping |
| `reserved1[0]` | Wrong SIMD mapping |
| `reserved1[1]` | Wrong SIMD mapping |
| `reserved1[2]` | Wrong SIMD mapping |
| `reserved1[3]` | Wrong SIMD mapping |
| `reserved1[4]` | Wrong SIMD mapping |
| `reserved1[5]` | Wrong SIMD mapping |
| `reserved1[6]` | Wrong SIMD mapping |
| `reserved1[7]` | Wrong SIMD mapping |

#### Category 2: `dst_mem_pattern` ternary-dependent fields (10 falsified)
| ISA Field | Ternary Cond |
|-----------|-------------|
| `dst_mem_pattern.t.num_elem[0]` | `instr_isa[413] == 1'b1` |
| `dst_mem_pattern.t.num_elem[2]` | `instr_isa[413] == 1'b1` |
| `dst_mem_pattern.t.step_elem[0]` | `instr_isa[413] == 1'b1` |
| `dst_mem_pattern.t.step_elem[2]` | `instr_isa[413] == 1'b1` |
| `dst_mem_pattern.t.start_addr.addr_reg.reserved0[0]` | `instr_isa[413] == 1'b1` |
| `dst_mem_pattern.t.start_addr.addr_reg.reserved0[1]` | `instr_isa[413] == 1'b1` |
| `dst_mem_pattern.i.p.data_addr.addr_reg.reserved0[0]` | `instr_isa[413] == 1'b1` |
| `dst_mem_pattern.i.p.data_addr.addr_reg.reserved0[1]` | `instr_isa[413] == 1'b1` |
| `dst_mem_pattern.i.p.index_addr.addr_reg.reserved0[0]` | `instr_isa[413] == 1'b1` |
| `dst_mem_pattern.i.p.index_addr.addr_reg.reserved0[1]` | `instr_isa[413] == 1'b1` |

#### Category 3: `src_mem_pattern` ternary-dependent fields (9 falsified)
| ISA Field | Ternary Cond |
|-----------|-------------|
| `src_mem_pattern.t.num_elem[0]` | `instr_isa[157] == 1'b1` |
| `src_mem_pattern.t.num_elem[2]` | `instr_isa[157] == 1'b1` |
| `src_mem_pattern.t.step_elem[0]` | `instr_isa[157] == 1'b1` |
| `src_mem_pattern.t.start_addr.addr_reg.reserved0[0]` | `instr_isa[157] == 1'b1` |
| `src_mem_pattern.t.start_addr.addr_reg.reserved0[1]` | `instr_isa[157] == 1'b1` |
| `src_mem_pattern.i.p.data_addr.addr_reg.reserved0[0]` | `instr_isa[157] == 1'b1` |
| `src_mem_pattern.i.p.data_addr.addr_reg.reserved0[1]` | `instr_isa[157] == 1'b1` |
| `src_mem_pattern.i.p.index_addr.addr_reg.reserved0[0]` | `instr_isa[157] == 1'b1` |
| `src_mem_pattern.i.p.index_addr.addr_reg.reserved0[1]` | `instr_isa[157] == 1'b1` |

## Analysis

Two types of translation bugs:

### Bug A: `reserved` array fields — wrong SIMD mapping
The translator maps `instr_isa.reserved0[N]` and `instr_isa.reserved1[N]` to incorrect SIMD bit ranges. The reverse map (38/38 proven) is correct, but the translator's field resolution picks the wrong entry.

### Bug B: Ternary fields with wrong condition application
Fields inside `src_mem_pattern` and `dst_mem_pattern` that go through ternary decode paths. The `_get_ternary_condition()` finds a ternary entry but the SIMD bit range it maps to may be wrong (ternary true branch vs false branch vs direct path confusion).

## Root Cause

The translator's `translate()` → `_resolve_target_field()` pipeline doesn't correctly handle:
1. **Array element fields** (`reserved0[N]`, `reserved1[N]`) — may resolve to wrong sub-field
2. **Union overlay fields** — when `.t` (tensor) and `.i.p` (indirect) share the same ISA bits, the translator may pick the wrong reverse map entry

The reverse_map proof (38/38 proven) shows the underlying mapping data is correct. The bug is in how the translator selects and resolves entries from the reverse map.

## Files
- `result/op2pe/proof/field_map/test_field_map.sv` — 71 auto-generated assertions
- `result/op2pe/proof/field_map/vcf.log` — 40 proven, 31 falsified