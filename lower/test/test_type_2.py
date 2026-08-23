"""
Test for reverse bit-range-to-fieldname lookup on nx_simd_instr_t (instr_simd).
Given instr_simd[H:L], resolve to the corresponding field name.
Usage: python test/test_type_2.py
"""

import sys
import os

ROOT_DIR = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT_DIR)
os.chdir(ROOT_DIR)

import pyslang
from src.context.type_database import TypeDatabase


def compile_file(filelist):
    compilation = pyslang.Compilation()
    for file in filelist:
        compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(file))
    return compilation


def get_simd_struct():
    compilation = compile_file(["benchmark/example/decodef.sv"])
    db = TypeDatabase(compilation)
    return db.get_type("nx_simd_instr_t")


def test_simd_bit_to_field():
    """Test resolving ALL instr_simd bit ranges from result.txt to field names.
    
    nx_simd_instr_t layout (2048 bits, high to low):
      [2047:2040] instr_id (8b)
      [2039:1024] unique_nx_simd_instr (1016b union)
      [1023:1016] opcode (8b)
      [1015:984]  semaphore_value (32b)
      [983:976]   update_idx (8b)
      [975:968]   update_mode (8b)
      [967:960]   wait_idx (8b)
      [959:952]   wait_mode (8b)
      [951:951]   en_perf_mode (1b)
      [950:950]   en_2x_one_port (1b)
      [949:949]   en_two_port (1b)
      [948:948]   en_4x_two_port (1b)
      [947:947]   wr1_en (1b)
      [946:946]   wr_en (1b)
      [945:945]   rd1_en (1b)
      [944:944]   rd0_en (1b)
      [943:784]   rd0_mem_pattern (160b union)
      [783:624]   rd1_mem_pattern (160b union)
      [623:464]   wr_mem_pattern (160b union)
      [463:456]   num_partitions (8b)
      [455:424]   imm_value0 (32b)
      [423:392]   imm_value1 (32b)
      [391:360]   imm_value2 (32b)
      [359:328]   imm_value3 (32b)
      [327:296]   imm_value4 (32b)
      [295:264]   imm_value5 (32b)
      [263:232]   imm_value6 (32b)
      [231:200]   imm_value7 (32b)
      [199:168]   imm_value8 (32b)
      [167:136]   imm_value9 (32b)
      [135:104]   imm_value10 (32b)
      [103:72]    imm_value11 (32b)
      [71:40]     imm_value12 (32b)
      [39:16]     pc (24b)
      [15:0]      dbg (16b)
    """
    ts = get_simd_struct()
    assert ts is not None, "nx_simd_instr_t not found"
    
    # All instr_simd[H:L] ranges from result.txt translated constraints
    # (high, low, expected_field_or_None)
    # None means it's a sub-range within a field (partial match)
    # Return format: (field_name, (slice_high, slice_low))
    # (0,0) = exact match, otherwise relative slice within the field
    E = None  # shorthand for exact match (Bug-2 convention: None = full field)
    
    test_cases = [
        # === Exact field matches (from result.txt where range = full field) ===
        (15, 0, ("dbg", E)),                     # result.txt: instr_simd[15:0]
        (39, 16, ("pc", E)),                     # result.txt: instr_simd[39:16]
        (71, 40, ("imm_value12", E)),            # result.txt: instr_simd[71:40]
        (103, 72, ("imm_value11", E)),           # result.txt: instr_simd[103:72]
        (135, 104, ("imm_value10", E)),          # result.txt: instr_simd[135:104]
        (167, 136, ("imm_value9", E)),           # result.txt: instr_simd[167:136]
        (199, 168, ("imm_value8", E)),           # result.txt: instr_simd[199:168]
        (231, 200, ("imm_value7", E)),           # result.txt: instr_simd[231:200]
        (263, 232, ("imm_value6", E)),           # result.txt: instr_simd[263:232]
        (295, 264, ("imm_value5", E)),           # result.txt: instr_simd[295:264]
        (327, 296, ("imm_value4", E)),           # result.txt: instr_simd[327:296]
        (359, 328, ("imm_value3", E)),           # result.txt: instr_simd[359:328]
        (391, 360, ("imm_value2", E)),           # result.txt: instr_simd[391:360]
        (423, 392, ("imm_value1", E)),           # result.txt: instr_simd[423:392]
        (455, 424, ("imm_value0", E)),           # result.txt: instr_simd[455:424]
        (463, 456, ("num_partitions", E)),       # result.txt: instr_simd[463:456]
        (623, 464, ("wr_mem_pattern", E)),       # result.txt: instr_simd[623:464]
        (783, 624, ("rd1_mem_pattern", E)),      # result.txt: instr_simd[783:624]
        (943, 784, ("rd0_mem_pattern", E)),      # result.txt: instr_simd[943:784]
        (959, 952, ("wait_mode", E)),            # result.txt: instr_simd[959:952]
        (967, 960, ("wait_idx", E)),             # result.txt: instr_simd[967:960]
        (975, 968, ("update_mode", E)),          # result.txt: instr_simd[975:968]
        (983, 976, ("update_idx", E)),           # result.txt: instr_simd[983:976]
        (1015, 984, ("semaphore_value", E)),     # result.txt: instr_simd[1015:984]
        (1023, 1016, ("opcode", E)),             # result.txt: instr_simd[1023:1016]
        
        # === Sub-ranges from result.txt (partial slices within 32b imm fields) ===
        # imm_value6 is [263:232], so [239:232] = bits [7:0] within it
        (239, 232, ("imm_value6", (7, 0))),     # result.txt: instr_simd[239:232]
        (247, 240, ("imm_value6", (15, 8))),    # result.txt: instr_simd[247:240]
        (255, 248, ("imm_value6", (23, 16))),   # result.txt: instr_simd[255:248]
        # imm_value5 is [295:264]
        (279, 272, ("imm_value5", (15, 8))),    # result.txt: instr_simd[279:272]
        (287, 280, ("imm_value5", (23, 16))),   # result.txt: instr_simd[287:280]
        # imm_value4 is [327:296]
        (303, 296, ("imm_value4", (7, 0))),     # result.txt: instr_simd[303:296]
        (311, 304, ("imm_value4", (15, 8))),    # result.txt: instr_simd[311:304]
        (319, 312, ("imm_value4", (23, 16))),   # result.txt: instr_simd[319:312]
        # imm_value0 is [455:424]
        (431, 424, ("imm_value0", (7, 0))),     # result.txt: instr_simd[431:424]
        (439, 432, ("imm_value0", (15, 8))),    # result.txt: instr_simd[439:432]
        (455, 448, ("imm_value0", (31, 24))),   # result.txt: instr_simd[455:448]
        # 1-bit fields zone [951:944] spans 8 separate 1-bit fields — cannot resolve
        (951, 944, None),   # result.txt: instr_simd[951:944] — spans en_perf_mode..rd0_en
        
        # Sub-ranges from result.txt within unique_nx_simd_instr[2039:1024]
        # The union resolves into dve_nx_simd_instr.rsvd_fields[511:0] → simd[1535:1024]
        # Field path: "dve_nx_simd_instr.rsvd_fields" with relative slice
        (1127, 1120, ("dve_nx_simd_instr.rsvd_fields", (103, 96))),   # result.txt: isa.accumulator_cmd
        (1135, 1128, ("dve_nx_simd_instr.rsvd_fields", (111, 104))),  # result.txt: isa.reserved0[2]
        (1143, 1136, ("dve_nx_simd_instr.rsvd_fields", (119, 112))),  # result.txt: isa.reserved0[1]
        (1151, 1144, ("dve_nx_simd_instr.rsvd_fields", (127, 120))),  # result.txt: isa.reserved0[0]
        (1159, 1152, ("dve_nx_simd_instr.rsvd_fields", (135, 128))),  # result.txt: isa...regnum
        (1167, 1160, ("dve_nx_simd_instr.rsvd_fields", (143, 136))),  # result.txt: isa...reserved0[1]
        (1175, 1168, ("dve_nx_simd_instr.rsvd_fields", (151, 144))),  # result.txt: isa...reserved0[0]
        (1183, 1152, ("dve_nx_simd_instr.rsvd_fields", (159, 128))),  # result.txt: isa...addr_immediate
        (1191, 1184, ("dve_nx_simd_instr.rsvd_fields", (167, 160))),  # result.txt: isa.i.p...regnum
        (1199, 1192, ("dve_nx_simd_instr.rsvd_fields", (175, 168))),  # result.txt: isa.i.p...reserved0[1]
        (1207, 1200, ("dve_nx_simd_instr.rsvd_fields", (183, 176))),  # result.txt: isa.i.p...reserved0[0]
        (1215, 1208, ("dve_nx_simd_instr.rsvd_fields", (191, 184))),  # result.txt: isa.i.p...marker
        (1231, 1216, ("dve_nx_simd_instr.rsvd_fields", (207, 192))),  # result.txt: isa.i.p.num_elem
        (1247, 1232, ("dve_nx_simd_instr.rsvd_fields", (223, 208))),  # result.txt: isa.t.num_elem[2]
        (1263, 1248, ("dve_nx_simd_instr.rsvd_fields", (239, 224))),  # result.txt: isa.t.num_elem[1]
        (1279, 1264, ("dve_nx_simd_instr.rsvd_fields", (255, 240))),  # result.txt: isa.t.num_elem[0]
        (1415, 1408, ("dve_nx_simd_instr.rsvd_fields", (391, 384))),  # result.txt: isa.dst...regnum
        (1423, 1416, ("dve_nx_simd_instr.rsvd_fields", (399, 392))),  # result.txt: isa.dst...reserved0[1]
        (1431, 1424, ("dve_nx_simd_instr.rsvd_fields", (407, 400))),  # result.txt: isa.dst...reserved0[0]
        (1439, 1408, ("dve_nx_simd_instr.rsvd_fields", (415, 384))),  # result.txt: isa.dst...addr_immediate
        (1447, 1440, ("dve_nx_simd_instr.rsvd_fields", (423, 416))),  # result.txt: isa.dst.i.p...regnum
        (1455, 1448, ("dve_nx_simd_instr.rsvd_fields", (431, 424))),  # result.txt: isa.dst.i.p...reserved0[1]
        (1463, 1456, ("dve_nx_simd_instr.rsvd_fields", (439, 432))),  # result.txt: isa.dst.i.p...reserved0[0]
        (1471, 1464, ("dve_nx_simd_instr.rsvd_fields", (447, 440))),  # result.txt: isa.dst.i.p...marker
        (1487, 1472, ("dve_nx_simd_instr.rsvd_fields", (463, 448))),  # result.txt: isa.dst.i.p.num_elem
        (1503, 1488, ("dve_nx_simd_instr.rsvd_fields", (479, 464))),  # result.txt: isa.dst.t.num_elem[2]
        (1519, 1504, ("dve_nx_simd_instr.rsvd_fields", (495, 480))),  # result.txt: isa.dst.t.num_elem[1]
        (1535, 1520, ("dve_nx_simd_instr.rsvd_fields", (511, 496))),  # result.txt: isa.dst.t.num_elem[0]
    ]
    
    print("="*60)
    print("TEST: Bit Range -> Field Name on nx_simd_instr_t")
    print(f"Total test cases: {len(test_cases)}")
    print("="*60)
    
    passed = 0
    failed = 0
    
    for high, low, expected in test_cases:
        result = ts.get_struct_field_by_bits(high, low)
        if result == expected:
            if result is None:
                print(f"  [PASS] [{high}:{low}] -> None")
            else:
                name, slc = result
                if slc is None:
                    print(f"  [PASS] [{high}:{low}] -> {name} (exact)")
                else:
                    print(f"  [PASS] [{high}:{low}] -> {name}[{slc[0]}:{slc[1]}]")
            passed += 1
        else:
            print(f"  [FAIL] [{high}:{low}] -> {result}, expected {expected}")
            failed += 1
    
    print(f"\nResults: {passed} passed, {failed} failed out of {len(test_cases)}")
    print()
    assert failed == 0, f"{failed} of {len(test_cases)} sub-cases failed in test_simd_bit_to_field"


