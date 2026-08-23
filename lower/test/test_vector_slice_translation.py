"""
Regression tests for the vector-slice constraint translation fix.

Before this fix, ConstraintTranslator.translate_constraint() only matched
dotted struct-field references (`field_pattern` required a literal '.'), so
any validity constraint written directly over a source vector slice — e.g.
`isa[7:4] != 4'h0` on a flat `logic [31:0] isa` input with no packed-struct
type — matched zero fields and silently failed to translate. This is
exactly the shape benchmark/public/demo/demo_validity.sv uses, which is why
the public demo translated 0/2 constraints even though MappingRelation
already had exact bit-range coverage for both referenced fields
(see mapping.txt: isa[3:0]->instr_simd[3:0], isa[7:4]->instr_simd[7:4]).

The fix adds a second match pass in translate_constraint() for bracket
vector-slice references (`isa[H:L]` / `isa[H]`), resolved directly against
the reverse map via MappingRelation.translate_bit_range() /
FieldResolver.*_range() instead of the struct-field path
(MappingRelation.translate() / get_field_bit_range()).

Test cases:
  - TestPublicDemo: the actual distributable benchmark/public/demo pair —
    the two worked examples this fix was written to unblock.
  - TestVectorSliceGeneralization: two additional SELF-AUTHORED micro
    decoder/validity pairs (built with pyslang.SyntaxTree.fromText, not
    checked into benchmark/), NOT sourced from any real ISA or chip. They
    exist only to check the fix generalizes past the single public demo:
    different bit layout, a single-bit index reference, and — honestly —
    a field the decoder never reads at all (a realistic "reserved bits"
    shape), which is expected to FAIL translation, plus one constraint that
    mixes a covered and an uncovered slice in one relational atom, which is
    expected to translate as PARTIAL (still carries a residual
    source-domain reference and must not be treated as a discharged
    obligation on its own).

Usage: python3 -m pytest test/test_vector_slice_translation.py -v
"""

import os
import shutil
import sys
import tempfile
import unittest

ROOT_DIR = os.path.join(os.path.dirname(__file__), '..')
sys.path.insert(0, ROOT_DIR)
os.chdir(ROOT_DIR)

import pyslang
from src.Context import GlobalContext
from src.Simulator import SymbolicSimulator
from src.Analyzer import MappingRelation, AtomicConstraintSet, ConstraintTranslator
from src.analyzer.constraints import AtomicConstraint
from src.generator.smt_checker import check_full_translations

CVC5_AVAILABLE = shutil.which('cvc5') is not None


def _evaluate(src_list):
    compilation = pyslang.Compilation()
    for src in src_list:
        compilation.addSyntaxTree(pyslang.SyntaxTree.fromText(src))
    gc = GlobalContext(compilation)
    sim = SymbolicSimulator(None, gc)
    sim.evaluateContext(gc)
    return gc


def _build_pipeline(decoder_src, decoder_fn, validity_src, validity_fn, target_var):
    decoder_ctx = _evaluate([decoder_src])
    mapping = MappingRelation(decoder_ctx, None, decoder_fn, target_var, 'function',
                               "/dev/null")
    validity_ctx = _evaluate([decoder_src, validity_src])
    constraint_set = AtomicConstraintSet(validity_ctx, validity_fn)
    translator = ConstraintTranslator(constraint_set, mapping, "/dev/null")
    results = translator.translate_all_constraints()
    return mapping, constraint_set, translator, results


class TestPublicDemo(unittest.TestCase):
    """benchmark/public/demo — the only distributable, complete decoder+
    validity pair in this repo. Both its constraints reference `isa` as a
    plain vector slice (no packed struct), which is exactly the shape the
    fix targets."""

    @classmethod
    def setUpClass(cls):
        with open("benchmark/public/demo/demo_decode.sv") as f:
            decoder_src = f.read()
        with open("benchmark/public/demo/demo_validity.sv") as f:
            validity_src = f.read()
        cls.mapping, cls.constraint_set, cls.translator, cls.results = _build_pipeline(
            decoder_src, "demo_decode", validity_src, "demo_validity", "instr_simd")

    def test_both_constraints_translate_full(self):
        self.assertEqual(self.results['total_constraints'], 2)
        self.assertEqual(self.results['full_translations'], 2)
        self.assertEqual(self.results['failed_translations'], 0)

    def test_translated_expressions_use_target_bits(self):
        translated = {c.expression for c in self.translator.translated_constraints}
        self.assertIn("instr_simd[7:4] != 4'h0", translated)
        self.assertIn(
            "(instr_simd[3:0] == 4'h1 || instr_simd[3:0] == 4'h2 || "
            "instr_simd[3:0] == 4'h3 || instr_simd[3:0] == 4'h4)",
            translated)


