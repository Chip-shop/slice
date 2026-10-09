#!/usr/bin/env python3
"""The sby engine adapter veval calls when its own attempt returns `unknown'.

This is the ENGINE SIDE of `veval transport --prove --escalate sby'.  The tool
decides WHICH landings are escalated, what they may stand on, and what each
answer is worth; this file does the one thing the tool cannot do in-process --
translate a product property into the subset stock yosys accepts, drive
SymbiYosys, and read the counterexample back.

The legacy small-grammar encoder remains for already checked products. New
bounded SVA syntax is compiled by consflow_sva_monitor using the existing typed
frontend and Spot. Its complete reachable-state monitor is deterministic for
both assertions and assumptions. Static unpacked-array observation binding is
also native; this script invokes the helper and Yosys and saves their evidence.

Response liveness is reduced to a full-state recurrence safety query by the
native Yosys plugin. Only unbounded proof may establish the original property;
a refutation requires a concrete nonempty lasso and the usual premise audit.
Unbounded fairness assumptions and unsupported clock/state models are refused.

PROTOCOL.  `sby_engine.py cell --request FILE' reads a JSON request, runs one
(instance, property) cell, writes the full record to <work_dir>/cell.json and
prints a flat `key<TAB>value' block on stdout -- one line per field, no
nesting, so the caller needs no JSON parser:

    sby_verdict   the script's own vocabulary: `refused-by-translator' when
                  the cell never reached an engine, otherwise map_verdict's
    sby_detail    one sentence
    trace         path to the counterexample VCD, or absent
    record        path to the full JSON record
    wall_s        seconds spent in sby, summed over the ladder
    audit         the premise audit outcome, when a refutation was seen

Any other line, and any non-zero exit, is a failure of the adapter itself and
the caller records it as such rather than as a verdict.

ENCODING. The legacy Encoder handles its checked printed vocabulary; constructs
outside it go to the typed native compiler. A failed native conversion refuses
the cell rather than silently dropping an assumption. All compilation and
witness inspection share the attempt budget with solving.

`disable iff' IS THE EXCEPTION, since 2026-08-11.  It used to be folded away
before the product was written -- into `always (C or BODY)', which reads C at
the attempt's first cycle only and is strictly stronger than the sentence the
author wrote.  The products now print the abort where SVA puts it, at the head
of the property, and `Encoder.encode' implements it there: C is OR-ed in at
every cycle of the evaluation window rather than latched once.  It is
implemented in that one position and nowhere else -- a `disable' anywhere
inside a leaf still refuses the cell through FORBIDDEN_IN_LEAF, because the
window of an abort buried under a temporal operator is not something this
translator can count.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import resource
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

# The shared cancellation protocol. `scripts' is sys.path[0] whether this file
# is run by the adapter, by src/prove/SbyEngine.cpp or by hand, so the import
# is the same in all three cases. Nothing else in this file changes for a
# caller that does not ask to be supervised.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from engines.attempt import now as mono, reap_session, stall_for, cleanup_confirmed  # noqa: E402

DEFAULT_OSS_CAD_BIN = Path.home() / ".local/oss-cad-suite/bin"

# Reset ports, most specific name first.  The polarity decides the shape of the
# power-on premise: active-low `rstn' gives `veval_started || !rstn', the
# active-high `rst' of tiny-tpu gives `veval_started || rst'.
RESET_PORTS = [
    ("rstn", "active-low"),
    ("rst_n", "active-low"),
    ("resetn", "active-low"),
    ("reset_n", "active-low"),
    ("rst", "active-high"),
    ("reset", "active-high"),
]

RESET_PREMISE_MARK = "reset asserted at the initial instant"

SVA_KEYWORDS = ("implies", "or", "and", "not", "always")

# Temporal and sequence vocabulary this translator does NOT implement.  A leaf
# is only handed to yosys as Verilog once it is clear of all of these; without
# the check, `s_eventually ack' would sail through as an identifier followed by
# an identifier and turn into something the encoding never meant.
#
# ONE DIVERGENCE from the script this was factored from, and it is a widening
# of the refusal, never a narrowing.  There, the system-function names sat
# inside the leading `\b' group, and `\b' before a `$' never matches at the
# start of a term -- so `$stable(ack)' as a whole leaf slipped the check and
# reached yosys as Verilog, where it died as a parse error rather than as a
# stated refusal.  The `$'-prefixed names are their own alternative here, and
# the known answers below pin it.  `$past' is deliberately NOT in this list:
# it is the one system function the encoder implements, as a k-deep register.
FORBIDDEN_IN_LEAF = re.compile(
    r"\b(s_eventually|eventually|s_until(_with)?|until(_with)?|nexttime|s_nexttime"
    r"|throughout|within|intersect|first_match|iff|disable)\b"
    r"|\$(stable|rose|fell|changed|onehot0?|countones)\b"
    r"|##|\|->|\|=>|\[\*|\[->|\[="
)


class Unsupported(Exception):
    """The product used a construct outside the checked grammar."""


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).astimezone().isoformat(timespec="seconds")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def atomic_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n")
    os.replace(tmp, path)


def balanced_end(text: str, start: int) -> int:
    """Index of the ')' closing the '(' at `start'."""
    depth = 0
    i = start
    while i < len(text):
        if text[i] == "(":
            depth += 1
        elif text[i] == ")":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise Unsupported("unbalanced parentheses")


# ---------------------------------------------------------------------------
# product parsing
# ---------------------------------------------------------------------------

PROP_RE = re.compile(r"^  ([A-Za-z_]\w*)\s*:\s*(assert|assume)\s+property\s*\(", re.M)


def parse_product(path: Path) -> dict:
    text = path.read_text()
    m = re.search(r"^// instance:\s*(\S+)", text, re.M)
    instance = m.group(1) if m else None
    m = re.search(r"^module\s+([A-Za-z_]\w*)\s*\(", text, re.M)
    if not m:
        raise Unsupported("%s: no module header" % path)
    module = m.group(1)

    ports, signed_ports = {}, set()
    header_end = balanced_end(text, m.end() - 1)
    for line in text[m.end() - 1 : header_end].splitlines():
        line = line.split("//")[0].strip().rstrip(",")
        pm = re.match(
            r"(input|output|inout)\s+(?:logic|wire|reg)?\s*(?:signed\s+)?(?:\[(\d+):(\d+)\])?\s*(\w+)$",
            line,
        )
        if pm:
            width = 1 if pm.group(2) is None else int(pm.group(2)) - int(pm.group(3)) + 1
            ports[pm.group(4)] = width
            if re.search(r"\bsigned\b", line):
                signed_ports.add(pm.group(4))

    blocks = []
    first = None
    for pm in PROP_RE.finditer(text):
        if first is None:
            first = pm.start()
        open_paren = pm.end() - 1
        close = balanced_end(text, open_paren)
        body = " ".join(text[open_paren + 1 : close].split())
        blocks.append({"label": pm.group(1), "kind": pm.group(2), "body": body})

    premises = [
        line.split("premise:", 1)[1].strip()
        for line in text.splitlines()
        if "premise:" in line
    ]
    prelude = text[: first if first is not None else text.rindex("endmodule")]
    # Drop the trailing comment banner that introduces the property section.
    prelude = re.sub(r"(\n\s*//[^\n]*)+\s*$", "\n", prelude)
    return {
        "path": path,
        "instance": instance,
        "module": module,
        "ports": ports,
        "signed_ports": signed_ports,
        "observations": [json.loads(line.split(":", 1)[1])
                         for line in text.splitlines()
                         if line.startswith("// observation:")],
        "blocks": blocks,
        "premises": premises,
        "prelude": prelude,
        "sha256": sha256(path),
    }


# ---------------------------------------------------------------------------
# the property encoder
# ---------------------------------------------------------------------------


def top_level_keyword_spans(s: str):
    """Every SVA keyword occurring at parenthesis depth 0 of `s'."""
    spans = []
    depth = 0
    for m in re.finditer(r"[()]|\b(?:%s)\b" % "|".join(SVA_KEYWORDS), s):
        tok = m.group(0)
        if tok == "(":
            depth += 1
        elif tok == ")":
            depth -= 1
        elif depth == 0:
            spans.append((m.start(), m.end(), tok))
    return spans


def strip_outer_parens(s: str) -> str:
    s = s.strip()
    while s.startswith("(") and balanced_end(s, 0) == len(s) - 1:
        s = s[1:-1].strip()
    return s


def split_on(s: str, spans: list, keyword: str):
    parts, last = [], 0
    for i, j, tok in spans:
        if tok == keyword:
            parts.append(s[last:i])
            last = j
    parts.append(s[last:])
    return [p.strip() for p in parts]


def to_verilog(s: str) -> str:
    """SVA Boolean layer -> Verilog.  Raises Unsupported on temporal operators."""
    s = strip_outer_parens(s)
    spans = top_level_keyword_spans(s)
    if not spans:
        bad = FORBIDDEN_IN_LEAF.search(s)
        if bad:
            raise Unsupported("unimplemented SVA construct %r in %r" % (bad.group(0), s))
        return s
    kinds = [tok for _, _, tok in spans]
    if "always" in kinds:
        raise Unsupported("temporal operator inside a Boolean term: %r" % s)
    # precedence, lowest first: implies, or, and, not
    if "implies" in kinds:
        i, j, _ = next(sp for sp in spans if sp[2] == "implies")
        return "(!(%s)) || (%s)" % (to_verilog(s[:i]), to_verilog(s[j:]))
    if "or" in kinds:
        return " || ".join("(%s)" % to_verilog(part) for part in split_on(s, spans, "or"))
    if "and" in kinds:
        return " && ".join("(%s)" % to_verilog(part) for part in split_on(s, spans, "and"))
    if kinds == ["not"] and spans[0][0] == 0:
        return "!(%s)" % to_verilog(s[spans[0][1] :])
    raise Unsupported("unparsed SVA term: %r" % s)


def flatten_disjuncts(s: str):
    """('plain', 0, expr) / ('next', k, expr) terms of an `or'-tree."""
    s = strip_outer_parens(s)
    spans = top_level_keyword_spans(s)
    if any(tok == "or" for _, _, tok in spans):
        out = []
        for part in split_on(s, spans, "or"):
            out += flatten_disjuncts(part)
        return out
    m = re.match(r"^always\s*\[\s*(\d+)\s*:\s*(\d+)\s*\]\s*(.*)$", s, re.S)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        if lo != hi:
            raise Unsupported("non-point always window [%d:%d]" % (lo, hi))
        inner = strip_outer_parens(m.group(3))
        if any(tok == "always" for _, _, tok in top_level_keyword_spans(inner)):
            raise Unsupported("nested always window")
        return [("next", lo, inner)]
    if any(tok == "always" for _, _, tok in spans):
        raise Unsupported("unhandled temporal shape: %r" % s)
    return [("plain", 0, s)]


