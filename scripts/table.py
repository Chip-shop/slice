#!/usr/bin/env python3
"""The per-benchmark table: what each kind of intent did.

Reads what `make run BENCH=X' left behind -- log/<bench>/transport.json --
and the benchmark's own specification, where each property's kind is the
section it sits in. There is no separate inventory to drift out of sync: the
corpus is the inventory.

One table per benchmark, written to log/<bench>/table.md and printed. The
benchmarks are nested views of one design; their tables sit side by side and
are never summed.

    scripts/table.py            every benchmark that has a log
    scripts/table.py PLENA_mcu  one benchmark
"""
import collections
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

LABEL = re.compile(r"^\s*([A-Za-z_]\w*)\s*:\s*(assert|assume)\s+property")
CLASS = re.compile(r"^\s*//\s*semantic_class:\s*(\S+)")


def kinds(bench):
    """property label -> kind, read off the specification itself.

    A `semantic_class:' line in a section banner sets the kind for what
    follows; the same line directly above one property overrides it there.
    That is the whole format.
    """
    mapping = {}
    for path in sorted(glob.glob(
            os.path.join(ROOT, "benchmark", bench, "spec", "*.sv"))):
        current = None
        for line in open(path):
            hit = CLASS.match(line)
            if hit:
                current = hit.group(1)
                continue
            hit = LABEL.match(line)
            if hit:
                mapping[hit.group(1)] = current or "unclassified"
    return mapping


def concerned(row):
    return any(s.get("reached") or s.get("primary_reason_code")
               for s in row.get("signals", ()))


def table(bench):
    log = os.path.join(ROOT, "log", bench, "transport.json")
    if not os.path.exists(log):
        return None
    data = json.load(open(log))
    kind = kinds(bench)

    rows = collections.defaultdict(lambda: collections.Counter())
    seen = collections.defaultdict(set)
    for row in data["transports"]:
        label = row["property"].split(".")[-1]
        k = kind.get(label)
        if k is None:
            # A design-internal assertion or an extension batch: not part of
            # this corpus, not part of this table.
            continue
        seen[k].add(label)
        cell = rows[k]
        if row["result"] == "full" and row.get("round_trip"):
            cell["equivalent"] += 1
        elif row["result"] == "partial" and row.get("round_trip"):
            cell["partial"] += 1
        elif row["result"] == "blocked" and concerned(row):
            cell["notice"] += 1

    intents = collections.Counter(kind.values())

    lines = [f"# {bench}", "",
             "| kind | intents | equivalent | partial | notices |",
             "|---|---:|---:|---:|---:|"]
    order = sorted(intents, key=lambda k: (-intents[k], k))
    total = collections.Counter()
    for k in order:
        cell = rows.get(k, collections.Counter())
        lines.append(f"| {k} | {intents[k]} | {cell['equivalent']} "
                     f"| {cell['partial']} | {cell['notice']} |")
        total["intents"] += intents[k]
        for key in ("equivalent", "partial", "notice"):
            total[key] += cell[key]
    lines.append(f"| **total** | {total['intents']} | {total['equivalent']} "
                 f"| {total['partial']} | {total['notice']} |")
    lines.append("")
    lines.append("equivalent/partial count LANDINGS (property x instance), "
                 "intents count properties; the columns deliberately do not "
                 "share a denominator.")
    return "\n".join(lines) + "\n"


def main():
    benches = sys.argv[1:] or sorted(
        os.path.basename(p) for p in glob.glob(os.path.join(ROOT, "log", "*"))
        if os.path.isdir(p))
    if not benches:
        print("nothing under log/ -- run `make run BENCH=...' first",
              file=sys.stderr)
        return 1
    status = 0
    for bench in benches:
        rendered = table(bench)
        if rendered is None:
            print(f"{bench}: no transport.json under log/", file=sys.stderr)
            status = 1
            continue
        out = os.path.join(ROOT, "log", bench, "table.md")
        with open(out, "w") as handle:
            handle.write(rendered)
        print(rendered)
        print(f"-> {out}\n", file=sys.stderr)
    return status


if __name__ == "__main__":
    sys.exit(main())
