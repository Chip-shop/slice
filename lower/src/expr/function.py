"""
Function call expression type
"""

import copy
from .base import Expr


class FunctionCallExpr(Expr):
    """Function call"""
    
    def __init__(self, expr_string, context, simulator):
        super().__init__(expr_string, context, simulator)
        from src.util import debug_log
        debug_log(f"FunctionCallExpr: '{self.expr_string}'", "EXPR_INIT", level=3)
        self.func_name = None
        self.arguments = []
        self._parse()
    
    def toString(self):
        return f"FunctionCallExpr({self.func_name}(...) {len(self.arguments)} args)"
    
    def _parse(self):
        from .factory import ExprFactory
        import re
        
        func_match = re.match(r'(\w+)\s*\((.*)\)\s*$', self.expr_string.strip())
        if not func_match:
            return
        
        self.func_name = func_match.group(1)
        args_str = func_match.group(2).strip()
        
        if args_str:
            arg_strings = self._parse_arguments(args_str)
            self.arguments = [ExprFactory.create(arg, self.context, self.simulator) for arg in arg_strings]
    
    def _parse_arguments(self, args_str):
        args, current_arg, depths = [], "", {'[': 0, '(': 0}
        closers = {']': '[', ')': '('}
        
        for char in args_str:
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
            elif char == ',' and all(d == 0 for d in depths.values()):
                args.append(current_arg.strip())
                current_arg = ""
                continue
            current_arg += char
        
        if current_arg.strip():
            args.append(current_arg.strip())
        return args
    
    def evaluate(self, target_length=None):
        """Evaluate function call with optional target length"""
        from src.util import debug_log
        from .factory import ExprFactory
        
        if not self.func_name or not self.arguments:
            return self.expr_string
        
        arg_values = [arg_expr.evaluate() for arg_expr in self.arguments]
        debug_log(f"Evaluating function '{self.func_name}' with args: {arg_values}", "EVAL_FUNC", level=3)
        
        if not self.simulator.global_context or not hasattr(self.simulator.global_context, 'functions'):
            debug_log(f"No global context or functions available", "EVAL_FUNC", level=3)
            return self.expr_string
        
        if self.func_name not in self.simulator.global_context.functions:
            debug_log(f"Function '{self.func_name}' not found in global context", "EVAL_FUNC", level=3)
            return self.expr_string
        
        func_ctx = self.simulator.global_context.functions[self.func_name]
        debug_log(f"Found function context for '{self.func_name}'", "EVAL_FUNC", level=4)
        
        # Create a fresh context for function evaluation with parameter substitution
        original_varmap = func_ctx.varmap
        func_ctx.varmap = copy.deepcopy(original_varmap)
        
        try:
            # Set function parameters in function context
            if hasattr(func_ctx, 'io_variable_map') and 'inputs' in func_ctx.io_variable_map:
                for i, param in enumerate(func_ctx.io_variable_map['inputs']):
                    if i < len(arg_values):
                        arg_length = None
                        if i < len(self.arguments) and hasattr(self.arguments[i], 'length'):
                            arg_length = self.arguments[i].length
                        
                        func_ctx.varmap[param] = [{
                            'expr': arg_values[i],
                            'branch_id': None,
                            'branch_condition': None,
                            'is_final': True,
                            'length': arg_length
                        }]
                        debug_log(f"  Set function param '{param}' = '{arg_values[i]}' (length={arg_length})", "EVAL_FUNC", level=4)
            
            # Re-evaluate function with substituted parameters
            self.simulator.evaluateContext(func_ctx)
            
            # Get the actual computed result
            if self.func_name in func_ctx.varmap:
                result_mappings = func_ctx.varmap[self.func_name]
                if result_mappings:
                    latest_mapping = result_mappings[-1]  # Get latest assignment
                    result_expr = latest_mapping['expr']
                    
                    debug_log(f"Function '{self.func_name}' returned: '{result_expr}'", "EVAL_FUNC", level=3)
                    
                    # If result is still symbolic, try to expand it further
                    if result_expr != self.func_name:
                        # Substitute function parameters in the result expression
                        substituted_expr = result_expr
                        
                        # Replace parameter references with actual parameter values
                        if hasattr(func_ctx, 'io_variable_map') and 'inputs' in func_ctx.io_variable_map:
                            for i, param in enumerate(func_ctx.io_variable_map['inputs']):
                                if i < len(arg_values) and param in func_ctx.varmap:
                                    param_value = arg_values[i]
                                    # Simple string substitution for parameter references
                                    # Replace whole word matches to avoid partial replacements
                                    import re
                                    pattern = r'\b' + re.escape(param) + r'\b'
                                    substituted_expr = re.sub(pattern, param_value, substituted_expr)
                                    debug_log(f"  Substituted '{param}' with '{param_value}' in result", "EVAL_FUNC", level=4)
                        
                        # Evaluate the substituted expression in caller context
                        return_expr = ExprFactory.create(substituted_expr, self.context, self.simulator)
                        final_result = return_expr.evaluate()
                        
                        # Inherit length
                        if hasattr(return_expr, 'length'):
                            self.length = return_expr.length
                        
                        debug_log(f"FunctionCallExpr: '{self.expr_string}' → '{final_result}' (after substitution)", "EVAL_FUNC", level=3)
                        return final_result
                    else:
                        # Still symbolic - use default length
                        self.length = 32
                        debug_log(f"Function still symbolic, using default length", "EVAL_FUNC", level=3)
                        return result_expr
            
            # Fallback
            self.length = 32
            return self.expr_string
            
        finally:
            func_ctx.varmap = original_varmap
