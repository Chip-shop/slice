"""
Test suite for Bug-6: Ternary operator precedence — missing parentheses.

Bug-6: SystemVerilog ternary ?: has the LOWEST precedence among operators.
  cond ? A : B == cond2 ? C : D
  is parsed by SV as:
  cond ? A : (B == (cond2 ? C : D))
  instead of the intended:
  (cond ? A : B) == (cond2 ? C : D)

Fix: TernaryOpExpr output must be wrapped in parentheses when used as
an operand of any binary operator (==, !=, ||, &&, &, |, +, -, etc.)

Run: python3.11 -m pytest test/test_ternary_paren.py -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# =============================================================================
# Helper: detect unparenthesized ternary in binary context
# =============================================================================

def find_top_level_ternary(expr):
    """Find a top-level (depth-0) ternary ?: in an expression.
    
    Returns True if the expression contains a ? ... : pattern at depth 0,
    meaning it's not already wrapped in parentheses.
    """
    depths = {'(': 0, '[': 0, '{': 0}
    closers = {')': '(', ']': '[', '}': '{'}
    
    for i, char in enumerate(expr):
        if char in depths:
            depths[char] += 1
        elif char in closers:
            depths[closers[char]] -= 1
        elif all(d == 0 for d in depths.values()) and char == '?':
            # Found a top-level ? — this is a ternary
            return True
    return False


def has_unparenthesized_ternary_in_binary(expr):
    """Check if expression has a ternary ?: as an operand of a binary operator
    without being wrapped in parentheses.
    
    For example:
      "cond ? A : B == cond2 ? C : D"  → True (ternary not parenthesized around ==)
      "(cond ? A : B) == (cond2 ? C : D)"  → False (properly parenthesized)
      "cond ? A : B"  → False (standalone ternary is fine)
    
    Strategy: Split expression on top-level binary operators. If any operand
    contains a top-level ternary, it's unparenthesized.
    """
    binary_ops = ['==', '!=', '<=', '>=', '<<', '>>', '&&', '||', '<', '>', '+', '-', '*', '/', '%', '&', '|', '^']
    
    # Find all top-level binary operators
    depths = {'(': 0, '[': 0, '{': 0}
    closers = {')': '(', ']': '[', '}': '{'}
    
    # Collect positions of top-level binary operators
    op_positions = []
    i = 0
    while i < len(expr):
        char = expr[i]
        if char in depths:
            depths[char] += 1
        elif char in closers:
            depths[closers[char]] -= 1
        elif all(d == 0 for d in depths.values()):
            for op in binary_ops:
                if expr[i:i+len(op)] == op:
                    # Make sure we match the exact operator (e.g., not '=' in '==')
                    # Check it's not part of a longer operator
                    before_ok = (i == 0 or expr[i-1] not in '=!<>&|')
                    after_ok = (i + len(op) >= len(expr) or expr[i+len(op)] not in '=&|')
                    if before_ok and after_ok:
                        op_positions.append((i, op))
                        i += len(op)
                        continue
        i += 1
    
    if not op_positions:
        # No binary operator — standalone expression is fine
        return False
    
    # Extract operands between binary operators
    operands = []
    prev_end = 0
    for pos, op in op_positions:
        operands.append(expr[prev_end:pos].strip())
        prev_end = pos + len(op)
    operands.append(expr[prev_end:].strip())
    
    # Check each operand for top-level ternary
    for operand in operands:
        if operand and find_top_level_ternary(operand):
            return True
    
    return False


# =============================================================================
# Unit tests for the helper functions
# =============================================================================

class TestHelperFunctions:
    """Test the helper detection functions themselves."""
    
    def test_find_ternary_in_simple_expr(self):
        """Simple ternary is detected"""
        assert find_top_level_ternary("cond ? A : B") == True
    
    def test_no_ternary_in_simple_variable(self):
        """No ternary in a simple variable"""
        assert find_top_level_ternary("my_var") == False
    
    def test_no_ternary_when_parenthesized(self):
        """Ternary inside parentheses is NOT top-level"""
        assert find_top_level_ternary("(cond ? A : B)") == False
    
    def test_unparenthesized_ternary_before_eq(self):
        """cond ? A : B == X  →  ternary is operand of ==, needs parens"""
        expr = "cond ? A : B == X"
        assert has_unparenthesized_ternary_in_binary(expr) == True
    
    def test_parenthesized_ternary_before_eq(self):
        """(cond ? A : B) == X  →  properly parenthesized"""
        expr = "(cond ? A : B) == X"
        assert has_unparenthesized_ternary_in_binary(expr) == False
    
    def test_two_ternaries_around_eq(self):
        """cond1 ? A : B == cond2 ? C : D  →  both need parens"""
        expr = "cond ? A : B == cond2 ? C : D"
        assert has_unparenthesized_ternary_in_binary(expr) == True
    
    def test_two_parenthesized_ternaries_around_eq(self):
        """(cond1 ? A : B) == (cond2 ? C : D)  →  OK"""
        expr = "(cond ? A : B) == (cond2 ? C : D)"
        assert has_unparenthesized_ternary_in_binary(expr) == False
    
    def test_ternary_in_or_context(self):
        """cond ? A : B || X  →  ternary needs parens (?: lower than ||)"""
        expr = "cond ? A : B || X"
        assert has_unparenthesized_ternary_in_binary(expr) == True
    
    def test_ternary_in_and_context(self):
        """cond ? A : B && X  →  ternary needs parens (?: lower than &&)"""
        expr = "cond ? A : B && X"
        assert has_unparenthesized_ternary_in_binary(expr) == True
    
    def test_standalone_ternary_is_ok(self):
        """cond ? A : B  →  standalone ternary is fine, no binary op"""
        expr = "cond ? A : B"
        assert has_unparenthesized_ternary_in_binary(expr) == False


# =============================================================================
# Unit tests for TernaryOpExpr evaluate() parenthesization
# =============================================================================

class TestTernaryOpExprParenthesization:
    """Test that TernaryOpExpr.evaluate() wraps output in parentheses 
    when the result is a symbolic ternary (not resolved to a branch)."""
    
    def _make_ternary_expr(self, expr_string):
        """Helper: create and evaluate a TernaryOpExpr directly."""
        try:
            from src.expr.operand import TernaryOpExpr
        except ImportError:
            import pytest
            pytest.skip("Required modules not available")
        
        # Create a minimal context/simulator for testing
        class MockContext:
            def __init__(self):
                self.name = "test_context"
                self.variables = {}
                self.varmap = {}
                self.assignments = []
                self.parent_context = None
                self.type_db = None
            
            def requireVarmap(self, variable_name=None, branch_condition=None):
                return None
        
        class MockSimulator:
            def __init__(self):
                self.global_context = None
                self.current_context = MockContext()
        
        ctx = MockContext()
        sim = MockSimulator()
        
        expr = TernaryOpExpr(expr_string, ctx, sim)
        return expr.evaluate()
    
    def test_symbolic_ternary_has_parentheses(self):
        """When ternary can't be resolved, output should be wrapped in parens."""
        # x is symbolic (can't be eval'd), so result should be (x ? a : b)
        result = self._make_ternary_expr("x ? a : b")
        # The result should be wrapped in parentheses
        assert result.startswith("(") and result.endswith(")"), \
            f"Symbolic ternary should be parenthesized: got '{result}'"
    
    def test_symbolic_ternary_preserves_content(self):
        """Parenthesized ternary should preserve the inner expression."""
        result = self._make_ternary_expr("x ? a : b")
        # Strip parens and check content
        inner = result.strip("()")
        assert "?" in inner and ":" in inner, \
            f"Ternary content should be preserved: got '{result}'"
    
    def test_resolved_ternary_no_extra_parens(self):
        """When condition resolves to true/false, no extra parens needed."""
        # 1'b1 is a known true value
        result = self._make_ternary_expr("1'b1 ? hello : world")
        assert result == "hello", \
            f"Resolved ternary should return branch value: got '{result}'"
    
    def test_resolved_false_ternary(self):
        """When condition resolves to false, return false branch."""
        result = self._make_ternary_expr("1'b0 ? hello : world")
        assert result == "world", \
            f"Resolved false ternary should return false branch: got '{result}'"


