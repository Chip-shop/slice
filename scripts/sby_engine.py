#!/usr/bin/env python3
"""The sby engine adapter veval calls when its own attempt returns `unknown'.

This is the ENGINE SIDE of `veval transport --prove --escalate sby'.  The tool
decides WHICH landings are escalated, what they may stand on, and what each
answer is worth; this file does the one thing the tool cannot do in-process --
translate a product property into the subset stock yosys accepts, drive
SymbiYosys, and read the counterexample back.

FACTORED, NOT REWRITTEN.  The translator, the wrapper builder, the sby ladder,
the VCD reader and the premise audit below are copied from
`scripts/sby_escalate.py' (sha256
7baa7d472fa61efef0d12fc983460196ea9506d8bc897bf37760035cac091fd2), the
external pass ruled in PLAN-4, which had already decided two whole-chip
properties stock.  Copied rather than imported because that script is a
separate, live deliverable and must not move under a running pass; copied
rather than reimplemented in C++ because a second translator is a second thing
that can be wrong about the same grammar, and this one has known answers.
`--self-test' below carries those known answers with the code.

WHY A SUBPROCESS AND NOT A C++ ENGINE.  Three reasons, on the record:
  * sby is itself a process; an in-process engine would still fork.  The
    boundary buys nothing to remove and costs one exec per escalated landing,
    against 600 s of solver time.
  * veval links no JSON parser (see prove/ProductProof.cpp) and no Verilog
    pretty-printer that emits the yosys subset.  Both exist here already.
  * the translator's refusals are the soundness surface, and they are already
    pinned by known answers here.  Re-deriving them in C++ would retire that
    evidence.

The soundness rules the tool owns and this file does NOT decide: a liveness
property is refused before it ever gets here (prove/SbyEngine.cpp), a verdict
is never applied over anything but `unknown', and the mapping from the sby
vocabulary below into veval's four words is the tool's.  This file reports
what happened; it does not promote it.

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

ENCODING (the disclosed deviation, carried over from PLAN-4's script).  The
OSS CAD Suite ships yosys without Verific; its own Verilog front end rejects
`assert property (@(posedge clk) ...)' outright.  So each product property is
translated into the immediate-assertion subset yosys does accept.  The
translation is a total function on a SMALL CHECKED GRAMMAR -- the vocabulary
veval's products actually print: `always', `always [k:k]', `or', `and',
`implies', `not', `$past(x, k)' -- and anything outside it is REFUSED with the
offending text, never approximated.  The same rule covers the DERIVED premise
lines (see derived_premises): the two shapes prove/Environment.cpp renders are
turned into assumes and witnesses, and a third shape refuses the cell rather
than standing on a premise set weaker than the in-process attempt's.

The task's design note named a different whitelist (`|->', `|=>', `##1',
`$stable', `disable iff').  Those are the SOURCE spellings a boundary author
writes; all but the last do not survive into the product, which prints the
automaton's own rendering (`|=>' arrives here as `always [1:1]', `|->' as
`implies').  This translator therefore whitelists the printed vocabulary,
which is what it is actually handed, and FORBIDDEN_IN_LEAF refuses the source
spellings loudly if a product ever prints one.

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
from engines.attempt import now as mono, reap_session, stall_for  # noqa: E402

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

    ports = {}
    header_end = balanced_end(text, m.end() - 1)
    for line in text[m.end() - 1 : header_end].splitlines():
        line = line.split("//")[0].strip().rstrip(",")
        pm = re.match(
            r"(input|output|inout)\s+(?:logic|wire|reg)?\s*(?:\[(\d+):(\d+)\])?\s*(\w+)$",
            line,
        )
        if pm:
            width = 1 if pm.group(2) is None else int(pm.group(2)) - int(pm.group(3)) + 1
            ports[pm.group(4)] = width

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

    def __init__(self, ports):
        self.ports = ports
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
        rng = "" if width == 1 else "[%d:0] " % (width - 1)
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


def build_wrapper(product: dict, targets) -> dict:
    """One wrapper: the product's instantiation, its assumes, the given asserts."""
    enc = Encoder(product["ports"])
    reset = detect_reset(product)
    derived = derived_premises(product)
    stmts, premise_wires, kept, dropped = [], [], [], []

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
            code = enc.encode(block["body"])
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
        stmts.append(
            "  // %s (%s)\n  always @* if (%s) %s (%s);"
            % (label, kind, code["guard"], op, code["expr"])
        )
        kept.append({"label": label, "kind": kind, "delay": code["delay"]})
        if kind == "assume":
            premise_wires.append((label, "!(%s) || (%s)" % (code["guard"], code["expr"])))

    lines = [product["prelude"].rstrip(), ""]
    if reset:
        lines += [
            "  // reset contract, carried by the product as a `premise:' line only",
            "  reg veval_started; initial veval_started = 1'b0;",
            "  always @(posedge clk) veval_started <= 1'b1;",
            "  always @* assume (%s);" % reset["assume"],
            "",
        ]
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
    if reset:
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
              wall_limit_s, engines: str = DEFAULT_ENGINES) -> Path:
    name, mode, depth = stage[0], stage[1], stage[2]
    path = cell_dir / (name + ".sby")
    # NO CAP IS A STATE, not a number. When the Job sets neither a stage cap
    # nor a total limit there is nothing to write here, and a `timeout' line
    # with an invented value would be a policy this file made up. Every
    # existing caller passes an integer, so their .sby text is unchanged.
    timeout_line = "" if wall_limit_s is None else "timeout %d\n" % wall_limit_s
    path.write_text(
        "[options]\n"
        "mode %s\n"
        "depth %d\n"
        "%s\n"
        "[engines]\n"
        "%s\n\n"
        "[script]\n"
        "read_verilog -sv -formal top.v\n"
        "%s\n"
        "prep -top %s\n\n"
        "[files]\n"
        "%s\n" % (mode, depth, timeout_line, engines, read_design, module,
                   cell_dir / "top.v")
    )
    return path