class Encoder:
    """Turns product properties into yosys-parsable immediate assertions."""

    def __init__(self, ports, signed_ports=()):
        self.ports = ports
        self.signed_ports = set(signed_ports)
        self.decls = []
        self.past = {}
        self.delays = 0
        self.used_past = False
        # Every name this encoder DECLARES in the wrapper. Read by
        # undeclared_name() below: a term may only stand on the product's own
        # ports, the reset gadget, and these.
        self.generated = set()

    def width_of(self, expr: str) -> int:
        expr = expr.strip()
        m = re.match(r"^(\w+)\s*\[\s*(\d+)\s*:\s*(\d+)\s*\]$", expr)
        if m and m.group(1) in self.ports:
            return int(m.group(2)) - int(m.group(3)) + 1
        m = re.match(r"^(\w+)\s*\[\s*\d+\s*\]$", expr)
        if m and m.group(1) in self.ports:
            return 1
        if expr in self.ports:
            return self.ports[expr]
        raise Unsupported("cannot size $past argument %r" % expr)

    def past_reg(self, expr: str, k: int) -> str:
        key = (expr, k)
        self.used_past = True
        if key in self.past:
            return self.past[key]
        width = self.width_of(expr)
        rng = ("signed " if expr in self.signed_ports else "") + (
            "" if width == 1 else "[%d:0] " % (width - 1))
        prev = expr
        name = ""
        for step in range(k):
            name = "veval_past_%d_%d" % (len(self.past), step)
            self.generated.add(name)
            self.decls.append("  reg %s%s; initial %s = %d'b0;" % (rng, name, name, width))
            self.decls.append("  always @(posedge clk) %s <= %s;" % (name, prev))
            prev = name
        self.past[key] = name
        return name

    def expand_past(self, expr: str) -> str:
        """Replace every $past(x, k) by a k-deep register of x."""
        while True:
            m = re.search(r"\$past\s*\(", expr)
            if not m:
                return expr
            close = balanced_end(expr, m.end() - 1)
            args = expr[m.end() : close]
            spans = []
            depth = 0
            for i, ch in enumerate(args):
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                elif ch == "," and depth == 0:
                    spans.append(i)
            if len(spans) > 1:
                raise Unsupported("$past with more than two arguments")
            target = args[: spans[0]].strip() if spans else args.strip()
            k = int(args[spans[0] + 1 :].strip()) if spans else 1
            expr = expr[: m.start()] + self.past_reg(target, k) + expr[close + 1 :]

    def delay_chain(self, expr: str, k: int):
        """The 1-, 2-, ... k-cycle delayed copies of `expr', shallowest first."""
        prev = expr
        names = []
        for _ in range(k):
            self.delays += 1
            name = "veval_d%d" % self.delays
            self.generated.add(name)
            self.decls.append("  reg %s; initial %s = 1'b0;" % (name, name))
            self.decls.append("  always @(posedge clk) %s <= %s;" % (name, prev))
            prev = name
            names.append(name)
        return names

    def delay_reg(self, expr: str, k: int) -> str:
        names = self.delay_chain(expr, k)
        return names[-1] if names else ""

    def weak_until(self, terms, abort):
        """Only G(P or X(L W R)), the sourced PLENA rc_* shape.

        Each launch shares L/R: one outstanding bit represents all launches.
        W permits L forever, and R discharges without requiring L at that edge.
        """
        if not any(re.search(r"\b(?:s_until(?:_with)?|until(?:_with)?)\b", e)
                   for _, _, e in terms):
            return None
        plain = [e for kind, _, e in terms if kind == "plain"]
        nxt = [(k, e) for kind, k, e in terms if kind == "next"]
        if abort is not None or len(plain) != 1 or len(nxt) != 1 or nxt[0][0] != 1:
            raise Unsupported("weak until requires one Boolean guard and one [1:1] term, without disable iff")
        inner = strip_outer_parens(nxt[0][1])
        depth, operators = 0, []
        for token in re.finditer(r"[()]|\b(?:s_until_with|until_with|s_until|until)\b", inner):
            word = token.group(0)
            if word == "(":
                depth += 1
            elif word == ")":
                depth -= 1
            elif depth == 0:
                operators.append(token)
        if len(operators) != 1 or operators[0].group(0) != "until":
            raise Unsupported("only top-level weak until is supported in this [1:1] shape")
        operator = operators[0]
        leaves = [plain[0], inner[:operator.start()], inner[operator.end():]]
        boolean = []
        for leaf in leaves:
            if not leaf.strip() or "$past" in leaf:
                raise Unsupported("weak until requires nonempty Boolean leaves without history")
            expr = to_verilog(leaf)
            if dotted_name(expr) is not None:
                raise Unsupported("hierarchical name in weak until leaf")
            offender = undeclared_name(expr, set(self.ports) | self.generated)
            if offender is not None:
                raise Unsupported("undeclared name %r in weak until leaf" % offender)
            boolean.append(expr)
        guard, left, right = boolean
        pending = "veval_until_pending_%d" % (self.delays + 1)
        start_name = "veval_d%d" % (self.delays + 1)
        if pending in self.ports or pending in self.generated or start_name in self.ports:
            raise Unsupported("weak until helper name collides with a product port or helper")
        start = self.delay_reg("!(%s)" % guard, 1)
        self.generated.add(pending)
        active = "(%s || %s)" % (pending, start)
        self.decls.append("  reg %s; initial %s = 1'b0;" % (pending, pending))
        self.decls.append("  always @(posedge clk) %s <= %s && !(%s);" %
                          (pending, active, right))
        return {"guard": "veval_started", "expr": "!(%s) || (%s) || (%s)" %
                (active, right, left), "delay": 1}

    def encode(self, body: str) -> dict:
        """body is the text inside `property (...)'."""
        body = body.strip()
        self.used_past = False
        if not body.startswith("@(posedge clk)"):
            raise Unsupported("unexpected clocking event in %r" % body[:40])
        rest = body[len("@(posedge clk)") :].strip()

        # THE ABORT, AND WHY IT IS NOT JUST ANOTHER DISJUNCT.
        #
        # `disable iff (C) BODY' kills an evaluation attempt if C holds at ANY
        # cycle the attempt occupies (1800-2017 16.12.1) -- not only at the
        # cycle it opened.  Until 2026-08-11 the products printed the vendored
        # normalisation of that, `always (C or BODY)', and this encoder
        # therefore latched C once, into the same delay register as the
        # antecedent:
        #
        #     reg veval_d3;
        #     always @(posedge clk) veval_d3 <= ((!rstn) || !antecedent);
        #     always @* if (veval_started) assert ((veval_d3) || (consequent));
        #
        # -- a reset arriving at the CONSEQUENT cycle could not excuse the
        # check, so the wrapper asked something strictly stronger than the SVA
        # sentence, and refutations it produced could be about the extra
        # obligation rather than about the design.  The products now print the
        # abort as it was written and this reads it: C is OR-ed in at every
        # cycle of the window -- the current one, plus one delayed copy per
        # cycle of depth.  For a window of depth 0 that is the single term the
        # old encoding already had, so those wrappers come out byte-identical.
        #
        # THE WINDOW IS KNOWN EXACTLY, which is what makes this faithful
        # rather than approximate: `delay' below is the whole of it.  This
        # translator implements one point-delay depth per property (`always
        # [k:k]', disjuncts at differing depths are refused) and refuses every
        # unbounded operator in FORBIDDEN_IN_LEAF, so an encodable property
        # occupies exactly the cycles [t-k, t] and `k' is in hand.  A shape
        # whose window it could not count would be refused before reaching
        # here, never approximated.
        abort = None
        head = re.match(r"^disable\s+iff\s*\(", rest)
        if head:
            close = balanced_end(rest, head.end() - 1)
            abort = self.expand_past(to_verilog(rest[head.end() : close]))
            rest = rest[close + 1 :].strip()
            if re.search(r"\bdisable\b", rest):
                raise Unsupported(
                    "a second `disable iff' inside the property body: which "
                    "attempt each aborts is not decided here"
                )

        rest = strip_outer_parens(rest)
        # `always P' and a bare Boolean P mean the same obligation here -- a
        # clocked property with no temporal operator holds at every edge.  The
        # products write the first for carried intent and the second for the
        # design's own tie-off constants (`sigma_tie_*').
        if re.match(r"^always\b(?!\s*\[)", rest):
            rest = rest[len("always") :].strip()

        terms = flatten_disjuncts(rest)
        weak = self.weak_until(terms, abort)
        if weak is not None:
            return weak
        plain = [self.expand_past(to_verilog(e)) for kind, _, e in terms if kind == "plain"]
        nexted = [(k, self.expand_past(to_verilog(e))) for kind, k, e in terms if kind == "next"]
        depths = {k for k, _ in nexted}
        if len(depths) > 1:
            raise Unsupported("disjuncts at differing depths %s" % sorted(depths))

        uses_past = self.used_past
        if not nexted:
            # Depth 0: the attempt is one cycle, so "C at the first cycle" and
            # "C at any cycle" are the same term. Written FIRST so that this
            # case is byte-for-byte what the folded `always (C or BODY)' form
            # used to produce -- the fold is exact here and nothing may move.
            terms = ([abort] if abort is not None else []) + plain
            expr = " || ".join("(%s)" % p for p in terms)
            guard = "veval_started" if uses_past else "1'b1"
            return {"guard": guard, "expr": expr, "delay": 0}

        k = depths.pop()
        nxt = " || ".join("(%s)" % e for _, e in nexted)
        if plain:
            held = self.delay_reg("(%s)" % " || ".join("(%s)" % p for p in plain), k)
            expr = "(%s) || (%s)" % (held, nxt)
        else:
            expr = nxt
        if abort is not None:
            # C at the last cycle of the window is `abort' as written; C at
            # each earlier cycle is a delayed copy of it. The chain is built
            # after `held' so the antecedent keeps the register number it has
            # always had.
            terms = [abort] + self.delay_chain("(%s)" % abort, k)
            expr = " || ".join(["(%s)" % t for t in terms] + ["(%s)" % expr])
        return {"guard": "veval_started", "expr": expr, "delay": k}


# ---------------------------------------------------------------------------
# wrapper construction
# ---------------------------------------------------------------------------

# Sized literals first (`2'b10', `6'b010000', `1'h0'), then bare numbers, so
# that what is left is names.
LITERAL_RE = re.compile(r"\d*'[sS]?[bodhBODH][0-9a-fA-FxXzZ?_]+")
NUMBER_RE = re.compile(r"\b\d[\d_]*\b")

# Keep package-qualified expressions intact for the same SV frontend.
# The generated wrapper is read with -noautowire, so unresolved qualified
# names are hard errors rather than silently introduced free wires.
QUALIFIED_NAME_RE = re.compile(
    r"(?<![\w$:.])[A-Za-z_][A-Za-z_0-9$]*\s*::\s*"
    r"[A-Za-z_][A-Za-z_0-9$]*(?![\w$]|\s*::)"
)
NAME_RE = re.compile(r"[A-Za-z_][A-Za-z_0-9$]*")


# A DOTTED NAME, with its bit-selects: `rst.elem',
# `u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode.lcmd_valid'.
DOTTED_NAME_RE = re.compile(
    r"[A-Za-z_][A-Za-z_0-9$]*(?:\s*\[[^\]]*\])*"
    r"(?:\s*\.\s*[A-Za-z_][A-Za-z_0-9$]*(?:\s*\[[^\]]*\])*)+"
)


def dotted_name(expr: str):
    """The first hierarchical name in `expr', or None.

    CHECKED BEFORE undeclared_name AND SEPARATELY FROM IT, because the two
    catch different things and the token scan alone has a hole: it splits
    `rst.elem' into `rst' and `elem', and on a product whose header declares
    both as ports every token is found and the name sails through.  Yosys does
    not split it -- it reads one identifier, implicitly declares it as a free
    wire, and the cell comes back `refuted' about a signal that does not
    exist.  Reproduced by review on `always (rst.elem)'.

    So the shape is refused on sight rather than by lookup.  A hierarchical
    reference into a submodule is outside what this adapter can carry AT ALL:
    yosys does not resolve one before flattening, and there is no set of
    declarations that would make it safe.  Nothing is gained by asking whether
    its parts happen to be declared.
    """
    text = LITERAL_RE.sub(" ", expr)
    match = DOTTED_NAME_RE.search(text)
    return match.group(0) if match else None


def undeclared_name(expr: str, declared):
    """The first name in `expr' the wrapper does not declare, or None.

    THE HOLE THIS CLOSES, found on coral's own backend product.  A transported
    property may be stated over signals INSIDE the instance:

        u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode.lcmd_valid

    The product prints that name relative to the DUT, and the wrapper's ports
    do not carry it.  Handed to yosys, it is not an error: yosys IMPLICITLY
    DECLARES it -- `Warning: Identifier ... is implicitly declared' -- as a
    free one-bit wire nothing drives.  The assertion is then about that free
    wire and not about the design at all, and the cell comes back `proved' or
    `refuted' with equal authority and equal meaninglessness.  A warning in a
    solver log is not a verdict qualifier; the cell has to stop.

    Refused rather than repaired.  Prefixing the instance (`u_dut.<name>')
    would be a hierarchical reference into a submodule, which yosys does not
    resolve before flattening and which would silently change what is being
    asked.  Stating the limit is the honest move: this adapter can only carry
    a property written over the product's own boundary.
    """
    text = LITERAL_RE.sub(" ", expr)
    text = NUMBER_RE.sub(" ", text)
    text = QUALIFIED_NAME_RE.sub(" ", text)
    # Explicit SV signing casts have no value identifier at the keyword.
    # Their operands remain subject to the ordinary declared-name guard.
    text = re.sub(r"(?<![$.\w])(?:signed|unsigned)\s*'\s*(?=\()", " ", text)
    for match in NAME_RE.finditer(text):
        if match.group(0) not in declared:
            return match.group(0)
    return None



# A DERIVED PREMISE, as prove/Environment.cpp renders it for a reader.
#
#   queue_capacity_i <= 4'b1000 (the parent drives it through a clamp)
#   stall == 1'h0 (the design's own tie-off)
#
# The clamp form is REAL and live: coral's own product carries the first line
# verbatim.  It reaches the product as a COMMENT and nowhere else -- unlike a
# tie-off, which the product also writes out as a `sigma_tie_*' assume
# statement the encoder already sees -- so a wrapper built from the property
# statements alone stands on a WEAKER premise set than the in-process attempt
# did.  A proof under weaker premises is still a proof; a REFUTATION under
# weaker premises is a counterexample that may violate the missing premise,
# and the premise audit cannot catch what was never made a witness.  So the
# line is parsed into an assume and a witness, and anything that does not match
# this shape refuses the cell (M-09: the premise set must equal the in-process
# run's, or the cell answers a different question).
DERIVED_PREMISE_RE = re.compile(
    r"^(\w+)\s*(==|<=|>=|<|>)\s*(\S+)\s*\(the (?:design's own tie-off|parent "
    r"drives it through a clamp)\)$"
)


def derived_premises(product: dict):
    """The product's `premise:' lines as (label, verilog) assume terms.

    The reset contract is NOT here: it is an INITIAL-instant fact and becomes
    the veval_started gadget, not an always-assume.  Everything else must match
    the shape above or the cell is refused by name.
    """
    out = []
    for index, line in enumerate(product["premises"]):
        if RESET_PREMISE_MARK in line:
            continue
        m = DERIVED_PREMISE_RE.match(line.strip())
        if not m:
            raise Unsupported(
                "derived premise %r is not in the checked shape; encoding the "
                "cell without it would answer a weaker question" % line
            )
        port, op, value = m.group(1), m.group(2), m.group(3)
        if port not in product["ports"]:
            raise Unsupported(
                "derived premise %r names %r, which is not a port of the "
                "product's header" % (line, port)
            )
        out.append(("derived_premise_%d" % index, "%s %s %s" % (port, op, value)))
    return out


def detect_reset(product: dict):
    if not any(RESET_PREMISE_MARK in p for p in product["premises"]):
        return None
    for name, polarity in RESET_PORTS:
        if name in product["ports"] and product["ports"][name] == 1:
            held = "!%s" % name if polarity == "active-low" else name
            return {"port": name, "polarity": polarity, "assume": "veval_started || %s" % held}
    raise Unsupported("reset premise stated but no reset port found in the product header")


def native_sva_encode(enc, body, product, directory, request):
    """Invoke the typed native compiler; this is only process/file plumbing."""
    # hw-cbmc's property parser discards event controls. Retain the existing
    # single-domain entry contract before invoking it, including nested clocks.
    if not body.startswith("@(posedge clk)") or "@" in body[len("@(posedge clk)"):]:
        raise Unsupported("native SVA requires exactly the declared @(posedge clk) sampling event")
    directory.mkdir(parents=True, exist_ok=True)
    ports = []
    for name, width in product["ports"].items():
        # Observation outputs may retain a nonzero or ascending packed range.
        declaration = re.search(r"(?m)^\s*(?:wire|input|output|inout)\s+(?:(?:logic|wire|reg)\s+)?(signed\s+)?(\[[^\]]+\])?\s*" +
                                re.escape(name) + r"\s*[,;]?$", product["prelude"])
        rng = declaration.group(2) if declaration else ("[%d:0]" % (width - 1) if width > 1 else "")
        ports.append("input %s%s %s" % ("signed " if name in product.get("signed_ports", ()) else "", rng or "", name))
    source = directory / "input.sv"
    source.write_text("module consflow_sva_input(\n" + ",\n".join(ports) +
                      ");\n p: assert property (" + body + ");\nendmodule\n")
    helper = os.environ.get("CONSFLOW_SVA_MONITOR") or str(
        Path(__file__).resolve().parent.parent / "build" / "consflow_sva_monitor")
    prefix = "veval_sva_%d" % len(enc.generated)
    command = [helper, str(source), "--top", "consflow_sva_input", "--prefix", prefix,
               "--out", str(directory)]
    cap = budget_remaining(request)
    if cap is not None and cap <= 0:
        raise Interrupted("native SVA compilation exhausted attempt budget")
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                               preexec_fn=child_limits_factory(request.get("address_space_bytes", 0),
                                                               bool(request.get("supervised")),
                                                               process_session_owned(request)))
    try:
        stdout, _ = process.communicate(timeout=cap)
    except subprocess.TimeoutExpired as exc:
        cancel_stage(process, request, process_session_owned(request))
        raise Interrupted("native SVA compilation exhausted attempt budget") from exc
    (directory / "compiler.log").write_text(stdout)
    if process.returncode:
        if process.returncode != 1:
            raise RuntimeError("native SVA compiler failed (exit %d): %s" % (process.returncode, stdout.strip()[-1000:]))
        raise Unsupported("native SVA compiler: " + stdout.strip()[-1000:])
    fields = {}
    for line in (directory / "monitor.tsv").read_text().splitlines():
        key, value = line.split("\t", 1)
        if key == "generated":
            enc.generated.add(value)
        else:
            fields[key] = value
    enc.decls.append((directory / "monitor.v").read_text())
    return dict(fields, delay=int(fields["delay"]))


