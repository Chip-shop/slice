"""
Test suite for Symbolic Evaluator expression handling.

Tests that the evaluator correctly parenthesizes compound expressions
when substituting variables into larger boolean contexts.

Key bug: When variable A = (X || Y) is substituted into B = A && C,
the result should be (X || Y) && C, NOT X || Y && C.

Run: python3.11 -m pytest test/test_for_evaluator.py -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


# =============================================================================
# Helper: check balanced parentheses
# =============================================================================

def check_balanced(expr):
    """Check if parentheses/brackets/braces are balanced"""
    depths = {'(': 0, '[': 0, '{': 0}
    closers = {')': '(', ']': '[', '}': '{'}
    for char in expr:
        if char in depths:
            depths[char] += 1
        elif char in closers:
            depths[closers[char]] -= 1
            if depths[closers[char]] < 0:
                return False
    return all(d == 0 for d in depths.values())


def has_unprotected_or_in_and(expr):
    """Check if expression has an || at the same depth as && (unprotected OR).
    
    In a valid AND-split, || should only appear inside parentheses.
    If || appears at the same depth as &&, the OR wasn't parenthesized.
    """
    depth = 0
    has_top_and = False
    has_top_or = False
    i = 0
    while i < len(expr):
        char = expr[i]
        if char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
        elif depth == 0:
            if expr[i:i+2] == '&&':
                has_top_and = True
                i += 2
                continue
            elif expr[i:i+2] == '||':
                has_top_or = True
                i += 2
                continue
        i += 1
    return has_top_and and has_top_or


# =============================================================================
# Unit tests for VariableExpr parenthesization
# =============================================================================

class TestVariableExprParenthesization:
    """Test that VariableExpr adds parentheses around complex expressions"""
    
    def _evaluate_simple_function(self, sv_code, func_name, target_var):
        """Helper: compile SV, evaluate, return target variable's expression"""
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
    
    def test_or_in_and_is_parenthesized(self):
        """a = X || Y; result = a && Z  →  result should be (X || Y) && Z"""
        sv = """
        function logic test_or_paren;
            input logic x, y, z;
            logic a;
            logic result;
            assign a = x || y;
            assign result = a && z;
            test_or_paren = result;
        endfunction
        """
        expr = self._evaluate_simple_function(sv, "test_or_paren", "result")
        if expr is None:
            import pytest
            pytest.skip("Could not evaluate")
        
        # result should NOT have unprotected OR in AND context
        assert not has_unprotected_or_in_and(expr), \
            f"OR not parenthesized in AND context: {expr}"
    
    def test_simple_and_stays_flat(self):
        """a = X && Y; result = a && Z  →  result can be X && Y && Z (flat OK)"""
        sv = """
        function logic test_and_flat;
            input logic x, y, z;
            logic a;
            logic result;
            assign a = x && y;
            assign result = a && z;
            test_and_flat = result;
        endfunction
        """
        expr = self._evaluate_simple_function(sv, "test_and_flat", "result")
        if expr is None:
            import pytest
            pytest.skip("Could not evaluate")
        
        # AND of ANDs can stay flat — no issue
        assert check_balanced(expr), f"Unbalanced: {expr}"
    
    def test_nested_or_in_deep_and(self):
        """a = X || Y; b = a && W; result = b && Z  →  ((X || Y) && W) && Z"""
        sv = """
        function logic test_deep;
            input logic x, y, w, z;
            logic a;
            logic b;
            logic result;
            assign a = x || y;
            assign b = a && w;
            assign result = b && z;
            test_deep = result;
        endfunction
        """
        expr = self._evaluate_simple_function(sv, "test_deep", "result")
        if expr is None:
            import pytest
            pytest.skip("Could not evaluate")
        
        assert not has_unprotected_or_in_and(expr), \
            f"OR not parenthesized in AND context: {expr}"
        assert check_balanced(expr), f"Unbalanced: {expr}"


# =============================================================================
# Integration test with simplified validity pattern
# =============================================================================

