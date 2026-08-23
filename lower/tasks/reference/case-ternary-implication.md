# Case: Ternary Mapping Constraint Falsification

## Status: 🟡 PLAN READY — awaiting implementation

## Summary

- **Affected opcodes**: op48dve (EXPONENTIAL), op2pe (MATMUL)
- **Symptom**: `simd_data_type_6` falsified at depth=1 (op48dve: 14/15 proven, 1 falsified; op2pe: 0/1 proven)
- **Root Cause**: Constraints reference ISA fields that pass through ternary decoder logic (e.g., `format_tensor`). The translated SIMD constraint is unconditional, but the decoder's ternary branches mean the SIMD bits only equal the ISA bits under specific conditions. Free inputs (`src0_tensor_size`, `dst0_tensor_size`) let the formal tool falsify.
- **Fix**: Wrap ternary-dependent constraint assertions in SVA implication: `condition |-> body`

---

## Architecture Understanding

### The Decoder Pipeline

```
ISA instruction (512 bits: instr_isa)
    │
    ├── apply_meta_to_ENG_REG0(instr_isa, pc, meta)
    │       └── format_tensor(rd0, rd0_tt)    ← ternary: is_indirect ? t : (is_dragonfish ? ... : cast_to_4d)
    │       └── format_tensor(rd1, rd1_tt)    ← ternary
    │       └── format_tensor(wr, wr_tt)      ← ternary
    │       └── imm_calc(INS_REG, ctrl)       ← ternary: ctrl[6] ? indirect_data : {26'b0, ctrl[5:0]}
    │       └── result → instr_simd[1023:0]
    │
    └── instr_simd[1535:1024] = instr_isa[511:0]    ← PASSTHROUGH (direct copy)
```

### What the Reverse Map Looks Like (op48dve)

```
Source ISA bits         →  SIMD position       Type
─────────────────────────────────────────────────────
instr_isa[511:0]        →  simd[1535:1024]     IndexOpExpr (passthrough, 512 bits)
instr_isa[255:240]      →  simd[943:928]       TernaryOpExpr (format_tensor false branch, 16 bits)
instr_isa[255:240]      →  simd[xxx:yyy]       TernaryOpExpr (format_tensor true branch, 16 bits)
instr_isa[7:0]          →  simd[1031:1024]     IndexOpExpr (passthrough sub-range)
...
```

### The Conflict

A field like `instr_isa.src_mem_pattern.t.num_elem[0]` (bits [255:240]) has **two** mapping paths:
1. **Passthrough** (512-bit, IndexOpExpr): `instr_isa[255:240]` → `instr_simd[1279:1264]`
2. **Ternary** (16-bit, TernaryOpExpr): `instr_isa[255:240]` → `instr_simd[943:928]` (when ternary condition is true/false)

Current `_read_reverse_map()` prefers non-ternary entries, so the constraint body uses passthrough positions.
But the formal tool can choose decoder inputs such that the ternary branch produces different values from the passthrough — causing falsification.

### Why Implication Fixes This

The passthrough `instr_simd[1535:1024] = instr_isa[511:0]` is always true (unconditional).
The ternary branch `instr_simd[943:928] = instr_isa[255:240]` is only true when the branch condition holds.

By keeping the body translation through passthrough (which is always correct) and adding the ternary condition as a guard, we get:

```systemverilog
// Before (falsified):
simd_data_type_6: assert property (@(posedge clk) instr_simd[1279:1264] >= 32'h1);

// After (correct):
simd_data_type_6: assert property (@(posedge clk) 
    instr_simd[1181] == 1'b1 |-> instr_simd[1279:1264] >= 32'h1);
```

The condition bit itself is also in the passthrough range (`instr_isa[157]` → `instr_simd[1024+157]` = `instr_simd[1181]`), so it's consistent.

---

## Fix Design: Option A (Passthrough Body + Ternary Condition Guard)

### Decision: Option A vs Option B

