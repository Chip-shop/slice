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


def read(path):
    """(properties seen, obligations, source modules reached)."""
    properties, modules, obligations = set(), set(), 0

    with open(path, errors="replace") as handle:
        for line in handle:
            head = HEAD.match(line.rstrip("\n"))
            if not head:
                continue
            name, _instance, module, result = head.groups()
            properties.add(name)
            if result != "blocked":
                modules.add(module.split("$")[0])
                obligations += 1

    return properties, obligations, modules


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

    union, authored, derived = set(), 0, 0

    print(f"{'BOUNDARY':<18}{'PROPS':>6}{'OBLIG':>7}{'MODULES':>8}{'NEW':>5}")
    print("-" * 46)

    for index, path in enumerate(args.transports):
        properties, obligations, modules = read(path)
        label = labels[index] if index < len(labels) else path.split("/")[-1]

        new = modules - union
        union |= modules
        authored += len(properties)
        derived += obligations

        print(f"{label:<18}{len(properties):>6}{obligations:>7}"
              f"{len(modules):>8}{len(new):>5}")

    print("-" * 46)
    denominator = f" / {args.total}" if args.total else ""
    print(f"{authored} properties written by hand, {derived} obligations "
          f"derived,\n{len(union)}{denominator} source module(s) covered")
    print()
    print("covered:", " ".join(sorted(union)))

    return 0


if __name__ == "__main__":
    sys.exit(main())
