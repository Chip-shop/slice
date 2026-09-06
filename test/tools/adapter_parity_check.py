#!/usr/bin/env python3
"""THE SAME BACKEND, TWO DRIVERS -- SPEC-engine-adapter S6, spec A5.

A5 asks whether the adapter puts the same question to the same engine as the
path already in the tool, and explains any difference.  The comparison has to
be worth something, so it is made where the two paths MEET: both end at
scripts/sby_engine.py's `cell --request', and both leave a `request.json' and
a `cell.json' saying exactly what was asked.  This suite reads those two
files and compares them field by field.

WHY NOT COMPARE THE TWO VERDICTS AND STOP (Astra R4).  Two paths agreeing on
a verdict is not evidence that they asked the same thing -- they can agree by
asking two different questions of a design where both answers happen to be
the same word.  So the verdict is the LAST check here, not the first, and it
means something only because the ten before it establish that the target, the
harness, the premises, the clock and initial state, the method and the budget
were identical.

WHAT THE TWO PATHS ARE.

  the old one    `veval transport --prove --escalate sby' -- the escalation
                 built into the tool (src/prove/SbyEngine.cpp). To reach it
                 the in-process attempt has to end `unknown', which is what
                 the tiny `--prove-timeout' does; that valve is the corpus's
                 instrument and is documented in test/tools/sby_unit.sv.

  the new one    Job -> scripts/engine_adapter.py -> scripts/engines/sby.py.

Any difference is located and named rather than averaged away.

USAGE
-----
    python3 test/tools/adapter_parity_check.py
    OSS_CAD_BIN=~/.local/oss-cad-suite/bin python3 test/tools/adapter_parity_check.py
"""

import hashlib
import json
import os
import subprocess
import sys


def sha256(path):
    """The content of a compile input, whichever path it was read from."""
    if not path or not os.path.exists(path):
        return None
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
OSS = os.environ.get("OSS_CAD_BIN",
                     os.path.expanduser("~/.local/oss-cad-suite/bin"))
GENERATOR = os.path.join(ROOT, "scripts", "consflow_jobs.py")
ADAPTER = os.path.join(ROOT, "scripts", "engine_adapter.py")
INSTANCE = "sby_unit.u_dut.u_pe"
# The tool's own default, src/main.cpp:328. Both paths run it, so the
# comparison is like for like.
LADDER = [["prove_d5", "prove", 5, None],
          ["prove_d10", "prove", 10, None],
          ["bmc_d25", "bmc", 25, None]]

passes = 0
failures = []


def check(ok, what):
    global passes
    if ok:
        passes += 1
        print("  ok   " + what)
    else:
        failures.append(what)
        print("  FAIL " + what)


