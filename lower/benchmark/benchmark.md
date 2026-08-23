# Benchmark Status

## Summary

| Status | Count |
|--------|-------|
| Total benchmarks (opcode×engine) | 76 |
| Generated (pipeline ran) | 76 |
| Fully proven (map + rev + constraints) | 51 |
| Constraint failures | 20 |
| N/A (no validity file) | 5 |

## Known Limitations

1. ternary: Ternary-dependent mapping (op2pe, op48dve)
2. partial-translation: Partially translated constraints (op119act/dve, op120act/dve)
3. Union overlay (op131dve, op132dve)

## Benchmarks

| Pipeline ID | Opcode | Op Name | Engine | Mapping | Reverse Map | Constraints |
|-------------|--------|---------|--------|---------|-------------|-------------|
| op1pe | 1 | LDWEIGHTS | pe | ✅ 23/23 | ✅ 33/33 | ✅ 15/15 |
| op2pe | 2 | MATMUL | pe | ✅ 23/23 | ✅ 38/38 | ❌ 0/1 (ternary) |
| op6pe | 6 | LDTAGS | pe | ✅ 23/23 | ✅ 29/29 | ✅ 11/11 |
| op9pe | 9 | LDWEIGHTS_MX | pe | ✅ 23/23 | ✅ 21/21 | N/A |
| op10pe | 10 | MATMUL_MX | pe | ✅ 23/23 | ✅ 28/28 | N/A |
| op33act | 33 | ACTIVATE | act | ✅ 23/23 | ✅ 33/33 | ✅ 20/20 |
| op34act | 34 | ACTIVATE_QUANTIZE | act | ✅ 23/23 | ✅ 33/33 | ✅ 15/15 |
| op35act | 35 | ACTIVATION_TABLE_LOAD | act | ✅ 23/23 | ✅ 19/19 | ✅ 6/6 |
| op36act | 36 | ACTIVATION_READ_ACCUMULATOR | act | ✅ 23/23 | ✅ 19/19 | ✅ 9/9 |
| op37act | 37 | ACTIVATE2 | act | ✅ 23/23 | ✅ 33/33 | ✅ 12/12 |
| op48dve | 48 | EXPONENTIAL | dve | ✅ 23/23 | ✅ 12/12 | ❌ 14/15 (ternary) |
| op65dve | 65 | TENSOR_TENSOR_ARITH_OP | dve | ✅ 23/23 | ✅ 32/32 | ✅ 20/20 |
| op66dve | 66 | TENSOR_REDUCE_ARITH_OP | dve | ✅ 23/23 | ✅ 32/32 | ✅ 2/2 |
| op67act | 67 | TENSOR_SCALAR_ARITH_OP | act | ✅ 23/23 | ✅ 33/33 | ✅ 2/2 |
| op67dve | 67 | TENSOR_SCALAR_ARITH_OP | dve | ✅ 23/23 | ✅ 32/32 | ✅ 19/19 |
| op68act | 68 | TENSOR_SCALAR_PTR_ARITH_OP | act | ✅ 23/23 | ✅ 31/31 | ✅ 18/18 |
| op69dve | 69 | POOL | dve | ✅ 23/23 | ✅ 32/32 | ✅ 12/12 |
| op70act | 70 | COPY | act | ✅ 23/23 | ✅ 32/32 | ✅ 17/17 |
| op70dve | 70 | COPY | dve | ✅ 23/23 | ✅ 32/32 | ✅ 17/17 |
| op71act | 71 | CAST | act | ✅ 23/23 | ✅ 32/32 | ✅ 16/16 |
| op71dve | 71 | CAST | dve | ✅ 23/23 | ✅ 32/32 | ✅ 16/16 |
| op72dve | 72 | RECIPROCAL | dve | ✅ 23/23 | ✅ 32/32 | ✅ 16/16 |
| op73dve | 73 | MEMSET | dve | ✅ 23/23 | ✅ 37/37 | ✅ 9/9 |
| op77dve | 77 | RNG | dve | ✅ 23/23 | ✅ 37/37 | ✅ 9/9 |
| op78dve | 78 | TENSOR_CUMULATIVE_ARITH_OP | dve | ✅ 23/23 | ✅ 32/32 | ✅ 17/17 |
| op81dve | 81 | TENSOR_TENSOR_BITVEC_OP | dve | ✅ 23/23 | ✅ 32/32 | ✅ 23/23 |
| op82dve | 82 | TENSOR_REDUCE_BITVEC_OP | dve | ✅ 23/23 | ✅ 32/32 | ✅ 2/2 |
| op83dve | 83 | TENSOR_SCALAR_BITVEC_OP | dve | ✅ 23/23 | ✅ 33/33 | ✅ 20/20 |
| op94dve | 94 | TENSOR_CUMULATIVE_BITVEC_OP | dve | ✅ 23/23 | ✅ 32/32 | ✅ 18/18 |
| op100dve | 100 | BATCH_NORM_PARAM_LOAD | dve | ✅ 23/23 | ✅ 18/18 | ✅ 11/11 |
| op101dve | 101 | BATCH_NORM_BACK_PROP | dve | ✅ 23/23 | ✅ 32/32 | ✅ 19/19 |
| op106dve | 106 | STREAM_SHUFFLE | dve | ✅ 23/23 | ✅ 32/32 | ✅ 18/18 |
| op107dve | 107 | STREAM_TRANSPOSE | dve | ✅ 23/23 | ✅ 18/18 | ✅ 19/19 |
| op112dve | 112 | TENSOR_SCALAR_IMM_LD_ARITH | dve | ✅ 23/23 | ✅ 18/18 | ✅ 8/8 |
| op113dve | 113 | TENSOR_SCALAR_IMM_LD_BITVEC | dve | ✅ 23/23 | ✅ 18/18 | ✅ 8/8 |
| op114dve | 114 | COPY_PREDICATED | dve | ✅ 23/23 | ✅ 18/18 | ✅ 19/19 |
| op119act | 119 | RAND_GET_STATE | act | ✅ 23/23 | ✅ 25/25 | ❌ 8/9 (partial-translation) |
| op119dve | 119 | RAND_GET_STATE | dve | ✅ 23/23 | ✅ 18/18 | ❌ 8/9 (partial-translation) |
| op120act | 120 | RAND_SET_STATE | act | ✅ 23/23 | ✅ 19/19 | ❌ 5/6 (partial-translation) |
| op120dve | 120 | RAND_SET_STATE | dve | ✅ 23/23 | ✅ 18/18 | ❌ 5/6 (partial-translation) |
| op131dve | 131 | TRANSPOSE_TENSOR_REDUCE_ARITH_OP | dve | ✅ 23/23 | ✅ 32/32 | ❌ 4/5 (union) |
| op132dve | 132 | TRANSPOSE_TENSOR_REDUCE_BITVEC_OP | dve | ✅ 23/23 | ✅ 32/32 | ❌ 4/5 (union) |
| op142dve | 142 | BATCH_NORM_PARAM_LOAD2 | dve | ✅ 23/23 | ✅ 26/26 | ✅ 12/12 |
| op147dve | 147 | TRANSPOSE_TENSOR_SCALAR_ARITH_OP | dve | ✅ 23/23 | ✅ 32/32 | ✅ 20/20 |
| op152dve | 152 | TENSOR_SCALAR_SELECT | dve | ✅ 23/23 | ✅ 18/18 | ✅ 14/14 |
| op159act | 159 | ENGINE_NOP | act | ✅ 23/23 | ✅ 18/18 | ✅ 3/3 |
| op159dve | 159 | ENGINE_NOP | dve | ✅ 23/23 | ✅ 18/18 | ✅ 3/3 |
| op159pe | 159 | ENGINE_NOP | pe | ✅ 23/23 | ✅ 18/18 | ✅ 3/3 |
| op161act | 161 | HALT | act | ✅ 23/23 | ✅ 18/18 | ❌ 5/6 |
| op161dve | 161 | HALT | dve | ✅ 23/23 | ✅ 18/18 | ❌ 5/6 |
| op161pe | 161 | HALT | pe | ✅ 23/23 | ✅ 18/18 | ❌ 5/6 |
| op162act | 162 | DRAIN | act | ✅ 23/23 | ✅ 18/18 | ❌ 6/7 |
| op162dve | 162 | DRAIN | dve | ✅ 23/23 | ✅ 18/18 | ❌ 6/7 |
| op162pe | 162 | DRAIN | pe | ✅ 23/23 | ✅ 18/18 | ❌ 6/7 |
| op165act | 165 | WRITE | act | ✅ 23/23 | ✅ 18/18 | ❌ 2/4 |
| op165dve | 165 | WRITE | dve | ✅ 23/23 | ✅ 18/18 | ❌ 2/4 |
| op165pe | 165 | WRITE | pe | ✅ 23/23 | ✅ 18/18 | ❌ 2/4 |
| op167act | 167 | MOVE | act | ✅ 23/23 | ✅ 18/18 | ❌ 9/13 |
| op167dve | 167 | MOVE | dve | ✅ 23/23 | ✅ 18/18 | ❌ 9/13 |
| op167pe | 167 | MOVE | pe | ✅ 23/23 | ✅ 18/18 | ❌ 9/13 |
| op170act | 170 | TENSOR_LOAD | act | ✅ 23/23 | ✅ 18/18 | ✅ 6/6 |
| op170dve | 170 | TENSOR_LOAD | dve | ✅ 23/23 | ✅ 18/18 | ✅ 6/6 |
| op170pe | 170 | TENSOR_LOAD | pe | ✅ 23/23 | ✅ 18/18 | ✅ 6/6 |
| op171act | 171 | TENSOR_STORE | act | ✅ 23/23 | ✅ 18/18 | ✅ 6/6 |
| op171dve | 171 | TENSOR_STORE | dve | ✅ 23/23 | ✅ 18/18 | ✅ 6/6 |
| op171pe | 171 | TENSOR_STORE | pe | ✅ 23/23 | ✅ 18/18 | ✅ 6/6 |
| op177act | 177 | SET_ORDERING_MODE | act | ✅ 23/23 | ✅ 18/18 | ✅ 3/3 |
| op177dve | 177 | SET_ORDERING_MODE | dve | ✅ 23/23 | ✅ 18/18 | ✅ 3/3 |
| op177pe | 177 | SET_ORDERING_MODE | pe | ✅ 23/23 | ✅ 18/18 | ✅ 3/3 |
| op178act | 178 | MOVE_SHAPE | act | ✅ 23/23 | ✅ 18/18 | ✅ 8/8 |
| op178dve | 178 | MOVE_SHAPE | dve | ✅ 23/23 | ✅ 18/18 | ✅ 8/8 |
| op178pe | 178 | MOVE_SHAPE | pe | ✅ 23/23 | ✅ 18/18 | ✅ 8/8 |
| op224dve | 224 | SPARSITY_COMPRESS | dve | ✅ 23/23 | ✅ 30/30 | N/A |
| op225dve | 225 | SPARSITY_COMPRESS_TAG | dve | ✅ 23/23 | ✅ 19/19 | N/A |
| op226dve | 226 | RAND2 | dve | ✅ 23/23 | ✅ 23/23 | ✅ 10/10 |
| op227dve | 227 | QUANTIZE_MX | dve | ✅ 23/23 | ✅ 19/19 | N/A |
