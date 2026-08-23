# Unit Test Failure Report

**Date:** 2026-03-10  
**Test command:** `make test` (from project root)  
**Results:** 5 failed, 102 passed, 2 skipped

---

## Summary

After restoring the deleted `benchmark/example/` test fixtures (commit `7a65252`), 27 previously-failing tests now pass. The remaining **5 failures** are all in `test/test_ternary_constraint.py` and fall into two categories:

| # | Category | Tests | Root Cause |
|---|----------|-------|------------|
| 1 | `format_implication_assert` rhs=None | 1 test | Function doesn't handle `rhs=None` |
| 2 | Ternary condition domain translation | 4 tests | Conditions stay in ISA domain instead of being translated to SIMD domain |

---

## Failure 1: `format_implication_assert` with `rhs=None`

**Test:** `TestVCFImplicationGeneration::test_implication_assert_with_rhs_none`

**File:** `src/generator/sva_formatter.py` → `format_implication_assert()`

**Problem:**  
When `rhs=None`, the function produces:
```
assert property (@(posedge clk) cond |-> lhs == None);
```
The string `"== None"` appears literally in the output.

**Expected behavior:**  
When `rhs` is `None`, the function should use `lhs` as the full body (no `== rhs`):
```
assert property (@(posedge clk) cond |-> lhs);
```

**Fix:**  
In `format_implication_assert()`, change the body construction:
```python
# Before:
body = f"{lhs} == {rhs}"

# After:
body = f"{lhs} == {rhs}" if rhs is not None else lhs
```

---

## Failure 2: Ternary conditions not translated from ISA to SIMD domain (4 tests)

**Tests:**
- `TestTernaryConditionInSimdDomain::test_ternary_conditions_are_in_simd_domain`
- `TestTernaryConditionInSimdDomain::test_all_ternary_conditions_translated`
- `TestTernaryConditionInSimdDomain::test_translated_condition_format`
- `TestTranslatorCarriesTernaryConditions::test_ternary_field_translation_has_condition`

**Files:**
- `src/analyzer/mappings.py` → `MappingRelation._update_reverse_map_with_TernaryOpExpr()`
- `src/analyzer/translator.py` → `ConstraintTranslator.translate_constraint()`

**Problem:**  
When building the reverse map for ternary expressions, the `ternary_condition` is stored as the evaluated ISA-domain string (e.g., `instr_isa[157] == 1'b1`). It is **never translated** to the SIMD domain.

The tests expect conditions like `instr_simd[1181] == 1'b1` (since `instr_isa[511:0]` maps to `instr_simd[1535:1024]`, so `instr_isa[157]` → `instr_simd[1024+157]` = `instr_simd[1181]`).

**Current flow:**
```
_update_reverse_map_with_TernaryOpExpr()
  → cond_val = ternary.condition.evaluate()   # "instr_isa[157] == 1'b1"
  → stores cond_val as ternary_condition       # Still ISA domain ❌
```

**Expected flow:**
```
_update_reverse_map_with_TernaryOpExpr()
  → cond_val = ternary.condition.evaluate()   # "instr_isa[157] == 1'b1"
  → translate ISA bit refs to SIMD using existing direct (IndexOpExpr) mappings
  → stores translated condition                # "instr_simd[1181] == 1'b1" ✅
```

**Fix approach — add a post-processing step in `MappingRelation`:**

After `_build_reverse_table()` completes (so all direct IndexOpExpr mappings are available), add a `_translate_ternary_conditions()` method that:

1. Iterates all reverse_map entries with `type == 'TernaryOpExpr'`
2. For each `ternary_condition` string, finds ISA bit references like `instr_isa[N]`
3. Looks up the direct (IndexOpExpr) reverse_map entry that covers that bit
4. Computes the SIMD bit: `simd_bit = dest_low + (isa_bit - source_low)`
5. Replaces `instr_isa[N]` with `instr_simd[M]` in the condition string

**Additionally for test 4** (`test_ternary_field_translation_has_condition`):

The `ConstraintTranslator.translate_constraint()` method needs to attach `ternary_conditions` to the translated constraint's `metadata` dict when the field's best reverse_map match is a `TernaryOpExpr` entry. Currently `_get_ternary_condition()` returns the info but it's only stored in `self.field_translations` — it's not propagated to the returned `AtomicConstraint.metadata`.

**Fix:** In `translate_constraint()`, after the field loop, collect any ternary conditions from the field translations and add them to the new constraint's metadata:
```python
ternary_conds = [ft['ternary_cond'] for ft in current_translations if ft.get('ternary_cond')]
if ternary_conds:
    metadata = dict(constraint.metadata)
    metadata['ternary_conditions'] = ternary_conds
    translated_constraint = AtomicConstraint(translated_expr, constraint.constraint_type, metadata)
```

---

## Files to Modify

| File | Change |
|------|--------|
| `src/generator/sva_formatter.py` | Handle `rhs=None` in `format_implication_assert()` |
| `src/analyzer/mappings.py` | Add `_translate_ternary_conditions()` post-processing after `_build_reverse_table()` |
| `src/analyzer/translator.py` | Propagate ternary conditions into translated constraint metadata |
