"""
Step-by-step translation walkthrough for a single constraint.
Picks constraint #26 from result.txt (data_type category):

Original:
  (instr_isa.src_mem_pattern.t.start_addr.addr_reg.reserved0[0] == 32'h0 
   && instr_isa.src_mem_pattern.t.start_addr.addr_reg.reserved0[1] == 32'h0 
   && (instr_isa.src_mem_pattern.t.start_addr.addr_reg.marker & 32'hc0 == 'hA0 
       || instr_isa.src_mem_pattern.t.start_addr.addr_reg.marker & 32'hc0 == NEURON_ISA_TPB_ADDR4_MARKER_ADDR_SHAPE_REG 
       || instr_isa.src_mem_pattern.t.start_addr.addr_reg.marker & 32'hc0 == NEURON_ISA_TPB_ADDR4_MARKER_ADDR_REG) 
   && instr_isa.src_mem_pattern.t.start_addr.addr_reg.regnum < NEURON_ISA_TPB_NUM_ADDR_REGISTERS) 
  || ...

This constraint references 4 unique deeply-nested fields:
  1. instr_isa.src_mem_pattern.t.start_addr.addr_reg.reserved0[0]
  2. instr_isa.src_mem_pattern.t.start_addr.addr_reg.reserved0[1]
  3. instr_isa.src_mem_pattern.t.start_addr.addr_reg.marker
  4. instr_isa.src_mem_pattern.t.start_addr.addr_reg.regnum

Usage: python test/test_translate_example.py
"""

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
from src.context.type_database import TypeDatabase
from src.util import init_debug_logger, DEBUG_ENABLED, DEBUG_VERBOSITY, EVALUATE_LOG_FILE, TRANSLATE_LOG_FILE


def setup():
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
    
    # Get ISA type struct
    context = global_context.functions.get('TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode')
    isa_var = context.variables.get('instr_isa')
    isa_type = context.type_db.get_type(isa_var.data_type)
    
    return mapping, isa_type


def parse_range(key):
    m = re.match(r'^(\w+)\[(\d+):(\d+)\]$', key)
    if m:
        return m.group(1), int(m.group(2)), int(m.group(3))
    return None, None, None


def trace_field(mapping, isa_type, field_path):
    """Trace the full translation pipeline for one field."""
    print(f"\n{'='*70}")
    print(f"TRACING: instr_isa.{field_path}")
    print(f"{'='*70}")
    
    # Step 1: Type resolution
    print(f"\n  STEP 1: Resolve field path to ISA bit range")
    isa_bits = isa_type.get_bits_by_struct_field(field_path)
    if isa_bits:
        h, l = isa_bits
        print(f"    instr_isa.{field_path} -> ISA[{h}:{l}] ({h-l+1} bits)")
    else:
        print(f"    FAILED: Could not resolve field path")
        return
    
    # Step 2: Find all matching reverse map entries
    print(f"\n  STEP 2: Search reverse map for ISA[{h}:{l}]")
    candidates = []
    for key, stored in mapping.reverse_map.items():
        var, rh, rl = parse_range(key)
        if var == 'instr_isa' and rh is not None:
            if h <= rh and l >= rl:
                entry_list = stored if isinstance(stored, list) else [stored]
                for entry in entry_list:
                    width = rh - rl + 1
                    is_ternary = entry.get('type') == 'TernaryOpExpr'
                    candidates.append({
                        'key': key, 'width': width,
                        'dest': entry['dest_range'],
                        'type': entry.get('type', '?'),
                        'is_ternary': is_ternary,
                        'range_high': rh, 'range_low': rl,
                        'dest_high': entry['high_bit'], 'dest_low': entry['low_bit'],
                        'ternary_branch': entry.get('ternary_branch'),
                        'ternary_condition': entry.get('ternary_condition'),
                    })
    
    # Sort: non-ternary first, then shortest, then lowest
    candidates.sort(key=lambda c: (c['is_ternary'], c['width'], c['range_low']))
    
    print(f"    Found {len(candidates)} covering entries:")
    for i, c in enumerate(candidates):
        marker = " *** BEST ***" if i == 0 else ""
        ternary_info = ""
        if c['is_ternary']:
            ternary_info = f" [branch={c['ternary_branch']}, cond={c['ternary_condition']}]"
        print(f"      {c['key']:25s} -> {c['dest']:30s} ({c['width']}b, {c['type']}){ternary_info}{marker}")
    
    # Step 3: Apply offset formula on best candidate
    if candidates:
        best = candidates[0]
        print(f"\n  STEP 3: Apply offset formula")
        print(f"    Best match: {best['key']} -> {best['dest']}")
        print(f"    Source range: [{best['range_high']}:{best['range_low']}]")
        print(f"    Dest range:   [{best['dest_high']}:{best['dest_low']}]")
        
        offset_high = best['range_high'] - h
        offset_low = l - best['range_low']
        new_dh = best['dest_high'] - offset_high
        new_dl = best['dest_low'] + offset_low
        
        print(f"    offset_from_high = {best['range_high']} - {h} = {offset_high}")
        print(f"    offset_from_low  = {l} - {best['range_low']} = {offset_low}")
        print(f"    new_dest_high = {best['dest_high']} - {offset_high} = {new_dh}")
        print(f"    new_dest_low  = {best['dest_low']} + {offset_low} = {new_dl}")
        print(f"    Result: instr_simd[{new_dh}:{new_dl}] ({new_dh - new_dl + 1} bits)")
    
    # Step 4: Actual translation
    print(f"\n  STEP 4: mapping.translate() result")
    result = mapping.translate('instr_isa', field_path)
    print(f"    {result}")


def main():
    mapping, isa_type = setup()
    
    print("="*70)
    print("CONSTRAINT #26 TRANSLATION WALKTHROUGH")
    print("="*70)
    print("""
Original constraint (first clause):
  instr_isa.src_mem_pattern.t.start_addr.addr_reg.reserved0[0] == 32'h0
  && instr_isa.src_mem_pattern.t.start_addr.addr_reg.reserved0[1] == 32'h0
  && (instr_isa.src_mem_pattern.t.start_addr.addr_reg.marker & 32'hc0 == ...)
  && instr_isa.src_mem_pattern.t.start_addr.addr_reg.regnum < ...
""")
    
    # Trace each unique field in the constraint
    fields = [
        "src_mem_pattern.t.start_addr.addr_reg.reserved0[0]",
        "src_mem_pattern.t.start_addr.addr_reg.reserved0[1]",
        "src_mem_pattern.t.start_addr.addr_reg.marker",
        "src_mem_pattern.t.start_addr.addr_reg.regnum",
        # Also trace addr_immediate (union sibling)
        "src_mem_pattern.t.start_addr.addr_immediate",
        # Also trace num_elem with array index
        "src_mem_pattern.t.num_elem[0]",
    ]
    
    for field in fields:
        trace_field(mapping, isa_type, field)
    
    print(f"\n{'='*70}")
    print("WALKTHROUGH COMPLETE")
    print(f"{'='*70}")


if __name__ == "__main__":
    main()