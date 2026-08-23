"""
Forward map: builds the component list from symbolic evaluation of a target variable.

The forward map is the source of truth — it records how each bit range of the
target variable (e.g., instr_simd) is computed from source expressions.
"""


class ForwardMap:
    """Builds and stores the forward map (components list) from symbolic evaluation."""
    
    def __init__(self, global_context, simulator, context_name, variable_name, context_type='module'):
        """
        Args:
            global_context: GlobalContext with parsed SV compilation
            simulator: SymbolicSimulator (may be None)
            context_name: Function or module name containing the variable
            variable_name: Target variable name (e.g., 'instr_simd')
            context_type: 'module' or 'function'
        """
        self.global_context = global_context
        self.simulator = simulator
        self.context_name = context_name
        self.variable_name = variable_name
        self.context_type = context_type
        self.struct_expr = None
        self.components = []
        
        self._components_analyze()
    
    def _components_analyze(self):
        """Analyze variable structure — parse StructureExpr and extract components."""
        if self.context_type == 'function':
            context = self.global_context.functions.get(self.context_name)
        else:
            context = self.global_context.modules.get(self.context_name)
        
        if not context:
            return
        
        var_value = context.requireVarmap(self.variable_name, branch_condition=None)
        if not var_value:
            print(f"Variable '{self.variable_name}' not found or has no value in varmap")
            return
        
        from src.expr.structure import StructureExpr
        self.struct_expr = StructureExpr(var_value, context, self.simulator)
        self.struct_expr.evaluate()
        self.components = self.struct_expr.get_components_list()
