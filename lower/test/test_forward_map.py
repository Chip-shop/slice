"""
Unit tests for forward map (components list).

The forward map describes: simd[H:L] = f(isa)
Built from decodef.sv (example decoder, no passthrough).

Usage: python3 -m pytest test/test_forward_map.py -v
"""

import sys
import os
import pytest

ROOT_DIR = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT_DIR)
os.chdir(ROOT_DIR)

import pyslang
from src.Context import GlobalContext
from src.Simulator import SymbolicSimulator
from src.Analyzer import MappingRelation
from src.util import TRANSLATE_LOG_FILE


@pytest.fixture(scope="module")
def mapping():
    """Build MappingRelation from decodef.sv."""
    compilation = pyslang.Compilation()
    compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile("benchmark/example/decodef.sv"))
    gc = GlobalContext(compilation)
    sim = SymbolicSimulator(None, gc)
    sim.evaluateContext(gc)
    return MappingRelation(
        gc, None,
        'TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode',
        'instr_simd', 'function', TRANSLATE_LOG_FILE
    )


# =============================================================================
# Structure tests
# =============================================================================

class TestForwardMapStructure:
    """Test that the forward map has the expected structure."""

    def test_has_components(self, mapping):
        assert len(mapping.components) > 0

    def test_component_count(self, mapping):
        """decodef.sv produces exactly 22 components."""
        assert len(mapping.components) == 22

    def test_components_cover_full_range(self, mapping):
        """Components should cover contiguous SIMD bit range with no gaps."""
        # Sort by low_bit descending (MSB first, matching concatenation order)
        sorted_comps = sorted(mapping.components, key=lambda c: c['low_bit'], reverse=True)
        for i in range(len(sorted_comps) - 1):
            current_low = sorted_comps[i]['low_bit']
            next_high = sorted_comps[i + 1]['high_bit']
            assert current_low == next_high + 1, \
                f"Gap between [{sorted_comps[i]['high_bit']}:{current_low}] and [{next_high}:{sorted_comps[i+1]['low_bit']}]"

    def test_lowest_bit_is_zero(self, mapping):
        min_low = min(c['low_bit'] for c in mapping.components)
        assert min_low == 0

    def test_total_bits(self, mapping):
        """Total bits should equal sum of all component lengths."""
        total = sum(c['length'] for c in mapping.components if c['length'] is not None)
        highest = max(c['high_bit'] for c in mapping.components)
        assert total == highest + 1

    def test_each_component_has_required_fields(self, mapping):
        for c in mapping.components:
            assert 'high_bit' in c
            assert 'low_bit' in c
            assert 'expr' in c
            assert 'type' in c
            assert 'length' in c
            assert c['high_bit'] >= c['low_bit']
            assert c['length'] == c['high_bit'] - c['low_bit'] + 1


# =============================================================================
# Component type tests
# =============================================================================

class TestForwardMapTypes:
    """Test component types are correctly identified."""

    def test_has_index_op_expr(self, mapping):
        """Should have direct bit-slice mappings (IndexOpExpr)."""
        idx_comps = [c for c in mapping.components if c['type'] == 'IndexOpExpr']
        assert len(idx_comps) > 0

    def test_has_ternary_op_expr(self, mapping):
        """Should have ternary expressions (TernaryOpExpr)."""
        tern_comps = [c for c in mapping.components if c['type'] == 'TernaryOpExpr']
        assert len(tern_comps) > 0

    def test_has_literal_expr(self, mapping):
        """Should have literal constants (LiteralExpr)."""
        lit_comps = [c for c in mapping.components if c['type'] == 'LiteralExpr']
        assert len(lit_comps) > 0

    def test_type_counts(self, mapping):
        """Verify exact type distribution for decodef.sv."""
        types = {}
        for c in mapping.components:
            t = c['type']
            types[t] = types.get(t, 0) + 1
        assert types.get('IndexOpExpr', 0) == 11
        assert types.get('TernaryOpExpr', 0) == 3
        assert types.get('LiteralExpr', 0) == 8

    def test_no_unknown_types(self, mapping):
        known_types = {'IndexOpExpr', 'TernaryOpExpr', 'LiteralExpr', 'VariableExpr', 'OperandExpr'}
        for c in mapping.components:
            assert c['type'] in known_types, f"Unknown type: {c['type']}"