# =============================================================================
# Integration test: BinaryOpExpr with TernaryOpExpr operands
# =============================================================================

class TestBinaryWithTernaryOperands:
    """Test that when TernaryOpExpr is a child of BinaryOpExpr, 
    the final output has proper parenthesization."""
    
    def _evaluate_sv_function(self, sv_code, func_name, target_var):
        """Helper: compile SV, evaluate, return target variable's expression."""
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
        except ImportError:
            import pytest
            pytest.skip("pyslang not available")
        
        compilation = pyslang.Compilation()
        compilation.addSyntaxTree(pyslang.SyntaxTree.fromText(sv_code))
        gc = GlobalContext(compilation)
        sim = SymbolicSimulator(None, gc)
        sim.evaluateContext(gc)
        
        func = gc.functions.get(func_name)
        if not func or target_var not in func.varmap:
            return None
        
        mappings = func.varmap[target_var]
        if mappings:
            return mappings[0]['expr']
        return None
    
    def test_ternary_eq_ternary_parenthesized(self):
        """(cond1 ? A : B) == (cond2 ? C : D) — both ternaries need parens.
        
        SV code:
          a = sel ? x : y;
          b = sel ? w : z;
          result = (a == b);
        
        After symbolic eval, result should be:
          (sel ? x : y) == (sel ? w : z)
        NOT:
          sel ? x : y == sel ? w : z
        """
        sv = """
        function logic test_ternary_eq;
            input logic sel;
            input logic [7:0] x, y, w, z;
            logic [7:0] a;
            logic [7:0] b;
            logic result;
            a = sel ? x : y;
            b = sel ? w : z;
            result = (a == b);
            test_ternary_eq = result;
        endfunction
        """
        expr = self._evaluate_sv_function(sv, "test_ternary_eq", "result")
        if expr is None:
            import pytest
            pytest.skip("Could not evaluate")
        
        # The expression should NOT have unparenthesized ternary in binary context
        assert not has_unparenthesized_ternary_in_binary(expr), \
            f"Ternary not parenthesized in == context: {expr}"
    
    def test_ternary_or_ternary_parenthesized(self):
        """(cond1 ? A : B) || (cond2 ? C : D) — both ternaries need parens.
        
        ?: has lower precedence than || in SV.
        """
        sv = """
        function logic test_ternary_or;
            input logic sel1, sel2;
            input logic x, y, w, z;
            logic a;
            logic b;
            logic result;
            a = sel1 ? x : y;
            b = sel2 ? w : z;
            result = a || b;
            test_ternary_or = result;
        endfunction
        """
        expr = self._evaluate_sv_function(sv, "test_ternary_or", "result")
        if expr is None:
            import pytest
            pytest.skip("Could not evaluate")
        
        assert not has_unparenthesized_ternary_in_binary(expr), \
            f"Ternary not parenthesized in || context: {expr}"
    
    def test_ternary_and_value_parenthesized(self):
        """(cond ? A : B) && C — ternary on left of && needs parens."""
        sv = """
        function logic test_ternary_and;
            input logic sel, x, y, z;
            logic a;
            logic result;
            a = sel ? x : y;
            result = a && z;
            test_ternary_and = result;
        endfunction
        """
        expr = self._evaluate_sv_function(sv, "test_ternary_and", "result")
        if expr is None:
            import pytest
            pytest.skip("Could not evaluate")
        
        assert not has_unparenthesized_ternary_in_binary(expr), \
            f"Ternary not parenthesized in && context: {expr}"
    
    def test_ternary_bitwise_and_parenthesized(self):
        """(cond ? A : B) & mask — ternary before bitwise & needs parens."""
        sv = """
        function logic [7:0] test_ternary_bitand;
            input logic sel;
            input logic [7:0] x, y, mask;
            logic [7:0] a;
            logic [7:0] result;
            a = sel ? x : y;
            result = a & mask;
            test_ternary_bitand = result;
        endfunction
        """
        expr = self._evaluate_sv_function(sv, "test_ternary_bitand", "result")
        if expr is None:
            import pytest
            pytest.skip("Could not evaluate")
        
        assert not has_unparenthesized_ternary_in_binary(expr), \
            f"Ternary not parenthesized in & context: {expr}"