def build_wrapper(product: dict, targets, *, native_dir=None, request=None) -> dict:
    """One wrapper: the product's instantiation, its assumes, the given asserts."""
    enc = Encoder(product["ports"], product.get("signed_ports", ()))
    reset = detect_reset(product)
    derived = derived_premises(product)
    stmts, premise_wires, kept, dropped, liveness = [], [], [], [], []

    if reset:
        premise_wires.append(("reset_contract_power_on", reset["assume"]))
    for label, term in derived:
        stmts.append("  // %s (derived premise)\n  always @* assume (%s);"
                     % (label, term))
        premise_wires.append((label, term))

    # WHAT THE WRAPPER ACTUALLY DECLARES. A term may stand on the product's own
    # ports, on the reset gadget, and on the registers the encoder itself
    # declares -- nothing else. See undeclared_name().
    declared = set(product["ports"]) | {"veval_started"}

    for block in product["blocks"]:
        label, kind = block["label"], block["kind"]
        if kind == "assert" and label not in targets:
            continue
        try:
            saved = (list(enc.decls), dict(enc.past), enc.delays, enc.used_past, set(enc.generated))
            try:
                code = enc.encode(block["body"])
            except Unsupported:
                if native_dir is None:
                    raise
                enc.decls, enc.past, enc.delays, enc.used_past, enc.generated = saved
                code = native_sva_encode(enc, block["body"], product,
                                         native_dir / label, request or {})
            hierarchical = dotted_name(code["expr"])
            if hierarchical is not None:
                raise Unsupported(
                    "the property is stated over the hierarchical name %r, "
                    "which reaches inside the instance -- yosys reads it as "
                    "ONE implicitly declared free wire (its components being "
                    "declared ports changes nothing), so the cell would "
                    "answer about that wire instead of about the design"
                    % hierarchical
                )
            offender = undeclared_name(code["expr"], declared | enc.generated)
            if offender is not None:
                raise Unsupported(
                    "the property is stated over %r, which the product's "
                    "wrapper does not declare -- yosys would implicitly "
                    "declare it as a free wire and the cell would answer "
                    "about that instead of about the design" % offender
                )
        except Unsupported as exc:
            if kind == "assume":
                # An assume we cannot encode would silently weaken the premise
                # set; that is exactly the M-09 failure, so refuse the cell.
                raise Unsupported("assume %s not encodable: %s" % (label, exc))
            dropped.append({"label": label, "reason": str(exc)})
            continue
        op = "assert" if kind == "assert" else "assume"
        if code.get("mode") == "live":
            if kind == "assume":
                raise Unsupported("unbounded environmental fairness requires a fairness-aware reduction")
            liveness.append(label)
        stmts.append(
            "  // %s (%s)\n  always @* if (%s) %s (%s);"
            % (label, kind, code["guard"], op,
               "s_eventually " + code["expr"] if code.get("mode") == "live" else code["expr"])
        )
        kept.append({"label": label, "kind": kind, "delay": code["delay"]})
        if kind == "assume":
            premise_wires.append((label, "!(%s) || (%s)" % (code["guard"], code["expr"])))

    lines = [product["prelude"].rstrip(), ""]
    # Temporal sampling age exists independently of a reset contract. Without
    # this declaration a reset-free delayed property compiled veval_started
    # as an arbitrary implicit wire and could fail at time zero.
    sampling_started = bool(reset) or any("veval_started" in stmt for stmt in stmts)
    if sampling_started:
        lines += [
            "  // sampling starts after the first clock edge",
            "  reg veval_started; initial veval_started = 1'b0;",
            "  always @(posedge clk) veval_started <= 1'b1;",
        ]
    if reset:
        lines += ["  // reset contract, carried by the product as a `premise:' line only",
                  "  always @* assume (%s);" % reset["assume"]]
    if sampling_started:
        lines.append("")
    lines += enc.decls
    lines.append("")
    lines += stmts
    lines.append("")
    lines.append("  // premise witnesses: each must be 1 in every timeframe of any")
    lines.append("  // counterexample, or the engine answered a weaker question.")
    for i, (label, expr) in enumerate(premise_wires):
        lines.append("  (* keep *) wire veval_prem_%d = %s;  // %s" % (i, expr, label))
    lines.append("endmodule")
    generated = sorted(enc.generated)
    generated += ["veval_prem_%d" % i for i in range(len(premise_wires))]
    if sampling_started:
        generated.append("veval_started")
    return {
        "text": "\n".join(lines) + "\n",
        # Every signal this wrapper declared that the RTL does not have.
        "generated": sorted(set(generated)),
        "asserts": [k["label"] for k in kept if k["kind"] == "assert"],
        "assumes": [k["label"] for k in kept if k["kind"] == "assume"],
        "dropped_asserts": dropped,
        "derived_premises": [{"label": label, "term": term} for label, term in derived],
        "premise_witnesses": [
            {"index": i, "label": label} for i, (label, _) in enumerate(premise_wires)
        ],
        "reset": reset,
        "liveness": liveness,
    }


# ---------------------------------------------------------------------------
# running one sby stage
# ---------------------------------------------------------------------------


def read_command(design_files, systemverilog: bool, include_paths, defines) -> str:
    """The yosys `read_verilog' line for the design under the product.

    `-sv' mirrors the veval run's own front-end setting rather than being fixed
    here: a benchmark run passes `--verilog' and its netlist is Verilog-2005,
    and asking yosys for SystemVerilog on it would be answering about a
    different parse than the one the in-process attempt made.
    """
    flags = ["-sv"] if systemverilog else []
    for path in include_paths:
        flags.append("-I%s" % path)
    for define in defines:
        flags.append("-D%s" % define)
    return "\n".join(
        "read_verilog %s" % " ".join(flags + [f]) if flags else "read_verilog %s" % f
        for f in design_files
    )


def exact_yosys_identifier(mode, name, wires=()):
    """Delegate identifier validation/rendering to the native boundary."""
    helper = os.environ.get("CONSFLOW_YOSYS_IDENTIFIER") or str(
        Path(__file__).resolve().parent.parent / "build" / "consflow_yosys_identifier")
    try:
        result = subprocess.run([helper, mode, name or "", *wires], capture_output=True,
                                text=True, timeout=5, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise Unsupported("native Yosys identifier helper unavailable: " + str(exc)) from exc
    if result.returncode:
        raise Unsupported("observation DUT identifier unsupported: " + result.stderr.strip())
    return result.stdout.rstrip("\n").splitlines()


def expose_nested_observations(product, request, cell_dir, module, observations, labels=None, arrays=False):
    """Compile, route actual hierarchy outputs, then compile/read back JSON."""
    from observation_binding import BindingError, instrument, verify_readback, route_rtlil
    before_path = cell_dir / "observation-before.json"
    expected_path = cell_dir / "observation-routed.json"
    after_path = cell_dir / "observation-after.json"
    design_path = cell_dir / "observation-design.v"
    before_il = cell_dir / "observation-before.il"
    routed_il = cell_dir / "observation-routed.il"
    oss_bin = request.get("oss_cad_bin") or str(DEFAULT_OSS_CAD_BIN)
    executable = shutil.which("yosys", path=oss_bin + os.pathsep + os.environ.get("PATH", ""))
    if executable is None:
        raise Unsupported("nested observation compilation requires yosys")
    preprocess = {"scope": "all phases share the attempt absolute deadline and RLIMIT_AS",
                  "address_space_bytes": request.get("address_space_bytes", 0), "phases": []}
    def phase(name, source=None, native=None):
        remaining = budget_remaining(request)
        cap = remaining if remaining is not None else request.get("wall_limit_s")
        if cap is not None and cap <= 0:
            raise Interrupted("nested observation preprocessing")
        script = cell_dir / (name + ".ys")
        if source is not None:
            script.write_text(source)
        time_path = cell_dir / (name + ".time")
        command = ["/usr/bin/time", "-v", "-o", str(time_path)] + (native or [executable, "-Q", "-T", "-s", str(script)])
        row = {"phase": name, "command": command, "script_sha256": sha256(script) if source is not None else None,
               "remaining_at_start_s": remaining, "wall_limit_s": cap,
               "address_space_bytes": preprocess["address_space_bytes"], "time_file": str(time_path)}
        preprocess["phases"].append(row)
        atomic_json(cell_dir / "observation-preprocess.json", preprocess)
        started = time.monotonic()
        supervised = bool(request.get("supervised"))
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, preexec_fn=child_limits_factory(
                                       preprocess["address_space_bytes"], supervised,
                                       process_session_owned(request)))
        try:
            stdout, _ = process.communicate(timeout=cap)
        except subprocess.TimeoutExpired as exc:
            _, reaped = cancel_stage(process, request, process_session_owned(request))
            row.update(status="budget-hit", wall_s=time.monotonic() - started, reaped=reaped)
            atomic_json(cell_dir / "observation-preprocess.json", preprocess)
            raise Interrupted("nested observation compilation exhausted attempt budget") from exc
        (cell_dir / (name + ".stdout")).write_text(stdout)
        row.update(status="completed", exit_code=process.returncode,
                   wall_s=time.monotonic() - started, peak=parse_time_file(time_path))
        atomic_json(cell_dir / "observation-preprocess.json", preprocess)
        if process.returncode:
            raise Unsupported("nested observation compilation failed; see " + name + ".stdout")
    source = read_command(request["design_files"], bool(request.get("systemverilog", True)),
                          request.get("include_paths", []), request.get("defines", []))
    phase("observation-read", source + "\nhierarchy -check -top %s\nproc\nwrite_json %s\nwrite_rtlil %s\n" % (module, before_path, before_il))
    array_audit = None
    try:
        if arrays:
            # The native helper owns typed index interpretation and exact
            # element binding. Python only invokes its two compiled phases.
            array_dir = cell_dir / "array-observation"
            array_dir.mkdir(exist_ok=True)
            array_request = array_dir / "request.json"
            atomic_json(array_request, dict(module=module, instance=product["instance"],
                observations=observations, bodies=[block for block in product["blocks"]
                    if block["kind"] == "assume" or labels is None or block["label"] in labels]))
            helper = os.environ.get("CONSFLOW_ARRAY_OBSERVATION") or str(
                Path(__file__).resolve().parent.parent / "build" / "consflow_array_observation")
            plan_dir, bind_dir = array_dir / "plan", array_dir / "bind"
            phase("array-plan", native=[helper, "--action", "plan", "--input", str(array_request),
                  "--before", str(before_path), "--out-dir", str(plan_dir)])
            mapped_json, mapped_il = array_dir / "mapped.json", array_dir / "mapped.il"
            phase("array-memory-map", "read_rtlil %s\nscript %s\nwrite_json %s\nwrite_rtlil %s\n" % (
                before_il, plan_dir / "memory-map.ys", mapped_json, mapped_il))
            phase("array-bind", native=[helper, "--action", "bind", "--input", str(array_request),
                  "--before", str(mapped_json), "--rtlil", str(mapped_il), "--out-dir", str(bind_dir)])
            binding = json.loads((bind_dir / "binding.json").read_text())
            alias_readback = array_dir / "readback.json"
            phase("array-readback", "read_rtlil %s\nwrite_json %s\n" % (bind_dir / "routed.il", alias_readback))
            alias_maps = verify_readback(json.loads((bind_dir / "expected.json").read_text()),
                                         json.loads(alias_readback.read_text()))
            rewritten = {block["label"]: block["body"] for block in binding["bodies"]}
            for block in product["blocks"]:
                if block["label"] in rewritten:
                    block["body"] = rewritten[block["label"]]
            product["observations"] = [item for item in observations
                if item.get("schema") != "consflow-observation/2"] + binding["observations"]
            observations = selected_observations(product, labels)
            validate_observation_identity(product, module, observations)
            array_audit = dict(plan=str(plan_dir / "plan.json"), binding=str(bind_dir / "binding.json"),
                original_before=str(before_path), original_rtlil=str(before_il),
                mapped=str(mapped_json), mapped_rtlil=str(mapped_il),
                alias_readback=str(alias_readback), alias_bit_bijections=alias_maps,
                transformation="Yosys memory_map for selected memories, followed by read-only element aliases")
            before_path, before_il = alias_readback, bind_dir / "routed.il"
        before = json.loads(before_path.read_text())
        expected, routing = instrument(before, module, observations)
        atomic_json(expected_path, expected)
        routed_il.write_text(route_rtlil(before_il.read_text(), before, expected, routing["additions"]))
        phase("observation-route", "read_rtlil %s\nhierarchy -check -top %s\nwrite_json %s\nwrite_verilog -noattr %s\n" % (
            routed_il, module, after_path, design_path))
        maps = verify_readback(expected, json.loads(after_path.read_text()))
    except BindingError as exc:
        raise Unsupported(str(exc)) from exc
    if budget_remaining(request) is not None and budget_remaining(request) <= 0:
        raise Interrupted("nested observation JSON audit exhausted attempt budget")
    declarations, connections = [], []
    for index, item in enumerate(routing["mapping"]):
        alias, actual = "veval_observe_%d" % index, item["actual"]
        if alias in product["ports"] or re.search(r"\b%s\b" % alias, product["prelude"]):
            raise Unsupported("observation alias collides with wrapper: " + alias)
        lo = actual["offset"]; hi = lo + actual["width"] - 1
        left, right = (lo, hi) if actual["increasing"] else (hi, lo)
        rng = " [%d:%d]" % (left, right) if actual["width"] > 1 or lo else ""
        declarations.append("  wire%s%s %s;" % (" signed" if actual["signed"] else "", rng, alias))
        connections.append(".%s(%s)" % (item["output"], alias))
        product["ports"][alias] = actual["width"]
        if actual["signed"]:
            product["signed_ports"].add(alias)
        for block in product["blocks"]:
            block["body"] = replace_observation_reference(block["body"], item["reference"], alias)
        item["alias"] = alias
    instances = list(re.finditer(r"(?m)^\s*\\?%s\s+u_dut\s*\(" % re.escape(module), product["prelude"]))
    if len(instances) != 1:
        raise Unsupported("nested observation DUT instance is absent or ambiguous")
    inst = instances[0]
    close = balanced_end(product["prelude"], inst.end() - 1)
    if connections:
        product["prelude"] = (product["prelude"][:inst.start()] + "\n".join(declarations) + "\n" +
            product["prelude"][inst.start():close] + ",\n    " + ",\n    ".join(connections) + product["prelude"][close:])
    audit = dict(routing, schema="consflow-observation-audit/2", module=module,
                 instance=product["instance"], preprocess=preprocess,
                 original_json_rtlil_wire_types="all original named wires: exact width/signed/offset/upto coverage",
                 json_bit_bijections_by_module=maps,
                 preserved="every original module wire/type/port/cell/state/parameter/connection; only enumerated output chains added")
    if array_audit is not None:
        audit["array_binding"] = array_audit
        audit["preserved"] = "after selected native memory_map: all mapped wires/cells/state/connections; only element aliases and output chains added"
    for key, path in (("before", before_path), ("routed", expected_path), ("before_rtlil", before_il),
                      ("routed_rtlil", routed_il), ("after", after_path), ("design", design_path)):
        audit[key], audit[key + "_sha256"] = str(path), sha256(path)
    atomic_json(cell_dir / "observation-audit.json", audit)
    return audit



