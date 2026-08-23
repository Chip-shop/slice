"""
Base Context class for managing execution contexts
"""

import re
from .parser import ContextParser


class Context:
    """Base context class for managing execution contexts"""
    
    # ==================== INITIALIZATION ====================
    
    def __init__(self, name, symbol=None, type_db=None, parent_context=None):
        self.name = name
        self.symbol = symbol
        self.type_db = type_db
        self.parent_context = parent_context
        self.variables = {}
        self.operations = []
        self.varmap = {}
        self.io_variable_map = {}
        self.expr_cache = {}  # Cache for string -> Expr objects
    
    # ==================== PARSING (delegated to ContextParser) ====================

    def _parse_variables(self):
        """Parse variable declarations from the symbol."""
        ContextParser(self).parse_variables()

    def _parse_operations(self):
        """Parse operations (assignments, expressions) from the context."""
        ContextParser(self).parse_operations()

    # ==================== PUBLIC I/O FUNCTIONS ====================

    def setVarmap(self, variable, fieldname=None, low_bit=None, high_bit=None,
                  value=None, branch_id=None, branch_condition=None, is_final=True):
        """
        Set value in varmap for a variable or specific bit range.
        
        Args:
            variable: Variable name (e.g., 'meta')
            fieldname: Optional field name (e.g., 'imm_off12')
            low_bit: Optional low bit index
            high_bit: Optional high bit index
            value: Value expression to set
            branch_id: Optional branch identifier
            branch_condition: Optional branch condition
            is_final: Whether this is a final evaluated value (default True)
        """
        # If fieldname is provided, convert to bit range using type_db
        if fieldname is not None and (low_bit is None or high_bit is None):
            if variable in self.variables:
                var_obj = self.variables[variable]
                if var_obj.data_type and self.type_db:
                    type_struct = self.type_db.get_type(var_obj.data_type)
                    if type_struct:
                        bit_range = type_struct.get_bits_by_struct_field(fieldname)
                        if bit_range:
                            high_bit, low_bit = bit_range
        
        # Initialize varmap entry if doesn't exist
        if variable not in self.varmap:
            self.varmap[variable] = []
        
        mapping_entry = {
            'expr': value,
            'branch_id': branch_id,
            'branch_condition': branch_condition,
            'is_final': is_final
        }

        # If no bit range specified, treat as simple variable
        if low_bit is None or high_bit is None:
            self.varmap[variable].append(mapping_entry)
            return
        
        # Handle bit range assignment for struct variables
        bit_slice_key = f"{variable}[{high_bit}:{low_bit}]"
        
        if bit_slice_key not in self.varmap:
            self.varmap[bit_slice_key] = []
        
        self.varmap[bit_slice_key].append(mapping_entry)
        
        # Remove plain variable entry if it exists and is symbolic (var = var)
        # Since we now have actual bit slice assignments
        if variable in self.varmap:
            mappings = self.varmap[variable]
            if mappings and mappings[0].get('expr') == variable:
                del self.varmap[variable]
    
    def requireVarmap(self, variable_name, fieldname=None, low_bit=None, high_bit=None, branch_condition=None):
        """
        Get value from varmap for a variable or specific bit range.
        
        Args:
            variable_name: Variable name
            fieldname: Optional field name
            low_bit: Optional low bit index
            high_bit: Optional high bit index
            branch_condition: Optional branch condition
            
        Returns:
            Expression string or None if not found
        """
        # If fieldname is provided, convert to bit range using type_db
        if fieldname is not None and (low_bit is None or high_bit is None):
            if variable_name in self.variables:
                var_obj = self.variables[variable_name]
                if var_obj.data_type and self.type_db:
                    type_struct = self.type_db.get_type(var_obj.data_type)
                    if type_struct:
                        bit_range = type_struct.get_bits_by_struct_field(fieldname)
                        if bit_range:
                            high_bit, low_bit = bit_range
        
        # If no bit range specified, get simple variable value
        if low_bit is None or high_bit is None:
            return self._require_simple_variable(variable_name, fieldname, low_bit, high_bit, branch_condition)
        
        # Handle bit range lookup
        return self._require_bit_slice(variable_name, high_bit, low_bit, branch_condition)
  
    def print_operations_debug(self, max_per_block=3):
        """Print operations grouped by blocks for debugging."""
        blocks = self._get_operations_by_block()
        for block_id, ops in blocks.items():
            print(f"    Block [{block_id}]: {len(ops)} operations")
            for i, op in enumerate(ops[:max_per_block]):
                print(f"      Order {op.order}: {op}")
            if len(ops) > max_per_block:
                print(f"      ... and {len(ops) - max_per_block} more operations")
    
    # ==================== INTERNAL HELPER FUNCTIONS ====================

    def _require_simple_variable(self, variable_name, fieldname, low_bit, high_bit, branch_condition):
        """Look up a simple (non-bit-sliced) variable from the varmap."""
        # Direct lookup
        if variable_name in self.varmap:
            mappings = self.varmap[variable_name]
            if mappings:
                selected = self._select_mapping_by_branch(mappings, branch_condition)
                if selected:
                    return selected['expr']
        
        # Check parent context (e.g., global parameters)
        if self.parent_context:
            try:
                parent_val = self.parent_context.requireVarmap(
                    variable_name, fieldname, low_bit, high_bit, branch_condition)
                if parent_val:
                    return parent_val
            except SystemExit:
                pass  # Parent context doesn't have it either
        
        # Try to construct from partial bit slices
        result = self._construct_from_partial_slices(variable_name, branch_condition)
        if result is not None:
            return result
        
        # Variable not found anywhere
        return None

    def _require_bit_slice(self, variable_name, high_bit, low_bit, branch_condition):
        """Look up a bit-sliced variable from the varmap."""
        bit_slice_key = f"{variable_name}[{high_bit}:{low_bit}]"
        
        # Direct bit-slice lookup
        if bit_slice_key in self.varmap:
            mappings = self.varmap[bit_slice_key]
            if mappings:
                selected = self._select_mapping_by_branch(mappings, branch_condition)
                if selected:
                    return selected['expr']
        
        # Try to extract bit slice from full variable value
        if variable_name in self.varmap:
            mappings = self.varmap[variable_name]
            if mappings:
                selected = self._select_mapping_by_branch(mappings, branch_condition)
                if selected:
                    full_value = selected['expr']
                    if full_value.strip().startswith('{') and full_value.strip().endswith('}'):
                        return f"{full_value}[{high_bit}:{low_bit}]"
        
        return None

    def _construct_from_partial_slices(self, variable_name, branch_condition):
        """Try to reconstruct a full variable from its partial bit-slice entries."""
        partial_slices = []
        for key in self.varmap.keys():
            match = re.match(rf'^{re.escape(variable_name)}\[(\d+):(\d+)\]$', key)
            if match:
                high = int(match.group(1))
                low = int(match.group(2))
                mappings = self.varmap[key]
                if mappings:
                    selected = self._select_mapping_by_branch(mappings, branch_condition)
                    if selected:
                        partial_slices.append((high, low, selected['expr']))
        
        if not partial_slices:
            return None
        
        # Sort by high bit (descending)
        partial_slices.sort(key=lambda x: x[0], reverse=True)
        
        # Flatten nested structures into single structure
        all_parts = []
        for _, _, expr in partial_slices:
            if expr.strip().startswith('{') and expr.strip().endswith('}'):
                # Extract components from nested structure
                parts = self._split_at_depth_zero(expr.strip()[1:-1])
                all_parts.extend(parts)
            else:
                all_parts.append(expr)
        
        result = '{' + ','.join(all_parts) + '}'
        
        # Try to combine into single literal if all parts are literals
        combined = self._try_combine_literal_structure(result)
        if combined != result:
            result = combined
        
        # Cache merged result in varmap
        self.setVarmap(
            variable=variable_name,
            value=result,
            branch_id=None,
            branch_condition=branch_condition,
            is_final=True
        )
        
        return result

    @staticmethod
    def _split_at_depth_zero(content):
        """Split a string by commas at bracket depth 0."""
        parts = []
        current = ""
        depths = {'{': 0, '[': 0, '(': 0}
        closers = {'}': '{', ']': '[', ')': '('}
        for char in content:
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
            elif char == ',' and all(d == 0 for d in depths.values()):
                parts.append(current.strip())
                current = ""
                continue
            current += char
        if current.strip():
            parts.append(current.strip())
        return parts

    def _select_mapping_by_branch(self, mappings, branch_condition):
        """Select appropriate mapping based on branch condition."""
        if not mappings:
            return None
        
        # Try exact branch match
        if branch_condition:
            for mapping in mappings:
                if mapping.get('branch_condition') == branch_condition:
                    return mapping
        
        # Use mapping with no branch condition or first available
        for mapping in mappings:
            if not mapping.get('branch_condition'):
                return mapping
        
        return mappings[0]
    
    @staticmethod
    def _try_combine_literal_structure(structure_expr):
        """Try to combine structure of literals into single value."""
        concat_match = re.match(r'^\{([^{}]+)\}$', structure_expr)
        if not concat_match:
            return structure_expr
        
        parts = [p.strip() for p in concat_match.group(1).split(',')]
        base_map = {'b': 2, 'd': 10, 'h': 16, 'x': 16, 'o': 8}
        all_literals = True
        total_bits = total_value = 0
        
        for part in parts:
            literal_match = re.match(r"(\d+)'([bdhox])([0-9a-fA-F]+)", part)
            if not literal_match:
                all_literals = False
                break
            
            width = int(literal_match.group(1))
            base = literal_match.group(2)
            value = int(literal_match.group(3), base_map.get(base, 10))
            
            total_value = (total_value << width) | value
            total_bits += width
        
        if all_literals and total_bits > 0:
            return f"{total_bits}'h{total_value:x}"
        
        return structure_expr

    def _get_operations_by_block(self):
        """Group operations by their block ID for debugging."""
        blocks = {}
        for op in self.operations:
            block_id = op.block_id or 'no_block'
            if block_id not in blocks:
                blocks[block_id] = []
        return blocks
