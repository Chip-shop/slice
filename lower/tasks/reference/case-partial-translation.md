# Case: Partially Translated Constraints

## Summary
`translate_constraint()` counts a constraint as "successfully translated" if **any** field translates, even when other fields fail. This means `instr_isa.*` references leak into SIMD constraint assertions. The translator summary is misleading (reports 100% success when output still contains ISA references).

## Example (op119act)
**Translator reports:** `9/9 successful (100.0%)`

**ISA constraint 7:**
```
instr_isa.params[0].u32_param == 32'h0 && instr_isa.params[1].u32_param == 32'h0 
&& instr_isa.post_process == 32'h0 && instr_isa.params[2].u32_param == 32'h0 
&& instr_isa.rand_num_steps == 32'h0 && instr_isa.params[3].u32_param == 32'h0
```

**SIMD constraint 7 (output):**
```
instr_isa.params[0].u32_param == 32'h0         ← NOT translated
&& instr_isa.params[1].u32_param == 32'h0      ← NOT translated
&& instr_simd...ucode_fields[247:240] == 32'h0 ← translated (was post_process)
&& instr_isa.params[2].u32_param == 32'h0      ← NOT translated
&& instr_simd...ucode_fields[239:232] == 32'h0 ← translated (was rand_num_steps)
&& instr_isa.params[3].u32_param == 32'h0      ← NOT translated
```

Only 2 of 6 terms were translated, but the constraint is counted as "successful."

## Root Cause
In `src/analyzer/translator.py::translate_constraint()`:
- When `translate()` returns `None` for a field, the original ISA reference is left in place
- If `translation_count > 0` (any field translated), the whole constraint is returned as successful
- No tracking of how many fields failed vs succeeded within a single constraint

## Affected Benchmarks
Contains `instr_isa.*` in `simd_constraints.txt`:
- op119act, op119dve: `instr_isa.neuron_engine`, `instr_isa.params[N].u32_param`
- op120act, op120dve: `instr_isa.neuron_engine`

## Fix
- Track per-field success/failure within each constraint
- Report partial translations accurately (e.g., "4/6 fields translated")
- Mark partially-translated constraints in metadata

## Priority
**Low** — the untranslated references are not the root cause of the proof failures.