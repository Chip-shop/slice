"""
GlobalContext for managing global compilation context
"""

import pyslang
from .base_context import Context
from .module_context import ModuleContext
from .function_context import FunctionContext
from .variable import Variable
from .type_database import TypeDatabase
from ..util import debug_log


class GlobalContext(Context):
    def __init__(self, compilation):
        super().__init__("global", None, TypeDatabase(compilation))
        self.compilation = compilation
        self.modules = {}
        self.functions = {}
        self.parse_global_content()
        debug_log(f"GlobalContext parsed variables: {list(self.variables.keys())}", "CTX_INIT", level=3)
    
    def debug_function_result(self, function_name, variable_name=None):
        """Debug function result by printing analysis information
        
        Args:
            function_name: Name of the function to examine
            variable_name: Specific variable to print, or None to print function return
        """
        if not hasattr(self, 'functions') or function_name not in self.functions:
            print(f"Function '{function_name}' not found in global context")
            if hasattr(self, 'functions'):
                print(f"Available functions: {list(self.functions.keys())}")
            return
        
        func_context = self.functions[function_name]
        
        if variable_name is None:
            # Print function return - try output variables first
            found_output = False
            
            # Only look for output variables or variables with same name as function
            for var_name in func_context.varmap:
                if var_name in func_context.varmap:
                    # Check if this variable has meaningful assignments (not just symbolic)
                    mappings = func_context.varmap[var_name]
                    if mappings and mappings[0].get('expr') != var_name:
                        # Check if it's the function name or an output parameter
                        base_var_name = var_name.split('[')[0]  # Remove bit slice
                        
                        is_function_named = (base_var_name == function_name)
                        is_output_param = False
                        
                        if base_var_name in func_context.variables:
                            var_obj = func_context.variables[base_var_name]
                            # Check if variable declaration contains "output"
                            if hasattr(var_obj, 'symbol') and var_obj.symbol:
                                var_decl = str(var_obj.symbol)
                                is_output_param = 'output' in var_decl.lower()
                        
                        # Only print if it's function-named or output parameter
                        if is_function_named or is_output_param:
                            mapping = mappings[0]
                            return_expr = mapping['expr']
                            return_length = mapping.get('length', 'unknown')
                            
                            print(f"\n=== Function Return: {function_name} (output variable: {var_name}) ===")
                            print(f"Return expression: {return_expr}")
                            print(f"Expression length: {len(return_expr)} characters")
                            print(f"Return width: {return_length} bits")
                            found_output = True
                            break
            
            if not found_output:
                # Fall back to function return expression
                if function_name in func_context.varmap:
                    return_mappings = func_context.varmap[function_name]
                    if return_mappings:
                        latest_mapping = return_mappings[-1]  # Get latest assignment
                        return_expr = latest_mapping['expr']
                        return_length = latest_mapping.get('length', 'unknown')
                        
                        print(f"\n=== Function Return: {function_name} ===")
                        print(f"Return expression: {return_expr}")
                        print(f"Expression length: {len(return_expr)} characters")
                        print(f"Return width: {return_length} bits")
                    else:
                        print(f"Function '{function_name}' has no return mappings")
                else:
                    print(f"Function '{function_name}' return value not found in varmap")
        else:
            # Print specific variable expression
            if variable_name in func_context.varmap:
                variable_mappings = func_context.varmap[variable_name]
                if variable_mappings:
                    print(f"\n=== Variable: {variable_name} in {function_name} ===")
                    for i, mapping in enumerate(variable_mappings):
                        branch_info = f" [branch: {mapping['branch_condition']}]" if mapping.get('branch_condition') else ""
                        final_info = " [final]" if mapping.get('is_final') else ""
                        print(f"  Mapping {i+1}: {mapping['expr']}{branch_info}{final_info}")
                        print(f"  Expression length: {len(mapping['expr'])} characters")
                else:
                    # Check for bit slice versions if base variable is empty
                    import re
                    bit_slice_vars = [var for var in func_context.varmap.keys() 
                                     if re.match(rf'^{re.escape(variable_name)}\[\d+:\d+\]$', var)]
                    
                    if bit_slice_vars:
                        print(f"\n=== Variable: {variable_name} (found bit slices) in {function_name} ===")
                        for var in bit_slice_vars:
                            mappings = func_context.varmap[var]
                            print(f"  {var}:")
                            for mapping in mappings:
                                expr = mapping['expr']
                                print(f"    = {expr}")
                                print(f"    Expression length: {len(expr)} characters")
                    else:
                        print(f"Variable '{variable_name}' has no mappings in function '{function_name}'")
            else:
                print(f"Variable '{variable_name}' not found in function '{function_name}' varmap")
                print(f"Available variables: {list(func_context.varmap.keys())}")
    
    def is_declared_identifier(self, identifier):
        """Check if an identifier is declared/resolvable in the global context.
        
        Used by VCF generator to detect constraints that reference internal
        variables which cannot be resolved to module ports.
        
        An identifier is "declared" if it's:
        - A known function/module parameter (instr_isa, pc, instr_simd, etc.)
        - A package enum/parameter constant (NEURON_ISA_TPB_*, etc.)
        - A global parameter or variable
        - A SystemVerilog keyword/literal component
        
        Anything else (e.g., src0_tensor_size, var_N) is undeclared.
        
        Args:
            identifier: A standalone identifier name (e.g., 'src0_tensor_size')
            
        Returns:
            True if the identifier is declared/known, False otherwise.
        """
        # 1. Check global parameters and variables
        if identifier in self.variables:
            return True
        
        # 2. Check function/module parameter names (all contexts)
        for func_ctx in self.functions.values():
            if identifier in func_ctx.variables:
                return True
        for mod_ctx in self.modules.values():
            if identifier in mod_ctx.variables:
                return True
            # Also check functions inside modules
            if hasattr(mod_ctx, 'functions'):
                for func_ctx in mod_ctx.functions.values():
                    if identifier in func_ctx.variables:
                        return True
        
        # 3. Check if it's a package enum/constant (starts with known prefixes)
        #    Package constants like NEURON_ISA_TPB_DTYPE_FP32 are ALL_CAPS with underscores
        if identifier.startswith('NEURON_ISA_') or identifier.startswith('TPB_'):
            return True
        
        # 4. Check if it's a SV literal component or keyword that regex might catch
        _SV_IDENTIFIERS = {
            # Literal width prefixes that regex may partially match
            'b0', 'b1', 'h0', 'h1', 'hA0', 'hC0', 'hf0', 'he0', 'hc0',
            # Common SV keywords/types that might appear in expressions
            'logic', 'input', 'output', 'wire', 'reg',
        }
        if identifier in _SV_IDENTIFIERS:
            return True
        
        # 5. Check type database for known type names
        if self.type_db and hasattr(self.type_db, 'types') and identifier in self.type_db.types:
            return True
        
        # If none of the above matched, it's undeclared
        return False
    
    def parse_global_content(self):
        # Parse global-level content like parameters, typedefs, enums and modules
        for syntax_tree in self.compilation.getSyntaxTrees():
            self._parse_syntax_tree(syntax_tree)
    
    def _parse_syntax_tree(self, syntax_tree):
        def visitor(node):
            if node.kind == pyslang.SyntaxKind.ParameterDeclaration:
                for declarator in node.declarators:
                    param_name = str(declarator.name.value).strip()
                    param_value = None
                    if hasattr(declarator, 'initializer') and declarator.initializer:
                        param_value = str(declarator.initializer.expr).strip()
                    variable = Variable(param_name, declarator, "parameter", param_value, None, self.type_db)
                    self.variables[param_name] = variable
            elif node.kind == pyslang.SyntaxKind.ModuleDeclaration:
                module_name = str(node.header.name.value).strip()
                module_ctx = ModuleContext(module_name, node, self.type_db, parent_context=self)
                module_ctx.parse_functions()
                self.modules[module_name] = module_ctx
            elif node.kind == pyslang.SyntaxKind.FunctionDeclaration:
                func_name = str(node.prototype.name).strip()
                func_ctx = FunctionContext(func_name, node, self.type_db, parent_context=self)
                self.functions[func_name] = func_ctx
        
        syntax_tree.root.visit(visitor)