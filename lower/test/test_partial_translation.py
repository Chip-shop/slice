"""
Unit tests for Task 4: Partial translation detection and reporting.

Tests that translate_constraint() correctly tracks per-field success/failure
and populates metadata with translation_status, fields_translated, fields_failed.

These tests are written BEFORE the fix — they will FAIL until Task 4 is implemented.
After implementation, move from test/failure/ to test/ (if placed there) or run directly.

Usage: python3 -m pytest test/test_partial_translation.py -v
"""

import unittest
import sys
import os

ROOT_DIR = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT_DIR)
os.chdir(ROOT_DIR)

import pyslang
from src.Context import GlobalContext
from src.Simulator import SymbolicSimulator
from src.Analyzer import MappingRelation
from src.analyzer.constraints import AtomicConstraint, AtomicConstraintSet
from src.analyzer.translator import ConstraintTranslator
from src.util import init_debug_logger, DEBUG_ENABLED, DEBUG_VERBOSITY, EVALUATE_LOG_FILE, TRANSLATE_LOG_FILE


def setup_pipeline():
    """Build the full pipeline: compile → evaluate → mapping → translator.
    
    Uses the op83dve example benchmark (decodef.sv + simplified_validity.sv).
    Returns (mapping, constraint_set, translator).
    """
    if DEBUG_ENABLED:
        init_debug_logger(EVALUATE_LOG_FILE, enabled=True, verbosity=DEBUG_VERBOSITY)
    
    compilation = pyslang.Compilation()
    compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile("benchmark/example/decodef.sv"))
    
    global_context = GlobalContext(compilation)
    simulator = SymbolicSimulator(None, global_context)
    simulator.debug_mode = DEBUG_ENABLED
    simulator.evaluateContext(global_context)
    
    mapping = MappingRelation(
        global_context, None,
        'TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode',
        'instr_simd', 'function', TRANSLATE_LOG_FILE
    )
    
    # Build constraint set from validity function
    compilation2 = pyslang.Compilation()
    compilation2.addSyntaxTree(pyslang.SyntaxTree.fromFile("benchmark/example/decodef.sv"))
    compilation2.addSyntaxTree(pyslang.SyntaxTree.fromFile("benchmark/example/simplified_validity.sv"))
    
    global_context2 = GlobalContext(compilation2)
    simulator2 = SymbolicSimulator(None, global_context2)
    simulator2.evaluateContext(global_context2)
    
    constraint_set = AtomicConstraintSet(
        global_context2,
        'TENSOR_SCALAR_BITVEC_OP_83_dve_hw_validity'
    )
    
    translator = ConstraintTranslator(constraint_set, mapping)
    return mapping, constraint_set, translator