def replace_observation_reference(body, reference, alias):
    return re.sub(r"(?<![\w.$])%s(?![\w.$])" % re.escape(reference), alias, body)


def needed_observation_references(body):
    """Whole typed references; terminal selects stay in the original body."""
    needed = set()
    for token in DOTTED_NAME_RE.findall(LITERAL_RE.sub(" ", body)):
        if not token.startswith("u_dut."):
            continue
        # Instance indices must be static decimal tokens. Only terminal leaf
        # selects can be arbitrary expressions already handled by translation.
        match = re.fullmatch(
            r"(?P<whole>u_dut\.(?:[A-Za-z_][\w$]*(?:\[[0-9]+\])?\.)*[A-Za-z_][\w$]*)"
            r"(?:\s*\[[^\]]*\])*", token)
        if match is None:
            raise Unsupported("dynamic/unsupported internal observation reference: " + token)
        needed.add(match.group("whole"))
    return needed


def selected_observations(product, labels):
    observations = product.get("observations", [])
    if labels is not None:
        # Exact hierarchical lexical tokens from the selected assertion and
        # every source assumption, including guards/$past operands. Other
        # assertions in the product are not compiled by this attempt.
        needed = set()
        for block in product["blocks"]:
            if block["kind"] == "assume" or block["label"] in labels:
                needed.update(needed_observation_references(block["body"]))
        references = [item.get("reference") for item in observations]
        if any(references.count(name) != 1 for name in needed):
            raise Unsupported("needed internal reference has no unique typed observation mapping")
        observations = [item for item in observations if item.get("reference") in needed]
    return observations


def validate_observation_identity(product, module, observations):
    names = set()
    for item in observations:
        relative = item.get("relative", "")
        if (item.get("schema") != "consflow-observation/1" or
                item.get("module") != module or
                item.get("instance") != product["instance"] or
                item.get("symbol") != "Verilog::$root." + product["instance"] + "." + relative or
                item.get("reference") != "u_dut." + relative):
            raise Unsupported("observation identity disagrees with actual product instance/module")
        if not re.fullmatch(r"(?:[A-Za-z_][\w$]*(?:\[[0-9]+\])?\.)*[A-Za-z_][\w$]*", relative):
            raise Unsupported("dynamic/unsupported observation object: " + relative)
        if relative in names or relative in product["ports"]:
            raise Unsupported("observation object duplicated or a wrapper port: " + relative)
        names.add(relative)
    return names


