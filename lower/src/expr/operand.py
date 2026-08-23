"""
Operand expression types - operations with 1, 2, or 3 operands
"""

from .base import Expr


class OperandExpr(Expr):
    """Base class for operations on operands"""
    pass


class BinaryOpExpr(OperandExpr):
    """Binary operations: a op b"""
    
    def __init__(self, expr_string, context, simulator):
        super().__init__(expr_string, context, simulator)
        from src.util import debug_log
        self.left = None
        self.operator = None
        self.right = None
        self._parse()
        debug_log(f"BinaryOpExpr: '{self.expr_string}'", "EXPR_INIT", level=3)
    
    def _parse(self):
        from .factory import ExprFactory
        from src.util import debug_log
        
        operators = ['==', '!=', '<=', '>=', '<<', '>>', '&&', '||', '=', '<', '>', '+', '-', '*', '/', '%', '&', '|', '^']
        
        debug_log(f"BinaryOpExpr._parse() parsing: '{self.expr_string}'", "PARSE_BINARY", level=4)
        
        for op in operators:
            depths = {'(': 0, '[': 0, '{': 0}
            closers = {')': '(', ']': '[', '}': '{'}
            
            for i, char in enumerate(self.expr_string):
                # Update depth tracking first
                if char in depths:
                    depths[char] += 1
                elif char in closers:
                    depths[closers[char]] -= 1
                
                # Check for operator only when at depth 0
                if all(d == 0 for d in depths.values()):
                    if self.expr_string[i:i+len(op)] == op:
                        left_str = self.expr_string[:i].strip()
                        right_str = self.expr_string[i+len(op):].strip()
                        debug_log(f"  Found operator '{op}' at position {i}", "PARSE_BINARY", level=4)
                        debug_log(f"  Left: '{left_str}'", "PARSE_BINARY", level=4)
                        debug_log(f"  Right: '{right_str}'", "PARSE_BINARY", level=4)
                        if left_str and right_str and i > 0 and i + len(op) < len(self.expr_string):
                            self.left = ExprFactory.create(left_str, self.context, self.simulator)
                            self.operator = op
                            self.right = ExprFactory.create(right_str, self.context, self.simulator)
                            debug_log(f"  Successfully parsed binary op: '{self.operator}'", "PARSE_BINARY", level=4)
                            return
    
    def toString(self):
        if not self.operator:
            return f"BinaryOpExpr: no operator\n  expr: '{self.expr_string}'"
        
        left_str = self.left.toString() if hasattr(self.left, 'toString') else str(self.left)
        right_str = self.right.toString() if hasattr(self.right, 'toString') else str(self.right)
        
        return f"BinaryOpExpr:\n  left: {left_str}\n  op: {self.operator}\n  right: {right_str}"
    
    def evaluate(self, target_length=None):
        """Evaluate binary operation with optional target length"""
        from src.util import debug_log
        
        if not self.left or not self.right:
            return self.expr_string
        
        # Evaluate both operands first
        left_val = self.left.evaluate()
        right_val = self.right.evaluate()
        debug_log(f"  left_val: '{left_val}'", "EVAL_BINARY", level=4)
        debug_log(f"  right_val: '{right_val}'", "EVAL_BINARY", level=4)
        
        if self.operator == '=':
            return right_val
        
        # Optimize shift operations: var >> literal -> var[high:shift_amount]
        if self.operator == '>>':
            shift_amount = self._get_shift_amount(right_val)
            if shift_amount is not None:
                var_name = self._get_variable_name(left_val)
                if var_name:
                    var_width = self._get_variable_width(var_name)
                    if var_width:
                        if shift_amount == 0:
                            # Shift by 0 - return the value as-is
                            result = left_val
                            self.length = var_width
                        elif shift_amount < var_width:
                            # Normal shift - slice the bits
                            result = f"{left_val}[{var_width - 1}:{shift_amount}]"
                            self.length = var_width - shift_amount
                        else:
                            # Shift amount >= width - result is 0
                            result = f"{var_width}'h0"
                            self.length = var_width
                        debug_log(f"BinaryOpExpr({self.operator}): '{self.expr_string}' → '{result}' (length={self.length})", "EVAL_BINARY", level=3)
                        return result
            
            # Shift optimization failed - inherit length from left operand
            if hasattr(self.left, 'length') and self.left.length:
                self.length = self.left.length
                debug_log(f"  Shift not optimized, inherited length from left: {self.length}", "EVAL_BINARY", level=4)
        
        # Handle comparison operations - they always return 1-bit results
        if self.operator in ['==', '!=', '<', '>', '<=', '>=']:
            self.length = 1  # Comparison result is always 1 bit
            
            # Try to evaluate comparison between SystemVerilog literals
            left_num = self._get_literal_value(left_val)
            right_num = self._get_literal_value(right_val)
            
            if left_num is not None and right_num is not None:
                if self.operator == '==':
                    result = '1\'b1' if left_num == right_num else '1\'b0'
                elif self.operator == '!=':
                    result = '1\'b1' if left_num != right_num else '1\'b0'
                elif self.operator == '<':
                    result = '1\'b1' if left_num < right_num else '1\'b0'
                elif self.operator == '>':
                    result = '1\'b1' if left_num > right_num else '1\'b0'
                elif self.operator == '<=':
                    result = '1\'b1' if left_num <= right_num else '1\'b0'
                elif self.operator == '>=':
                    result = '1\'b1' if left_num >= right_num else '1\'b0'
                debug_log(f"BinaryOpExpr({self.operator}): '{self.expr_string}' → '{result}' (length={self.length})", "EVAL_BINARY", level=3)
                return result
            else:
                # Can't evaluate literals, return symbolic comparison
                # Add parentheses around operands with lower-precedence operators
                # (e.g., bitwise & has lower precedence than == in SystemVerilog)
                left_formatted = self._add_parentheses_if_needed(left_val, self.operator, 'left')
                right_formatted = self._add_parentheses_if_needed(right_val, self.operator, 'right')
                result = f"{left_formatted} {self.operator} {right_formatted}"
                debug_log(f"BinaryOpExpr({self.operator}): '{self.expr_string}' → '{result}' (length={self.length})", "EVAL_BINARY", level=3)
                return result
        
        # Handle modulo operation - result length based on divisor (right operand)
        if self.operator == '%':
            # For A % B, result is at most B-1, so inherit length from right operand
            if hasattr(self.right, 'length') and self.right.length:
                self.length = self.right.length
                result = f"{left_val} % {right_val}"
                debug_log(f"BinaryOpExpr({self.operator}): '{self.expr_string}' → '{result}' (length={self.length})", "EVAL_BINARY", level=3)
                return result
        
        try:
            result = eval(f"{left_val} {self.operator} {right_val}")
            debug_log(f"BinaryOpExpr({self.operator}): '{self.expr_string}' → '{result}'", "EVAL_BINARY", level=3)
            
            # Set length based on result type
            if isinstance(result, bool):
                self.length = 1
            
            # Enforce length tracking
            if self.length is None:
                from src.util import STRICT_TYPE_CHECKING
                debug_log(f"WARNING: BinaryOpExpr has no length after evaluation: {self.expr_string}", "EVAL_BINARY", level=1)
                debug_log(f"  Expression: '{self.expr_string}'", "EVAL_BINARY", level=0)
                debug_log(f"  Operator: '{self.operator}'", "EVAL_BINARY", level=0)
                debug_log(f"  Left operand: '{left_val}'", "EVAL_BINARY", level=0)
                debug_log(f"  Right operand: '{right_val}'", "EVAL_BINARY", level=0)
                debug_log(f"  Result: '{result}'", "EVAL_BINARY", level=0)
                debug_log(f"  Result type: {type(result)}", "EVAL_BINARY", level=0)
                
                if STRICT_TYPE_CHECKING:
                    print(f"[ERROR] BinaryOpExpr has no length after evaluation: {self.expr_string}")
                    self.length = 32
                else:
                    # Non-strict mode: use default length
                    self.length = 32
                    debug_log(f"  Using default length 32 in non-strict mode", "EVAL_BINARY", level=2)
            
            return str(result)
        except:
            # Add parentheses when operands are complex expressions to preserve precedence
            left_formatted = self._add_parentheses_if_needed(left_val, self.operator, 'left')
            right_formatted = self._add_parentheses_if_needed(right_val, self.operator, 'right')
            
            result = f"{left_formatted} {self.operator} {right_formatted}"
            debug_log(f"BinaryOpExpr({self.operator}): '{self.expr_string}' → '{result}'", "EVAL_BINARY", level=3)
            
            # Try to inherit length from left operand for unknown operations
            if hasattr(self.left, 'length') and self.left.length:
                self.length = self.left.length
            
            # Enforce length tracking
            if self.length is None:
                from src.util import STRICT_TYPE_CHECKING
                debug_log(f"WARNING: BinaryOpExpr has no length for unevaluated expression", "EVAL_BINARY", level=1)
                debug_log(f"  Expression: '{self.expr_string}'", "EVAL_BINARY", level=0)
                debug_log(f"  Operator: '{self.operator}'", "EVAL_BINARY", level=0)
                debug_log(f"  Left operand: '{left_val}'", "EVAL_BINARY", level=0)
                debug_log(f"  Right operand: '{right_val}'", "EVAL_BINARY", level=0)
                debug_log(f"  Result: '{result}'", "EVAL_BINARY", level=0)
                left_len = self.left.length if hasattr(self.left, 'length') else None
                right_len = self.right.length if hasattr(self.right, 'length') else None
                debug_log(f"  Left operand length: {left_len}", "EVAL_BINARY", level=0)
                debug_log(f"  Right operand length: {right_len}", "EVAL_BINARY", level=0)
                debug_log(f"  Could not inherit length from operands", "EVAL_BINARY", level=0)
                
                if STRICT_TYPE_CHECKING:
                    print(f"[FATAL] BinaryOpExpr cannot determine length: {self.expr_string}")
                    print(f"[ERROR] BinaryOpExpr cannot determine length: {self.expr_string}, Left: {left_len}, Right: {right_len}")
                    self.length = 32
                else:
                    # Non-strict mode: try to inherit from longer operand, or use default
                    if left_len and right_len:
                        self.length = max(left_len, right_len)
                        debug_log(f"  Using longer operand length {self.length} in non-strict mode", "EVAL_BINARY", level=2)
                    elif left_len:
                        self.length = left_len
                        debug_log(f"  Using left operand length {self.length} in non-strict mode", "EVAL_BINARY", level=2)
                    elif right_len:
                        self.length = right_len
                        debug_log(f"  Using right operand length {self.length} in non-strict mode", "EVAL_BINARY", level=2)
                    else:
                        self.length = 32
                        debug_log(f"  Using default length 32 in non-strict mode", "EVAL_BINARY", level=2)
            
            return result
    
    def _get_literal_value(self, literal_expr):
        """Extract numeric value from SystemVerilog literal"""
        import re
        match = re.match(r"(\d+)'([bdhox])([0-9a-fA-F]+)", literal_expr.strip())
        if match:
            base_map = {'b': 2, 'd': 10, 'h': 16, 'x': 16, 'o': 8}
            base = match.group(2)
            value = int(match.group(3), base_map.get(base, 10))
            return value
        return None
    
    def _get_shift_amount(self, literal_expr):
        """Extract numeric value from literal expression"""
        import re
        match = re.match(r"(\d+)'([bdhox])([0-9a-fA-F]+)", literal_expr.strip())
        if match:
            base_map = {'b': 2, 'd': 10, 'h': 16, 'x': 16, 'o': 8}
            base = match.group(2)
            value = int(match.group(3), base_map.get(base, 10))
            return value
        return None
    
    def _get_variable_name(self, expr):
        """Extract variable name from expression"""
        import re
        match = re.match(r'^(\w+)', expr.strip())
        return match.group(1) if match else None
    
    def _get_variable_width(self, var_name):
        """Get width of a variable"""
        if not self.simulator.global_context:
            return None
        
        gc = self.simulator.global_context
        contexts = [getattr(gc, 'variables', {})]
        if hasattr(gc, 'functions'):
            contexts.extend(getattr(ctx, 'variables', {}) for ctx in gc.functions.values())
        if hasattr(gc, 'modules'):
            contexts.extend(getattr(ctx, 'variables', {}) for ctx in gc.modules.values())
        
        for variables in contexts:
            if var_name in variables:
                var_obj = variables[var_name]
                if hasattr(var_obj, 'length') and var_obj.length:
                    if isinstance(var_obj.length, int):
                        return var_obj.length
                    else:
                        return None
        print("[Error] met undefined variable "+var_name)
        #exit(1)
        return None
    
    def _add_parentheses_if_needed(self, operand_val, current_op, position):
        """Add parentheses around complex operands to preserve operator precedence"""
        # Operator precedence (higher number = higher precedence)
        precedence = {
            '||': 1, '&&': 2, '|': 3, '^': 4, '&': 5,
            '==': 6, '!=': 6, '<': 7, '<=': 7, '>': 7, '>=': 7,
            '<<': 8, '>>': 8, '+': 9, '-': 9, '*': 10, '/': 10, '%': 10
        }
        
        current_prec = precedence.get(current_op, 5)
        
        # Check if operand contains operators that need parentheses
        has_lower_prec_op = False
        for op, prec in precedence.items():
            if op in operand_val and prec < current_prec:
                # Check if operator is at top level (not inside parentheses)
                depths = {'(': 0, '[': 0, '{': 0}
                closers = {')': '(', ']': '[', '}': '{'}
                for i in range(len(operand_val) - len(op) + 1):
                    if all(d == 0 for d in depths.values()) and operand_val[i:i+len(op)] == op:
                        has_lower_prec_op = True
                        break
                    char = operand_val[i] if i < len(operand_val) else ''
                    if char in depths:
                        depths[char] += 1
                    elif char in closers:
                        depths[closers[char]] -= 1
                if has_lower_prec_op:
                    break
        
        # Add parentheses if operand has lower precedence operators
        if has_lower_prec_op and not (operand_val.startswith('(') and operand_val.endswith(')')):
            return f"({operand_val})"
        else:
            return operand_val


