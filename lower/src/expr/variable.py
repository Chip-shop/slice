"""
Variable expression type
"""

import re
from .base import Expr


class VariableExpr(Expr):
    """Variable substitution"""
    
    def __init__(self, expr_string, context, simulator):
        super().__init__(expr_string, context, simulator)
        from src.util import debug_log
        debug_log(f"VariableExpr: '{self.expr_string}'", "EXPR_INIT", level=3)
    
    def toString(self):
        return f"VariableExpr('{self.expr_string}')"
    
    def evaluate(self, target_length=None):
        """Evaluate variable with optional target length"""
        from src.util import debug_log
        import re
        
        debug_log(f"VariableExpr: '{self.expr_string}'", "EVAL_VAR", level=3)
        
        # Handle field access (e.g., instr_isa.op0)
        if '.' in self.expr_string:
            parts = self.expr_string.split('.')
            base_var = parts[0]
            field_path = '.'.join(parts[1:])
            
            # Get base variable type and find field length
            if base_var in self.context.variables:
                var_obj = self.context.variables[base_var]
                if var_obj.data_type and self.context.type_db:
                    type_struct = self.context.type_db.get_type(var_obj.data_type)
                    if type_struct:
                        bit_range = type_struct.get_bits_by_struct_field(field_path)
                        if bit_range:
                            high_bit, low_bit = bit_range
                            self.length = high_bit - low_bit + 1
                            debug_log(f"  Field '{self.expr_string}' length from type: {self.length}", "EVAL_VAR", level=4)
                            # Use common length validation before returning
                            self._validate_length(self.expr_string, "VariableExpr")
                            length_str = f" (length={self.length})" if self.length else ""
                            debug_log(f"VariableExpr: '{self.expr_string}' → '{self.expr_string}'{length_str}", "EVAL_VAR", level=3)
                            return self.expr_string
            # If field type not found, continue with normal processing
        
        # Get value from varmap (and length if stored)
        value = self.context.requireVarmap(variable_name=self.expr_string, branch_condition=None)
        
        if not value:
            # Variable not in varmap - for field access, return as-is with calculated length
            if '.' in self.expr_string and self.length:
                debug_log(f"  Field access not in varmap, returning with length: {self.length}", "EVAL_VAR", level=4)
                # Don't return early - let it go through length validation
                value = self.expr_string
            else:
                # Variable not in varmap - try to get length from variable definition
                debug_log(f"  Variable not found in varmap", "EVAL_VAR", level=4)
                
                # Try to get length from current context variables
                if self.expr_string in self.context.variables:
                    var_obj = self.context.variables[self.expr_string]
                    if hasattr(var_obj, 'length') and var_obj.length:
                        self.length = var_obj.length
                        debug_log(f"  Got length from variable definition: {self.length}", "EVAL_VAR", level=4)
                
                # Try parent context for global parameters
                elif self.context.parent_context and self.expr_string in self.context.parent_context.variables:
                    var_obj = self.context.parent_context.variables[self.expr_string]
                    if hasattr(var_obj, 'length') and var_obj.length:
                        self.length = var_obj.length
                        debug_log(f"  Got length from parent context variable definition: {self.length}", "EVAL_VAR", level=4)
                
                # Set value to variable name for symbolic variables not in varmap
                debug_log(f"  Variable definition lookup complete", "EVAL_VAR", level=4)
                value = self.expr_string
        
        # Check if length is stored in varmap
        if self.expr_string in self.context.varmap and self.context.varmap[self.expr_string]:
            mapping = self.context.varmap[self.expr_string][0]
            if 'length' in mapping and mapping['length'] is not None:
                self.length = mapping['length']
                debug_log(f"  Got length from varmap: {self.length}", "EVAL_VAR", level=4)
        
        # Check if value is same as variable name (symbolic parameter)
        if value == self.expr_string:
            debug_log(f"  Symbolic parameter, returning as-is", "EVAL_VAR", level=4)
            # Look up length from variable definition
            if self.expr_string in self.context.variables:
                var_obj = self.context.variables[self.expr_string]
                if hasattr(var_obj, 'length') and var_obj.length:
                    self.length = var_obj.length
                    debug_log(f"  Got length from variable definition: {self.length}", "EVAL_VAR", level=4)
            
            # Use common length validation before returning
            self._validate_length(value, "VariableExpr")
            length_str = f" (length={self.length})" if self.length else ""
            debug_log(f"VariableExpr: '{self.expr_string}' → '{value}'{length_str}", "EVAL_VAR", level=3)
            return value
        
        # Value has already been evaluated in assignment, just extract length from it
        debug_log(f"  Using evaluated value: '{value}'", "EVAL_VAR", level=4)
        
        # Try to determine length from the value expression
        literal_match = re.match(r"(\d+)'[bdhox]", value.strip())
        if literal_match:
            self.length = int(literal_match.group(1))
        else:
            # Handle SystemVerilog literals without width specification (e.g., 'd128)
            shorthand_literal_match = re.match(r"'([bdhox])([0-9a-fA-F]+)", value.strip())
            if shorthand_literal_match:
                # Default to 32-bit for shorthand literals 
                self.length = 32
                debug_log(f"  Shorthand literal '{value}', assuming 32-bit width", "EVAL_VAR", level=4)
            # Also handle decimal shorthand without base indicator (e.g., 'd128)
            elif re.match(r"'d\d+", value.strip()):
                self.length = 32
                debug_log(f"  Decimal shorthand literal '{value}', assuming 32-bit width", "EVAL_VAR", level=4)
            else:
                slice_match = re.match(r'^(.+)\[(\d+):(\d+)\]$', value.strip())
                if slice_match:
                    high = int(slice_match.group(2))
                    low = int(slice_match.group(3))
                    self.length = high - low + 1
                else:
                    # For complex expressions, get length from variable definition
                    if self.expr_string in self.context.variables:
                        var_obj = self.context.variables[self.expr_string]
                        if hasattr(var_obj, 'length') and var_obj.length:
                            self.length = var_obj.length
                            debug_log(f"  Got length from variable definition: {self.length}", "EVAL_VAR", level=4)
                    # Try parent context for global parameters
                    elif self.context.parent_context and self.expr_string in self.context.parent_context.variables:
                        var_obj = self.context.parent_context.variables[self.expr_string]
                        if hasattr(var_obj, 'length') and var_obj.length:
                            self.length = var_obj.length
                            debug_log(f"  Got length from parent context variable definition: {self.length}", "EVAL_VAR", level=4)
        
        # Add parentheses if value is a complex expression to preserve precedence
        formatted_value = self._add_parentheses_if_complex(value)
        
        # Use common length validation
        self._validate_length(formatted_value, "VariableExpr")
        
        length_str = f" (length={self.length})" if self.length else ""
        debug_log(f"VariableExpr: '{self.expr_string}' → '{formatted_value}'{length_str}", "EVAL_VAR", level=3)
        return formatted_value
    
    def _add_parentheses_if_complex(self, value):
        """Add parentheses around complex expressions for clarity"""
        if not value or value == self.expr_string:
            return value
        
        # Check if value is a complex expression (contains operators)
        operators = ['&&', '||', '==', '!=', '<=', '>=', '<<', '>>', '<', '>', '+', '-', '*', '/', '%', '&', '|', '^']
        
        # Check if any operator exists at top level (not inside parentheses/brackets)
        has_operator = False
        depths = {'(': 0, '[': 0, '{': 0}
        closers = {')': '(', ']': '[', '}': '{'}
        
        i = 0
        while i < len(value):
            char = value[i]
            
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
            elif all(d == 0 for d in depths.values()):
                # At top level - check for operators
                for op in operators:
                    if value[i:i+len(op)] == op:
                        has_operator = True
                        break
                if has_operator:
                    break
            i += 1
        
        # Add parentheses if complex and not already fully parenthesized
        if has_operator:
            # Check if outer parens truly wrap the entire expression
            if value.startswith('(') and value.endswith(')'):
                depth = 0
                wraps_all = True
                for j, c in enumerate(value):
                    if c == '(':
                        depth += 1
                    elif c == ')':
                        depth -= 1
                        if depth == 0 and j < len(value) - 1:
                            wraps_all = False
                            break
                if wraps_all:
                    return value  # Already properly wrapped
            return f"({value})"
        else:
            return value
    
