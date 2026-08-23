"""
MappingRelation: facade that ties ForwardMap + ReverseMap together.

Public API is unchanged — callers use MappingRelation.translate(),
MappingRelation.components, MappingRelation.reverse_map, etc.
"""

import re
from ..util import DebugLogger, DEBUG_VERBOSITY
from .forward_map import ForwardMap
from .reverse_map import ReverseMap


class MappingRelation:
    """Manages variable mapping relations — facade over ForwardMap + ReverseMap."""
    
    def __init__(self, global_context, simulator, context_name, variable_name, context_type='module', log_file="translate.log"):
        self.global_context = global_context
        self.simulator = simulator
        self.context_name = context_name
        self.variable_name = variable_name
        self.context_type = context_type
        self.logger = DebugLogger(log_file, enabled=True, verbosity=DEBUG_VERBOSITY)
        
        # Build forward map (components)
        self._forward_map = ForwardMap(global_context, simulator, context_name, variable_name, context_type)
        
        # Build reverse map from forward map
        self._reverse_map = ReverseMap(self._forward_map, self.logger)
        
        # Translate ternary conditions to target domain (Task 2.1)
        self._reverse_map.translate_ternary_conditions()
    
    # ==================== BACKWARD-COMPATIBLE PROPERTIES ====================
    
    @property
    def components(self):
        """Forward map components list."""
        return self._forward_map.components
    
    @property
    def struct_expr(self):
        """StructureExpr from forward map."""
        return self._forward_map.struct_expr
    
    @property
    def reverse_map(self):
        """Reverse map entries dict (backward compatible)."""
        return self._reverse_map.entries
    
    # ==================== PUBLIC API ====================
    
    def translate(self, variable, field):
        """Find how variable.field maps to bit positions on self.variable_name.
        
        Args:
            variable: Variable name (e.g., "instr_isa")
            field: Field name (e.g., "op0" or "events.update_mode")
        
        Returns:
            Bit range string in format self.variable_name[high:low], or None.
        """
        source_field_ref = f"{variable}.{field}"
        self.logger.log(f"Translating field: {source_field_ref}", "MAPPING_TRANSLATE", 3)
        
        # Step 1: Resolve field to bit range using TypeDatabase
        source_bit_range = self.get_field_bit_range(variable, field)
        if not source_bit_range:
            self.logger.log(f"FAILURE: Could not determine bit range for {source_field_ref}", "MAPPING_FAILURE", 0)
            return None
        
        high_bit, low_bit = source_bit_range
        source_bit_slice = f"{variable}[{high_bit}:{low_bit}]"
        self.logger.log(f"Resolved {source_field_ref} to bit range {source_bit_slice}", "MAPPING_BITS", 2)
        
        # Step 2: Lookup in reverse map
        target_field = self._reverse_map.lookup(variable, high_bit, low_bit)
        if target_field:
            self.logger.log(f"SUCCESS: Found mapping {source_field_ref} -> {target_field}", "MAPPING_SUCCESS", 2)
            return target_field
        
        self.logger.log(f"FAILURE: No simd mapping found for bits {source_bit_slice}", "MAPPING_FAILURE", 0)
        return None

    def translate_bit_range(self, variable, high_bit, low_bit):
        """Find how variable[high_bit:low_bit] maps to bit positions on self.variable_name.

        Same as translate(), but for constraints that reference the source
        variable as a plain vector slice (e.g. "isa[7:4]") rather than through
        a named struct field. Skips Step 1 (struct-field -> bit-range lookup)
        of translate() since the bit range is already known.

        Args:
            variable: Source variable name (e.g., "isa")
            high_bit, low_bit: Already-resolved source bit range.

        Returns:
            Bit range string in format self.variable_name[high:low], or None.
        """
        source_bit_slice = f"{variable}[{high_bit}:{low_bit}]"
        self.logger.log(f"Translating bit range: {source_bit_slice}", "MAPPING_TRANSLATE", 3)

        target_field = self._reverse_map.lookup(variable, high_bit, low_bit)
        if target_field:
            self.logger.log(f"SUCCESS: Found mapping {source_bit_slice} -> {target_field}", "MAPPING_SUCCESS", 2)
            return target_field

        self.logger.log(f"FAILURE: No simd mapping found for bits {source_bit_slice}", "MAPPING_FAILURE", 0)
        return None

    def get_field_bit_range(self, variable, field):
        """Get bit range for a field on source variable using TypeDatabase."""
        if self.context_type == 'function':
            context = self.global_context.functions.get(self.context_name)
        else:
            context = self.global_context.modules.get(self.context_name)
        
        if not context or not context.type_db:
            return None
        
        if variable in context.variables:
            var_obj = context.variables[variable]
            if var_obj.data_type and context.type_db:
                var_type_struct = context.type_db.get_type(var_obj.data_type)
                if var_type_struct:
                    bit_range = var_type_struct.get_bits_by_struct_field(field)
                    if bit_range:
                        high_bit, low_bit = bit_range
                        if high_bit >= 0 and low_bit >= 0 and high_bit >= low_bit:
                            return bit_range
        return None
    
    # ==================== DEBUG / FILE OUTPUT ====================
    
    def debug_mapping_analysis(self):
        """Debug mapping analysis using stored components."""
        if not self.components:
            print(f"No components available for {self.variable_name}")
            return
        
        total_length = sum(comp['length'] for comp in self.components if comp['length'] is not None)
        
        print(f"\n=== {self.variable_name} Structure ===")
        print(f"Total components: {len(self.components)}")
        print(f"Total length: {total_length}bits\n")
        
        print(f"\n=== Mapping Relations for {self.variable_name} ===")
        for comp in self.components:
            if 'high_bit' in comp and 'low_bit' in comp:
                dest_range = f"{self.variable_name}[{comp['high_bit']}:{comp['low_bit']}]"
                comp_type = comp.get('type', 'UnknownType')
                print(f"{dest_range} == {comp['expr']} ({comp['length']}bits, type: {comp_type})")
        
        if self.reverse_map:
            print(f"\n=== Reverse Map for {self.variable_name} ===")
            total_entries = sum(len(e) if isinstance(e, list) else 1 for e in self.reverse_map.values())
            print(f"Total reverse map entries: {total_entries}")
            
            sorted_items = []
            for source_expr, mapping_entries in self.reverse_map.items():
                match = re.match(r'^(\w+)\[(\d+):(\d+)\]$', source_expr)
                low_bit = int(match.group(3)) if match else 0
                sorted_items.append((low_bit, source_expr, mapping_entries))
            sorted_items.sort(key=lambda x: x[0])
            
            for low_bit, source_expr, mapping_entries in sorted_items:
                if isinstance(mapping_entries, list):
                    for entry in mapping_entries:
                        dest_range = entry['dest_range']
                        comp_type = entry['type']
                        length = entry['length']
                        ternary_info = ""
                        if comp_type == 'TernaryOpExpr':
                            branch = entry.get('ternary_branch', '?')
                            condition = entry.get('ternary_condition', '?')
                            ternary_info = f" [branch={branch}, cond={condition}]"
                        print(f"{source_expr} -> {dest_range} ({length}bits, type: {comp_type}){ternary_info}")
                else:
                    print(f"{source_expr} -> {mapping_entries}")
    
    def write_mapping_to_file(self, filepath):
        """Write mapping relations and reverse map to a file."""
        with open(filepath, 'w') as f:
            if self.components:
                total_length = sum(comp['length'] for comp in self.components if comp['length'] is not None)
                f.write(f"=== {self.variable_name} Structure ===\n")
                f.write(f"Total components: {len(self.components)}\n")
                f.write(f"Total length: {total_length}bits\n\n")
            
            f.write(f"=== Mapping Relations for {self.variable_name} ===\n")
            for comp in self.components:
                if 'high_bit' in comp and 'low_bit' in comp:
                    dest_range = f"{self.variable_name}[{comp['high_bit']}:{comp['low_bit']}]"
                    comp_type = comp.get('type', 'UnknownType')
                    f.write(f"{dest_range} == {comp['expr']} ({comp['length']}bits, type: {comp_type})\n")
            
            if self.reverse_map:
                f.write(f"\n=== Reverse Map for {self.variable_name} ===\n")
                total_entries = sum(len(e) if isinstance(e, list) else 1 for e in self.reverse_map.values())
                f.write(f"Total reverse map entries: {total_entries}\n")
                
                sorted_items = []
                for source_expr, mapping_entries in self.reverse_map.items():
                    match = re.match(r'^(\w+)\[(\d+):(\d+)\]$', source_expr)
                    low_bit = int(match.group(3)) if match else 0
                    sorted_items.append((low_bit, source_expr, mapping_entries))
                sorted_items.sort(key=lambda x: x[0])
                
                for low_bit, source_expr, mapping_entries in sorted_items:
                    if isinstance(mapping_entries, list):
                        for entry in mapping_entries:
                            dest_range = entry['dest_range']
                            comp_type = entry['type']
                            length = entry['length']
                            ternary_info = ""
                            if comp_type == 'TernaryOpExpr':
                                branch = entry.get('ternary_branch', '?')
                                condition = entry.get('ternary_condition', '?')
                                ternary_info = f" [branch={branch}, cond={condition}]"
                            f.write(f"{source_expr} -> {dest_range} ({length}bits, type: {comp_type}){ternary_info}\n")
                    else:
                        f.write(f"{source_expr} -> {mapping_entries}\n")