def test_simd_forward_lookup():
    """Test forward lookup: field name -> bit range on nx_simd_instr_t."""
    ts = get_simd_struct()
    assert ts is not None
    
    test_cases = [
        ("dbg", (15, 0)),
        ("pc", (39, 16)),
        ("imm_value12", (71, 40)),
        ("imm_value11", (103, 72)),
        ("imm_value10", (135, 104)),
        ("imm_value9", (167, 136)),
        ("imm_value8", (199, 168)),
        ("imm_value7", (231, 200)),
        ("imm_value6", (263, 232)),
        ("imm_value5", (295, 264)),
        ("imm_value4", (327, 296)),
        ("imm_value3", (359, 328)),
        ("imm_value2", (391, 360)),
        ("imm_value1", (423, 392)),
        ("imm_value0", (455, 424)),
        ("num_partitions", (463, 456)),
        ("wr_mem_pattern", (623, 464)),
        ("rd1_mem_pattern", (783, 624)),
        ("rd0_mem_pattern", (943, 784)),
        ("rd0_en", (944, 944)),
        ("rd1_en", (945, 945)),
        ("wr_en", (946, 946)),
        ("wr1_en", (947, 947)),
        ("en_4x_two_port", (948, 948)),
        ("en_two_port", (949, 949)),
        ("en_2x_one_port", (950, 950)),
        ("en_perf_mode", (951, 951)),
        ("wait_mode", (959, 952)),
        ("wait_idx", (967, 960)),
        ("update_mode", (975, 968)),
        ("update_idx", (983, 976)),
        ("semaphore_value", (1015, 984)),
        ("opcode", (1023, 1016)),
        ("instr_id", (2047, 2040)),
    ]
    
    print("="*60)
    print("TEST: Field Name -> Bit Range on nx_simd_instr_t")
    print(f"Total test cases: {len(test_cases)}")
    print("="*60)
    
    passed = 0
    failed = 0
    
    for field, expected in test_cases:
        result = ts.get_bits_by_struct_field(field)
        if result == expected:
            print(f"  [PASS] {field} -> [{result[0]}:{result[1]}]")
            passed += 1
        elif result is not None:
            print(f"  [FAIL] {field} -> [{result[0]}:{result[1]}], expected [{expected[0]}:{expected[1]}]")
            failed += 1
        else:
            print(f"  [FAIL] {field} -> None, expected [{expected[0]}:{expected[1]}]")
            failed += 1
    
    print(f"\nResults: {passed} passed, {failed} failed out of {len(test_cases)}")
    print()
    assert failed == 0, f"{failed} of {len(test_cases)} sub-cases failed in test_simd_forward_lookup"


if __name__ == "__main__":
    test_simd_bit_to_field()
    test_simd_forward_lookup()
