#!/usr/bin/env python3
"""What the generator can express today, measured stage by stage.

SPEC-generation-baseline D3.  Five stages, and every cell records four
things: what was OBSERVED, what was EXPECTED where there is a prior basis
for an expectation, whether the two agree (CHECK), and the REASON in the
tool's own words.  A cell also names the EVIDENCE it was read from.

  1  read / elaborate   two front ends on the same input: veval's, and
                        pyslang, which is not ours
  2  monitor            `veval automaton': a monitor head line, or
                        `not converted -- <reason>'
  3  local transport    the propagation test version, source in the parent:
                        does `top.<label>' reach `top.u_<family>', and by
                        which route
  4  product consumption four consumers of a real product: sby's translator,
                        yosys actually compiling what sby would, ebmc's
                        property list, and pyslang reading it beside the
                        design
  5  semantics          only where a hand verdict exists: two independent
                        implementations on the same window

TWO COUNTS, NEVER ONE.  How much is supported is counted over `observed'.
How much matches what we already knew is counted over `check'.  A correct
refusal is `observed: unsupported' AND `expected: unsupported' AND `check:
pass' -- it is never rewritten as supported, and it is not a failure either.

    python3 scripts/sva_support_table.py --out DIR [--sv-tests DIR]
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
VEVAL = os.path.join(ROOT, "build", "veval")
EBMC = os.path.join(ROOT, "third_party", "hw-cbmc", "src", "ebmc", "ebmc")
FAMILIES = os.path.join(ROOT, "test", "tools", "sva")
XFER = os.path.join(FAMILIES, "xfer")
CROSSCHECK = os.path.join(ROOT, "test", "tools", "sva_crosscheck")

OBSERVED = ("supported", "unsupported", "dependency-missing", "run-error",
            "not-checked", "not-applicable")
CHECKS = ("pass", "fail", "n/a")

# The properties whose answer was written down BEFORE this table existed, so
# they can serve as an expectation. Everything else has `expected: null' and
# `check: n/a' -- copying this run's own observation into the expected column
# would make every row pass by construction.
KNOWN = {
    # xz_sensitive.sv says so in its own header: the four-valued comparisons
    # must be refused, the two-valued controls must convert.
    "xz_sensitive.xz_case_eq": "unsupported",
    "xz_sensitive.xz_case_neq": "unsupported",
    "xz_sensitive.xz_wildcard_eq": "unsupported",
    "xz_sensitive.xz_wildcard_neq": "unsupported",
    "xz_sensitive.ok_eq": "supported",
    "xz_sensitive.ok_neq": "supported",
    "xz_sensitive.ok_lt": "supported",
}


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def run(command, **kw):
    kw.setdefault("cwd", ROOT)
    return subprocess.run(command, capture_output=True, text=True, **kw)


def shorten(text):
    """Absolute paths cut back to something a reader elsewhere can follow."""
    out = text.replace(ROOT + "/", "")
    for root in SHORTEN:
        out = out.replace(root.rstrip("/") + "/", "<sv-tests>/")
    return out


SHORTEN = []


def which(name):
    for base in os.environ.get("PATH", "").split(os.pathsep):
        candidate = os.path.join(base, name)
        if os.path.exists(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


class Table(object):
    """The cells, and the evidence each was read from."""

    def __init__(self, out):
        self.out = out
        self.cells = []
        os.makedirs(out, exist_ok=True)
        os.makedirs(os.path.join(out, "raw"), exist_ok=True)

    def keep(self, name, text):
        path = os.path.join(self.out, "raw", name)
        with open(path, "w") as handle:
            handle.write(text)
        return os.path.join("raw", name)

    def cell(self, case, origin, stage, unit, observed, reason="",
             expected=None, evidence=None, extra=None):
        kind = observed.split("(")[0]
        if kind not in OBSERVED:
            raise SystemExit("not a word from the table's vocabulary: %r"
                             % observed)
        if expected is None:
            check = "n/a"
        else:
            check = "pass" if kind == expected.split("(")[0] else "fail"
        row = {"case": case, "origin": origin, "stage": stage, "unit": unit,
               "observed": observed, "expected": expected, "check": check,
               "reason": reason, "evidence": evidence or []}
        if extra:
            row.update(extra)
        self.cells.append(row)
        return row


# ---------------------------------------------------------------------------
# stage 1: two front ends read the same input
# ---------------------------------------------------------------------------

def stage1_veval(table, case, origin, path, top, expected=None):
    """Elaboration only, and by a command that needs nothing else.

    `veval sigma' reads the design and prints its connection map. Using
    `automaton' here would make stage 1 depend on ltl2tgba, and hiding
    ltl2tgba would then move a column that has nothing to do with it
    (SPEC-generation-baseline §5, the dependency rule).
    """
    if not os.path.exists(VEVAL):
        return table.cell(case, origin, "1-read", "veval",
                          "dependency-missing(veval)",
                          "no build/veval; run `make build'")
    done = run([VEVAL, "sigma", "--top", top, "--json", path])
    kept = table.keep("%s.stage1.veval.txt" % case,
                      done.stdout + "\n--- stderr ---\n" + done.stderr)
    if done.returncode == 0:
        return table.cell(case, origin, "1-read", "veval", "supported",
                          "elaborated", expected, [kept])
    first = (done.stderr.strip().splitlines() or ["no message"])[0]
    # A STABLE TOKEN, and the front end's own words beside it. Putting the
    # message in the token would make the vocabulary a moving target and put
    # an absolute path in a counted field. The path is shortened against
    # both trees: this repository's, and wherever the environment file says
    # sv-tests lives on this machine.
    return table.cell(case, origin, "1-read", "veval",
                      "unsupported(elaboration)",
                      shorten(first), expected, [kept],
                      {"exit": done.returncode})


def at_error_level(pyslang, engine, diagnostics):
    """Only diagnostics slang itself calls errors.

    `Diagnostic.isError' is true for some codes slang REPORTS as warnings --
    `BitwiseOpParentheses' among them -- so the severity comes from the
    engine, which is what decides what the printed text says.
    """
    out = []
    for one in diagnostics:
        severity = str(engine.getSeverity(one.code, one.location))
        if severity.endswith("Error") or severity.endswith("Fatal"):
            out.append(one)
    return out


def stage1_pyslang(table, case, origin, path, expected=None):
    try:
        import pyslang
    except ImportError as failure:
        return table.cell(case, origin, "1-read", "pyslang",
                          "dependency-missing(pyslang)", str(failure))
    try:
        tree = pyslang.SyntaxTree.fromFile(path)
        compilation = pyslang.Compilation()
        compilation.addSyntaxTree(tree)
        diagnostics = compilation.getAllDiagnostics()
        engine = pyslang.DiagnosticEngine(compilation.sourceManager)
        text = engine.reportAll(compilation.sourceManager, diagnostics)
        errors = at_error_level(pyslang, engine, diagnostics)
    except Exception as failure:                       # noqa: BLE001
        return table.cell(case, origin, "1-read", "pyslang",
                          "run-error(%s)" % type(failure).__name__,
                          str(failure)[:200])
    kept = table.keep("%s.stage1.pyslang.txt" % case, text or "(no diagnostics)")
    if errors:
        first = str(errors[0].code)
        return table.cell(case, origin, "1-read", "pyslang",
                          "unsupported(%s)" % first,
                          (text or "").strip().splitlines()[0]
                          if text else first, expected, [kept],
                          {"errors": len(errors)})
    return table.cell(case, origin, "1-read", "pyslang", "supported",
                      "no diagnostic at error level", expected, [kept])


# ---------------------------------------------------------------------------
# stage 2: the monitor
# ---------------------------------------------------------------------------

HEAD = re.compile(r"^(\w+)\.(\w+): (.*)$")

LABEL = re.compile(r"^\s*(\w+)\s*:\s*(assert|assume|cover)\s+property",
                   re.M)


def declared_labels(path):
    """Every labelled concurrent assertion the SOURCE states.

    A stage that walks only what a tool printed cannot tell a property the
    tool refused from one it never mentioned: the second simply vanishes
    from the table and from both counts. So the expected set comes from the
    file, and anything the tool did not answer for gets a row of its own
    (review R4).
    """
    return [match.group(1) for match in LABEL.finditer(open(path).read())
            if match.group(2) == "assert"]


def account_for(table, case, origin, stage, expected, answered, why,
                evidence=None):
    """One row for every declared label the stage did not answer for."""
    for label in expected:
        if label in answered:
            continue
        table.cell(case, origin, stage, label,
                   "not-checked(the tool exited cleanly and said nothing "
                   "about this label)", why, None, evidence or [])
    return sorted(set(expected) - set(answered))


def stage2(table, case, origin, path, top, family):
    if which("ltl2tgba") is None:
        table.cell(case, origin, "2-monitor", "-",
                   "dependency-missing(ltl2tgba)",
                   "ltl2tgba is not on PATH; the monitor stage needs it")
        # A STATE, NOT `None'. The caller has to be able to tell "no
        # monitors because the dependency is gone" from "no monitors
        # because the file did not elaborate", and the first one has to
        # stop the stages that depend on it from running at all
        # (review B2).
        return {"__upstream__": "ltl2tgba missing"}
    done = run([VEVAL, "automaton", "--top", top, path])
    kept = table.keep("%s.stage2.txt" % case,
                      done.stdout + "\n--- stderr ---\n" + done.stderr)
    if done.returncode != 0:
        first = (done.stderr.strip().splitlines() or ["no message"])[0]
        table.cell(case, origin, "2-monitor", "-",
                   "not-checked(upstream: the file did not elaborate)",
                   first, None, [kept])
        return {"__upstream__": "the file did not elaborate"}
    seen = {}
    for line in done.stdout.splitlines():
        match = HEAD.match(line)
        if not match:
            continue
        label, body = match.group(2), match.group(3)
        if body.startswith("not converted --"):
            reason = body[len("not converted --"):].strip()
            observed, note = "unsupported(not converted)", reason
        else:
            observed, note = "supported", body
        expected = KNOWN.get("%s.%s" % (family, label))
        table.cell(case, origin, "2-monitor", label, observed, note,
                   expected, [kept])
        seen[label] = observed
    account_for(table, case, origin, "2-monitor", declared_labels(path), seen,
                "`veval automaton' printed no line for it", [kept])
    return seen


# ---------------------------------------------------------------------------
# stage 3: the propagation test version
# ---------------------------------------------------------------------------

def stage3_original(table, case, origin, path):
    """The original family file: one row per DECLARED label, all the same.

    The labels come from the source, never from what an earlier stage
    happened to return -- a stage that lost its dependency returns a state,
    and that state is not a property name (review B2, R4).
    """
    for label in declared_labels(path) or ["-"]:
        table.cell(case, origin, "3-transport", label,
                   "not-applicable(no hierarchy: the property is written in "
                   "the module it is about, so the only landing is itself)",
                   "a self-landing is not propagation")


def stage3_xfer(table, case, origin, path, family, work, upstream=None,
                monitors=None):
    if upstream:
        # ONE ROW PER DECLARED LABEL, even here: a whole case that vanishes
        # behind a single line is the same silence review R4 was about.
        for label in declared_labels(path) or ["-"]:
            table.cell(case, origin, "3-transport", label,
                       "not-checked(upstream: %s)" % upstream, upstream)
        return
    out = os.path.join(work, case, "out")
    log = os.path.join(work, case, "log")
    done = run([VEVAL, "transport", path, "--top", "top", "--out", out,
                "--log", log])
    kept = table.keep("%s.stage3.txt" % case,
                      done.stdout + "\n--- stderr ---\n" + done.stderr)
    if done.returncode != 0:
        first = (done.stderr.strip().splitlines() or ["no message"])[0]
        table.cell(case, origin, "3-transport", "-",
                   "unsupported(elaboration)",
                   first.replace(ROOT + "/", ""), None, [kept])
        return
    answered = set()
    reach = json.load(open(os.path.join(log, "reach.json")))
    graph = json.load(open(os.path.join(log, "graph.json")))
    routes = {(r["entry"], r["instance"]): r for r in graph.get("records", [])}
    # WHAT THE LOWERING SAID IT CARRIED. `reach.json' leaves the reason
    # empty for a blocked landing on this corpus, so the detail comes from
    # the transport record, and it is never invented.
    carried = {}
    detail = os.path.join(log, "transport.json")
    if os.path.exists(detail):
        for row in json.load(open(detail)).get("transports", []):
            carried[(row["property"], row["instance"])] = row

    def why(entry_name, instance, fallback):
        row = carried.get((entry_name, instance))
        if not row:
            return fallback
        return ("%s; round_trip=%s certified=%s arrived=%s dropped=%s"
                % (fallback, row.get("round_trip"), row.get("certified"),
                   row.get("arrived"), row.get("dropped")))
    target = "top.u_%s" % family
    for entry in reach["entries"]:
        if entry["kind"] != "property":
            continue
        label = entry["entry"].split(".", 1)[1]
        answered.add(label)
        landings = {row["instance"]: row for row in entry["full"]}
        partial = {row["instance"]: row for row in entry.get("partial") or []}
        blocked = {row["instance"]: row for row in entry.get("blocked") or []}
        if target in landings:
            record = routes.get((entry["entry"], target)) or {}
            hops = record.get("route") or []
            edges = [hop.get("edge") for hop in hops]
            good = len(hops) == 1 and edges == [target]
            table.cell(case, origin, "3-transport", label,
                       "supported" if good else "run-error(route)",
                       ("full at %s, one %s hop over %s"
                        % (target, hops[0].get("kind") if hops else "?",
                           edges))
                       if good else
                       "full at %s, and the route is %s" % (target, edges),
                       None, [kept],
                       {"source_entry": entry["entry"],
                        "source_instance": "top",
                        "target_instance": target,
                        "route": edges})
        elif target in partial:
            table.cell(case, origin, "3-transport", label,
                       "unsupported(partial)",
                       why(entry["entry"], target,
                           partial[target].get("reason") or "arrived in part"),
                       None, [kept], {"target_instance": target})
        elif target in blocked:
            table.cell(case, origin, "3-transport", label,
                       "unsupported(blocked)",
                       why(entry["entry"], target,
                           blocked[target].get("reason")
                           or "blocked, with no reason stated in reach.json"),
                       None, [kept], {"target_instance": target})
        else:
            table.cell(case, origin, "3-transport", label,
                       "unsupported(no landing)",
                       "the lowering records no landing at %s" % target,
                       None, [kept], {"target_instance": target})
    # EVERY DECLARED LABEL GETS A ROW. `reach.json' has an entry only for a
    # property the lowering handled; one it never reached would otherwise
    # disappear from the table entirely (review R4).
    for label in declared_labels(path):
        if label in answered:
            continue
        earlier = (monitors or {}).get(label, "")
        if earlier.startswith("unsupported"):
            table.cell(case, origin, "3-transport", label,
                       "not-checked(upstream: it did not become a monitor)",
                       "stage 2 recorded %s for this label, so there was "
                       "nothing for the lowering to carry" % earlier,
                       None, [kept], {"target_instance": target})
        else:
            table.cell(case, origin, "3-transport", label,
                       "not-checked(the tool exited cleanly and said "
                       "nothing about this label)",
                       "`reach.json' has no entry for it, and stage 2 "
                       "recorded %r -- so the lowering never reached it, "
                       "which is a different fact from a landing that was "
                       "blocked" % (earlier or "nothing"),
                       None, [kept], {"target_instance": target})


# ---------------------------------------------------------------------------
# stage 4: four consumers of a real product
# ---------------------------------------------------------------------------

def score_listing(targets, premises, listed):
    """What a backend's property list is worth: targets AND premises.

    The spec asks for both in the list. Scoring on the targets alone let a
    product whose premise the backend never listed come out `supported'
    (review R2). One function, so the check can test the rule the table
    actually uses and the two cannot drift (review, minor 1).
    """
    missing_targets = sorted(set(targets) - set(listed))
    missing_premises = sorted(set(premises) - set(listed))
    if missing_targets and missing_premises:
        observed = "unsupported(missing targets and premises)"
    elif missing_targets:
        observed = "unsupported(missing targets)"
    elif missing_premises:
        observed = "unsupported(missing premises)"
    else:
        observed = "supported"
    return observed, missing_targets, missing_premises


def stage4(table, case, origin, product, design, top, work):
    """sby's translator, yosys compiling, ebmc's list, pyslang reading."""
    import consflow_contract as contract                # noqa: F401

    # -- sby-translator: does the wrapper get written at all --------------
    job = os.path.join(work, "%s.job.json" % case)
    kept = None
    engine = os.path.join(ROOT, "scripts", "sby_engine.py")
    cell = os.path.join(work, "%s.cell" % case)
    os.makedirs(cell, exist_ok=True)
    # THE REQUEST THE ADAPTER WOULD SEND, minus the run: `prepare_only'
    # stops after the wrapper is written. Its shape is scripts/engines/sby.py
    # `request', so this is the same translator entry the real path uses.
    import consflow_product as product_reader
    manifest = product_reader.manifest(product)
    label = (manifest["assert_labels"] or list(manifest["targets"]))[0]
    request = {
        "product": product,
        "instance": manifest["instance"],
        "property": manifest["targets"][label]["source_entry"],
        "label": label,
        "module": manifest["module"],
        "work_dir": cell,
        "design_files": [design],
        "include_paths": [],
        "defines": [],
        "systemverilog": True,
        "wall_limit_s": None,
        "address_space_bytes": 0,
        "oss_cad_bin": os.path.dirname(which("yosys") or ""),
        "engines": "smtbmc boolector",
        "stages": [["prepare", "prove", 1, None]],
        "job_id": "support-table",
        "supervised": False,
        "prepare_only": True,
    }
    with open(job, "w") as handle:
        json.dump(request, handle)
    done = run([sys.executable, engine, "cell", "--request", job])
    kept = table.keep("%s.stage4.sby-translator.txt" % case,
                      done.stdout + "\n--- stderr ---\n" + done.stderr)
    prepared = "prepared" in done.stdout
    table.cell(case, origin, "4-consume", "sby-translator",
               "supported" if prepared else
               "run-error(exit %s)" % (done.returncode,),
               ("wrapper written; the translator accepted the product. "
                "This is NOT evidence that yosys read it -- that is the "
                "next cell")
               if prepared else
               ((done.stdout + done.stderr).strip().splitlines() or
                ["no message"])[-1],
               None, [kept], {"label": label})

    # -- sby-compile: yosys actually reads it -----------------------------
    wrapper = None
    for base, _, names in os.walk(cell):
        for name in names:
            if name == "top.v":
                wrapper = os.path.join(base, name)
    if which("yosys") is None:
        table.cell(case, origin, "4-consume", "sby-compile",
                   "dependency-missing(yosys)", "yosys is not on PATH")
    elif wrapper is None:
        table.cell(case, origin, "4-consume", "sby-compile",
                   "not-checked(upstream: the translator wrote no wrapper)",
                   "nothing to compile")
    else:
        # THE SAME READ AND PREP THE .sby FILE WOULD DO, on the same files
        # in the same order. Wrapper first, with -formal, then the design.
        sby_file = None
        for base, _, names in os.walk(cell):
            for name in names:
                if name.endswith(".sby"):
                    sby_file = os.path.join(base, name)
        # THE SAME OPTIONS THE REAL `.sby' USES, read out of one that was
        # actually written (evidence/lift/.../prove_d5.sby): `-sv' on both
        # reads, `-formal' on the wrapper. Dropping `-sv' from the design
        # read makes yosys reject a SystemVerilog port list, which is a
        # fact about the invocation and not about the product.
        script = ("read_verilog -sv -formal %s; read_verilog -sv %s; "
                  "prep -top %s" % (wrapper, design, top))
        if sby_file:
            body = open(sby_file).read()
            lines = [line.strip() for line in
                     body.split("[script]", 1)[-1].split("[files]", 1)[0]
                     .splitlines() if line.strip()]
            if lines:
                script = "; ".join(lines)
        done = run([which("yosys"), "-p", script, "-q"],
                   cwd=os.path.dirname(wrapper))
        kept = table.keep("%s.stage4.sby-compile.txt" % case,
                          "script: %s\n\n%s\n--- stderr ---\n%s"
                          % (script, done.stdout, done.stderr))
        table.cell(case, origin, "4-consume", "sby-compile",
                   "supported" if done.returncode == 0
                   else "unsupported(yosys exit %d)" % done.returncode,
                   "yosys read the wrapper and the design and prepped %s"
                   % top if done.returncode == 0
                   else (done.stderr.strip().splitlines() or ["no message"])[-1],
                   None, [kept], {"script": script})

    # -- ebmc: its own property list --------------------------------------
    if not os.path.exists(EBMC):
        table.cell(case, origin, "4-consume", "ebmc",
                   "dependency-missing(ebmc)", "no third_party ebmc binary")
    else:
        listing = os.path.join(work, "%s.props.json" % case)
        # `--systemverilog', the flag scripts/engines/ebmc.py passes for a
        # SystemVerilog frontend. Without it a `.v' design with a
        # SystemVerilog port list is rejected, which is a fact about the
        # invocation and not about the product.
        done = run([EBMC, product, design, "--top", top, "--systemverilog",
                    "--json-properties", listing])
        kept = table.keep("%s.stage4.ebmc.txt" % case,
                          done.stdout + "\n--- stderr ---\n" + done.stderr)
        if done.returncode != 0 or not os.path.exists(listing):
            table.cell(case, origin, "4-consume", "ebmc",
                       "unsupported(ebmc exit %d)" % done.returncode,
                       (done.stderr.strip().splitlines() or ["no message"])[-1],
                       None, [kept])
        else:
            listed = json.load(open(listing))
            names = {row["name"].split(".")[-1] for row in listed}
            import consflow_product as product_reader
            manifest = product_reader.manifest(product)
            targets = set(manifest["assert_labels"])
            premises = set(manifest["assume_labels"])
            observed, missing_targets, missing_premises = score_listing(
                targets, premises, names)
            table.cell(case, origin, "4-consume", "ebmc", observed,
                       "ebmc listed %d propert(ies); %d target(s) %s; "
                       "%d premise(s) %s"
                       % (len(listed), len(targets),
                          "all present" if not missing_targets
                          else "missing %s" % missing_targets,
                          len(premises),
                          "all present" if not missing_premises
                          else "missing %s" % missing_premises),
                       None, [kept, os.path.relpath(listing, table.out)],
                       {"listed": sorted(names),
                        "targets": sorted(targets),
                        "premises": sorted(premises),
                        "targets_present": sorted(targets & names),
                        "premises_present": sorted(premises & names),
                        "missing_targets": missing_targets,
                        "missing_premises": missing_premises})

    # -- pyslang: the product and the design, together --------------------
    try:
        import pyslang
    except ImportError as failure:
        table.cell(case, origin, "4-consume", "pyslang",
                   "dependency-missing(pyslang)", str(failure))
        return
    try:
        compilation = pyslang.Compilation()
        for path in (product, design):
            compilation.addSyntaxTree(pyslang.SyntaxTree.fromFile(path))
        diagnostics = compilation.getAllDiagnostics()
        engine_ = pyslang.DiagnosticEngine(compilation.sourceManager)
        text = engine_.reportAll(compilation.sourceManager, diagnostics)
        errors = at_error_level(pyslang, engine_, diagnostics)
    except Exception as failure:                       # noqa: BLE001
        table.cell(case, origin, "4-consume", "pyslang",
                   "run-error(%s)" % type(failure).__name__, str(failure)[:200])
        return
    kept = table.keep("%s.stage4.pyslang.txt" % case,
                      text or "(no diagnostics)")
    undeclared = [d for d in errors if "Undeclared" in str(d.code)]
    table.cell(case, origin, "4-consume", "pyslang",
               "supported" if not errors else "unsupported(%d error(s))"
               % len(errors),
               "every name resolved; no undeclared signal" if not errors
               else "%d error(s), %d of them undeclared identifiers"
               % (len(errors), len(undeclared)),
               None, [kept])