def child_limits_factory(address_space_bytes: int, supervised: bool = False):
    """RLIMIT_AS always; a new session only when nobody else owns this tree.

    UNDER SUPERVISION THIS FILE DOES NOT CALL setsid. The adapter already
    started this process with `start_new_session=True', so the helper is the
    session leader and every descendant inherits its session id; cancelling
    the attempt is then one scan of /proc for that id. Calling setsid here
    would put sby in a session of its own, which is the structure report 0.2
    photographed and review R2 is about: killpg on the top process left both
    yosys-smtbmc processes and both solvers alive.

    A caller that does not ask to be supervised gets exactly the old
    behaviour, because it also still uses the old cancellation path.
    """

    def child_limits() -> None:
        if not supervised:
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


def cancel_stage(proc, request: dict, supervised: bool):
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
    if not supervised:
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
                       sby_timeout(wall), engines)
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
                int(request["address_space_bytes"]), supervised),
        )
        reaped = None
        # THE WAIT IS THE CAP, under supervision. `wall + 30' was thirty
        # seconds of solving past a deadline that had already passed (review
        # R10); it survives only for the wave 1 callers, whose single number
        # is a stage cap and nothing else.
        patience = (None if wall is None
                    else (wall if supervised else wall + 30))
        cancel_started = None
        try:
            rc = proc.wait(timeout=patience)
        except subprocess.TimeoutExpired:
            external_timeout = True
            cancel_started = time.monotonic()
            rc, reaped = cancel_stage(proc, request, supervised)
        if supervised and STOP_REQUESTED["stop"] and rc is None:
            cancel_started = cancel_started or time.monotonic()
            rc, reaped = cancel_stage(proc, request, supervised)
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


def audit_premises(record: dict, witnesses, checkpoint=None) -> dict:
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
    violations, checked = [], 0
    for trace in traces:
        series = read_vcd_bits(trace, "veval_prem_", checkpoint)
        by_index = {w["index"]: w["label"] for w in witnesses}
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
        if audit and audit["outcome"] == "premise-false-on-trace":
            return "DROPPED-PREMISE", "counterexample violates a premise; verdict withheld"
        if audit and audit["outcome"] in ("no-trace", "witnesses-absent-from-trace",
                                         "not-a-basecase-failure"):
            return "refuted-unaudited", "premise audit inconclusive: %s" % audit["outcome"]
        return "refuted", "counterexample honours every premise"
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
            return "proved-by-induction", how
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


def cell(args) -> int:
    request = json.loads(Path(args.request).read_text())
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
        wrapper = build_wrapper(product, [label])
    except Unsupported as exc:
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
        request["design_files"],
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
        atomic_json(record_path, record)
        # NOTHING FROM THIS RUNG MAY STILL BE RUNNING WHEN THE NEXT ONE
        # STARTS ("已定的事" 5, plan: `survivors == []' 才允许下一阶段). A
        # survivor would compete with the next rung for the same budget.
        reaped = stage_record.get("reaped") or {}
        if reaped.get("survivors"):
            stopped_early = ("a process of rung %s survived its cleanup "
                             "window: %s" % (stage_record["stage"],
                                             reaped["survivors"]))
            for later in stages_wanted[index + 1:]:
                record["stages"].append({
                    "stage": later[0], "mode": later[1], "depth": later[2],
                    "status": "NOT-STARTED", "reason": stopped_early,
                    "wall_s": 0.0, "wall_limit_s": None,
                    "remaining_at_start_s": None,
                    "engine_detail": {"mode": later[1], "depth": later[2]},
                })
            break
        if stage_record["status"] == "FAIL":
            try:
                audit = audit_premises(
                    stage_record, wrapper["premise_witnesses"],
                    lambda: phase_checkpoint(request, "audit"))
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
        trace = traces[0] if traces else None

    emit(
        [
            ("sby_verdict", verdict),
            ("sby_detail", detail),
            ("audit", audit["outcome"] if audit else None),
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
