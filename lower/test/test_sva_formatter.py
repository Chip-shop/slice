"""
Unit tests for SVA Formatter (src/generator/sva_formatter.py).

Tests Task 1: format_implication_assert must reject rhs=None with an AssertionError.
"""

import sys
import os
import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.generator.sva_formatter import (
    format_sva_assume,
    format_sva_assert,
    format_mapping_assert,
    format_implication_assert,
)


# =============================================================================
# Test: format_implication_assert with valid rhs (existing behavior)
# =============================================================================

class TestImplicationAssertValidRhs:
    """Verify format_implication_assert works correctly with valid rhs."""

    def test_basic_implication(self):
        """Basic implication: condition |-> lhs == rhs."""
        result = format_implication_assert("cond", "a", "b")
        assert "cond |-> a == b" in result
        assert "assert property" in result

    def test_with_label(self):
        """Implication with label."""
        result = format_implication_assert("cond", "a", "b", "my_label")
        assert "my_label:" in result
        assert "cond |-> a == b" in result

    def test_negated_condition(self):
        """Implication with negated condition."""
        result = format_implication_assert("cond", "a", "b", negate_cond=True)
        assert "!(cond) |-> a == b" in result

    def test_negated_with_label(self):
        """Implication with negated condition and label."""
        result = format_implication_assert("cond", "a", "b", "lbl", negate_cond=True)
        assert "lbl:" in result
        assert "!(cond) |-> a == b" in result

    def test_realistic_sva(self):
        """Realistic SVA with bit-select expressions."""
        result = format_implication_assert(
            "instr_isa[157] == 1'b1",
            "instr_isa[255:240]",
            "instr_simd[943:928]",
            "rev_255_240_T"
        )
        assert "rev_255_240_T:" in result
        assert "instr_isa[157] == 1'b1 |-> instr_isa[255:240] == instr_simd[943:928]" in result
        assert "== None" not in result


# =============================================================================
# Test: format_implication_assert with rhs=None (Task 1 bug)
# =============================================================================

class TestImplicationAssertRhsNone:
    """Verify format_implication_assert rejects rhs=None with AssertionError."""

    def test_rhs_none_raises_assertion_error(self):
        """Calling with rhs=None must raise AssertionError, not produce '== None'."""
        with pytest.raises(AssertionError, match="rhs must not be None"):
            format_implication_assert(
                "instr_simd[1181] == 1'b1",
                "instr_simd.field > 32'h0",
                None,
                "test_label"
            )

    def test_rhs_none_no_label_raises(self):
        """rhs=None without label also raises."""
        with pytest.raises(AssertionError, match="rhs must not be None"):
            format_implication_assert("cond", "body_expr", None)

    def test_rhs_none_negated_raises(self):
        """rhs=None with negate_cond also raises."""
        with pytest.raises(AssertionError, match="rhs must not be None"):
            format_implication_assert("cond", "body_expr", None, negate_cond=True)

    def test_rhs_empty_string_is_ok(self):
        """rhs='' (empty string) should NOT raise — only None is rejected."""
        # Empty string is technically valid (though unusual), should not trigger assert
        result = format_implication_assert("cond", "a", "", "lbl")
        assert "cond |-> a == " in result


# =============================================================================
# Test: Other formatter functions (sanity checks)
# =============================================================================

class TestOtherFormatters:
    """Sanity checks for format_sva_assume, format_sva_assert, format_mapping_assert."""

    def test_assume_with_label(self):
        result = format_sva_assume("x > 0", "isa_1")
        assert "isa_1:" in result
        assert "assume property" in result
        assert "x > 0" in result

    def test_assume_without_label(self):
        result = format_sva_assume("x > 0")
        assert "assume property" in result
        assert "x > 0" in result

    def test_assert_with_label(self):
        result = format_sva_assert("y == 1", "simd_1")
        assert "simd_1:" in result
        assert "assert property" in result

    def test_mapping_assert(self):
        result = format_mapping_assert("a[7:0]", "b[7:0]", "map_7_0")
        assert "map_7_0:" in result
        assert "a[7:0] == b[7:0]" in result


# =============================================================================
# Run
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
