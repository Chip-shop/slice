"""
Test for MappingRelation field translation.
Tests ALL instr_isa field paths from constraints translate correctly to instr_simd bit ranges.
Usage: python test/test_mapping.py
"""

import sys
import os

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


def test_field_translation():
    """Test ALL field translations from result.txt constraints.
    
    Reverse map entries:
      instr_isa[511:0]   -> instr_simd[1535:1024] (512b)
      instr_isa[95:32]   -> instr_simd[1015:952]  (64b)
      instr_isa[7:0]     -> instr_simd[1023:1016]  (8b)
      instr_isa[279:272] -> instr_simd[463:456]   (8b)
      instr_isa[287:256] -> instr_simd[455:424]   (32b)
      instr_isa[311:280] -> instr_simd[295:264]   (32b)
      instr_isa[343:312] -> instr_simd[263:232]   (32b)
      instr_isa[351:320] -> instr_simd[359:328]   (32b)
      instr_isa[383:352] -> instr_simd[327:296]   (32b)
      instr_isa[31:16]   -> instr_simd[15:0]      (16b)
    
    Translation: source [SH:SL] within range [RH:RL] -> dest [DH:DL]:
      new_DH = DH - (RH - SH)
      new_DL = DL + (SL - RL)
    
    Most fields are within [511:0]->[1535:1024], so:
      new_DH = 1535 - (511 - SH) = 1024 + SH
      new_DL = 1024 + SL
    """
    mapping = setup()
    
    # All unique field references from result.txt constraints
    # Format: (variable, field, expected_instr_simd_range)
    test_cases = [
        # === Top-level simple fields (within [511:0]->[1535:1024] unless noted) ===
        # accumulator_cmd ISA[103:96]
        ("instr_isa", "accumulator_cmd", "instr_simd[1127:1120]"),
        # in_dtype ISA[263:256], within [287:256]->[455:424]: DH=455-(287-263)=431, DL=424+(256-256)=424
        ("instr_isa", "in_dtype", "instr_simd[431:424]"),
        # out_dtype ISA[271:264], within [287:256]->[455:424]: DH=455-(287-271)=439, DL=424+(264-256)=432
        ("instr_isa", "out_dtype", "instr_simd[439:432]"),
        # num_active_channels ISA[279:272] — exact match
        ("instr_isa", "num_active_channels", "instr_simd[463:456]"),
        # imm0_src ISA[287:280], within [287:256]->[455:424]: DH=455-(287-287)=455, DL=424+(280-256)=448
        ("instr_isa", "imm0_src", "instr_simd[455:448]"),
        # op0 ISA[295:288], within [311:280]->[295:264]: DH=295-(311-295)=279, DL=264+(288-280)=272
        ("instr_isa", "op0", "instr_simd[279:272]"),
        # op1 ISA[303:296], within [311:280]->[295:264]: DH=295-(311-303)=287, DL=264+(296-280)=280
        ("instr_isa", "op1", "instr_simd[287:280]"),
        # reverse_operands ISA[311:304], within [311:280]->[295:264]: DH=295-(311-311)=295, DL=264+(304-280)=288
        ("instr_isa", "reverse_operands", "instr_simd[295:288]"),
        # imm1_src ISA[319:312], within [343:312]->[263:232]: DH=263-(343-319)=239, DL=232+(312-312)=232
        ("instr_isa", "imm1_src", "instr_simd[239:232]"),
        
        # === Events fields (ISA[95:32] -> [1015:952]) ===
        # wait_mode ISA[39:32]: DH=1015-(95-39)=959, DL=952+(32-32)=952
        ("instr_isa", "events.wait_mode", "instr_simd[959:952]"),
        # wait_idx ISA[47:40]: DH=1015-(95-47)=967, DL=952+(40-32)=960
        ("instr_isa", "events.wait_idx", "instr_simd[967:960]"),
        # update_mode ISA[55:48]: DH=1015-(95-55)=975, DL=952+(48-32)=968
        ("instr_isa", "events.update_mode", "instr_simd[975:968]"),
        # update_idx ISA[63:56]: DH=1015-(95-63)=983, DL=952+(56-32)=976
        ("instr_isa", "events.update_idx", "instr_simd[983:976]"),
        
        # === reserved0 array ISA[127:104], within [511:0]->[1535:1024] ===
        ("instr_isa", "reserved0[0]", "instr_simd[1151:1144]"),
        ("instr_isa", "reserved0[1]", "instr_simd[1143:1136]"),
        ("instr_isa", "reserved0[2]", "instr_simd[1135:1128]"),
        
        # === imm0 fields ISA[351:320], [351:320]->[359:328] ===
        # imm_bitvec_uint32 = full 32b
        ("instr_isa", "imm0.imm_bitvec_uint32", "instr_simd[359:328]"),
        # imm_ptr = full 32b
        ("instr_isa", "imm0.imm_ptr", "instr_simd[359:328]"),
        # imm_reg.regnum ISA[327:320], within [343:312]->[263:232]: DH=263-(343-327)=247, DL=232+(320-312)=240
        ("instr_isa", "imm0.imm_reg.regnum", "instr_simd[247:240]"),
        # imm_reg.reserved0[0] ISA[351:344], within [351:320]->[359:328]: DH=359-(351-351)=359, DL=328+(344-320)=352
        ("instr_isa", "imm0.imm_reg.reserved0[0]", "instr_simd[359:352]"),
        # imm_reg.reserved0[1] ISA[343:336], within [343:312]->[263:232]: DH=263-(343-343)=263, DL=232+(336-312)=256
        ("instr_isa", "imm0.imm_reg.reserved0[1]", "instr_simd[263:256]"),
        # imm_reg.reserved0[2] ISA[335:328], within [343:312]->[263:232]: DH=263-(343-335)=255, DL=232+(328-312)=248
        ("instr_isa", "imm0.imm_reg.reserved0[2]", "instr_simd[255:248]"),
        
        # === imm1 fields ISA[383:352], [383:352]->[327:296] ===
        ("instr_isa", "imm1.imm_bitvec_uint32", "instr_simd[327:296]"),
        ("instr_isa", "imm1.imm_ptr", "instr_simd[327:296]"),
        # imm_reg.regnum ISA[359:352]: DH=327-(383-359)=303, DL=296+(352-352)=296
        ("instr_isa", "imm1.imm_reg.regnum", "instr_simd[303:296]"),
        # imm_reg.reserved0[0] ISA[383:376]: DH=327-(383-383)=327, DL=296+(376-352)=320
        ("instr_isa", "imm1.imm_reg.reserved0[0]", "instr_simd[327:320]"),
        # imm_reg.reserved0[1] ISA[375:368]: DH=327-(383-375)=319, DL=296+(368-352)=312
        ("instr_isa", "imm1.imm_reg.reserved0[1]", "instr_simd[319:312]"),
        # imm_reg.reserved0[2] ISA[367:360]: DH=327-(383-367)=311, DL=296+(360-352)=304
        ("instr_isa", "imm1.imm_reg.reserved0[2]", "instr_simd[311:304]"),
        
        # === src_mem_pattern tensor path, within [511:0]->[1535:1024] ===
        # t.start_addr.addr_immediate ISA[159:128]
        ("instr_isa", "src_mem_pattern.t.start_addr.addr_immediate", "instr_simd[1183:1152]"),
        # t.start_addr.addr_reg.marker ISA[159:152]
        ("instr_isa", "src_mem_pattern.t.start_addr.addr_reg.marker", "instr_simd[1183:1176]"),
        # t.start_addr.addr_reg.regnum ISA[135:128]
        ("instr_isa", "src_mem_pattern.t.start_addr.addr_reg.regnum", "instr_simd[1159:1152]"),
        # t.start_addr.addr_reg.reserved0[0] ISA[151:144]
        ("instr_isa", "src_mem_pattern.t.start_addr.addr_reg.reserved0[0]", "instr_simd[1175:1168]"),
        # t.start_addr.addr_reg.reserved0[1] ISA[143:136]
        ("instr_isa", "src_mem_pattern.t.start_addr.addr_reg.reserved0[1]", "instr_simd[1167:1160]"),
        # t.num_elem[0] ISA[255:240]
        ("instr_isa", "src_mem_pattern.t.num_elem[0]", "instr_simd[1279:1264]"),
        # t.num_elem[1] ISA[239:224]
        ("instr_isa", "src_mem_pattern.t.num_elem[1]", "instr_simd[1263:1248]"),
        # t.num_elem[2] ISA[223:208]
        ("instr_isa", "src_mem_pattern.t.num_elem[2]", "instr_simd[1247:1232]"),
        
        # === src_mem_pattern indirect path ===
        # i.p.data_addr.addr_immediate ISA[191:160]
        ("instr_isa", "src_mem_pattern.i.p.data_addr.addr_immediate", "instr_simd[1215:1184]"),
        # i.p.data_addr.addr_reg.marker ISA[191:184]
        ("instr_isa", "src_mem_pattern.i.p.data_addr.addr_reg.marker", "instr_simd[1215:1208]"),
        # i.p.data_addr.addr_reg.regnum ISA[167:160]
        ("instr_isa", "src_mem_pattern.i.p.data_addr.addr_reg.regnum", "instr_simd[1191:1184]"),
        # i.p.data_addr.addr_reg.reserved0[0] ISA[183:176]
        ("instr_isa", "src_mem_pattern.i.p.data_addr.addr_reg.reserved0[0]", "instr_simd[1207:1200]"),
        # i.p.data_addr.addr_reg.reserved0[1] ISA[175:168]
        ("instr_isa", "src_mem_pattern.i.p.data_addr.addr_reg.reserved0[1]", "instr_simd[1199:1192]"),
        # i.p.index_addr.addr_immediate ISA[159:128]
        ("instr_isa", "src_mem_pattern.i.p.index_addr.addr_immediate", "instr_simd[1183:1152]"),
        # i.p.index_addr.addr_reg.marker ISA[159:152]
        ("instr_isa", "src_mem_pattern.i.p.index_addr.addr_reg.marker", "instr_simd[1183:1176]"),
        # i.p.index_addr.addr_reg.regnum ISA[135:128]
        ("instr_isa", "src_mem_pattern.i.p.index_addr.addr_reg.regnum", "instr_simd[1159:1152]"),
        # i.p.index_addr.addr_reg.reserved0[0] ISA[151:144]
        ("instr_isa", "src_mem_pattern.i.p.index_addr.addr_reg.reserved0[0]", "instr_simd[1175:1168]"),
        # i.p.index_addr.addr_reg.reserved0[1] ISA[143:136]
        ("instr_isa", "src_mem_pattern.i.p.index_addr.addr_reg.reserved0[1]", "instr_simd[1167:1160]"),
        # i.p.num_elem ISA[207:192]
        ("instr_isa", "src_mem_pattern.i.p.num_elem", "instr_simd[1231:1216]"),
        
        # === dst_mem_pattern tensor path, within [511:0]->[1535:1024] ===
        # t.start_addr.addr_immediate ISA[415:384]
        ("instr_isa", "dst_mem_pattern.t.start_addr.addr_immediate", "instr_simd[1439:1408]"),
        # t.start_addr.addr_reg.marker ISA[415:408]
        ("instr_isa", "dst_mem_pattern.t.start_addr.addr_reg.marker", "instr_simd[1439:1432]"),
        # t.start_addr.addr_reg.regnum ISA[391:384]
        ("instr_isa", "dst_mem_pattern.t.start_addr.addr_reg.regnum", "instr_simd[1415:1408]"),
        # t.start_addr.addr_reg.reserved0[0] ISA[407:400]
        ("instr_isa", "dst_mem_pattern.t.start_addr.addr_reg.reserved0[0]", "instr_simd[1431:1424]"),
        # t.start_addr.addr_reg.reserved0[1] ISA[399:392]
        ("instr_isa", "dst_mem_pattern.t.start_addr.addr_reg.reserved0[1]", "instr_simd[1423:1416]"),
        # t.num_elem[0] ISA[511:496]
        ("instr_isa", "dst_mem_pattern.t.num_elem[0]", "instr_simd[1535:1520]"),
        # t.num_elem[1] ISA[495:480]
        ("instr_isa", "dst_mem_pattern.t.num_elem[1]", "instr_simd[1519:1504]"),
        # t.num_elem[2] ISA[479:464]
        ("instr_isa", "dst_mem_pattern.t.num_elem[2]", "instr_simd[1503:1488]"),
        
        # === dst_mem_pattern indirect path ===
        # i.p.data_addr.addr_immediate ISA[447:416]
        ("instr_isa", "dst_mem_pattern.i.p.data_addr.addr_immediate", "instr_simd[1471:1440]"),
        # i.p.data_addr.addr_reg.marker ISA[447:440]
        ("instr_isa", "dst_mem_pattern.i.p.data_addr.addr_reg.marker", "instr_simd[1471:1464]"),
        # i.p.data_addr.addr_reg.regnum ISA[423:416]
        ("instr_isa", "dst_mem_pattern.i.p.data_addr.addr_reg.regnum", "instr_simd[1447:1440]"),
        # i.p.data_addr.addr_reg.reserved0[0] ISA[439:432]
        ("instr_isa", "dst_mem_pattern.i.p.data_addr.addr_reg.reserved0[0]", "instr_simd[1463:1456]"),
        # i.p.data_addr.addr_reg.reserved0[1] ISA[431:424]
        ("instr_isa", "dst_mem_pattern.i.p.data_addr.addr_reg.reserved0[1]", "instr_simd[1455:1448]"),
        # i.p.index_addr.addr_immediate ISA[415:384]
        ("instr_isa", "dst_mem_pattern.i.p.index_addr.addr_immediate", "instr_simd[1439:1408]"),
        # i.p.index_addr.addr_reg.marker ISA[415:408]
        ("instr_isa", "dst_mem_pattern.i.p.index_addr.addr_reg.marker", "instr_simd[1439:1432]"),
        # i.p.index_addr.addr_reg.regnum ISA[391:384]
        ("instr_isa", "dst_mem_pattern.i.p.index_addr.addr_reg.regnum", "instr_simd[1415:1408]"),
        # i.p.index_addr.addr_reg.reserved0[0] ISA[407:400]
        ("instr_isa", "dst_mem_pattern.i.p.index_addr.addr_reg.reserved0[0]", "instr_simd[1431:1424]"),
        # i.p.index_addr.addr_reg.reserved0[1] ISA[399:392]
        ("instr_isa", "dst_mem_pattern.i.p.index_addr.addr_reg.reserved0[1]", "instr_simd[1423:1416]"),
        # i.p.num_elem ISA[463:448]
        ("instr_isa", "dst_mem_pattern.i.p.num_elem", "instr_simd[1487:1472]"),
    ]
    
    print("="*60)
    print("TEST: Field Translation (instr_isa -> instr_simd)")
    print(f"Total test cases: {len(test_cases)}")
    print("="*60)
    
    passed = 0
    failed = 0
    
    for variable, field, expected in test_cases:
        result = mapping.translate(variable, field)
        if result == expected:
            print(f"  [PASS] {variable}.{field} -> {result}")
            passed += 1
        else:
            print(f"  [FAIL] {variable}.{field} -> {result}, expected {expected}")
            failed += 1
    
    print(f"\nResults: {passed} passed, {failed} failed out of {len(test_cases)}")
    assert failed == 0, f"{failed} sub-cases failed out of {len(test_cases)}"


if __name__ == "__main__":
    test_field_translation()
