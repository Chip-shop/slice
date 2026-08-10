#!/usr/bin/env python3
"""PLAN-4 sby escalation pass: decide veval's `unknown' rows with stock OSS tools.

The tool's own engine leaves rows `unknown' when a per-attempt budget expires.
This script asks a stock SymbiYosys + boolector to answer the SAME question --
same instance, same property, same premise set -- and writes the answers into a
SEPARATE ledger so no in-process verdict is ever overwritten.

Flow, per (instance, property) cell:

  1. `veval transport' regenerates the products from a pinned spec (by default
     the committed one, so the cell matches log/<bench>/verdicts.json 1:1).
  2. The product for the instance is turned into a stock-yosys wrapper: the
     module header and the DUT instantiation are copied verbatim, every
     `assume property' of that product is kept, every `assert property' except
     the target is dropped, and the reset-contract premise -- which the product
     carries only as a `premise:' comment -- is added as the veval_started
     gadget.  See ENCODING below for why this rewrite is needed at all.
  3. sby runs `mode prove' at depth 5, then 10, then 25, then `mode bmc' 25,
     stopping at the first stage that decides.  Caps: 600 s and 32 GB per cell.
  4. A refutation is only reported after a premise audit: every premise is also
     emitted as a kept 1-bit witness wire, and the counterexample VCD must show
     all of them high in every timeframe.  A premise false on the trace means
     the engine answered a weaker question, and the verdict is withheld
     (DROPPED-PREMISE), mirroring the in-process guard.

ENCODING (a disclosed deviation from the task book's step 1)
-----------------------------------------------------------
The task book assumed "sby honours `assume property' natively".  It does not:
the OSS CAD Suite ships yosys without the Verific front end, and its own
Verilog front end rejects `assert property (@(posedge clk) ...)' outright
(`syntax error, unexpected '@''), assumes included.  So each property is
translated into the immediate-assertion subset yosys does accept.  The
translation is a total function on a small, checked grammar -- the vocabulary
veval's products actually use (`always', `always [k:k]', `or', `and',
`implies', `not', `$past(x, k)') -- and anything outside it is refused, never
approximated: the cell is recorded BLOCKED with the offending text.

For a property `always (P1 or ... or Pn)' whose disjuncts are each either a
plain Boolean term or `always [k:k] Q':

    plain terms  ->  one Verilog expression PLAIN, sampled at cycle t
    nexted terms ->  one Verilog expression NEXT, sampled at cycle t+k

    reg dPLAIN;  always @(posedge clk) dPLAIN <= PLAIN;   (k registers deep)
    always @* if (veval_started) assert (dPLAIN || NEXT);

which checks the obligation of cycle t at cycle t+k and is checked from the
first cycle at which every register carries a real sample.  A property with no
nexted disjunct needs no register and is checked from cycle 0.  `$past(x, k)'
becomes a k-deep register of x, so it is read at the cycle the assertion fires.

USAGE
-----
    scripts/sby_escalate.py --bench coral-npu --list
    scripts/sby_escalate.py --bench coral-npu --pilot --prepare-only
    scripts/sby_escalate.py --bench coral-npu --pilot
    scripts/sby_escalate.py --bench coral-npu            # the full PLAN-4 list
    scripts/sby_escalate.py --bench coral-npu --batch    # the batch-baseline cell
    scripts/sby_escalate.py --bench coral-npu --report-only

Nothing here writes to log/<bench>/verdicts.json or to any product under
Result/.  The ledger is log/<bench>/sby_escalation.json and is resumable: a
cell already carrying a verdict is not re-run unless --force.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import resource
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
OSS_CAD_BIN = Path.home() / ".local/oss-cad-suite/bin"

CELL_WALL_LIMIT_S = 600
CELL_ADDRESS_SPACE_BYTES = 32 * 1024**3
STAGES = [
    ("prove_d5", "prove", 5),
    ("prove_d10", "prove", 10),
    ("prove_d25", "prove", 25),
    ("bmc_d25", "bmc", 25),
]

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
FORBIDDEN_IN_LEAF = re.compile(
    r"\b(s_eventually|eventually|s_until(_with)?|until(_with)?|nexttime|s_nexttime"
    r"|throughout|within|intersect|first_match|iff|disable|\$stable|\$rose|\$fell"
    r"|\$changed|\$onehot0?|\$countones)\b|##|\|->|\|=>|\[\*|\[->|\[="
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


def run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(REPO), capture_output=True, text=True, **kw)


# ---------------------------------------------------------------------------
# benchmark configuration, read from the benchmark's own config.mk
# ---------------------------------------------------------------------------


def read_config_mk(bench: str) -> dict:
    path = REPO / "benchmark" / bench / "config.mk"
    if not path.exists():
        raise SystemExit(f"no such benchmark: {path}")
    cfg = {}
    for line in path.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        m = re.match(r"(\w+)\s*:?=\s*(.*)$", line)
        if m:
            cfg[m.group(1)] = m.group(2).strip()
    cfg["NETLIST"] = str(REPO / "benchmark" / bench / "netlist/design.v")
    return cfg


# ---------------------------------------------------------------------------
# target selection from the in-process ledger
# ---------------------------------------------------------------------------


def classify_unknown(detail: str) -> str | None:
    """Why this row is a candidate, or None when it is out of scope.

    SUPERSEDED BY THE IN-TOOL ENGINE.  This file is PLAN-4's external pass over
    a finished ledger; `--escalate sby' (src/prove/SbyEngine.cpp) is the ruled
    flow and owns the eligibility rule.  What is here is kept in step with it
    so the two cannot disagree about the same ledger:

      * the whole-design landing IS a candidate (Leiqi, 2026-08-10), because a
        monolithic engine is the comparison that landing exists for.  Its
        selection reason is spelt exactly as the tool spells it.
      * an ASSUMED landing is not, and since the same ruling such a row is not
        even `unknown' -- it is `assume-only', so select_targets below skips it
        on the status alone.  The text test stays as the second lock, for a
        ledger written by an older binary.
    """
    low = detail.lower()
    if "only landing" in low:
        return "sole-landing-attempted"
    if low.startswith("not attempted"):
        if "whole-design instance" in low:
            return "whole-design-not-attempted"
        return None
    if "memory" in low or "memcap" in low:
        return "memory"
    if "timeout" in low:
        return "timeout"
    return None


def select_targets(bench: str, include_not_attempted: bool) -> list[dict]:
    ledger = json.loads((REPO / "log" / bench / "verdicts.json").read_text())
    out = []
    for row in ledger["verdicts"]:
        if row["status"] != "unknown":
            continue
        reason = classify_unknown(row.get("detail", ""))
        if reason is None:
            if not include_not_attempted:
                continue
            reason = "not-attempted-opt-in"
        out.append(
            {
                "instance": row["instance"],
                "property": row["property"],
                "label": row["property"].rsplit(".", 1)[-1],
                "in_process_status": row["status"],
                "in_process_detail": row.get("detail", ""),
                "selection_reason": reason,
            }
        )
    return out


# ---------------------------------------------------------------------------
# product regeneration and parsing
# ---------------------------------------------------------------------------


def pin_spec(bench: str, cfg: dict, source: str, scratch: Path) -> dict:
    """Materialise the spec the cells will be built from.

    `committed' is the default because log/<bench>/verdicts.json was produced
    from the committed spec; a working tree that carries unreviewed additions
    would silently answer a different question.
    """
    spec_rel = cfg["SPEC"]
    dest = scratch / "spec" / Path(spec_rel).name
    dest.parent.mkdir(parents=True, exist_ok=True)
    if source == "worktree":
        shutil.copyfile(REPO / spec_rel, dest)
        rev = "worktree"
    else:
        proc = run(["git", "show", f"HEAD:{spec_rel}"])
        if proc.returncode != 0:
            raise SystemExit(f"git show failed for {spec_rel}: {proc.stderr}")
        dest.write_text(proc.stdout)
        rev = run(["git", "rev-parse", "HEAD"]).stdout.strip()
    return {"path": str(dest), "source": source, "git_rev": rev, "sha256": sha256(dest)}


def transport(cfg: dict, spec_path: str, scratch: Path) -> Path:
    """Regenerate the products.  No --prove: this must not touch any ledger."""
    out = scratch / "products"
    log = scratch / "transport-log"
    cmd = [str(REPO / "build/veval"), "transport"]
    # The Makefile passes the benchmark's PRELUDE (macro definitions) ahead of
    # the spec; PLENA does not elaborate without it.
    for prelude in cfg.get("PRELUDE", "").split():
        cmd.append(str(REPO / prelude) if not os.path.isabs(prelude) else prelude)
    cmd += [
        spec_path,
        cfg["NETLIST"],
        "--top",
        cfg["TOP"],
        "--out",
        str(out),
        "--log",
        str(log),
    ]
    if cfg.get("VERILOG", "1") != "0":
        cmd.append("--verilog")
    for inc in cfg.get("INCLUDES", "").split():
        cmd.append(inc)
    proc = run(cmd)
    if proc.returncode != 0:
        raise SystemExit(f"veval transport failed:\n{proc.stdout[-4000:]}\n{proc.stderr[-4000:]}")
    return out


PROP_RE = re.compile(
    r"^  ([A-Za-z_]\w*)\s*:\s*(assert|assume)\s+property\s*\(", re.M
)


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


def parse_product(path: Path) -> dict:
    text = path.read_text()
    m = re.search(r"^// instance:\s*(\S+)", text, re.M)
    instance = m.group(1) if m else None
    m = re.search(r"^module\s+([A-Za-z_]\w*)\s*\(", text, re.M)
    if not m:
        raise Unsupported(f"{path}: no module header")
    module = m.group(1)

    ports = {}
    header_end = balanced_end(text, m.end() - 1)
    for line in text[m.end() - 1 : header_end].splitlines():
        line = line.split("//")[0].strip().rstrip(",")
        pm = re.match(r"(input|output|inout)\s+(?:logic|wire|reg)?\s*(?:\[(\d+):(\d+)\])?\s*(\w+)$", line)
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


def index_products(products_dir: Path) -> dict[str, dict]:
    index = {}
    for path in sorted(products_dir.glob("*_spec.sv")):
        parsed = parse_product(path)
        if parsed["instance"]:
            index[parsed["instance"]] = parsed
    return index


# ---------------------------------------------------------------------------
# the property encoder
# ---------------------------------------------------------------------------


def top_level_keyword_spans(s: str) -> list[tuple[int, int, str]]:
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


def to_verilog(s: str) -> str:
    """SVA Boolean layer -> Verilog.  Raises Unsupported on temporal operators."""
    s = strip_outer_parens(s)
    spans = top_level_keyword_spans(s)
    if not spans:
        bad = FORBIDDEN_IN_LEAF.search(s)
        if bad:
            raise Unsupported(f"unimplemented SVA construct {bad.group(0)!r} in {s!r}")
        return s
    kinds = [tok for _, _, tok in spans]
    if "always" in kinds:
        raise Unsupported(f"temporal operator inside a Boolean term: {s!r}")
    # precedence, lowest first: implies, or, and, not
    if "implies" in kinds:
        i, j, _ = next(sp for sp in spans if sp[2] == "implies")
        return "(!(%s)) || (%s)" % (to_verilog(s[:i]), to_verilog(s[j:]))
    if "or" in kinds:
        return " || ".join(
            "(%s)" % to_verilog(part) for part in split_on(s, spans, "or")
        )
    if "and" in kinds:
        return " && ".join(
            "(%s)" % to_verilog(part) for part in split_on(s, spans, "and")
        )
    if kinds == ["not"] and spans[0][0] == 0:
        return "!(%s)" % to_verilog(s[spans[0][1] :])
    raise Unsupported(f"unparsed SVA term: {s!r}")


def split_on(s: str, spans: list, keyword: str) -> list[str]:
    parts, last = [], 0
    for i, j, tok in spans:
        if tok == keyword:
            parts.append(s[last:i])
            last = j
    parts.append(s[last:])
    return [p.strip() for p in parts]


def flatten_disjuncts(s: str) -> list[tuple[str, int, str]]:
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
            raise Unsupported(f"non-point always window [{lo}:{hi}]")
        inner = strip_outer_parens(m.group(3))
        if any(tok == "always" for _, _, tok in top_level_keyword_spans(inner)):
            raise Unsupported("nested always window")
        return [("next", lo, inner)]
    if any(tok == "always" for _, _, tok in spans):
        raise Unsupported(f"unhandled temporal shape: {s!r}")
    return [("plain", 0, s)]


class Encoder:
    """Turns product properties into yosys-parsable immediate assertions."""

    def __init__(self, ports: dict[str, int]):
        self.ports = ports
        self.decls: list[str] = []
        self.past: dict[tuple[str, int], str] = {}
        self.delays = 0
        self.used_past = False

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
        raise Unsupported(f"cannot size $past argument {expr!r}")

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

    def delay_reg(self, expr: str, k: int) -> str:
        prev = expr
        name = ""
        for _ in range(k):
            self.delays += 1
            name = "veval_d%d" % self.delays
            self.decls.append("  reg %s; initial %s = 1'b0;" % (name, name))
            self.decls.append("  always @(posedge clk) %s <= %s;" % (name, prev))
            prev = name
        return name

    def encode(self, body: str) -> dict:
        """body is the text inside `property (...)'."""
        body = body.strip()
        self.used_past = False
        if not body.startswith("@(posedge clk)"):
            raise Unsupported(f"unexpected clocking event in {body[:40]!r}")
        rest = body[len("@(posedge clk)") :].strip()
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
            raise Unsupported(f"disjuncts at differing depths {sorted(depths)}")

        uses_past = self.used_past
        if not nexted:
            expr = " || ".join("(%s)" % p for p in plain)
            guard = "veval_started" if uses_past else "1'b1"
            return {"guard": guard, "expr": expr, "delay": 0}

        k = depths.pop()
        nxt = " || ".join("(%s)" % e for _, e in nexted)
        if plain:
            held = self.delay_reg("(%s)" % " || ".join("(%s)" % p for p in plain), k)
            expr = "(%s) || (%s)" % (held, nxt)
        else:
            expr = nxt
        return {"guard": "veval_started", "expr": expr, "delay": k}