class TestFullTranslation(unittest.TestCase):
    """Test that fully-translatable constraints get correct metadata."""
    
    @classmethod
    def setUpClass(cls):
        cls.mapping, cls.constraint_set, cls.translator = setup_pipeline()
    
    def test_full_translation_returns_constraint(self):
        """A constraint with all fields mappable should translate successfully."""
        # instr_isa.num_active_channels has a direct mapping
        constraint = AtomicConstraint(
            "instr_isa.num_active_channels >= 8'h1",
            "data_type",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        self.assertIsNotNone(result, "Fully translatable constraint should not return None")
        self.assertIn("instr_simd", result.expression)
        self.assertNotIn("instr_isa", result.expression)
    
    def test_full_translation_metadata_status(self):
        """After Task 4 fix: fully translated constraint should have translation_status='full'."""
        constraint = AtomicConstraint(
            "instr_isa.num_active_channels >= 8'h1",
            "data_type",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        self.assertIsNotNone(result)
        
        # Task 4: metadata should contain translation status
        status = result.metadata.get('translation_status')
        self.assertEqual(status, 'full',
            f"Fully translated constraint should have status='full', got '{status}'. "
            f"metadata={result.metadata}")
    
    def test_full_translation_no_failed_fields(self):
        """After Task 4 fix: fully translated constraint should have empty fields_failed."""
        constraint = AtomicConstraint(
            "instr_isa.num_active_channels >= 8'h1",
            "data_type",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        self.assertIsNotNone(result)
        
        failed = result.metadata.get('fields_failed', [])
        self.assertEqual(len(failed), 0,
            f"Fully translated constraint should have no failed fields, got {failed}")


class TestPartialTranslation(unittest.TestCase):
    """Test that partially-translatable constraints get correct metadata."""
    
    @classmethod
    def setUpClass(cls):
        cls.mapping, cls.constraint_set, cls.translator = setup_pipeline()
    
    def test_partial_constraint_still_translates(self):
        """A constraint with some unmappable fields should still return a result."""
        # Mix a real field (num_active_channels) with a fake one (nonexistent_field)
        constraint = AtomicConstraint(
            "instr_isa.num_active_channels >= 8'h1 && instr_isa.nonexistent_field == 8'h0",
            "mixed",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        # Currently returns a result because at least one field translated
        self.assertIsNotNone(result,
            "Partial translation should still return a constraint (not None)")
    
    def test_partial_constraint_has_isa_reference(self):
        """Partially translated constraint should still contain instr_isa references."""
        constraint = AtomicConstraint(
            "instr_isa.num_active_channels >= 8'h1 && instr_isa.nonexistent_field == 8'h0",
            "mixed",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        self.assertIsNotNone(result)
        # The untranslated field should remain as instr_isa reference
        self.assertIn("instr_isa", result.expression,
            "Untranslated field should remain as instr_isa reference in expression")
        # The translated field should be in SIMD domain
        self.assertIn("instr_simd", result.expression,
            "Translated field should be in instr_simd domain")
    
    def test_partial_translation_metadata_status(self):
        """After Task 4 fix: partial translation should have translation_status='partial'."""
        constraint = AtomicConstraint(
            "instr_isa.num_active_channels >= 8'h1 && instr_isa.nonexistent_field == 8'h0",
            "mixed",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        self.assertIsNotNone(result)
        
        status = result.metadata.get('translation_status')
        self.assertEqual(status, 'partial',
            f"Partial translation should have status='partial', got '{status}'. "
            f"metadata={result.metadata}")
    
    def test_partial_translation_fields_failed(self):
        """After Task 4 fix: partial translation should list failed fields."""
        constraint = AtomicConstraint(
            "instr_isa.num_active_channels >= 8'h1 && instr_isa.nonexistent_field == 8'h0",
            "mixed",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        self.assertIsNotNone(result)
        
        failed = result.metadata.get('fields_failed', [])
        self.assertGreater(len(failed), 0,
            f"Partial translation should have failed fields listed, got {failed}")
        # The nonexistent field should be in the failed list
        self.assertTrue(
            any('nonexistent_field' in f for f in failed),
            f"'nonexistent_field' should be in fields_failed: {failed}")
    
    def test_partial_translation_field_counts(self):
        """After Task 4 fix: partial translation should have correct field counts."""
        constraint = AtomicConstraint(
            "instr_isa.num_active_channels >= 8'h1 && instr_isa.nonexistent_field == 8'h0",
            "mixed",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        self.assertIsNotNone(result)
        
        total = result.metadata.get('total_fields', 0)
        translated = result.metadata.get('fields_translated', 0)
        failed = result.metadata.get('fields_failed', [])
        
        self.assertEqual(total, 2,
            f"Should have 2 total fields, got {total}")
        self.assertEqual(translated, 1,
            f"Should have 1 translated field, got {translated}")
        self.assertEqual(len(failed), 1,
            f"Should have 1 failed field, got {len(failed)}")


class TestFailedTranslation(unittest.TestCase):
    """Test that completely untranslatable constraints return None."""
    
    @classmethod
    def setUpClass(cls):
        cls.mapping, cls.constraint_set, cls.translator = setup_pipeline()
    
    def test_no_translatable_fields_returns_none(self):
        """A constraint with zero mappable fields should return None."""
        constraint = AtomicConstraint(
            "instr_isa.nonexistent_field1 == 8'h0 && instr_isa.nonexistent_field2 == 8'h1",
            "unmappable",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        self.assertIsNone(result,
            "Constraint with no translatable fields should return None")
    
    def test_no_field_references_returns_none(self):
        """A constraint with no variable.field patterns should return None."""
        constraint = AtomicConstraint(
            "32'h1 == 32'h1",
            "trivial",
            {}
        )
        result = self.translator.translate_constraint(constraint)
        # No variable.field patterns → translation_count stays 0 → returns None
        self.assertIsNone(result,
            "Constraint with no field references should return None")


class TestTranslateAllConstraintsReporting(unittest.TestCase):
    """Test that translate_all_constraints() reports partial translations separately."""
    
    @classmethod
    def setUpClass(cls):
        cls.mapping, cls.constraint_set, cls.translator = setup_pipeline()
    
    def test_translation_results_exist(self):
        """translate_all_constraints() should populate translation_results."""
        self.translator.translate_all_constraints()
        
        # translation_results should have full/partial/failed counts
        results = getattr(self.translator, 'translation_results', None)
        self.assertIsNotNone(results, "translation_results should exist after translate_all_constraints()")
        self.assertIn('full_translations', results,
            f"translation_results should have 'full_translations' count, got keys: {list(results.keys())}")
        self.assertIn('partial_translations', results,
            f"translation_results should have 'partial_translations' count, got keys: {list(results.keys())}")
        self.assertIn('failed_translations', results,
            f"translation_results should have 'failed_translations' count, got keys: {list(results.keys())}")


if __name__ == '__main__':
    unittest.main()
