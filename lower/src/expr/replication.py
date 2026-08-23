"""
Replication expression type for patterns like: count{value}
"""

from .base import Expr


class ReplicationExpr(Expr):
    """Replication pattern: count{value} where count is replicated times"""
    
    def __init__(self, expr_string, context, simulator):
        super().__init__(expr_string, context, simulator)
        from src.util import debug_log
        debug_log(f"ReplicationExpr: '{self.expr_string}'", "EXPR_INIT", level=3)
        self.count_expr = None
        self.value_expr = None
        self._parse()
    
    def _parse(self):
        """Parse count and value"""
        import re
        
        # Match pattern: count{value}
        match = re.match(r'^(.+)\{([^}]+)\}$', self.expr_string.strip())
        if match:
            self.count_expr = match.group(1).strip()
            self.value_expr = match.group(2).strip()
    
    def toString(self):
        return f"ReplicationExpr({self.count_expr}{{{self.value_expr}}})"
    
    def evaluate(self, target_length=None):
        """Evaluate replication and set length"""
        if not self.count_expr or not self.value_expr:
            return self.expr_string
        
        # Get count value
        count_val = None
        try:
            count_val = int(self.count_expr)
        except:
            # Count is variable - look up in varmap
            var_val = self.context.requireVarmap(self.count_expr, branch_condition=None)
            if var_val:
                try:
                    count_val = int(var_val)
                except:
                    pass
        
        if count_val is None:
            # Can't determine count - set length to None for now
            # Note: This will cause error in Simulator - needs to be addressed
            self.length = None
            from src.util import debug_log
            debug_log(f"ReplicationExpr: Cannot determine count for '{self.count_expr}'", "EVAL_REPLIC", level=2)
            return self.expr_string
        
        # Evaluate simple replication patterns
        if self.value_expr == "1'b0":
            result = f"{count_val}'b0"
            self.length = count_val
        elif self.value_expr == "1'b1":
            result = f"{count_val}'b1"
            self.length = count_val
        else:
            # Complex value - evaluate it
            from .factory import ExprFactory
            value_obj = ExprFactory.create(self.value_expr, self.context, self.simulator)
            value_result = value_obj.evaluate()
            
            # If value has length, total length is count * value_length
            if hasattr(value_obj, 'length') and value_obj.length:
                self.length = count_val * value_obj.length
            else:
                self.length = count_val  # Assume 1-bit value
            
            result = f"{{{count_val}{{{value_result}}}}}"
        
        # Enforce length tracking
        if self.length is None:
            from src.util import debug_log
            debug_log(f"FATAL ERROR in ReplicationExpr.evaluate(): Cannot determine length", "EVAL_REPLIC", level=0)
            debug_log(f"  Expression: '{self.expr_string}'", "EVAL_REPLIC", level=0)
            debug_log(f"  Count expression: '{self.count_expr}'", "EVAL_REPLIC", level=0)
            debug_log(f"  Count value: {count_val}", "EVAL_REPLIC", level=0)
            debug_log(f"  Value expression: '{self.value_expr}'", "EVAL_REPLIC", level=0)
            debug_log(f"  Cannot determine replication count or value length", "EVAL_REPLIC", level=0)
            print(f"[FATAL] ReplicationExpr cannot determine length: {self.expr_string}")
            print(f"[FATAL] Count: {count_val}, Value: {self.value_expr}")
            self.length = 0
        
        length_str = f" (length={self.length})" if self.length else ""
        from src.util import debug_log
        debug_log(f"ReplicationExpr: '{self.expr_string}' → '{result}'{length_str}", "EVAL_REPLIC", level=3)
        return result