# ---------------------------------------------------------------------------
# wrapper construction
# ---------------------------------------------------------------------------


def detect_reset(product: dict) -> dict | None:
    if not any(RESET_PREMISE_MARK in p for p in product["premises"]):
        return None
    for name, polarity in RESET_PORTS:
        if name in product["ports"] and product["ports"][name] == 1:
            held = "!%s" % name if polarity == "active-low" else name
            return {"port": name, "polarity": polarity, "assume": "veval_started || %s" % held}
    raise Unsupported("reset premise stated but no reset port found in the product header")


def build_wrapper(product: dict, targets: list[str]) -> dict:
    """One wrapper: the product's instantiation, its assumes, the given asserts."""
    enc = Encoder(product["ports"])
    reset = detect_reset(product)
    stmts, premise_wires, kept, dropped = [], [], [], []

    if reset:
        premise_wires.append(("reset_contract_power_on", reset["assume"]))

    for block in product["blocks"]:
        label, kind = block["label"], block["kind"]
        if kind == "assert" and label not in targets:
            continue
        try:
            code = enc.encode(block["body"])
        except Unsupported as exc:
            if kind == "assume":
                # An assume we cannot encode would silently weaken the premise
                # set; that is exactly the M-09 failure, so refuse the cell.
                raise Unsupported(f"assume {label} not encodable: {exc}")
            dropped.append({"label": label, "reason": str(exc)})
            continue
        op = "assert" if kind == "assert" else "assume"
        stmts.append(
            "  // %s (%s)\n  always @* if (%s) %s (%s);"
            % (label, kind, code["guard"], op, code["expr"])
        )
        kept.append({"label": label, "kind": kind, "delay": code["delay"]})
        if kind == "assume":
            premise_wires.append(
                (label, "!(%s) || (%s)" % (code["guard"], code["expr"]))
            )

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
    return {
        "text": "\n".join(lines) + "\n",
        "asserts": [k["label"] for k in kept if k["kind"] == "assert"],
        "assumes": [k["label"] for k in kept if k["kind"] == "assume"],
        "dropped_asserts": dropped,
        "premise_witnesses": [
            {"index": i, "label": label} for i, (label, _) in enumerate(premise_wires)
        ],
        "reset": reset,
    }