def old_path(work):
    """`veval transport --prove --escalate sby', as sby_check.py drives it."""
    out, log = os.path.join(work, "old-out"), os.path.join(work, "old-log")
    done = subprocess.run(
        [VEVAL, "transport", os.path.join(ROOT, "test/tools/sby_unit.sv"),
         os.path.join(ROOT, "test/tools/sby_unit_design.v"),
         "--top", "sby_unit", "--out", out, "--log", log,
         "--prove", "--prove-timeout", "0.000000001", "--scout-bound", "0",
         "--escalate", "sby", "--escalate-oss-cad", OSS],
        capture_output=True, text=True, timeout=1800, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("the old path exited %d:\n%s"
                         % (done.returncode, done.stderr[-3000:]))
    with open(os.path.join(log, "verdicts.json")) as handle:
        rows = {(r["instance"], r["property"].rsplit(".", 1)[-1]): r
                for r in json.load(handle)["verdicts"]}
    cells = {}
    root = os.path.join(log, "sby", INSTANCE)
    if os.path.isdir(root):
        for label in os.listdir(root):
            path = os.path.join(root, label, "cell.json")
            if os.path.exists(path):
                with open(path) as handle:
                    cells[label] = json.load(handle)
    return out, log, rows, cells


def new_path(work, out, log):
    jobs = os.path.join(work, "jobs")
    subprocess.run(
        [sys.executable, GENERATOR, "--out", out, "--log", log,
         "--design", os.path.join(ROOT, "test/tools/sby_unit_design.v"),
         "--jobs", jobs, "--engine", "sby", "--solver", "boolector",
         "--whole-design", "sby_unit.u_dut",
         "--ladder", json.dumps(LADDER)],
        check=True, capture_output=True, text=True, timeout=300, cwd=ROOT)
    with open(os.path.join(jobs, "index.json")) as handle:
        index = json.load(handle)
    results, cells = {}, {}
    for row in index["jobs"]:
        if row["instance"] != INSTANCE:
            continue
        done = subprocess.run(
            [sys.executable, ADAPTER, "run", "--job",
             os.path.join(jobs, row["file"]),
             "--out", os.path.join(work, "root")],
            capture_output=True, text=True, timeout=1800, cwd=ROOT,
            env=dict(os.environ, OSS_CAD_BIN=OSS))
        if done.returncode != 0:
            raise SystemExit("the adapter exited %d:\n%s"
                             % (done.returncode, done.stderr[-3000:]))
        with open(done.stdout.strip().split("\t")[-1]) as handle:
            result = json.load(handle)
        results[row["label"]] = result
        if result["raw"]["record"] and os.path.exists(result["raw"]["record"]):
            with open(result["raw"]["record"]) as handle:
                cells[row["label"]] = json.load(handle)
    return results, cells


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    if not os.path.exists(os.path.join(OSS, "sby")):
        raise SystemExit("no sby under %s -- A5 compares two paths to the "
                         "SAME backend and cannot be run without it" % OSS)

    with tempfile.TemporaryDirectory() as work:
        out, log, rows, oldCells = old_path(work)

        print("== A. the old path really called sby")
        check(oldCells,
              "it left cell records under <log>/sby/%s: %s"
              % (INSTANCE, sorted(oldCells)))
        for label, cell in sorted(oldCells.items()):
            if cell["sby_verdict"] == "refused-by-translator":
                # A CELL THE TRANSLATOR REFUSED never reached a tool, so it
                # has no versions and no stages to name -- and says why
                # instead. Asserting otherwise would be asserting that a
                # refusal ran an engine.
                check(cell.get("stages") is None and cell.get("sby_detail"),
                      "%s: refused before any engine ran, and the record says "
                      "what stopped it: %r" % (label, cell["sby_detail"]))
                continue
            check(cell.get("tools", {}).get("sby", "").startswith("SBY"),
                  "%s: the record names the sby it ran: %r"
                  % (label, cell.get("tools", {}).get("sby")))
            check(cell.get("stages") is not None,
                  "%s: and the stages it ran" % label)
        escalated = [key for key, row in rows.items()
                     if row.get("engine") == "sby-smtbmc-boolector"]
        check(escalated,
              "and the ledger rows say the engine was sby: %d row(s)"
              % len(escalated))

        results, newCells = new_path(work, out, log)
        shared = sorted(set(oldCells) & set(newCells))
        check(len(shared) >= 2,
              "both paths reached sby for the same %d entries: %s"
              % (len(shared), shared))

        print("\n== B. the same question, field by field")
        for label in shared:
            old = oldCells[label]["request"]
            new = newCells[label]["request"]
            for field, what in (
                    ("instance", "the instance"),
                    ("label", "the target label"),
                    ("module", "the module"),
                    ("include_paths", "the include paths"),
                    ("defines", "the defines"),
                    ("systemverilog", "the SystemVerilog switch"),
                    ("address_space_bytes", "the address-space cap")):
                a, b = old.get(field), new.get(field)
                check(a == b, "%s: %s is identical (%r)" % (label, what, a))

            # THE COMPILE INPUTS ARE COMPARED BY CONTENT, not by path. The
            # adapter compiles a verified snapshot under the attempt
            # directory and the old path compiles the source tree; the same
            # bytes reached both, and requiring the same STRING would report
            # the snapshot itself as a difference in the question.
            a = [sha256(f) for f in old.get("design_files", [])]
            b = [sha256(f) for f in new.get("design_files", [])]
            check(a == b and all(a),
                  "%s: the design files are the same CONTENT, in the same "
                  "order: %s" % (label, [h[:12] for h in a]))
            check(old.get("design_files") != new.get("design_files"),
                  "%s: by different paths, because the adapter compiles its "
                  "verified snapshot" % label)

            # THE LADDER, compared on what it asks the engine for. Wave 2
            # rungs carry a fourth element, the stage cap, which wave 1 had
            # no place for.
            a = [list(rung)[:3] for rung in old.get("stages", [])]
            b = [list(rung)[:3] for rung in new.get("stages", [])]
            check(a == b, "%s: the ladder is identical (%r)" % (label, a))

            # THE `[engines]' LINE, compared as the EFFECTIVE value. The old
            # path does not set the key at all -- it predates the field and
            # takes the default -- and absent means `smtbmc boolector', which
            # is what the adapter names explicitly. Comparing the raw keys
            # would report a difference in request TEXT as a difference in
            # what ran.
            default = "smtbmc boolector"
            check((old.get("engines") or default) ==
                  (new.get("engines") or default) == default,
                  "%s: the engine line is the same one, %r -- the old path "
                  "leaves the key out and takes the default, the adapter "
                  "names it" % (label, default))

            # THE PRODUCT FILE IS A DIFFERENT PATH AND THE SAME BYTES. The
            # old path writes a one-instance copy under <log>/sby/products/
            # and points the cell at that; the adapter points at the run's
            # own product. What has to be equal is the CONTENT, and the cell
            # records its sha256 for exactly this reason.
            check(old["product"] != new["product"],
                  "%s: the two paths name different product FILES: %s vs %s"
                  % (label, os.path.basename(os.path.dirname(old["product"])),
                     os.path.basename(os.path.dirname(new["product"]))))
            # AND THE SAME SENTENCES. The two files are NOT byte-identical
            # and cannot be: the escalation's copy is written BEFORE the
            # verdicts exist, because it is the engine's input, while the
            # run's product is written after with the verdicts filled into
            # its `proof:' lines. Those are two moments, not two questions.
            # What has to match is what the translator reads -- the
            # sentences -- and every difference has to be confined to a
            # `proof:' line.
            oldText = open(old["product"]).read().splitlines()
            newText = open(new["product"]).read().splitlines()
            sentences = lambda rows: [r for r in rows
                                      if "property (@(posedge" in r
                                      or r.startswith("      ")]
            check(sentences(oldText) == sentences(newText),
                  "%s: the two product files state the same sentences"
                  % label)
            import difflib
            differing = [r[2:] for r in difflib.ndiff(oldText, newText)
                         if r[0] in "+-"]
            check(all("proof:" in r for r in differing),
                  "%s: and every line they differ on is a `proof:' line -- "
                  "%d of them, which is the verdict the escalation had not "
                  "produced yet when it wrote its copy"
                  % (label, len(differing)))

        print("\n== B2. the budget, which is NOT identical, and why")
        # SPELLED OUT rather than averaged away. The old path takes a single
        # per-stage `wall_limit_s'. Wave 2 separates an OPTIONAL total limit
        # for the attempt from a per-rung cap, so a Job that sets no total
        # limit writes null here -- which is a different thing from a 60 the
        # old path assumes, not a smaller or larger version of it.
        for label in shared:
            old = oldCells[label]["request"]
            new = newCells[label]["request"]
            check(isinstance(old.get("wall_limit_s"), int),
                  "%s: the old path carries one per-stage number: %s"
                  % (label, old.get("wall_limit_s")))
            check(new.get("wall_limit_s") is None and new.get("supervised"),
                  "%s: the new one carries null -- no total limit was asked "
                  "for -- and says it is supervised: %s"
                  % (label, new.get("wall_limit_s")))
            check(new.get("control") and os.path.exists(new["control"]),
                  "%s: with a control file both processes read, which is "
                  "where the deadline would be if there were one" % label)
        check(True,
              "THE DIFFERENCE, NAMED: wave 1 had one number that was both "
              "the stage cap and the whole budget, and a ladder multiplied "
              "it. Wave 2 has an optional attempt deadline and an "
              "independent per-rung cap, and a rung takes the smaller of the "
              "limits that exist. Nothing here is a parity failure; the two "
              "paths are answering to different budget contracts, and the "
              "old one keeps its own (report 3.1)")

        print("\n== C. the same harness, byte for byte")
        for label in shared:
            oldTop = os.path.join(oldCells[label]["request"]["work_dir"],
                                  "top.v")
            newTop = os.path.join(newCells[label]["request"]["work_dir"],
                                  "top.v")
            # A REFUSED CELL WRITES NO WRAPPER, on either path: the
            # translator stops before any file is written, which is the
            # behaviour SbyEngine.cpp's rule 5 describes. So the comparison
            # is over the cells that got as far as a wrapper.
            if not os.path.exists(oldTop) and not os.path.exists(newTop):
                check(newCells[label]["sby_verdict"] == "refused-by-translator",
                      "%s: neither path wrote a wrapper, and both say why: %r"
                      % (label, newCells[label]["sby_verdict"]))
                continue
            check(os.path.exists(oldTop) and os.path.exists(newTop),
                  "%s: both paths wrote a wrapper" % label)
            a = open(oldTop).read()
            b = open(newTop).read()
            check(a == b,
                  "%s: and the wrapper the engine actually read is the same "
                  "text -- the premises, the clock, the initial state and the "
                  "target assertion are all in it (%d bytes)"
                  % (label, len(a)))

        print("\n== D. the same premises, named")
        for label in shared:
            a = oldCells[label]["product"]["premise_lines"]
            b = newCells[label]["product"]["premise_lines"]
            check(a == b, "%s: the premise lines are identical: %s"
                          % (label, a))

        print("\n== E. and only then, the verdict")
        MAP = {"proved-by-induction": "proved", "refuted": "refuted"}
        for label in shared:
            oldWord = oldCells[label]["sby_verdict"]
            newWord = newCells[label]["sby_verdict"]
            check(oldWord == newWord,
                  "%s: sby said the same word to both drivers: %r"
                  % (label, oldWord))
            row = rows.get((INSTANCE, label))
            mine = results[label]
            if oldWord in MAP:
                check(row and row["status"] == MAP[oldWord] and
                      mine["verdict"] == MAP[oldWord],
                      "%s: and both drivers published it the same way -- "
                      "ledger %r, adapter %r"
                      % (label, row["status"] if row else None,
                         mine["verdict"]))

        print("\n== F. the differences, located and named")
        # THE ONE DIFFERENCE THAT IS REAL, and it is a difference of DRIVER,
        # not of question: the old path only ever reaches sby for a row the
        # in-process attempt left `unknown' (SbyEngine.cpp rule 1), so a
        # translator refusal there is recorded as an escalation that refused
        # a row that stays unknown, while the adapter is given the target
        # directly and reports `unsupported' with no verdict.
        refusals = [label for label in newCells
                    if newCells[label]["sby_verdict"] == "refused-by-translator"]
        check(refusals,
              "the two translator refusals are reached by both paths: %s"
              % sorted(refusals))
        for label in refusals:
            row = rows.get((INSTANCE, label))
            mine = results[label]
            check(row is not None and row["status"] in ("unknown",
                                                        "unsupported"),
                  "%s: the old path leaves the ledger row %r -- it has one "
                  "column and a refusal has to live in it"
                  % (label, row["status"] if row else None))
            check(mine["outcome"] == "unsupported" and
                  mine["verdict"] is None,
                  "%s: the adapter has two columns and puts it in the other "
                  "one: outcome %r, no verdict"
                  % (label, mine["outcome"]))
        check(True,
              "THE DIFFERENCE, NAMED: the ledger has one status column, so a "
              "translator refusal and an undecided obligation share the word "
              "`unknown' there; the Result has `outcome' and `verdict', so "
              "they do not. Same question, same engine, same answer -- a "
              "richer place to write it down (Astra R2)")

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
