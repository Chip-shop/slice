"""
Test suite for AtomicConstraintSet and constraint extraction.

Tests the AND-splitting logic in constraints.py to ensure:
1. Top-level && splits correctly
2. Nested && inside parenthesized OR is preserved (not split)
3. Balanced parentheses in all extracted constraints
4. No conflicting constraints from mutually exclusive OR branches

Run: python3.11 -m pytest test/test_for_constraints.py -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.analyzer.constraints import AtomicConstraintSet, AtomicConstraint


# =============================================================================
# Unit tests for _split_on_top_level_and
# =============================================================================

class TestSplitOnTopLevelAnd:
    """Test the static method _split_on_top_level_and directly"""
    
    def test_simple_and(self):
        """Simple A && B should split into [A, B]"""
        result = AtomicConstraintSet._split_on_top_level_and("A && B")
        assert result == ["A", "B"], f"Got: {result}"
    
    def test_triple_and(self):
        """A && B && C should split into [A, B, C]"""
        result = AtomicConstraintSet._split_on_top_level_and("A && B && C")
        assert result == ["A", "B", "C"], f"Got: {result}"
    
    def test_no_and(self):
        """Single expression with no && should return as-is"""
        result = AtomicConstraintSet._split_on_top_level_and("A || B")
        assert result == ["A || B"], f"Got: {result}"
    
    def test_nested_and_in_parens_preserved(self):
        """(A && B) || (C && D) should NOT be split — && is inside parens"""
        expr = "(A && B) || (C && D)"
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        assert len(result) == 1, f"Should not split, got {len(result)} parts: {result}"
        assert result[0] == expr, f"Got: {result}"
    
    def test_top_level_and_with_nested_or(self):
        """(A || B) && (C || D) should split into [(A || B), (C || D)]"""
        expr = "(A || B) && (C || D)"
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        assert len(result) == 2, f"Expected 2 parts, got {len(result)}: {result}"
        assert result[0] == "(A || B)", f"Got: {result[0]}"
        assert result[1] == "(C || D)", f"Got: {result[1]}"
    
    def test_mixed_depth(self):
        """X && (A || B) && Y should split into [X, (A || B), Y]"""
        expr = "X && (A || B) && Y"
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        assert len(result) == 3, f"Expected 3 parts, got {len(result)}: {result}"
        assert result[0] == "X"
        assert result[1] == "(A || B)"
        assert result[2] == "Y"
    
    def test_outer_parens_stripped(self):
        """Outer wrapping parens should be stripped: (A && B) -> [A, B]"""
        expr = "(A && B)"
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        assert len(result) == 2, f"Expected 2 parts after stripping outer parens, got {len(result)}: {result}"


# =============================================================================
# Tests for the key conflict pattern: OR of mutually exclusive modes
# =============================================================================

class TestMutuallyExclusiveOrPattern:
    """Test the pattern that causes constraint conflicts in op83:
    
    is_valid = (direct_mode_checks) || (indirect_mode_checks)
    
    When AND-ed at top level:
    final = mode_check && other_checks
    
    The mode_check must be preserved as a single atomic constraint.
    """
    
    def test_or_of_ands_not_split(self):
        """(direct && marker_ok) || (indirect && other_ok) should stay as ONE constraint"""
        expr = "(is_direct && marker_low) || (is_indirect && marker_high)"
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        assert len(result) == 1, f"OR of ANDs should be 1 constraint, got {len(result)}: {result}"
    
    def test_top_and_of_or_branches(self):
        """mode_valid && dtype_valid where mode_valid = (A||B) should split correctly"""
        # This is the pattern: ((direct_checks) || (indirect_checks)) && dtype_valid
        expr = "((is_direct && marker_low) || (is_indirect && marker_high)) && valid_dtype"
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        assert len(result) == 2, f"Expected 2 parts, got {len(result)}: {result}"
        # First part should be the full OR expression
        assert "||" in result[0], f"First part should contain ||: {result[0]}"
        assert result[1] == "valid_dtype", f"Second part: {result[1]}"
    
    def test_realistic_marker_pattern(self):
        """Realistic pattern from op83: marker checks in different OR branches"""
        expr = (
            "((!(instr_isa.dst_mem_pattern.t.start_addr.addr_reg.marker & 32'he0 == 'h20) "
            "&& !(instr_isa.dst_mem_pattern.t.start_addr.addr_reg.marker & 32'he0 == 'hA0) "
            "&& dst_direct_ok) "
            "|| ((instr_isa.dst_mem_pattern.t.start_addr.addr_reg.marker & 32'he0 == 'h20 "
            "|| instr_isa.dst_mem_pattern.t.start_addr.addr_reg.marker & 32'he0 == 'hA0) "
            "&& dst_indirect_ok)) "
            "&& valid_dtype "
            "&& valid_reserved"
        )
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        # Should split into 3 parts: the full OR expression, valid_dtype, valid_reserved
        assert len(result) == 3, f"Expected 3 parts, got {len(result)}: {result}"
        # The first part must contain BOTH the direct (!=) and indirect (==) marker checks
        assert "'h20" in result[0] and "'hA0" in result[0], \
            f"First part should contain both marker values: {result[0]}"


# =============================================================================
# Tests for parenthesis balance in extracted constraints
# =============================================================================

class TestParenthesisBalance:
    """Ensure all extracted constraints have balanced parentheses"""
    
    @staticmethod
    def _check_balanced(expr):
        """Check if parentheses/brackets/braces are balanced"""
        depths = {'(': 0, '[': 0, '{': 0}
        closers = {')': '(', ']': '[', '}': '{'}
        for char in expr:
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
                if depths[closers[char]] < 0:
                    return False
        return all(d == 0 for d in depths.values())
    
    def test_simple_balanced(self):
        """Simple expressions should have balanced parens"""
        expr = "(A && B) && (C || D)"
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        for part in result:
            assert self._check_balanced(part), f"Unbalanced: {part}"
    
    def test_complex_nested_balanced(self):
        """Complex nested expressions should all be balanced after splitting"""
        expr = (
            "((A && B) || (C && D)) "
            "&& (E || F) "
            "&& !(G == H)"
        )
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        for i, part in enumerate(result):
            assert self._check_balanced(part), \
                f"Part {i} has unbalanced parens: '{part}'"
    
    def test_sv_expression_balanced(self):
        """SystemVerilog-style expression should stay balanced"""
        expr = (
            "(instr_isa.src_mem_pattern.i.p.data_addr.addr_reg.marker & 32'he0 == 'h00) "
            "&& (instr_isa.num_active_channels >= 32'h1) "
            "&& (instr_isa.num_active_channels <= 'd128)"
        )
        result = AtomicConstraintSet._split_on_top_level_and(expr)
        for i, part in enumerate(result):
            assert self._check_balanced(part), \
                f"Part {i} has unbalanced parens: '{part}'"


# =============================================================================
# Integration test with simplified validity function
# =============================================================================

class TestSimplifiedValidity:
    """Integration test using the simplified_validity.sv test case.
    
    This requires running the full pipeline. Skip if dependencies unavailable.
    """
    
    def test_simplified_validity_no_conflict(self):
        """Simplified validity should produce non-conflicting constraints"""
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
        except ImportError:
            import pytest
            pytest.skip("pyslang not available")
        
        LIB_FILES = ["lib/tpb_pkg.sv", "lib/tpb_isa_pkg.sv", "lib/isa2sv.sv"]
        filelist = LIB_FILES + ["benchmark/example/simplified_validity.sv"]
        
        compilation = pyslang.Compilation()
        for f in filelist:
            compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(f))
        gc = GlobalContext(compilation)
        sim = SymbolicSimulator(None, gc)
        sim.evaluateContext(gc)
        
        cs = AtomicConstraintSet(gc, "simplified_op83_validity")
        
        # Check all constraints have balanced parentheses
        for c in cs.constraints:
            assert TestParenthesisBalance._check_balanced(c.expression), \
                f"Unbalanced constraint: {c.expression}"
        
        # Check no direct contradiction on marker field:
        # Should NOT have both "marker & 0xe0 == 0x20" AND "!(marker & 0xe0 == 0x20)"
        # as separate unconditional constraints
        marker_requires = []  # constraints that require marker == X
        marker_forbids = []   # constraints that forbid marker == X
        
        for c in cs.constraints:
            expr = c.expression
            if "marker" in expr and "e0" in expr:
                if expr.startswith("!") or "!(" in expr:
                    marker_forbids.append(expr)
                elif "==" in expr and "||" not in expr:
                    marker_requires.append(expr)
        
        # If we have both requires and forbids on same marker field,
        # they should be in the same OR constraint, not separate
        if marker_requires and marker_forbids:
            # This would indicate the bug — both should be in one OR expression
            assert False, (
                f"Found conflicting marker constraints!\n"
                f"  Requires: {marker_requires}\n"
                f"  Forbids: {marker_forbids}\n"
                f"  These should be in a single (A || B) constraint, not separate."
            )
        
        print(f"\nSimplified validity: {len(cs.constraints)} constraints extracted")
        for c in sorted(cs.constraints, key=lambda x: x.expression):
            print(f"  [{c.constraint_type}] {c.expression}")


# =============================================================================
# Run tests
# =============================================================================

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
