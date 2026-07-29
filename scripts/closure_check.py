#!/usr/bin/env python3
"""Does the decomposition close, and what is it built on?

Transport gives every module two kinds of thing: assertions it is asked to
establish, and assumptions it may rely on. That is only a proof of the
top-level specification if the ring closes -- every assumption used somewhere
is discharged as an assertion somewhere else.

Reads `veval transport' output and sorts the properties three ways:

  discharged    asserted at one module, assumed at others. The ring closes.
  asserted      established, not yet relied on anywhere.
  trust base    assumed and never asserted.

The third is not a defect and the word "hole" is wrong for it. Some things
can only be had at the top: that a fetched instruction carries a defined
opcode is a statement about the instruction memory, which is off the chip.
PLENA cannot establish it and should not be asked to. What matters is that
the list is complete and visible, because in a hand-written specification
these are exactly the assumptions that end up scattered and forgotten.

  veval transport ... > transport.txt
  scripts/closure_check.py transport.txt
"""
import argparse
import collections
import re
import sys

LANDED = re.compile(
    r"^(\S+)  ->  (\S+) : (.*?)   \[(?:full|partial), (assert|assume)\]$")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("transports", nargs="+")
    parser.add_argument("--strip", default="",
                        help="prefix to drop from property names")
    args = parser.parse_args()

    roles = collections.defaultdict(lambda: collections.defaultdict(set))

    for path in args.transports:
        with open(path, errors="replace") as handle:
            for line in handle:
                found = LANDED.match(line.rstrip("\n"))
                if not found:
                    continue
                name, _instance, module, role = found.groups()
                if args.strip and name.startswith(args.strip):
                    name = name[len(args.strip):]
                roles[name][role].add(module.split("$")[0])

    discharged = {p for p, r in roles.items() if "assert" in r and "assume" in r}
    asserted = {p for p, r in roles.items() if r.keys() == {"assert"}}
    trusted = {p for p, r in roles.items() if r.keys() == {"assume"}}

    print(f"{len(roles)} propert(ies) landed somewhere\n")
    print(f"  {len(discharged):>4}  discharged -- asserted at one module, "
          f"assumed at others")
    print(f"  {len(asserted):>4}  asserted   -- established, not relied on yet")
    print(f"  {len(trusted):>4}  trust base -- assumed and never asserted")

    if trusted:
        print("\nthe trust base, in full:")
        for name in sorted(trusted):
            where = " ".join(sorted(roles[name]["assume"]))
            print(f"  {name}\n      relied on by: {where}")

    print("\nEvery assumption outside the trust base is discharged as an "
          "assertion\nelsewhere, so the decomposition is a proof of the "
          "specification rather\nthan a collection of separate checks. The "
          "trust base is what the proof\nrests on and has to be stated as "
          "such.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