# ---------------------------------------------------------------------------
# stage 5: two implementations on one window
# ---------------------------------------------------------------------------

VEVAL_VERDICT = re.compile(
    r"^(\S+)\s+->\s+(\S+)\s+:\s+\S+\s+(refuted|bounded-clean|proved-with-bound|proved|"
    r"unknown|unsupported)(?:\s+\(bound (\d+)\))?")


def parse_veval_prove(text):
    """`veval prove' output, read exactly -- no `.*proved.*'."""
    out = {}
    for line in text.splitlines():
        match = VEVAL_VERDICT.match(line.strip())
        if not match:
            continue
        entry, instance, word, bound = match.groups()
        if word in ("bounded-clean", "proved-with-bound"):
            # `proved-with-bound' is the word older logs used.
            state, at = "bounded-clean", int(bound) if bound else None
        elif word == "refuted":
            state, at = "refuted", None
        elif word == "proved":
            state, at = "proved", None
        else:
            state, at = word, None
        out[entry.split(".", 1)[1]] = {"state": state, "bound": at,
                                       "instance": instance, "line": line.strip()}
    return out


EBMC_PROVED_BOUND = re.compile(r"^PROVED up to bound (\d+)$")


def parse_ebmc_status(status):
    """`engines/verdict.py' grammar, applied to ebmc's own words."""
    match = EBMC_PROVED_BOUND.match(status.strip())
    if match:
        return {"state": "bounded-clean", "bound": int(match.group(1))}
    if status.strip() == "REFUTED":
        return {"state": "refuted", "bound": None}
    if status.strip() == "PROVED":
        return {"state": "proved", "bound": None}
    return {"state": status.strip(), "bound": None}