class TestSimplifiedValidityEvaluator:
    """Test the evaluator output for the simplified validity function.
    
    The key check: the final expression for is_valid should have
    src_mem3d_valid and dst_mem3d_valid as properly parenthesized OR
    sub-expressions within the top-level AND.
    """
    
    def test_validity_or_branches_parenthesized(self):
        """is_valid = src_mem3d_valid && dst_mem3d_valid && ...
        where src_mem3d_valid = (direct || indirect)
        
        The || must be inside parentheses in the final is_valid expression.
        """
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
        except ImportError:
            import pytest
            pytest.skip("pyslang not available")
        
        LIB_FILES = ["lib/tpb_pkg.sv", "lib/tpb_isa_pkg.sv", "lib/isa2sv.sv"]
        filelist = LIB_FILES + ["benchmark/example/simplified_validity.sv"]
        
        compilation = pyslang.Compilation()
        for f in filelist:
            compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(f))
        gc = GlobalContext(compilation)
        sim = SymbolicSimulator(None, gc)
        sim.evaluateContext(gc)
        
        func = gc.functions.get("simplified_op83_validity")
        assert func is not None, "Function not found"
        
        # Get the is_valid expression (the largest expression, same as constraints.py does)
        best_expr = ""
        for var_name, mappings in func.varmap.items():
            if mappings:
                expr = mappings[0]['expr']
                if len(expr) > len(best_expr):
                    best_expr = expr
        
        assert len(best_expr) > 0, "No expression found"
        
        # The final expression should have balanced parentheses
        assert check_balanced(best_expr), \
            f"Final validity expression has unbalanced parens:\n{best_expr[:200]}..."
        
        # The final expression should NOT have unprotected || at the same level as &&
        assert not has_unprotected_or_in_and(best_expr), \
            f"Final expression has unprotected OR in AND context:\n{best_expr[:300]}..."
    
    def test_src_mem3d_valid_is_or(self):
        """src_mem3d_valid should be an OR of direct and indirect checks"""
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
        except ImportError:
            import pytest
            pytest.skip("pyslang not available")
        
        LIB_FILES = ["lib/tpb_pkg.sv", "lib/tpb_isa_pkg.sv", "lib/isa2sv.sv"]
        filelist = LIB_FILES + ["benchmark/example/simplified_validity.sv"]
        
        compilation = pyslang.Compilation()
        for f in filelist:
            compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(f))
        gc = GlobalContext(compilation)
        sim = SymbolicSimulator(None, gc)
        sim.evaluateContext(gc)
        
        func = gc.functions.get("simplified_op83_validity")
        assert func is not None
        
        # Check src_mem3d_valid varmap entry
        src_mem3d = func.varmap.get("src_mem3d_valid")
        assert src_mem3d is not None, "src_mem3d_valid not in varmap"
        assert len(src_mem3d) > 0
        
        expr = src_mem3d[0]['expr']
        assert "||" in expr, \
            f"src_mem3d_valid should contain || (OR of direct/indirect): {expr}"
        
        # Check it's balanced
        assert check_balanced(expr), \
            f"src_mem3d_valid has unbalanced parens: {expr}"


# =============================================================================
# Test that constraint extraction produces non-conflicting results
# after proper parenthesization
# =============================================================================

class TestConstraintExtractionAfterFix:
    """End-to-end: evaluator → constraints.py should produce non-conflicting constraints"""
    
    def test_no_conflicting_marker_constraints(self):
        """After fix, should NOT have both marker==0x20 and marker!=0x20 as separate constraints"""
        try:
            import pyslang
            from src.Context import GlobalContext
            from src.Simulator import SymbolicSimulator
            from src.analyzer.constraints import AtomicConstraintSet
        except ImportError:
            import pytest
            pytest.skip("pyslang not available")
        
        LIB_FILES = ["lib/tpb_pkg.sv", "lib/tpb_isa_pkg.sv", "lib/isa2sv.sv"]
        filelist = LIB_FILES + ["benchmark/example/simplified_validity.sv"]
        
        compilation = pyslang.Compilation()
        for f in filelist:
            compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(f))
        gc = GlobalContext(compilation)
        sim = SymbolicSimulator(None, gc)
        sim.evaluateContext(gc)
        
        cs = AtomicConstraintSet(gc, "simplified_op83_validity")
        
        # Check all constraints are balanced
        for c in cs.constraints:
            assert check_balanced(c.expression), \
                f"Unbalanced constraint: {c.expression}"
        
        # Check for conflicting unconditional marker constraints
        # Should NOT have separate:
        #   marker & 0xe0 == 0x20 (requires indirect)
        #   !(marker & 0xe0 == 0x20) (requires direct)
        marker_positive = set()  # marker values required
        marker_negative = set()  # marker values forbidden
        
        for c in cs.constraints:
            expr = c.expression
            # Only check simple unconditional constraints (no || at top level)
            if "||" in expr:
                continue  # This is a disjunction — OK
            if "marker" in expr and "e0" in expr:
                if "!(" in expr or expr.startswith("!"):
                    marker_negative.add(expr)
                else:
                    marker_positive.add(expr)
        
        # If both sets are non-empty for the same field, we have a conflict
        if marker_positive and marker_negative:
            assert False, (
                f"Conflicting unconditional marker constraints detected!\n"
                f"  Positive (requires): {marker_positive}\n"
                f"  Negative (forbids): {marker_negative}\n"
                f"  These should be in a single OR expression, not separate constraints."
            )


# =============================================================================
# Run tests
# =============================================================================

if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
