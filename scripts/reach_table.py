#!/usr/bin/env python3
"""The per-entry reach table, from one run's `reach.json'.

SPEC-broadcast D3 asks for one table per benchmark: how many entries, how
many of them reached something whole, how many part-arrived, how deep the
deepest whole landing went, and how many needed a checked symbolic-evaluation
edge to get there.  This prints exactly that, plus the per-entry rows behind
it, and computes nothing the file does not already say -- the identity is
checked where reach.json is WRITTEN (src/lowering/reports/ReachabilityReport.cpp), and this
re-checks it rather than assuming it.

    python3 scripts/reach_table.py log/<bench>/reach.json
    python3 scripts/reach_table.py --tsv log/<bench>/reach.json > table.tsv
    python3 scripts/reach_table.py log/*/reach.json          # one block each

An entry is counted under the FURTHEST it got, so the four entry columns
partition the entries the same way the four instance buckets partition the
instances: `full' if any landing arrived whole, else `partial' if any
part-arrived, else `blocked' if anything stopped it with a reason, else
`untouched'.
"""

import argparse
import json
import sys


def furthest(entry):
    if entry["full"]:
        return "full"
    if entry["partial"]:
        return "partial"
    if entry["blocked"]:
        return "blocked"
    return "untouched"


def rows(report):
    for entry in report["entries"]:
        deepest = max((landing["depth"] for landing in entry["full"]),
                      default=0)
        yield {
            "entry": entry["entry"],
            "kind": entry["kind"],
            "reach": furthest(entry),
            "full": len(entry["full"]),
            "partial": len(entry["partial"]),
            "blocked": len(entry["blocked"]),
            "untouched": entry["untouched"],
            "design_instances": entry["design_instances"],
            "deepest_full": deepest,
            "via_symeval": sum(1 for landing in entry["full"]
                               if landing["via"] == "symeval"),
            "sound_partial": sum(
                1 for landing in entry["partial"]
                if landing.get("grade") == "sound-as-constraint"),
        }


def identity(report):
    """The same check ReachReport.cpp makes when it writes the file."""
    broken = []
    for entry in report["entries"]:
        counted = (len(entry["full"]) + len(entry["partial"]) +
                   len(entry["blocked"]) + entry["untouched"])
        if counted != entry["design_instances"]:
            broken.append("%s: %d != %d"
                          % (entry["entry"], counted,
                             entry["design_instances"]))
    return broken


def summarise(table):
    kinds = ("assume", "property")
    out = {}
    for kind in kinds:
        here = [row for row in table if row["kind"] == kind]
        out[kind] = {
            "entries": len(here),
            "full": sum(1 for row in here if row["reach"] == "full"),
            "partial": sum(1 for row in here if row["reach"] == "partial"),
            "blocked": sum(1 for row in here if row["reach"] == "blocked"),
            "untouched": sum(1 for row in here if row["reach"] == "untouched"),
            "deepest_full": max((row["deepest_full"] for row in here),
                                default=0),
            "via_symeval": sum(row["via_symeval"] for row in here),
            "sound_partial": sum(row["sound_partial"] for row in here),
        }
    return out


COLUMNS = ("entry", "kind", "reach", "full", "partial", "blocked",
           "untouched", "design_instances", "deepest_full", "via_symeval",
           "sound_partial")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reach", nargs="+")
    parser.add_argument("--tsv", action="store_true",
                        help="the per-entry rows as TSV, no summary")
    args = parser.parse_args()

    failed = False
    if args.tsv:
        print("\t".join(("source",) + COLUMNS))
    for path in args.reach:
        with open(path) as handle:
            report = json.load(handle)
        broken = identity(report)
        if broken:
            failed = True
            print("BLOCKER %s: the identity does not hold" % path,
                  file=sys.stderr)
            for line in broken:
                print("  " + line, file=sys.stderr)
            continue
        table = list(rows(report))
        if args.tsv:
            for row in table:
                print("\t".join([path] + [str(row[c]) for c in COLUMNS]))
            continue

        print("\n== %s" % path)
        print("   %d entries over %d instances"
              % (len(table),
                 table[0]["design_instances"] if table else 0))
        print("   %-9s %7s %6s %7s %7s %9s %7s %6s"
              % ("kind", "entries", "full", "partial", "blocked", "untouched",
                 "deepest", "symeval"))
        for kind, counts in sorted(summarise(table).items()):
            print("   %-9s %7d %6d %7d %7d %9d %7d %6d"
                  % (kind, counts["entries"], counts["full"],
                     counts["partial"], counts["blocked"],
                     counts["untouched"], counts["deepest_full"],
                     counts["via_symeval"]))
        sound = sum(row["sound_partial"] for row in table)
        print("   %d part-arrived assume landing(s) grade sound-as-constraint"
              % sound)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
