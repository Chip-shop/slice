#!/usr/bin/env python3
"""How many SENTENCE PATTERNS do the intent entries use?

PD2-20260801-034 §5. The 157 are counted at instance level; the claim to test
is that they are far fewer DISCIPLINES, each hand-expanded across signals
because the grammar takes concrete names and has no set quantifier. Reset's 45
are predicted to be about three.

A pattern is the property text with every identifier and literal replaced by a
placeholder, so two entries that differ only in which signal they name collapse
onto one. Operators, temporal structure and bracketing are kept: they are what
makes two sentences different sentences.
"""
import argparse, collections, glob, os, re, sys

DECL = re.compile(r"^\s+([a-z_0-9]+)\s*:\s*(assert|assume) property", re.M)
KEEP = {"posedge", "negedge", "disable", "iff", "property", "assert", "assume",
        "clk", "rst", "s_eventually", "stable", "past", "rose", "fell", "bits"}

def shape(text):
    t = re.sub(r"//.*", " ", text)
    t = re.sub(r"\d+'[bhdox][0-9a-fA-Fxz_?]+", "K", t)   # sized literals
    t = re.sub(r"\b\d+\b", "K", t)                        # plain numbers
    def sub(m):
        w = m.group(0)
        return w if w in KEEP else "S"
    t = re.sub(r"[A-Za-z_][A-Za-z_0-9:]*", sub, t)
    t = re.sub(r"\bS(\s*::\s*S)+", "S", t)                # package-qualified
    t = re.sub(r"(S\s*)+", "S ", t)                       # runs of names
    t = re.sub(r"\s+", " ", t).strip()
    return t

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec-dir", default="benchmark/plena_spec")
    ap.add_argument("--inventory", default="benchmark/plena_spec/constraints.tsv")
    ap.add_argument("--show", type=int, default=2, help="patterns to print per class")
    args = ap.parse_args()

    import csv
    cls = {r["constraint_id"]: r["semantic_class"]
           for r in csv.DictReader(open(args.inventory), delimiter="\t")}

    texts = {}
    for path in sorted(glob.glob(os.path.join(args.spec_dir, "*.sv"))):
        lines = open(path, errors="replace").readlines()
        for i, line in enumerate(lines):
            m = DECL.match(line)
            if not m:
                continue
            body = []
            for nxt in lines[i:]:
                body.append(nxt.strip())
                if nxt.rstrip().endswith(");"):
                    break
            texts[m.group(1)] = " ".join(body)

    per_class = collections.defaultdict(collections.Counter)
    missing = 0
    for name, text in texts.items():
        c = cls.get(name)
        if c is None:
            missing += 1
            continue
        per_class[c][shape(text)] += 1

    total_pat = total_ent = 0
    print(f"{'class':<32}{'entries':>9}{'patterns':>10}", file=sys.stderr)
    for c in sorted(per_class, key=lambda x: -sum(per_class[x].values())):
        pats = per_class[c]
        n = sum(pats.values())
        total_pat += len(pats); total_ent += n
        print(f"{c:<32}{n:>9}{len(pats):>10}", file=sys.stderr)
        for p, k in pats.most_common(args.show):
            print(f"      {k:>4}x  {p[:96]}", file=sys.stderr)
    print(f"\n{total_ent} entries over {total_pat} sentence patterns "
          f"({missing} in the specs but not the inventory)", file=sys.stderr)
    return 0

if __name__ == "__main__":
    sys.exit(main())