def write_sby(cell_dir: Path, module: str, netlist: str, stage: tuple[str, str, int]) -> Path:
    name, mode, depth = stage
    path = cell_dir / (name + ".sby")
    path.write_text(
        "[options]\n"
        f"mode {mode}\n"
        f"depth {depth}\n"
        f"timeout {CELL_WALL_LIMIT_S}\n\n"
        "[engines]\n"
        "smtbmc boolector\n\n"
        "[script]\n"
        "read_verilog -sv -formal top.v\n"
        f"read_verilog {netlist}\n"
        f"prep -top {module}\n\n"
        "[files]\n"
        f"{cell_dir / 'top.v'}\n"
    )
    return path


# ---------------------------------------------------------------------------
# running one sby stage
# ---------------------------------------------------------------------------


def child_limits() -> None:
    os.setsid()
    resource.setrlimit(resource.RLIMIT_AS, (CELL_ADDRESS_SPACE_BYTES,) * 2)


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


def engine_detail(output: str, mode: str, depth: int) -> dict:
    detail = {"mode": mode, "depth": depth, "engine": "smtbmc boolector"}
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
    m = re.search(r"BMC failed!", output)
    if m:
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


def run_stage(cell_dir: Path, module: str, netlist: str, stage) -> dict:
    name, mode, depth = stage
    config = write_sby(cell_dir, module, netlist, stage)
    work = cell_dir / (name + ".work")
    stdout_path = cell_dir / (name + ".stdout")
    time_path = cell_dir / (name + ".time")
    env = os.environ.copy()
    env["PATH"] = f"{OSS_CAD_BIN}:{env['PATH']}"
    cmd = ["/usr/bin/time", "-v", "-o", str(time_path), "sby", "-f", "-d", str(work), str(config)]
    started = now_iso()
    t0 = time.monotonic()
    external_timeout = False
    with stdout_path.open("w") as fh:
        proc = subprocess.Popen(
            cmd, cwd=str(cell_dir), env=env, stdin=subprocess.DEVNULL,
            stdout=fh, stderr=subprocess.STDOUT, preexec_fn=child_limits,
        )
        try:
            rc = proc.wait(timeout=CELL_WALL_LIMIT_S + 30)
        except subprocess.TimeoutExpired:
            external_timeout = True
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                rc = proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                rc = proc.wait(timeout=15)
    wall = round(time.monotonic() - t0, 3)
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
        "started_at": started,
        "finished_at": now_iso(),
        "status": status,
        "sby_status_raw": raw or None,
        "returncode": rc,
        "external_timeout": external_timeout,
        "wall_s": wall,
        "engine_detail": engine_detail(output, mode, depth),
        "config": str(config),
        "stdout": str(stdout_path),
        "work_dir": str(work),
        "traces": sorted(str(p) for p in work.rglob("*.vcd")),
    }
    record.update(parse_time_file(time_path))
    return record