| | Option A: Implication | Option B: Constrain free inputs |
|---|---|---|
| Approach | `cond \|-> body` | Add `assume` tying free inputs to decoder output |
| Complexity | Moderate — 3 files touched | High — need to reverse-engineer decoder expressions |
| Correctness | Sound — only asserts when branch active | Sound but fragile — expression must match exactly |
| Generality | Works for any ternary | Specific to each free input |

**We choose Option A.**

---

## Implementation Plan

### Task 1: Translate Ternary Conditions to SIMD Domain

**File**: `src/analyzer/mappings.py` — `MappingRelation`

**Problem**: The `ternary_condition` stored in reverse map entries is in ISA domain (e.g., `instr_isa[157] == 1'b1`). For the constraint assertion to be self-contained in SIMD domain, the condition must be translated.

**Solution**: After `_build_reverse_table()` completes, add a second pass `_translate_ternary_conditions()` that:

1. Iterates all reverse map entries where `type == 'TernaryOpExpr'`
2. Extracts the ISA bit references from the condition string (e.g., `instr_isa[157]`)
3. Translates each ISA bit to SIMD using `_read_reverse_map_direct_only()` — a variant that only considers non-ternary (IndexOpExpr) entries to avoid circular lookups
4. Replaces ISA references with SIMD references in the condition string
5. Stores the translated condition back in the entry

**New/modified methods**:
- `_translate_ternary_conditions()` — new, called at end of `__init__`
- `_read_reverse_map_direct_only(variable, high, low)` — new helper, same as `_read_reverse_map` but filters out TernaryOpExpr entries

**Example**:
```
Before: ternary_condition = "instr_isa[157] == 1'b1"
After:  ternary_condition = "instr_simd[1181] == 1'b1"
       (because instr_isa[157] → instr_simd[1024+157] via passthrough)
```

### Task 2: Detect Ternary-Mapped Fields During Translation

**File**: `src/analyzer/translator.py` — `ConstraintTranslator`

**Problem**: When `translate_constraint()` translates a field like `instr_isa.src_mem_pattern.t.num_elem[0]`, it currently gets the passthrough mapping from `_read_reverse_map()` (which prefers non-ternary). It doesn't know whether the field also overlaps with a ternary component.

**Solution**: Add a method `_get_ternary_condition(variable, field)` that:

1. Resolves `variable.field` to ISA bit range (using existing `_get_field_bit_range`)
2. Searches reverse map for TernaryOpExpr entries whose source range overlaps the field
3. If found, returns the SIMD-domain condition string (already translated by Task 1)
4. Returns `None` if no ternary overlap (i.e., field is only directly mapped)

**In `translate_constraint()`**:
- After translating each field, call `_get_ternary_condition()` for that field
- Collect all unique ternary conditions found across all fields in the constraint
- Store them in `translated_constraint.metadata['ternary_conditions']` (a list of condition strings)

**Modified methods**:
- `translate_constraint()` — add ternary condition detection
- `_get_ternary_condition(variable, field)` — new method on `ConstraintTranslator` (delegates to `MappingRelation`)

**Key design decision**: The body (constraint expression) continues to use **passthrough** positions. We do NOT change `_read_reverse_map` priority. The ternary condition is added as **metadata**, not part of the expression.

### Task 3: Emit Implication Assertions in VCF Generator

**File**: `src/generator/vcf_generator.py` — `VCFGenerator._generate_constraints_proof()`

**Problem**: Currently all translated constraints are emitted as flat assertions:
```systemverilog
simd_data_type_6: assert property (@(posedge clk) body);
```

**Solution**: When building asserts, check `constraint.metadata.get('ternary_conditions')`:

- If empty/missing → emit flat assertion (unchanged)
- If present → combine conditions with `&&`, emit implication assertion:
  ```systemverilog
  simd_data_type_6: assert property (@(posedge clk) cond1 && cond2 |-> body);
  ```

**Using existing `format_implication_assert()`**: The function signature needs a small adjustment. Currently it takes `(condition, lhs, rhs, label, negate_cond)` for equality checks. We need a variant that takes `(condition, body_expression, label)` where body is the whole constraint expression (not lhs==rhs).

