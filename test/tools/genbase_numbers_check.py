#!/usr/bin/env python3
"""The number audit refuses a report whose acceptance block is not the one.

SPEC-generation-baseline A5.  The report's numbers have to come from the
saved products, and `scripts/genbase_numbers.py --check' is what makes that
checkable.  An audit is only worth its green when it also goes red, so this
drives it over controlled evidence trees and controlled reports, each
malformed in one specific way:

  * two acceptance blocks, so nothing says which one is current;
  * one block that states a field twice, or carries a line that states no
    field at all;
  * a saved stdout with no assertion count in it, and a block that agrees
    with the resulting hole;
  * a saved product that is not there at all;
  * a number repeated in the prose that no longer equals the block.

Every tree here is written into a temporary directory from literals below.
Nothing reads or writes the real evidence.

    python3 test/tools/genbase_numbers_check.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from adapter_common import Report            # noqa: E402

AUDIT = os.path.join(ROOT, "scripts", "genbase_numbers.py")
HEAD = "0123456789abcdef0123456789abcdef01234567"

report = Report()
check = report.check

# CONTROLLED TEST DATA. The numbers below are invented for this check and
# describe nothing that was ever run; the shapes of the files are the real
# ones the audit reads.
CELLS = [{"stage": "1-read", "observed": "supported"},
         {"stage": "2-monitor", "observed": "supported"},
         {"stage": "3-transport", "observed": "unsupported"}]
TABLE = {"git_head": HEAD, "cells": CELLS,
         "counts": {"by_observed": {"supported": 2, "unsupported": 1},
                    "by_check": {"pass": 1, "fail": 0, "n/a": 2}}}
PROBE = [{"shape": "one", "error": "", "self": "unsat", "wrong": "sat"},
         {"shape": "two", "error": "", "self": "unsat", "wrong": "sat"},
         {"shape": "three", "error": "it did not run", "self": "", "wrong": ""}]
COUNTS = {"U1/00-devdeps-check.txt": 7, "U3/02-support-check.txt": 11,
          "U4/01-probe-check.txt": 5, "U5/00-audit-check.txt": 3}

BLOCK = """<!-- genbase:numbers
reviewed_commit: %s
cells: 3
shapes: 3
direct: 2
assertions: 26
assertions_audit: 3
assertions_devdeps: 7
assertions_probe: 5
assertions_support: 11
observed_supported: 2
observed_unsupported: 1
check_pass: 1
check_fail: 0
check_n_a: 2
-->""" % HEAD

# Every field of that block, repeated once in the prose and bound to it.
# The audit requires the full inventory: a field no marker names is a
# number nothing compares (review M5).
REPORT = """# A CONTROLLED REPORT, not a report about anything.

The table has 3 cells<!-- genbase:field cells --> and the probe
answered 2 shapes directly<!-- genbase:field direct -->.

| what | value |
| --- | --- |
| shapes | 3<!-- genbase:field shapes --> |
| assertions | 26<!-- genbase:field assertions --> |
| audit | 3<!-- genbase:field assertions_audit --> |
| devdeps | 7<!-- genbase:field assertions_devdeps --> |
| probe | 5<!-- genbase:field assertions_probe --> |
| support | 11<!-- genbase:field assertions_support --> |
| supported | 2<!-- genbase:field observed_supported --> |
| unsupported | 1<!-- genbase:field observed_unsupported --> |
| pass | 1<!-- genbase:field check_pass --> |
| fail | 0<!-- genbase:field check_fail --> |
| n/a | 2<!-- genbase:field check_n_a --> |

The syntax of a marker is `<!-- genbase:field NAME -->`, and writing it
inside a code span like that one is prose about the format.

%s