# ---------------------------------------------------------------------------
# premise audit on a counterexample
# ---------------------------------------------------------------------------


def read_vcd_bits(path: Path, prefix: str) -> dict[str, list[str]]:
    """Value of every 1-bit signal whose name starts with `prefix', per timeframe."""
    ids, series, order = {}, {}, []
    time_seen = False
    with path.open(errors="replace") as fh:
        for line in fh:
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


def audit_premises(record: dict, witnesses: list[dict]) -> dict:
    """Every premise witness must be 1 in every timeframe of the trace."""
    traces = [Path(t) for t in record.get("traces", [])]
    if not traces:
        return {"outcome": "no-trace", "checked": 0, "violations": []}
    violations, checked = [], 0
    for trace in traces:
        series = read_vcd_bits(trace, "veval_prem_")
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
    if not checked:
        return {"outcome": "witnesses-absent-from-trace", "checked": 0, "violations": []}
    if violations:
        return {"outcome": "premise-false-on-trace", "checked": checked, "violations": violations}
    return {"outcome": "all-premises-hold", "checked": checked, "violations": []}


# ---------------------------------------------------------------------------
# verdict mapping
# ---------------------------------------------------------------------------


def map_verdict(stages: list[dict], audit: dict | None) -> tuple[str, str]:
    if not stages:
        return "not-run", ""
    last = stages[-1]
    if last["status"] == "FAIL":
        if audit and audit["outcome"] == "premise-false-on-trace":
            return "DROPPED-PREMISE", "counterexample violates a premise; verdict withheld"
        if audit and audit["outcome"] in ("no-trace", "witnesses-absent-from-trace"):
            return "refuted-unaudited", f"premise audit inconclusive: {audit['outcome']}"
        return "refuted", "counterexample honours every premise"
    for stage in stages:
        if stage["mode"] == "prove" and stage["status"] == "PASS":
            k = stage["engine_detail"].get("induction_k")
            return "proved-by-induction", f"temporal induction at depth {stage['depth']}" + (
                f", k={k}" if k is not None else ""
            )
    if last["mode"] == "bmc" and last["status"] == "PASS":
        return f"bounded-clean-to-K={last['depth']}", "bmc exhausted the bound with no counterexample"
    # `mode prove' whose basecase passed has already exhausted its depth with no
    # counterexample -- that is a bounded-clean result even though the induction
    # half proved nothing, and reporting it as plain `unknown' throws away a
    # decided half of the run.
    clean = [s["depth"] for s in stages if s["engine_detail"].get("basecase") == "pass"]
    if clean:
        return (
            f"bounded-clean-to-K={max(clean)}",
            "prove basecase exhausted the bound; induction inconclusive",
        )
    if any(s["status"] == "ERROR" for s in stages):
        return "blocked", "sby or yosys reported an error; see stdout"
    if all(s["status"] == "TIMEOUT" for s in stages):
        return "timeout", f"every stage hit the {CELL_WALL_LIMIT_S}s cap"
    return "unknown-after-escalation", "no stage decided within the caps"


