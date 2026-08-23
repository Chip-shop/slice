"""
Focused test for TypeDatabase - tests type collection, analysis, and struct/union handling.
Usage: python test/test_type.py
"""

import sys
import os

ROOT_DIR = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT_DIR)
os.chdir(ROOT_DIR)

import pyslang
from src.context.type_database import TypeDatabase
from src.context.type_struct import TypeStruct


def compile_file(filelist):
    compilation = pyslang.Compilation()
    for file in filelist:
        compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(file))
    return compilation


def test_type_collection():
    """Test that types are collected from compilation"""
    compilation = compile_file(["benchmark/example/decodef.sv"])
    db = TypeDatabase(compilation)
    
    print("="*60)
    print("TEST: Type Collection")
    print("="*60)
    print(f"Raw types collected: {len(db.raw_types)}")
    print(f"Built types: {len(db.types)}")
    print(f"Raw type names: {sorted(db.raw_types.keys())}")
    print(f"Built type names: {sorted(db.types.keys())}")
    print()


def test_struct_types():
    """Test PackedStructType handling"""
    compilation = compile_file(["benchmark/example/decodef.sv"])
    db = TypeDatabase(compilation)
    
    print("="*60)
    print("TEST: Struct Types")
    print("="*60)
    
    # Test known struct types
    struct_names = [
        "NEURON_ISA_TPB_ADDR_REG4",
        "NEURON_ISA_TPB_TENSOR3D",
        "NEURON_ISA_TPB_INDIRECT",
        "NEURON_ISA_TPB_EVENTS",
        "NEURON_ISA_TPB_S3D3_TS_STRUCT",
    ]
    
    for name in struct_names:
        ts = db.get_type(name)
        if ts:
            print(f"\n{name}: {ts.bits} bits, is_union={ts.is_union}, fields={len(ts.sub_structs)}")
            for field_name, field_struct in ts.sub_structs.items():
                print(f"  {field_name}: {field_struct.name} ({field_struct.bits} bits)")
        else:
            print(f"\n{name}: NOT FOUND")
    print()


def test_union_types():
    """Test PackedUnionType handling"""
    compilation = compile_file(["benchmark/example/decodef.sv"])
    db = TypeDatabase(compilation)
    
    print("="*60)
    print("TEST: Union Types")
    print("="*60)
    
    # Test known union types
    union_names = [
        "NEURON_ISA_TPB_ADDR4",
        "NEURON_ISA_TPB_MEM_PATTERN3D",
        "NEURON_ISA_TPB_IMM_VAL_INST_FIELD",
    ]
    
    for name in union_names:
        ts = db.get_type(name)
        if ts:
            print(f"\n{name}: {ts.bits} bits, is_union={ts.is_union}, fields={len(ts.sub_structs)}")
            assert ts.is_union, f"Expected {name} to be a union!"
            for field_name, field_struct in ts.sub_structs.items():
                print(f"  {field_name}: {field_struct.name} ({field_struct.bits} bits)")
        else:
            print(f"\n{name}: NOT FOUND")
    print()


def test_enum_types():
    """Test EnumType handling"""
    compilation = compile_file(["benchmark/example/decodef.sv"])
    db = TypeDatabase(compilation)
    
    print("="*60)
    print("TEST: Enum Types")
    print("="*60)
    
    enum_names = [
        "NEURON_ISA_TPB_ALU_OP",
        "NEURON_ISA_TPB_DTYPE",
        "NEURON_ISA_TPB_OPCODE",
        "NEURON_ISA_TPB_IMM_SRC",
        "NEURON_ISA_TPB_UPDATE_MODE",
        "NEURON_ISA_TPB_WAIT_MODE",
    ]
    
    for name in enum_names:
        ts = db.get_type(name)
        if ts:
            print(f"  {name}: {ts.bits} bits, is_enum={ts.is_enum}")
            assert ts.is_enum, f"Expected {name} to be an enum!"
        else:
            print(f"  {name}: NOT FOUND")
    print()


def test_nested_struct():
    """Test nested struct field resolution"""
    compilation = compile_file(["benchmark/example/decodef.sv"])
    db = TypeDatabase(compilation)
    
    print("="*60)
    print("TEST: Nested Struct Resolution")
    print("="*60)
    
    # NEURON_ISA_TPB_S3D3_TS_STRUCT contains nested structs/unions
    ts = db.get_type("NEURON_ISA_TPB_S3D3_TS_STRUCT")
    if ts:
        print(f"NEURON_ISA_TPB_S3D3_TS_STRUCT: {ts.bits} bits total")
        ts.print_detailed_structure()
    else:
        print("NEURON_ISA_TPB_S3D3_TS_STRUCT: NOT FOUND")
    print()


def test_union_vs_struct_distinction():
    """Verify structs and unions are correctly distinguished"""
    compilation = compile_file(["benchmark/example/decodef.sv"])
    db = TypeDatabase(compilation)
    
    print("="*60)
    print("TEST: Struct vs Union Distinction")
    print("="*60)
    
    for name, ts in sorted(db.types.items()):
        if ts.sub_structs:  # Only show types with fields
            label = "UNION" if ts.is_union else "STRUCT"
            print(f"  [{label:6s}] {name}: {ts.bits} bits, {len(ts.sub_structs)} fields")
    print()


def test_field_bit_lookup():
    """Test get_bits_by_struct_field on known structs"""
    compilation = compile_file(["benchmark/example/decodef.sv"])
    db = TypeDatabase(compilation)
    
    print("="*60)
    print("TEST: Field Bit Range Lookup")
    print("="*60)
    
    # Test NEURON_ISA_TPB_ADDR_REG4: {marker[7:0], reserved0[1:0][7:0], regnum[7:0]} = 32 bits
    ts = db.get_type("NEURON_ISA_TPB_ADDR_REG4")
    if ts:
        print(f"\nNEURON_ISA_TPB_ADDR_REG4 ({ts.bits} bits):")
        for field in ts.sub_structs:
            result = ts.get_bits_by_struct_field(field)
            print(f"  {field}: {result}")
    
    # Test NEURON_ISA_TPB_EVENTS
    ts = db.get_type("NEURON_ISA_TPB_EVENTS")
    if ts:
        print(f"\nNEURON_ISA_TPB_EVENTS ({ts.bits} bits):")
        for field in ts.sub_structs:
            result = ts.get_bits_by_struct_field(field)
            print(f"  {field}: {result}")
    print()


if __name__ == "__main__":
    test_type_collection()
    test_struct_types()
    test_union_types()
    test_enum_types()
    test_nested_struct()
    test_union_vs_struct_distinction()
    test_field_bit_lookup()
    print("All tests completed.")