"""
ModuleContext for managing module execution contexts
"""

import pyslang
from .base_context import Context
from .function_context import FunctionContext


class ModuleContext(Context):
    def __init__(self, name, symbol=None, type_db=None, parent_context=None):
        super().__init__(name, symbol, type_db, parent_context)
        self.functions = {}  # name -> FunctionContext
    
    def parse_functions(self):
        if self.symbol:
            def visitor(node):
                if node.kind == pyslang.SyntaxKind.FunctionDeclaration:
                    func_name = str(node.prototype.name).strip()
                    func_ctx = FunctionContext(func_name, node, self.type_db, parent_context=self)
                    self.functions[func_name] = func_ctx
            
            self.symbol.visit(visitor)
        self._parse_variables()
        self._parse_operations()
    
    def debug_evaluation(self):
        """Debug module evaluation by showing all variables and operations"""
        print(f"\n=== Debug: {self.name} module evaluation ===")
        
        io_vars = [var for var in self.variables.values() if var.type == 'port']
        if io_vars:
            print(f"IO signals (ports):")
            for var in io_vars:
                data_type_info = f" : {var.data_type}" if hasattr(var, 'data_type') and var.data_type else ""
                print(f"  {var.name}{data_type_info}")
                
                if var.name in self.varmap and self.varmap[var.name]:
                    for mapping in self.varmap[var.name]:
                        branch_info = f" (branch: {mapping['branch_condition']})" if mapping.get('branch_condition') else ""
                        final_info = " [final]" if mapping.get('is_final') else ""
                        print(f"    = {mapping['expr']}{branch_info}{final_info}")
        
        if self.varmap:
            print(f"Variables in {self.name}:")
            for var_name, mappings in self.varmap.items():
                expected_length = None
                if var_name in self.variables:
                    var_obj = self.variables[var_name]
                    if hasattr(var_obj, 'length') and var_obj.length:
                        expected_length = var_obj.length
                
                length_header = f" [{expected_length} bits]" if expected_length else ""
                print(f"  {var_name}{length_header}:")
                
                for mapping in mappings:
                    branch_info = f" (branch: {mapping['branch_condition']})" if mapping.get('branch_condition') else ""
                    final_info = " [final]" if mapping.get('is_final') else ""
                    print(f"    = {mapping['expr']}{branch_info}{final_info}")
        else:
            print(f"No variables evaluated yet")
        
        print("=" * 50)