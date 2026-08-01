#!/usr/bin/env python3
"""The drift gate: what does the tool say about the landings a timing fix cost?

The experiment is a paired pair of netlists -- `benchmark/PLENA/design/rtl/drift-control/` holds
the one-patch mutation -- built from the same tree in the same run. Registering
the decoded bundle on its way into the vector machine changes no interface, no
behaviour anybody would call semantic, and no line inside either module, and it
removes 25 of 459 landings.

The gate is not "do we still carry them". We do not, and should not: they are
one clock edge away and no same-cycle certificate exists. The gate is whether
the tool can SAY SO. A refusal with no reason code is filed `irrelevant', which
asserts the property has nothing to do with that module -- worse than silence,
because it denies an intent somebody really wrote down.

Reports the MEASURED hit count. Never assume 25 of 25: the first run of this
gate measured 0, and the second measured 25 with the wrong code.

  python3 scripts/run.py plena drift
  scripts/drift_gate.py <runs>/drift/baseline-*/out.txt \
      <runs>/drift/drifted-*/out.txt <runs>/drift/drifted-*/out.txt

The third argument is the drifted run again: the same JSON carries both the
landings and the attribution, so the gate never compares a landing list from
one run against reasons from another.
"""
import argparse
import collections
import json
import sys

# Mirrors PRECEDENCE in PropertyTransport.cpp.
PRECEDENCE = [
    "BLACKBOX-INTERFACE", "DISABLE-IFF-INCOMPATIBLE", "CONSTANT",
    "NO-SAME-CYCLE-WITNESS", "REGISTERED", "CROSS-CLOCK", "DYNAMIC-SELECT",
    "MULTI-SIGNAL-AGGREGATE", "WIDTH-TYPE", "WIDTH-TYPE/read-outside",
    "COMPUTED-COMB",
]


def landings(path):
    """The (root, instance) pairs a run certified.

    Takes either form the tool emits. JSON is what the runner's drift stage
    produces and is preferred: the text form is for people and its shape is
    not a promise.
    """
    # Sniffed, not taken from the extension: the runner writes every stage's
    # output to `out.txt' whatever form it is in, so the name says nothing.
    with open(path, errors="replace") as probe:
        looks_json = probe.read(1).strip() == "{"

    if looks_json:
        document = json.load(open(path, errors="replace"))
        return {(t["property"], t["instance"])
                for t in document.get("transports", [])
                if t["result"] in ("full", "partial")}

    # A landing line starts at column zero and names the target module after
    # a colon. The indented lines under it use the same arrow for a signal
    # mapping, and counting those as landings inflates fp_alu from 42 to 404 --
    # which is what the first version of this did.
    found = set()
    for line in open(path, errors="replace"):
        if line[:1].isspace() or "  ->  " not in line:
            continue
        prop, rest = line.split("  ->  ", 1)
        if " : " not in rest:
            continue
        # Blocked edges are listed too -- knowing a property does not reach a
        # child is part of the report -- so the result tag decides. Counting
        # every row as a landing turns fp_alu's 42 into 330.
        if "[full" not in rest and "[partial" not in rest:
            continue
        found.add((prop.strip(), rest.split(" : ")[0].strip()))
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("before", help="landings on the baseline netlist")
    parser.add_argument("after", help="landings on the drifted netlist")
    parser.add_argument("attributed", help="transport --json on the drifted one")
    parser.add_argument("--expect-code", default="REGISTERED",
                        help="the upgrade this drift should produce")
    args = parser.parse_args()

    lost = landings(args.before) - landings(args.after)
    print(f"{len(landings(args.before))} landings before, "
          f"{len(landings(args.after))} after: {len(lost)} lost",
          file=sys.stderr)

    where = collections.Counter(instance for _, instance in lost)
    for instance, count in where.most_common():
        print(f"  {count:>4}  {instance}", file=sys.stderr)

    document = json.load(open(args.attributed, errors="replace"))
    rows = {}
    for transport in document.get("transports", []):
        key = (transport["property"], transport["instance"])
        if key in lost:
            rows[key] = transport

    missing = lost - set(rows)
    if missing:
        print(f"\n{len(missing)} lost landing(s) have no transport row at all",
              file=sys.stderr)

    primary = collections.Counter()
    every = collections.Counter()
    witnesses = collections.Counter()
    sample = None
    for key, transport in sorted(rows.items()):
        codes = []
        for signal in transport.get("signals", []):
            if signal.get("reached"):
                continue
            for code in signal.get("all_reason_codes", []):
                if code not in codes:
                    codes.append(code)
            if signal.get("witness_kind"):
                witnesses[signal["witness_kind"]] += 1
            if sample is None and args.expect_code in \
                    signal.get("all_reason_codes", []):
                sample = (key, signal["parent"], signal.get("witness", ""))
        for code in codes:
            every[code] += 1
        ordered = [c for c in PRECEDENCE if c in codes]
        primary[ordered[0] if ordered else "(no code)"] += 1

    hits = every[args.expect_code]
    print(f"\nMEASURED: {hits} of {len(lost)} carry {args.expect_code}",
          file=sys.stderr)

    print("\nprimary_reason_code, per lost landing:", file=sys.stderr)
    for code, count in primary.most_common():
        print(f"  {count:>4}  {code}", file=sys.stderr)
    print("\nall_reason_codes, counted per lost landing:", file=sys.stderr)
    for code, count in every.most_common():
        print(f"  {count:>4}  {code}", file=sys.stderr)
    if witnesses:
        print("\nwitness kinds:", file=sys.stderr)
        for kind, count in witnesses.most_common():
            print(f"  {count:>4}  {kind}", file=sys.stderr)

    if sample:
        (prop, instance), signal, witness = sample
        print(f"\nsample  {prop.split('.')[-1]} @ {instance}", file=sys.stderr)
        print(f"  observation {signal}", file=sys.stderr)
        print(f"  {witness}", file=sys.stderr)

    # Non-zero when the gate is not met, so a runner cannot record a pass by
    # reading only the exit status of the transport that produced the input.
    return 0 if hits == len(lost) and lost else 1


if __name__ == "__main__":
    sys.exit(main())
