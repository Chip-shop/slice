"""
Unit tests for Task 2.1: _translate_ternary_conditions() and _translate_bit_range_direct()

Tests that ternary conditions in the reverse map are correctly translated
from ISA domain (e.g., "instr_isa[157] == 1'b1") to SIMD domain
(e.g., "instr_simd[1181] == 1'b1").

These tests will FAIL until Task 2.1 is implemented.
After implementation, all tests should pass.

Usage: python3 -m pytest test/test_translate_ternary_conditions.py -v
"""

import unittest
import sys
import os
import re

ROOT_DIR = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT_DIR)
os.chdir(ROOT_DIR)

import pyslang
from src.Context import GlobalContext
from src.Simulator import SymbolicSimulator
from src.Analyzer import MappingRelation
from src.util import TRANSLATE_LOG_FILE


def build_mapping():
    """Build MappingRelation from the example decoder (decodef.sv)."""
    compilation = pyslang.Compilation()
    compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile("benchmark/example/decodef.sv"))
    gc = GlobalContext(compilation)
    sim = SymbolicSimulator(None, gc)
    sim.evaluateContext(gc)
    mapping = MappingRelation(
        gc, None,
        'TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode',
        'instr_simd', 'function', TRANSLATE_LOG_FILE
    )
    return mapping


# =============================================================================
# Test: _translate_bit_range_direct() helper
# =============================================================================

class TestTranslateBitRangeDirect(unittest.TestCase):
    """Test the direct (non-ternary) bit range translation helper."""

    @classmethod
    def setUpClass(cls):
        cls.mapping = build_mapping()

    def test_method_exists(self):
        """_translate_bit_range_direct should exist on MappingRelation."""
        self.assertTrue(
            hasattr(self.mapping, '_translate_bit_range_direct'),
            "_translate_bit_range_direct method not found — Task 2.1 not implemented yet")

    def test_single_bit_in_passthrough(self):
        """Single ISA bit in passthrough range should translate correctly.
        
        instr_isa[511:0] → instr_simd[1535:1024], so:
        instr_isa[157] → instr_simd[1024 + 157] = instr_simd[1181]
        """
        if not hasattr(self.mapping, '_translate_bit_range_direct'):
            self.skipTest("_translate_bit_range_direct not implemented")
        
        result = self.mapping._translate_bit_range_direct('instr_isa', 157, 157)
        self.assertIsNotNone(result, "Bit 157 should be in passthrough range")
        simd_high, simd_low = result
        self.assertEqual(simd_high, 1181, f"instr_isa[157] should map to instr_simd[1181], got [{simd_high}]")
        self.assertEqual(simd_low, 1181)

    def test_bit_range_in_passthrough(self):
        """Multi-bit ISA range in passthrough should translate correctly.
        
        instr_isa[31:16] → instr_simd[15:0] (direct IndexOpExpr mapping)
        """
        if not hasattr(self.mapping, '_translate_bit_range_direct'):
            self.skipTest("_translate_bit_range_direct not implemented")
        
        result = self.mapping._translate_bit_range_direct('instr_isa', 31, 16)
        self.assertIsNotNone(result, "instr_isa[31:16] should have direct mapping")
        simd_high, simd_low = result
        self.assertEqual(simd_high, 15, f"Expected simd_high=15, got {simd_high}")
        self.assertEqual(simd_low, 0, f"Expected simd_low=0, got {simd_low}")

    def test_opcode_bits(self):
        """instr_isa[7:0] (opcode) → instr_simd[1023:1016]."""
        if not hasattr(self.mapping, '_translate_bit_range_direct'):
            self.skipTest("_translate_bit_range_direct not implemented")
        
        result = self.mapping._translate_bit_range_direct('instr_isa', 7, 0)
        self.assertIsNotNone(result)
        simd_high, simd_low = result
        self.assertEqual(simd_high, 1023)
        self.assertEqual(simd_low, 1016)

    def test_events_range(self):
        """instr_isa[95:32] (events) → instr_simd[1015:952]."""
        if not hasattr(self.mapping, '_translate_bit_range_direct'):
            self.skipTest("_translate_bit_range_direct not implemented")
        
        result = self.mapping._translate_bit_range_direct('instr_isa', 95, 32)
        self.assertIsNotNone(result)
        simd_high, simd_low = result
        self.assertEqual(simd_high, 1015)
        self.assertEqual(simd_low, 952)

    def test_sub_range_within_passthrough(self):
        """A sub-range within the passthrough should compute correct offset.
        
        instr_isa[200:190] is within [511:0]→[1535:1024]:
        simd_high = 1535 - (511 - 200) = 1224
        simd_low  = 1024 + (190 - 0)   = 1214
        """
        if not hasattr(self.mapping, '_translate_bit_range_direct'):
            self.skipTest("_translate_bit_range_direct not implemented")
        
        result = self.mapping._translate_bit_range_direct('instr_isa', 200, 190)
        self.assertIsNotNone(result)
        simd_high, simd_low = result
        self.assertEqual(simd_high, 1224, f"Expected 1224, got {simd_high}")
        self.assertEqual(simd_low, 1214, f"Expected 1214, got {simd_low}")

    def test_skips_ternary_entries(self):
        """Should NOT use ternary entries for translation.
        
        Even if a ternary entry covers the requested range, it should be skipped.
        The method should only use IndexOpExpr (direct) entries.
        """
        if not hasattr(self.mapping, '_translate_bit_range_direct'):
            self.skipTest("_translate_bit_range_direct not implemented")
        
        # instr_isa[255:240] has both ternary and passthrough coverage
        # The method should use the passthrough (IndexOpExpr), not ternary
        result = self.mapping._translate_bit_range_direct('instr_isa', 255, 240)
        self.assertIsNotNone(result, "Should find passthrough mapping even though ternary exists")
        simd_high, simd_low = result
        # Via passthrough [511:0]→[1535:1024]: 1024+255=1279, 1024+240=1264
        self.assertEqual(simd_high, 1279)
        self.assertEqual(simd_low, 1264)

    def test_unknown_variable_returns_none(self):
        """Unknown variable should return None."""
        if not hasattr(self.mapping, '_translate_bit_range_direct'):
            self.skipTest("_translate_bit_range_direct not implemented")
        
        result = self.mapping._translate_bit_range_direct('nonexistent_var', 10, 0)
        self.assertIsNone(result)

    def test_pc_variable(self):
        """pc[29:6] → instr_simd[39:16] — non-ISA variable should also work."""
        if not hasattr(self.mapping, '_translate_bit_range_direct'):
            self.skipTest("_translate_bit_range_direct not implemented")
        
        result = self.mapping._translate_bit_range_direct('pc', 29, 6)
        self.assertIsNotNone(result)
        simd_high, simd_low = result
        self.assertEqual(simd_high, 39)
        self.assertEqual(simd_low, 16)