# =============================================================================
# Specific component value tests
# =============================================================================

class TestForwardMapValues:
    """Test specific forward map entries match expected decoder output."""

    def _find_comp(self, mapping, high, low):
        """Find component by bit range."""
        for c in mapping.components:
            if c['high_bit'] == high and c['low_bit'] == low:
                return c
        return None

    def test_opcode_mapping(self, mapping):
        """simd[1023:1016] = instr_isa[7:0] (opcode, 8b)"""
        c = self._find_comp(mapping, 1023, 1016)
        assert c is not None, "Missing opcode component [1023:1016]"
        assert c['type'] == 'IndexOpExpr'
        assert c['expr'] == 'instr_isa[7:0]'
        assert c['length'] == 8

    def test_events_mapping(self, mapping):
        """simd[1015:952] = instr_isa[95:32] (events, 64b)"""
        c = self._find_comp(mapping, 1015, 952)
        assert c is not None, "Missing events component [1015:952]"
        assert c['type'] == 'IndexOpExpr'
        assert c['expr'] == 'instr_isa[95:32]'
        assert c['length'] == 64

    def test_num_partitions_mapping(self, mapping):
        """simd[15:0] = instr_isa[31:16] (num_partitions, 16b)"""
        c = self._find_comp(mapping, 15, 0)
        assert c is not None, "Missing num_partitions component [15:0]"
        assert c['type'] == 'IndexOpExpr'
        assert c['expr'] == 'instr_isa[31:16]'
        assert c['length'] == 16

    def test_pc_mapping(self, mapping):
        """simd[39:16] = pc[29:6] (program counter, 24b)"""
        c = self._find_comp(mapping, 39, 16)
        assert c is not None, "Missing pc component [39:16]"
        assert c['type'] == 'IndexOpExpr'
        assert c['expr'] == 'pc[29:6]'
        assert c['length'] == 24

    def test_num_active_channels_mapping(self, mapping):
        """simd[463:456] = instr_isa[279:272] (num_active_channels, 8b)"""
        c = self._find_comp(mapping, 463, 456)
        assert c is not None, "Missing num_active_channels component [463:456]"
        assert c['type'] == 'IndexOpExpr'
        assert c['expr'] == 'instr_isa[279:272]'
        assert c['length'] == 8

    def test_ternary_src_mem_pattern(self, mapping):
        """simd[943:784] is a ternary (src_mem_pattern decode, 160b)"""
        c = self._find_comp(mapping, 943, 784)
        assert c is not None, "Missing src_mem_pattern ternary [943:784]"
        assert c['type'] == 'TernaryOpExpr'
        assert c['length'] == 160
        assert 'instr_isa[157]' in c['expr']

    def test_ternary_wr_mem_pattern(self, mapping):
        """simd[783:624] is a ternary (wr_mem_pattern decode, 160b)"""
        c = self._find_comp(mapping, 783, 624)
        assert c is not None, "Missing wr_mem_pattern ternary [783:624]"
        assert c['type'] == 'TernaryOpExpr'
        assert c['length'] == 160
        assert 'instr_isa[29]' in c['expr']

    def test_ternary_dst_mem_pattern(self, mapping):
        """simd[623:464] is a ternary (dst_mem_pattern decode, 160b)"""
        c = self._find_comp(mapping, 623, 464)
        assert c is not None, "Missing dst_mem_pattern ternary [623:464]"
        assert c['type'] == 'TernaryOpExpr'
        assert c['length'] == 160
        assert 'instr_isa[413]' in c['expr']

    def test_literal_constant(self, mapping):
        """simd[951:944] = 8'h5 (format literal)"""
        c = self._find_comp(mapping, 951, 944)
        assert c is not None, "Missing format literal [951:944]"
        assert c['type'] == 'LiteralExpr'
        assert c['expr'] == "8'h5"

    def test_imm_value_duplicated(self, mapping):
        """instr_isa[287:256] maps to 3 different SIMD positions (by design)."""
        dupes = [c for c in mapping.components
                 if c['type'] == 'IndexOpExpr' and c['expr'] == 'instr_isa[287:256]']
        assert len(dupes) == 3, f"Expected 3 copies of isa[287:256], got {len(dupes)}"
        positions = sorted([(c['high_bit'], c['low_bit']) for c in dupes])
        assert positions == [(391, 360), (423, 392), (455, 424)]