HAND = re.compile(r"^//\s+(\w+)\s+(hold|refuted at t=(\d+))\s*$")


def hand_verdicts(path):
    """The corpus's own `:hand-verdicts:' block, read as data.

    The verdicts were written into the file before anything was run, and
    this reads them back, so what the table compares against is the
    written answer and never its own output.
    """
    out, inside = {}, False
    for line in open(path).read().splitlines():
        if ":hand-verdicts:" in line:
            inside = True
            continue
        if inside and ":end:" in line:
            break
        if not inside:
            continue
        match = HAND.match(line)
        if match:
            out[match.group(1)] = {
                "verdict": "bounded-clean" if match.group(2) == "hold"
                           else "refuted",
                "tick": int(match.group(3)) if match.group(3) else None}
    return out


def first_refuting_bound(command_for, labels, ceiling):
    """The smallest bound at which each label flips to refuted.

    That bound is a RECOVERED LOGICAL TICK: below it the window is clean,
    at it the violation is settled. It is not a trace length and not an
    engine step, and where a side never flips the field stays null.

    Returns (ticks, trail). `trail' is every bound's whole state map, so a
    reader can audit the sequence a tick was read off, with the summary
    checkable against it (review M2).
    """
    found, trail = {}, []
    for n in range(0, ceiling + 1):
        states = command_for(n)
        trail.append({"bound": n,
                      "states": {label: (states.get(label) or {}).get("state")
                                 for label in labels}})
        for label in labels:
            if label in found:
                continue
            if (states.get(label) or {}).get("state") == "refuted":
                found[label] = n
    return {label: found.get(label) for label in labels}, trail