def expose_observations(product, request, cell_dir, labels=None):
    """Add read-only DUT outputs, checking the actual compiled objects first.

    This is instrumentation, not a port-binding approximation. No driver is
    cut and no input is created. Before/after JSON contains identical cells,
    original wire bits and original ports. Only the selected output ports
    change. Unsupported nested objects are never matched by a basename.
    """
    observations = product.get("observations", [])
    if any(item.get("schema") == "consflow-observation/2" for item in observations):
        match = re.search(r"^// module:\s+(\S+)", product["prelude"], re.M)
        module = exact_yosys_identifier("module", match.group(1) if match else None)[0]
        return expose_nested_observations(product, request, cell_dir, module, observations,
                                          labels=labels, arrays=True)
    observations = selected_observations(product, labels)
    if not observations:
        return None
    module_match = re.search(r"^// module:\s+(\S+)", product["prelude"], re.M)
    module = module_match.group(1) if module_match else None
    flat_names = sorted(item.get("relative", "") for item in observations)
    if any("." in name for name in flat_names):
        flat_names = []
    tokens = exact_yosys_identifier("module", module, flat_names)
    module, wire_tokens = tokens[0], tokens[1:]
    names = validate_observation_identity(product, module, observations)
    if any("." in item["relative"] for item in observations):
        return expose_nested_observations(product, request, cell_dir, module, observations)
    # Use exact module lookup, then simple wire patterns in that exact scope.
    # Specialized module brackets must never enter the selection glob grammar.
    before_path, after_path = cell_dir / "observation-before.json", cell_dir / "observation-after.json"
    design_path = cell_dir / "observation-design.v"
    command = read_command(request["design_files"], bool(request.get("systemverilog", True)),
                           request.get("include_paths", []), request.get("defines", []))
    command += "\nhierarchy -check -top %s\nproc\nwrite_json %s\n" % (module, before_path)
    command += "select -clear\nselect -module %s\nselect %s\nexpose\nselect -clear\n" % (
        module, " ".join(wire_tokens))
    command += "write_json %s\nwrite_verilog -noattr %s\n" % (after_path, design_path)
    script = cell_dir / "observation.ys"
    script.write_text(command)
    oss_bin = request.get("oss_cad_bin") or str(DEFAULT_OSS_CAD_BIN)
    executable = shutil.which("yosys", path=oss_bin + os.pathsep + os.environ.get("PATH", ""))
    if executable is None:
        raise Unsupported("read-only observation compilation requires yosys")
    remaining = budget_remaining(request)
    cap = remaining if remaining is not None else request.get("wall_limit_s")
    if cap is not None and cap <= 0:
        raise Interrupted("observation compilation")
    time_path = cell_dir / "observation.time"
    started = time.monotonic()
    preprocess = {"command": ["/usr/bin/time", "-v", "-o", str(time_path), executable, "-Q", "-T", "-s", str(script)],
                  "remaining_at_start_s": remaining, "wall_limit_s": cap,
                  "address_space_bytes": request.get("address_space_bytes", 0),
                  "time_file": str(time_path)}
    atomic_json(cell_dir / "observation-preprocess.json", preprocess)
    supervised = bool(request.get("supervised"))
    proc = subprocess.Popen(preprocess["command"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, preexec_fn=child_limits_factory(
                                request.get("address_space_bytes", 0), supervised,
                                process_session_owned(request)))
    try:
        stdout, _ = proc.communicate(timeout=cap)
    except subprocess.TimeoutExpired as exc:
        _, reaped = cancel_stage(proc, request, process_session_owned(request))
        preprocess.update(status="budget-hit", wall_s=time.monotonic() - started, reaped=reaped)
        atomic_json(cell_dir / "observation-preprocess.json", preprocess)
        raise Interrupted("observation compilation exhausted attempt budget") from exc
    preprocess.update(status="completed", exit_code=proc.returncode, wall_s=time.monotonic() - started,
                      peak=parse_time_file(time_path))
    atomic_json(cell_dir / "observation-preprocess.json", preprocess)
    (cell_dir / "observation.stdout").write_text(stdout)
    if proc.returncode:
        raise Unsupported("observation compilation failed; see observation.stdout")
    before_modules = json.loads(before_path.read_text())["modules"]
    after_modules = json.loads(after_path.read_text())["modules"]
    before = before_modules.get(module)
    after = after_modules.get(module)
    if before is None or after is None:
        raise Unsupported("observation selected module missing from compiled design")
    if set(before_modules) != set(after_modules) or any(
            before_modules[name] != after_modules[name] for name in before_modules if name != module):
        raise Unsupported("observation instrumentation changed another compiled module")
    # JSON's bit numbers are serialization-local: new ports change their
    # enumeration order. Recover one consistent bijection from every named
    # original wire; never compare these numeric IDs as stable identities.
    bit_map, inverse = {}, {}
    for name, wire in before["netnames"].items():
        other = after["netnames"].get(name, {})
        if (len(wire["bits"]) != len(other.get("bits", [])) or
                any(wire.get(key) != other.get(key) for key in ("signed", "offset", "upto"))):
            raise Unsupported("observation instrumentation changed original wire " + name)
        for old, new in zip(wire["bits"], other["bits"]):
            if isinstance(old, str) or isinstance(new, str):
                if old != new:
                    raise Unsupported("observation instrumentation changed a constant bit")
            elif bit_map.get(old, new) != new or inverse.get(new, old) != old:
                raise Unsupported("observation instrumentation changed original bit alias/order")
            else:
                bit_map[old], inverse[new] = new, old
    def remap(bits):
        try:
            return [bit_map[bit] if isinstance(bit, int) else bit for bit in bits]
        except KeyError as exc:
            raise Unsupported("observation cell has an unaccounted original bit") from exc
    if set(before["cells"]) != set(after["cells"]):
        raise Unsupported("observation instrumentation changed original cell set")
    for name, cell in before["cells"].items():
        mapped = dict(cell, connections={p: remap(bits) for p, bits in cell["connections"].items()})
        if mapped != after["cells"][name]:
            raise Unsupported("observation instrumentation changed original driver/state cell " + name)
    for name, port in before["ports"].items():
        if after["ports"].get(name) != dict(port, bits=remap(port["bits"])):
            raise Unsupported("observation instrumentation changed original port " + name)
    if set(after["ports"]) - set(before["ports"]) != names:
        raise Unsupported("observation instrumentation did not add exactly the selected outputs")
    driven = {bit for port in before["ports"].values() if port["direction"] == "input"
              for bit in port["bits"]}
    for cell in before["cells"].values():
        for port, direction in cell.get("port_directions", {}).items():
            if direction == "output":
                driven.update(cell["connections"][port])
    mappings, declarations, connections = [], [], []
    for index, item in enumerate(observations):
        name = item["relative"]
        wire = before["netnames"].get(name)
        if wire is None or name in before["ports"]:
            raise Unsupported("observation is not a real internal object: " + name)
        if any(isinstance(bit, int) and bit not in driven for bit in wire["bits"]):
            raise Unsupported("observation has an undriven original bit: " + name)
        actual = {"width": len(wire["bits"]), "signed": bool(wire.get("signed", 0)),
                  "offset": wire.get("offset", 0), "increasing": bool(wire.get("upto", 0))}
        if any(item.get(key) != value for key, value in actual.items()):
            raise Unsupported("observation elaborated type/range disagrees with compiled object: " + name)
        for parameter, value in item.get("parameters", {}).items():
            bits = before.get("parameter_default_values", {}).get(parameter)
            if bits is None:
                raise Unsupported("observation instance parameter cannot be verified in compiled module: " + parameter)
            if not re.fullmatch(r"[01]+", bits) or int(bits, 2) != int(value) % (1 << len(bits)):
                raise Unsupported("observation module parameter differs from actual instance: " + parameter)
        added = after["ports"].get(name, {})
        if added.get("direction") != "output" or added.get("bits") != remap(wire["bits"]):
            raise Unsupported("observation output is not connected to original object bits: " + name)
        alias = "veval_observe_%d" % index
        if alias in product["ports"] or re.search(r"\b%s\b" % alias, product["prelude"]):
            raise Unsupported("observation alias collides with existing wrapper declaration")
        lo = actual["offset"]; hi = lo + actual["width"] - 1
        left, right = (lo, hi) if actual["increasing"] else (hi, lo)
        rng = " [%d:%d]" % (left, right) if actual["width"] > 1 or lo else ""
        declarations.append("  wire%s%s %s;" % (" signed" if actual["signed"] else "", rng, alias))
        connections.append(".%s(%s)" % (name, alias))
        product["ports"][alias] = actual["width"]
        if actual["signed"]:
            product["signed_ports"].add(alias)
        for block in product["blocks"]:
            block["body"] = replace_observation_reference(block["body"], item["reference"], alias)
        mappings.append(dict(item, alias=alias, actual=actual, before_bits=wire["bits"], after_bits=added["bits"]))
    inst = re.search(r"(?m)^\s*\\?%s\s+u_dut\s*\(" % re.escape(module), product["prelude"])
    if inst is None:
        raise Unsupported("observation DUT instantiation is absent or ambiguous")
    close = balanced_end(product["prelude"], inst.end() - 1)
    product["prelude"] = (product["prelude"][:inst.start()] + "\n".join(declarations) + "\n" +
        product["prelude"][inst.start():close] + ",\n    " + ",\n    ".join(connections) +
        product["prelude"][close:])
    audit = {"schema": "consflow-observation-audit/1", "module": module,
             "instance": product["instance"], "mapping": mappings,
             "preprocess": preprocess,
             "json_bit_bijection": bit_map,
             "json_bit_bijection_scope": module,
             "unchanged_other_modules": sorted(name for name in before_modules if name != module),
             "preserved": "all original target-module cells, wire bits/types/ranges, and ports; other modules unchanged; added only outputs",
             "script": str(script), "script_sha256": sha256(script),
             "before": str(before_path), "before_sha256": sha256(before_path),
             "after": str(after_path), "after_sha256": sha256(after_path),
             "design": str(design_path), "design_sha256": sha256(design_path)}
    atomic_json(cell_dir / "observation-audit.json", audit)
    return audit


# The `[engines]' line, and the two shapes it has.
#
#   smtbmc <solver>   a bounded/inductive SMT run through yosys-smtbmc, with
#                     the solver named. boolector is the default and the one
#                     every published escalation used.
#   abc <mode>        a bit-level engine -- `abc pdr' is PDR/IC3, unbounded.
#                     Found through yosys's own bundled `yosys-abc'.
#
# Read from the request rather than fixed here (SPEC-engine-adapter S2), and
# defaulted to the published value so a caller that does not set it -- every
# existing one, including src/prove/SbyEngine.cpp -- gets the run it got
# before, byte for byte.
DEFAULT_ENGINES = "smtbmc boolector"


def write_sby(cell_dir: Path, module: str, read_design: str, stage,
              wall_limit_s, engines: str = DEFAULT_ENGINES, liveness=False) -> Path:
    name, mode, depth = stage[0], stage[1], stage[2]
    path = cell_dir / (name + ".sby")
    # NO CAP IS A STATE, not a number. When the Job sets neither a stage cap
    # nor a total limit there is nothing to write here, and a `timeout' line
    # with an invented value would be a policy this file made up. Every
    # existing caller passes an integer, so their .sby text is unchanged.
    timeout_line = "" if wall_limit_s is None else "timeout %d\n" % wall_limit_s
    # Split only parallel muxes in word-level SCCs before classifying feedback.
    # A vector carry selector can tie otherwise acyclic lanes into a cell-level
    # SCC. Yosys' native splitcells preserves each bit's selector and data; it
    # adds no assumption or state. Genuine mux feedback still reaches the
    # existing same-frame relation checker, under this task's original budget.
    # The helper dispatches an empty script for an acyclic graph; full snapshots
    # and strict readback are needed only when there are actual cycle cells.
    if not re.fullmatch(r"/[A-Za-z0-9_./+\-]+", sys.executable):
        raise Unsupported("unsupported interpreter path for Yosys relation handoff")
    relation_script = (
        "select -assert-none a:veval_relation_component\n"
        "scc -select\n"
        "select -write veval_word_scc-before.txt\n"
        "select %% t:$pmux %%i\n"
        "select -write veval_word_scc-pmux.txt\n"
        "splitcells\n"
        "select -clear\n"
        "scc -set_attr veval_relation_component {} -select\n"
        "select -write veval_relation-members.txt\n"
        "select *\n"
        "exec -expect-return 0 -- %s -E relational_mux.py dispatch\n"
        "script veval_relation-handoff.ys\n" % sys.executable)
    live_script = ""
    if liveness:
        plugin = os.environ.get("CONSFLOW_LIVE2SAFETY") or str(
            Path(__file__).resolve().parent.parent / "build" / "consflow_live2safety.so")
        live_script = ("plugin -i %s\nchformal -lower\nasync2sync\ndffunmap\nmemory_map\n"
                       "consflow_live2safety clk veval_live-audit.tsv\n" % plugin)
    path.write_text(
        "[options]\n"
        "mode %s\n"
        "depth %d\n"
        "%s\n"
        "[engines]\n"
        "%s\n\n"
        "[script]\n"
        "%s\n"
        "read_verilog -sv -formal -noautowire top.v\n"
        "prep -top %s -flatten\n"
        "%s\n"
        "[files]\n"
        "%s\n"
        "relational_mux.py %s\n"
        "observation_binding.py %s\n" % (
            mode, depth, timeout_line, engines, read_design, module,
            relation_script + live_script, cell_dir / "top.v",
            Path(__file__).with_name("relational_mux.py"),
            Path(__file__).with_name("observation_binding.py"))
    )
    return path


def process_session_owned(request: dict) -> bool:
    """Whether the caller owns this child's session independently of budget."""
    return bool(request.get("supervised") or request.get("process_supervised"))


def child_limits_factory(address_space_bytes: int, supervised: bool = False,
                         process_supervised: bool = False):
    """RLIMIT_AS always; a new session only when nobody else owns this tree.

    UNDER SUPERVISION THIS FILE DOES NOT CALL setsid. The adapter already
    started this process with `start_new_session=True', so the helper is the
    session leader and every descendant inherits its session id; cancelling
    the attempt is then one scan of /proc for that id. Calling setsid here
    would put sby in a session of its own, which is the structure report 0.2
    photographed and review R2 is about: killpg on the top process left both
    yosys-smtbmc processes and both solvers alive.

    `process_supervised` also inherits the caller's session, but deliberately
    does not change stage budgeting; it is used by the legacy C++ caller to
    keep process ownership separate from the `supervised` budget policy.
    """

    def child_limits() -> None:
        if not (supervised or process_supervised):
            os.setsid()
        if address_space_bytes > 0:
            resource.setrlimit(resource.RLIMIT_AS, (address_space_bytes,) * 2)

    return child_limits


def parse_time_file(path: Path) -> dict:
    out = {"peak_rss_kb": None, "gnu_time_wall": None, "gnu_time_exit_status": None}
    if not path.exists():
        return out
    for line in path.read_text(errors="replace").splitlines():
        if "Maximum resident set size (kbytes):" in line:
            out["peak_rss_kb"] = int(line.rsplit(":", 1)[1].strip())
        elif "Elapsed (wall clock) time" in line:
            out["gnu_time_wall"] = line.rsplit(": ", 1)[1].strip()
        elif "Exit status:" in line:
            out["gnu_time_exit_status"] = int(line.rsplit(":", 1)[1].strip())
    return out


def engine_detail(output: str, mode: str, depth: int,
                  engines: str = DEFAULT_ENGINES) -> dict:
    detail = {"mode": mode, "depth": depth, "engine": engines}
    # TWO FACTS THE VERDICT GRAMMAR NEEDS, kept apart from the words they are
    # read out of. `induction' ends up as `pass' when the summary line
    # arrives, which overwrites the `successful' set below -- so the closing
    # of the induction and the completion of the basecase each get a key of
    # their own that nothing later overwrites. The old keys keep their old
    # values, because src/prove/SbyEngine.cpp reads them.
    detail["induction_closed"] = "Temporal induction successful" in output
    detail["basecase_completed"] = bool(
        re.search(r"returned pass for basecase", output) or
        re.search(r"Status returned by engine for basecase: pass", output))
    tries = [int(v) for v in re.findall(r"Trying induction in step (\d+)", output)]
    if "Temporal induction successful" in output:
        detail["induction"] = "successful"
        detail["induction_k"] = min(tries) if tries else None
        detail["induction_last_step"] = tries[-1] if tries else None
    m = re.search(r"Assert failed in \S+: (\S+)", output)
    if m:
        detail["failed_assert"] = m.group(1)
    m = re.search(r"failed assertion (\S+) at (\S+) in step (\d+)", output)
    if m:
        detail["failed_assert"] = m.group(1)
        detail["failed_at"] = m.group(2)
        detail["failed_step"] = int(m.group(3))
    for phase in ("basecase", "induction"):
        m = re.search(r"engine_0 \(([^)]*)\) returned (\S+) for %s" % phase, output)
        if m:
            detail[phase] = m.group(2)
            detail["engine"] = m.group(1)
    if re.search(r"BMC failed!", output):
        detail["bmc"] = "failed"
    m = re.search(r"Reached bound (\d+)", output)
    if m:
        detail["reached_bound"] = int(m.group(1))
    steps = re.findall(r"Checking assertions in step (\d+)", output)
    if steps:
        detail["last_checked_step"] = int(steps[-1])
    m = re.search(r"solver: (\S+)", output)
    if m:
        detail["solver"] = m.group(1)
    return detail


# ---------------------------------------------------------------------------
# the control file, shared with the supervisor
# ---------------------------------------------------------------------------
#
# One file, written by whoever owns the attempt, read by this helper before
# every rung and again when it is asked to stop. It carries an ABSOLUTE
# instant on CLOCK_MONOTONIC -- the same clock in both processes on Linux --
# so the adapter and this helper share ONE cleanup window instead of each
# starting a fresh one when the other's expires (spec 6.1).

STOP_REQUESTED = {"stop": False, "signal": None}


class Interrupted(Exception):
    """The attempt's total limit passed, or a stop was requested, mid-phase."""


def phase_checkpoint(request: dict, phase: str) -> None:
    """Stop HERE if the work deadline has gone (review R10).

    The audit is work like a rung is work, and the spec's cleanup window may
    not be spent on it. `stall_for' is the same test instrumentation the
    adapter uses and is a no-op unless CONSFLOW_TEST_STALL names this phase.
    """
    def expired():
        if STOP_REQUESTED["stop"]:
            return True
        remaining = budget_remaining(request)
        return remaining is not None and remaining <= 0

    if stall_for(phase, expired):
        raise Interrupted(phase)
    if expired():
        raise Interrupted(phase)


def read_control(request: dict) -> dict:
    path = request.get("control")
    if not path or not os.path.exists(path):
        return {}
    try:
        with open(path) as handle:
            return json.load(handle)
    except (OSError, ValueError):
        return {}


def budget_remaining(request: dict):
    """Seconds left of the total limit, or None when there is none."""
    control = read_control(request)
    deadline = control.get("deadline_monotonic")
    if deadline is None:
        return None
    return deadline - mono()


# TWO WINDOWS, and the first cut had one (review B2-3). The ATTEMPT window
# is the supervisor's: latched once in the control file when work stops, and
# shared. A STAGE window is per rung: a rung that hits its own cap while the
# attempt still has budget is not the attempt ending, so it gets a fresh
# `now + margin' -- bounded by the work deadline, because stage reaping
# spends work time (PLAN:221-224). Remembering the first stage window and
# handing it to the second rung gave that rung a deadline already in the
# past.
CLEANUP_DEADLINE = {"attempt": None}


def _margin(control, request):
    return float(control.get("cleanup_margin_s")
                 or request.get("cleanup_margin_s") or 2.0)


def attempt_cleanup_deadline(request: dict):
    """The supervisor's window, once it has latched one. Otherwise None."""
    control = read_control(request)
    given = control.get("cleanup_deadline_monotonic")
    if given is not None:
        CLEANUP_DEADLINE["attempt"] = float(given)
    return CLEANUP_DEADLINE["attempt"]


def stage_cleanup_deadline(request: dict) -> float:
    """This rung's window: now + margin, and never past the work deadline."""
    control = read_control(request)
    latest = mono() + _margin(control, request)
    deadline = control.get("deadline_monotonic")
    if deadline is not None:
        latest = min(latest, float(deadline))
    attempt = CLEANUP_DEADLINE["attempt"]
    if attempt is not None:
        latest = min(latest, attempt)
    return latest


def cleanup_deadline(request: dict) -> float:
    """The instant this cleanup must be done by.

    The attempt's window when the supervisor has latched one -- work has
    stopped for good and both processes share it. Otherwise this rung's own.
    """
    attempt = attempt_cleanup_deadline(request)
    if attempt is not None:
        return attempt
    return stage_cleanup_deadline(request)


def stage_cap(request: dict, stage, supervised: bool = False):
    """The smallest limit that exists for this rung, or None if none does.

    Three sources, and only the ones that are actually set:
      * the rung's own `cap_s', the fourth element of a wave 2 stage;
      * what is left of the attempt's total limit, when one was configured;
      * `wall_limit_s', which is what every wave 1 caller passes.

    SUPERVISED RUNS GET THE EXACT NUMBER, as a float. Wave 2's first cut
    returned `max(1, int(min(limits)))', which rounded a remaining 0.1s UP to
    a whole second and handed the solver time the budget did not have (review
    R10). A wave 1 caller still gets the integer it has always got, because
    it is also still on the wave 1 waiting and cancellation path.
    """
    limits = []
    if len(stage) > 3 and stage[3] is not None:
        limits.append(float(stage[3]))
    remaining = budget_remaining(request)
    if remaining is not None:
        limits.append(remaining)
    if request.get("wall_limit_s") is not None:
        limits.append(float(request["wall_limit_s"]))
    if not limits:
        return None
    smallest = min(limits)
    if supervised:
        return max(0.0, smallest)
    return max(1, int(smallest))


def stage_wait_timeout(wall, supervised: bool):
    """Keep legacy solve grace separate from process-session ownership."""
    return None if wall is None else (wall if supervised else wall + 30)


def sby_timeout(cap):
    """The integer `timeout' the .sby file takes, or None for no line.

    sby's option is whole seconds, so a fractional cap has to round SOMEWHERE
    for the file. It rounds up, and it is an ENGINE-INTERNAL GUARD only: the
    helper stops the rung at the real cap, so rounding up here cannot buy
    solving time (review R10).
    """
    if cap is None:
        return None
    return max(1, int(math.ceil(cap)))


def cancel_stage(proc, request: dict, session_owned: bool):
    """Stop one rung and everything it started. (returncode, reap record).

    SUPERVISED: this helper is the session leader, so the rung's whole tree
    carries its session id. Scanning /proc for that id reaches sby, both
    yosys-smtbmc processes and both solvers -- the four survivors that
    `killpg' on the top process left behind (report 0.2, review R2). This
    helper skips itself, and the window it uses is the supervisor's, not a
    fresh one of its own.

    UNSUPERVISED: exactly the wave 1 path, because the caller that asked for
    it also made `/usr/bin/time' a session leader of its own with setsid, and
    the process group is what there is to work with.
    """
    if not session_owned:
        os.killpg(proc.pid, signal.SIGTERM)
        try:
            return proc.wait(timeout=15), None
        except subprocess.TimeoutExpired:
            os.killpg(proc.pid, signal.SIGKILL)
            return proc.wait(timeout=15), None
    until = cleanup_deadline(request)
    record = reap_session(os.getsid(0), until, skip_pid=os.getpid())
    try:
        # BOUNDED BY THE SAME INSTANT. A flat 15 seconds here ran past the
        # window the reaper had just been told to stop at (review B2.2).
        return proc.wait(timeout=max(0.0, until - mono())), record
    except subprocess.TimeoutExpired:
        record["status"] = "incomplete: the stage process did not exit"
        return None, record


def install_stop_handler():
    """Under supervision, TERM means `stop after cleaning up', not `die now'.

    The supervisor TERMs every member of the session, this helper included.
    Recording the request rather than dying on the spot is what lets the
    minimum cell record reach the disk -- an attempt that leaves no record is
    an attempt nobody can audit.
    """

    def handler(number, frame):                    # noqa: ARG001
        STOP_REQUESTED["stop"] = True
        STOP_REQUESTED["signal"] = number

    for number in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(number, handler)
        except (ValueError, OSError):
            pass


def run_stage(cell_dir: Path, module: str, read_design: str, stage, request: dict) -> dict:
    name, mode, depth = stage[0], stage[1], stage[2]
    supervised = bool(request.get("supervised"))
    # THE RUNG ASKS WHAT IS LEFT, every time (review R1). Wave 1 read one
    # static `wall_remaining_s' out of the request and never decremented it,
    # so three rungs each got the full number and a 60-second attempt could
    # solve for 180.
    wall = stage_cap(request, stage, supervised)
    engines = request.get("engines") or DEFAULT_ENGINES
    remaining_at_start = budget_remaining(request)
    if remaining_at_start is not None:
        remaining_at_start = round(remaining_at_start, 3)
    config = write_sby(cell_dir, module, read_design, stage,
                       sby_timeout(wall), engines, request.get("liveness", False))
    work = cell_dir / (name + ".work")
    stdout_path = cell_dir / (name + ".stdout")
    time_path = cell_dir / (name + ".time")
    env = os.environ.copy()
    oss_bin = request.get("oss_cad_bin") or str(DEFAULT_OSS_CAD_BIN)
    env["PATH"] = "%s:%s" % (oss_bin, env["PATH"])
    cmd = ["/usr/bin/time", "-v", "-o", str(time_path), "sby", "-f", "-d", str(work), str(config)]
    started = now_iso()
    t0 = time.monotonic()
    external_timeout = False
    with stdout_path.open("w") as fh:
        proc = subprocess.Popen(
            cmd,
            cwd=str(cell_dir),
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=fh,
            stderr=subprocess.STDOUT,
            preexec_fn=child_limits_factory(
                int(request["address_space_bytes"]), supervised,
                process_session_owned(request)),
        )
        reaped = None
        # THE WAIT IS THE CAP, under supervision. `wall + 30' was thirty
        # seconds of solving past a deadline that had already passed (review
        # R10); it survives only for the wave 1 callers, whose single number
        # is a stage cap and nothing else.
        patience = stage_wait_timeout(wall, supervised)
        cancel_started = None
        try:
            rc = proc.wait(timeout=patience)
        except subprocess.TimeoutExpired:
            external_timeout = True
            cancel_started = time.monotonic()
            rc, reaped = cancel_stage(proc, request, process_session_owned(request))
        if supervised and STOP_REQUESTED["stop"] and rc is None:
            cancel_started = cancel_started or time.monotonic()
            rc, reaped = cancel_stage(proc, request, process_session_owned(request))
    elapsed = round(time.monotonic() - t0, 3)
    # SOLVING AND CLEANING UP, SEPARATELY. A rung capped at 0.4s whose
    # `wall_s' reads 2.4 has not solved for 2.4 seconds; two seconds of that
    # is the cleanup window, and a reader has to be able to tell (spec 6.1).
    cleanup_s = (None if cancel_started is None
                 else round(time.monotonic() - cancel_started, 3))
    status_file = work / "status"
    raw = status_file.read_text(errors="replace").strip() if status_file.exists() else ""
    output = stdout_path.read_text(errors="replace")
    if external_timeout:
        status = "TIMEOUT"
    elif raw:
        status = raw.split()[0]
    elif "TIMEOUT" in output:
        status = "TIMEOUT"
    else:
        status = "ERROR"
    record = {
        "stage": name,
        "mode": mode,
        "depth": depth,
        "remaining_at_start_s": remaining_at_start,
        "reaped": reaped,
        "started_at": started,
        "finished_at": now_iso(),
        "status": status,
        "sby_status_raw": raw or None,
        "returncode": rc,
        "external_timeout": external_timeout,
        "wall_s": elapsed,
        "engine_detail": engine_detail(output, mode, depth, engines),
        "config": str(config),
        "engines": engines,
        "wall_limit_s": (round(wall, 3) if isinstance(wall, float) else wall),
        "sby_timeout_s": sby_timeout(wall),
        "cleanup_s": cleanup_s,
        "solving_s": (elapsed if cleanup_s is None
                      else round(elapsed - cleanup_s, 3)),
        "command": cmd,
        "stdout": str(stdout_path),
        "time_file": str(time_path),
        "work_dir": str(work),
        "traces": sorted(str(p) for p in work.rglob("*.vcd")),
    }
    record.update(parse_time_file(time_path))
    if request.get("liveness"):
        live_audit = work / "src" / "veval_live-audit.tsv"
        reduction = {"required": True, "status": "missing", "generated": []}
        if live_audit.is_file():
            for line in live_audit.read_text().splitlines():
                key, value = line.split("\t", 1)
                if key in ("generated", "state_cell"):
                    reduction.setdefault(key, []).append(value)
                else:
                    reduction[key] = int(value) if key == "state_bits" else value
            reduction.update(status="compiled", audit_ref={"path": str(live_audit), "sha256": sha256(live_audit)})
        record["liveness_reduction"] = reduction
    relation_audit = work / "src" / "veval_relation-audit.json"
    if relation_audit.is_file():
        record["internal_design_relations"] = json.loads(relation_audit.read_text())
        record["internal_design_relations"]["audit_ref"] = {
            "path": str(relation_audit), "sha256": sha256(relation_audit)}
    return record


# ---------------------------------------------------------------------------
# premise audit on a counterexample
# ---------------------------------------------------------------------------


# One deadline check per this many lines of a scan (review B2.1).
SCAN_LINES = 200


def read_vcd_bits(path: Path, prefix: str, checkpoint=None):
    """Value of every 1-bit signal whose name starts with `prefix', per timeframe.

    `checkpoint' is called INSIDE the walk. A check that only ran before the
    call proved that entering the audit could be stopped, not that reading a
    long counterexample could be.
    """
    ids, series, order = {}, {}, []
    time_seen = False
    with path.open(errors="replace") as fh:
        for number, line in enumerate(fh):
            if checkpoint is not None and number % SCAN_LINES == 0:
                checkpoint()
            line = line.strip()
            if line.startswith("$var"):
                parts = line.split()
                # $var wire 1 <id> <name> $end
                if len(parts) >= 6 and parts[1] in ("wire", "reg") and parts[2] == "1":
                    name = parts[4]
                    if name.startswith(prefix):
                        ids[parts[3]] = name
                        series.setdefault(name, [])
            elif line.startswith("#"):
                time_seen = True
                for name in series:
                    series[name].append(series[name][-1] if series[name] else "x")
                order.append(line)
            elif time_seen and line:
                # yosys-smtbmc writes every value as a vector, `b1 <id>', even
                # for a one-bit wire; the scalar form `1<id>' is accepted too.
                if line[0] in "bB":
                    parts = line.split()
                    if len(parts) == 2 and parts[1] in ids:
                        series[ids[parts[1]]][-1] = parts[0][1:].lstrip("0") or "0"
                elif line[0] in "01xz" and len(line) >= 2:
                    value, ident = line[0], line[1:]
                    if ident in ids:
                        series[ids[ident]][-1] = value
    return series


def counterexample_traces(record: dict):
    """The traces that ARE the counterexample, and the ones that are not.

    `mode prove' runs two halves and sby writes a VCD for each -- it labels
    them itself, `counterexample trace [basecase]' and
    `counterexample trace [induction]'.  Only the first is a counterexample.
    The induction trace is the induction half's failure to CLOSE: its initial
    state is free by construction, which is why its premise witnesses read
    `x' rather than 1.

    Auditing it withheld a perfectly good refutation on
    test/tools/sby_paths_unit.sv -- basecase FAIL, base-case trace with every
    witness high in every frame, and the verdict thrown away because a
    non-counterexample beside it had an `x'.  Withholding is the safe
    direction, so nothing unsound was ever reported; but at coral's scale it
    would quietly lose real refutations, which is its own kind of wrong.  So
    the audit is scoped to the artefact the verdict is actually about.
    """
    keep, skipped = [], []
    for path in record.get("traces", []):
        (skipped if "induct" in Path(path).name else keep).append(path)
    return keep, skipped


def audit_liveness(record, module, request):
    """Invoke the native full-state lasso reader under the attempt budget."""
    reduction = record.get("liveness_reduction", {})
    if reduction.get("status") != "compiled":
        return {"status": "unavailable", "reason": "liveness reduction evidence missing"}
    helper = os.environ.get("CONSFLOW_LIVE_TRACE") or str(
        Path(__file__).resolve().parent.parent / "build" / "consflow_live_trace")
    failures = []
    for trace in counterexample_traces(record)[0]:
        cap = budget_remaining(request)
        if cap is not None and cap <= 0:
            raise Interrupted("liveness witness audit exhausted attempt budget")
        command = [helper, trace, module, reduction["audit_ref"]["path"]]
        process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            preexec_fn=child_limits_factory(
                request.get("address_space_bytes", 0), bool(request.get("supervised")),
                process_session_owned(request)))
        try:
            stdout, stderr = process.communicate(timeout=cap)
        except subprocess.TimeoutExpired as exc:
            cancel_stage(process, request, process_session_owned(request))
            raise Interrupted("liveness witness audit exhausted attempt budget") from exc
        phase_checkpoint(request, "liveness witness audit")
        if process.returncode:
            failures.append({"trace": trace, "reason": stderr.strip(), "exit_code": process.returncode})
            continue
        audit = dict(line.split("\t", 1) for line in stdout.splitlines())
        for key in ("loop_start", "loop_end", "state_bits"):
            audit[key] = int(audit[key])
        audit.update(trace=trace, audit_ref=reduction["audit_ref"], command=command)
        phase_checkpoint(request, "liveness witness audit")
        return audit
    return {"status": "unchecked", "reason": "no checked lasso", "failures": failures}


