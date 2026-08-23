"""
ContextParser — extracts variables and operations from a pyslang AST.

Split out from base_context.py so that Context stays focused on
varmap storage / lookup while all AST-walking logic lives here.
"""

import re
import pyslang
from .variable import Variable
from .assignment import Assignment


class ContextParser:
    """Parses a pyslang AST symbol into variables and operations."""

    def __init__(self, context):
        """
        Args:
            context: The Context (or subclass) whose .variables and .operations
                     will be populated.
        """
        self.ctx = context

    # ==================== PUBLIC ====================

    def parse_variables(self):
        """Parse variable declarations from the symbol."""
        symbol = self.ctx.symbol
        if symbol is None or not hasattr(symbol, 'kind'):
            # Fallback: try parameter-only parsing
            if symbol and hasattr(symbol, 'visit'):
                self._parse_parameters_only()
            return

        kind = str(symbol.kind)
        if kind == 'SyntaxKind.ModuleDeclaration':
            self._parse_module_variables()
        elif kind == 'SyntaxKind.FunctionDeclaration':
            self._parse_function_variables()
        elif hasattr(symbol, 'visit'):
            self._parse_parameters_only()

    def parse_operations(self):
        """Parse operations (assignments, expressions) from the context."""
        symbol = self.ctx.symbol
        if not (symbol and hasattr(symbol, 'visit')):
            return

        # Initialize parsing state
        self.ctx.current_block_id = None
        self.ctx.current_block_type = None
        self.ctx.current_branch_id = None
        self.ctx.current_branch_condition = None
        self.ctx.operation_order = 0
        self.ctx.block_counter = 0
        self.ctx.branch_counter = 0

        # For functions, set a default function block
        if (hasattr(self.ctx, 'name') and symbol and hasattr(symbol, 'kind')
                and str(symbol.kind) == 'SyntaxKind.FunctionDeclaration'):
            self.ctx.current_block_id = f"func_{self.ctx.name}"
            self.ctx.current_block_type = "function"

        def visitor(node):
            if node.kind == pyslang.SyntaxKind.AlwaysBlock:
                self._enter_block(node)
            elif node.kind == pyslang.SyntaxKind.ConditionalStatement:
                self._parse_conditional(node)
            elif node.kind == pyslang.SyntaxKind.AssignmentExpression:
                self._parse_assignment(node)
            elif node.kind == pyslang.SyntaxKind.ContinuousAssign:
                self._parse_continuous_assign(node)
            elif node.kind == pyslang.SyntaxKind.ReturnStatement:
                self._parse_return_statement(node)

        symbol.visit(visitor)

    # ==================== VARIABLE PARSING ====================

    def _parse_module_variables(self):
        """Parse variables from a module declaration."""
        def visitor(node):
            if node.kind == pyslang.SyntaxKind.ImplicitAnsiPort:
                if hasattr(node, 'declarator') and hasattr(node.declarator, 'name'):
                    self._add_variable(
                        str(node.declarator.name.value).strip(),
                        node.declarator, "port", None, node)
            elif node.kind == pyslang.SyntaxKind.PortDeclaration:
                for declarator in node.declarators:
                    self._add_variable(
                        str(declarator.name.value).strip(),
                        declarator, "port", None, node)
            elif node.kind == pyslang.SyntaxKind.DataDeclaration:
                for declarator in node.declarators:
                    self._add_variable(
                        str(declarator.name.value).strip(),
                        declarator, "variable", None, node)
            elif node.kind == pyslang.SyntaxKind.ParameterDeclaration:
                for declarator in node.declarators:
                    param_value = None
                    if hasattr(declarator, 'initializer') and declarator.initializer:
                        param_value = str(declarator.initializer.expr).strip()
                    self._add_variable(
                        str(declarator.name.value).strip(),
                        declarator, "parameter", param_value, node)

        self.ctx.symbol.visit(visitor)

    def _parse_function_variables(self):
        """Parse variables from a function declaration."""
        def visitor(node):
            if node.kind == pyslang.SyntaxKind.PortDeclaration:
                # Non-ANSI style: `function ...; input [31:0] isa; ... endfunction`
                for declarator in node.declarators:
                    if hasattr(declarator, 'name'):
                        self._add_variable(
                            str(declarator.name.value).strip(),
                            declarator, "function_param", None, node)

            elif node.kind == pyslang.SyntaxKind.FunctionPort:
                # ANSI style: `function ... (input logic [31:0] isa); ... endfunction`
                if hasattr(node, 'declarator') and hasattr(node.declarator, 'name'):
                    self._add_variable(
                        str(node.declarator.name.value).strip(),
                        node.declarator, "function_param", None, node)

            elif node.kind == pyslang.SyntaxKind.FunctionPrototype:
                if hasattr(node, 'returnType') and node.returnType:
                    return_type_str = str(node.returnType)
                    variable = Variable(self.ctx.name, node, "function_return",
                                        None, return_type_str, self.ctx.type_db)
                    self.ctx.variables[self.ctx.name] = variable

            elif node.kind == pyslang.SyntaxKind.DataDeclaration:
                for declarator in node.declarators:
                    if hasattr(declarator, 'name'):
                        name_val = declarator.name
                        var_name = str(name_val.value if hasattr(name_val, 'value') else name_val).strip()
                        self._add_variable(var_name, declarator, "local_variable", None, node)

        self.ctx.symbol.visit(visitor)

    def _parse_parameters_only(self):
        """Parse only parameter declarations (fallback for generic symbols)."""
        def visitor(node):
            if node.kind == pyslang.SyntaxKind.ParameterDeclaration:
                for declarator in node.declarators:
                    param_value = None
                    if hasattr(declarator, 'initializer') and declarator.initializer:
                        param_value = str(declarator.initializer.expr).strip()
                    self._add_variable(
                        str(declarator.name.value).strip(),
                        declarator, "parameter", param_value, node)

        self.ctx.symbol.visit(visitor)

    def _add_variable(self, name, declarator, var_type, mapping, type_node):
        """Create a Variable and store it in the context."""
        data_type = self._extract_data_type(type_node)
        variable = Variable(name, declarator, var_type, mapping, data_type, self.ctx.type_db)
        self.ctx.variables[name] = variable

    # ==================== OPERATION PARSING ====================

    def _parse_conditional(self, node):
        """Handle an if/else conditional statement."""
        self.ctx.branch_counter += 1
        node_str = str(node)
        condition_match = re.search(r'if\s*\(([^)]+)\)', node_str)
        if condition_match:
            self.ctx.current_branch_condition = condition_match.group(1).strip()
            self.ctx.current_branch_id = f"if_{self.ctx.branch_counter}"
        else:
            self.ctx.current_branch_condition = "unknown"
            self.ctx.current_branch_id = f"branch_{self.ctx.branch_counter}"

    def _parse_assignment(self, node):
        """Parse a single assignment expression."""
        try:
            node_str = self._strip_comments(str(node))
            if '=' not in node_str:
                return

            if ' = ' in node_str:
                parts = node_str.split(' = ', 1)
                if len(parts) == 2:
                    dest_str = parts[0].strip()
                    content_str = parts[1].strip().rstrip(';')
                    content_parts, func_name, func_args = self._extract_operands(content_str)
                    dest_info = self.parse_destination(dest_str)

                    assignment = Assignment(
                        'blocking', content_parts, dest_str, True,
                        self.ctx.current_block_id, self.ctx.operation_order,
                        getattr(self.ctx, 'current_branch_id', None),
                        getattr(self.ctx, 'current_branch_condition', None),
                        func_name, func_args,
                        dest_info.get('variable'), dest_info.get('fieldname'),
                        dest_info.get('low_bit'), dest_info.get('high_bit'))
                    self.ctx.operations.append(assignment)
                    self.ctx.operation_order += 1
        except Exception:
            pass

    def _parse_continuous_assign(self, node):
        """Parse continuous assign statements."""
        try:
            node_str = str(node)
            if 'assign' in node_str:
                parts = node_str.split('assign')[1].split('=', 1)
                if len(parts) == 2:
                    dest_str = parts[0].strip()
                    content_parts, func_name, func_args = self._extract_operands(parts[1].strip().rstrip(';'))
                    dest_info = self.parse_destination(dest_str)

                    assignment = Assignment(
                        'assign', content_parts, dest_str, True,
                        'continuous', 0, None, None,
                        func_name, func_args,
                        dest_info.get('variable'), dest_info.get('fieldname'),
                        dest_info.get('low_bit'), dest_info.get('high_bit'))
                    self.ctx.operations.append(assignment)
        except Exception:
            pass

    def _parse_return_statement(self, node):
        """Parse return statements in functions."""
        try:
            node_str = self._strip_comments(str(node))
            if 'return' not in node_str:
                return

            return_match = re.search(r'return\s+([^;]+);?', node_str)
            if return_match:
                content_str = return_match.group(1).strip()
                content_parts, func_name, func_args = self._extract_operands(content_str)
                dest_str = self.ctx.name
                dest_info = self.parse_destination(dest_str)

                assignment = Assignment(
                    'return', content_parts, dest_str, True,
                    self.ctx.current_block_id, self.ctx.operation_order,
                    getattr(self.ctx, 'current_branch_id', None),
                    getattr(self.ctx, 'current_branch_condition', None),
                    func_name, func_args,
                    dest_info.get('variable'), dest_info.get('fieldname'),
                    dest_info.get('low_bit'), dest_info.get('high_bit'))
                self.ctx.operations.append(assignment)
                self.ctx.operation_order += 1
        except Exception:
            pass

    def _enter_block(self, node):
        """Mark entry into a block and determine block type."""
        node_str = str(node)

        if 'always_comb' in node_str:
            self.ctx.current_block_type = 'always_comb'
        elif 'always_ff' in node_str:
            self.ctx.current_block_type = 'always_ff'
        elif 'always' in node_str:
            self.ctx.current_block_type = 'always'
        else:
            self.ctx.current_block_type = 'unknown'

        label_match = re.search(r'(\w+)\s*:\s*always', node_str)
        if label_match:
            self.ctx.current_block_id = f"{label_match.group(1)}_{self.ctx.current_block_type}"
        else:
            self.ctx.block_counter += 1
            self.ctx.current_block_id = f"block_{self.ctx.block_counter}_{self.ctx.current_block_type}"

        self.ctx.operation_order = 0

    # ==================== UTILITY HELPERS ====================

    @staticmethod
    def parse_destination(dest_expr):
        """Parse destination (LHS) expression to extract structured information."""
        dest_expr = dest_expr.strip()

        # Struct field access (e.g., meta.imm_off12)
        if '.' in dest_expr and '[' not in dest_expr:
            parts = dest_expr.split('.')
            return {'variable': parts[0], 'fieldname': '.'.join(parts[1:])}

        # Bit slice (e.g., meta[114:109])
        m = re.match(r'(\w+)\[(\d+):(\d+)\]', dest_expr)
        if m:
            return {'variable': m.group(1), 'high_bit': int(m.group(2)), 'low_bit': int(m.group(3))}

        # Single bit (e.g., meta[5])
        m = re.match(r'(\w+)\[(\d+)\]', dest_expr)
        if m:
            idx = int(m.group(2))
            return {'variable': m.group(1), 'high_bit': idx, 'low_bit': idx}

        return {'variable': dest_expr}

    @staticmethod
    def _extract_data_type(node):
        """Extract SystemVerilog data type from a node."""
        try:
            node_str = str(node)

            if 'input' in node_str:
                m = re.search(r'input\s+([^\s]+(?:\s*\[[^\]]+\])?)', node_str)
                if m:
                    return m.group(1).strip()

            array_match = re.search(r'\[([^\]]+)\]', node_str)

            # Try custom type name first
            keywords = {'input', 'output', 'logic', 'bit', 'reg', 'wire', 'int'}
            base_type = None
            for word in node_str.split():
                if word in keywords:
                    continue
                cleaned = word.replace('[', '').replace(']', '').strip()
                if cleaned and (cleaned.endswith('_t') or cleaned.replace('_', '').isalnum()):
                    base_type = cleaned
                    break

            # Fall back to built-in types
            if not base_type:
                for builtin in ('logic', 'bit', 'reg', 'wire', 'int'):
                    if builtin in node_str:
                        base_type = builtin
                        break
                else:
                    base_type = 'unknown'

            return f"{base_type}[{array_match.group(1)}]" if array_match else base_type
        except Exception:
            return 'unknown'

    @staticmethod
    def _extract_operands(expr_str):
        """Extract operands and parse function call information."""
        expr_str = ContextParser._strip_comments(expr_str)

        func_match = re.match(r'(\w+)\s*\((.*)\)\s*$', expr_str)
        if func_match:
            func_name = func_match.group(1)
            args_str = func_match.group(2).strip()
            func_args = ContextParser._parse_function_args(args_str) if args_str else []
            return [expr_str], func_name, func_args

        return [expr_str], None, []

    @staticmethod
    def _parse_function_args(args_str):
        """Parse function arguments, handling nested brackets and parentheses."""
        args = []
        current_arg = ""
        bracket_depth = 0
        paren_depth = 0

        for char in args_str:
            if char == '[':
                bracket_depth += 1
            elif char == ']':
                bracket_depth -= 1
            elif char == '(':
                paren_depth += 1
            elif char == ')':
                paren_depth -= 1
            elif char == ',' and bracket_depth == 0 and paren_depth == 0:
                args.append(current_arg.strip())
                current_arg = ""
                continue
            current_arg += char

        if current_arg.strip():
            args.append(current_arg.strip())
        return args

    @staticmethod
    def _strip_comments(text):
        """Remove single-line and block comments from text."""
        text = re.sub(r'//.*$', '', text, flags=re.MULTILINE)
        text = re.sub(r'/\*.*?\*/', '', text, flags=re.DOTALL)
        return text.strip()
