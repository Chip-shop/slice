#!/usr/bin/env python3
"""The per-benchmark table: what each kind of intent did.

Reads what `make run BENCH=X' left behind -- experiment/log/<bench>/transport.json --
and the benchmark's own specification, where each property's kind is the
section it sits in. There is no separate inventory to drift out of sync: the
corpus is the inventory.

Which specification is "the benchmark's own" is decided by `config.mk': the
table is about the boundary whose top module the tool was pointed at, and only
that one. A folder may hold other boundaries of the same design; each is its
own run and its own table.

One table per benchmark, written to experiment/log/<bench>/table.md and printed. The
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
EVAL_ROOT = os.path.expanduser(os.environ.get("VEVAL_EVAL_ROOT", os.path.join(ROOT, "experiment")))
LOG_ROOT = os.path.join(EVAL_ROOT, "log")

LABEL = re.compile(r"^\s*([A-Za-z_]\w*)\s*:\s*(assert|assume)\s+property")
CLASS = re.compile(r"^\s*//\s*semantic_class:\s*(\S+)")
TOP = re.compile(r"^\s*TOP\s*:?=\s*(\S+)")

# THE RESET-CONTRACT LABEL. An entry in a chip's `reset-contract' section is
# an ENVIRONMENT FACT -- what the host promises the design about reset -- and
# not a piece of intent: never counted, never a row of a chip table, no
# taxonomy. So it is excluded here, and excluded WITHOUT tripping the
# missing-`semantic_class:' red line, which its section deliberately does not
# carry. The red line still fires for every ordinary property.
#
# The convention is the one the tool reads (automaton::resetContractLabel):
# the label begins with `reset_contract'. A comment could not carry it -- the
# tool sees an elaborated design, where comments are gone -- so the label is
# the channel, and one convention serves the tool and this script.
RESET_CONTRACT = re.compile(r"^reset_contract")


class Ledger(Exception):
    """The corpus and the table disagree. Never resolved by dropping a row."""


def boundary(bench):
    """(top module, the one specification file) this benchmark's table is about.

    A benchmark is ONE top module plus the intent stated at its boundary, and
    `config.mk' names that top. Globbing every `spec/*.sv' instead was two
    accounting bugs at once: an extension batch written against its own top
    contaminated a frozen chip's table (116 intents where the corpus has 112),
    and coral-npu's two NESTED boundaries were summed into single rows -- the
    thing docs/agent.md rule 8 forbids outright. So the top is read from config.mk
    and the kinds come from the file that declares it, alone. The other spec
    files in the folder are other boundaries; each gets its own run and its own
    table, side by side, never added.
    """
    config = os.path.join(ROOT, "benchmark", bench, "config.mk")
    if not os.path.exists(config):
        raise Ledger(f"{bench}: no config.mk, so no declared boundary")
    top = None
    for line in open(config):
        hit = TOP.match(line)
        if hit:
            top = hit.group(1)
    if top is None:
        raise Ledger(f"{bench}: config.mk declares no TOP")
    declares = re.compile(r"^\s*module\s+%s\b" % re.escape(top), re.M)
    found = [path for path in sorted(glob.glob(
        os.path.join(ROOT, "benchmark", bench, "spec", "*.sv")))
        if declares.search(open(path).read())]
    if len(found) != 1:
        raise Ledger(f"{bench}: TOP={top} is declared by {len(found)} of "
                     f"benchmark/{bench}/spec/*.sv, expected exactly one")
    return top, found[0]


def kinds(path):
    """property label -> kind, read off the specification itself.

    A `semantic_class:' line in a section banner sets the kind for what
    follows; the same line above one property overrides it from there on.
    That is the whole format.

    A property under no such line is an error and not a silent skip: the table
    would still add up, and would no longer be exhaustive over the corpus.
    """
    mapping = {}
    current = None
    for line in open(path):
        hit = CLASS.match(line)
        if hit:
            current = hit.group(1)
            continue
        hit = LABEL.match(line)
        if hit:
            if RESET_CONTRACT.match(hit.group(1)):
                # An environment fact, not intent. See RESET_CONTRACT above.
                continue
            if current is None:
                raise Ledger(
                    f"{os.path.relpath(path, ROOT)}: property "
                    f"`{hit.group(1)}' carries no `semantic_class:' line; a "
                    "table that drops it is no longer exhaustive over the "
                    "corpus")
            mapping[hit.group(1)] = current
    return mapping


def concerned(row):
    return any(s.get("reached") or s.get("primary_reason_code")
               for s in row.get("signals", ()))


def table(bench):
    log = os.path.join(LOG_ROOT, bench, "transport.json")
    if not os.path.exists(log):
        return None
    data = json.load(open(log))
    top, spec = boundary(bench)
    kind = kinds(spec)

    # THE ZERO-OVERLAP GUARD. A log whose properties share not one label with
    # the specification config.mk declares is not a thin table, it is the
    # wrong pair: a log left behind by an older boundary, a spec whose labels
    # were renamed, a benchmark run against another top. Every row would be
    # dropped by the `kind is None' arm below and the table would render as a
    # column of zeros -- which reads like a measurement and is not one. So it
    # is a Ledger complaint, and like every other one here it is never
    # resolved by dropping rows.
    logged = {row["property"].split(".")[-1] for row in data["transports"]}
    if not logged:
        # And an EMPTY log is the same complaint, not an exception to it. The
        # guard below reads "no overlap", and a log with nothing in it has no
        # overlap with anything -- it used to slip past and render the very
        # column of zeros the guard exists to prevent.
        raise Ledger(
            f"{bench}: log/{bench}/transport.json has no transports at all, so "
            "every row of the table would be a zero -- the run failed, or this "
            "is not the file it left. Re-run `make run BENCH=" + bench + "'")
    if kind and not (logged & set(kind)):
        raise Ledger(
            f"{bench}: not one of the {len(logged)} propert(ies) in "
            f"log/{bench}/transport.json appears among the {len(kind)} "
            f"declared in {os.path.relpath(spec, ROOT)} -- the log and the "
            "declared boundary are from different runs, and every row of the "
            "table would be a zero. Re-run `make run BENCH=" + bench + "'")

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

    # The rendered vocabulary is PLAN-2d's (D1): a landing is Tier-1 -- exact
    # or partial -- or a Tier-2 notice. `equivalent'/`partial'/`notice' below
    # are the counter keys and the JSON's field names, which D1 left alone on
    # purpose; only what a reader is shown had to change.
    lines = [f"# {bench} (top = {top})", "",
             "| kind | intents | Tier-1 exact | Tier-1 partial "
             "| Tier-2 notices |",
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
    lines.append("The Tier-1 and Tier-2 columns count LANDINGS (property x "
                 "instance), intents count properties; the columns "
                 "deliberately do not share a denominator.")
    lines.append("")
    lines.append(f"kinds read from {os.path.relpath(spec, ROOT)}, the one "
                 f"specification declaring TOP={top}. Another boundary of the "
                 "same design is another table, side by side, never added.")
    return "\n".join(lines) + "\n"


def main():
    benches = sys.argv[1:] or sorted(
        os.path.basename(p) for p in glob.glob(os.path.join(LOG_ROOT, "*"))
        if os.path.isdir(p))
    if not benches:
        print(f"nothing under {LOG_ROOT}/ -- run `make run BENCH=...' first",
              file=sys.stderr)
        return 1
    status = 0
    for bench in benches:
        try:
            rendered = table(bench)
        except Ledger as complaint:
            print(f"LEDGER: {complaint}", file=sys.stderr)
            status = 1
            continue
        if rendered is None:
            print(f"{bench}: no transport.json under {LOG_ROOT}/", file=sys.stderr)
            status = 1
            continue
        out = os.path.join(LOG_ROOT, bench, "table.md")
        with open(out, "w") as handle:
            handle.write(rendered)
        print(rendered)
        print(f"-> {out}\n", file=sys.stderr)
    return status


if __name__ == "__main__":
    sys.exit(main())
