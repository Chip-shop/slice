#!/usr/bin/env python3
"""The report's numbers, read out of the saved evidence -- and checked.

SPEC-generation-baseline A5 asks that the report's numbers come from the
saved products.  Saying so is not enough: this reads them, and with
`--check' it also asks four things a reader cannot verify by eye.

  * Does the report actually contain each number? A count that drifted
    after an edit reads exactly like one that did not.
  * Is there exactly ONE acceptance block, each of whose fields is stated
    once? A second block, a repeated field, or a line that states no field
    leaves nothing to say which value is the current one (review M4).
  * Is every number the prose repeats still equal to the block? A current
    number written twice is a second place to be wrong, and editing that
    copy alone used to leave this green (review M4). Each such copy carries
    a `<!-- genbase:field NAME -->' marker and is compared.
  * Do the saved products belong to the commit the report is about? Every
    artefact that records a HEAD has to record THIS one. Evidence produced
    in the working tree before the commit shows the previous HEAD, and then
    it cannot support a claim about the commit (review E1).

A product that is absent, unreadable, or carries no assertion count is
refused by name: a hole in the evidence is a reason to fail, and every
field derived from it is left out of the comparison (review M4).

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
    """The assertion count a check's saved stdout reported.

    None means the count is NOT KNOWN -- the file is absent, or it carries
    no total. A missing input is not a zero and is not something to skip
    over silently (review M4); every caller has to say so.
    """
    if not os.path.exists(path):
        return None
    rows = [line for line in open(path).read().splitlines()
            if "checks passed" in line]
    return int(rows[-1].split()[0]) if rows else None


class MissingEvidence(Exception):
    """A product the numbers are read out of is absent or unreadable."""


def load(path, what):
    if not os.path.exists(path):
        raise MissingEvidence("%s: not saved, so there is no %s to read"
                              % (shorten(path), what))
    try:
        return json.load(open(path))
    except ValueError as failure:
        raise MissingEvidence("%s: not readable as JSON (%s), so there is "
                              "no %s to read" % (shorten(path), failure, what))


def shorten(path):
    return os.path.relpath(path, ROOT) if path.startswith(ROOT) else path


def numbers(evidence):
    table = load(os.path.join(evidence, "U3", "table", "support-table.json"),
                 "support table")
    probe = load(os.path.join(evidence, "U4", "probe", "probe.json"),
                 "probe result")
    sources = {
        "devdeps": os.path.join(evidence, "U1", "00-devdeps-check.txt"),
        "support": os.path.join(evidence, "U3", "02-support-check.txt"),
        "probe": os.path.join(evidence, "U4", "01-probe-check.txt"),
        "audit": os.path.join(evidence, "U5", "00-audit-check.txt"),
    }
    checks = {name: counted(path) for name, path in sources.items()}
    missing = ["the %s check has no saved assertion count (%s)"
               % (name, shorten(sources[name]))
               for name in sorted(checks) if checks[name] is None]
    return {
        "cells": len(table["cells"]),
        "by_observed": table["counts"]["by_observed"],
        "by_check": table["counts"]["by_check"],
        "shapes": len(probe),
        "direct": sum(1 for row in probe
                      if not row["error"] and row["self"] == "unsat"
                      and row["wrong"] == "sat"),
        "checks": checks,
        # A total over a missing part is not a total. It stays unknown, and
        # every field derived from an unknown value is left out of the
        # comparison, so nothing can match it by accident (review M4).
        "assertions": (None if missing
                       else sum(checks[name] for name in checks)),
        "missing": missing,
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


# The acceptance block, which stands ALONE: its opening and its closing
# each own a whole line. A mention of the marker inside a sentence is
# prose about the format, and counting it as a second block would make
# the uniqueness check fire on a report that has exactly one.
BLOCK = re.compile(r"^<!-- genbase:numbers[ \t]*$(.*?)^-->[ \t]*$",
                   re.S | re.M)


def block(report):
    """The report's own machine-readable acceptance block, as a dict.

    Returns (rows, complaints). Searching the whole document for a bare
    number cannot tell a correct figure in one section from a stale one in
    another: the report said 553 on its first page and 545 in the A3 row,
    and a whole-text search passed (review E4). So the current acceptance
    numbers live in one block, in ONE place -- which only holds if the
    document carries exactly one block, and if that block states each field
    exactly once. Two blocks, a repeated field, or a line that states no
    field at all leaves a reader unable to say which value is the current
    one, so each is refused (review M4).
    """
    found = BLOCK.findall(report)
    if not found:
        return None, ["the report carries no `genbase:numbers' block, so "
                      "there is nothing to compare field by field"]
    if len(found) > 1:
        return None, ["the report carries %d `genbase:numbers' blocks; "
                      "exactly one of them can be the current acceptance "
                      "record and nothing says which" % len(found)]
    rows, complaints = {}, []
    for line in found[0].splitlines():
        line = line.strip()
        if not line:
            continue
        if ":" not in line:
            complaints.append("the block line `%s' states no field"
                              % line[:60])
            continue
        key, value = line.split(":", 1)
        key, value = key.strip(), value.strip()
        if key in rows:
            complaints.append("the block states %s twice (%s, then %s)"
                              % (key, rows[key], value))
            continue
        rows[key] = value
    return rows, complaints


# A number repeated in the prose, bound to the block field it repeats:
#     553 格 <!-- genbase:field cells -->
# The nearest number before the marker is the one the marker is about.
FIELD = re.compile(r"(\d+)[^\d\n<]{0,32}?<!-- genbase:field (\w+) -->")


def prose_fields(report):
    """Every current number the prose repeats, with the field it repeats.

    A second copy of a current number in a human-readable section is a
    second place to be wrong, and editing that copy alone used to leave the
    audit green (review M4). Each such copy carries a marker naming the
    block field it repeats, and the audit compares them.
    """
    return [(name, value) for value, name in FIELD.findall(report)]


def render_block(found, head):
    lines = ["<!-- genbase:numbers", "reviewed_commit: %s" % head,
             "cells: %d" % found["cells"], "shapes: %d" % found["shapes"],
             "direct: %d" % found["direct"],
             "assertions: %d" % found["assertions"]]
    for key in sorted(found["checks"]):
        lines.append("assertions_%s: %s" % (key, found["checks"][key]))
    for key in sorted(found["by_observed"]):
        lines.append("observed_%s: %d" % (key, found["by_observed"][key]))
    for key in ("pass", "fail", "n/a"):
        lines.append("check_%s: %d" % (key.replace("/", "_"),
                                       found["by_check"][key]))
    lines.append("-->")
    return "\n".join(lines)


def expected_fields(found, head):
    """The field values the saved evidence supports.

    A field the evidence has no value for is LEFT OUT, so a block stating
    it is told the evidence has no value for it. Writing the string `None'
    here would let a block that also says None pass (review M4).
    """
    rows = {"reviewed_commit": head, "cells": str(found["cells"]),
            "shapes": str(found["shapes"]), "direct": str(found["direct"])}
    if found["assertions"] is not None:
        rows["assertions"] = str(found["assertions"])
    for key, value in found["checks"].items():
        if value is not None:
            rows["assertions_%s" % key] = str(value)
    for key, value in found["by_observed"].items():
        rows["observed_%s" % key] = str(value)
    for key in ("pass", "fail", "n/a"):
        rows["check_%s" % key.replace("/", "_")] = str(found["by_check"][key])
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", required=True)
    parser.add_argument("--report", required=True)
    parser.add_argument("--check", action="store_true",
                        help="fail when the report's block or the stamps "
                             "disagree with the saved evidence")
    parser.add_argument("--write-block", action="store_true",
                        help="print the block the report should carry")
    args = parser.parse_args()

    try:
        found = numbers(args.evidence)
    except MissingEvidence as failure:
        sys.stderr.write("the numbers cannot be read: %s\n" % failure)
        return 1
    report = open(args.report).read()
    declared, malformed = block(report)
    # THE COMMIT THE REPORT IS ABOUT, taken from the report itself. Using
    # `git rev-parse HEAD' makes an unrelated later commit fail this, and
    # makes a rerun with a stale report pass it -- neither is the question
    # (review M1).
    anchor = (declared or {}).get("reviewed_commit")
    live = subprocess.run(["git", "-C", ROOT, "rev-parse", "HEAD"],
                          capture_output=True, text=True).stdout.strip()
    recorded = stamps(args.evidence)

    if args.write_block:
        if found["missing"]:
            sys.stderr.write("no block can be written: %s\n"
                             % "\n  ".join(found["missing"]))
            return 1
        print(render_block(found, live))
        return 0

    print("cells                %d" % found["cells"])
    print("by observed          %s"
          % ", ".join("%s %d" % (k, v)
                      for k, v in sorted(found["by_observed"].items())))
    print("by check             pass %d, fail %d, n/a %d"
          % (found["by_check"]["pass"], found["by_check"]["fail"],
             found["by_check"]["n/a"]))
    print("probe shapes         %d, %d direct"
          % (found["shapes"], found["direct"]))
    print("assertions           %s = %s"
          % (" + ".join("%s %s" % (k, "(no count saved)" if v is None else v)
                        for k, v in sorted(found["checks"].items())),
             "(unknown)" if found["assertions"] is None
             else found["assertions"]))
    print("reviewed commit      %s   (the report's own anchor)"
          % (anchor or "(the report declares none)"))
    print("HEAD now             %s" % live)
    for name, stamp in sorted(recorded.items()):
        print("  %-28s %s" % (name, stamp or "(absent)"))

    if not args.check:
        return 0

    complaints = list(found["missing"]) + list(malformed)
    if declared is not None:
        want = expected_fields(found, anchor)
        for key in sorted(want):
            if key == "reviewed_commit":
                continue
            if key not in declared:
                complaints.append("the block does not state %s" % key)
            elif declared[key] != want[key]:
                complaints.append("%s: the evidence says %s and the block "
                                  "says %s" % (key, want[key], declared[key]))
        for key in sorted(set(declared) - set(want)):
            complaints.append("the block states %s, which the evidence has "
                              "no value for" % key)
        for name, value in prose_fields(report):
            if name not in declared:
                complaints.append("the prose repeats %s, which the block "
                                  "does not state" % name)
            elif declared[name] != value:
                complaints.append("%s: the prose says %s and the block says "
                                  "%s -- one of the two is stale"
                                  % (name, value, declared[name]))

    if anchor is None:
        complaints.append("the report declares no reviewed_commit, so there "
                          "is no anchor to bind the evidence to")
    else:
        for name, stamp in sorted(recorded.items()):
            if stamp is None:
                complaints.append("%s: not saved" % name)
            elif stamp != anchor:
                complaints.append(
                    "%s: produced at %s, and the report is about %s -- this "
                    "product cannot support a claim about that commit"
                    % (name, stamp[:12], anchor[:12]))

    if complaints:
        sys.stderr.write("the report and the saved evidence disagree:\n  %s\n"
                         % "\n  ".join(complaints))
        return 1
    print("\nevery field of the report's acceptance block matches the saved "
          "evidence, and every saved product was produced at %s"
          % anchor[:12])
    if anchor != live:
        print("(HEAD is now %s; the report is about %s, which is what the "
              "evidence is bound to)" % (live[:12], anchor[:12]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
