#!/usr/bin/env python3
"""The report's numbers, read out of the saved evidence -- and checked.

SPEC-generation-baseline A5 asks that the report's numbers come from the
saved products.  Saying so is not enough: this reads them, and with
`--check' it also asks two things a reader cannot verify by eye.

  * Does the report actually contain each number? A count that drifted
    after an edit reads exactly like one that did not.
  * Do the saved products belong to the commit the report is about? Every
    artefact that records a HEAD has to record THIS one. Evidence produced
    in the working tree before the commit shows the previous HEAD, and then
    it cannot support a claim about the commit (review E1).

    python3 scripts/genbase_numbers.py --evidence DIR --report FILE [--check]
"""

import argparse
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# Every saved product that records the commit it was produced at, and where
# that record lives inside it.
STAMPED = [
    ("devcheck.json", ("git_head_at_run",)),
    ("devcheck/env.json", ("git_head",)),
    ("U1/env.json", ("git_head",)),
    ("U3/table/support-table.json", ("git_head",)),
]


def counted(path):
    """The assertion count a check's saved stdout reported."""
    if not os.path.exists(path):
        return None
    rows = [line for line in open(path).read().splitlines()
            if "checks passed" in line]
    return int(rows[-1].split()[0]) if rows else None


def numbers(evidence):
    table = json.load(open(os.path.join(evidence, "U3", "table",
                                        "support-table.json")))
    probe = json.load(open(os.path.join(evidence, "U4", "probe",
                                        "probe.json")))
    checks = {
        "devdeps": counted(os.path.join(evidence, "U1",
                                        "00-devdeps-check.txt")),
        "support": counted(os.path.join(evidence, "U3",
                                        "02-support-check.txt")),
        "probe": counted(os.path.join(evidence, "U4",
                                      "01-probe-check.txt")),
    }
    return {
        "cells": len(table["cells"]),
        "by_observed": table["counts"]["by_observed"],
        "by_check": table["counts"]["by_check"],
        "shapes": len(probe),
        "direct": sum(1 for row in probe
                      if not row["error"] and row["self"] == "unsat"
                      and row["wrong"] == "sat"),
        "checks": checks,
        "assertions": sum(v for v in checks.values() if v),
    }


def stamps(evidence):
    """What each saved product says about the commit it was produced at."""
    out = {}
    for name, keys in STAMPED:
        path = os.path.join(evidence, name)
        if not os.path.exists(path):
            out[name] = None
            continue
        document = json.load(open(path))
        for key in keys:
            out[name] = document.get(key)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--check", action="store_true",
                        help="fail when the report or the stamps disagree")
    args = parser.parse_args()

    found = numbers(args.evidence)
    head = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    recorded = stamps(args.evidence)

    print("cells                %d" % found["cells"])
    print("by observed          %s"
          % ", ".join("%s %d" % (k, v)
                      for k, v in sorted(found["by_observed"].items())))
    print("by check             pass %d, fail %d, n/a %d"
          % (found["by_check"]["pass"], found["by_check"]["fail"],
             found["by_check"]["n/a"]))
    print("probe shapes         %d, %d direct"
          % (found["shapes"], found["direct"]))
    print("assertions           %s = %d"
          % (" + ".join("%s %s" % (k, v)
                        for k, v in sorted(found["checks"].items())),
             found["assertions"]))
    print("HEAD                 %s" % head)
    for name, stamp in sorted(recorded.items()):
        print("  %-28s %s" % (name, stamp or "(absent)"))

    if not args.check:
        return 0

    report = open(args.report).read()
    complaints = []
    wanted = [("cells", found["cells"]), ("shapes", found["shapes"]),
              ("assertions", found["assertions"])]
    for key, count in found["checks"].items():
        wanted.append(("%s assertions" % key, count))
    for label, value in wanted:
        if value is None:
            complaints.append("%s: nothing saved to read it from" % label)
        elif not re.search(r"\b%d\b" % value, report):
            complaints.append("%s: the evidence says %d and the report does "
                              "not contain that number" % (label, value))
    for name, stamp in sorted(recorded.items()):
        if stamp is None:
            complaints.append("%s: not saved" % name)
        elif stamp != head:
            complaints.append("%s: produced at %s, and HEAD is %s -- this "
                              "product cannot support a claim about the "
                              "commit" % (name, stamp[:12], head[:12]))
    if complaints:
        sys.stderr.write("the report and the saved evidence disagree:\n  %s\n"
                         % "\n  ".join(complaints))
        return 1
    print("\nthe report contains every number, and every saved product was "
          "produced at %s" % head[:12])
    return 0


if __name__ == "__main__":
    sys.exit(main())