def audit_premises(record: dict, witnesses, checkpoint=None, compiled_empty=False) -> dict:
    """Every premise witness must be 1 in every timeframe of the trace.

    `checkpoint' is passed down into the VCD walk, so the attempt's total
    limit can stop the audit WHILE IT READS rather than only before it
    starts (review B2.1).
    """
    # WHICH HALF FAILED. `mode prove' reports FAIL for a BASE-CASE failure;
    # an induction half that does not close reports UNKNOWN. If a FAIL ever
    # arrives with a basecase that did not fail, this file does not know what
    # it is looking at and says so rather than certifying it. `mode bmc' has
    # no basecase phase and records nothing here, which is not the same as
    # recording a pass.
    audited, skipped = counterexample_traces(record)
    basecase = record.get("engine_detail", {}).get("basecase")
    if basecase is not None and basecase != "FAIL":
        return {
            "outcome": "not-a-basecase-failure",
            "checked": 0,
            "violations": [],
            "basecase": basecase,
            # The scope keys are on EVERY outcome, so a reader of cell.json
            # never has to ask which shape of record it is holding.
            "traces_audited": [],
            "traces_skipped": audited + skipped,
        }
    traces = [Path(t) for t in audited]
    if not traces:
        return {"outcome": "no-trace", "checked": 0, "violations": [],
                "traces_audited": [], "traces_skipped": skipped}
    if compiled_empty is True and witnesses == []:
        return {"outcome": "all-premises-hold", "checked": 0,
                "violations": [], "traces_audited": audited,
                "traces_skipped": skipped,
                "basis": "actual wrapper contains no source, derived, or reset assumptions"}
    if not isinstance(witnesses, list) or not witnesses:
        return {"outcome": "witnesses-absent-from-trace", "checked": 0,
                "violations": [], "traces_audited": audited,
                "traces_skipped": skipped, "basis": "witness metadata unknown"}
    violations, checked = [], 0
    for trace in traces:
        series = read_vcd_bits(trace, "veval_prem_", checkpoint)
        by_index = {w["index"]: w["label"] for w in witnesses}
        missing = sorted("veval_prem_%d" % index for index in by_index
                         if "veval_prem_%d" % index not in series)
        if missing:
            return dict(outcome="witnesses-absent-from-trace", checked=checked,
                        violations=violations, missing=missing, trace=str(trace),
                        traces_audited=audited, traces_skipped=skipped)
        for name, values in series.items():
            m = re.match(r"veval_prem_(\d+)$", name.split(".")[-1])
            if not m:
                continue
            checked += 1
            for frame, value in enumerate(values):
                if value != "1":
                    violations.append(
                        {
                            "trace": str(trace),
                            "premise": by_index.get(int(m.group(1)), name),
                            "frame": frame,
                            "value": value,
                        }
                    )
                    break
    # WHAT WAS READ AND WHAT WAS SET ASIDE, on every outcome. The audit is the
    # thing standing between a solver's FAIL and a published refutation, so a
    # reader must be able to see its scope without rerunning it.
    scope = {"traces_audited": audited, "traces_skipped": skipped}
    if not checked:
        return dict(outcome="witnesses-absent-from-trace", checked=0,
                    violations=[], **scope)
    if violations:
        return dict(outcome="premise-false-on-trace", checked=checked,
                    violations=violations, **scope)
    return dict(outcome="all-premises-hold", checked=checked, violations=[],
                **scope)


# ---------------------------------------------------------------------------
# verdict mapping (this file's own vocabulary; the tool maps it to its four)
# ---------------------------------------------------------------------------


def map_verdict(stages, audit, wall_limit_s: int):
    if not stages:
        return "not-run", ""
    last = stages[-1]
    if last["status"] == "FAIL":
        if last.get("liveness_reduction") and last.get("liveness_trace", {}).get("status") != "checked":
            return "refuted-unaudited", "liveness failure has no checked nonempty full-state recurrence witness"
        if audit and audit["outcome"] == "premise-false-on-trace":
            return "DROPPED-PREMISE", "counterexample violates a premise; verdict withheld"
        if audit and audit["outcome"] in ("no-trace", "witnesses-absent-from-trace",
                                         "not-a-basecase-failure"):
            return "refuted-unaudited", "premise audit inconclusive: %s" % audit["outcome"]
        if not audit or audit.get("outcome") != "all-premises-hold":
            return "refuted-unaudited", "premise audit did not complete"
        return "refuted", ("full-state lasso honours every premise" if last.get("liveness_reduction")
                           else "counterexample honours every premise")
    for stage in stages:
        if stage["mode"] == "prove" and stage["status"] == "PASS":
            k = stage["engine_detail"].get("induction_k")
            engine = stage["engine_detail"].get("engine", DEFAULT_ENGINES)
            # WHICH UNBOUNDED METHOD, named. `mode prove' passing is an
            # unbounded result whichever engine produced it, but they are not
            # the same method: smtbmc closes it by temporal induction and
            # prints the step it closed at, `abc pdr' closes it by PDR and
            # prints no such thing. Saying "temporal induction" about a PDR
            # proof describes evidence the log does not contain.
            if k is not None or engine.startswith("smtbmc"):
                how = "temporal induction at depth %d" % stage["depth"] + (
                    ", k=%d" % k if k is not None else "")
            else:
                how = "%s, unbounded, at depth %d" % (engine, stage["depth"])
            if stage.get("liveness_reduction"):
                if stage["liveness_reduction"].get("status") != "compiled":
                    return "blocked", "liveness reduction evidence is missing"
                how += "; full-state response-liveness-to-safety recurrence reduction"
            return "proved-by-induction", how
    if any(s.get("liveness_reduction") for s in stages) and (
            (last["mode"] == "bmc" and last["status"] == "PASS") or
            any(s["engine_detail"].get("basecase") == "pass" for s in stages)):
        return "unknown-after-escalation", "bounded recurrence search found no loop; no bounded or unbounded claim about the source liveness property"
    if last["mode"] == "bmc" and last["status"] == "PASS":
        return (
            "bounded-clean-to-K=%d" % last["depth"],
            "bmc exhausted the bound with no counterexample",
        )
    # `mode prove' whose basecase passed has already exhausted its depth with no
    # counterexample -- that is a bounded-clean result even though the induction
    # half proved nothing, and reporting it as plain `unknown' throws away a
    # decided half of the run.
    clean = [s["depth"] for s in stages if s["engine_detail"].get("basecase") == "pass"]
    if clean:
        return (
            "bounded-clean-to-K=%d" % max(clean),
            "prove basecase exhausted the bound; induction inconclusive",
        )
    if any(s["status"] == "ERROR" for s in stages):
        return "blocked", "sby or yosys reported an error; see stdout"
    if all(s["status"] == "TIMEOUT" for s in stages):
        if wall_limit_s is None:
            return "timeout", "every stage was stopped before it decided"
        return "timeout", "every stage hit the %ss cap" % wall_limit_s
    return "unknown-after-escalation", "no stage decided within the caps"