def stage5(table, case, origin, path, bound, work):
    """The crosscheck families, on a window whose correspondence is shown."""
    if not os.path.exists(EBMC):
        table.cell(case, origin, "5-semantics", "-",
                   "dependency-missing(ebmc)", "no third_party ebmc binary")
        return
    listing = os.path.join(work, "%s.ebmc.json" % case)
    left = run([EBMC, path, "--top", "top", "--bound", str(bound),
                "--json-result", listing])
    right = run([VEVAL, "prove", path, "--top", "top", "--bound", str(bound)])
    kept_left = table.keep("%s.stage5.ebmc.txt" % case,
                           left.stdout + "\n--- stderr ---\n" + left.stderr)
    kept_right = table.keep("%s.stage5.veval.txt" % case,
                            right.stdout + "\n--- stderr ---\n" + right.stderr)
    if not os.path.exists(listing):
        table.cell(case, origin, "5-semantics", "-",
                   "run-error(ebmc wrote no result)",
                   (left.stderr.strip().splitlines() or ["no message"])[-1],
                   None, [kept_left])
        return
    ebmc = {}
    for row in json.load(open(listing)).get("properties", []):
        ebmc[row["identifier"].split(".")[-1]] = parse_ebmc_status(row["status"])
    ours = parse_veval_prove(right.stdout)
    hand = hand_verdicts(path)

    for label in sorted(set(ebmc) | set(ours)):
        want = hand.get(label, {}).get("verdict")
        if want is None:
            want = ("bounded-clean" if label.startswith("ok_")
                    else "refuted" if label.startswith("bad_") else None)
        mine, theirs = ours.get(label), ebmc.get(label)
        if mine is None or theirs is None:
            table.cell(case, origin, "5-semantics", label,
                       "not-checked(one side produced no verdict)",
                       "ebmc: %s; veval: %s" % (theirs, mine), None,
                       [kept_left, kept_right])
            continue
        agree = mine["state"] == theirs["state"]
        expected = ("supported" if want is None else
                    "supported" if want else None)
        observed = "supported" if agree else "unsupported(disagreement)"
        # The hand verdict is the expectation; agreement alone is not.
        if want is not None:
            correct = mine["state"] == want and theirs["state"] == want
            observed = "supported" if correct else "unsupported(%s)" % (
                "disagreement" if not agree else "both differ from the hand "
                "verdict")
            expected = "supported"
        table.cell(case, origin, "5-semantics", label, observed,
                   "hand verdict %s; ebmc %s%s; veval %s%s"
                   % (want or "none",
                      theirs["state"],
                      " (bound %s)" % theirs["bound"] if theirs["bound"] is not None else "",
                      mine["state"],
                      " (bound %s)" % mine["bound"] if mine["bound"] is not None else ""),
                   expected, [kept_left, kept_right],
                   {"hand_verdict": want, "ebmc": theirs, "veval": mine,
                    "agree": agree,
                    "veval_instance": mine.get("instance")})

    # THE TICK, MEASURED SEPARATELY. A verdict at one bound and the cycle
    # the violation is settled at are two different facts, and the spec asks
    # for them apart: a verdict may agree while the tick does not.
    refuting = sorted(label for label, row in hand.items()
                      if row["verdict"] == "refuted")
    if not refuting:
        return

    def ebmc_at(n):
        listing_n = os.path.join(work, "%s.ebmc.%d.json" % (case, n))
        command = [EBMC, path, "--top", "top", "--bound", str(n),
                   "--json-result", listing_n]
        done = run(command)
        table.keep("%s.stage5.ebmc.bound%d.txt" % (case, n),
                   "command: %s\n\n%s\n--- stderr ---\n%s"
                   % (" ".join(command), done.stdout, done.stderr))
        if not os.path.exists(listing_n):
            return {}
        return {row["identifier"].split(".")[-1]:
                parse_ebmc_status(row["status"])
                for row in json.load(open(listing_n)).get("properties", [])}

    def veval_at(n):
        command = [VEVAL, "prove", path, "--top", "top", "--bound", str(n)]
        done = run(command)
        table.keep("%s.stage5.veval.bound%d.txt" % (case, n),
                   "command: %s\n\n%s\n--- stderr ---\n%s"
                   % (" ".join(command), done.stdout, done.stderr))
        return parse_veval_prove(done.stdout)

    theirs, ebmc_trail = first_refuting_bound(ebmc_at, refuting, bound)
    mine, veval_trail = first_refuting_bound(veval_at, refuting, bound)
    ladder = [os.path.join("raw", "%s.stage5.%s.bound%d.txt" % (case, who, n))
              for who in ("ebmc", "veval") for n in range(0, bound + 1)]
    for label in refuting:
        want = hand[label]["tick"]
        got_left, got_right = theirs[label], mine[label]
        if got_left is None or got_right is None:
            table.cell(case, origin, "5-tick", label,
                       "not-checked(one side never flipped within the bound)",
                       "ebmc %s, veval %s, ceiling %d"
                       % (got_left, got_right, bound), None,
                       [kept_left, kept_right] + ladder,
                       {"hand_tick": want, "ebmc_tick": got_left,
                        "veval_tick": got_right,
                        "ebmc_trail": [row["states"].get(label)
                                       for row in ebmc_trail],
                        "veval_trail": [row["states"].get(label)
                                        for row in veval_trail]})
            continue
        same = got_left == got_right == want
        table.cell(case, origin, "5-tick", label,
                   "supported" if same else "unsupported(tick disagreement)",
                   "hand computed t=%s; the smallest bound at which ebmc "
                   "refutes is %d and veval %d"
                   % (want, got_left, got_right),
                   "supported", [kept_left, kept_right] + ladder,
                   {"hand_tick": want, "ebmc_tick": got_left,
                    "veval_tick": got_right,
                    "sides_agree": got_left == got_right,
                    # THE WHOLE SEQUENCE, bound 0 upward, so a reader can
                    # see where each side flipped and not just be told.
                    "ebmc_trail": [row["states"].get(label)
                                   for row in ebmc_trail],
                    "veval_trail": [row["states"].get(label)
                                    for row in veval_trail]})


