"""
smt_checker.py — a cheapest-sound-path proof engine for ConsFlow's
S(x) AND y=D(x) => T(y) obligation, substituted for VC Formal.

WHY A SUBSTITUTE ENGINE
------------------------
VC Formal is the commercial tool proof/constraints/run.tcl is written for
(see VCFGenerator), but it is proprietary and not installed on this host
(Dockerfile deliberately excludes it too — see Readme/Dockerfile). The repo
has no other engine wired to actually CHECK the collateral it emits.

WHY THIS SUBSTITUTE IS SOUND FOR THIS OBLIGATION SHAPE
--------------------------------------------------------
The obligation VC Formal would be asked to discharge here has no clocked
state: a ConsFlow decoder is a plain SystemVerilog `function`, evaluated
once per call. `@(posedge clk)` in the generated SVA is a formality, not a
real temporal dependency — there is exactly one relevant time step. That
collapses "prove S(x) AND y=D(x) => T(y) for all reachable x" to a
quantifier-free bit-vector (QF_BV) SATISFIABILITY question:
    UNSAT( S(x) AND y=D(x) AND NOT T(y) )  <=>  the implication holds for all x.
An off-the-shelf, decision-procedure-complete SMT solver (cvc5) is a sound
and complete decision procedure for QF_BV, so it is a faithful substitute
for VC Formal on exactly this shape of obligation. It is NOT a general
substitute — it would not be sound for a genuinely clocked/multi-cycle
decoder, and this module refuses (raises ParseError) rather than silently
mis-handling anything outside the grammar it compiles (ternary-mapped
components, X/Z literals, unsupported operators, non-contiguous forward
maps).

WHY THIS IS AN INDEPENDENT CHECK, NOT A RESTATEMENT
------------------------------------------------------
The target-variable definition handed to the solver is rebuilt from
ForwardMap's per-bit components — i.e. the actual equalities pyslang's
symbolic evaluator extracted from the real decoder assignments (the same
data proof/map/'s assertions come from) — not from ConstraintTranslator's
internal bit-range bookkeeping. So a bug in ConstraintTranslator's own
substitution logic is exactly the kind of thing this check can catch, not
something it takes on faith.

SCOPE
-----
Only FULL translations are checked (translation_status == 'full'). Partial
translations still contain a residual source-domain identifier (see
engineer.md's composition-contract point 2) and are not a meaningful
target-domain assertion on their own; failed translations have no target
constraint to check at all.
"""

import os
import re
import subprocess


class SmtCompileError(Exception):
    """Raised when an expression falls outside the compiled grammar subset,
    or a forward-map/width invariant this checker relies on doesn't hold."""


# ==================== TOKENIZER ====================

_TOKEN_SPEC = [
    ('LITERAL', r"\d+'[bBhHdDoO][0-9a-fA-F_xXzZ]+"),
    ('NUMBER', r'\d+'),
    ('IDENT', r'[A-Za-z_]\w*'),
    ('OP', r'==|!=|&&|\|\||[!(){}\[\]:,]'),
    ('WS', r'\s+'),
]
_MASTER_RE = re.compile('|'.join(f'(?P<{name}>{pattern})' for name, pattern in _TOKEN_SPEC))


def _tokenize(text):
    tokens = []
    pos = 0
    while pos < len(text):
        m = _MASTER_RE.match(text, pos)
        if not m:
            raise SmtCompileError(f"Unrecognized token at offset {pos}: {text[pos:pos + 15]!r}")
        if m.lastgroup != 'WS':
            tokens.append((m.lastgroup, m.group()))
        pos = m.end()
    tokens.append(('EOF', ''))
    return tokens


# ==================== EXPRESSION COMPILER ====================