# ---------------------------------------------------------------------------
# the pass
# ---------------------------------------------------------------------------


def tool_versions() -> dict:
    env = os.environ.copy()
    env["PATH"] = f"{OSS_CAD_BIN}:{env['PATH']}"
    out = {}
    for name, cmd in (
        ("sby", ["sby", "--version"]),
        ("yosys", ["yosys", "-V"]),
        ("boolector", ["boolector", "--version"]),
    ):
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, env=env, timeout=60)
            out[name] = (proc.stdout + proc.stderr).strip().splitlines()[0]
        except Exception as exc:  # pragma: no cover - diagnostic only
            out[name] = f"unavailable: {exc}"
    return out


def cell_key(instance: str, label: str) -> str:
    return f"{instance}::{label}"


def cell_dir_for(work_root: Path, instance: str, label: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.]", "_", instance)
    return work_root / safe / label


def escalate(args) -> int:
    bench = args.bench
    cfg = read_config_mk(bench)
    scratch = Path(args.work).resolve()
    scratch.mkdir(parents=True, exist_ok=True)
    ledger_path = Path(args.out) if args.out else REPO / "log" / bench / "sby_escalation.json"

    targets = select_targets(bench, args.include_not_attempted)
    if args.list:
        # Listing reads the in-process ledger only; no product is needed.
        for t in targets:
            print(f"{t['instance']}\t{t['label']}\t{t['selection_reason']}")
        print(f"# {len(targets)} cells", file=sys.stderr)
        return 0

    spec = pin_spec(bench, cfg, args.spec_source, scratch)
    products_dir = scratch / "products"
    if args.reuse_products and products_dir.exists():
        print(f"[prep] reusing products in {products_dir}", flush=True)
    else:
        print(f"[prep] veval transport -> {products_dir}", flush=True)
        transport(cfg, spec["path"], scratch)
    products = index_products(products_dir)

    if args.pilot:
        by_label = {t["label"]: t for t in targets}
        targets = [
            by_label.get(
                label,
                {
                    "instance": args.pilot_instance or f"{cfg['TOP']}.u_dut",
                    "property": f"{cfg['TOP']}.{label}",
                    "label": label,
                    "in_process_status": "unknown",
                    "in_process_detail": "acceptance pilot; not in the PLAN-4 list",
                    "selection_reason": "pilot",
                },
            )
            for label in args.pilot_property
        ]
        for t in targets:
            t["selection_reason"] = "pilot"
    if args.only:
        keep = set(args.only)
        targets = [t for t in targets if t["label"] in keep or cell_key(t["instance"], t["label"]) in keep]
    if ledger_path.exists() and not args.fresh:
        ledger = json.loads(ledger_path.read_text())
    else:
        ledger = {
            "schema_version": 1,
            "experiment": "PLAN-4 sby escalation",
            "benchmark": bench,
            "created_at": now_iso(),
            "scope": "a separate, engine-tagged ledger; log/%s/verdicts.json is never written" % bench,
            "cells": {},
        }
    ledger.update(
        {
            "updated_at": now_iso(),
            "inputs": {
                "spec": spec,
                "netlist": {"path": cfg["NETLIST"], "sha256": sha256(Path(cfg["NETLIST"]))},
                "veval": {"path": str(REPO / "build/veval"), "sha256": sha256(REPO / "build/veval")},
                "script": {"path": str(Path(__file__).resolve()), "sha256": sha256(Path(__file__).resolve())},
                "tools": tool_versions(),
            },
            "method": {
                "engine": "smtbmc boolector (SymbiYosys)",
                "encoding": "product SVA rewritten to yosys immediate assertions; see the script docstring",
                "stages": [{"name": n, "mode": m, "depth": d} for n, m, d in STAGES],
                "cell_wall_limit_s": CELL_WALL_LIMIT_S,
                "cell_address_space_bytes": CELL_ADDRESS_SPACE_BYTES,
                "serial": True,
                "premise_audit": "kept veval_prem_* witnesses checked in every VCD timeframe",
            },
        }
    )
    atomic_json(ledger_path, ledger)

    work_root = scratch / "cells"
    for target in targets:
        key = cell_key(target["instance"], target["label"])
        existing = ledger["cells"].get(key)
        if existing and existing.get("verdict") not in (None, "not-run") and not args.force:
            print(f"[skip] {key}: {existing['verdict']}", flush=True)
            continue
        product = products.get(target["instance"])
        record = dict(target)
        record["cell_started_at"] = now_iso()
        if product is None:
            record.update({"verdict": "blocked", "verdict_detail": "no product for this instance"})
            ledger["cells"][key] = record
            atomic_json(ledger_path, ledger)
            continue
        cdir = cell_dir_for(work_root, target["instance"], target["label"])
        cdir.mkdir(parents=True, exist_ok=True)
        try:
            wrapper = build_wrapper(product, [target["label"]])
        except Unsupported as exc:
            record.update({"verdict": "blocked", "verdict_detail": f"unencodable: {exc}"})
            ledger["cells"][key] = record
            atomic_json(ledger_path, ledger)
            print(f"[blocked] {key}: {exc}", flush=True)
            continue
        if wrapper["asserts"] != [target["label"]]:
            record.update(
                {
                    "verdict": "blocked",
                    "verdict_detail": "target assert not encodable: %s"
                    % wrapper["dropped_asserts"],
                }
            )
            ledger["cells"][key] = record
            atomic_json(ledger_path, ledger)
            print(f"[blocked] {key}: target not encodable", flush=True)
            continue
        (cdir / "top.v").write_text(wrapper["text"])
        record.update(
            {
                "module": product["module"],
                "product": str(product["path"]),
                "product_sha256": product["sha256"],
                "cell_dir": str(cdir),
                "wrapper_sha256": sha256(cdir / "top.v"),
                "premises": {
                    "reset_contract": wrapper["reset"],
                    "assumes": wrapper["assumes"],
                    "assume_count": len(wrapper["assumes"]),
                    "product_premise_lines": product["premises"],
                },
                "stages": [],
            }
        )
        if args.prepare_only:
            record["verdict"] = None
            record["verdict_detail"] = "prepared only"
            ledger["cells"][key] = record
            atomic_json(ledger_path, ledger)
            print(f"[prepared] {key}: 1 assert, {len(wrapper['assumes'])} assumes", flush=True)
            continue

        audit = None
        for stage in STAGES:
            print(f"[run] {key} {stage[0]}", flush=True)
            stage_record = run_stage(cdir, product["module"], cfg["NETLIST"], stage)
            record["stages"].append(stage_record)
            atomic_json(ledger_path, {**ledger, "cells": {**ledger["cells"], key: record}})
            if stage_record["status"] == "FAIL":
                audit = audit_premises(stage_record, wrapper["premise_witnesses"])
                record["premise_audit"] = audit
                break
            if stage_record["status"] == "PASS":
                break
            if stage_record["status"] == "ERROR":
                break
        verdict, detail = map_verdict(record["stages"], audit)
        record["verdict"] = verdict
        record["verdict_detail"] = detail
        record["cell_finished_at"] = now_iso()
        record["wall_total_s"] = round(sum(s["wall_s"] for s in record["stages"]), 3)
        ledger["cells"][key] = record
        ledger["updated_at"] = now_iso()
        atomic_json(ledger_path, ledger)
        print(f"[verdict] {key}: {verdict} ({record['wall_total_s']}s)", flush=True)

    ledger["updated_at"] = now_iso()
    atomic_json(ledger_path, ledger)
    return 0