# ---------------------------------------------------------------------------
# the run
# ---------------------------------------------------------------------------

def family_cases(table, work, sv_tests=None):
    families = sorted(name[:-3] for name in os.listdir(FAMILIES)
                      if name.endswith(".sv"))
    for family in families:
        path = os.path.join(FAMILIES, "%s.sv" % family)
        case = family
        stage1_veval(table, case, "family", path, family)
        stage1_pyslang(table, case, "family", path)
        stage2(table, case, "family", path, family, family)
        stage3_original(table, case, "family", path)

        xfer = os.path.join(XFER, "%s.sv" % family)
        if not os.path.exists(xfer):
            continue
        xcase = "%s.xfer" % family
        veval_cell = stage1_veval(table, xcase, "xfer", xfer, "top")
        stage1_pyslang(table, xcase, "xfer", xfer)
        upstream = (None if veval_cell["observed"] == "supported"
                    else "the transfer version did not elaborate: %s"
                         % veval_cell["reason"])
        monitors = stage2(table, xcase, "xfer", xfer, "top", family)
        # STAGE 3 STANDS ON STAGE 2. Transport carries a monitor, so with
        # no monitor there is nothing to carry and nothing to run: the
        # cells say `not-checked(upstream ...)' and no `veval transport'
        # is started (spec §5's dependency rule; review B2).
        if monitors and "__upstream__" in monitors:
            upstream = upstream or monitors["__upstream__"]
        stage3_xfer(table, xcase, "xfer", xfer, family, work, upstream,
                    monitors)


