#!/usr/bin/env python3
"""How far does a specification travel?

This is the measurement the project exists to make. A specification is
written once, at a boundary; the question is how much of the design below
that boundary ends up carrying a property derived from it, and how far
down.

Reads the output of `veval transport` and reports, per property:

  arrivals   properties that reached a module (full or partial)
  depth      deepest instance reached, 1 being a direct child of the top
  modules    distinct modules that received a property derived from the boundary

and, across the run, why the rest did not arrive. That last column is the
one to read sceptically: "does not reach this instance" means the property
has nothing to do with that module, which is the ordinary case and not a
shortcoming. The interesting failures are the other two --

  "the parent computes what it drives into X"   the inverse does not exist
  "reaches the child only through a slice"      it exists over some bits

-- because those are transports that a better tool would make.

  veval transport ... > transport.txt
  scripts/transport_report.py transport.txt
"""
import argparse
import collections
import re
import sys

HEAD = re.compile(r"^(\S+)  ->  (\S+) : (.*?)   \[(full|partial|blocked)[,\]]")
FATE = re.compile(r"^    (\S+)  (->|--)  (.*)$")


def read(path):
    """(property, instance, module, result) plus the blocked-signal reasons."""
    arrivals = []
    reasons = collections.Counter()
    properties = []
    seen = set()
    current = None

    with open(path, errors="replace") as handle:
        for line in handle:
            head = HEAD.match(line.rstrip("\n"))
            if head:
                name, instance, module, result = head.groups()
                if name not in seen:
                    seen.add(name)
                    properties.append(name)
                current = result
                if result != "blocked":
                    arrivals.append((name, instance, module, result))
                continue

            fate = FATE.match(line.rstrip("\n"))
            if fate and current == "blocked" and fate.group(2) == "--":
                reasons[fate.group(3)] += 1

    return properties, arrivals, reasons


def depth_of(instance):
    """1 for a direct child of the top."""
    return instance.count(".")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("transport", help="output of `veval transport'")
    parser.add_argument("--strip", default="",
                        help="prefix to drop from names, for readability")
    args = parser.parse_args()

    properties, arrivals, reasons = read(args.transport)

    by_property = collections.defaultdict(list)
    for name, instance, module, result in arrivals:
        by_property[name].append((instance, module, result))

    shorten = lambda s: s[len(args.strip):] if args.strip and \
        s.startswith(args.strip) else s

    print(f"{'PROPERTY':<28} {'ARRIVALS':>8} {'DEEPEST':>7}  MODULES")
    print("-" * 78)

    reached_below_top = 0
    modules_overall = set()
    depth_histogram = collections.Counter()

    for name in properties:
        landed = by_property.get(name, [])
        depths = [depth_of(instance) for instance, _, _ in landed]
        modules = {module for _, module, _ in landed}
        modules_overall |= modules
        for d in depths:
            depth_histogram[d] += 1
        if any(d > 1 for d in depths):
            reached_below_top += 1

        print(f"{shorten(name):<28} {len(landed):>8} {max(depths, default=0):>7}"
              f"  {len(modules)}")

    print("-" * 78)
    print(f"{len(properties)} written, {len(arrivals)} landed at "
          f"{len(modules_overall)} distinct module(s)")
    print(f"{reached_below_top} propert(ies) reached below the top module")
    print()

    print("properties landed, by hierarchy depth (1 = a direct child of the top):")
    for depth in sorted(depth_histogram):
        print(f"  depth {depth}: {depth_histogram[depth]}")
    print()

    print("why a signal did not reach an instance:")
    for reason, count in reasons.most_common():
        print(f"  {count:>10}  {reason}")

    # A transport that failed for a reason other than irrelevance is one a
    # better tool would make, so it is worth its own line rather than being
    # buried in a histogram.
    improvable = sum(count for reason, count in reasons.items()
                     if "does not reach" not in reason)
    print()
    print(f"{improvable} of {sum(reasons.values())} blocked signals failed for "
          f"a reason other than\nhaving nothing to do with the instance -- "
          f"those are the ones a better\ninverse would carry.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