class TernaryOpExpr(OperandExpr):
    """Ternary operation: cond ? true : false"""
    
    def __init__(self, expr_string, context, simulator):
        super().__init__(expr_string, context, simulator)
        from src.util import debug_log
        self.condition = None
        self.true_expr = None
        self.false_expr = None
        self._parse()
        debug_log(f"TernaryOpExpr: '{self.expr_string}'", "EXPR_INIT", level=3)
        debug_log(f"\tCondition:{self.condition.toString()}\n\tTrue_Expr:{self.true_expr.toString()}\n\tFalse_Expr:{self.false_expr.toString()}","TerOpExprINIT",level=4)

    
    def _parse(self):
        from .factory import ExprFactory
        
        # Find ? at top level
        depths = {'(': 0, '[': 0, '{': 0}
        closers = {')': '(', ']': '[', '}': '{'}
        q_pos = -1
        
        for i, char in enumerate(self.expr_string):
            if all(d == 0 for d in depths.values()) and char == '?':
                q_pos = i
                break
            
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
        
        if q_pos < 0:
            return
        
        condition_str = self.expr_string[:q_pos].strip()
        remainder = self.expr_string[q_pos+1:]
        
        # Find : at top level
        depths = {'(': 0, '[': 0, '{': 0}
        colon_pos = -1
        
        for i, char in enumerate(remainder):
            if all(d == 0 for d in depths.values()) and char == ':':
                colon_pos = i
                break
            
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
        
        if colon_pos >= 0:
            true_str = remainder[:colon_pos].strip()
            false_str = remainder[colon_pos+1:].strip()
            
            self.condition = ExprFactory.create(condition_str, self.context, self.simulator)
            self.true_expr = ExprFactory.create(true_str, self.context, self.simulator)
            self.false_expr = ExprFactory.create(false_str, self.context, self.simulator)
    
    def toString(self):
        if not self.condition:
            return f"TernaryOpExpr: not parsed\n  expr: '{self.expr_string}'"
        
        cond_str = self.condition.toString() if hasattr(self.condition, 'toString') else str(self.condition)
        true_str = self.true_expr.toString() if hasattr(self.true_expr, 'toString') else str(self.true_expr)
        false_str = self.false_expr.toString() if hasattr(self.false_expr, 'toString') else str(self.false_expr)
        
        return f"TernaryOpExpr:{self.expr_string}\n  condition: {cond_str}\n  true: {true_str}\n  false: {false_str}"
    
    def evaluate(self, target_length=None):
        """Evaluate ternary with optional target length"""
        from src.util import debug_log
        import re
        
        if not self.condition or not self.true_expr or not self.false_expr:
            return self.expr_string
        
        # Always evaluate all parts first
        cond_val = self.condition.evaluate()
        true_val = self.true_expr.evaluate()
        false_val = self.false_expr.evaluate()
        
        debug_log(f"  condition: '{cond_val}'", "EVAL_TERNARY", level=4)
        debug_log(f"  true branch: '{true_val}'", "EVAL_TERNARY", level=4)
        debug_log(f"  false branch: '{false_val}'", "EVAL_TERNARY", level=4)
        
        # Check if condition is a SystemVerilog boolean literal
        sv_bool_match = re.match(r"1'b([01])", cond_val.strip())
        if sv_bool_match:
            is_true = sv_bool_match.group(1) == '1'
            result = true_val if is_true else false_val
            # Inherit length from selected branch
            if hasattr(self.true_expr if is_true else self.false_expr, 'length'):
                self.length = (self.true_expr if is_true else self.false_expr).length
            debug_log(f"TernaryOpExpr: Selected {'true' if is_true else 'false'} branch: '{result}' (length={self.length})", "EVAL_TERNARY", level=3)
            return result
        
        # Try to evaluate condition as Python expression
        try:
            if eval(cond_val):
                result = true_val
                if hasattr(self.true_expr, 'length'):
                    self.length = self.true_expr.length
                debug_log(f"TernaryOpExpr: Selected true branch: '{result}' (length={self.length})", "EVAL_TERNARY", level=3)
                return result
            else:
                result = false_val
                if hasattr(self.false_expr, 'length'):
                    self.length = self.false_expr.length
                debug_log(f"TernaryOpExpr: Selected false branch: '{result}' (length={self.length})", "EVAL_TERNARY", level=3)
                return result
        except:
            # Can't evaluate condition - return as ternary with evaluated parts
            result = f"{cond_val} ? {true_val} : {false_val}"
            
            # Get branch lengths
            true_len = self.true_expr.length if hasattr(self.true_expr, 'length') else None
            false_len = self.false_expr.length if hasattr(self.false_expr, 'length') else None
            
            # Handle missing lengths - delegate to common validation
            if true_len is None or false_len is None:
                # Set best available length
                if true_len is not None:
                    self.length = true_len
                    debug_log(f"  Using true branch length: {true_len}", "EVAL_TERNARY", level=3)
                elif false_len is not None:
                    self.length = false_len
                    debug_log(f"  Using false branch length: {false_len}", "EVAL_TERNARY", level=3)
                # else: length remains None, will be handled by _validate_length
            else:
                # Both branches have lengths
                if true_len != false_len:
                    from src.util import STRICT_TYPE_CHECKING
                    if STRICT_TYPE_CHECKING:
                        debug_log(f"FATAL ERROR in TernaryOpExpr.evaluate(): Branch length mismatch", "EVAL_TERNARY", level=0)
                        debug_log(f"  Expression: '{self.expr_string}'", "EVAL_TERNARY", level=0)
                        debug_log(f"  Condition: '{cond_val}'", "EVAL_TERNARY", level=0)
                        debug_log(f"  True branch: '{true_val}' (length: {true_len})", "EVAL_TERNARY", level=0)
                        debug_log(f"  False branch: '{false_val}' (length: {false_len})", "EVAL_TERNARY", level=0)
                        debug_log(f"  Ternary branches must have matching lengths", "EVAL_TERNARY", level=0)
                        print(f"[ERROR] TernaryOpExpr branches have different lengths: {self.expr_string}")
                        print(f"[ERROR] True length: {true_len}, False length: {false_len}")
                        self.length = min(true_len, false_len)
                    else:
                        # Non-strict mode: cast to shorter length
                        shorter_len = min(true_len, false_len)
                        self.length = shorter_len
                        debug_log(f"TernaryOpExpr: Branch length mismatch in non-strict mode - casting to shorter length {shorter_len}", "EVAL_TERNARY", level=2)
                        debug_log(f"  True length: {true_len} -> {shorter_len}", "EVAL_TERNARY", level=3)
                        debug_log(f"  False length: {false_len} -> {shorter_len}", "EVAL_TERNARY", level=3)
                        
                        # Apply casting if needed
                        if true_len > shorter_len:
                            true_val = f"{true_val}[{shorter_len-1}:0]"
                        if false_len > shorter_len:
                            false_val = f"{false_val}[{shorter_len-1}:0]"
                else:
                    self.length = true_len
            
            # Wrap in parentheses: ternary ?: has the lowest precedence in SV,
            # so (cond ? A : B) must be parenthesized when used as an operand
            # of ==, !=, ||, &&, &, |, +, -, etc.  (Bug-6 fix)
            result = f"({cond_val} ? {true_val} : {false_val})"
            # Use common length validation
            self._validate_length(result, "TernaryOpExpr")
            debug_log(f"TernaryOpExpr: '{self.expr_string}' → '{result}' (length={self.length})", "EVAL_TERNARY", level=3)
            return result