# ---------------------------------------------------------------------------
# the batch-baseline cell (PLAN-4 amendment)
# ---------------------------------------------------------------------------


def batch(args) -> int:
    """All of one instance's asserts in ONE wrapper, with failure peeling.

    Each round runs the whole batch; a refuted round names one failing assert,
    which is peeled out and the batch rerun.  The round count is the cost the
    monolithic flow pays to reach a verdict for everything, and is the number
    the paper's amortisation argument turns on.
    """
    cfg = read_config_mk(args.bench)
    scratch = Path(args.work).resolve()
    spec = pin_spec(args.bench, cfg, args.spec_source, scratch)
    products_dir = scratch / "products"
    if not (args.reuse_products and products_dir.exists()):
        transport(cfg, spec["path"], scratch)
    products = index_products(products_dir)
    instance = args.batch_instance or f"{cfg['TOP']}.u_dut"
    product = products[instance]
    all_asserts = [b["label"] for b in product["blocks"] if b["kind"] == "assert"]

    out = {
        "benchmark": args.bench,
        "instance": instance,
        "spec": spec,
        "asserts_offered": len(all_asserts),
        "rounds": [],
        "peeled": [],
    }
    ledger_path = Path(args.batch_out or scratch / "batch_baseline.json")
    cdir = scratch / "batch" / re.sub(r"[^A-Za-z0-9_.]", "_", instance)
    cdir.mkdir(parents=True, exist_ok=True)
    remaining = list(all_asserts)
    for rnd in range(1, args.batch_max_rounds + 1):
        wrapper = build_wrapper(product, remaining)
        out["unencodable"] = wrapper["dropped_asserts"]
        (cdir / "top.v").write_text(wrapper["text"])
        stage = (f"round{rnd}", args.batch_mode, args.batch_depth)
        rec = run_stage(cdir, product["module"], cfg["NETLIST"], stage)
        rec["asserts_in_batch"] = len(wrapper["asserts"])
        out["rounds"].append(rec)
        atomic_json(ledger_path, out)
        print(f"[batch] round {rnd}: {rec['status']} ({rec['wall_s']}s, "
              f"{len(wrapper['asserts'])} asserts)", flush=True)
        if rec["status"] != "FAIL":
            break
        failed = rec["engine_detail"].get("failed_assert")
        peel = None
        if failed:
            for label in wrapper["asserts"]:
                if label in failed:
                    peel = label
                    break
        if peel is None:
            out["stopped"] = "could not attribute the failure to a single assert"
            break
        remaining.remove(peel)
        out["peeled"].append({"round": rnd, "label": peel})
    atomic_json(ledger_path, out)
    return 0