# ---------------------------------------------------------------------------
# the adapter entry point
# ---------------------------------------------------------------------------


def emit(fields) -> None:
    """The flat key<TAB>value block the tool reads back.  No nesting, ever."""
    for key, value in fields:
        if value is None:
            continue
        text = str(value).replace("\\", "\\\\").replace("\t", " ").replace("\n", "\\n")
        sys.stdout.write("%s\t%s\n" % (key, text))
    sys.stdout.flush()


def tool_versions(oss_bin: str, patience: float = 60.0) -> dict:
    """The versions of the programs this run uses, inside the attempt's budget.

    A metadata probe is work like any other (review R10). `patience' is what
    is left of the total limit when there is one, so three probes cannot
    spend three minutes the caller never authorised; with no total limit it
    is the old sixty seconds.
    """
    env = os.environ.copy()
    env["PATH"] = "%s:%s" % (oss_bin, env["PATH"])
    out = {}
    for name, cmd in (
        ("sby", ["sby", "--version"]),
        ("yosys", ["yosys", "-V"]),
        ("boolector", ["boolector", "--version"]),
    ):
        if patience <= 0:
            out[name] = "not probed: the attempt's total limit had passed"
            continue
        started = time.monotonic()
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, env=env,
                                  timeout=patience)
            out[name] = (proc.stdout + proc.stderr).strip().splitlines()[0]
        except Exception as exc:  # pragma: no cover - diagnostic only
            out[name] = "unavailable: %s" % exc
        patience -= time.monotonic() - started
    return out


def source_constants(product, request, cell_dir, label):
    """Resolve exact $unit tokens in selected target and all compiled assumes."""
    pattern = re.compile(r"(?<![A-Za-z0-9_$:])\$unit::[A-Za-z_]\w*(?![A-Za-z0-9_$:])")
    blocks = [b for b in product['blocks'] if b['kind'] == 'assume' or b['label'] == label]
    names = sorted({m.group(0) for b in blocks for m in pattern.finditer(b['body'])})
    if not names:
        return None
    remaining = budget_remaining(request)
    cap = remaining if remaining is not None else request.get('wall_limit_s')
    if cap is None or cap <= 0:
        raise Interrupted('compilation-unit constant preprocessing lacks remaining bounded attempt budget')
    input_path, output_path = cell_dir / 'source-constants-request.json', cell_dir / 'source-constants.json'
    atomic_json(input_path, {'names': names, 'job': request.get('job')})
    helper = Path(__file__).with_name('source_constants.py')
    time_path = cell_dir / 'source-constants.time'
    command = ['/usr/bin/time', '-v', '-o', str(time_path), sys.executable, str(helper),
               '--request', str(input_path), '--out', str(output_path)]
    started = time.monotonic()
    supervised = bool(request.get('supervised'))
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True, preexec_fn=child_limits_factory(
            request.get('address_space_bytes', 0), supervised,
            process_session_owned(request)))
    try:
        stdout, _ = process.communicate(timeout=cap)
    except subprocess.TimeoutExpired as exc:
        _, reaped = cancel_stage(process, request, process_session_owned(request))
        atomic_json(cell_dir / 'source-constants-phase.json', {'status': 'budget-hit',
            'command': command, 'wall_s': time.monotonic()-started, 'reaped': reaped})
        raise Interrupted('compilation-unit constant preprocessing exhausted attempt budget') from exc
    (cell_dir / 'source-constants.stdout').write_text(stdout)
    phase = {'command': command, 'exit_code': process.returncode,
             'remaining_at_start_s': remaining, 'wall_cap_s': cap,
             'address_space_bytes': request.get('address_space_bytes', 0),
             'wall_s': time.monotonic()-started, 'peak': parse_time_file(time_path)}
    atomic_json(cell_dir / 'source-constants-phase.json', phase)
    if not output_path.is_file():
        raise Unsupported('typed compilation-unit constant helper failed: ' + stdout[-500:])
    audit = json.loads(output_path.read_text())
    if process.returncode or audit.get('status') != 'checked':
        raise Unsupported('compilation-unit constants: ' + audit.get('reason', 'helper failed'))
    values = {b['name']: b['literal'] for b in audit['bindings']}
    if set(values) != set(names):
        raise Unsupported('typed compilation-unit constant binding is incomplete')
    bodies = []
    for block in blocks:
        original = block['body']
        translated = pattern.sub(lambda m: values[m.group(0)], original)
        bodies.append({'label': block['label'], 'kind': block['kind'],
                      'original_body': original, 'translated_body': translated,
                      'original_body_sha256': hashlib.sha256(original.encode()).hexdigest(),
                      'translated_body_sha256': hashlib.sha256(translated.encode()).hexdigest()})
        block['body'] = translated
    if budget_remaining(request) is not None and budget_remaining(request) <= 0:
        raise Interrupted('compilation-unit constant audit exhausted attempt budget')
    audit.update(phase=phase, bodies=bodies, product_sha256=product['sha256'])
    atomic_json(cell_dir / 'source-constants-audit.json', audit)
    return audit


def stop_after_unconfirmed_cleanup(record: dict, stages, index: int,
                                  stage_record: dict):
    """Append NOT-STARTED rung records when a cancelled stage was not reaped."""
    reaped = stage_record.get("reaped")
    if cleanup_confirmed(reaped):
        return None
    reason = ("a process of rung %s survived its cleanup window or cleanup is "
              "unconfirmed: %s" % (stage_record["stage"], reaped))
    for later in stages[index + 1:]:
        record["stages"].append({
            "stage": later[0], "mode": later[1], "depth": later[2],
            "status": "NOT-STARTED", "reason": reason,
            "wall_s": 0.0, "wall_limit_s": None,
            "remaining_at_start_s": None,
            "engine_detail": {"mode": later[1], "depth": later[2]},
        })
    return reason


def cell(args) -> int:
    request = json.loads(Path(args.request).read_text())
    if request.get("process_supervised"):
        # This mode is only safe when the caller deliberately launched us as
        # a private session leader (the C++ runAdapter contract). Refuse a
        # hand-run request instead of scanning or killing its invoking shell's
        # session during cancellation.
        if os.getsid(0) != os.getpid():
            sys.stderr.write(
                "process_supervised requires a private session leader; for a "
                "manual run use: setsid python3 scripts/sby_engine.py cell "
                "--request %s\n" % args.request)
            return 2
    # ABSOLUTE BEFORE ANYTHING ELSE IS DERIVED FROM IT.
    #
    # run_stage launches sby with `cwd=cell_dir', and every path it hands the
    # command line is built from this one.  Left relative, each is resolved a
    # SECOND time underneath the cell directory: on coral every whole-chip
    # stage died as `/usr/bin/time: <path>: No such file or directory', exit
    # 125, in three milliseconds, before yosys was ever started -- 19 cells
    # that read as "the engine could not decide" and were nothing of the kind.
    # Resolved here rather than only in the caller because the caller is not
    # the thing that changes directory: whatever this file is handed, it is
    # this file that has to be right about it.
    cell_dir = Path(request["work_dir"]).resolve()
    cell_dir.mkdir(parents=True, exist_ok=True)
    request["work_dir"] = str(cell_dir)
    request["product"] = str(Path(request["product"]).resolve())
    record_path = cell_dir / "cell.json"
    label = request["label"]
    stages_wanted = [tuple(s) for s in request["stages"]]

    record = {
        "schema_version": 1,
        "request": request,
        "started_at": now_iso(),
        "adapter": {
            "path": str(Path(__file__).resolve()),
            "sha256": sha256(Path(__file__).resolve()),
        },
    }

    try:
        product = parse_product(Path(request["product"]))
    except Exception as exc:
        record.update(
            {"sby_verdict": "refused-by-translator", "sby_detail": "product unreadable: %s" % exc}
        )
        atomic_json(record_path, record)
        emit(
            [
                ("sby_verdict", "refused-by-translator"),
                ("sby_detail", "product unreadable: %s" % exc),
                ("record", record_path),
            ]
        )
        return 0

    record["product"] = {
        "path": str(product["path"]),
        "sha256": product["sha256"],
        "module": product["module"],
        "instance": product["instance"],
        "premise_lines": product["premises"],
    }

    try:
        constant_audit = source_constants(product, request, cell_dir, label)
        if constant_audit:
            record['source_constants'] = constant_audit
        observation_audit = expose_observations(product, request, cell_dir, [label])
        if observation_audit:
            record["observations"] = observation_audit
        wrapper = build_wrapper(product, [label], native_dir=cell_dir / "sva", request=request)
    except Interrupted as exc:
        pre = cell_dir / "observation-preprocess.json"
        if pre.exists():
            record["observation_preprocess"] = json.loads(pre.read_text())
        record.update(sby_verdict="adapter-timeout", sby_detail=str(exc))
        atomic_json(record_path, record)
        emit([("sby_verdict", "adapter-timeout"), ("sby_detail", str(exc)), ("record", record_path)])
        return 0
    except Unsupported as exc:
        pre = cell_dir / "observation-preprocess.json"
        if pre.exists():
            record["observation_preprocess"] = json.loads(pre.read_text())
        detail = "unencodable: %s" % exc
        record.update({"sby_verdict": "refused-by-translator", "sby_detail": detail})
        atomic_json(record_path, record)
        emit(
            [
                ("sby_verdict", "refused-by-translator"),
                ("sby_detail", detail),
                ("record", record_path),
            ]
        )
        return 0

    if wrapper["asserts"] != [label]:
        # Rendered as a sentence, never as a Python repr.  The caller writes
        # this into a `detail' field of log/<bench>/verdicts.json, whose reader
        # takes the first unquoted brace as the end of the record -- a repr
        # carrying `{...}' truncated the row and silently retired the verdict
        # after it.  A refusal must be readable by a person in any case.
        detail = "target assert not encodable: " + (
            "; ".join(
                "%s: %s" % (drop["label"], drop["reason"])
                for drop in wrapper["dropped_asserts"]
            )
            or "absent from the product"
        )
        record.update({"sby_verdict": "refused-by-translator", "sby_detail": detail})
        atomic_json(record_path, record)
        emit(
            [
                ("sby_verdict", "refused-by-translator"),
                ("sby_detail", detail),
                ("record", record_path),
            ]
        )
        return 0

    request["liveness"] = bool(wrapper["liveness"])
    (cell_dir / "top.v").write_text(wrapper["text"])
    record["wrapper"] = {
        "path": str(cell_dir / "top.v"),
        "sha256": sha256(cell_dir / "top.v"),
        "asserts": wrapper["asserts"],
        "assumes": wrapper["assumes"],
        "assume_count": len(wrapper["assumes"]),
        "reset_contract": wrapper["reset"],
        "derived_premises": wrapper["derived_premises"],
        "premise_witnesses": wrapper["premise_witnesses"],
        # The names this file DECLARED, so a trace reader can tell an
        # encoding gadget from an RTL register by the declaration table
        # rather than by a `veval_' prefix somebody could also write in RTL.
        "generated": wrapper["generated"],
        "liveness": wrapper["liveness"],
        # The product's own `premise:' lines, copied verbatim beside what was
        # made of them, so a reader can check the two against each other rather
        # than trust that they match.
        "product_premise_lines": product["premises"],
    }
    atomic_json(record_path, record)

    if request.get("prepare_only"):
        emit(
            [
                ("sby_verdict", "prepared"),
                ("sby_detail", "wrapper written; no engine was run"),
                ("record", record_path),
            ]
        )
        return 0

    oss_bin = request.get("oss_cad_bin") or str(DEFAULT_OSS_CAD_BIN)
    # SAID ONCE, IN THE VERDICT. Without this the first stage dies inside
    # subprocess with a FileNotFoundError, the adapter exits non-zero, and the
    # row records `the sby adapter exited 1' -- a fact about a process where
    # the fact is about an installation. The row's detail is where a reader
    # looks, so that is where it goes.
    if not shutil.which("sby", path=oss_bin + os.pathsep + os.environ.get("PATH", "")):
        detail = (
            "OSS CAD Suite not found: `sby' is neither in %s nor on PATH, so no "
            "engine was run" % oss_bin
        )
        record.update({"sby_verdict": "blocked", "sby_detail": detail})
        atomic_json(record_path, record)
        emit(
            [
                ("sby_verdict", "blocked"),
                ("sby_detail", detail),
                ("record", record_path),
            ]
        )
        return 0
    remaining = budget_remaining(request)
    record["tools"] = tool_versions(
        oss_bin, 60.0 if remaining is None else remaining)
    read_design = read_command(
        [observation_audit["design"]] if observation_audit else request["design_files"],
        bool(request.get("systemverilog", True)),
        request.get("include_paths", []),
        request.get("defines", []),
    )
    record["read_design"] = read_design

    record["stages"] = []
    audit = None
    supervised = bool(request.get("supervised"))
    if supervised:
        install_stop_handler()
    stopped_early = None
    for index, stage in enumerate(stages_wanted):
        # A RUNG THAT NEVER STARTED SAYS SO. Dropping it would leave a ladder
        # in the record that does not describe what ran (spec 5: an
        # unsupported stage is refused, never silently discarded).
        remaining = budget_remaining(request)
        if STOP_REQUESTED["stop"] or (remaining is not None and remaining <= 0):
            stopped_early = ("cancelled before this rung started"
                             if STOP_REQUESTED["stop"]
                             else "the attempt's total limit was gone before "
                                  "this rung started")
            for later in stages_wanted[index:]:
                record["stages"].append({
                    "stage": later[0], "mode": later[1], "depth": later[2],
                    "status": "NOT-STARTED", "reason": stopped_early,
                    "wall_s": 0.0, "wall_limit_s": None,
                    "remaining_at_start_s": (None if remaining is None
                                             else round(remaining, 3)),
                    "engine_detail": {"mode": later[1], "depth": later[2]},
                })
            break
        stage_record = run_stage(cell_dir, product["module"], read_design, stage, request)
        record["stages"].append(stage_record)
        relations = stage_record.get("internal_design_relations", {})
        if relations.get("status") == "checked":
            # Only actual newly declared wires are gadgets. The original mux
            # output retains its RTL identity despite being relationally driven.
            record["wrapper"]["generated"] = sorted(set(
                record["wrapper"]["generated"] + relations["generated_wire_names"]))
        if stage_record.get("liveness_reduction"):
            record["wrapper"]["generated"] = sorted(set(record["wrapper"]["generated"] +
                stage_record["liveness_reduction"].get("generated", [])))
        atomic_json(record_path, record)
        # NOTHING FROM THIS RUNG MAY STILL BE RUNNING WHEN THE NEXT ONE
        # STARTS ("已定的事" 5, plan: `survivors == []' 才允许下一阶段). A
        # survivor would compete with the next rung for the same budget.
        stopped_early = stop_after_unconfirmed_cleanup(
            record, stages_wanted, index, stage_record)
        if stopped_early is not None:
            break
        if stage_record["status"] == "FAIL":
            try:
                audit = audit_premises(
                    stage_record, wrapper["premise_witnesses"],
                    lambda: phase_checkpoint(request, "audit"),
                    compiled_empty=(wrapper["assumes"] == [] and
                                    wrapper["derived_premises"] == [] and
                                    wrapper["reset"] is None and
                                    wrapper["premise_witnesses"] == []))
                if request["liveness"]:
                    stage_record["liveness_trace"] = audit_liveness(stage_record, product["module"], request)
            except Interrupted:
                # THE RAW REFUTATION IS KEPT AND NOT PUBLISHED. An audit that
                # did not finish is an audit that did not pass, so the
                # counterexample stays in the record and the verdict does not
                # become `refuted' (spec 8, plan A4(d)).
                audit = {"checked": False, "outcome": None,
                         "detail": "the attempt's total limit passed while "
                                   "the premise audit was running"}
                stopped_early = ("cancelled during the premise audit")
            record["premise_audit"] = audit
            break
        if stage_record["status"] in ("PASS", "ERROR"):
            if stage_record["status"] == "ERROR" and STOP_REQUESTED["stop"]:
                # Keep the interrupted rung's raw ERROR/-signal evidence.
                # The existing stop guard accounts for the remaining rungs
                # without launching them or granting another budget.
                continue
            break

    ran = [s for s in record["stages"] if s["status"] != "NOT-STARTED"]
    cap_for_message = (int(request["wall_limit_s"])
                       if request.get("wall_limit_s") is not None else None)
    verdict, detail = map_verdict(ran, audit, cap_for_message)
    if not ran and stopped_early:
        verdict, detail = "not-run", stopped_early
    record["sby_verdict"] = verdict
    record["sby_detail"] = detail
    record["finished_at"] = now_iso()
    record["wall_total_s"] = round(
        sum(s.get("wall_s") or 0.0 for s in record["stages"]), 3)
    record["stopped_early"] = stopped_early
    atomic_json(record_path, record)

    trace = None
    if ran and ran[-1]["status"] == "FAIL":
        traces = ran[-1].get("traces") or []
        trace = (ran[-1].get("liveness_trace", {}).get("trace") or
                 (traces[0] if traces else None))

    emit(
        [
            ("sby_verdict", verdict),
            ("sby_detail", detail),
            ("audit", audit["outcome"] if audit else None),
            ("liveness_audit", (ran[-1].get("liveness_trace", {}).get("status", "not-checked")
                                if request["liveness"] and ran else None)),
            ("trace", trace),
            ("record", record_path),
            ("wall_s", record["wall_total_s"]),
            ("stage_count", len(record["stages"])),
        ]
    )
    return 0