class ExprCompiler:
    """Compiles the restricted SV expression subset ConsFlow's own pipeline
    already produces and consumes (identifiers, bit slices/indices, sized
    literals, {concatenation}, !, &&, ||, ==, !=, parens) into SMT-LIB2
    QF_BV terms.

    This is deliberately narrow — it covers exactly the grammar the public
    demo and the self-authored micro-benchmarks in
    test/test_vector_slice_translation.py exercise. Anything wider raises
    SmtCompileError instead of silently mis-translating, matching the
    repo's own fail-closed convention elsewhere (e.g. veval's
    BuechiMonitor abort-shape refusal, ConnectionMap's Computed-binding
    refusal).
    """

    def __init__(self, var_widths):
        """var_widths: dict variable_name -> bit width, for every free/base
        variable (and the target variable, once its definition exists) an
        expression may reference."""
        self.var_widths = var_widths
        self._toks = None
        self._pos = 0

    def compile(self, text):
        """Returns (smt_text, kind, width) where kind is 'bv' or 'bool'
        (width is None for 'bool')."""
        self._toks = _tokenize(text)
        self._pos = 0
        result = self._parse_or()
        if self._peek()[0] != 'EOF':
            raise SmtCompileError(f"Unexpected trailing tokens in {text!r}: {self._toks[self._pos:]}")
        return result

    def _peek(self):
        return self._toks[self._pos]

    def _advance(self):
        tok = self._toks[self._pos]
        self._pos += 1
        return tok

    def _expect_op(self, val):
        kind, tok_val = self._advance()
        if tok_val != val:
            raise SmtCompileError(f"Expected '{val}', got '{tok_val}'")

    def _parse_or(self):
        left = self._parse_and()
        while self._peek()[1] == '||':
            self._advance()
            right = self._parse_and()
            left = self._combine_bool('or', left, right)
        return left

    def _parse_and(self):
        left = self._parse_eq()
        while self._peek()[1] == '&&':
            self._advance()
            right = self._parse_eq()
            left = self._combine_bool('and', left, right)
        return left

    def _parse_eq(self):
        left = self._parse_unary()
        if self._peek()[1] in ('==', '!='):
            op = self._advance()[1]
            right = self._parse_unary()
            l_smt, l_kind, l_w = left
            r_smt, r_kind, r_w = right
            if l_kind != 'bv' or r_kind != 'bv':
                raise SmtCompileError(f"'{op}' requires bit-vector operands, got {l_kind}/{r_kind}")
            if l_w != r_w:
                raise SmtCompileError(f"Width mismatch in '{op}': {l_w} vs {r_w}")
            smt = f"(= {l_smt} {r_smt})" if op == '==' else f"(distinct {l_smt} {r_smt})"
            return (smt, 'bool', None)
        return left

    def _parse_unary(self):
        if self._peek()[1] == '!':
            self._advance()
            smt, kind, _ = self._parse_unary()
            if kind != 'bool':
                raise SmtCompileError("'!' requires a boolean operand")
            return (f"(not {smt})", 'bool', None)
        return self._parse_atom()

    def _parse_atom(self):
        kind, val = self._peek()

        if (kind, val) == ('OP', '('):
            self._advance()
            inner = self._parse_or()
            self._expect_op(')')
            return inner

        if (kind, val) == ('OP', '{'):
            self._advance()
            pieces = [self._parse_or()]
            while self._peek()[1] == ',':
                self._advance()
                pieces.append(self._parse_or())
            self._expect_op('}')
            for p_smt, p_kind, _ in pieces:
                if p_kind != 'bv':
                    raise SmtCompileError("concatenation members must all be bit-vectors")
            total_w = sum(w for _, _, w in pieces)
            smt = pieces[-1][0]
            for p_smt, _, _ in reversed(pieces[:-1]):
                smt = f"(concat {p_smt} {smt})"
            return (smt, 'bv', total_w)

        if kind == 'LITERAL':
            self._advance()
            return self._compile_literal(val)

        if kind == 'IDENT':
            self._advance()
            name = val
            if name not in self.var_widths:
                raise SmtCompileError(f"Unknown identifier '{name}' (not a declared free/target variable)")
            base_w = self.var_widths[name]
            if self._peek() == ('OP', '['):
                self._advance()
                hi_kind, hi_val = self._advance()
                if hi_kind != 'NUMBER':
                    raise SmtCompileError(f"Expected a numeric bit index, got {hi_kind} {hi_val!r}")
                hi = int(hi_val)
                if self._peek() == ('OP', ':'):
                    self._advance()
                    lo_kind, lo_val = self._advance()
                    if lo_kind != 'NUMBER':
                        raise SmtCompileError(f"Expected a numeric bit index, got {lo_kind} {lo_val!r}")
                    lo = int(lo_val)
                else:
                    lo = hi
                self._expect_op(']')
                if not (0 <= lo <= hi < base_w):
                    raise SmtCompileError(f"Bit range [{hi}:{lo}] out of bounds for '{name}' (width {base_w})")
                return (f"((_ extract {hi} {lo}) {name})", 'bv', hi - lo + 1)
            return (name, 'bv', base_w)

        raise SmtCompileError(f"Unexpected token {kind} {val!r}")

    def _combine_bool(self, op, left, right):
        l_smt, l_kind, _ = left
        r_smt, r_kind, _ = right
        if l_kind != 'bool' or r_kind != 'bool':
            raise SmtCompileError(f"'{op}' requires boolean operands, got {l_kind}/{r_kind}")
        return (f"({op} {l_smt} {r_smt})", 'bool', None)

    @staticmethod
    def _compile_literal(text):
        m = re.match(r"(\d+)'([bBhHdDoO])([0-9a-fA-F_xXzZ]+)", text)
        if not m:
            raise SmtCompileError(f"Malformed sized literal: {text}")
        width = int(m.group(1))
        base_char = m.group(2).lower()
        digits = m.group(3).replace('_', '')
        if 'x' in digits.lower() or 'z' in digits.lower():
            raise SmtCompileError(f"X/Z literals are not supported: {text}")
        base_map = {'b': 2, 'o': 8, 'd': 10, 'h': 16}
        value = int(digits, base_map[base_char])
        if value >= (1 << width):
            raise SmtCompileError(f"Literal {text} exceeds its declared width")
        return (f"(_ bv{value} {width})", 'bv', width)