# ---------------------------------------------------------------------------
# merge report
# ---------------------------------------------------------------------------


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
]

SELF_TEST_REFUSALS = [
    "@(posedge clk) always (s_eventually ack)",
    "@(posedge clk) always (always [1:3] ack)",
    "@(negedge clk) always ack",
]


def self_test() -> int:
    """Known answers for the translator: the shapes the products actually use."""
    failures = []
    for body, ports, guard, expr in SELF_TESTS:
        enc = Encoder(ports)
        try:
            got = enc.encode(body)
        except Unsupported as exc:
            failures.append(f"{body}: refused ({exc})")
            continue
        if (got["guard"], got["expr"]) != (guard, expr):
            failures.append(f"{body}\n  expected {guard} / {expr}\n  got      {got['guard']} / {got['expr']}")
    for body in SELF_TEST_REFUSALS:
        try:
            Encoder({"ack": 1}).encode(body)
        except Unsupported:
            continue
        failures.append(f"{body}: accepted, but must be refused")
    for line in failures:
        print("FAIL " + line)
    print(f"self-test: {len(SELF_TESTS) + len(SELF_TEST_REFUSALS) - len(failures)}"
          f"/{len(SELF_TESTS) + len(SELF_TEST_REFUSALS)} passed")
    return 1 if failures else 0


def reaudit(args) -> int:
    """Re-run the premise audit on the traces already on disk.

    The audit is a property of the trace, not of the solve; when the auditing
    code changes there is no reason to spend the solver time again.
    """
    cfg = read_config_mk(args.bench)
    scratch = Path(args.work).resolve()
    products = index_products(scratch / "products")
    ledger_path = Path(args.out) if args.out else REPO / "log" / args.bench / "sby_escalation.json"
    ledger = json.loads(ledger_path.read_text())
    for key, cell in ledger["cells"].items():
        stages = cell.get("stages") or []
        if not stages or stages[-1]["status"] != "FAIL":
            continue
        product = products.get(cell["instance"])
        wrapper = build_wrapper(product, [cell["label"]])
        audit = audit_premises(stages[-1], wrapper["premise_witnesses"])
        cell["premise_audit"] = audit
        cell["verdict"], cell["verdict_detail"] = map_verdict(stages, audit)
        print(f"[reaudit] {key}: {audit['outcome']} -> {cell['verdict']}", flush=True)
    ledger["updated_at"] = now_iso()
    atomic_json(ledger_path, ledger)
    return 0