class UnaryOpExpr(OperandExpr):
    """Unary operation: op a"""
    
    def __init__(self, expr_string, context, simulator):
        super().__init__(expr_string, context, simulator)
        from src.util import debug_log
        debug_log(f"UnaryOpExpr: '{self.expr_string}'", "EXPR_INIT", level=3)
        self.operator = None
        self.operand = None
        self._parse()
    
    def _parse(self):
        from .factory import ExprFactory
        
        # Check for prefix operators
        prefix_ops = ['-', '+', '!', '~']
        
        for op in prefix_ops:
            if self.expr_string.startswith(op):
                operand_str = self.expr_string[len(op):].strip()
                if operand_str:
                    self.operator = op
                    self.operand = ExprFactory.create(operand_str, self.context, self.simulator)
                    return
    
    def toString(self):
        if not self.operator:
            return f"UnaryOpExpr: no operator\n  expr: '{self.expr_string}'"
        
        operand_str = self.operand.toString() if hasattr(self.operand, 'toString') else str(self.operand)
        return f"UnaryOpExpr:\n  op: {self.operator}\n  operand: {operand_str}"
    
    @staticmethod
    def _operand_needs_parentheses(operand_val):
        """Check if operand contains top-level binary operators that need parentheses.
        
        Unary operators (!, ~) bind tighter than binary operators (==, &&, ||, etc.),
        so !a == b means (!a) == b, not !(a == b). We must add parentheses when
        the operand evaluates to an expression containing binary operators.
        """
        binary_ops = ['==', '!=', '<=', '>=', '<<', '>>', '&&', '||', '<', '>', '+', '-', '*', '/', '%', '&', '|', '^']
        
        # Already wrapped in parens
        if operand_val.startswith('(') and operand_val.endswith(')'):
            return False
        
        # Check for any binary operator at top level (depth 0)
        depths = {'(': 0, '[': 0, '{': 0}
        closers = {')': '(', ']': '[', '}': '{'}
        
        i = 0
        while i < len(operand_val):
            char = operand_val[i]
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
            
            if all(d == 0 for d in depths.values()):
                for op in binary_ops:
                    if operand_val[i:i+len(op)] == op:
                        # Make sure it's not part of a longer token (e.g., '=' in '==')
                        return True
            i += 1
        
        return False
    
    def evaluate(self, target_length=None):
        """Evaluate unary with optional target length"""
        from src.util import debug_log
        
        if not self.operand:
            return self.expr_string
        
        debug_log(f"UnaryOpExpr.evaluate: {self.operator}", "EVAL_UNARY", level=3)
        operand_val = self.operand.evaluate()
        debug_log(f"  operand: '{operand_val}'", "EVAL_UNARY", level=4)
        
        # Inherit length from operand
        if hasattr(self.operand, 'length'):
            self.length = self.operand.length
        
        try:
            result = eval(f"{self.operator}{operand_val}")
            debug_log(f"  result: '{result}'", "EVAL_UNARY", level=3)
            return str(result)
        except:
            # Wrap operand in parentheses if it contains binary operators
            # to preserve precedence (e.g., !(a == b) not !a == b)
            needs_parens = self._operand_needs_parentheses(operand_val)
            if needs_parens:
                result = f"{self.operator}({operand_val})"
            else:
                result = f"{self.operator}{operand_val}"
            debug_log(f"  result (unevaluated): '{result}'", "EVAL_UNARY", level=3)
            
            # Enforce length tracking
            if self.length is None:
                debug_log(f"FATAL ERROR in UnaryOpExpr.evaluate(): No length", "EVAL_UNARY", level=0)
                debug_log(f"  Expression: '{self.expr_string}'", "EVAL_UNARY", level=0)
                debug_log(f"  Operator: '{self.operator}'", "EVAL_UNARY", level=0)
                debug_log(f"  Operand: '{operand_val}'", "EVAL_UNARY", level=0)
                debug_log(f"  Result: '{result}'", "EVAL_UNARY", level=0)
                operand_len = self.operand.length if hasattr(self.operand, 'length') else None
                debug_log(f"  Operand length: {operand_len}", "EVAL_UNARY", level=0)
                debug_log(f"  Could not inherit length from operand", "EVAL_UNARY", level=0)
                print(f"[ERROR] UnaryOpExpr has no length: {self.expr_string}, Operand length: {operand_len}")
                self.length = 0
            
            return result