# ==================== FORWARD-MAP -> SMT DEFINITION ====================

def _width_from_data_type(dtype_str):
    """Extract a packed-range width from a data-type string like
    'logic [31:0]'; bare 'logic'/'bit' etc. (no range) is 1 bit."""
    if not dtype_str:
        return 1
    m = re.search(r'\[(\d+):(\d+)\]', dtype_str)
    if m:
        return abs(int(m.group(1)) - int(m.group(2))) + 1
    return 1


def build_target_definition(mapping_relation, compiler, target_var):
    """Rebuild the target variable as an SMT-LIB2 term from ForwardMap's
    components — the decoder's actual, pyslang-extracted per-bit
    assignments — not from ConstraintTranslator's bookkeeping. Requires
    exact, gapless coverage of [width-1:0]; raises SmtCompileError
    otherwise (a real gap would make any proof over the target meaningless,
    so this fails closed rather than silently proving a partial decoder).

    Returns (smt_text, total_width).
    """
    comps = sorted(mapping_relation.components, key=lambda c: c['high_bit'], reverse=True)
    if not comps:
        raise SmtCompileError(f"No forward-map components for '{target_var}'")

    total_width = sum(c['length'] for c in comps)
    expected_high = total_width - 1
    pieces = []
    for c in comps:
        if c['high_bit'] != expected_high:
            raise SmtCompileError(
                f"Non-contiguous forward map for '{target_var}': expected bit "
                f"{expected_high}, next component covers [{c['high_bit']}:{c['low_bit']}]")
        if c.get('type') == 'TernaryOpExpr':
            raise SmtCompileError(
                f"{target_var}[{c['high_bit']}:{c['low_bit']}] is ternary-mapped; this "
                "checker does not compile ternary components without an implication "
                "guard (repo's own open item — tasks/left/Task.md Feature 1).")
        smt, kind, width = compiler.compile(c['expr'])
        if kind != 'bv':
            raise SmtCompileError(f"Forward-map component '{c['expr']}' did not compile to a bit-vector")
        if width != c['length']:
            raise SmtCompileError(
                f"Width mismatch for {target_var}[{c['high_bit']}:{c['low_bit']}]: "
                f"component is {c['length']} bits, compiled expression is {width} bits")
        pieces.append(smt)
        expected_high = c['low_bit'] - 1

    if expected_high != -1:
        raise SmtCompileError(f"Forward map for '{target_var}' does not reach bit 0")

    smt = pieces[-1]
    for p_smt in reversed(pieces[:-1]):
        smt = f"(concat {p_smt} {smt})"
    return smt, total_width


