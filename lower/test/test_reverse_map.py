"""
Test and analysis for the reverse map in MappingRelation (mappings.py).
Inspects reverse map entries, checks for overlaps, coverage gaps, and ambiguities.
Usage: python test/test_reverse_map.py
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
from src.util import init_debug_logger, DEBUG_ENABLED, DEBUG_VERBOSITY, EVALUATE_LOG_FILE, TRANSLATE_LOG_FILE


def setup():
    """Compile and evaluate decoder file, build mapping relation."""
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
    return mapping


def parse_range(key):
    """Parse 'variable[high:low]' into (variable, high, low)."""
    m = re.match(r'^(\w+)\[(\d+):(\d+)\]$', key)
    if m:
        return m.group(1), int(m.group(2)), int(m.group(3))
    return None, None, None


def test_dump_reverse_map():
    """Dump all reverse map entries sorted by source low bit."""
    mapping = setup()
    
    print("="*60)
    print("REVERSE MAP DUMP")
    print("="*60)
    
    entries = []
    for key, stored in mapping.reverse_map.items():
        var, high, low = parse_range(key)
        entry_list = stored if isinstance(stored, list) else [stored]
        for entry in entry_list:
            entries.append({
                'source_key': key,
                'source_var': var,
                'source_high': high,
                'source_low': low,
                'source_width': high - low + 1 if high is not None else 0,
                'dest_range': entry['dest_range'] if isinstance(entry, dict) else str(entry),
                'dest_high': entry.get('high_bit'),
                'dest_low': entry.get('low_bit'),
                'type': entry.get('type', '?'),
                'length': entry.get('length', '?'),
            })
    
    entries.sort(key=lambda e: (e['source_var'] or '', e['source_low'] or 0))
    
    for e in entries:
        print(f"  {e['source_key']:25s} -> {e['dest_range']:30s} ({e['length']}b, {e['type']})")
    
    print(f"\nTotal entries: {len(entries)}")
    print(f"Total unique source keys: {len(mapping.reverse_map)}")
    print()
    assert len(entries) > 0, "reverse map should have entries"


def _get_entries():
    """Helper to get entries for analysis functions."""
    mapping = setup()
    entries = []
    for key, stored in mapping.reverse_map.items():
        var, high, low = parse_range(key)
        entry_list = stored if isinstance(stored, list) else [stored]
        for entry in entry_list:
            entries.append({
                'source_key': key,
                'source_var': var,
                'source_high': high,
                'source_low': low,
                'source_width': high - low + 1 if high is not None else 0,
                'dest_range': entry['dest_range'] if isinstance(entry, dict) else str(entry),
                'dest_high': entry.get('high_bit'),
                'dest_low': entry.get('low_bit'),
                'type': entry.get('type', '?'),
                'length': entry.get('length', '?'),
            })
    entries.sort(key=lambda e: (e['source_var'] or '', e['source_low'] or 0))
    return entries


def test_analyze_overlaps(entries=None):
    """Find source ranges that overlap with each other (same variable)."""
    if entries is None:
        entries = _get_entries()
    print("="*60)
    print("OVERLAP ANALYSIS")
    print("="*60)
    
    # Group by variable
    by_var = {}
    for e in entries:
        var = e['source_var']
        if var:
            by_var.setdefault(var, []).append(e)
    
    overlap_count = 0
    for var, var_entries in by_var.items():
        # Sort by low bit
        sorted_e = sorted(var_entries, key=lambda x: x['source_low'])
        for i in range(len(sorted_e)):
            for j in range(i + 1, len(sorted_e)):
                a = sorted_e[i]
                b = sorted_e[j]
                # Check overlap: a and b overlap if a.high >= b.low and b.high >= a.low
                if a['source_high'] >= b['source_low'] and b['source_high'] >= a['source_low']:
                    overlap_bits = min(a['source_high'], b['source_high']) - max(a['source_low'], b['source_low']) + 1
                    print(f"  OVERLAP: {a['source_key']} and {b['source_key']} share {overlap_bits} bits")
                    print(f"    {a['source_key']} -> {a['dest_range']}")
                    print(f"    {b['source_key']} -> {b['dest_range']}")
                    overlap_count += 1
    
    if overlap_count == 0:
        print("  No overlaps found.")
    else:
        print(f"\nTotal overlapping pairs: {overlap_count}")
    print()


def test_analyze_duplicates(entries=None):
    """Find source keys that map to multiple destinations."""
    if entries is None:
        entries = _get_entries()
    print("="*60)
    print("DUPLICATE SOURCE KEY ANALYSIS")
    print("="*60)
    
    # Group entries by source key
    by_key = {}
    for e in entries:
        by_key.setdefault(e['source_key'], []).append(e)
    
    dup_count = 0
    for key, key_entries in by_key.items():
        if len(key_entries) > 1:
            print(f"  {key} has {len(key_entries)} mappings:")
            for e in key_entries:
                print(f"    -> {e['dest_range']} ({e['type']})")
            dup_count += 1
    
    if dup_count == 0:
        print("  No duplicate source keys.")
    else:
        print(f"\nTotal keys with multiple mappings: {dup_count}")
    print()


def test_analyze_coverage():
    """Check which ISA bits are covered by reverse map entries."""
    mapping = setup()
    
    print("="*60)
    print("ISA BIT COVERAGE ANALYSIS")
    print("="*60)
    
    # Track covered bits for instr_isa
    covered = set()
    for key, stored in mapping.reverse_map.items():
        var, high, low = parse_range(key)
        if var == 'instr_isa' and high is not None:
            for bit in range(low, high + 1):
                covered.add(bit)
    
    # ISA struct is 512 bits [511:0]
    total_bits = 512
    uncovered = set(range(total_bits)) - covered
    
    print(f"  ISA total bits: {total_bits}")
    print(f"  Covered bits: {len(covered)}")
    print(f"  Uncovered bits: {len(uncovered)}")
    
    if uncovered:
        # Group into ranges
        uncovered_sorted = sorted(uncovered)
        ranges = []
        start = uncovered_sorted[0]
        end = start
        for b in uncovered_sorted[1:]:
            if b == end + 1:
                end = b
            else:
                ranges.append((end, start))
                start = b
                end = b
        ranges.append((end, start))
        
        print(f"  Uncovered ranges:")
        for h, l in sorted(ranges, reverse=True):
            print(f"    [{h}:{l}] ({h - l + 1} bits)")
    print()


def test_analyze_dest_coverage():
    """Check which SIMD bits are mapped to by reverse map."""
    mapping = setup()
    
    print("="*60)
    print("SIMD DESTINATION COVERAGE ANALYSIS")
    print("="*60)
    
    # Collect all destination ranges
    dest_ranges = []
    for key, stored in mapping.reverse_map.items():
        entry_list = stored if isinstance(stored, list) else [stored]
        for entry in entry_list:
            if isinstance(entry, dict) and entry.get('high_bit') is not None:
                dest_ranges.append((entry['high_bit'], entry['low_bit']))
    
    dest_ranges.sort(key=lambda x: x[1])
    
    print(f"  Destination ranges (sorted by low bit):")
    for h, l in dest_ranges:
        print(f"    instr_simd[{h}:{l}] ({h - l + 1} bits)")
    
    # Check for gaps
    covered = set()
    for h, l in dest_ranges:
        for b in range(l, h + 1):
            covered.add(b)
    
    # SIMD is 2048 bits but we only care about mapped bits
    max_bit = max(covered) if covered else 0
    print(f"\n  Lowest mapped bit: {min(covered) if covered else 'N/A'}")
    print(f"  Highest mapped bit: {max_bit}")
    print(f"  Total unique dest bits covered: {len(covered)}")
    print()


def test_analyze_all_isa_fields():
    """Translate all ISA fields and show which reverse map entry each uses."""
    mapping = setup()
    
    # Get ISA and SIMD type structs for field resolution
    context = mapping.global_context.functions.get(mapping.context_name)
    isa_var = context.variables.get('instr_isa')
    isa_type = context.type_db.get_type(isa_var.data_type) if isa_var else None
    simd_var = context.variables.get('instr_simd')
    simd_type = context.type_db.get_type(simd_var.data_type) if simd_var else None
    
    # All unique field paths from result.txt constraints
    fields = [
        "accumulator_cmd", "in_dtype", "out_dtype", "num_active_channels",
        "imm0_src", "op0", "op1", "reverse_operands", "imm1_src",
        "events.wait_mode", "events.wait_idx", "events.update_mode", "events.update_idx",
        "reserved0[0]", "reserved0[1]", "reserved0[2]",
        "imm0.imm_bitvec_uint32", "imm0.imm_ptr",
        "imm0.imm_reg.regnum", "imm0.imm_reg.reserved0[0]",
        "imm0.imm_reg.reserved0[1]", "imm0.imm_reg.reserved0[2]",
        "imm1.imm_bitvec_uint32", "imm1.imm_ptr",
        "imm1.imm_reg.regnum", "imm1.imm_reg.reserved0[0]",
        "imm1.imm_reg.reserved0[1]", "imm1.imm_reg.reserved0[2]",
        "src_mem_pattern.t.start_addr.addr_immediate",
        "src_mem_pattern.t.start_addr.addr_reg.marker",
        "src_mem_pattern.t.start_addr.addr_reg.regnum",
        "src_mem_pattern.t.start_addr.addr_reg.reserved0[0]",
        "src_mem_pattern.t.start_addr.addr_reg.reserved0[1]",
        "src_mem_pattern.t.num_elem[0]",
        "src_mem_pattern.t.num_elem[1]",
        "src_mem_pattern.t.num_elem[2]",
        "src_mem_pattern.i.p.data_addr.addr_immediate",
        "src_mem_pattern.i.p.data_addr.addr_reg.marker",
        "src_mem_pattern.i.p.data_addr.addr_reg.regnum",
        "src_mem_pattern.i.p.data_addr.addr_reg.reserved0[0]",
        "src_mem_pattern.i.p.data_addr.addr_reg.reserved0[1]",
        "src_mem_pattern.i.p.index_addr.addr_immediate",
        "src_mem_pattern.i.p.index_addr.addr_reg.marker",
        "src_mem_pattern.i.p.index_addr.addr_reg.regnum",
        "src_mem_pattern.i.p.index_addr.addr_reg.reserved0[0]",
        "src_mem_pattern.i.p.index_addr.addr_reg.reserved0[1]",
        "src_mem_pattern.i.p.num_elem",
        "dst_mem_pattern.t.start_addr.addr_immediate",
        "dst_mem_pattern.t.start_addr.addr_reg.marker",
        "dst_mem_pattern.t.start_addr.addr_reg.regnum",
        "dst_mem_pattern.t.start_addr.addr_reg.reserved0[0]",
        "dst_mem_pattern.t.start_addr.addr_reg.reserved0[1]",
        "dst_mem_pattern.t.num_elem[0]",
        "dst_mem_pattern.t.num_elem[1]",
        "dst_mem_pattern.t.num_elem[2]",
        "dst_mem_pattern.i.p.data_addr.addr_immediate",
        "dst_mem_pattern.i.p.data_addr.addr_reg.marker",
        "dst_mem_pattern.i.p.data_addr.addr_reg.regnum",
        "dst_mem_pattern.i.p.data_addr.addr_reg.reserved0[0]",
        "dst_mem_pattern.i.p.data_addr.addr_reg.reserved0[1]",
        "dst_mem_pattern.i.p.index_addr.addr_immediate",
        "dst_mem_pattern.i.p.index_addr.addr_reg.marker",
        "dst_mem_pattern.i.p.index_addr.addr_reg.regnum",
        "dst_mem_pattern.i.p.index_addr.addr_reg.reserved0[0]",
        "dst_mem_pattern.i.p.index_addr.addr_reg.reserved0[1]",
        "dst_mem_pattern.i.p.num_elem",
    ]
    
    print("="*60)
    print("ISA FIELD TRANSLATION ANALYSIS")
    print(f"Total fields: {len(fields)}")
    print("="*60)
    
    for field in fields:
        # Step 1: Resolve field to ISA bit range
        isa_bits = isa_type.get_bits_by_struct_field(field) if isa_type else None
        
        # Step 2: Find matching reverse map entries
        matching_entries = []
        if isa_bits:
            src_high, src_low = isa_bits
            for key, stored in mapping.reverse_map.items():
                var, rh, rl = parse_range(key)
                if var == 'instr_isa' and rh is not None:
                    if src_high <= rh and src_low >= rl:
                        width = rh - rl + 1
                        entry_list = stored if isinstance(stored, list) else [stored]
                        for entry in entry_list:
                            matching_entries.append({
                                'range': key,
                                'width': width,
                                'dest': entry['dest_range'] if isinstance(entry, dict) else str(entry),
                                'type': entry.get('type', '?'),
                                'ternary_branch': entry.get('ternary_branch'),
                                'ternary_condition': entry.get('ternary_condition'),
                            })
        
        # Step 3: Translate
        result = mapping.translate('instr_isa', field)
        
        # Print analysis
        isa_str = f"[{isa_bits[0]}:{isa_bits[1]}]" if isa_bits else "???"
        print(f"\n  instr_isa.{field}")
        print(f"    ISA bits: {isa_str} ({isa_bits[0]-isa_bits[1]+1}b)" if isa_bits else f"    ISA bits: UNRESOLVED")
        print(f"    Matching reverse map entries ({len(matching_entries)}):")
        # Sort to match _read_reverse_map priority: non-ternary first, then shortest, then lowest
        matching_entries.sort(key=lambda x: (1 if x['type'] == 'TernaryOpExpr' else 0, x['width']))
        for me in matching_entries:
            selected = " <-- SELECTED" if len(matching_entries) > 0 and me == matching_entries[0] else ""
            ternary_info = ""
            if me['type'] == 'TernaryOpExpr':
                branch = me.get('ternary_branch', '?')
                condition = me.get('ternary_condition', '?')
                ternary_info = f" [branch={branch}, cond={condition}]"
            print(f"      {me['range']:25s} -> {me['dest']:30s} ({me['width']}b, {me['type']}){ternary_info}{selected}")
        # Resolve SIMD bit range to field name
        simd_field_str = ""
        if result and simd_type:
            m = re.match(r'instr_simd\[(\d+):(\d+)\]', result)
            if m:
                sh, sl = int(m.group(1)), int(m.group(2))
                field_info = simd_type.get_struct_field_by_bits(sh, sl)
                if field_info:
                    fname, fslice = field_info
                    if fslice is None or fslice == (0, 0):
                        simd_field_str = f" => instr_simd.{fname} (exact)"
                    else:
                        simd_field_str = f" => instr_simd.{fname}[{fslice[0]}:{fslice[1]}]"
        print(f"    Translation result: {result}")
        if simd_field_str:
            print(f"    SIMD field:{simd_field_str}")
    
    print()


if __name__ == "__main__":
    test_dump_reverse_map()
    entries = _get_entries()
    test_analyze_overlaps(entries)
    test_analyze_duplicates(entries)
    test_analyze_coverage()
    test_analyze_dest_coverage()
    test_analyze_all_isa_fields()
