#!/usr/bin/env python3
"""How much of a design does a set of boundary specifications cover?

This is the coverage experiment. Each specification is written once, at one
architectural boundary, and never per module; the question is how many of the
design's modules end up carrying an obligation derived from one of them.

Takes the output of `veval transport', one file per boundary, and reports per
boundary and for the union:

  properties   written by hand at that boundary
  obligations  derived, at any module below it
  modules      distinct SOURCE modules reached -- a netlist specialises a
               module per instantiation and counting those would report one
               module per instance and mean nothing
  new          modules this boundary adds that no earlier one reached

The `new' column is the one to read. Coverage is a function of how many
boundaries are specified, and its marginal shape is the finding, not the
total.

  veval transport ... --top plena_spec  > plena.txt
  veval transport ... --top fp_sfu_spec > sfu.txt
  scripts/coverage.py --total 86 plena.txt sfu.txt
"""
import argparse
import re
import sys

HEAD = re.compile(r"^(\S+)  ->  (\S+) : (.*?)   \[(full|partial|blocked)\]$")
SPLIT = re.compile(r"^(\d+) obligation\(s\) and (\d+) environment constraint")


def read(path):
    """(properties seen, obligations, module -> the properties that reached it).

    Keeping the properties per module, not just a count, because one
    broadcast assumption can reach a great many modules and reporting that as
    coverage would be misleading. A module carrying one obligation derived
    from `reset is held for two cycles' has not been specified in any useful
    sense.
    """
    properties, obligations = set(), 0
    modules = {}
    split = (0, 0)

    with open(path, errors="replace") as handle:
        for line in handle:
            tally = SPLIT.match(line.rstrip("\n"))
            if tally:
                split = (int(tally.group(1)), int(tally.group(2)))
                continue

            head = HEAD.match(line.rstrip("\n"))
            if not head:
                continue
            name, _instance, module, result = head.groups()
            properties.add(name)
            if result != "blocked":
                modules.setdefault(module.split("$")[0], set()).add(name)
                obligations += 1

    return properties, obligations, modules, split


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("transports", nargs="+",
                        help="output of `veval transport', one per boundary")
    parser.add_argument("--total", type=int, default=0,
                        help="modules in the design, for the denominator")
    parser.add_argument("--names", default="",
                        help="comma-separated labels, in the same order")
    args = parser.parse_args()

    labels = args.names.split(",") if args.names else []

    union, authored, derived = {}, 0, 0

    print(f"{'BOUNDARY':<16}{'PROPS':>6}{'DERIVED':>8}{'OBLIG':>7}{'ENV':>6}"
          f"{'MODULES':>8}{'NEW':>5}{'>=3':>5}")
    print("-" * 61)
    total_obl = total_env = 0

    for index, path in enumerate(args.transports):
        properties, obligations, modules, split = read(path)
        label = labels[index] if index < len(labels) else path.split("/")[-1]

        new = set(modules) - set(union)
        for module, reached_by in modules.items():
            union.setdefault(module, set()).update(reached_by)
        authored += len(properties)
        derived += obligations

        solid = sum(1 for by in modules.values() if len(by) >= 3)
        total_obl += split[0]
        total_env += split[1]
        print(f"{label:<16}{len(properties):>6}{obligations:>8}{split[0]:>7}"
              f"{split[1]:>6}{len(modules):>8}{len(new):>5}{solid:>5}")

    print("-" * 61)
    denominator = f" / {args.total}" if args.total else ""
    solid = {m for m, by in union.items() if len(by) >= 3}
    print(f"{authored} properties written by hand -> {derived} derived,\n"
          f"of which {total_obl} obligation(s) on a module and {total_env} "
          f"constraint(s) on its environment.\n"
          f"{len(union)}{denominator} source module(s) reached, "
          f"{len(solid)}{denominator} by three or more distinct properties.")
    print()
    print("covered by three or more:", " ".join(sorted(solid)))
    print()
    print("covered by fewer:",
          " ".join(sorted(set(union) - solid)))

    return 0


if __name__ == "__main__":
    sys.exit(main())
