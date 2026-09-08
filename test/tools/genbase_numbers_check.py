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

REPORT = """# A CONTROLLED REPORT, not a report about anything.

The table has 3 cells<!-- genbase:field cells --> and the probe
answered 2 shapes directly<!-- genbase:field direct -->.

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
