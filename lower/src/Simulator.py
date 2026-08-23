from src.expr import ExprFactory


class SymbolicSimulator:
    def __init__(self, context, global_context=None):
        self.context = context
        self.global_context = global_context
        self.current_context = None

    def evaluateContext(self, context):
        """Evaluate expressions in the context"""
        self.current_context = context

        # Initialize varmap with initial variable mappings
        if hasattr(context, 'variables'):
            for var_name, variable in context.variables.items():
                if variable.mapping:
                    context.varmap[var_name] = [{
                        'expr': variable.mapping,
                        'branch_id': None,
                        'branch_condition': None,
                        'is_final': False,
                        'length': variable.length
                    }]
                elif variable.type in ['function_param', 'port']:
                    context.varmap[var_name] = [{
                        'expr': var_name,
                        'branch_id': None,
                        'branch_condition': None,
                        'is_final': True,
                        'length': variable.length
                    }]
                # For function contexts, also initialize function return variable
                elif type(context).__name__ == 'FunctionContext' and variable.type == 'function_return':
                    context.varmap[var_name] = [{
                        'expr': var_name,
                        'branch_id': None,
                        'branch_condition': None,
                        'is_final': False,  # Return value will be set by return statement
                        'length': variable.length
                    }]
            
            # For function contexts, ensure all input/output variables are in varmap
            if type(context).__name__ == 'FunctionContext':
                self._ensure_function_io_variables(context)
        
        # Evaluate sub-contexts for GlobalContext
        if type(context).__name__ == 'GlobalContext':
            if hasattr(context, 'functions'):
                for func_context in context.functions.values():
                    self.evaluateContext(func_context)
            if hasattr(context, 'modules'):
                for module_context in context.modules.values():
                    self.evaluateContext(module_context)
        
        # Evaluate operations in this context
        if hasattr(context, 'operations'):
            for assignment in context.operations:
                if assignment.content and assignment.destination:
                    self._evaluateAssignment(assignment, context)
        
        # Analyze and evaluate IO variables
        self._analyze_io_variables(context)
        
        return context.varmap
 
    def write_evaluation_to_file(self, context, filepath):
        """Write the full symbolic evaluation result (varmap) to a file.
        
        Args:
            context: The evaluated context (FunctionContext or ModuleContext)
            filepath: Output file path
        """
        with open(filepath, 'w') as f:
            f.write(f"=== Symbolic Evaluation: {context.name} ===\n\n")
            
            # IO variables
            io_vars = [var for var in context.variables.values()
                       if var.type in ['function_param', 'function_return', 'port']]
            if io_vars:
                f.write(f"--- IO Signals ---\n")
                for var in io_vars:
                    dtype = getattr(var, 'data_type', '') or ''
                    io_type = ("input" if var.type == 'function_param'
                               else ("output" if var.type == 'function_return' else var.type))
                    length_info = f" [{var.length} bits]" if hasattr(var, 'length') and var.length else ""
                    f.write(f"  {var.name} ({io_type}) : {dtype}{length_info}\n")
                f.write(f"\n")
            
            # All varmap entries sorted by key
            f.write(f"--- Varmap ({len(context.varmap)} entries) ---\n")
            for var_name in sorted(context.varmap.keys()):
                mappings = context.varmap[var_name]
                if not mappings:
                    continue
                
                # Get expected length from variable definition
                length_info = ""
                base_var = var_name.split('[')[0]
                if base_var in context.variables:
                    var_obj = context.variables[base_var]
                    if hasattr(var_obj, 'length') and var_obj.length:
                        length_info = f" [{var_obj.length} bits]"
                
                f.write(f"\n{var_name}{length_info}:\n")
                for mapping in mappings:
                    expr = mapping.get('expr', '?')
                    branch = mapping.get('branch_condition')
                    is_final = mapping.get('is_final', False)
                    branch_info = f" (branch: {branch})" if branch else ""
                    final_info = " [final]" if is_final else ""
                    f.write(f"  = {expr}{branch_info}{final_info}\n")
   
    def _evaluateAssignment(self, assignment, context):
        """Evaluate assignment content and update variable mappings"""
        content_string = assignment.content[0] if len(assignment.content) == 1 else ' '.join(assignment.content)
        
        # Get destination length for casting
        var_length = None
        if assignment.dest_low_bit is not None and assignment.dest_high_bit is not None:
            # For bit slice assignments, use the slice length
            var_length = assignment.dest_high_bit - assignment.dest_low_bit + 1
        elif assignment.dest_fieldname:
            # For field assignments, get the field's length from type database
            if assignment.dest_variable in context.variables:
                var_obj = context.variables[assignment.dest_variable]
                if var_obj.data_type and context.type_db:
                    type_struct = context.type_db.get_type(var_obj.data_type)
                    if type_struct:
                        bit_range = type_struct.get_bits_by_struct_field(assignment.dest_fieldname)
                        if bit_range:
                            high_bit, low_bit = bit_range
                            var_length = high_bit - low_bit + 1
        elif assignment.dest_variable in context.variables:
            # For full variable assignments, use the variable length
            var_obj = context.variables[assignment.dest_variable]
            if hasattr(var_obj, 'length') and var_obj.length:
                if isinstance(var_obj.length, int):
                    var_length = var_obj.length
        else:
            print(f"[FATAL] Assignment destination '{assignment.dest_variable}' not found in context '{context.name}'")
            print(f"[FATAL] Available variables: {list(context.variables.keys())}")
            return None
        
        # Evaluate RHS content
        content_expr = ExprFactory.create(content_string, context, self)
        final_expr = content_expr.evaluate()
        
        # Check if expression length was set
        if not hasattr(content_expr, 'length') or content_expr.length is None:
            print(f"[FATAL] Expression has no length after evaluation")
            print(f"[FATAL] Expression: {content_expr.expr_string} -> {final_expr}")
            print(f"[FATAL] Expression type: {type(content_expr).__name__}")
            return None
        
        # Check if casting needed based on length comparison
        if var_length and hasattr(content_expr, 'length') and content_expr.length:
            if content_expr.length != var_length:
                is_structure = final_expr.strip().startswith('{') and final_expr.strip().endswith('}')
                if not is_structure:
                    if content_expr.length > var_length:
                        # Expression wider than target — truncate (take low bits)
                        cast_expr = f"{final_expr}[{var_length - 1}:0]"
                        from src.expr.operand import IndexOpExpr
                        resolved = IndexOpExpr.resolve_literal_slice(cast_expr)
                        final_expr = resolved if resolved else cast_expr
                    else:
                        # Expression narrower than target — zero-extend
                        pad_width = var_length - content_expr.length
                        final_expr = f"{{{pad_width}'b0,{final_expr}}}"
        
        # Evaluate branch condition if present
        evaluated_branch_condition = assignment.branch_condition
        if assignment.branch_condition:
            branch_expr = ExprFactory.create(assignment.branch_condition, context, self)
            evaluated_branch_condition = branch_expr.evaluate()

        # Store result in varmap
        context.setVarmap(
            variable=assignment.dest_variable,
            fieldname=assignment.dest_fieldname,
            low_bit=assignment.dest_low_bit,
            high_bit=assignment.dest_high_bit,
            value=final_expr,
            branch_id=assignment.branch_id,
            branch_condition=evaluated_branch_condition
        )
           
        return assignment.content

    def _analyze_io_variables(self, context):
        """Categorize IO variables"""
        context_type = type(context).__name__
        if context_type not in ['FunctionContext', 'ModuleContext']:
            return
        
        inputs, outputs, internals = [], [], []
        
        for var_name, var in context.variables.items():
            if context_type == 'FunctionContext':
                if var.type == 'function_param':
                    inputs.append(var_name)
                elif var.type == 'function_return' or var_name == context.name:
                    outputs.append(var_name)
                else:
                    internals.append(var_name)
            else:  # ModuleContext
                if var.type == 'port':
                    inputs.append(var_name)
                else:
                    internals.append(var_name)
        
        context.io_variable_map = {
            'inputs': inputs,
            'outputs': outputs,
            'internals': internals
        }
    
    def _ensure_function_io_variables(self, context):
        """Ensure all function input/output variables are properly initialized in varmap"""
        if type(context).__name__ != 'FunctionContext':
            return
        
        for var_name, variable in context.variables.items():
            if variable.type == 'function_param' and var_name not in context.varmap:
                context.varmap[var_name] = [{
                    'expr': var_name,
                    'branch_id': None,
                    'branch_condition': None,
                    'is_final': True,  # Parameters are symbolic/final
                    'length': variable.length
                }]
            
            elif variable.type == 'function_return' and var_name not in context.varmap:
                context.varmap[var_name] = [{
                    'expr': var_name,
                    'branch_id': None,
                    'branch_condition': None,
                    'is_final': False,  # Return value will be set by assignments
                    'length': variable.length
                }]