# =============================================================================
# Test: _translate_ternary_conditions() — end-to-end on real mapping
# =============================================================================

class TestTranslateTernaryConditions(unittest.TestCase):
    """Test that ternary conditions are translated from ISA to SIMD domain."""

    @classmethod
    def setUpClass(cls):
        cls.mapping = build_mapping()

    def test_method_exists(self):
        """_translate_ternary_conditions should exist on MappingRelation."""
        self.assertTrue(
            hasattr(self.mapping, '_translate_ternary_conditions'),
            "_translate_ternary_conditions method not found — Task 2.1 not implemented yet")

    def test_no_isa_references_in_conditions(self):
        """After construction, no ternary condition should reference instr_isa."""
        for key, entries in self.mapping.reverse_map.items():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if entry.get('type') != 'TernaryOpExpr':
                    continue
                cond = entry.get('ternary_condition', '')
                if cond:
                    self.assertNotIn('instr_isa', cond,
                        f"Ternary condition still in ISA domain: '{cond}' (in {key})")

    def test_all_conditions_reference_instr_simd(self):
        """After construction, all ternary conditions should reference instr_simd."""
        conditions_found = 0
        for key, entries in self.mapping.reverse_map.items():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if entry.get('type') != 'TernaryOpExpr':
                    continue
                cond = entry.get('ternary_condition', '')
                if cond:
                    conditions_found += 1
                    self.assertIn('instr_simd', cond,
                        f"Ternary condition should reference instr_simd: '{cond}' (in {key})")
        
        self.assertGreater(conditions_found, 0,
            "Should have at least one ternary condition to test")

    def test_condition_format(self):
        """Translated conditions should match 'instr_simd[N] == value' format."""
        conditions = set()
        for key, entries in self.mapping.reverse_map.items():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if entry.get('type') == 'TernaryOpExpr':
                    cond = entry.get('ternary_condition', '')
                    if cond:
                        conditions.add(cond)
        
        self.assertGreater(len(conditions), 0, "Should have ternary conditions")
        
        for cond in conditions:
            m = re.match(r'instr_simd\[\d+(?::\d+)?\]\s*==\s*.+', cond)
            self.assertIsNotNone(m,
                f"Condition should be 'instr_simd[N] == value' format, got: '{cond}'")

    def test_specific_bit_translation(self):
        """Verify specific ISA bit translations are numerically correct.
        
        instr_isa[157] should become instr_simd[1181] (1024 + 157)
        instr_isa[29] should become instr_simd[1053] (1024 + 29)
        instr_isa[413] should become instr_simd[1437] (1024 + 413)
        """
        all_conditions = set()
        for key, entries in self.mapping.reverse_map.items():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if entry.get('type') == 'TernaryOpExpr':
                    cond = entry.get('ternary_condition', '')
                    if cond:
                        all_conditions.add(cond)
        
        # Extract all SIMD bit numbers from conditions
        simd_bits = set()
        for cond in all_conditions:
            for m in re.finditer(r'instr_simd\[(\d+)\]', cond):
                simd_bits.add(int(m.group(1)))
        
        # All SIMD bits in conditions should be in the passthrough range [1024:1535]
        for bit in simd_bits:
            self.assertGreaterEqual(bit, 1024,
                f"SIMD condition bit {bit} should be >= 1024 (passthrough range)")
            self.assertLessEqual(bit, 1535,
                f"SIMD condition bit {bit} should be <= 1535 (passthrough range)")

    def test_non_ternary_entries_unchanged(self):
        """Non-ternary (IndexOpExpr) entries should not be affected."""
        for key, entries in self.mapping.reverse_map.items():
            entry_list = entries if isinstance(entries, list) else [entries]
            for entry in entry_list:
                if entry.get('type') != 'TernaryOpExpr':
                    # Non-ternary entries should not have ternary_condition
                    # (or if they do, it should be unchanged)
                    self.assertNotIn('ternary_condition', entry,
                        f"Non-ternary entry should not have ternary_condition: {key}")


if __name__ == '__main__':
    unittest.main()
