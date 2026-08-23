# Case Study: op119act Constraint Failure

## Overview
- **Benchmark**: op119act (RAND_GET_STATE, ACT engine)
- **VCF Result**: 8/9 proven, 1 falsified (`simd_unknown_9`)
- **Root Cause**: Validity SV references `instr_isa.neuron_engine` — a field that doesn't exist in the ISA struct type

## The Failing Constraint

### ISA constraint 9 (assume):
```
(instr_isa.rand_algorithm == LFSR && instr_isa.rand_generator == OUTPUT_CVT_LFSR 
 && instr_isa.neuron_engine == DVE && dst0_tensor_size == 32'h4)
|| ... (7 branches, each referencing neuron_engine)
```

### SIMD constraint 9 (assert) — partially translated:
```
(instr_simd...ucode_fields[231:224] == LFSR          ← translated (rand_algorithm)
 && instr_simd...ucode_fields[255:248] == OUTPUT_CVT  ← translated (rand_generator)
 && instr_isa.neuron_engine == DVE                     ← NOT translated
 && dst0_tensor_size == 32'h4)                         ← free variable (OK)
```

### VCF error:
```
Lint-[XMRE-L] Cross-module reference resolution error
  "instr_isa.neuron_engine" — cannot be resolved in 'ROOT.test_constraints'
```

## Root Cause: `neuron_engine` is Not a Field of the ISA Struct

The validity function declares:
```systemverilog
input NEURON_ISA_TPB_D4_RAND_STRUCT instr_isa;
```

But `NEURON_ISA_TPB_D4_RAND_STRUCT` (from `lib/tpb_isa_pkg.sv`) has these fields:
```
dst_mem_pattern, reserved2, num_active_channels, reserved1, dtype,
params[3:0], rand_generator, post_process, rand_num_steps, rand_algorithm,
events, header
```

**No `neuron_engine`.** It's also not in `NEURON_ISA_TPB_HEADER` or anywhere else in `tpb_isa_pkg.sv`.

The validity SV (`RAND_GET_STATE_119_act_validity.sv` line 110) references a non-existent field:
```systemverilog
assign var_41 = ... && (instr_isa.neuron_engine == NEURON_ISA_TPB_NEURON_ENGINE_DVE) && ...
                         ^^^^^^^^^^^^^^^^^^^^^^^^
                         NOT A FIELD OF NEURON_ISA_TPB_D4_RAND_STRUCT
```

This is an **upstream ISA2SV code generator bug**. VCF correctly rejects the invalid field access.

## Impact on Other Benchmarks
Need to check if same non-existent field references cause failures in:
- op2pe, op48dve, op120act, op120dve, op131dve, op132dve

## Fix Options
1. **Upstream fix**: Report to ISA2SV — validity should not reference `neuron_engine` on this struct
2. **ConsFlow workaround**: Detect invalid field accesses and exclude those constraints from proof