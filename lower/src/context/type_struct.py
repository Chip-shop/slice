"""
TypeStruct class for representing type structures
"""

class TypeStruct:
    
    # ==================== INITIALIZATION ====================
    
    def __init__(self, name, bits=0, is_enum=False, is_union=False):
        self.name = name
        self.bits = bits
        self.is_enum = is_enum
        self.is_union = is_union
        self.sub_structs = {}  # field_name -> TypeStruct
    
    def __repr__(self):
        if self.is_enum:
            return f"{self.name} (enum, {self.bits} bits)"
        return f"{self.name} ({self.bits} bits)"
    
    # ==================== PUBLIC I/O FUNCTIONS ====================
    
    def add_field(self, field_name, type_struct):
        self.sub_structs[field_name] = type_struct
    
    def get_total_bits(self):
        """Get total bit width of this type"""
        return self.bits
    
    def get_bits_by_struct_field(self, field_path):
        """Get the bit range for a field name/path in this struct.
        
        Supports nested paths (e.g., "field1.field2"), array access (e.g., "reserved0[0]"),
        and combinations (e.g., "mem_pattern.t.start_addr.addr_reg.marker").
        
        For unions, all members share offset 0 and recursion continues into them.
        
        Returns:
            Tuple of (high_bit, low_bit) if field found, None otherwise
        """
        if not self.sub_structs:
            return None
        
        path_parts = self._parse_field_path(field_path)
        if not path_parts:
            return None
        
        current_field = path_parts[0]['field']
        current_array_index = path_parts[0].get('array_index')
        remaining_parts = path_parts[1:]
        
        # Calculate bit positions for each field
        field_list = list(self.sub_structs.items())
        
        # Validate total struct size (only for non-union types; union members overlap)
        if not self.is_union:
            total_field_bits = sum(fs.bits if fs else 0 for _, fs in field_list)
            if total_field_bits > self.bits:
                return None
        
        # Find the target field and calculate its position
        field_start_bit = self.bits
        
        for field_name, field_struct in field_list:
            field_bits = field_struct.bits if field_struct else 0
            if self.is_union:
                field_start_bit = 0  # Union members all start at bit 0
            else:
                field_start_bit -= field_bits  # Struct: sequential from high to low
            
            if field_name != current_field:
                continue
            
            field_high_bit = field_start_bit + field_bits - 1
            field_low_bit = field_start_bit
            
            if field_high_bit < 0 or field_low_bit < 0:
                return None
            
            # Handle array indexing
            if current_array_index is not None:
                return self._resolve_array_access(
                    field_struct, current_array_index, field_low_bit, field_bits, remaining_parts)
            
            # Final field in path — return its range
            if not remaining_parts:
                return (field_high_bit, field_low_bit)
            
            # More path parts — recurse into nested struct/union
            return self._resolve_nested_path(
                field_struct, field_low_bit, field_high_bit, remaining_parts)
        
        from ..util import debug_log
        debug_log(f"Field '{current_field}' not found in struct {self.name}", "FIELD_NOT_FOUND", 0)
        return None
    
    def get_struct_field_by_bits(self, high_bit, low_bit):
        """Get the field name and slice for a specific bit range in this struct.
        
        Args:
            high_bit: High bit of the range
            low_bit: Low bit of the range
            
        Returns:
            Tuple of (field_name, slice) or None.
            - field_name: dotted path (e.g., "imm_value5", "events.wait_mode")
            - slice: None if exact match, otherwise (high, low) relative bit range
              within the field. e.g., (7, 0) means the lowest 8 bits of that field.
              Note: None distinguishes exact match from partial [0:0] (Bug-2 fix).
        """
        if not self.sub_structs:
            return None
        
        field_list = list(self.sub_structs.items())
        current_bit = 0
        
        for field_name, field_struct in reversed(field_list):
            field_bits = field_struct.bits if field_struct else 0
            field_low_bit = current_bit
            field_high_bit = current_bit + field_bits - 1
            
            # Exact match — return None for slice to distinguish from partial [0:0]
            if high_bit == field_high_bit and low_bit == field_low_bit:
                return (field_name, None)
            
            current_bit += field_bits
            
            # Range falls within this field
            if high_bit <= field_high_bit and low_bit >= field_low_bit:
                relative_high = high_bit - field_low_bit
                relative_low = low_bit - field_low_bit
                
                # Try to resolve deeper into sub-structs
                if field_struct and field_struct.sub_structs:
                    nested = field_struct.get_struct_field_by_bits(relative_high, relative_low)
                    if nested:
                        nested_name, nested_slice = nested
                        return (f"{field_name}.{nested_name}", nested_slice)
                
                # No deeper resolution — return this field with slice
                return (field_name, (relative_high, relative_low))
        
        return None
    
    def print_detailed_structure(self, depth=0, visited=None, parent_offset=0):
        """Print detailed structure with bit position information"""
        if visited is None:
            visited = set()
        
        indent = "  " * depth
        
        if self.name in visited:
            print(f"{indent}{self.name} (already shown)")
            return
        
        visited.add(self.name)
        
        if self.is_enum:
            print(f"{indent}{self.name} (enum, {self.bits} bits)")
        elif self.sub_structs:
            type_label = "union" if self.is_union else "struct"
            print(f"{indent}{self.name} ({type_label}, {self.bits} bits total)")
            print(f"{indent}{{")
            
            field_list = list(self.sub_structs.items())
            current_bit = 0
            
            for field_name, sub_struct in reversed(field_list):
                if sub_struct is None:
                    print(f"{indent}  {field_name}: (unknown type)")
                    continue
                
                field_bits = sub_struct.bits if sub_struct else 0
                
                if self.is_union:
                    low_bit = parent_offset
                    high_bit = parent_offset + self.bits - 1
                else:
                    low_bit = parent_offset + current_bit
                    high_bit = parent_offset + current_bit + field_bits - 1
                
                print(f"{indent}  {field_name}: {sub_struct.name} ({field_bits} bits in [{high_bit}:{low_bit}])")
                
                if not sub_struct.name.startswith('bit') and not sub_struct.name.startswith('logic'):
                    if self.is_union:
                        sub_struct.print_detailed_structure(depth + 1, visited, parent_offset)
                    else:
                        sub_struct.print_detailed_structure(depth + 1, visited, parent_offset + current_bit)
                
                current_bit += field_bits
            
            print(f"{indent}}}")
        else:
            print(f"{indent}{self.name} ({self.bits} bits)")
        
        visited.remove(self.name)
    
    # ==================== INTERNAL HELPER FUNCTIONS ====================
    
    @staticmethod
    def _parse_field_path(field_path):
        """Parse a dotted field path into parts, handling array indexing."""
        import re
        parts = []
        for part in field_path.split('.'):
            m = re.match(r'^(\w+)\[(\d+)\]$', part)
            if m:
                parts.append({'field': m.group(1), 'array_index': int(m.group(2))})
            else:
                parts.append({'field': part, 'array_index': None})
        return parts
    
    @staticmethod
    def _build_remaining_path(remaining_parts):
        """Build a dotted path string from remaining parsed parts."""
        segs = []
        for p in remaining_parts:
            if p['array_index'] is not None:
                segs.append(f"{p['field']}[{p['array_index']}]")
            else:
                segs.append(p['field'])
        return '.'.join(segs)
    
    def _resolve_array_access(self, field_struct, array_index, field_low_bit, field_bits, remaining_parts):
        """Resolve array indexing on a field, optionally continuing into nested path."""
        element_range = self._calculate_array_element_bits(field_struct, array_index, field_low_bit, field_bits)
        if not element_range:
            return None
        
        array_high, array_low = element_range
        
        if not remaining_parts:
            return (array_high, array_low)
        
        # Continue into nested struct from array element position
        if field_struct and field_struct.sub_structs:
            nested_path = self._build_remaining_path(remaining_parts)
            nested_bits = field_struct.get_bits_by_struct_field(nested_path)
            if nested_bits:
                return (array_low + nested_bits[0], array_low + nested_bits[1])
        
        return None
    
    def _resolve_nested_path(self, field_struct, field_low_bit, field_high_bit, remaining_parts):
        """Resolve remaining path parts by recursing into a nested struct/union."""
        if not field_struct:
            return None
        
        nested_path = self._build_remaining_path(remaining_parts)
        
        # No sub_structs — can't recurse further, return the whole field
        if not field_struct.sub_structs:
            return (field_high_bit, field_low_bit)
        
        # Recurse into the nested type (works for both structs and unions)
        nested_bits = field_struct.get_bits_by_struct_field(nested_path)
        if nested_bits:
            return (field_low_bit + nested_bits[0], field_low_bit + nested_bits[1])
        
        return None
    
    def _calculate_array_element_bits(self, field_struct, array_index, field_low_bit, field_bits):
        """Calculate bit range for an array element.
        
        For multi-dimensional arrays like bit[1:0][7:0], first dimension is array count,
        last dimension is element size. Element 0 is at highest bits (packed array convention).
        """
        from ..util import debug_log
        import re
        
        if not hasattr(field_struct, 'name'):
            # Fallback: single-element array
            if array_index == 0:
                return (field_low_bit + field_bits - 1, field_low_bit)
            return None
        
        type_str = field_struct.name
        dimensions = re.findall(r'\[(\d+):(\d+)\]', type_str)
        
        if not dimensions:
            debug_log(f"Array calculation fallback for index {array_index}", "ARRAY_FALLBACK", 2)
            if array_index == 0:
                return (field_low_bit + field_bits - 1, field_low_bit)
            return None
        
        if len(dimensions) >= 2:
            # Multi-dimensional: [N:0][M:0] → (N+1) elements of (M+1) bits each
            element_bits = int(dimensions[-1][0]) - int(dimensions[-1][1]) + 1
            array_count = int(dimensions[0][0]) - int(dimensions[0][1]) + 1
        else:
            # Single dimension
            element_bits = int(dimensions[0][0]) - int(dimensions[0][1]) + 1
            array_count = field_bits // element_bits if element_bits > 0 else 1
        
        if array_index >= array_count:
            debug_log(f"Array index {array_index} out of bounds (max: {array_count-1})", "ARRAY_ERROR", 0)
            return None
        
        # Packed arrays: element 0 at highest bits
        element_start = field_low_bit + (array_count - 1 - array_index) * element_bits
        return (element_start + element_bits - 1, element_start)
    
    def _search_sub_field(self, field_name, parent_offset=0, parent_path=""):
        """Search for a field and return detailed information about it"""
        current_path = parent_path + self.name if parent_path else self.name
        
        if field_name in self.sub_structs:
            field_list = list(self.sub_structs.items())
            current_bit = self.bits
            
            for fname, fstruct in field_list:
                field_bits = fstruct.bits if fstruct else 0
                current_bit -= field_bits
                
                if fname == field_name:
                    high_bit = parent_offset + current_bit + field_bits - 1
                    low_bit = parent_offset + current_bit
                    return {
                        'field_name': field_name,
                        'bit_range': f"{current_path.split('.')[0]}[{high_bit}:{low_bit}]",
                        'bits': field_bits,
                        'type': fstruct.name if fstruct else 'unknown',
                        'full_path': f"{current_path}.{field_name}"
                    }
        
        # Search recursively in sub-structures
        field_list = list(self.sub_structs.items())
        current_bit = self.bits
        for fname, fstruct in field_list:
            field_bits = fstruct.bits if fstruct else 0
            current_bit -= field_bits
            if fstruct and fstruct.sub_structs:
                sub_offset = parent_offset + current_bit
                result = fstruct._search_sub_field(field_name, sub_offset, current_path + ".")
                if result:
                    return result
        
        return None
    