# =============================================================================
# Test the op2pe-like pattern (the actual Bug-6 trigger)
# =============================================================================

class TestOp2pePattern:
    """Test the specific pattern from op2pe that triggered Bug-6.
    
    The pattern: two ternary expressions compared with ==, then OR'd with more conditions.
    cond1 ? num_elem : src_size == cond2 ? num_elem : dst_size || ...
    
    Should be: (cond1 ? num_elem : src_size) == (cond2 ? num_elem : dst_size) || ...
    """
    
    def _evaluate_sv_function(self, sv_code, func_name, target_var):
        """Helper: compile SV, evaluate, return target variable's expression."""
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
        except ImportError:
            import pytest
            pytest.skip("pyslang not available")
        
        compilation = pyslang.Compilation()
        compilation.addSyntaxTree(pyslang.SyntaxTree.fromText(sv_code))
        gc = GlobalContext(compilation)
        sim = SymbolicSimulator(None, gc)
        sim.evaluateContext(gc)
        
        func = gc.functions.get(func_name)
        if not func or target_var not in func.varmap:
            return None
        
        mappings = func.varmap[target_var]
        if mappings:
            return mappings[0]['expr']
        return None
    
    def test_double_ternary_eq_or_pattern(self):
        """The op2pe-like pattern:
          src_val = is_double ? num_elem : src_size;
          dst_val = is_double ? num_elem : dst_size;
          match = (src_val == dst_val);
          result = match || fallback;
        
        Should produce: ((is_double ? num_elem : src_size) == (is_double ? num_elem : dst_size)) || fallback
        NOT: is_double ? num_elem : src_size == is_double ? num_elem : dst_size || fallback
        """
        sv = """
        function logic test_op2pe_pattern;
            input logic is_double, fallback;
            input logic [15:0] num_elem, src_size, dst_size;
            logic [15:0] src_val;
            logic [15:0] dst_val;
            logic match_val;
            logic result;
            src_val = is_double ? num_elem : src_size;
            dst_val = is_double ? num_elem : dst_size;
            match_val = (src_val == dst_val);
            result = match_val || fallback;
            test_op2pe_pattern = result;
        endfunction
        """
        expr = self._evaluate_sv_function(sv, "test_op2pe_pattern", "result")
        if expr is None:
            import pytest
            pytest.skip("Could not evaluate")
        
        # Must NOT have unparenthesized ternary
        assert not has_unparenthesized_ternary_in_binary(expr), \
            f"Bug-6 pattern: ternary not parenthesized: {expr}"
    
    def test_ternary_eq_simple_value(self):
        """Simpler case: (cond ? A : B) == C
        
          val = sel ? x : y;
          result = (val == z);
        
        Should produce: (sel ? x : y) == z
        NOT: sel ? x : y == z  (which SV parses as sel ? x : (y == z))
        """
        sv = """
        function logic test_ternary_eq_simple;
            input logic sel;
            input logic [7:0] x, y, z;
            logic [7:0] val;
            logic result;
            val = sel ? x : y;
            result = (val == z);
            test_ternary_eq_simple = result;
        endfunction
        """
        expr = self._evaluate_sv_function(sv, "test_ternary_eq_simple", "result")
        if expr is None:
            import pytest
            pytest.skip("Could not evaluate")
        
        assert not has_unparenthesized_ternary_in_binary(expr), \
            f"Ternary not parenthesized before ==: {expr}"


# =============================================================================
# Run tests
# =============================================================================

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
