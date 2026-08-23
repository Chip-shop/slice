"""
Expression factory for creating appropriate Expr types
"""

import re
from .literal import LiteralExpr
from .variable import VariableExpr
from .operand import BinaryOpExpr, TernaryOpExpr, UnaryOpExpr, IndexOpExpr
from .function import FunctionCallExpr
from .structure import StructureExpr
from .replication import ReplicationExpr


class ExprFactory:
    """Factory for creating appropriate Expr instances"""
    
    @staticmethod
    def normalize_expr(expr_string):
        """Normalize expression by removing unnecessary outer parentheses"""
        expr_string = expr_string.strip()
        
        # Strip outer parentheses if they wrap entire expression
        while expr_string.startswith('(') and expr_string.endswith(')'):
            depth = 0
            all_enclosed = True
            for i, char in enumerate(expr_string):
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                    if depth == 0 and i < len(expr_string) - 1:
                        all_enclosed = False
                        break
            
            if all_enclosed:
                expr_string = expr_string[1:-1].strip()
            else:
                break
        
        # Strip parens before bit slices: (expr)[bits]
        match = re.match(r'^\((.+)\)(\[[\d:]+\].*)', expr_string)
        if match:
            inner = match.group(1)
            depth = 0
            for char in inner:
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                if depth < 0:
                    break
            if depth == 0:
                expr_string = inner + match.group(2)
        
        return expr_string
    
    @staticmethod
    def create(expr_string, context, simulator):
        """Create appropriate Expr type"""
        from src.util import debug_log
        
        expr_string = ExprFactory.normalize_expr(expr_string)
        
        debug_log(f"ExprFactory.create() for: '{expr_string}'", "EXPR_CREATE", level=4)

        # Check for function calls first
        if ExprFactory._is_function_call(expr_string):
            debug_log(f"  -> Creating FunctionCallExpr", "EXPR_CREATE", level=4)
            return FunctionCallExpr(expr_string, context, simulator)
        
        # Check for replication
        if ExprFactory._is_replication(expr_string):
            debug_log(f"  -> Creating ReplicationExpr", "EXPR_CREATE", level=4)
            return ReplicationExpr(expr_string, context, simulator)
        
        # Check for structures
        if ExprFactory._is_structure(expr_string, context, simulator):
            debug_log(f"  -> Creating StructureExpr", "EXPR_CREATE", level=4)
            return StructureExpr(expr_string, context, simulator)
        
        # Check for index operations (highest precedence - postfix)
        if ExprFactory._is_index_op(expr_string):
            debug_log(f"  -> Creating IndexOpExpr", "EXPR_CREATE", level=4)
            return IndexOpExpr(expr_string, context, simulator)
        
        # Check for ternary (has both ? and :)
        if ExprFactory._is_ternary(expr_string):
            debug_log(f"  -> Creating TernaryOpExpr", "EXPR_CREATE", level=4)
            return TernaryOpExpr(expr_string, context, simulator)
        
        # Check for binary operations
        if ExprFactory._is_binary_op(expr_string):
            debug_log(f"  -> Creating BinaryOpExpr", "EXPR_CREATE", level=4)
            return BinaryOpExpr(expr_string, context, simulator)
        
        # Check for unary operations
        if ExprFactory._is_unary_op(expr_string):
            debug_log(f"  -> Creating UnaryOpExpr", "EXPR_CREATE", level=4)
            return UnaryOpExpr(expr_string, context, simulator)
        
        # Check for variables
        if ExprFactory._is_variable(expr_string):
            debug_log(f"  -> Creating VariableExpr", "EXPR_CREATE", level=4)
            return VariableExpr(expr_string, context, simulator)
        
        debug_log(f"  -> Creating LiteralExpr (fallback)", "EXPR_CREATE", level=4)        
        return LiteralExpr(expr_string, context, simulator)
    
    @staticmethod
    def _is_index_op(expr_string):
        """Check for bit indexing: expr[bits] or expr[high:low]"""
        if not expr_string.endswith(']'):
            return False
        
        # Find matching [ at depth 0
        depths = {'(': 0, '[': 0, '{': 0}
        closers = {')': '(', ']': '[', '}': '{'}
        
        for i, char in enumerate(expr_string):
            if all(d == 0 for d in depths.values()) and char == '[':
                # Check if index contains only digits and possibly :
                index_content = expr_string[i+1:-1]
                if re.match(r'^\d+(?::\d+)?$', index_content):
                    return True
            
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
        
        return False
    
    @staticmethod
    def _is_ternary(expr_string):
        """Check for ternary operator (? with matching :)"""
        depths = {'(': 0, '[': 0, '{': 0}
        closers = {')': '(', ']': '[', '}': '{'}
        has_question = has_colon = False
        
        for char in expr_string:
            if all(d == 0 for d in depths.values()):
                if char == '?':
                    has_question = True
                elif char == ':':
                    has_colon = True
            
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
        
        return has_question and has_colon
    
    @staticmethod
    def _is_binary_op(expr_string):
        """Check for binary operators"""
        operators = ['==', '!=', '<=', '>=', '<<', '>>', '&&', '||', '=', '<', '>', '+', '-', '*', '/', '%', '&', '|', '^']
        depths = {'(': 0, '[': 0, '{': 0}
        closers = {')': '(', ']': '[', '}': '{'}
        
        for i, char in enumerate(expr_string):
            if all(d == 0 for d in depths.values()):
                for op in operators:
                    if expr_string[i:i+len(op)] == op and i > 0 and i + len(op) < len(expr_string):
                        return True
            
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
        
        return False
    
    @staticmethod
    def _is_unary_op(expr_string):
        """Check for unary prefix operators"""
        prefix_ops = ['-', '+', '!', '~']
        for op in prefix_ops:
            if expr_string.startswith(op) and len(expr_string) > len(op):
                return True
        return False
    
    @staticmethod
    def _is_function_call(expr_string):
        """Check for function calls"""
        return bool(re.search(r'\w+\s*\([^)]*\)', expr_string))
    
    @staticmethod
    def _is_structure(expr_string, context, simulator):
        """Check if expression is a structure (concatenation or replication)"""
        expr_string = expr_string.strip()
        
        # Simple check: starts with { and ends with }
        if expr_string.startswith('{') and expr_string.endswith('}'):
            # Verify the braces are balanced and at top level
            depth = 0
            for i, char in enumerate(expr_string):
                if char == '{':
                    depth += 1
                elif char == '}':
                    depth -= 1
                    # If depth reaches 0 before the end, not a valid top-level structure
                    if depth == 0 and i < len(expr_string) - 1:
                        return False
            
            # If we made it through, it's a valid structure
            return depth == 0
        
        return False
    
    @staticmethod
    def _is_replication(expr_string):
        """Check for replication pattern: identifier{value} or number{value}"""
        import re
        # Pattern: count{value} where count is identifier or number
        return bool(re.match(r'^[a-zA-Z_\w\d]+\{[^}]+\}$', expr_string.strip()))
    
    @staticmethod
    def _is_variable(expr_string):
        """Check if expression is a simple variable"""
        # Simple variable: just identifier
        if re.match(r'^[a-zA-Z_]\w*$', expr_string.strip()):
            return True
        
        # Variable with field access: identifier.field or identifier.field.subfield
        if re.match(r'^[a-zA-Z_]\w*(?:\.[a-zA-Z_]\w*)+$', expr_string.strip()):
            return True
        
        # Variable with bit slice: identifier[bits] or identifier[high:low]
        if re.match(r'^[a-zA-Z_]\w*\[\d+(?::\d+)?\]$', expr_string.strip()):
            return True
        
        return False
    
