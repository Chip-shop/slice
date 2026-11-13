#!/usr/bin/env python3
"""Known answers for the LIVENESS FAIL-CLOSED REFUSAL.

Ruled in docs/archive/context-20261030/PLAN.md (`SVA support matrix' item 1, 2026-08-08): a property
whose monitor automaton is not safety-only has NO finite-trace violation --
the monitor is built for the property's negation, and when that negation is
not co-safety the error line is constant false for the liveness part, so the
`AG(!error)' obligation every engine is handed collapses to AG(true) and comes
back `proved' whatever the design does.  PLENA's `fetch_progress' was recorded
`proved' exactly this way.  The fix is FAIL CLOSED: refuse the property with a
verdict of its own, before any engine is asked, on every proving path.

What that promises is only visible from outside, which is what this checks,
on test/tools/liveness_unit.sv (three properties, one leaf, all landing at
u_dut.u_pe):

  A  THE CLASSIFIER IS SEMANTIC.  `veval automaton' reports the acceptance
     kind of the automaton Spot built: `s_eventually' is safety + liveness,
     the weak-until rc_* shape and the always-style property are safety.  A
     keyword filter would flag both temporal spellings; the automaton class
     separates them.

  B  THE TRANSPORT PROVING PATH, `--prove'.  The liveness landing is recorded
     `unsupported' in verdicts.json -- never `proved', never `unknown' (an
     unknown is what the sby escalation reads, and an unsupported row must
     never be escalated) -- with the refusal sentence on its line and no
     `engine' field.  The run summary counts the refusal so a table can cite
     it.  The weak-until SAFETY property is decided normally (`proved'), and
     the always-style known answer of prove_verdicts_unit.sv is unchanged
     (`proved'): the refusal catches liveness and nothing else.

  C  THE PRODUCT SAYS SO.  The module spec's `proof:' line for the liveness
     entry reads `unsupported (liveness: ...)', so a reader of the product is
     told the property was refused rather than left to read `unknown' as
     "nobody tried".

  D  NO ENGINE DECIDES IT.  The refusal lives at the one choke point every
     in-process attempt goes through (prove::prove), so `--engine bdd' and the
     bounded engine refuse identically -- the word `proved' never appears for
     the liveness property under any engine, and neither does `refuted': a
     finite trace cannot witness the violation either.

The sby escalation half of the same rule -- an unsupported row is never
escalated, and a liveness row that somehow reached the engine is refused there
too (SbyEngine.cpp rule 4) -- is pinned by test/tools/sby_check.py, which has
the solver this suite deliberately does not need.

USAGE
-----
    python3 test/tools/liveness_check.py
    VEVAL=/path/to/veval python3 test/tools/liveness_check.py

Needs Spot's ltl2tgba (as every monitor does); stops rather than skips when it
is missing, because a suite that silently skipped every section would report
success for a refusal nobody exercised.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
CORPUS = os.path.join(ROOT, "test", "tools", "liveness_unit.sv")
TOP = "liveness_unit"
PE = "liveness_unit.u_dut.u_pe"

REFUSAL = "liveness: no finite-trace violation; safety fragment only"

failures = 0


def check(ok, what):
    global failures
    print(("ok  " if ok else "FAIL ") + what)
    if not ok:
        failures += 1


def run(args, timeout=1800):
    if sys.platform == "darwin" and "--prove" in args:
        args = [*args, "--prove-memory", "0"]
    done = subprocess.run([VEVAL] + args, capture_output=True, text=True,
                          timeout=timeout)
    if done.returncode != 0:
        print(done.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"veval exited {done.returncode} on {' '.join(args)}")
    return done


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit(f"no veval at {VEVAL}; build first or set $VEVAL")
    if subprocess.run(["sh", "-c", "ltl2tgba --version >/dev/null 2>&1"]
                      ).returncode != 0:
        raise SystemExit("ltl2tgba (Spot) is not on PATH; every section here "
                         "needs a monitor, so nothing can be checked without it")

    print("== A. the classifier is the automaton's acceptance, not a keyword")
    kinds = dict(re.findall(
        r"^liveness_unit\.(\w+):.*\n\s+kind\s+(.+)$",
        run(["automaton", CORPUS, "--top", TOP]).stdout, re.M))
    check(kinds.get("p_fetch_progress") == "safety + liveness",
          "s_eventually: the negated automaton needs Buechi acceptance")
    check(kinds.get("p_low_until_stream") == "safety",
          "weak until with no eventuality is SAFETY -- the rc_* shape must "
          "not be flagged")
    check(kinds.get("p_clear_zeroes") == "safety",
          "and the always-style property is safety, as it always was")

    print("\n== B. the --prove path refuses liveness and decides the rest")
    work = tempfile.mkdtemp(prefix="veval_liveness_")
    try:
        out, log = os.path.join(work, "out"), os.path.join(work, "log")
        done = run(["transport", CORPUS, "--top", TOP,
                    "--out", out, "--log", log, "--prove"])
        rows = {(v["instance"], v["property"]): v
                for v in json.load(open(os.path.join(log, "verdicts.json")))
                ["verdicts"]}

        row = rows[(PE, "liveness_unit.p_fetch_progress")]
        check(row["status"] == "unsupported",
              "p_fetch_progress @ u_pe is `unsupported' -- its own word, "
              "never `proved' and never `unknown'")
        check(REFUSAL in row["detail"],
              "with the refusal sentence on the line")
        check("isSafetyOnly false" in row["detail"],
              "stated in the monitor's own terms, so the reader can go from "
              "the record to `veval automaton' and find the same fact")
        check("engine" not in row and "escalated_from" not in row,
              "and no engine is claimed for a property no engine was asked")

        row = rows[(PE, "liveness_unit.p_low_until_stream")]
        check(row["status"] == "proved" and REFUSAL not in row["detail"],
              "p_low_until_stream (weak until, the PLENA rc_* shape) is "
              "DECIDED NORMALLY: proved, untouched by the refusal")
        row = rows[(PE, "liveness_unit.p_clear_zeroes")]
        check(row["status"] == "proved" and REFUSAL not in row["detail"],
              "p_clear_zeroes (always-style safety) keeps its verdict: proved")

        summary = re.search(r"^liveness fail-closed: (.*)$", done.stderr, re.M)
        check(bool(summary) and "1 landing(s) refused" in summary.group(1),
              "the run summary counts the refusal, so a table can cite it: "
              + (summary.group(1)[:80] if summary else "(no line)"))
        check("never escalated" in (summary.group(1) if summary else ""),
              "and says the row is out of the escalation's reach")

        print("\n== C. the product's own `proof:' line says refused, not "
              "untried")
        spec = open(os.path.join(out, "acc_pe_spec.sv")).read()
        entry = spec[spec.find("p_fetch_progress"):]
        proof = re.search(r"//\s*proof:\s*(.+)", entry)
        check(bool(proof) and proof.group(1).startswith("unsupported"),
              "the liveness entry's proof line begins `unsupported'")
        check(bool(proof) and "liveness" in proof.group(1),
              "and names liveness as the reason")
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print("\n== D. no engine decides it -- the refusal is at the choke point")
    for engine in (["--engine", "bdd"], []):
        stdout = run(["prove", CORPUS, "--top", TOP] + engine).stdout
        label = " ".join(engine) if engine else "the default bounded engine"
        fetch = [line for line in stdout.splitlines()
                 if "p_fetch_progress" in line]
        check(fetch and all("unsupported" in line for line in fetch),
              f"under {label}: every p_fetch_progress landing is unsupported")
        check(all("proved" not in line and "refuted" not in line
                  for line in fetch),
              "and neither `proved' nor `refuted' appears for it -- no finite "
              "trace can witness either")
        # The bounded engine answers a clean run `bounded-clean', never
        # `proved' (rule 7); bdd proves it outright.
        word = "proved" if engine else "bounded-clean"
        check(any("p_low_until_stream" in line and word in line
                  for line in stdout.splitlines()),
              f"while the weak-until safety property is still answered ({word})")

    print()
    if failures:
        print(f"{failures} FAILURE(S)")
        return 1
    print("all green")
    return 0


if __name__ == "__main__":
    sys.exit(main())