def merge_report(args) -> int:
    bench = args.bench
    ledger_path = Path(args.out) if args.out else REPO / "log" / bench / "sby_escalation.json"
    ledger = json.loads(ledger_path.read_text())
    verdicts = json.loads((REPO / "log" / bench / "verdicts.json").read_text())["verdicts"]
    in_process = {cell_key(v["instance"], v["property"].rsplit(".", 1)[-1]): v for v in verdicts}

    # The same property may also have been decided at a DIFFERENT instance.
    # That is a different question (a module-boundary verdict is not a
    # whole-chip one), so it is reported beside the row and never used as a
    # conflict test.
    elsewhere: dict[str, list[str]] = {}
    for v in verdicts:
        label = v["property"].rsplit(".", 1)[-1]
        if v["status"] in ("proved", "refuted", "bounded-clean"):
            elsewhere.setdefault(label, []).append(f"{v['status']}@{v['instance']}")

    # Cells the pass has not reached yet still belong in the table: a report
    # that silently omits them reads like a finished list.
    cells = dict(ledger["cells"])
    for t in select_targets(bench, False):
        cells.setdefault(
            cell_key(t["instance"], t["label"]),
            {**t, "verdict": "not-run", "stages": []},
        )

    agree, conflicts, rows = 0, [], []
    for key, cell in sorted(cells.items()):
        ip = in_process.get(key, {})
        ip_status = ip.get("status", "-")
        sby = cell.get("verdict") or "not-run"
        conflict = ip_status in ("proved", "refuted", "bounded-clean") and (
            (ip_status == "proved" and sby == "refuted")
            or (ip_status == "refuted" and sby.startswith("proved"))
        )
        if conflict:
            conflicts.append(key)
        elif sby not in ("not-run", None):
            agree += 1
        stages = cell.get("stages", [])
        detail = stages[-1]["engine_detail"] if stages else {}
        rows.append(
            {
                "instance": cell.get("instance", "-"),
                "property": cell.get("label", key),
                "in_process": f"{ip_status}",
                "in_process_detail": ip.get("detail", cell.get("in_process_detail", "")),
                "sby": sby,
                "wall_s": cell.get("wall_total_s"),
                "engine": json.dumps(detail, sort_keys=True) if detail else "-",
                "premise_audit": (cell.get("premise_audit") or {}).get("outcome", "-"),
                "assumes": (cell.get("premises") or {}).get("assume_count"),
                "elsewhere": "; ".join(
                    e for e in elsewhere.get(cell.get("label", ""), [])
                    if not e.endswith("@" + cell.get("instance", ""))
                ) or "-",
                "conflict": "CONFLICT" if conflict else "",
            }
        )

    lines = [
        f"# PLAN-4 sby escalation — {bench} — merge report",
        "",
        f"Generated {now_iso()} by `scripts/sby_escalate.py --report-only`.",
        f"Ledger: `{ledger_path.relative_to(REPO)}` (separate from verdicts.json).",
        "",
    ]
    if args.preamble:
        # The narrative (pre-registration, method, deviations) is kept in its own
        # file so the whole report stays regenerable from the ledger.
        lines += [Path(args.preamble).read_text().rstrip(), ""]
    lines += [
        "## Per-row escalation table",
        "",
        "| instance | property | in-process | sby | wall (s) | assumes | premise audit | "
        "same property elsewhere (not a conflict test) | engine detail |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for r in rows:
        lines.append(
            "| {instance} | {property} | {in_process} | {sby} {conflict} | {wall_s} | {assumes} | "
            "{premise_audit} | {elsewhere} | `{engine}` |".format(**r)
        )
    lines += [
        "",
        f"Rows: {len(rows)}; conflicts: {len(conflicts)}"
        + (": " + ", ".join(conflicts) if conflicts else " (none)"),
        "",
    ]
    dest = Path(args.report) if args.report else REPO / "docs" / f"sby_escalation_{bench}.md"
    dest.write_text("\n".join(lines) + "\n")
    print(f"wrote {dest}")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--bench", default="coral-npu")
    p.add_argument("--work", default=None, help="scratch directory (products, cells)")
    p.add_argument("--out", default=None, help="ledger path (default log/<bench>/sby_escalation.json)")
    p.add_argument("--report", default=None, help="merge report path")
    p.add_argument("--preamble", default=None, help="markdown inserted into the report before the table")
    p.add_argument("--spec-source", choices=("committed", "worktree"), default="committed")
    p.add_argument("--reuse-products", action="store_true")
    p.add_argument("--include-not-attempted", action="store_true")
    p.add_argument("--only", action="append", default=[])
    p.add_argument("--pilot", action="store_true", help="run the acceptance pilot only")
    p.add_argument(
        "--pilot-property",
        action="append",
        default=[],
        help="pilot targets (repeatable); defaults set by --pilot for coral",
    )
    p.add_argument("--pilot-instance", default=None)
    p.add_argument("--list", action="store_true")
    p.add_argument("--prepare-only", action="store_true")
    p.add_argument("--report-only", action="store_true")
    p.add_argument("--self-test", action="store_true", help="known-answer check of the translator")
    p.add_argument("--reaudit", action="store_true", help="re-run the premise audit on stored traces")
    p.add_argument("--force", action="store_true", help="re-run cells that already carry a verdict")
    p.add_argument("--fresh", action="store_true", help="start a new ledger instead of resuming")
    p.add_argument("--batch", action="store_true", help="run the batch-baseline cell")
    p.add_argument("--batch-instance", default=None)
    p.add_argument("--batch-mode", default="prove")
    p.add_argument("--batch-depth", type=int, default=5)
    p.add_argument("--batch-max-rounds", type=int, default=20)
    p.add_argument("--batch-out", default=None)
    args = p.parse_args()

    if args.work is None:
        args.work = str(REPO / "build" / "sby_escalate" / args.bench)
    if args.pilot and not args.pilot_property:
        args.pilot_property = ["rvvcore_reset_no_inst_accept", "rvvcore_reset_no_async_writeback"]

    if args.self_test:
        return self_test()
    if args.reaudit:
        return reaudit(args)
    if args.report_only:
        return merge_report(args)
    if args.batch:
        return batch(args)
    return escalate(args)


if __name__ == "__main__":
    raise SystemExit(main())