def crosscheck_cases(table, work, bound):
    for name in sorted(os.listdir(CROSSCHECK)):
        if not name.endswith(".sv"):
            continue
        path = os.path.join(CROSSCHECK, name)
        case = "crosscheck.%s" % name[:-3]
        stage1_veval(table, case, "crosscheck", path, "top")
        stage1_pyslang(table, case, "crosscheck", path)
        stage2(table, case, "crosscheck", path, "top", name[:-3])
        stage5(table, case, "crosscheck", path, bound, work)


PRODUCTS = [
    ("sby_unit", "docs/report/evidence/lift/reproduce/sby_unit/out/"
                 "sby_acc_pe_spec.sv", "test/tools/sby_unit_design.v",
     "sby_acc_pe_spec"),
    ("discharge_unit", "docs/report/evidence/lift/reproduce/workflow/out/"
                       "chain_spec.sv",
     "docs/report/evidence/lift/reproduce/discharge_design.v", "chain_spec"),
    ("handshake_valid_unit",
     "docs/report/evidence/lift/reproduce/handshake/out/"
     "handshake_ff_spec.sv", "test/tools/handshake_valid_unit_design.v",
     "handshake_ff_spec"),
]


def product_cases(table, work):
    for name, product, design, top in PRODUCTS:
        product = os.path.join(ROOT, product)
        design = os.path.join(ROOT, design)
        case = "product.%s" % name
        if not os.path.exists(product) or not os.path.exists(design):
            table.cell(case, "product", "4-consume", "-",
                       "not-checked(the saved product is not there)",
                       "%s / %s" % (product, design))
            continue
        stage4(table, case, "product", product, design, top, work)


