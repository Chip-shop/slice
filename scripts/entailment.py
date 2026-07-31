#!/usr/bin/env python3
"""Would a specification written for the module alone have said this?

The control arm the coverage numbers need. Without it, "151 properties
written by hand became 788 at 43 modules" is compatible with those 788 being
things the modules' own source already implies -- in which case transport
would have saved typing and nothing else.

`veval evaluate --entailment' puts the question to the engine. At each module
it assumes exactly the properties a module-only author could have written --
those mentioning only signals the module DRIVES -- and asserts each property
that mentions something ARRIVING. This reads its output and tabulates.

The verdicts, and what each means:

  refuted       the module-only specification does not entail the property.
                Transport delivered information the module's own source does
                not contain. This is the outcome the experiment is about.
  proved        it does entail it. A real negative, and worth reporting: a
                module's outputs depend on its inputs, so a constraint on
                what it drives can travel backwards through its own logic.
  inconclusive  the counterexample sat at the end of the window at two
                different bounds, so it is the window and not the module --
                see Evaluation.cpp. NOT counted either way.
  timeout       the module was too large to decide in the time allowed.

Counting `inconclusive' as a refutation would inflate the result, and it
would inflate it exactly where the experiment is most load-bearing, since
backwards reasoning is what a horizon artefact looks like.

  veval evaluate ... --entailment > entail.txt
  scripts/entailment.py entail.txt
"""
import argparse
import collections
import re
import sys

PROPERTY = re.compile(r"^(\S+)$")
LANDED = re.compile(
    r"^  -> (\S+) : (\S+)\s+\((?:full|partial)\)\s+(\S+)\s+(.*)$")

# A module with no self-contained property to assume cannot be asked the
# question at all: refuting something there would only say it does not follow
# from an empty specification. Those are not undecided checks, they are
# absent ones, and putting them in the table would bury the result.
NOT_POSED = "the entailment question is not posed"

VERDICTS = ["proved", "proved-with-bound", "refuted", "inconclusive",
            "timeout", "unsupported", "error"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reports", nargs="+",
                        help="output of `veval evaluate --entailment'")
    args = parser.parse_args()

    rows = []
    not_posed = []
    current = None

    for path in args.reports:
        with open(path, errors="replace") as handle:
            for line in handle:
                line = line.rstrip("\n")
                landed = LANDED.match(line)
                if landed:
                    instance, module, verdict, rest = landed.groups()
                    if NOT_POSED in rest:
                        not_posed.append(module.split("$")[0])
                        continue
                    rows.append((current, instance, module.split("$")[0],
                                 verdict))
                    continue
                name = PROPERTY.match(line)
                if name and "." in name.group(1) and not line.startswith(" "):
                    current = name.group(1)

    if not rows:
        print("no entailment checks in the input")
        return 1

    by_module = collections.defaultdict(collections.Counter)
    overall = collections.Counter()
    for _, _, module, verdict in rows:
        by_module[module][verdict] += 1
        overall[verdict] += 1

    print(f"{'MODULE':<40}{'NOT ENTAILED':>13}{'ENTAILED':>9}"
          f"{'UNDECIDED':>10}")
    print("-" * 72)

    def entailed(counter):
        return counter["proved"] + counter["proved-with-bound"]

    def undecided(counter):
        return (counter["inconclusive"] + counter["timeout"] +
                counter["unsupported"] + counter["error"])

    for module in sorted(by_module,
                         key=lambda m: -by_module[m]["refuted"]):
        counter = by_module[module]
        print(f"{module[:38]:<40}{counter['refuted']:>13}"
              f"{entailed(counter):>9}{undecided(counter):>10}")

    print("-" * 72)
    decided = overall["refuted"] + entailed(overall)
    print(f"{len(rows)} well-posed check(s) at {len(by_module)} module(s)"
          f"; {len(not_posed)} more were not posed -- nothing\n"
          f"self-contained at that module to assume")
    print(f"  {overall['refuted']:>5}  NOT entailed -- transport delivered "
          f"something the module's\n         own source does not imply")
    print(f"  {entailed(overall):>5}  entailed     -- the module's own logic "
          f"carries it")
    print(f"  {undecided(overall):>5}  undecided    -- "
          f"{overall['inconclusive']} window artefact(s), "
          f"{overall['timeout']} timeout(s), "
          f"{overall['unsupported'] + overall['error']} other")

    if decided:
        share = 100.0 * overall["refuted"] / decided
        print(f"\nOf the {decided} check(s) that were DECIDED, "
              f"{share:.0f}% are not entailed.")
        print("The denominator is the decided checks, not all checks: an\n"
              "undecided check is not evidence in either direction and\n"
              "counting it as one would be the easiest way to overstate this.")

    if overall["proved-with-bound"]:
        print(f"\nThe two sides of this table are not equally strong. A\n"
              f"refutation is a trace: it settles the question. But "
              f"{overall['proved-with-bound']} of the\n"
              f"{entailed(overall)} entailments held only AS FAR AS THE BOUND "
              f"REACHED, and a bounded\nnon-refutation is not a proof. Run "
              f"unbounded, some of those may refute --\nwhich would move the "
              f"share of `not entailed' UP. The figure above is\ntherefore a "
              f"floor, and stating it as one is the point.")

    return 0


if __name__ == "__main__":
    sys.exit(main())