# ---------------------------------------------------------------------------
# known answers for the translator
# ---------------------------------------------------------------------------

# Carried over verbatim from scripts/sby_escalate.py: these are the shapes the
# products actually print, read off coral-npu's own product files.
SELF_TESTS = [
    # (product body, ports, expected guard, expected expression)
    (
        "@(posedge clk) always ((!(!rstn)) or (always [1:1] inst_ready == 4'b0000))",
        {"rstn": 1, "inst_ready": 4},
        "veval_started",
        "(veval_d1) || ((inst_ready == 4'b0000))",
    ),
    (
        "@(posedge clk) always ((!rstn) or ((rvv_idle) implies (rd_valid_rob2rt_o == 4'b0000)))",
        {"rstn": 1, "rvv_idle": 1, "rd_valid_rob2rt_o": 4},
        "1'b1",
        "(!rstn) || ((!(rvv_idle)) || (rd_valid_rob2rt_o == 4'b0000))",
    ),
    (
        "@(posedge clk) always !rstn || queue_capacity <= 4'b1000",
        {"rstn": 1, "queue_capacity": 4},
        "1'b1",
        "(!rstn || queue_capacity <= 4'b1000)",
    ),
    (
        "@(posedge clk) trap_valid_rvs2rvv == 1'b0",
        {"trap_valid_rvs2rvv": 1},
        "1'b1",
        "(trap_valid_rvs2rvv == 1'b0)",
    ),
    (
        "@(posedge clk) always ((!rstn) or ((!(vcsr_valid && !vcsr_ready)) or "
        "(always [1:1] vector_csr == $past(vector_csr, 1))))",
        {"rstn": 1, "vcsr_valid": 1, "vcsr_ready": 1, "vector_csr": 30},
        "veval_started",
        "(veval_d1) || ((vector_csr == veval_past_0_0))",
    ),
    # `disable iff', AT THE HEAD OF THE PROPERTY -- the four rows below are
    # the whole of the 2026-08-11 abort fix as this file sees it.  The first
    # two are the same coral properties as above, printed the way the product
    # prints them now, and they say what did and did not move.
    #
    # DEPTH 0: BYTE-IDENTICAL.  The attempt is one cycle, so the old fold was
    # exact, and the expected string here is character-for-character the one
    # the `always ((!rstn) or ...)' row two entries up produces.  This is the
    # immunity regression: a verdict on a depth-0 abort must not move.
    (
        "@(posedge clk) disable iff (!rstn) (always ((rvv_idle) implies "
        "(rd_valid_rob2rt_o == 4'b0000)))",
        {"rstn": 1, "rvv_idle": 1, "rd_valid_rob2rt_o": 4},
        "1'b1",
        "(!rstn) || ((!(rvv_idle)) || (rd_valid_rob2rt_o == 4'b0000))",
    ),
    # DEPTH 1: THE DEFECT, AND THE FIX, IN ONE LINE.  This is
    # `rvvcore_vcsr_payload_stable' -- one of the 28 exposed-shape coral
    # labels.  The old encoding produced `(veval_d1) || ((vector_csr ==
    # veval_past_0_0))', with `!rstn' latched INSIDE veval_d1 at the
    # antecedent cycle: a reset arriving at the consequent cycle could not
    # excuse the check.  Now `!rstn' appears twice more -- once for the
    # consequent cycle (bare) and once for the antecedent cycle (veval_d2) --
    # so the abort is read at both cycles of the window.
    (
        "@(posedge clk) disable iff (!rstn) (always ((!(vcsr_valid && "
        "!vcsr_ready)) or (always [1:1] vector_csr == $past(vector_csr, 1))))",
        {"rstn": 1, "vcsr_valid": 1, "vcsr_ready": 1, "vector_csr": 30},
        "veval_started",
        "(!rstn) || (veval_d2) || ((veval_d1) || ((vector_csr == "
        "veval_past_0_0)))",
    ),
    # DEPTH 3: the chain, at a depth no product reaches TODAY.  Stated
    # plainly, because a known answer that pretends otherwise is worse than
    # none: every corpus shape wider than one cycle -- coral's `|=> ##1',
    # PLENA's 88-label `|-> ##[1:3]' family -- prints a `##', which
    # FORBIDDEN_IN_LEAF refuses, so the widest window this translator has ever
    # actually encoded is 1.  What this row pins is the ENCODER's own
    # generality: `delay' is a parameter of the `always [k:k]' branch, the
    # abort chain has to be a parameter of the same k, and if the `##'
    # refusal is ever lifted the four-cycle window is where the defect bit
    # hardest.  Body shape copied from the depth-1 row above with the depth
    # changed, and nothing else.
    (
        "@(posedge clk) disable iff (rst) (always ((!op_valid) or "
        "(always [3:3] issue_valid)))",
        {"rst": 1, "op_valid": 1, "issue_valid": 1},
        "veval_started",
        "(rst) || (veval_d4) || (veval_d5) || (veval_d6) || ((veval_d3) || "
        "((issue_valid)))",
    ),
    # AN ABORT WITH NOTHING ELSE AT DEPTH 0: the bare-boolean shape (coral's
    # `rvvcore_capacity_within_interface', PLENA's `wf_*'), which must still
    # come out as the single disjunct it always was.
    (
        "@(posedge clk) disable iff (rst) (always queue_capacity <= 4'b1000)",
        {"rst": 1, "queue_capacity": 4},
        "1'b1",
        "(rst) || (queue_capacity <= 4'b1000)",
    ),
]

# Names a term may stand on, and the one shape that must stop the cell. The
# offending name is coral's own, read off the backend product that
# review/bug002.md's run produced.
UNDECLARED_TESTS = [
    ("(inst_ready == 4'b0000) || (!rstn)", {"inst_ready", "rstn"}, None),
    ("(veval_d1) || ((vector_csr == veval_past_0_0))",
     {"vector_csr", "veval_d1", "veval_past_0_0"}, None),
    ("(queue_capacity <= 4'b1000)", {"queue_capacity"}, None),
    # The 229-row shape: a signal INSIDE the instance, which the wrapper has no
    # port for and yosys would implicitly declare as a free wire.
    ("(!u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode.lcmd_valid)",
     {"rstn"}, "u_decode_de1"),
    # A system function the grammar never admitted: refused here too rather
    # than read as a call on an undeclared name.
    ("($signed(x) == 2'sb01)", {"x"}, "signed"),
]

# Hierarchical names, refused on SIGHT rather than by lookup. The second is
# review's reproducer: both components are declared ports of the product, so
# the token scan finds nothing wrong -- and yosys still reads one free wire.
DOTTED_TESTS = [
    ("(!u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode.lcmd_valid)",
     "u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode.lcmd_valid"),
    ("(rst.elem)", "rst.elem"),
    # Not dotted, and must not be mistaken for it.
    ("(inst_ready == 4'b0000) || (!rstn)", None),
    ("(veval_d1) || ((vector_csr == veval_past_0_0))", None),
    ("(inst[88:87] == 2'b10 && inst[69:67] == 3'b000)", None),
]

SELF_TEST_REFUSALS = [
    "@(posedge clk) always (s_eventually ack)",
    "@(posedge clk) always (always [1:3] ack)",
    "@(negedge clk) always ack",
    # The source spellings the design note named: if a product ever prints one,
    # it must stop the cell rather than be read as an identifier salad.
    "@(posedge clk) always (ack |-> ready)",
    "@(posedge clk) always (ack ##1 ready)",
    "@(posedge clk) always ($stable(ack))",
    # `disable iff' is implemented AT THE HEAD of the property (see
    # Encoder.encode) and refused everywhere else.  Buried under `always' its
    # window cannot be counted, and the only fallback -- reading it as one
    # more disjunct -- is the stronger encoding the 2026-08-11 fix removed.
    #
    # NOTE what left this list on that date: `@(posedge clk) disable iff
    # (!ack) always ready', which used to be refused HERE and is now a known
    # answer in SELF_TESTS.  Products never printed the construct before the
    # fix, so nothing that ever ran is affected by the move.
    "@(posedge clk) always (disable iff (!ack) ready)",
    "@(posedge clk) always ((disable iff (rst) a) or b)",
]


# Derived `premise:' lines: the two shapes prove/Environment.cpp renders, and
# what must happen to anything else.  The first is copied verbatim from
# coral-npu's own product (`queue_capacity_i <= 4'b1000'), which is the only
# clamp any benchmark has produced so far.
DERIVED_PREMISE_TESTS = [
    (
        ["queue_capacity_i <= 4'b1000 (the parent drives it through a clamp)"],
        {"queue_capacity_i": 4},
        [("derived_premise_0", "queue_capacity_i <= 4'b1000")],
    ),
    (
        ["stall == 1'h0 (the design's own tie-off)"],
        {"stall": 1},
        [("derived_premise_0", "stall == 1'h0")],
    ),
    # The reset contract is an INITIAL-instant fact and becomes the gadget, not
    # an always-assume; it must not appear here.
    (
        ["reset asserted at the initial instant, from `tpu_spec.reset_contract_power_on'"],
        {"rst": 1},
        [],
    ),
]

DERIVED_PREMISE_REFUSALS = [
    # A shape nobody has taught this file to read. Refused rather than dropped:
    # a dropped premise makes a refutation a counterexample to a weaker
    # question, and the audit cannot catch what was never made a witness.
    (["the parent holds it steady while busy"], {"busy": 1}),
    # Named a signal the product's header does not carry: the assume would not
    # compile, and guessing which signal was meant is not this file's business.
    (["queue_capacity_i <= 4'b1000 (the parent drives it through a clamp)"], {}),
]


def self_test() -> int:
    """Known answers for the translator: the shapes the products actually use."""
    failures = []
    for expr, expected in DOTTED_TESTS:
        got = dotted_name(expr)
        if got != expected:
            failures.append("%r\n  expected dotted %r\n  got      %r"
                            % (expr, expected, got))
    for expr, declared, expected in UNDECLARED_TESTS:
        got = undeclared_name(expr, declared)
        if got != expected:
            failures.append("%r\n  expected offender %r\n  got      %r"
                            % (expr, expected, got))
    for premises, ports, expected in DERIVED_PREMISE_TESTS:
        product = {"premises": premises, "ports": ports}
        try:
            got = derived_premises(product)
        except Unsupported as exc:
            failures.append("%s: refused (%s)" % (premises, exc))
            continue
        if got != expected:
            failures.append("%s\n  expected %s\n  got      %s" % (premises, expected, got))
    for premises, ports in DERIVED_PREMISE_REFUSALS:
        try:
            derived_premises({"premises": premises, "ports": ports})
        except Unsupported:
            continue
        failures.append("%s: accepted, but must be refused" % premises)
    for body, ports, guard, expr in SELF_TESTS:
        enc = Encoder(ports)
        try:
            got = enc.encode(body)
        except Unsupported as exc:
            failures.append("%s: refused (%s)" % (body, exc))
            continue
        if (got["guard"], got["expr"]) != (guard, expr):
            failures.append(
                "%s\n  expected %s / %s\n  got      %s / %s"
                % (body, guard, expr, got["guard"], got["expr"])
            )
    for body in SELF_TEST_REFUSALS:
        try:
            Encoder({"ack": 1, "ready": 1}).encode(body)
        except Unsupported:
            continue
        failures.append("%s: accepted, but must be refused" % body)
    for line in failures:
        print("FAIL " + line)
    total = (len(SELF_TESTS) + len(SELF_TEST_REFUSALS) +
             len(DERIVED_PREMISE_TESTS) + len(DERIVED_PREMISE_REFUSALS) +
             len(UNDECLARED_TESTS) + len(DOTTED_TESTS))
    print("sby_engine self-test: %d/%d passed" % (total - len(failures), total))
    return 1 if failures else 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--self-test", action="store_true", help="run the translator known answers")
    sub = parser.add_subparsers(dest="command")
    one = sub.add_parser("cell", help="run one (instance, property) cell")
    one.add_argument("--request", required=True, help="the request JSON veval wrote")
    args = parser.parse_args()
    if args.self_test:
        return self_test()
    if args.command == "cell":
        return cell(args)
    parser.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
