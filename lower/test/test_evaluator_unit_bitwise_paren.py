"""
Test suite for SV operator precedence in generated expressions.

Bug-1: SystemVerilog bitwise & has LOWER precedence than comparison operators.
  addr & 'h1fffffff < 32'h8000000  is parsed as  addr & ('h1fffffff < 32'h8000000)
  which always evaluates to 0, making constraints unsatisfiable.

Fix: The evaluator must output (addr & 'h1fffffff) < 32'h8000000 with explicit parens.

Run: python3.11 -m pytest test/test_evaluator_unit_bitwise_paren.py -v
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import re


def has_unparenthesized_bitwise_and_before_comparison(expr):
    """Check if expression has 'A & B op C' where op is a comparison (==, !=, <, >, <=, >=)
    and A & B is NOT wrapped in parentheses.
    
    In SystemVerilog, & has lower precedence than <, >, ==, etc.
    So 'x & mask == value' is parsed as 'x & (mask == value)', not '(x & mask) == value'.
    
    Returns list of problematic sub-expressions found.
    """
    problems = []
    comparison_ops = ['==', '!=', '<=', '>=', '<', '>']
    
    # Find all occurrences of & at top level (not inside parens)
    depth = 0
    i = 0
    while i < len(expr):
        char = expr[i]
        if char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
        elif depth == 0 and char == '&' and i + 1 < len(expr) and expr[i+1] != '&' and (i == 0 or expr[i-1] != '&'):
            # Found a bitwise & at current depth
            # Check if there's a comparison operator after it (before next & or end)
            rest = expr[i+1:]
            # Look for comparison op in the rest at same or lower depth
            d = 0
            for j, c in enumerate(rest):
                if c == '(':
                    d += 1
                elif c == ')':
                    d -= 1
                elif d == 0:
                    for op in comparison_ops:
                        if rest[j:j+len(op)] == op:
                            # Found comparison after & without parens
                            # Extract context for reporting
                            start = max(0, i - 40)
                            end = min(len(expr), i + j + len(op) + 20)
                            context = expr[start:end]
                            problems.append(f"...{context}...")
                            break
                    # Stop at next && or || (different operator context)
                    if rest[j:j+2] in ('&&', '||'):
                        break
        i += 1
    
    return problems


class TestBitwiseAndPrecedence:
    """Test that bitwise & is properly parenthesized before comparisons in generated output."""
    
    def test_simple_mask_comparison_needs_parens(self):
        """addr & 'h1fffffff < 32'h8000000 needs parens around &"""
        expr = "instr_isa.addr & 'h1fffffff < 32'h8000000"
        problems = has_unparenthesized_bitwise_and_before_comparison(expr)
        assert len(problems) > 0, \
            f"Should detect unparenthesized & before <: {expr}"
    
    def test_parenthesized_mask_is_ok(self):
        """(addr & 'h1fffffff) < 32'h8000000 is correct"""
        expr = "(instr_isa.addr & 'h1fffffff) < 32'h8000000"
        problems = has_unparenthesized_bitwise_and_before_comparison(expr)
        assert len(problems) == 0, \
            f"Should NOT flag parenthesized &: {problems}"
    
    def test_mask_equality_needs_parens(self):
        """marker & 32'he0 == 'h20 needs parens"""
        expr = "instr_isa.marker & 32'he0 == 'h20"
        problems = has_unparenthesized_bitwise_and_before_comparison(expr)
        assert len(problems) > 0, \
            f"Should detect unparenthesized & before ==: {expr}"
    
    def test_parenthesized_mask_equality_ok(self):
        """(marker & 32'he0) == 'h20 is correct"""
        expr = "(instr_isa.marker & 32'he0) == 'h20"
        problems = has_unparenthesized_bitwise_and_before_comparison(expr)
        assert len(problems) == 0, \
            f"Should NOT flag parenthesized &: {problems}"
    
    def test_logical_and_is_ok(self):
        """&& should not be flagged (it's logical AND, not bitwise)"""
        expr = "A && B == C"
        problems = has_unparenthesized_bitwise_and_before_comparison(expr)
        assert len(problems) == 0, \
            f"Should NOT flag &&: {problems}"
    
    def test_modulo_with_mask_needs_parens(self):
        """addr & 'h1fffffff % 32'h4 == 32'h0 — % also has higher precedence than &"""
        # In SV: & has lower precedence than %, so this is also wrong
        expr = "instr_isa.addr & 'h1fffffff % 32'h4 == 32'h0"
        problems = has_unparenthesized_bitwise_and_before_comparison(expr)
        assert len(problems) > 0, \
            f"Should detect unparenthesized & before ==: {expr}"


class TestConstraintOutputPrecedence:
    """Integration test: check that generated constraint expressions have correct precedence."""
    
    def _get_constraints_text(self):
        """Read the generated constraints file from any benchmark result."""
        import glob
        result_dir = os.path.join(os.path.dirname(__file__), '..', 'result')
        # Search in per-benchmark dirs: result/{pipeline_id}/isa_constraints.txt
        files = glob.glob(os.path.join(result_dir, '*', 'isa_constraints.txt'))
        if not files:
            # Fallback: old location result/isa_constraints.txt
            filepath = os.path.join(result_dir, 'isa_constraints.txt')
            if not os.path.exists(filepath):
                return None
            files = [filepath]
        # Concatenate all found constraint files
        texts = []
        for f in sorted(files):
            with open(f) as fh:
                texts.append(fh.read())
        return '\n'.join(texts) if texts else None
    
    def test_no_unparenthesized_bitwise_and_in_constraints(self):
        """All constraints should have (signal & mask) parenthesized before comparisons."""
        text = self._get_constraints_text()
        if text is None:
            import pytest
            pytest.skip("result/isa_constraints.txt not found — run main.py first")
        
        all_problems = []
        for line in text.split('\n'):
            # Skip header lines
            if line.startswith('=') or line.startswith('Total') or line.startswith('Categories') or not line.strip():
                continue
            # Extract expression part (after the category tag)
            match = re.match(r'\s*\d+\.\s*\[\w+\]\s*(.*)', line)
            if match:
                expr = match.group(1)
                problems = has_unparenthesized_bitwise_and_before_comparison(expr)
                if problems:
                    all_problems.append((line.strip()[:80], problems))
        
        if all_problems:
            msg = f"Found {len(all_problems)} constraints with unparenthesized bitwise &:\n"
            for line_preview, probs in all_problems[:5]:
                msg += f"  {line_preview}...\n"
                for p in probs[:2]:
                    msg += f"    Problem: {p}\n"
            assert False, msg


class TestGeneratedProofPrecedence:
    """Check generated proof SVA files for the same issue."""
    
    def _check_file(self, filepath):
        """Check an SVA file for unparenthesized bitwise AND before comparisons."""
        if not os.path.exists(filepath):
            return []
        problems = []
        with open(filepath) as f:
            for i, line in enumerate(f, 1):
                if 'assert property' in line or 'assume property' in line:
                    probs = has_unparenthesized_bitwise_and_before_comparison(line)
                    if probs:
                        problems.append((i, line.strip()[:100], probs))
        return problems
    
    def test_constraints_sv_no_precedence_bug(self):
        """result/{pipeline_id}/proof/constraints/test_constraints.sv should have proper precedence."""
        import glob
        result_dir = os.path.join(os.path.dirname(__file__), '..', 'result')
        files = glob.glob(os.path.join(result_dir, '*', 'proof', 'constraints', 'test_constraints.sv'))
        if not files:
            # Fallback: old location
            filepath = os.path.join(result_dir, 'proof', 'constraints', 'test_constraints.sv')
            if not os.path.exists(filepath):
                import pytest
                pytest.skip("test_constraints.sv not found")
            files = [filepath]
        problems = []
        for filepath in files:
            problems.extend(self._check_file(filepath))
        if problems:
            msg = f"Found {len(problems)} lines with precedence bug in test_constraints.sv:\n"
            for lineno, preview, probs in problems[:5]:
                msg += f"  Line {lineno}: {preview}...\n"
            assert False, msg


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])