# ==================== OBLIGATION CHECKING ====================

def check_full_translations(mapping_relation, constraint_set, translator, decoder_context,
                             target_var, out_dir, solver_bin='cvc5', timeout_s=10):
    """Check S(x) AND y=D(x) => T_i(y) for every FULLY translated constraint
    T_i, by asking cvc5 to show NOT(T_i) is unsatisfiable alongside the
    assumptions. Writes one .smt2 file per obligation under out_dir.

    Returns a list of per-obligation result dicts with keys: index,
    translated, status ('proved' | 'refuted' | 'unknown' | 'compile-error'),
    smt_path, solver_stdout, solver_stderr.
    """
    os.makedirs(out_dir, exist_ok=True)

    var_widths = {}
    for name, var in decoder_context.variables.items():
        if getattr(var, 'type', None) == 'function_param':
            var_widths[name] = _width_from_data_type(getattr(var, 'data_type', None))
    if not var_widths:
        raise SmtCompileError("Decoder context has no function_param variables to declare as free inputs")

    compiler = ExprCompiler(dict(var_widths))
    target_def, target_width = build_target_definition(mapping_relation, compiler, target_var)
    compiler.var_widths[target_var] = target_width

    assume_smts = []
    for c in constraint_set.constraints:
        smt, kind, _ = compiler.compile(c.expression)
        if kind != 'bool':
            raise SmtCompileError(f"ISA constraint did not compile to a boolean: {c.expression}")
        assume_smts.append(smt)

    full_constraints = [c for c in translator.translated_constraints
                         if c.metadata.get('translation_status') == 'full']

    results = []
    for i, tc in enumerate(full_constraints, 1):
        try:
            smt, kind, _ = compiler.compile(tc.expression)
            if kind != 'bool':
                raise SmtCompileError("translated constraint did not compile to a boolean")
        except SmtCompileError as e:
            results.append({'index': i, 'translated': tc.expression, 'status': 'compile-error',
                             'smt_path': None, 'solver_stdout': '', 'solver_stderr': str(e)})
            continue

        lines = ["(set-logic QF_BV)"]
        for name, width in var_widths.items():
            lines.append(f"(declare-fun {name} () (_ BitVec {width}))")
        lines.append(f"(define-fun {target_var} () (_ BitVec {target_width}) {target_def})")
        for a in assume_smts:
            lines.append(f"(assert {a})")
        lines.append(f"(assert (not {smt}))")
        lines.append("(check-sat)")
        lines.append("(get-model)")
        script = "\n".join(lines) + "\n"

        smt_path = os.path.join(out_dir, f"obligation_{i}.smt2")
        with open(smt_path, 'w') as f:
            f.write(script)

        proc = None
        try:
            proc = subprocess.run(
                [solver_bin, "--produce-models", "--tlimit", str(timeout_s * 1000), smt_path],
                capture_output=True, text=True, timeout=timeout_s + 5)
            out = proc.stdout.strip()
        except (subprocess.TimeoutExpired, FileNotFoundError) as e:
            out = ""
            err = str(e)
        else:
            err = proc.stderr.strip()

        first_line = out.splitlines()[0].strip() if out else ""
        if first_line == 'unsat':
            status = 'proved'
        elif first_line == 'sat':
            status = 'refuted'
        else:
            status = 'unknown'

        results.append({
            'index': i,
            'translated': tc.expression,
            'status': status,
            'smt_path': smt_path,
            'solver_stdout': out,
            'solver_stderr': err,
        })

    return results
