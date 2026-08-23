"""
Generate ISA→SIMD field mapping reference for op2pe constraint analysis.
Run: python3 test/test_op2pe_mapping.py
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.Context import GlobalContext
from src.Simulator import SymbolicSimulator
from src.Analyzer import MappingRelation

LIB_FILES = ["lib/tpb_pkg.sv", "lib/tpb_isa_pkg.sv", "lib/isa2sv.sv"]

def main():
    import pyslang
    
    # Compile decoder
    decoder_file = "benchmark/mariana/op2pe/MATMUL_2_pe_translator.sv"
    compilation = pyslang.Compilation()
    for f in LIB_FILES + [decoder_file]:
        compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(f))
    
    gc = GlobalContext(compilation)
    sim = SymbolicSimulator(None, gc)
    sim.evaluateContext(gc)
    
    func_name = "MATMUL_2_pe_hw_decode"
    mr = MappingRelation(gc, None, func_name, "instr_simd", 'function', '/dev/null')
    
    # Print field mapping
    print("=" * 80)
    print("op2pe ISA → SIMD Field Mapping Reference")
    print("=" * 80)
    
    # Get the ISA type struct for field resolution
    func_ctx = gc.functions.get(func_name)
    isa_var = func_ctx.variables.get('instr_isa') if func_ctx else None
    isa_type = None
    if isa_var and isa_var.data_type and func_ctx.type_db:
        isa_type = func_ctx.type_db.get_type(isa_var.data_type)
    
    simd_var = func_ctx.variables.get('instr_simd') if func_ctx else None
    simd_type = None
    if simd_var and simd_var.data_type and func_ctx.type_db:
        simd_type = func_ctx.type_db.get_type(simd_var.data_type)
    
    # Read ISA constraint to get all ISA fields used
    isa_fields = set()
    import re
    with open('result/op2pe/isa_constraints.txt') as f:
        text = f.read()
    for m in re.finditer(r'instr_isa\.\w+(?:\.\w+(?:\[\d+\])?)*', text):
        isa_fields.add(m.group(0))
    
    print(f"\nISA fields used in constraints: {len(isa_fields)}")
    print(f"ISA type: {isa_var.data_type if isa_var else 'unknown'}")
    print(f"SIMD type: {simd_var.data_type if simd_var else 'unknown'}")
    print()
    
    # For each ISA field, try to translate and show result
    print(f"{'ISA Field':<60s} {'SIMD Translation'}")
    print("-" * 120)
    
    sorted_fields = sorted(isa_fields)
    for field_ref in sorted_fields:
        # Parse variable.field
        parts = field_ref.split('.', 1)
        if len(parts) != 2:
            continue
        variable, field = parts[0], parts[1]
        
        translated = mr.translate(variable, field)
        if translated:
            # Try to resolve to field name
            simd_resolved = None
            if simd_type:
                m = re.match(r'^instr_simd\[(\d+):(\d+)\]$', translated)
                if m:
                    h, l = int(m.group(1)), int(m.group(2))
                    result = simd_type.get_struct_field_by_bits(h, l)
                    if result:
                        fname, fslice = result
                        if fslice is None:
                            simd_resolved = f"instr_simd.{fname}"
                        elif fslice[0] == fslice[1]:
                            simd_resolved = f"instr_simd.{fname}[{fslice[0]}]"
                        else:
                            simd_resolved = f"instr_simd.{fname}[{fslice[0]}:{fslice[1]}]"
            
            display = simd_resolved if simd_resolved else translated
            print(f"{field_ref:<60s} {display}")
        else:
            print(f"{field_ref:<60s} *** NO MAPPING ***")

if __name__ == "__main__":
    main()