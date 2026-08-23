# Task 2 Solution: Reverse Map Analysis + Ternary Implication Guards

**Affects:** op2pe, op48dve, op131dve, op132dve

---

## Pending

### 2.1: Reverse map lookup fix

`ReverseMap.lookup()` picks wrong entry from multiple valid entries. The 1:N conflict:
- Multiple non-ternary entries of same length (e.g., `isa[287:256]` → 3 decoded entries)
- Shortest heuristic doesn't know which entry corresponds to which ISA field
- Needs smarter selection that considers field context

### 2.2: Propagate ternary conditions to constraint metadata

`translate_constraint()` records ternary info in `self.field_translations` but never propagates it to `AtomicConstraint.metadata`. Fix: collect conditions after field loop, add to metadata dict.

### 2.3: Emit implication assertions for constraints

Add `format_conditional_assert()` to `sva_formatter.py`. Modify `_generate_constraints_proof()` to check `metadata['ternary_conditions']` and emit `condition |-> body`.

---