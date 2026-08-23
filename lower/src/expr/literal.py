"""
Literal expression type
"""

from .base import Expr


class LiteralExpr(Expr):
    """Literal values"""
    
    def __init__(self, expr_string, context, simulator):
        super().__init__(expr_string, context, simulator)
        from src.util import debug_log
        debug_log(f"LiteralExpr: '{self.expr_string}'", "EXPR_INIT", level=3)
    
    def toString(self):
        return f"LiteralExpr('{self.expr_string}')"
    
    def evaluate(self, target_length=None):
        """Evaluate literal and set length"""
        import re
        from src.util import debug_log
        
        # Try to determine literal length from format: width'base_value
        literal_match = re.match(r"(\d+)'[bdhox]", self.expr_string.strip())
        if literal_match:
            self.length = int(literal_match.group(1))
        
        # Enforce length tracking
        if self.length is None:
            debug_log(f"FATAL ERROR in LiteralExpr.evaluate(): Cannot determine length", "EVAL_LITERAL", level=0)
            debug_log(f"  Literal: '{self.expr_string}'", "EVAL_LITERAL", level=0)
            debug_log(f"  Expected format: width'base_value (e.g., 8'h0F)", "EVAL_LITERAL", level=0)
            debug_log(f"  Literal does not match SystemVerilog literal format", "EVAL_LITERAL", level=0)
            print(f"[FATAL] LiteralExpr has invalid format: {self.expr_string}")
            print(f"[FATAL] Expected format: width'base_value (e.g., 8'h0F, 32'd123)")
            self.length = 0
        
        length_str = f" (length={self.length})" if self.length else ""
        debug_log(f"LiteralExpr: '{self.expr_string}' → '{self.expr_string}'{length_str}", "EVAL_LITERAL", level=3)
        return self.expr_string
