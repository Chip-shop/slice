"""
Unit tests for Bug-2: Sub-field bit-range resolution in get_struct_field_by_bits.

Bug-2: When a 1-bit sub-field is at offset 0 within a parent SIMD field,
the exact match sentinel (0,0) was indistinguishable from the partial slice [0:0].
Fix: exact match returns None for slice, partial returns (high, low) tuple.
"""

import unittest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.context.type_struct import TypeStruct


class TestGetStructFieldByBits(unittest.TestCase):
    """Test get_struct_field_by_bits with exact match vs partial slice."""
    
    def setUp(self):
        """Build a struct mimicking num_partitions (8 bits) packed from flags sub-fields:
        
        flags (8 bits total):
            reserved_bitfield: 3 bits [7:5]
            seed_mode:         2 bits [4:3]
            scalar_mode:       2 bits [2:1]
            xpose_mode:        1 bit  [0]
        
        Mapped to SIMD as:
            instr_simd.num_partitions (8 bits)
        """
        # Build the target SIMD type with num_partitions as 8-bit leaf
        self.simd_type = TypeStruct("nx_simd_instr_t", bits=8)
        num_partitions = TypeStruct("logic[7:0]", bits=8)
        self.simd_type.add_field("num_partitions", num_partitions)
    
    def test_exact_match_returns_none_slice(self):
        """Exact match: full 8-bit field should return slice=None."""
        result = self.simd_type.get_struct_field_by_bits(7, 0)
        self.assertIsNotNone(result)
        field_name, field_slice = result
        self.assertEqual(field_name, "num_partitions")
        self.assertIsNone(field_slice, "Exact match should return None for slice")
    
    def test_partial_single_bit_at_offset_0(self):
        """Partial: bit [0] of 8-bit field should return slice=(0, 0)."""
        result = self.simd_type.get_struct_field_by_bits(0, 0)
        self.assertIsNotNone(result)
        field_name, field_slice = result
        self.assertEqual(field_name, "num_partitions")
        self.assertEqual(field_slice, (0, 0), "Single bit at offset 0 should be (0, 0), not None")
    
    def test_partial_slice_2_1(self):
        """Partial: bits [2:1] of 8-bit field should return slice=(2, 1)."""
        result = self.simd_type.get_struct_field_by_bits(2, 1)
        self.assertIsNotNone(result)
        field_name, field_slice = result
        self.assertEqual(field_name, "num_partitions")
        self.assertEqual(field_slice, (2, 1))
    
    def test_partial_slice_4_3(self):
        """Partial: bits [4:3] of 8-bit field should return slice=(4, 3)."""
        result = self.simd_type.get_struct_field_by_bits(4, 3)
        self.assertIsNotNone(result)
        field_name, field_slice = result
        self.assertEqual(field_name, "num_partitions")
        self.assertEqual(field_slice, (4, 3))
    
    def test_partial_slice_7_5(self):
        """Partial: bits [7:5] of 8-bit field should return slice=(7, 5)."""
        result = self.simd_type.get_struct_field_by_bits(7, 5)
        self.assertIsNotNone(result)
        field_name, field_slice = result
        self.assertEqual(field_name, "num_partitions")
        self.assertEqual(field_slice, (7, 5))


class TestNestedStructFieldByBits(unittest.TestCase):
    """Test get_struct_field_by_bits with nested structs."""
    
    def setUp(self):
        """Build a nested struct:
        
        outer (32 bits):
            field_b: 24 bits [31:8]
            field_a:  8 bits [7:0]
                sub_high: 4 bits [7:4]
                sub_low:  4 bits [3:0]
        """
        self.outer = TypeStruct("outer_t", bits=32)
        
        field_a = TypeStruct("inner_t", bits=8)
        sub_high = TypeStruct("logic[3:0]", bits=4)
        sub_low = TypeStruct("logic[3:0]", bits=4)
        field_a.add_field("sub_high", sub_high)
        field_a.add_field("sub_low", sub_low)
        
        field_b = TypeStruct("logic[23:0]", bits=24)
        
        self.outer.add_field("field_b", field_b)
        self.outer.add_field("field_a", field_a)
    
    def test_nested_exact_sub_low(self):
        """Nested exact: field_a.sub_low [3:0] should return None slice."""
        result = self.outer.get_struct_field_by_bits(3, 0)
        self.assertIsNotNone(result)
        field_name, field_slice = result
        self.assertEqual(field_name, "field_a.sub_low")
        self.assertIsNone(field_slice)
    
    def test_nested_exact_sub_high(self):
        """Nested exact: field_a.sub_high [7:4] should return None slice."""
        result = self.outer.get_struct_field_by_bits(7, 4)
        self.assertIsNotNone(result)
        field_name, field_slice = result
        self.assertEqual(field_name, "field_a.sub_high")
        self.assertIsNone(field_slice)
    
    def test_nested_partial_bit_0(self):
        """Nested partial: bit [0] of field_a.sub_low should return (0, 0)."""
        result = self.outer.get_struct_field_by_bits(0, 0)
        self.assertIsNotNone(result)
        field_name, field_slice = result
        # Should resolve to sub_low's bit 0
        self.assertIn("sub_low", field_name)
        self.assertEqual(field_slice, (0, 0))


if __name__ == '__main__':
    unittest.main()
