#!/usr/bin/env python3
"""How many distinct routes do the intent entries actually take through the code?

PD2-20260801-033. The question is not how many KINDS of spec there are -- that
is the taxonomy, and it has 16 classes. This asks something the taxonomy cannot
answer: how many distinct paths the tool's own branching puts them on.

Two granularities, both asked for:

  per (intent, instance)  the multiset of per-observation route tags
  per intent              the UNION of those, over every instance it was tried
                          against -- an entry that is refused one way here and
                          another way there has both in its signature

The tags come from `SignalFate::path`, one per branch point that ROUTES a
signal. Formatting branches carry no tag. Whatever number falls out is the
number reported: not rounded to the 5 someone drafted, not rounded to the 16
classes.
"""
import argparse, collections, csv, json, sys

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("documents", nargs="+")
    ap.add_argument("--inventory", default="benchmark/plena_spec/constraints.tsv")
    args = ap.parse_args()

    cls = {}
    try:
        for r in csv.DictReader(open(args.inventory), delimiter="\t"):
            cls[r["constraint_id"]] = r["semantic_class"]
    except OSError:
        pass

    per_pair = collections.Counter()
    per_intent = collections.defaultdict(set)
    for path in args.documents:
        for t in json.load(open(path, errors="replace")).get("transports", []):
            root = t["property"].rsplit(".", 1)[-1]
            tags = []
            for s in t.get("signals", []):
                p = s.get("path", [])
                tags.append("+".join(p) if p else "mapped-plain")
            sig = " | ".join(sorted(tags))
            per_pair[sig] += 1
            per_intent[root].update(tags)

    print(f"per (intent, instance): {sum(per_pair.values())} pairs, "
          f"**{len(per_pair)} distinct route signatures**", file=sys.stderr)
    for sig, n in per_pair.most_common():
        print(f"  {n:>7}  {sig}", file=sys.stderr)

    sigs = collections.Counter(" + ".join(sorted(v)) for v in per_intent.values())
    print(f"\nper intent (union over instances): {len(per_intent)} entries, "
          f"**{len(sigs)} distinct signatures**", file=sys.stderr)
    for sig, n in sigs.most_common():
        print(f"  {n:>4}  {sig}", file=sys.stderr)

    if cls:
        print("\nsignature x class:", file=sys.stderr)
        cross = collections.Counter()
        for root, v in per_intent.items():
            cross[(" + ".join(sorted(v)), cls.get(root, "(not in inventory)"))] += 1
        for (sig, c), n in sorted(cross.items(), key=lambda x: -x[1]):
            print(f"  {n:>4}  [{c}]  {sig}", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main())
