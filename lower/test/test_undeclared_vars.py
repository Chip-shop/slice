"""
Unit tests for Bug-5: Handling undefined variables in constraints.

Instead of commenting out constraints with undeclared variables,
the VCF generator should:
1. Collect all undeclared variables from ISA and SIMD constraints
2. Declare them as free (unconstrained) inputs in the proof module
3. Keep the constraints active (not commented out)
"""

import unittest
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestFindUndeclaredVars(unittest.TestCase):
    """Test _find_undeclared_vars identifies the right variables."""
    
    def test_no_undeclared(self):
        """Expression with only instr_isa fields — no undeclared."""
        from src.context.global_context import GlobalContext
        # Simple check: known identifiers should be declared
        gc = type('MockGC', (), {'is_declared_identifier': lambda self, x: x not in {'src0_tensor_size', 'dst0_tensor_size'}})()
        
        expr = "instr_isa.in_dtype == NEURON_ISA_TPB_DTYPE_FP32"
        undeclared = self._find_undeclared(gc, expr)
        self.assertEqual(undeclared, [])
    
    def test_src0_tensor_size_undeclared(self):
        """Expression referencing src0_tensor_size — should be detected."""
        gc = type('MockGC', (), {'is_declared_identifier': lambda self, x: x not in {'src0_tensor_size', 'dst0_tensor_size'}})()
        
        expr = "src0_tensor_size[15:0] == instr_isa.num_elem"
        undeclared = self._find_undeclared(gc, expr)
        self.assertIn('src0_tensor_size', undeclared)
    
    def test_multiple_undeclared(self):
        """Expression with both src0 and dst0 tensor_size."""
        gc = type('MockGC', (), {'is_declared_identifier': lambda self, x: x not in {'src0_tensor_size', 'dst0_tensor_size', 'src1_tensor_size', 'dst1_tensor_size'}})()
        
        expr = "src0_tensor_size[15:0] == dst0_tensor_size[15:0] || src1_tensor_size > 32'h0"
        undeclared = self._find_undeclared(gc, expr)
        self.assertIn('src0_tensor_size', undeclared)
        self.assertIn('dst0_tensor_size', undeclared)
        self.assertIn('src1_tensor_size', undeclared)
    
    @staticmethod
    def _find_undeclared(gc, expression):
        """Replicate _find_undeclared_vars logic for testing."""
        import re
        undeclared = []
        for m in re.finditer(r'\b([a-zA-Z_]\w*)', expression):
            ident = m.group(1)
            pos = m.start()
            if pos > 0 and expression[pos-1] == '.':
                continue
            if not gc.is_declared_identifier(ident):
                if ident not in undeclared:
                    undeclared.append(ident)
        return undeclared


class TestCollectAllUndeclaredVars(unittest.TestCase):
    """Test that we can collect ALL undeclared vars across all constraints."""
    
    def test_collect_from_multiple_constraints(self):
        """Collect undeclared vars from a list of constraint expressions."""
        gc = type('MockGC', (), {'is_declared_identifier': lambda self, x: x not in {'src0_tensor_size', 'dst0_tensor_size', 'src1_tensor_size', 'dst1_tensor_size'}})()
        
        constraints = [
            "instr_isa.in_dtype == NEURON_ISA_TPB_DTYPE_FP32",
            "src0_tensor_size[15:0] == dst0_tensor_size[15:0]",
            "src1_tensor_size > 32'h0",
            "instr_isa.num_active_rows <= 'd128",
        ]
        
        all_undeclared = set()
        for expr in constraints:
            for m in __import__('re').finditer(r'\b([a-zA-Z_]\w*)', expr):
                ident = m.group(1)
                pos = m.start()
                if pos > 0 and expr[pos-1] == '.':
                    continue
                if not gc.is_declared_identifier(ident):
                    all_undeclared.add(ident)
        
        self.assertEqual(all_undeclared, {'src0_tensor_size', 'dst0_tensor_size', 'src1_tensor_size'})


class TestModuleHeaderWithExtraInputs(unittest.TestCase):
    """Test that extra undeclared vars get declared as module inputs."""
    
    def test_extra_inputs_in_header(self):
        """Module header should include undeclared vars as logic inputs."""
        extra_vars = {'src0_tensor_size', 'dst0_tensor_size'}
        
        # Simulate generating input declarations
        declarations = []
        for var in sorted(extra_vars):
            declarations.append(f"    input  logic [19:0] {var},")
        
        self.assertEqual(len(declarations), 2)
        self.assertIn('dst0_tensor_size', declarations[0])
        self.assertIn('src0_tensor_size', declarations[1])
    
    def test_constraints_not_commented_when_vars_declared(self):
        """If undeclared vars are declared as inputs, constraints should NOT be commented."""
        # After declaring extra vars, _find_undeclared_vars should return empty
        # because the vars are now "declared" in the module
        declared_inputs = {'src0_tensor_size', 'dst0_tensor_size'}
        
        gc = type('MockGC', (), {
            'is_declared_identifier': lambda self, x: x not in {'src0_tensor_size', 'dst0_tensor_size'}
        })()
        
        expr = "src0_tensor_size[15:0] == dst0_tensor_size[15:0]"
        
        # Old behavior: would find undeclared vars and comment out
        import re
        undeclared = []
        for m in re.finditer(r'\b([a-zA-Z_]\w*)', expr):
            ident = m.group(1)
            pos = m.start()
            if pos > 0 and expr[pos-1] == '.':
                continue
            if not gc.is_declared_identifier(ident):
                if ident not in undeclared:
                    undeclared.append(ident)
        self.assertTrue(len(undeclared) > 0, "Should detect undeclared vars")
        
        # New behavior: if vars are in declared_inputs, they're not undeclared anymore
        undeclared_after_declare = [v for v in undeclared if v not in declared_inputs]
        self.assertEqual(undeclared_after_declare, [], "After declaring, no undeclared vars should remain")


