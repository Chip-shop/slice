#!/usr/bin/env python3
"""The smt2_convt probe produced things, and they match the written answers.

SPEC-generation-baseline A1.  Every shape has to have an SMT2 file that a
reader can look at, a cvc5 verdict, and the answer that was written down
before the probe existed -- and the two halves have to differ: the relation
against itself must be unsat, the relation against the WRONG variant must be
sat.  A probe where both came back the same way would be measuring nothing.

    python3 test/tools/smt2_probe_check.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from adapter_common import Report            # noqa: E402

report = Report()
check = report.check

PROBE = os.path.join(ROOT, "build", "smt2_probe")
CORPUS = os.path.join(ROOT, "test", "corpora", "probe", "shapes.sv")
ANSWERS = os.path.join(ROOT, "test", "corpora", "probe")
OSS = os.path.expanduser("~/.local/oss-cad-suite/bin")


def main():
    if not os.path.exists(PROBE):
        raise SystemExit("no build/smt2_probe -- "
                         "`cmake --build build --target smt2_probe'")

    print("== A. the answers were written before the probe ran")
    written = {}
    for name in sorted(os.listdir(ANSWERS)):
        if name.endswith(".answers"):
            written[name[:-len(".answers")]] = json.load(
                open(os.path.join(ANSWERS, name)))
    check(len(written) >= 15,
          "every shape has a .answers file: %d" % len(written))
    for shape, answer in sorted(written.items()):
        check(answer["expect_self"]["verdict"] == "unsat" and
              answer["expect_wrong"]["verdict"] == "sat",
              "%s: unsat against itself, sat against the wrong one" % shape)
        check(answer["expect_wrong"]["why"] and answer["wrong_is"],
              "  and it says what the wrong one gets wrong: %s"
              % answer["wrong_is"])
    corpus = open(CORPUS).read()
    for shape in written:
        check("module %s(" % shape in corpus or
              "module %s (" % shape in corpus,
              "the corpus has module %s" % shape)
        wrong = "w" + shape[1:]
        check("module %s(" % wrong in corpus,
              "  and its wrong variant %s" % wrong)
    check("TEST DATA" in corpus,
          "the corpus is labelled test data")
    check("SHAPE PROVENANCE" in corpus,
          "and the one shape copied from real RTL says where from")

    print("== B. the probe runs, and every shape produced a file")
    work = tempfile.mkdtemp(prefix="smt2-probe-")
    done = subprocess.run([PROBE, "--corpus", CORPUS, "--out", work],
                          capture_output=True, text=True, cwd=ROOT,
                          env=dict(os.environ,
                                   PATH=os.pathsep.join(
                                       [OSS, os.environ.get("PATH", "")])))
    check(done.returncode == 0,
          "it exits 0: %s" % done.stdout.strip().splitlines()[-1:])
    results = json.load(open(os.path.join(work, "probe.json")))
    check(len(results) == len(written),
          "one row per shape: %d" % len(results))
    for row in results:
        for half in ("self", "wrong"):
            path = os.path.join(work, "%s.%s.smt2" % (row["shape"], half))
            check(os.path.exists(path) and os.path.getsize(path) > 0,
                  "%s.%s.smt2 exists and is not empty" % (row["shape"], half))
            body = open(path).read()
            check("(check-sat)" in body and "(assert" in body,
                  "  it is an SMT2 problem, with assertions and a check-sat")

    print("== C. the verdicts match the answers, and the two halves differ")
    for row in results:
        answer = written[row["shape"]]
        check(row["self"] == answer["expect_self"]["verdict"],
              "%s self: %s, as written" % (row["shape"], row["self"]))
        check(row["wrong"] == answer["expect_wrong"]["verdict"],
              "%s wrong: %s, as written" % (row["shape"], row["wrong"]))
        check(row["self"] != row["wrong"],
              "  and the two halves are not the same answer")
        check(not row["error"],
              "  the converter did not refuse it: %r" % row["error"])

    print("== D. the encoding is the shape, readable in the file")
    look = {
        "s_extract": ("(_ extract 7 4)", "(_ extract 3 0)"),
        # ONE BIT REACHES THE CONVERTER AS `bool', so the inverted reset is
        # encoded in the Bool theory and not in QF_BV. That is a fact about
        # the front end's types and it is recorded, not corrected.
        "s_rst_inv": ("(not ", None),
        "s_and": ("bvand", "bvor"),
        "s_or": ("bvor", "bvand"),
        "s_concat": ("concat", None),
        "s_ite_wide": ("ite", None),
    }
    for shape, (wanted, wrong_wanted) in look.items():
        body = open(os.path.join(work, "%s.self.smt2" % shape)).read()
        check(wanted in body,
              "%s encodes to `%s' in the file" % (shape, wanted))
        if wrong_wanted:
            other = open(os.path.join(work, "%s.wrong.smt2" % shape)).read()
            check(wrong_wanted in other,
                  "  and its wrong variant to `%s', which is why the second "
                  "half is sat" % wrong_wanted)
    for row in results:
        check(row["type"] in ("bool", "unsignedbv", "signedbv"),
              "%s carries the front end's own type: %s"
              % (row["shape"], row["type"]))
        check(row["expr"].split()[0] not in ("", None),
              "  and the expression id it took: %s"
              % row["expr"].split()[0])
    kinds = {row["expr"].split()[0] for row in results}
    check(len(kinds) >= 8,
          "the shapes really are different expressions: %s" % sorted(kinds))

    print("== E. the model is a witness, not a shrug")
    body = open(os.path.join(work, "s_extract.wrong.smt2")).read()
    check("(get-value" in body,
          "the wrong half asks for values, so `sat' comes with an input")
    solver = os.path.join(OSS, "cvc5")
    if os.path.exists(solver):
        done = subprocess.run([solver, "--produce-models",
                               os.path.join(work, "s_extract.wrong.smt2")],
                              capture_output=True, text=True)
        check("sat" in done.stdout.splitlines()[0],
              "cvc5 says sat: %s" % done.stdout.splitlines()[:1])
        check(re.search(r"#b[01]+|\(_ bv\d+", done.stdout),
              "and prints an assignment for x: %s"
              % [l for l in done.stdout.splitlines() if "x" in l][:1])

    print("== F. there is an old-path comparison where one exists")
    # THE OLD PATH, THROUGH ITS PUBLIC ENTRY ONLY: what `veval transport
    # --symeval' saved. Nothing is copied out of SymbolicEvaluator.
    old = []
    for base, _, names in os.walk(os.path.join(
            ROOT, "docs", "report", "evidence", "generation-baseline")):
        if os.path.basename(base) != "symeval-obligations":
            continue
        old += [os.path.join(base, name) for name in names
                if name.endswith(".smt2")]
    check(old,
          "the existing writer's own .smt2 is saved beside the probe's: %d"
          % len(old))
    if old:
        body = open(old[0]).read()
        check("(set-logic QF_BV)" in body and "(check-sat)" in body,
              "it is an SMT2 problem in QF_BV: %s" % os.path.basename(old[0]))
        check("(_ extract" in body and "declare-fun" in body,
              "  over declared symbols and extracts, the same fragment")
        check("(_ BitVec 1)" in body,
              "  and it writes a one-bit signal as (_ BitVec 1)")
        ours_bool = open(os.path.join(work, "s_rst_inv.self.smt2")).read()
        check("() Bool" in ours_bool,
              "  where the converter writes the SAME width as Bool -- the "
              "two writers differ on how a one-bit signal is typed, and "
              "that is a difference the bit-field task has to know about")
    ours = open(os.path.join(work, "s_extract.self.smt2")).read()
    check("declare-fun" in ours and "define-fun" in ours,
          "the converter's file declares its symbols the same way, and "
          "defines the driven one")

    print("== G. the probe is not in the default test set")
    listed = subprocess.run(["ctest", "--test-dir",
                             os.path.join(ROOT, "build"), "-N"],
                            capture_output=True, text=True, cwd=ROOT)
    names = [line.split(": ", 1)[1].strip()
             for line in listed.stdout.splitlines() if "Test #" in line]
    check("smt2_probe" not in names,
          "ctest does not list it: %s" % names)
    check(names == ["connection_map", "property_transport", "free_dont_care",
                    "monitor_proof", "premise_validation"],
          "and the five S0(8) recorded are still the whole set")
    cmake = open(os.path.join(ROOT, "CMakeLists.txt")).read()
    check("add_executable(smt2_probe" in cmake,
          "CMake builds it")
    check("add_test(NAME smt2_probe" not in cmake and
          "COMMAND smt2_probe" not in cmake,
          "and never registers it as a test")

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
