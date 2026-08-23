# Open Tasks

## Feature 1: Ternary Implication Guards

**Solution:** `tasks/task2-solution.md`  
**Affects:** op2pe, op48dve, op131dve, op132dve

Constraints referencing ternary-decoded fields need SVA implication (`condition |-> body`). Three steps:
1. Fix `ReverseMap.lookup()` — smarter entry selection for 1:N mappings
2. Propagate ternary conditions to `AtomicConstraint.metadata`
3. Emit `condition |-> body` in VCF constraint assertions

## Feature 2: Infer Free Input Bit Widths

Free input bit widths hardcoded as `[19:0]`. Should infer from validity function parameter declarations. Low priority.

---

## Completed Tasks

| Task | Description | Date |
|------|-------------|------|
| Refactor | Split analyzer into 5 modules | Mar 11 |
| Ternary condition translation | ISA→SIMD domain in reverse map | Mar 11 |
| False branch negation | `!(cond) |->` for false branch in field_map | Mar 11 |
| Task 1 | SVA implication formatter `rhs=None` guard | Mar 10 |
| Task 4 | Partial translation reporting | Mar 10 |
| Task 5 | Refactor benchmark-dependent tests | Mar 10 |
| Task 10 | `get_struct_field_by_bits()` exact-match convention | Mar 10 |
| Joe Request | Per-field constraint query (`--query`) | Feb 26 |
