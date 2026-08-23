"""
Test suite for Bug-4: Ternary constraint translation — implication-based assertions.

Bug-4: When a constraint references a field that is mapped through a ternary
decoder branch, the translated SIMD constraint must be conditioned on the
branch condition using SVA implication (|->).

Example:
  ISA constraint:    instr_isa.data_a > 32'h0
  Reverse map:       instr_isa.data_a == instr_simd[31:0]  IF  instr_isa.mode == 1'b1
  Translated (ISA):  instr_simd.mode |-> instr_simd[31:0] > 32'h0

The condition itself must also be translated from ISA to SIMD domain.

Run: python3.11 -m pytest test/test_ternary_constraint.py -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# =============================================================================
# Test: Reverse map entries carry ternary condition info
# =============================================================================

class TestReverseMapTernaryInfo:
    """Verify that reverse_map entries for ternary branches carry condition metadata."""

    def _build_mapping(self):
        """Build a MappingRelation from the example decoder (decodef.sv)."""
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
            from src.Analyzer import MappingRelation
            from src.util import TRANSLATE_LOG_FILE
        except ImportError:
            import pytest
            pytest.skip("Required modules not available")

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

    def test_ternary_entries_have_condition(self):
        """Ternary reverse_map entries must carry ternary_condition and ternary_branch."""
        mapping = self._build_mapping()

        ternary_entries = []
        for key, entries in mapping.reverse_map.items():
            if isinstance(entries, list):
                for entry in entries:
                    if entry.get('type') == 'TernaryOpExpr':
                        ternary_entries.append((key, entry))

        assert len(ternary_entries) > 0, "Should have at least one ternary reverse_map entry"

        for key, entry in ternary_entries:
            assert 'ternary_condition' in entry, f"Missing ternary_condition in {key}"
            assert 'ternary_branch' in entry, f"Missing ternary_branch in {key}"
            assert entry['ternary_branch'] in ('true', 'false'), \
                f"ternary_branch should be 'true' or 'false', got: {entry['ternary_branch']}"
            assert entry['ternary_condition'], \
                f"ternary_condition should not be empty for {key}"

    def test_ternary_entries_have_dest_sub_range(self):
        """Ternary entries should have dest_sub_high and dest_sub_low for precise mapping."""
        mapping = self._build_mapping()

        for key, entries in mapping.reverse_map.items():
            if isinstance(entries, list):
                for entry in entries:
                    if entry.get('type') == 'TernaryOpExpr':
                        assert 'dest_sub_high' in entry, f"Missing dest_sub_high in {key}"
                        assert 'dest_sub_low' in entry, f"Missing dest_sub_low in {key}"


# =============================================================================
# Test: Translator should detect ternary-mapped fields
# =============================================================================

class TestTranslatorTernaryDetection:
    """Test that the translator can detect when a field is mapped via ternary."""

    def _build_mapping(self):
        """Build a MappingRelation from the example decoder."""
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
            from src.Analyzer import MappingRelation
            from src.util import TRANSLATE_LOG_FILE
        except ImportError:
            import pytest
            pytest.skip("Required modules not available")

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

    def test_field_in_ternary_branch_detected(self):
        """When a field is only reachable via ternary branch, translator should know.
        
        For the example decoder, src_mem_pattern fields are inside ternary branches.
        The _read_reverse_map should return the ternary entry with condition info.
        """
        import re
        mapping = self._build_mapping()

        # Find a field that only has ternary mappings
        ternary_only_fields = []
        for key, entries in mapping.reverse_map.items():
            if not isinstance(entries, list):
                continue
            all_ternary = all(e.get('type') == 'TernaryOpExpr' for e in entries)
            if all_ternary and len(entries) > 0:
                ternary_only_fields.append(key)

        assert len(ternary_only_fields) > 0, \
            "Should have fields that are only mapped through ternary branches"


# =============================================================================
# Test: Ternary condition should be translated to SIMD domain
# =============================================================================

class TestTernaryConditionInSimdDomain:
    """Test that reverse_map ternary conditions are translated from ISA to SIMD domain.
    
    Current (WRONG): cond=instr_isa[157] == 1'b1  (ISA domain)
    Expected (NEW):  cond=instr_simd[1181] == 1'b1  (SIMD domain)
    
    Since instr_isa[511:0] → instr_simd[1535:1024] (direct IndexOpExpr mapping),
    instr_isa[157] maps to instr_simd[1024+157] = instr_simd[1181].
    
    The ternary condition must be in SIMD domain so that the constraint assertion
    can be written purely in terms of instr_simd:
        instr_simd[1181] == 1'b1 |-> translated_constraint
    """

    def _build_mapping(self, decoder_file, func_name):
        """Build a MappingRelation from a decoder file."""
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
            from src.Analyzer import MappingRelation
            from src.util import TRANSLATE_LOG_FILE
        except ImportError:
            import pytest
            pytest.skip("Required modules not available")

        compilation = pyslang.Compilation()
        compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(decoder_file))
        gc = GlobalContext(compilation)
        sim = SymbolicSimulator(None, gc)
        sim.evaluateContext(gc)

        mapping = MappingRelation(
            gc, None, func_name,
            'instr_simd', 'function', TRANSLATE_LOG_FILE
        )
        return mapping

    def test_ternary_conditions_are_in_simd_domain(self):
        """After fix: ternary conditions should reference instr_simd (SIMD domain).
        
        The _translate_ternary_conditions() second pass translates ISA conditions
        to SIMD domain using the existing reverse_map.
        """
        import re
        mapping = self._build_mapping(
            "benchmark/example/decodef.sv",
            "TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode"
        )

        translated_count = 0
        for key, entries in mapping.reverse_map.items():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if entry.get('type') == 'TernaryOpExpr':
                    cond = entry.get('ternary_condition', '')
                    if cond and 'instr_simd' in cond:
                        translated_count += 1
                    elif cond:
                        # Should not have ISA references after translation
                        assert 'instr_isa' not in cond, \
                            f"Condition should be in SIMD domain after translation: {cond}"

        assert translated_count > 0, \
            "At least some ternary conditions should be translated to SIMD domain"

    def _translate_isa_bit_to_simd(self, mapping, var, bit):
        """Translate a single ISA bit to SIMD bit using forward mapping components.
        
        Searches the forward mapping components for a direct (IndexOpExpr) entry
        that covers the given bit. Returns the SIMD bit number, or None.
        """
        import re
        for comp in mapping.components:
            if comp.get('type') != 'IndexOpExpr':
                continue
            expr = comp.get('expr', '')
            m = re.match(rf'^{re.escape(var)}\[(\d+):(\d+)\]$', expr)
            if not m:
                continue
            src_high, src_low = int(m.group(1)), int(m.group(2))
            if src_low <= bit <= src_high:
                dest_high = comp.get('high_bit')
                dest_low = comp.get('low_bit')
                if dest_high is not None and dest_low is not None:
                    simd_bit = dest_low + (bit - src_low)
                    return simd_bit
        return None

    def test_all_ternary_conditions_translated(self):
        """All ternary conditions should be in SIMD domain (no ISA references left)."""
        import re
        mapping = self._build_mapping(
            "benchmark/example/decodef.sv",
            "TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode"
        )

        for key, entries in mapping.reverse_map.items():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if entry.get('type') != 'TernaryOpExpr':
                    continue
                cond = entry.get('ternary_condition', '')
                if cond:
                    assert 'instr_isa' not in cond, \
                        f"Ternary condition still in ISA domain: {cond} (in {key})"
                    assert 'instr_simd' in cond, \
                        f"Ternary condition should reference instr_simd: {cond} (in {key})"

    def test_translated_condition_format(self):
        """After translation: conditions should be 'instr_simd[N] == value' format."""
        import re
        mapping = self._build_mapping(
            "benchmark/example/decodef.sv",
            "TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode"
        )

        # Collect all translated conditions
        conditions = set()
        for key, entries in mapping.reverse_map.items():
            if not isinstance(entries, list):
                continue
            for entry in entries:
                if entry.get('type') == 'TernaryOpExpr':
                    cond = entry.get('ternary_condition', '')
                    if cond:
                        conditions.add(cond)

        assert len(conditions) > 0, "Should have ternary conditions"
        
        for cond in conditions:
            # Should match pattern: instr_simd[N] == value or instr_simd[H:L] == value
            m = re.match(r'instr_simd\[\d+(?::\d+)?\]\s*==\s*.+', cond)
            assert m, f"Condition should be 'instr_simd[N] == value' format, got: {cond}"

    def test_non_ternary_field_stays_unconditional(self):
        """Fields mapped directly (not through ternary) should remain unconditional.
        
        Only ternary-mapped fields need the implication wrapper.
        """
        mapping = self._build_mapping(
            "benchmark/example/decodef.sv",
            "TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode"
        )

        # instr_isa[7:0] (opcode) is mapped directly via IndexOpExpr, not ternary
        result = mapping.translate('instr_isa', 'opcode')
        if result:
            assert "|->" not in result, \
                f"Direct (non-ternary) field should not have implication: {result}"


# =============================================================================
# Test: Task 2 — Translator carries ternary conditions to translated constraints
# =============================================================================

class TestTranslatorCarriesTernaryConditions:
    """Test that when translating a constraint, fields mapped via ternary
    carry their condition into the translated constraint.
    
    Example:
      ISA constraint: instr_isa.src_mem_pattern.t.num_elem[0] >= 32'h1
      
      This field (bits [255:240]) is mapped via ternary:
        reverse_map: instr_isa[255:240] → instr_simd[943:784] 
            [branch=false, cond=instr_simd[1181] == 1'b1]
      
      After translation, the constraint should carry the condition:
        ternary_conditions: ['instr_simd[1181] == 1'b1']
      
      So the VCF generator can produce:
        instr_simd[1181] == 1'b1 |-> translated_body
    """

    def _build_full_pipeline(self):
        """Build mapping + translator from example decoder + validity."""
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
            from src.Analyzer import MappingRelation
            from src.analyzer.constraints import AtomicConstraint, AtomicConstraintSet
            from src.analyzer.translator import ConstraintTranslator
            from src.util import TRANSLATE_LOG_FILE
        except ImportError:
            import pytest
            pytest.skip("Required modules not available")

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
        # Create a minimal constraint set wrapper
        class MockConstraintSet:
            def __init__(self):
                self.constraints = []
        
        return mapping, AtomicConstraint, MockConstraintSet, ConstraintTranslator

    def test_ternary_field_translation_has_condition(self):
        """When a field's best match is a ternary entry (shortest range),
        the translated constraint should carry the ternary condition."""
        mapping, AtomicConstraint, AtomicConstraintSet, ConstraintTranslator = self._build_full_pipeline()
        
        # src_mem_pattern.t.num_elem[0] is 16 bits — ternary entry is shorter than passthrough
        constraint = AtomicConstraint(
            "instr_isa.src_mem_pattern.t.num_elem[0] >= 32'h1",
            "memory_pattern",
            {}
        )
        
        constraint_set = AtomicConstraintSet()
        constraint_set.constraints = [constraint]
        translator = ConstraintTranslator(constraint_set, mapping)
        result = translator.translate_constraint(constraint)
        
        assert result is not None, "Constraint should be translatable"
        
        # Shortest match is ternary — should have condition
        has_conditions = (hasattr(result, 'metadata') and 
                         'ternary_conditions' in result.metadata and
                         len(result.metadata['ternary_conditions']) > 0)
        assert has_conditions, \
            f"Ternary-mapped field should carry condition. metadata={result.metadata}"

    def test_direct_field_no_condition(self):
        """When translating a constraint with a directly-mapped field,
        no ternary condition should be attached."""
        mapping, AtomicConstraint, AtomicConstraintSet, ConstraintTranslator = self._build_full_pipeline()
        
        # instr_isa.opcode is directly mapped
        constraint = AtomicConstraint(
            "instr_isa.opcode == NEURON_ISA_TPB_OPCODE_TENSOR_SCALAR_BITVEC_OP",
            "opcode",
            {}
        )
        
        constraint_set = AtomicConstraintSet()
        constraint_set.constraints = [constraint]
        translator = ConstraintTranslator(constraint_set, mapping)
        result = translator.translate_constraint(constraint)
        
        if result:
            # Direct mapping should NOT have ternary conditions
            has_conditions = False
            if hasattr(result, 'ternary_conditions'):
                has_conditions = len(result.ternary_conditions) > 0
            elif hasattr(result, 'metadata') and 'ternary_conditions' in result.metadata:
                has_conditions = len(result.metadata['ternary_conditions']) > 0
            
            assert not has_conditions, \
                f"Direct-mapped field should not have ternary conditions"

    def test_condition_is_in_simd_domain(self):
        """The ternary condition attached to translated constraint
        must be in SIMD domain (not ISA)."""
        mapping, AtomicConstraint, AtomicConstraintSet, ConstraintTranslator = self._build_full_pipeline()
        
        # A ternary-mapped field
        constraint = AtomicConstraint(
            "instr_isa.src_mem_pattern.t.num_elem[1] >= 32'h1",
            "memory_pattern",
            {}
        )
        
        constraint_set = AtomicConstraintSet()
        constraint_set.constraints = [constraint]
        translator = ConstraintTranslator(constraint_set, mapping)
        result = translator.translate_constraint(constraint)
        
        if result:
            conditions = []
            if hasattr(result, 'ternary_conditions'):
                conditions = result.ternary_conditions
            elif hasattr(result, 'metadata') and 'ternary_conditions' in result.metadata:
                conditions = result.metadata['ternary_conditions']
            
            for cond in conditions:
                assert 'instr_simd' in cond, \
                    f"Condition should be in SIMD domain: {cond}"
                assert 'instr_isa' not in cond, \
                    f"Condition should NOT reference ISA: {cond}"


# =============================================================================
# Test: Task 3 — VCF generator emits implication for ternary-conditioned constraints
# =============================================================================

class TestVCFImplicationGeneration:
    """Test that VCF generator uses |-> for constraints with ternary conditions."""

    def test_implication_assert_with_rhs_none(self):
        """format_implication_assert with rhs=None should use lhs as body."""
        from src.generator.sva_formatter import format_implication_assert
        
        result = format_implication_assert(
            "instr_simd[1181] == 1'b1",
            "instr_simd.field > 32'h0",
            None,
            "test_label"
        )
        assert "|->" in result
        assert "test_label" in result
        assert "instr_simd[1181] == 1'b1 |-> instr_simd.field > 32'h0" in result
        assert "== None" not in result

    def test_implication_assert_with_rhs(self):
        """format_implication_assert with rhs should use lhs == rhs."""
        from src.generator.sva_formatter import format_implication_assert
        
        result = format_implication_assert(
            "cond", "a", "b", "lbl"
        )
        assert "cond |-> a == b" in result

    def test_generated_sv_has_implication_for_ternary_constraints(self):
        """After running pipeline on op83dve, constraints with ternary fields
        should have |-> in the generated test_constraints.sv."""
        import os
        sv_path = "result/op83dve/proof/constraints/test_constraints.sv"
        if not os.path.exists(sv_path):
            import pytest
            pytest.skip("Run main.py op83dve first")
        
        with open(sv_path) as f:
            content = f.read()
        
        # Should have at least some implication assertions
        implication_count = content.count("|->")
        assert implication_count > 0, \
            "Generated test_constraints.sv should have |-> implication assertions"

    def test_generated_sv_non_ternary_no_implication(self):
        """Constraints without ternary fields should NOT have |->."""
        import os
        sv_path = "result/op83dve/proof/constraints/test_constraints.sv"
        if not os.path.exists(sv_path):
            import pytest
            pytest.skip("Run main.py op83dve first")
        
        with open(sv_path) as f:
            lines = f.readlines()
        
        # Find assert lines without |-> — these should exist for direct-mapped constraints
        flat_asserts = [l for l in lines if 'assert property' in l and '|->' not in l]
        assert len(flat_asserts) > 0, \
            "Should have some flat (non-implication) assertions for direct-mapped constraints"


# =============================================================================
# Run tests
# =============================================================================

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
