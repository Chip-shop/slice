"""
Unit test to investigate Bug-3: /* ZeroExt */ handling in op33act validity.

Goal: Understand what our symbolic evaluator does with ZeroExt variables.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pyslang
from src.Context import GlobalContext
from src.Simulator import SymbolicSimulator


LIB_FILES = [
    "lib/tpb_pkg.sv",
    "lib/tpb_isa_pkg.sv",
    "lib/isa2sv.sv",
]

def compile_files(files):
    comp = pyslang.Compilation()
    for f in files:
        comp.addSyntaxTree(pyslang.SyntaxTree.fromFile(f))
    return comp

def test_evaluator_zeroext():
    """What does our SymbolicSimulator produce for ZeroExt variables?"""
    import pytest
    validity_file = "benchmark/mariana/op33act/ACTIVATE_33_validity.sv"
    if not os.path.exists(validity_file):
        pytest.skip(f"Benchmark file not available: {validity_file}")
    
    print("=" * 60)
    print("TEST: SymbolicSimulator output for ZeroExt variables")
    print("=" * 60)
    
    comp = compile_files(LIB_FILES + [validity_file])
    gc = GlobalContext(comp)
    sim = SymbolicSimulator(None, gc)
    sim.debug_mode = False
    sim.evaluateContext(gc)
    
    func_ctx = gc.functions.get('activate_33_validity')
    if not func_ctx:
        print("ERROR: Function context not found")
        return
    
    print(f"Function: activate_33_validity")
    print(f"Varmap entries: {len(func_ctx.varmap)}")
    
    # Check ZeroExt variables
    zeroext_vars = ['var_3', 'var_4', 'var_5', 'var_6', 'var_38', 'var_154', 'var_155', 'var_156']
    print(f"\n--- ZeroExt variables ---")
    for var in zeroext_vars:
        if var in func_ctx.varmap:
            mappings = func_ctx.varmap[var]
            expr = mappings[0].get('expr', '?') if mappings else '?'
            print(f"  {var}: '{expr[:150]}'")
        else:
            print(f"  {var}: NOT in varmap")
    
    # Check normal variables for comparison
    normal_vars = ['is_valid_enum_engine_registers_0', 'is_valid_imm_reg_1', 'var_2']
    print(f"\n--- Normal variables (for comparison) ---")
    for var in normal_vars:
        if var in func_ctx.varmap:
            mappings = func_ctx.varmap[var]
            expr = mappings[0].get('expr', '?') if mappings else '?'
            print(f"  {var}: '{expr[:200]}'")
        else:
            print(f"  {var}: NOT in varmap")
    
    # Check if var_154 propagates into downstream expressions
    print(f"\n--- Downstream: does var_154 leak? ---")
    for var in ['is_valid_enum_dtype_184', 'is_valid_dtype_197']:
        if var in func_ctx.varmap:
            mappings = func_ctx.varmap[var]
            expr = mappings[0].get('expr', '?') if mappings else '?'
            has_var154 = 'var_154' in expr
            has_var3 = 'var_3' in expr
            print(f"  {var}:")
            print(f"    contains 'var_154': {has_var154}")
            print(f"    contains 'var_3': {has_var3}")
            print(f"    first 200 chars: '{expr[:200]}'")


if __name__ == '__main__':
    test_evaluator_zeroext()