class IndexOpExpr(OperandExpr):
    """Bit indexing/slicing operation: expr[bits] or expr[high:low]"""
    
    @staticmethod
    def resolve_literal_slice(expr_str):
        """Resolve a literal[H:L] expression to a concrete literal value.
        
        Examples:
            "7'h5[3:0]"  → "4'h5"
            "7'h10[5:0]" → "6'h10"
            "7'h22[5:0]" → "6'h22"
            "7'h67[5:0]" → "6'h27"  (0x67 & 0x3F = 0x27)
            "instr_isa[7:0]" → None  (not a literal base)
        
        Returns:
            Resolved literal string, or None if not a literal slice.
        """
        import re
        m = re.match(r"^(\d+)'([bdhox])([0-9a-fA-F]+)\[(\d+):(\d+)\]$", expr_str.strip())
        if not m:
            return None
        
        base_map = {'b': 2, 'd': 10, 'h': 16, 'x': 16, 'o': 8}
        base_char = m.group(2)
        value = int(m.group(3), base_map.get(base_char, 10))
        high = int(m.group(4))
        low = int(m.group(5))
        
        bit_width = high - low + 1
        extracted = (value >> low) & ((1 << bit_width) - 1)
        return f"{bit_width}'{base_char}{extracted:x}" if base_char == 'h' else f"{bit_width}'{base_char}{extracted}"
    
    def __init__(self, expr_string, context, simulator):
        super().__init__(expr_string, context, simulator)
        from src.util import debug_log
        
        self.base_expr = None
        self.high_bit = None
        self.low_bit = None
        self._parse()
        debug_log(f"Build IndexOpExpr: '{self.expr_string}'", "EXPR_INIT", level=3)
        # debug_log(f"\tbase_expr: {self.base_expr}\n\thigh_bit: {self.high_bit}\n\tlow_bit: {self.low_bit}", "EXPR_INIT", level=3)
    
    def _parse(self):
        from .factory import ExprFactory
        import re
        
        # Find last [ at depth 0 (postfix operator)
        depths = {'(': 0, '[': 0, '{': 0}
        closers = {')': '(', ']': '[', '}': '{'}
        last_bracket = -1
        
        for i, char in enumerate(self.expr_string):
            if all(d == 0 for d in depths.values()) and char == '[':
                last_bracket = i
            
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
        
        if last_bracket >= 0 and self.expr_string.endswith(']'):
            base_str = self.expr_string[:last_bracket].strip()
            index_str = self.expr_string[last_bracket+1:-1].strip()
            
            # Parse index: either single bit or range
            if ':' in index_str:
                parts = index_str.split(':')
                if len(parts) == 2 and parts[0].isdigit() and parts[1].isdigit():
                    self.high_bit = int(parts[0])
                    self.low_bit = int(parts[1])
            elif index_str.isdigit():
                self.high_bit = self.low_bit = int(index_str)
            
            if base_str:
                self.base_expr = ExprFactory.create(base_str, self.context, self.simulator)
    
    def toString(self):
        if not self.base_expr:
            return f"IndexOpExpr: not parsed\n  expr: '{self.expr_string}'"
        
        base_str = self.base_expr.toString() if hasattr(self.base_expr, 'toString') else str(self.base_expr)
        
        if self.high_bit == self.low_bit:
            return f"IndexOpExpr: {self.expr_string}\n  base: {base_str}\n  index: [{self.high_bit}]"
        else:
            return f"IndexOpExpr: {self.expr_string}\n  base: {base_str}\n  range: [{self.high_bit}:{self.low_bit}]"
    
    def evaluate(self, target_length=None):
        """Evaluate index operation with optional target length"""
        from src.util import debug_log
        import re
        
        if not self.base_expr:
            return self.expr_string
        
        base_val = self.base_expr.evaluate()
        debug_log(f"  base: '{base_val}'", "EVAL_INDEX", level=4)
        
        # Try to evaluate if base is a literal
        literal_match = re.match(r"(\d+)'([bdhox])([0-9a-fA-F]+)", base_val.strip())
        if literal_match:
            base_map = {'b': 2, 'd': 10, 'h': 16, 'x': 16, 'o': 8}
            base = literal_match.group(2)
            value = int(literal_match.group(3), base_map.get(base, 10))
            
            if self.high_bit == self.low_bit:
                # Single bit extraction
                bit_value = (value >> self.high_bit) & 1
                result = f"1'b{bit_value}"
                self.length = 1
            else:
                # Range extraction
                bit_width = self.high_bit - self.low_bit + 1
                extracted_value = (value >> self.low_bit) & ((1 << bit_width) - 1)
                result = f"{bit_width}'h{extracted_value:x}"
                self.length = bit_width
            
            debug_log(f"IndexOpExpr: '{self.expr_string}' → '{result}' (length={self.length})", "EVAL_INDEX", level=3)
            return result
        
        # Check if base has indexing that can be collapsed: var[outer_high:outer_low][inner_high:inner_low]
        nested_match = re.match(r'^(.+)\[(\d+):(\d+)\]$', base_val.strip())
        if nested_match:
            base_var = nested_match.group(1)
            outer_high = int(nested_match.group(2))
            outer_low = int(nested_match.group(3))
            outer_width = outer_high - outer_low + 1
            
            # Only collapse if inner range fits within outer range
            if self.high_bit < outer_width and self.low_bit < outer_width:
                # Collapse nested indexing
                if self.high_bit == self.low_bit:
                    collapsed_bit = outer_low + self.high_bit
                    result = f"{base_var}[{collapsed_bit}]"
                    self.length = 1
                else:
                    collapsed_high = outer_low + self.high_bit
                    collapsed_low = outer_low + self.low_bit
                    result = f"{base_var}[{collapsed_high}:{collapsed_low}]"
                    self.length = collapsed_high - collapsed_low + 1
                
                debug_log(f"IndexOpExpr: '{self.expr_string}' → '{result}' (collapsed, length={self.length})", "EVAL_INDEX", level=3)
                return result
            else:
                # Inner range exceeds outer width — zero-extend (Verilog semantics:
                # indexing beyond width of a value yields zeros in upper bits)
                debug_log(f"IndexOpExpr: inner range [{self.high_bit}:{self.low_bit}] exceeds outer width {outer_width}, applying zero-extension", "EVAL_INDEX", level=3)
                requested_width = self.high_bit - self.low_bit + 1
                if self.low_bit == 0 and requested_width > outer_width:
                    # Taking [N:0] from a narrower value — zero-extend
                    pad_width = requested_width - outer_width
                    result = f"{{{pad_width}'b0,{base_val}}}"
                    self.length = requested_width
                    debug_log(f"IndexOpExpr: '{self.expr_string}' → '{result}' (zero-extended, length={self.length})", "EVAL_INDEX", level=3)
                    return result
                # Other cases (non-zero low_bit, partial overlap) — fall through
        
        # Simply apply indexing to base value
        if self.high_bit == self.low_bit:
            result = f"{base_val}[{self.high_bit}]"
            self.length = 1
        else:
            result = f"{base_val}[{self.high_bit}:{self.low_bit}]"
            self.length = self.high_bit - self.low_bit + 1
        
        debug_log(f"IndexOpExpr: '{self.expr_string}' → '{result}' (length={self.length})", "EVAL_INDEX", level=3)
        return result