class TestVectorSliceGeneralization(unittest.TestCase):
    """Self-authored micro-benchmarks (not from any real ISA) exercising the
    fixed bracket-slice path on shapes the public demo doesn't cover:
    multiple independent fields, a single-bit index, and genuine coverage
    gaps."""

    WIDE_DECODE = """
function automatic logic [31:0] selftest_wide_decode(input logic [15:0] isa);
    logic [31:0] out;
    out[3:0]   = isa[3:0];
    out[11:4]  = {4'b0, isa[7:4]};
    out[19:12] = {4'b0, isa[11:8]};
    out[31:20] = {8'b0, isa[15:12]};
    return out;
endfunction
"""

    WIDE_VALIDITY = """
function automatic logic selftest_wide_validity(input logic [15:0] isa);
    logic valid;
    valid = (isa[3:0] != 4'h0) && (isa[11:8] == 4'h5) && (isa[15:12] != 4'hF) && (isa[1] == 1'b1);
    return valid;
endfunction
"""

    # Deliberately leaves isa[19:8] entirely unread by the decoder — a
    # realistic "reserved for future use" shape.
    MIXED_DECODE = """
function automatic logic [11:0] selftest_mixed_decode(input logic [19:0] isa);
    logic [11:0] out;
    out[3:0]  = isa[3:0];
    out[11:4] = {4'b0, isa[7:4]};
    return out;
endfunction
"""

    MIXED_VALIDITY = """
function automatic logic selftest_mixed_validity(input logic [19:0] isa);
    logic valid;
    valid = (isa[3:0] != 4'h0) && (isa[19:16] == 4'h0) && (isa[3:0] == isa[19:16]);
    return valid;
endfunction
"""

    def test_wide_all_four_constraints_translate_full(self):
        """Different bit layout + a single-bit index constraint (isa[1]),
        none of which the public demo exercises."""
        _, _, translator, results = _build_pipeline(
            self.WIDE_DECODE, "selftest_wide_decode",
            self.WIDE_VALIDITY, "selftest_wide_validity", "out")
        self.assertEqual(results['total_constraints'], 4)
        self.assertEqual(results['full_translations'], 4)
        self.assertEqual(results['failed_translations'], 0)
        translated = {c.expression for c in translator.translated_constraints}
        self.assertIn("out[1:1] == 1'b1", translated)

    def test_mixed_full_partial_failed_all_occur_with_reasons(self):
        """One constraint over a covered field (full), one over a field the
        decoder never reads at all (failed: no forward-map coverage), and
        one relational atom mixing a covered and an uncovered slice
        (partial: retains a residual source-domain reference and is
        ineligible as a standalone target-domain obligation)."""
        _, _, translator, results = _build_pipeline(
            self.MIXED_DECODE, "selftest_mixed_decode",
            self.MIXED_VALIDITY, "selftest_mixed_validity", "out")
        self.assertEqual(results['total_constraints'], 3)
        self.assertEqual(results['full_translations'], 1)
        self.assertEqual(results['partial_translations'], 1)
        self.assertEqual(results['failed_translations'], 1)

        by_status = {}
        for c in translator.translated_constraints:
            by_status.setdefault(c.metadata['translation_status'], []).append(c)

        self.assertEqual(by_status['full'][0].expression, "out[3:0] != 4'h0")

        partial = by_status['partial'][0]
        self.assertEqual(partial.expression, "out[3:0] == isa[19:16]")
        self.assertIn('isa[19:16]', partial.metadata['fields_failed'])


@unittest.skipUnless(CVC5_AVAILABLE, "cvc5 not found on PATH")
class TestSmtObligationCheck(unittest.TestCase):
    """Checks S(x) AND y=D(x) => T(y) for the public demo's two FULL
    translations via smt_checker (cvc5 substitute for the unavailable VC
    Formal — see src/generator/smt_checker.py for the soundness argument),
    plus a deliberately-false negative control to prove the checker
    actually discriminates rather than always reporting 'proved'."""

    @classmethod
    def setUpClass(cls):
        with open("benchmark/public/demo/demo_decode.sv") as f:
            cls.decoder_src = f.read()
        with open("benchmark/public/demo/demo_validity.sv") as f:
            cls.validity_src = f.read()

    def test_demo_obligations_proved(self):
        decoder_ctx = _evaluate([self.decoder_src])
        mapping = MappingRelation(decoder_ctx, None, "demo_decode", "instr_simd", "function", "/dev/null")
        validity_ctx = _evaluate([self.decoder_src, self.validity_src])
        constraint_set = AtomicConstraintSet(validity_ctx, "demo_validity")
        translator = ConstraintTranslator(constraint_set, mapping, "/dev/null")
        translator.translate_all_constraints()

        decoder_func_ctx = decoder_ctx.functions.get("demo_decode")
        with tempfile.TemporaryDirectory(prefix="consflow_smt_check_demo_") as out_dir:
            results = check_full_translations(
                mapping, constraint_set, translator, decoder_func_ctx, "instr_simd",
                out_dir=out_dir)

        self.assertEqual(len(results), 2)
        for r in results:
            self.assertEqual(r['status'], 'proved', msg=f"{r['translated']}: {r['solver_stdout']}")

    def test_negative_control_is_refuted(self):
        """A deliberately unsound target constraint (opcode pinned to a
        single value, when validity permits four) must come back REFUTED
        with a witness — otherwise the checker isn't actually deciding
        anything."""
        decoder_ctx = _evaluate([self.decoder_src])
        mapping = MappingRelation(decoder_ctx, None, "demo_decode", "instr_simd", "function", "/dev/null")
        validity_ctx = _evaluate([self.decoder_src, self.validity_src])
        constraint_set = AtomicConstraintSet(validity_ctx, "demo_validity")
        translator = ConstraintTranslator(constraint_set, mapping, "/dev/null")
        translator.translate_all_constraints()
        translator.translated_constraints = [
            AtomicConstraint("instr_simd[3:0] == 4'h1", "unknown", {'translation_status': 'full'})
        ]

        decoder_func_ctx = decoder_ctx.functions.get("demo_decode")
        with tempfile.TemporaryDirectory(prefix="consflow_smt_check_negctrl_") as out_dir:
            results = check_full_translations(
                mapping, constraint_set, translator, decoder_func_ctx, "instr_simd",
                out_dir=out_dir)

        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]['status'], 'refuted')
        self.assertIn('sat', results[0]['solver_stdout'])


if __name__ == '__main__':
    unittest.main()
