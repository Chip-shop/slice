# Unit Test Warning Report

**Date:** 2026-03-10  
**Test command:** `make test` (from project root)  
**Results:** 95 passed, 0 failed, 5 warnings

---

## Summary

All 5 warnings are the same type: **`PytestReturnNotNoneWarning`**. They come from
test functions that were originally written as standalone scripts (with
`if __name__ == "__main__"` blocks) and use `return failed` to report a failure
count. Pytest expects test functions to return `None` — any non-None return value
triggers this warning, and in a future pytest version it will become an error.

| # | File | Function | Returned Value | Meaning |
|---|------|----------|---------------|---------|
| 1 | `test_mapping.py` | `test_field_translation` | `45` | 45 sub-cases failed (out of ~100+) |
| 2 | `test_reverse_map.py` | `test_dump_reverse_map` | `[list]` | Returns the entries list directly |
| 3 | `test_type_2.py` | `test_simd_bit_to_field` | `25` | 25 sub-cases failed (out of 57) |
| 4 | `test_type_2.py` | `test_simd_forward_lookup` | `0` | 0 failures — all 34 sub-cases passed |
| 5 | `test_type_field.py` | `test_field_paths` | `0` | 0 failures — all sub-cases passed |

---

## Root Cause

These test files were designed as **dual-purpose scripts**: they can be run
standalone (`python3 test_mapping.py`) where the return value / exit code
communicates pass/fail, and also discovered by pytest. The pattern looks like:

```python
def test_field_translation():
    passed = 0
    failed = 0
    for variable, field, expected in test_cases:
        result = mapping.translate(variable, field)
        if result == expected:
            passed += 1
        else:
            failed += 1
    return failed          # <-- triggers PytestReturnNotNoneWarning

if __name__ == "__main__":
    total = test_field_translation()
    sys.exit(0 if total == 0 else 1)
```

Pytest requires test functions to return `None`. Any other return value is
flagged because it usually indicates the developer meant to write `assert`
instead of `return`.

---

## Warning Details

### Warning 1: `test_mapping.py::test_field_translation` → returned `45`

**What it does:** Iterates ~100+ `(variable, field, expected)` test cases through
`mapping.translate()`, counts pass/fail with print statements, returns the
failure count.

**Returned `45`:** This means 45 sub-test-cases are currently failing. The test
itself "passes" in pytest because there's no `assert` — the failures are only
visible in stdout. This is a **silent failure** — the test appears green but
45 cases are actually wrong.

**Fix:** Replace `return failed` with `assert failed == 0, f"{failed} sub-cases failed"`.

---

### Warning 2: `test_reverse_map.py::test_dump_reverse_map` → returned `[list]`

**What it does:** Builds and dumps all reverse map entries sorted by source bit.
Returns the `entries` list at the end.

**Returned `[list]`:** The function returns the entries list for use by the
`__main__` block. There's no pass/fail logic — it's purely a diagnostic dump.

**Fix:** Replace `return entries` with storing in a local and not returning, or
simply remove the return statement. The `__main__` block can call the function
and capture the result separately if needed.

---

### Warning 3: `test_type_2.py::test_simd_bit_to_field` → returned `25`

**What it does:** Tests 57 `(high, low, expected_field)` cases for reverse
bit-range-to-field-name lookup on `nx_simd_instr_t`. Counts pass/fail, returns
failure count.

**Returned `25`:** 25 out of 57 sub-cases are failing silently. Like Warning 1,
this is a **silent failure** — pytest shows it as passed.

**Fix:** Replace `return failed` with `assert failed == 0, f"{failed} of 57 sub-cases failed"`.

---

### Warning 4: `test_type_2.py::test_simd_forward_lookup` → returned `0`

**What it does:** Tests 34 `(field_name, expected_bit_range)` cases for forward
field-name-to-bit-range lookup. Counts pass/fail, returns failure count.

**Returned `0`:** All 34 sub-cases passed. This is the success case.

**Fix:** Replace `return failed` with `assert failed == 0, f"{failed} of 34 sub-cases failed"`.

---

### Warning 5: `test_type_field.py::test_field_paths` → returned `0`

**What it does:** Tests field path resolution for struct types. Counts pass/fail,
returns failure count.

**Returned `0`:** All sub-cases passed. This is the success case.

**Fix:** Replace `return failed` with `assert failed == 0, f"{failed} sub-cases failed"`.

---

## Fix Applied

For all 5 warnings, the fix is the same pattern:

```python
# Before (triggers warning):
return failed

# After (pytest-compatible):
assert failed == 0, f"{failed} sub-cases failed"
```

For `test_dump_reverse_map` which returns a list:

```python
# Before:
return entries

# After:
assert len(entries) > 0, "reverse map should have entries"
```

The `if __name__ == "__main__"` blocks are updated to call the function without
capturing a return value (since it now returns `None` and asserts internally).

---

## Impact Assessment

- **Warnings 1 and 3** (`test_field_translation` returning 45, `test_simd_bit_to_field`
  returning 25) are **silent failures** — they mask real test failures behind a
  green pytest status. After the fix, these will properly fail and should be
  investigated or moved to `test/failure/` if they represent known limitations.

- **Warnings 2, 4, and 5** are benign — the tests are actually passing, they just
  have a non-None return value that pytest flags.

---

## Files Modified

| File | Change |
|------|--------|
| `test/test_mapping.py` | `return failed` → `assert failed == 0` |
| `test/test_reverse_map.py` | `return entries` → `assert len(entries) > 0` |
| `test/test_type_2.py` | `return failed` → `assert failed == 0` (2 functions) |
| `test/test_type_field.py` | `return failed` → `assert failed == 0` |
