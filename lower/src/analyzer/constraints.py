"""
Atomic constraint management for validation rules
"""


class AtomicConstraint:
    """Individual constraint representing a single validation rule"""
    
    # ==================== INITIALIZATION ====================
    
    def __init__(self, expression, constraint_type="unknown", metadata=None):
        self.expression = expression.strip()
        self.constraint_type = constraint_type
        self.metadata = metadata or {}
    
    def __str__(self):
        return self.expression
    
    def __eq__(self, other):
        return isinstance(other, AtomicConstraint) and self.expression == other.expression
    
    def __hash__(self):
        return hash(self.expression)


class AtomicConstraintSet:
    """Parses and manages collections of atomic constraints from validity functions"""
    
    # ==================== INITIALIZATION ====================
    
    def __init__(self, global_context, function_name):
        self.global_context = global_context
        self.function_name = function_name
        self.constraints = set()         # Set of AtomicConstraint objects (auto-dedup)
        self.categories = {}             # constraint_type → set of constraints
        self.original_expression = ""    # Store original for reference
        self._parse_function_constraints()
    
    # ==================== PUBLIC I/O FUNCTIONS ====================
    
    def add_constraint(self, atomic_constraint):
        """Add an atomic constraint and update category index"""
        self.constraints.add(atomic_constraint)
        category = atomic_constraint.constraint_type
        if category not in self.categories:
            self.categories[category] = set()
        self.categories[category].add(atomic_constraint)
    
    def get_constraints_by_category(self, category):
        """Get all constraints of a specific type"""
        return self.categories.get(category, set())
    
    def print_analysis(self):
        """Print analysis of atomic constraints"""
        print(f"\n=== Atomic Constraint Analysis ===")
        print(f"Total atomic constraints: {len(self.constraints)}")
        print(f"Constraint categories: {len(self.categories)}")
        
        for category, constraints in self.categories.items():
            print(f"  {category}: {len(constraints)} constraints")
        
        print(f"Original expression length: {len(self.original_expression)} characters")
        
        print(f"\n=== All Atomic Constraints (sorted by type, then length) ===")
        sorted_constraints = sorted(self.constraints, key=lambda c: (c.constraint_type, len(c.expression)))
        for i, constraint in enumerate(sorted_constraints, 1):
            print(f"{i:2}. [{constraint.constraint_type}] {constraint.expression}")
    
    # ==================== FILE OUTPUT FUNCTIONS ====================
    
    def write_constraints_to_file(self, filepath):
        """Write all atomic constraints to a file, sorted by type then length"""
        with open(filepath, 'w') as f:
            f.write(f"=== ISA Atomic Constraints ===\n")
            f.write(f"Total: {len(self.constraints)}\n")
            f.write(f"Categories: {len(self.categories)}\n")
            for category, constraints in self.categories.items():
                f.write(f"  {category}: {len(constraints)}\n")
            f.write(f"\n")
            
            sorted_constraints = sorted(self.constraints, key=lambda c: (c.constraint_type, len(c.expression)))
            for i, constraint in enumerate(sorted_constraints, 1):
                f.write(f"{i:2}. [{constraint.constraint_type}] {constraint.expression}\n")
    
    # ==================== INTERNAL HELPER FUNCTIONS ====================
    
    def _parse_function_constraints(self):
        """Parse constraints from the specified function's largest expression"""
        if not hasattr(self.global_context, 'functions') or self.function_name not in self.global_context.functions:
            print(f"[ERROR] Function '{self.function_name}' not found")
            return
        
        func_context = self.global_context.functions[self.function_name]
        
        # Find the largest expression in the function (likely the main constraint)
        best_expr = ""
        best_var = ""
        for var_name, mappings in func_context.varmap.items():
            if mappings:
                expr = mappings[0]['expr']
                if len(expr) > len(best_expr):
                    best_expr = expr
                    best_var = var_name
        
        if best_expr and best_expr != best_var:
            self._parse_validity_expression(best_expr)
        else:
            print(f"[WARNING] No meaningful constraint expression found in function '{self.function_name}'")
    
    def _parse_validity_expression(self, expression):
        """Split a large boolean expression into atomic constraints on top-level &&"""
        self.original_expression = expression
        
        atomic_expressions = self._split_on_top_level_and(expression)
        
        for expr in atomic_expressions:
            if expr.strip():
                constraint_type = self._categorize(expr)
                self.add_constraint(AtomicConstraint(expr, constraint_type))
    
    @staticmethod
    def _split_on_top_level_and(expression):
        """Split expression on && operators at depth 0 (outside parentheses/brackets).
        
        Only strips outer wrapping parentheses if they truly enclose the entire
        expression (the opening paren matches the closing paren at the very end).
        """
        if not expression:
            return []
        
        expr = expression.strip()
        
        # Remove outer wrapping parentheses ONLY if they match end-to-end
        while expr.startswith('(') and expr.endswith(')'):
            # Check if the first '(' matches the last ')'
            depth = 0
            matches_end = True
            for i, char in enumerate(expr):
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                    if depth == 0 and i < len(expr) - 1:
                        # First '(' closed before the end — not wrapping
                        matches_end = False
                        break
            if matches_end and depth == 0:
                expr = expr[1:-1].strip()
            else:
                break
        
        parts = []
        current = ""
        depths = {'(': 0, '[': 0, '{': 0}
        closers = {')': '(', ']': '[', '}': '{'}
        
        i = 0
        while i < len(expr):
            char = expr[i]
            if char in depths:
                depths[char] += 1
            elif char in closers:
                depths[closers[char]] -= 1
            
            if all(d == 0 for d in depths.values()) and expr[i:i+2] == '&&':
                parts.append(current.strip())
                current = ""
                i += 2
                continue
            
            current += char
            i += 1
        
        if current.strip():
            parts.append(current.strip())
        
        return parts
    
    @staticmethod
    def _categorize(expression):
        """Categorize a constraint by its content keywords"""
        expr = expression.lower()
        
        if '.op0' in expr or '.op1' in expr:
            return "alu_operation"
        elif 'dtype' in expr:
            return "data_type"
        elif 'mem_pattern' in expr:
            return "memory_pattern"
        elif 'events' in expr or 'update_mode' in expr or 'wait_mode' in expr:
            return "event_semaphore"
        elif 'accumulator_cmd' in expr:
            return "accumulator"
        elif 'num_active_channels' in expr:
            return "channel_config"
        elif 'reverse_operands' in expr:
            return "operand_order"
        elif 'reserved' in expr:
            return "reserved_field"
        else:
            return "unknown"