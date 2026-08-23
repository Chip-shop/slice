"""
FunctionContext for managing function execution contexts
"""

from .base_context import Context


class FunctionContext(Context):
    def __init__(self, name, symbol=None, type_db=None, parent_context=None):
        super().__init__(name, symbol, type_db, parent_context)
        self.source = str(symbol) if symbol else None
        self._parse_variables()
        self._parse_operations()
    
    def debug_evaluation(self):
        """Debug function evaluation by showing all variables and operations"""
        print(f"\n=== Debug: {self.name} function evaluation ===")
        
        io_vars = [var for var in self.variables.values() if var.type in ['function_param', 'function_return']]
        if io_vars:
            print(f"IO signals:")
            for var in io_vars:
                data_type_info = f" : {var.data_type}" if hasattr(var, 'data_type') and var.data_type else ""
                io_type = "input" if var.type == 'function_param' else "output"
                print(f"  {var.name} ({io_type}){data_type_info}")
                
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