Everything above is invented for test/tools/genbase_numbers_check.py.
"""


def write(path, document):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as handle:
        json.dump(document, handle, indent=2)


def tree(where, counts=COUNTS, table=TABLE):
    """One complete, consistent evidence tree."""
    write(os.path.join(where, "U3", "table", "support-table.json"), table)
    write(os.path.join(where, "U4", "probe", "probe.json"), PROBE)
    write(os.path.join(where, "devcheck.json"), {"git_head_at_run": HEAD})
    write(os.path.join(where, "devcheck", "env.json"), {"git_head": HEAD})
    write(os.path.join(where, "U1", "env.json"), {"git_head": HEAD})
    for name, total in counts.items():
        path = os.path.join(where, *name.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as handle:
            handle.write("  ok   something\n\n%d checks passed\n" % total)
    return where


def audit(evidence, report_text, flags=("--check",), where=None):
    path = os.path.join(where or evidence, "REPORT.md")
    with open(path, "w") as handle:
        handle.write(report_text)
    return subprocess.run([sys.executable, AUDIT, "--evidence", evidence,
                           "--report", path] + list(flags),
                          capture_output=True, text=True, cwd=ROOT)


def refuses(work, name, report_text, expected, counts=COUNTS, table=TABLE):
    """The audit has to fail, and to say which thing it failed about."""
    evidence = tree(os.path.join(work, name), counts=counts, table=table)
    done = audit(evidence, report_text)
    said = done.stdout + done.stderr
    check(done.returncode != 0, "%s: the audit fails: %d"
          % (name, done.returncode))
    check(expected in said, "  and says why: %s"
          % (expected if expected in said else "IT SAID %r" % said[-200:]))
    check("Traceback" not in said, "  without a traceback")
    return done


def main():
    work = tempfile.mkdtemp(prefix="genbase-audit-")
    try:
        print("== A. the consistent tree passes")
        good = tree(os.path.join(work, "good"))
        done = audit(good, REPORT % BLOCK)
        check(done.returncode == 0, "a report whose block matches the saved "
              "evidence passes: %d\n%s" % (done.returncode, done.stderr[-300:]))
        check("every field" in done.stdout,
              "  saying every field matched")

        print("== B. exactly one acceptance block")
        refuses(work, "two-blocks", REPORT % (BLOCK + "\n\n" + BLOCK),
                "2 `genbase:numbers' blocks")

        print("== C. one field, stated once, on a line that states a field")
        refuses(work, "twice",
                REPORT % BLOCK.replace("cells: 3", "cells: 3\ncells: 545"),
                "states cells twice")
        refuses(work, "no-field",
                REPORT % BLOCK.replace("cells: 3", "cells 3"),
                "states no field")

        print("== D. a hole in the evidence is named and refused")
        thin = dict(COUNTS)
        del thin["U4/01-probe-check.txt"]
        # The block agrees with the hole: it leaves the probe count out and
        # totals the two that remain. It still has to be refused, because
        # the evidence for that total is not there (review M4).
        agreeing = "\n".join(line for line in BLOCK.splitlines()
                             if not line.startswith("assertions_probe"))
        agreeing = agreeing.replace("assertions: 26", "assertions: 21")
        refuses(work, "no-count", REPORT % agreeing,
                "probe check has no saved assertion count", counts=thin)

        empty = dict(COUNTS)
        del empty["U1/00-devdeps-check.txt"]
        refuses(work, "no-devdeps-count", REPORT % BLOCK,
                "devdeps check has no saved assertion count", counts=empty)

        print("== E. a product that is not there is said so, not raised")
        evidence = tree(os.path.join(work, "gone"))
        os.remove(os.path.join(evidence, "U3", "table", "support-table.json"))
        done = audit(evidence, REPORT % BLOCK)
        said = done.stdout + done.stderr
        check(done.returncode != 0, "a missing support table fails: %d"
              % done.returncode)
        check("not saved" in said and "Traceback" not in said,
              "  with a sentence and no traceback: %s" % said.strip()[-120:])

        broken = os.path.join(work, "broken")
        tree(broken)
        with open(os.path.join(broken, "U4", "probe", "probe.json"),
                  "w") as handle:
            handle.write("{not json at all")
        done = audit(broken, REPORT % BLOCK)
        said = done.stdout + done.stderr
        check(done.returncode != 0 and "not readable as JSON" in said
              and "Traceback" not in said,
              "and so is a product that is not readable as JSON: %s"
              % said.strip()[-120:])

        print("== F. a number repeated in the prose is bound to the block")
        stale = REPORT.replace("3 cells<!-- genbase:field cells -->",
                               "545 cells<!-- genbase:field cells -->")
        refuses(work, "stale-prose", stale % BLOCK,
                "the prose says 545 and the block says 3")
        unknown = REPORT.replace("<!-- genbase:field cells -->",
                                 "<!-- genbase:field nowhere -->")
        refuses(work, "unknown-field", unknown % BLOCK,
                "the prose repeats nowhere")

        print("== F2. the marker INVENTORY: every field, once, with a number")
        # A hyphenated field name is a field name: the block states
        # observed_not-applicable, and a marker syntax that could not name
        # it left that number with nothing comparing it (review M5).
        hyphened = BLOCK.replace("observed_supported: 2",
                                 "observed_not-applicable: 2")
        hyphen_report = REPORT.replace(
            "| 2<!-- genbase:field observed_supported -->",
            "| 2<!-- genbase:field observed_not-applicable -->")
        hyphen_table = json.loads(json.dumps(TABLE))
        hyphen_table["counts"]["by_observed"] = {"not-applicable": 2,
                                                 "unsupported": 1}
        evidence = tree(os.path.join(work, "hyphen"), table=hyphen_table)
        done = audit(evidence, hyphen_report % hyphened)
        check(done.returncode == 0,
              "a marker naming a HYPHENATED field is read and matched: %d %s"
              % (done.returncode, done.stderr.strip()[-120:]))
        refuses(work, "hyphen-stale",
                hyphen_report.replace(
                    "| 2<!-- genbase:field observed_not-applicable -->",
                    "| 545<!-- genbase:field observed_not-applicable -->")
                % hyphened,
                "observed_not-applicable: the prose says 545",
                table=hyphen_table)

        refuses(work, "no-marker",
                REPORT.replace("| 1<!-- genbase:field check_pass --> |",
                               "| 1 |") % BLOCK,
                "no `genbase:field check_pass' marker")
        refuses(work, "dangling",
                REPORT.replace("| 1<!-- genbase:field check_pass --> |",
                               "| one<!-- genbase:field check_pass --> |")
                % BLOCK,
                "have no number in front of them")

        print("== F3. and a marker inside a code span is prose, not a marker")
        done = audit(good, REPORT % BLOCK)
        check(done.returncode == 0 and "genbase:field NAME" in REPORT,
              "the report that spells the syntax out in a code span passes")

        print("== I. a product that is corrupt fails by name, not by raising")
        cases = []

        directory = tree(os.path.join(work, "directory"))
        os.remove(os.path.join(directory, "U1", "00-devdeps-check.txt"))
        os.makedirs(os.path.join(directory, "U1", "00-devdeps-check.txt"))
        cases.append(("a directory where a saved stdout belongs", directory,
                      "not a regular file"))

        wrong_count = tree(os.path.join(work, "wrong-count"))
        with open(os.path.join(wrong_count, "U3", "02-support-check.txt"),
                  "w") as handle:
            handle.write("oops checks passed\n")
        cases.append(("a count line that states no number", wrong_count,
                      "states no number of assertions"))

        shapeless = json.loads(json.dumps(TABLE))
        del shapeless["counts"]["by_check"]
        cases.append(("valid JSON that states no counts.by_check",
                      tree(os.path.join(work, "shapeless"),
                           table=shapeless),
                      "states no `counts.by_check'"))

        listless = tree(os.path.join(work, "listless"))
        write(os.path.join(listless, "U4", "probe", "probe.json"),
              {"shape": "one"})
        cases.append(("a probe result that is an object", listless,
                      "has to be a list of shapes"))

        rowless = tree(os.path.join(work, "rowless"))
        write(os.path.join(rowless, "U4", "probe", "probe.json"),
              [{"shape": "one", "self": "unsat", "wrong": "sat"}])
        cases.append(("a probe shape that states no error", rowless,
                      "states no `error'"))

        stringy = json.loads(json.dumps(TABLE))
        stringy["counts"]["by_observed"]["supported"] = "2"
        cases.append(("a count that is a string",
                      tree(os.path.join(work, "stringy"), table=stringy),
                      "counts.by_observed.supported as str"))

        booly = json.loads(json.dumps(TABLE))
        booly["counts"]["by_check"]["fail"] = False
        cases.append(("a count that is a bool",
                      tree(os.path.join(work, "booly"), table=booly),
                      "counts.by_check.fail as bool"))

        stampless = tree(os.path.join(work, "stampless"))
        write(os.path.join(stampless, "devcheck.json"),
              {"git_head_at_run": 343})
        cases.append(("a commit stamp that is not a string", stampless,
                      "as int, and it has to be str"))

        badstamp = tree(os.path.join(work, "badstamp"))
        with open(os.path.join(badstamp, "U1", "env.json"), "w") as handle:
            handle.write("{oh dear")
        cases.append(("a stamp file that is not JSON", badstamp,
                      "not readable as JSON"))

        for what, evidence, expected in cases:
            done = audit(evidence, REPORT % BLOCK)
            said = done.stdout + done.stderr
            check(done.returncode != 0 and expected in said
                  and "Traceback" not in said,
                  "%s: refused by name -- %s"
                  % (what, expected if expected in said
                     else "IT SAID %r" % said[-160:]))

        if os.geteuid() != 0:
            forbidden = tree(os.path.join(work, "forbidden"))
            path = os.path.join(forbidden, "U5", "00-audit-check.txt")
            os.chmod(path, 0)
            done = audit(forbidden, REPORT % BLOCK)
            said = done.stdout + done.stderr
            check(done.returncode != 0 and "cannot be read" in said
                  and "Traceback" not in said,
                  "a saved product this user may not read: refused by name "
                  "-- %s" % said.strip()[-110:])
            os.chmod(path, 0o644)

        print("== G. and no block can be WRITTEN from a hole either")
        thin_tree = tree(os.path.join(work, "write"), counts=thin)
        done = audit(thin_tree, REPORT % BLOCK, flags=("--write-block",))
        check(done.returncode != 0 and "no block can be written" in done.stderr,
              "--write-block refuses a tree with a missing count: %d %s"
              % (done.returncode, done.stderr.strip()[-90:]))
        check("genbase:numbers" not in done.stdout,
              "  and prints no block")
        done = audit(good, REPORT % BLOCK, flags=("--write-block",))
        check(done.returncode == 0 and "cells: 3" in done.stdout,
              "while the consistent tree does write one: %s"
              % done.stdout.strip().splitlines()[:1])

        print("== H. the evidence still has to belong to the commit")
        drifted = json.loads(json.dumps(TABLE))
        drifted["git_head"] = "f" * 40
        refuses(work, "drifted", REPORT % BLOCK,
                "cannot support a claim about that commit", table=drifted)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
