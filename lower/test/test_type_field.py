"""
Test for TypeStruct field path resolution (get_bits_by_struct_field).
Tests nested field paths like instr_isa.src_mem_pattern.t.start_addr.addr_reg.marker
Usage: python test/test_type_field.py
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


def get_isa_struct():
    compilation = compile_file(["benchmark/example/decodef.sv"])
    db = TypeDatabase(compilation)
    return db.get_type("NEURON_ISA_TPB_S3D3_TS_STRUCT")


def test_field_paths():
    """Test resolving field paths with expected bit ranges.
    
    NEURON_ISA_TPB_S3D3_TS_STRUCT layout (512 bits):
      dst_mem_pattern:     [511:384] 128b  UNION(MEM_PATTERN3D)
      imm1:                [383:352] 32b   UNION(IMM_VAL_INST_FIELD)
      imm0:                [351:320] 32b   UNION(IMM_VAL_INST_FIELD)
      imm1_src:            [319:312] 8b
      reverse_operands:    [311:304] 8b
      op1:                 [303:296] 8b
      op0:                 [295:288] 8b
      imm0_src:            [287:280] 8b
      num_active_channels: [279:272] 8b
      out_dtype:           [271:264] 8b
      in_dtype:            [263:256] 8b
      src_mem_pattern:     [255:128] 128b  UNION(MEM_PATTERN3D)
      reserved0:           [127:104] 24b   bit[2:0][7:0]
      accumulator_cmd:     [103:96]  8b
      events:              [95:32]   64b   STRUCT(EVENTS)
      header:              [31:0]    32b   STRUCT(HEADER)
    
    MEM_PATTERN3D (128b UNION):
      t = TENSOR3D (128b):
        num_elem:   [127:80] 48b  bit[2:0][15:0]
          [0]: [127:112], [1]: [111:96], [2]: [95:80]
        step_elem:  [79:32]  48b  bit signed[2:0][15:0]
        start_addr: [31:0]   32b  UNION(ADDR4)
      i = INDIRECT16B (128b):
        reserved: [127:96] 32b  bit[3:0][7:0]
        p = INDIRECT (96b at [95:0]):
          reserved:   [95:80] 16b
          num_elem:   [79:64] 16b
          data_addr:  [63:32] 32b  UNION(ADDR4)
          index_addr: [31:0]  32b  UNION(ADDR4)
    
    ADDR4 (32b UNION):
      addr_immediate: [31:0]  32b
      addr_reg = ADDR_REG4 (32b):
        marker:    [31:24] 8b
        reserved0: [23:8]  16b  bit[1:0][7:0]
          [0]: [23:16], [1]: [15:8]
        regnum:    [7:0]   8b
    
    IMM_VAL_INST_FIELD (32b UNION):
      imm_ptr/imm_bitvec_uint32/etc: [31:0] 32b
      imm_reg = IMM_REG (32b):
        reserved0: [31:8] 24b  bit[2:0][7:0]
          [0]: [31:24], [1]: [23:16], [2]: [15:8]
        regnum:    [7:0]  8b
    """
    ts = get_isa_struct()
    assert ts is not None, "NEURON_ISA_TPB_S3D3_TS_STRUCT not found"
    
    # (field_path, (expected_high, expected_low))
    test_cases = [
        # === Simple top-level fields ===
        ("accumulator_cmd",     (103, 96)),
        ("op0",                 (295, 288)),
        ("op1",                 (303, 296)),
        ("in_dtype",            (263, 256)),
        ("out_dtype",           (271, 264)),
        ("num_active_channels", (279, 272)),
        ("imm0_src",            (287, 280)),
        ("imm1_src",            (319, 312)),
        ("reverse_operands",    (311, 304)),
        
        # === Events sub-struct (at [95:32]) ===
        ("events.wait_mode",        (39, 32)),
        ("events.update_mode",      (55, 48)),
        ("events.wait_idx",         (47, 40)),
        ("events.update_idx",       (63, 56)),
        ("events.semaphore_value",  (95, 64)),
        
        # === reserved0 array (at [127:104], bit[2:0][7:0], 3x8) ===
        ("reserved0[0]",  (127, 120)),
        ("reserved0[1]",  (119, 112)),
        ("reserved0[2]",  (111, 104)),
        
        # === imm0 union fields (at [351:320]) ===
        ("imm0.imm_bitvec_uint32",  (351, 320)),
        ("imm0.imm_ptr",            (351, 320)),
        ("imm0.imm_reg.regnum",          (327, 320)),
        ("imm0.imm_reg.reserved0[0]",    (351, 344)),
        ("imm0.imm_reg.reserved0[1]",    (343, 336)),
        ("imm0.imm_reg.reserved0[2]",    (335, 328)),
        
        # === imm1 union fields (at [383:352]) ===
        ("imm1.imm_bitvec_uint32",  (383, 352)),
        ("imm1.imm_ptr",            (383, 352)),
        ("imm1.imm_reg.regnum",          (359, 352)),
        ("imm1.imm_reg.reserved0[0]",    (383, 376)),
        ("imm1.imm_reg.reserved0[1]",    (375, 368)),
        ("imm1.imm_reg.reserved0[2]",    (367, 360)),
        
        # === src_mem_pattern and dst_mem_pattern intermediate paths ===
        ("src_mem_pattern",          (255, 128)),  # full union
        ("src_mem_pattern.t",        (255, 128)),  # tensor3d (same as union, 128b)
        ("src_mem_pattern.t.start_addr",   (159, 128)),  # addr4 (32b)
        ("src_mem_pattern.t.step_elem",    (207, 160)),  # 48b
        ("src_mem_pattern.t.num_elem",     (255, 208)),  # 48b
        ("src_mem_pattern.i",        (255, 128)),  # indirect16b (same as union, 128b)
        ("src_mem_pattern.i.p",      (223, 128)),  # indirect (96b)
        ("src_mem_pattern.i.p.data_addr",  (191, 160)),  # addr4 (32b)
        ("src_mem_pattern.i.p.index_addr", (159, 128)),  # addr4 (32b)
        
        ("dst_mem_pattern",          (511, 384)),
        ("dst_mem_pattern.t",        (511, 384)),
        ("dst_mem_pattern.t.start_addr",   (415, 384)),
        ("dst_mem_pattern.t.step_elem",    (463, 416)),
        ("dst_mem_pattern.t.num_elem",     (511, 464)),
        ("dst_mem_pattern.i",        (511, 384)),
        ("dst_mem_pattern.i.p",      (479, 384)),
        ("dst_mem_pattern.i.p.data_addr",  (447, 416)),
        ("dst_mem_pattern.i.p.index_addr", (415, 384)),
        
        # === imm0/imm1 intermediate paths ===
        ("imm0",             (351, 320)),
        ("imm0.imm_reg",    (351, 320)),
        ("imm1",             (383, 352)),
        ("imm1.imm_reg",    (383, 352)),
        
        # === events intermediate path ===
        ("events",           (95, 32)),
        
        # === header fields ===
        ("header",           (31, 0)),
        ("header.opcode",    (7, 0)),
        
        # === src_mem_pattern (UNION at [255:128]) -> tensor path ===
        ("src_mem_pattern.t.start_addr.addr_immediate",        (159, 128)),
        ("src_mem_pattern.t.start_addr.addr_reg.marker",       (159, 152)),
        ("src_mem_pattern.t.start_addr.addr_reg.reserved0[0]", (151, 144)),
        ("src_mem_pattern.t.start_addr.addr_reg.reserved0[1]", (143, 136)),
        ("src_mem_pattern.t.start_addr.addr_reg.regnum",       (135, 128)),
        ("src_mem_pattern.t.num_elem[0]",   (255, 240)),
        ("src_mem_pattern.t.num_elem[1]",   (239, 224)),
        ("src_mem_pattern.t.num_elem[2]",   (223, 208)),
        ("src_mem_pattern.t.step_elem",     (207, 160)),
        
        # === src_mem_pattern -> indirect path ===
        ("src_mem_pattern.i.p.data_addr.addr_immediate",        (191, 160)),
        ("src_mem_pattern.i.p.data_addr.addr_reg.marker",       (191, 184)),
        ("src_mem_pattern.i.p.data_addr.addr_reg.reserved0[0]", (183, 176)),
        ("src_mem_pattern.i.p.data_addr.addr_reg.reserved0[1]", (175, 168)),
        ("src_mem_pattern.i.p.data_addr.addr_reg.regnum",       (167, 160)),
        ("src_mem_pattern.i.p.index_addr.addr_immediate",        (159, 128)),
        ("src_mem_pattern.i.p.index_addr.addr_reg.marker",       (159, 152)),
        ("src_mem_pattern.i.p.index_addr.addr_reg.reserved0[0]", (151, 144)),
        ("src_mem_pattern.i.p.index_addr.addr_reg.reserved0[1]", (143, 136)),
        ("src_mem_pattern.i.p.index_addr.addr_reg.regnum",       (135, 128)),
        ("src_mem_pattern.i.p.num_elem",    (207, 192)),
        
        # === dst_mem_pattern (UNION at [511:384]) -> tensor path ===
        ("dst_mem_pattern.t.start_addr.addr_immediate",        (415, 384)),
        ("dst_mem_pattern.t.start_addr.addr_reg.marker",       (415, 408)),
        ("dst_mem_pattern.t.start_addr.addr_reg.reserved0[0]", (407, 400)),
        ("dst_mem_pattern.t.start_addr.addr_reg.reserved0[1]", (399, 392)),
        ("dst_mem_pattern.t.start_addr.addr_reg.regnum",       (391, 384)),
        ("dst_mem_pattern.t.num_elem[0]",   (511, 496)),
        ("dst_mem_pattern.t.num_elem[1]",   (495, 480)),
        ("dst_mem_pattern.t.num_elem[2]",   (479, 464)),
        
        # === dst_mem_pattern -> indirect path ===
        ("dst_mem_pattern.i.p.data_addr.addr_immediate",        (447, 416)),
        ("dst_mem_pattern.i.p.data_addr.addr_reg.marker",       (447, 440)),
        ("dst_mem_pattern.i.p.data_addr.addr_reg.reserved0[0]", (439, 432)),
        ("dst_mem_pattern.i.p.data_addr.addr_reg.reserved0[1]", (431, 424)),
        ("dst_mem_pattern.i.p.data_addr.addr_reg.regnum",       (423, 416)),
        ("dst_mem_pattern.i.p.index_addr.addr_immediate",        (415, 384)),
        ("dst_mem_pattern.i.p.index_addr.addr_reg.marker",       (415, 408)),
        ("dst_mem_pattern.i.p.index_addr.addr_reg.reserved0[0]", (407, 400)),
        ("dst_mem_pattern.i.p.index_addr.addr_reg.reserved0[1]", (399, 392)),
        ("dst_mem_pattern.i.p.index_addr.addr_reg.regnum",       (391, 384)),
        ("dst_mem_pattern.i.p.num_elem",    (463, 448)),
    ]
    
    print("="*60)
    print("TEST: Field Path Resolution on NEURON_ISA_TPB_S3D3_TS_STRUCT")
    print("="*60)
    
    passed = 0
    failed = 0
    
    for path, expected in test_cases:
        result = ts.get_bits_by_struct_field(path)
        if result == expected:
            print(f"  [PASS] {path} -> [{result[0]}:{result[1]}] ({result[0] - result[1] + 1} bits)")
            passed += 1
        elif result is not None:
            print(f"  [FAIL] {path} -> [{result[0]}:{result[1]}] ({result[0] - result[1] + 1} bits), expected [{expected[0]}:{expected[1]}] ({expected[0] - expected[1] + 1} bits)")
            failed += 1
        else:
            print(f"  [FAIL] {path} -> None, expected [{expected[0]}:{expected[1]}]")
            failed += 1
    
    print(f"\nResults: {passed} passed, {failed} failed out of {len(test_cases)}")
    print()
    assert failed == 0, f"{failed} sub-cases failed in test_field_paths"


if __name__ == "__main__":
    test_field_paths()