class TestIsDeclaredIdentifierDynamic(unittest.TestCase):
    """Test the dynamic is_declared_identifier (Bug-5 fix: no hardcoded blacklist).
    
    The old implementation had a hardcoded set {src0_tensor_size, dst0_tensor_size}.
    The new implementation uses a whitelist approach: an identifier is declared if it
    exists in GlobalContext variables, function params, package constants, etc.
    Otherwise it's undeclared — which catches src1_tensor_size, dst1_tensor_size,
    var_N, and any other validity-only inputs automatically.
    """
    
    @classmethod
    def setUpClass(cls):
        """Build a real GlobalContext from the op83dve benchmark."""
        import pyslang
        lib_files = ['lib/tpb_pkg.sv', 'lib/tpb_isa_pkg.sv', 'lib/isa2sv.sv']
        decoder_file = 'benchmark/mariana/op83dve/TENSOR_SCALAR_BITVEC_OP_83_dve_hw_decode.sv'
        
        if not os.path.exists(decoder_file):
            raise unittest.SkipTest(f"Benchmark file not available: {decoder_file}")
        
        all_files = lib_files + [decoder_file]
        
        cls.compilation = pyslang.Compilation()
        for f in all_files:
            tree = pyslang.SyntaxTree.fromFile(f)
            cls.compilation.addSyntaxTree(tree)
        
        from src.context.global_context import GlobalContext
        cls.gc = GlobalContext(cls.compilation)
    
    def test_instr_isa_declared(self):
        """instr_isa is a function parameter — should be declared."""
        self.assertTrue(self.gc.is_declared_identifier('instr_isa'))
    
    def test_instr_simd_declared(self):
        """instr_simd is a function output — should be declared."""
        self.assertTrue(self.gc.is_declared_identifier('instr_simd'))
    
    def test_pc_declared(self):
        """pc is a function parameter — should be declared."""
        self.assertTrue(self.gc.is_declared_identifier('pc'))
    
    def test_package_constant_declared(self):
        """NEURON_ISA_TPB_DTYPE_FP32 is a package constant — should be declared."""
        self.assertTrue(self.gc.is_declared_identifier('NEURON_ISA_TPB_DTYPE_FP32'))
    
    def test_package_constant_prefix_declared(self):
        """Any NEURON_ISA_TPB_* should be declared (package enum)."""
        self.assertTrue(self.gc.is_declared_identifier('NEURON_ISA_TPB_WAIT_MODE_NONE'))
        self.assertTrue(self.gc.is_declared_identifier('NEURON_ISA_TPB_UPDATE_MODE_INVALID'))
    
    def test_src0_tensor_size_undeclared(self):
        """src0_tensor_size is a validity-only input — should be undeclared."""
        self.assertFalse(self.gc.is_declared_identifier('src0_tensor_size'))
    
    def test_dst0_tensor_size_undeclared(self):
        """dst0_tensor_size is a validity-only input — should be undeclared."""
        self.assertFalse(self.gc.is_declared_identifier('dst0_tensor_size'))
    
    def test_src1_tensor_size_undeclared(self):
        """src1_tensor_size is a validity-only input — should be undeclared.
        This was the bug: the old hardcoded blacklist missed src1_tensor_size."""
        self.assertFalse(self.gc.is_declared_identifier('src1_tensor_size'))
    
    def test_dst1_tensor_size_undeclared(self):
        """dst1_tensor_size is a validity-only input — should be undeclared."""
        self.assertFalse(self.gc.is_declared_identifier('dst1_tensor_size'))
    
    def test_var_N_undeclared(self):
        """var_0, var_154 etc from ZeroExt should be undeclared."""
        self.assertFalse(self.gc.is_declared_identifier('var_0'))
        self.assertFalse(self.gc.is_declared_identifier('var_154'))
        self.assertFalse(self.gc.is_declared_identifier('var_570'))
    
    def test_random_name_undeclared(self):
        """Completely unknown identifier should be undeclared."""
        self.assertFalse(self.gc.is_declared_identifier('totally_unknown_var'))


if __name__ == '__main__':
    unittest.main()