def sv_tests_cases(table, root, selected):
    for row in selected:
        path = os.path.join(root, row["file"])
        case = "sv-tests.%s" % row["name"]
        # A NEGATIVE TEST IS ONLY A STAGE-1 EXPECTATION WHEN IT IS MEANT TO
        # FAIL AT STAGE 1. `:type: simulation' with `:should_fail_because:'
        # says the test fails when RUN; the text is legal and a front end
        # that accepts it is right to. Reading every negative test as "must
        # be rejected here" would score a correct acceptance as a failure.
        # `:type:' names the stages the test is meant for. Absent, the
        # sv-tests runner takes all of them, so a negative test with no
        # `:type:' is a language negative and does belong at stage 1;
        # `:type: simulation' alone does not.
        kinds = (row.get("type") or "").split()
        early = (not kinds
                 or any(kind in ("parsing", "elaboration") for kind in kinds))
        expected = ("unsupported"
                    if row.get("should_fail_because") and early else None)
        top = row.get("top_module") or "top"
        stage1_veval(table, case, "sv-tests", path, top, expected)
        stage1_pyslang(table, case, "sv-tests", path, expected)
        for stage in ("2-monitor", "3-transport", "4-consume", "5-semantics"):
            table.cell(case, "sv-tests", stage, "-",
                       "not-applicable(a language micro-test: it has no "
                       "hierarchy, no product and no hand verdict, so only "
                       "stage 1 applies)",
                       "tags %s" % row.get("tags"), None, [],
                       {"license": "ISC", "sv_tests_file": row["file"],
                        "sv_tests_type": row.get("type"),
                        "expectation_applies_at_stage_1": early,
                        "should_fail_because": row.get("should_fail_because")})


