"""
Base expression class
"""

from abc import ABC, abstractmethod


class Expr(ABC):
    """Base expression class"""
    
    def __init__(self, expr_string, context, simulator):
        self.expr_string = expr_string.strip()
        self.context = context
        self.simulator = simulator
        self.length = None  # Bit width of this expression (set during evaluation)
    
    def _validate_length(self, result_value, expr_type_name=None):
        """Common length validation function called before returning from evaluate()
        
        Args:
            result_value: The expression result value
            expr_type_name: Optional expression type name for better error messages
            
        Returns:
            The validated result value
        """
        from src.util import debug_log, STRICT_TYPE_CHECKING
        
        if expr_type_name is None:
            expr_type_name = type(self).__name__
        
        if self.length is None:
            if STRICT_TYPE_CHECKING:
                debug_log(f"FATAL ERROR in {expr_type_name}: Cannot determine length", "LENGTH_CHECK", level=0)
                debug_log(f"  Expression: '{self.expr_string}'", "LENGTH_CHECK", level=0)
                debug_log(f"  Result: '{result_value}'", "LENGTH_CHECK", level=0)
                debug_log(f"  Context: '{self.context.name}'", "LENGTH_CHECK", level=0)
                
                # Add specific debugging for variables
                if expr_type_name == "VariableExpr":
                    debug_log(f"  Variable in context.variables: {self.expr_string in self.context.variables}", "LENGTH_CHECK", level=0)
                    debug_log(f"  Varmap entry exists: {self.expr_string in self.context.varmap}", "LENGTH_CHECK", level=0)
                    if self.expr_string in self.context.variables:
                        var_obj = self.context.variables[self.expr_string]
                        debug_log(f"  Variable object length: {getattr(var_obj, 'length', 'N/A')}", "LENGTH_CHECK", level=0)
                        debug_log(f"  Variable data_type: {getattr(var_obj, 'data_type', 'N/A')}", "LENGTH_CHECK", level=0)
                
                print(f"[ERROR] {expr_type_name} cannot determine length: {self.expr_string}")
                print(f"[ERROR] Result: {result_value}")
                self.length = 0
            else:
                # Non-strict mode: use default length and continue
                debug_log(f"WARNING in {expr_type_name}: Cannot determine length in non-strict mode", "LENGTH_CHECK", level=2)
                debug_log(f"  Expression: '{self.expr_string}', using default length 32", "LENGTH_CHECK", level=3)
                self.length = 0  # Default length for unknown expressions
        
        return result_value
    
    @abstractmethod
    def evaluate(self, target_length=None):
        """Evaluate this expression and return result string
        
        Args:
            target_length: Optional target bit width for casting result
        """
        pass