**Options**:
- a) Add new `format_conditional_assert(condition, body, label)` to `sva_formatter.py`
- b) Reuse `format_implication_assert()` by passing body as lhs and `None` as rhs

**Choose option (a)** — cleaner, avoids `None` hacks.

**New/modified**:
- `format_conditional_assert(condition, body, label)` — new in `sva_formatter.py`
- `_generate_constraints_proof()` — check metadata, choose flat vs implication

---

## Files Changed

| File | Changes |
|------|---------|
| `src/analyzer/mappings.py` | Add `_translate_ternary_conditions()`, `_read_reverse_map_direct_only()` |
| `src/analyzer/translator.py` | Add `_get_ternary_condition()`, modify `translate_constraint()` to populate metadata |
| `src/generator/sva_formatter.py` | Add `format_conditional_assert()` |
| `src/generator/vcf_generator.py` | Modify `_generate_constraints_proof()` to emit implication for ternary constraints |
| `test/test_ternary_constraint.py` | Update tests to verify end-to-end: condition detection, SIMD translation, VCF output |

---

## Test Plan

### Existing Tests (14 in test_ternary_constraint.py)

These tests already cover:
- ✅ Reverse map entries carry `ternary_condition` and `ternary_branch`
- ✅ Ternary entries have `dest_sub_high`/`dest_sub_low`
- ✅ Ternary-only fields detected
- ⚠️ Conditions translated to SIMD domain — **currently failing** (the fix)
- ⚠️ Translated constraints carry ternary conditions — **currently failing** (the fix)
- ⚠️ VCF output has `|->` for ternary constraints — **currently failing** (the fix)

### New/Updated Tests Needed

1. `test_translate_ternary_conditions_passthrough` — verify ISA→SIMD translation of condition string
2. `test_direct_only_reverse_map` — verify `_read_reverse_map_direct_only` skips ternary entries
3. `test_constraint_with_mixed_fields` — constraint with both direct and ternary fields
4. `test_multiple_ternary_conditions_merged` — constraint with fields from different ternary branches

### Integration Test

Run `python3 main.py op48dve` and verify:
- Generated `test_constraints.sv` has `|->` for the falsified constraint
- Run formal proof → 15/15 proven (currently 14/15)

---

## Risk Analysis

| Risk | Mitigation |
|------|-----------|
| Condition translation regex might miss complex conditions | Test with real op48dve conditions; conditions are simple `var[N] == value` format |
| Multiple ternary conditions on same constraint might conflict | Use `&&` to combine — if any branch condition is needed, all must hold |
| Ternary condition references something not in passthrough | All ternary conditions use bits from the ISA struct, which is fully covered by passthrough |
| Breaking existing tests (85 passing) | Run full test suite after each task |
| Changing `_read_reverse_map` behavior | We do NOT change it — body still uses passthrough (non-ternary preferred) |

---

## Execution Order

```
1. Task 1: _translate_ternary_conditions() in mappings.py
   └── Run: pytest test/test_ternary_constraint.py -v (SIMD domain tests should pass)

2. Task 2: _get_ternary_condition() in translator.py
   └── Run: pytest test/test_ternary_constraint.py -v (metadata tests should pass)

3. Task 3: format_conditional_assert + VCF generator
   └── Run: pytest test/test_ternary_constraint.py -v (VCF output tests should pass)

4. Integration: python3 main.py op48dve → verify |-> in generated SV
   └── Run formal proof if available

5. Full regression: pytest test/ -v → all tests pass
```

---

## Previous Attempt (Reverted) — Lessons Learned

The previous attempt changed `_read_reverse_map` to "shortest wins" (which picked ternary entries over passthrough). This caused:
- Field translations switched from passthrough to ternary sub-ranges
- Ternary sub-range positions produced DIFFERENT SIMD positions than passthrough
- Body used ternary positions while ASSUME still used passthrough → mismatch
- op48dve went from 1 falsified to 5 falsified

**Lesson**: Do NOT change the body translation path. The passthrough is always correct for the body. Only ADD the condition as a guard.