def counts(cells):
    """The two counts, kept apart."""
    support, agreement = {}, {"pass": 0, "fail": 0, "n/a": 0}
    for row in cells:
        kind = row["observed"].split("(")[0]
        support[kind] = support.get(kind, 0) + 1
        agreement[row["check"]] += 1
    return {"by_observed": support, "by_check": agreement}


def markdown(document):
    lines = ["# SVA support table", "",
             "Generated by `scripts/sva_support_table.py`. Every cell says "
             "what was observed, what was expected where there is a prior "
             "basis for one, whether they agree, and the tool's own reason.",
             "", "## Two counts, kept apart", "",
             "**By `observed` -- how much is supported today:**", "",
             "| observed | cells |", "| --- | --- |"]
    for key, value in sorted(document["counts"]["by_observed"].items()):
        lines.append("| `%s` | %d |" % (key, value))
    lines += ["", "**By `check` -- how much matches what was already known:**",
              "", "| check | cells |", "| --- | --- |"]
    for key in ("pass", "fail", "n/a"):
        lines.append("| `%s` | %d |" % (key, document["counts"]["by_check"][key]))
    lines += ["", "A correct refusal is `observed: unsupported` with "
                  "`expected: unsupported` and `check: pass`. It is counted "
                  "as unsupported in the first table and as a pass in the "
                  "second, and it is never rewritten as supported.", ""]
    for stage in sorted({row["stage"] for row in document["cells"]}):
        lines += ["## Stage %s" % stage, "",
                  "| case | origin | unit | observed | expected | check | reason |",
                  "| --- | --- | --- | --- | --- | --- | --- |"]
        for row in document["cells"]:
            if row["stage"] != stage:
                continue
            reason = str(row["reason"]).replace("|", "\\|")
            lines.append("| `%s` | %s | `%s` | `%s` | %s | **%s** | %s |"
                         % (row["case"], row["origin"], row["unit"],
                            row["observed"],
                            "`%s`" % row["expected"] if row["expected"]
                            else "—", row["check"], reason[:150]))
        lines.append("")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--sv-tests", metavar="DIR")
    parser.add_argument("--bound", type=int, default=6)
    parser.add_argument("--only", action="append", default=[],
                        choices=("families", "crosscheck", "products",
                                 "sv-tests"))
    args = parser.parse_args()
    sys.path.insert(0, os.path.join(ROOT, "scripts"))

    table = Table(os.path.abspath(args.out))
    wanted = args.only or ["families", "crosscheck", "products", "sv-tests"]
    with tempfile.TemporaryDirectory() as work:
        if "families" in wanted:
            family_cases(table, work)
        if "crosscheck" in wanted:
            crosscheck_cases(table, work, args.bound)
        if "products" in wanted:
            product_cases(table, work)
        if "sv-tests" in wanted:
            lock = json.load(open(os.path.join(ROOT, "test",
                                               "devdeps.lock.json")))
            entry = next(e for e in lock["dependencies"]
                         if e["name"] == "sv-tests")
            local = None
            env = os.path.join(ROOT, "test", "devdeps.env.json")
            if os.path.exists(env):
                for row in json.load(open(env))["dependencies"]:
                    if row["name"] == "sv-tests":
                        local = os.path.expanduser(row["local_path"])
            local = args.sv_tests or local
            if not local or not os.path.isdir(local):
                table.cell("sv-tests", "sv-tests", "1-read", "-",
                           "dependency-missing(sv-tests)",
                           "no tree at %r; the environment file says where "
                           "it lives on this machine" % local)
            else:
                SHORTEN.append(local)
                sv_tests_cases(table, local, entry["selected_files"])

    document = {
        "schema": "veval-sva-support-table/1",
        "git_head": run(["git", "rev-parse", "HEAD"]).stdout.strip(),
        "bound": args.bound,
        "counts": counts(table.cells),
        "cells": table.cells,
    }
    with open(os.path.join(table.out, "support-table.json"), "w") as handle:
        json.dump(document, handle, indent=1)
    with open(os.path.join(table.out, "support-table.md"), "w") as handle:
        handle.write(markdown(document))
    print("%d cells -> %s" % (len(table.cells), table.out))
    for key, value in sorted(document["counts"]["by_observed"].items()):
        print("  observed %-22s %d" % (key, value))
    for key in ("pass", "fail", "n/a"):
        print("  check    %-22s %d" % (key, document["counts"]["by_check"][key]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
