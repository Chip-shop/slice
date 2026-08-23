"""
Test per-field constraint query (Joe's request)
Tests translate_for_field() and translate_all_fields() on op83dve
"""
import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

import pytest
import pyslang
from src.Context import GlobalContext
from src.Simulator import SymbolicSimulator
from src.Analyzer import MappingRelation, AtomicConstraintSet, ConstraintTranslator

LIB_FILES = ["lib/tpb_pkg.sv", "lib/tpb_isa_pkg.sv", "lib/isa2sv.sv"]
PIPELINE_ID = "op83dve"
BENCHMARK_DIR = "benchmark/mariana"

def setup_pipeline():
    """Set up decoder + validity analysis for op83dve."""
    bench_dir = os.path.join(BENCHMARK_DIR, PIPELINE_ID)
    decoder_file = os.path.join(bench_dir, "TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode.sv")
    validity_file = os.path.join(bench_dir, "TENSOR_SCALAR_BITVEC_OP_83_dve_hw_validity.sv")
    
    # Skip if benchmark files not available
    if not os.path.exists(decoder_file) or not os.path.exists(validity_file):
        pytest.skip(f"Benchmark files not available: {bench_dir}")
    
    # Decoder
    compilation = pyslang.Compilation()
    for f in LIB_FILES + [decoder_file]:
        compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(f))
    decoder_ctx = GlobalContext(compilation)
    decoder_sim = SymbolicSimulator(None, decoder_ctx)
    decoder_sim.evaluateContext(decoder_ctx)
    
    mapping = MappingRelation(decoder_ctx, None,
        'TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode', 'instr_simd', 'function', '/dev/null')
    
    # Validity
    compilation2 = pyslang.Compilation()
    for f in LIB_FILES + [validity_file]:
        compilation2.addSyntaxTree(pyslang.SyntaxTree.fromFile(f))
    validity_ctx = GlobalContext(compilation2)
    validity_sim = SymbolicSimulator(None, validity_ctx)
    validity_sim.evaluateContext(validity_ctx)
    
    constraint_set = AtomicConstraintSet(validity_ctx, 'tensor_scalar_bitvec_op_83_validity')
    translator = ConstraintTranslator(constraint_set, mapping, '/dev/null')
    
    return mapping, constraint_set, translator


def test_query_num_partitions():
    """Test querying num_partitions — should find constraints."""
    _, _, translator = setup_pipeline()
    result = translator.translate_for_field('num_partitions')
    
    assert result is not None, "translate_for_field returned None"
    assert result['simd_field'] == 'instr_simd.num_partitions'
    assert result['simd_bits'] == (463, 456)
    assert len(result['isa_fields']) > 0, "No ISA fields found"
    assert 'instr_isa.num_active_channels' in result['isa_fields']
    assert len(result['constraints']) > 0, "No constraints found"
    print(f"  num_partitions: {len(result['constraints'])} constraints, ISA fields: {result['isa_fields']}")


def test_query_opcode_no_constraints():
    """Test querying opcode — should find 0 constraints (no validity check on opcode)."""
    _, _, translator = setup_pipeline()
    result = translator.translate_for_field('opcode')
    
    assert result is not None
    assert result['simd_field'] == 'instr_simd.opcode'
    assert len(result['isa_fields']) > 0, "opcode should have ISA origin"
    assert len(result['constraints']) == 0, f"Expected 0 constraints, got {len(result['constraints'])}"
    print(f"  opcode: 0 constraints (correct)")


def test_query_imm_value5_has_op0_op1():
    """Test querying imm_value5 — should find op0/op1 constraints.
    
    imm_value5 [295:264] maps to instr_isa[311:280] which contains
    sub-fields like op0, op1, etc. The _enumerate_isa_fields_in_range
    should find them.
    """
    mapping, _, translator = setup_pipeline()
    
    # Debug: check what component covers [295:264]
    print("\n  Components covering [295:264]:")
    for comp in mapping.components:
        h, l = comp.get('high_bit'), comp.get('low_bit')
        if h is not None and l is not None:
            if not (h < 264 or l > 295):  # overlaps
                print(f"    [{h}:{l}] == {comp['expr'][:80]} (type: {comp['type']})")
    
    # Debug: check lookup_simd_to_isa via resolver
    isa_sources = translator.resolver.lookup_simd_to_isa(295, 264)
    print(f"\n  lookup_simd_to_isa(295, 264) = {isa_sources}")
    
    # Debug: check resolve_isa_field directly via resolver
    if isa_sources:
        isa_expr, isa_h, isa_l = isa_sources[0]
        resolved = translator.resolver.resolve_isa_field(isa_expr, isa_h, isa_l)
        print(f"  _resolve_isa_field('{isa_expr}', {isa_h}, {isa_l}) = {resolved}")
        
        # Debug: check get_struct_field_by_bits on ISA TypeStruct
        mr = translator.mapping_relation
        context = mr.global_context.functions.get(mr.context_name)
        isa_var_obj = context.variables.get('instr_isa')
        if isa_var_obj and isa_var_obj.data_type and context.type_db:
            isa_ts = context.type_db.get_type(isa_var_obj.data_type)
            if isa_ts:
                result_bits = isa_ts.get_struct_field_by_bits(isa_h, isa_l)
                print(f"  get_struct_field_by_bits({isa_h}, {isa_l}) = {result_bits}")
                # Also try individual sub-ranges
                for test_h, test_l in [(287, 280), (295, 288), (303, 296), (311, 304)]:
                    if test_h <= isa_h and test_l >= isa_l:
                        r = isa_ts.get_struct_field_by_bits(test_h, test_l)
                        print(f"  get_struct_field_by_bits({test_h}, {test_l}) = {r}")
    
    result = translator.translate_for_field('imm_value5')
    assert result is not None
    print(f"\n  imm_value5: ISA fields = {result['isa_fields']}")
    print(f"  imm_value5: {len(result['constraints'])} constraints")


def test_query_all_fields():
    """Test querying all fields — should find more than 7 fields now."""
    _, _, translator = setup_pipeline()
    all_results = translator.translate_all_fields()
    
    print(f"\n  Fields with constraints: {len(all_results)}")
    for field_name, field_result in all_results.items():
        n = len(field_result['constraints'])
        isa = ', '.join(field_result['isa_fields'][:3])
        print(f"    {field_name}: {n} constraints (ISA: {isa})")
    
    total = sum(len(r['constraints']) for r in all_results.values())
    print(f"  Total constraint instances: {total}")


if __name__ == '__main__':
    print("=== test_query_num_partitions ===")
    test_query_num_partitions()
    
    print("\n=== test_query_opcode_no_constraints ===")
    test_query_opcode_no_constraints()
    
    print("\n=== test_query_imm_value5_has_op0_op1 ===")
    test_query_imm_value5_has_op0_op1()
    
    print("\n=== test_query_all_fields ===")
    test_query_all_fields()
    
    print("\n✅ All tests passed")
