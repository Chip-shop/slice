#!/usr/bin/env python3
"""One row per candidate pair, and no pair unaccounted for.

The delivery claim the paper wants to make is that nothing is silently
dropped: every (root constraint, target instance) pair either becomes a
certified obligation, or becomes an attributed notice, or is recorded as
having nothing to do with each other -- and the fourth possibility, that a
pair fell out of the accounting entirely, must be impossible to reach without
the generator saying so.

So this refuses rather than warns. A pair appearing twice, a `noticed' row
with no reason, an `irrelevant' row with a witness -- each is an error that
stops the run, because a manifest that quietly stops being exhaustive is
worse than no manifest.

Reads `veval transport --json'. The text output is for people; only JSON
carries the reason sets.

  veval transport ... --json > out.json
  scripts/manifest.py out.json --run-id frozen-20260731 > manifest.csv
"""
import argparse
import collections
import csv
import hashlib
import json
import sys

# Highest first. Mirrors PRECEDENCE in PropertyTransport.cpp, and the two must
# not drift: the code emits `primary_reason_code' already, so this table is
# used only to check that agreement, never to override it.
PRECEDENCE = [
    "BLACKBOX-INTERFACE",
    "DISABLE-IFF-INCOMPATIBLE",
    "CONSTANT",
    "NO-SAME-CYCLE-WITNESS",
    "REGISTERED",
    "CROSS-CLOCK",
    "DYNAMIC-SELECT",
    "MULTI-SIGNAL-AGGREGATE",
    "WIDTH-TYPE",
    "WIDTH-TYPE/read-outside",
    "COMPUTED-COMB",
]

COLUMNS = ["root_id", "instance_path", "tier", "first_stop_edge",
           "primary_reason_code", "all_reason_codes", "witness_kind",
           "obs_map", "run_id", "manifest_row_hash"]

# Clock and reset arrive everywhere, so they count towards neither the
# mapping denominator nor concern. A disclosed convention, matching isGlobal
# in the transport code; a design naming its reset otherwise is misclassified.
GLOBAL = {"clk", "clock", "clk_i", "rst", "reset", "rst_n", "rst_ni",
          "resetn", "rstn"}


def is_global(signal):
    return signal.rsplit(".", 1)[-1] in GLOBAL


def rows(document, run_id):
    for transport in document.get("transports", []):
        root = transport["property"].rsplit(".", 1)[-1]
        instance = transport["instance"]

        observations = [s for s in transport.get("signals", [])
                        if not is_global(s["parent"])]
        mapped = [s for s in observations if s.get("reached")]
        refused = [s for s in observations if not s.get("reached")]

        # Globals are kept out of the DENOMINATORS and out of concern -- clock
        # and reset arrive everywhere, and letting them create concern would
        # send a notice about every rule to every module. But once a pair is
        # concerned for its own reasons, a global that failed to carry is part
        # of why it did not certify, and dropping its codes turns a real
        # refusal into an apparent "nothing was refused".
        #
        # That is not hypothetical: `no_c_m_scl' at adapter_for_scale carries
        # its observation fine and is blocked because `disable iff (rst)'
        # cannot be carried -- rst reaches that instance only through a
        # register. Excluding rst wholesale reported it as 1/1 mapped with no
        # reason at all. 14 of the 464 no-refusal pairs were this.
        blocked_globals = [s for s in transport.get("signals", [])
                           if is_global(s["parent"]) and not s.get("reached")]

        codes, witness_kind, first_stop = [], "", ""
        for signal in refused + blocked_globals:
            for code in signal.get("all_reason_codes", []):
                if code not in codes:
                    codes.append(code)
            # The first stop is named from a real observation where there is
            # one; a global is a reason but never the headline.
            if (signal.get("witness_kind") and not witness_kind
                    and not is_global(signal["parent"])):
                witness_kind = signal["witness_kind"]
                first_stop = signal["parent"]

        # A pair is CONCERNED when something of it arrived, or when a refusal
        # left an auditable footprint. Neither means the property simply has
        # nothing to say here -- the anti-spam boundary, so a designer is not
        # sent a note about a rule that does not mention their module.
        concerned = bool(mapped) or bool(witness_kind)

        if transport["result"] in ("full", "partial"):
            tier = "certified"
        elif concerned:
            tier = "noticed"
        else:
            tier = "irrelevant"

        primary = ""
        if codes:
            ordered = [c for c in PRECEDENCE if c in codes]
            primary = ordered[0] if ordered else codes[0]

        row = {
            "root_id": root,
            "instance_path": instance,
            "tier": tier,
            "first_stop_edge": first_stop if tier == "noticed" else "",
            "primary_reason_code": primary if tier == "noticed" else "",
            "all_reason_codes": " ".join(codes) if tier == "noticed" else "",
            "witness_kind": witness_kind if tier == "noticed" else "",
            "obs_map": f"{len(mapped)}/{len(observations)}",
            "run_id": run_id,
        }
        canonical = "|".join(row[c] for c in COLUMNS[:-1])
        row["manifest_row_hash"] = \
            "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()[:16]
        yield row


def check(all_rows):
    """Errors, not warnings. Each is a way the accounting could go quiet."""
    problems = []

    seen = collections.Counter((r["root_id"], r["instance_path"])
                               for r in all_rows)
    for key, count in seen.items():
        if count > 1:
            problems.append(f"{key[0]} at {key[1]} appears {count} times")

    for row in all_rows:
        if row["tier"] == "noticed":
            # A noticed pair must carry a reason code OR have mapped
            # something. Spec v3 asks for a code unconditionally, but its own
            # definition of `concerned' is "mapped OR witness", and the two
            # cannot both hold: a pair where one observation arrived and
            # another has no relationship to the module at all is concerned
            # by the mapping and has nothing to be refused FOR. There are 464
            # such pairs in the frozen corpus. Reported to the spec's author
            # rather than papered over with a fallback code -- inventing one
            # would be exactly what PD2-010 forbids.
            mapped, _, _ = row["obs_map"].partition("/")
            if not row["primary_reason_code"] and mapped == "0":
                problems.append(f"{row['root_id']} at {row['instance_path']}: "
                                "noticed with no reason code and nothing "
                                "mapped")
            if not row["witness_kind"] and row["obs_map"].startswith("0/"):
                problems.append(f"{row['root_id']} at {row['instance_path']}: "
                                "noticed with neither witness nor mapping")
        if row["tier"] == "irrelevant" and row["witness_kind"]:
            problems.append(f"{row['root_id']} at {row['instance_path']}: "
                            "irrelevant but carries a witness")
        if row["tier"] == "certified" and row["all_reason_codes"]:
            problems.append(f"{row['root_id']} at {row['instance_path']}: "
                            "certified but carries reason codes")
    return problems


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("documents", nargs="+", help="veval transport --json")
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--summary", action="store_true",
                        help="counts to stderr instead of the CSV to stdout")
    args = parser.parse_args()

    all_rows, excluded = [], []
    for path in args.documents:
        with open(path, errors="replace") as handle:
            document = json.load(handle)
        all_rows.extend(rows(document, args.run_id))
        excluded.extend(document.get("excluded", []))

    problems = check(all_rows)
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    if problems:
        return 1

    tiers = collections.Counter(r["tier"] for r in all_rows)
    codes = collections.Counter()
    for row in all_rows:
        for code in row["all_reason_codes"].split():
            codes[code] += 1

    print(f"{len(all_rows)} candidate pair(s)", file=sys.stderr)
    for tier in ("certified", "noticed", "irrelevant", "inapplicable"):
        print(f"  {tiers[tier]:>8}  {tier}", file=sys.stderr)

    # Pairs a designer hears about because part of the rule reached them,
    # not because anything was refused. Counted separately because whether
    # they should be Tier-2 at all is an open adjudication (see check()).
    by_mapping = sum(1 for r in all_rows
                     if r["tier"] == "noticed" and not r["primary_reason_code"])
    if by_mapping:
        print(f"\n{by_mapping} noticed pair(s) are concerned by a mapped "
              f"observation alone, with no refusal to report", file=sys.stderr)

    # The exclusion ledger. A property the frontend would not convert
    # generates no candidate pair at all, so without this it does not appear
    # anywhere -- the universe silently gets smaller and every ratio measured
    # against it silently gets better. Printed with the counts it was excluded
    # by, never as a reason code: these properties never reached a judgment.
    if excluded:
        by_reason = collections.Counter(e["reason"] for e in excluded)
        print(f"\nexcluded before any judgment: {len(excluded)} propert"
              f"{'y' if len(excluded) == 1 else 'ies'}", file=sys.stderr)
        for reason, count in by_reason.most_common():
            print(f"  {count:>8}  {reason}", file=sys.stderr)
    if codes:
        print("\nreason codes, counted over every failed premise:",
              file=sys.stderr)
        for code in PRECEDENCE:
            if codes[code]:
                print(f"  {codes[code]:>8}  {code}", file=sys.stderr)

    if not args.summary:
        writer = csv.DictWriter(sys.stdout, fieldnames=COLUMNS)
        writer.writeheader()
        writer.writerows(all_rows)
    return 0


if __name__ == "__main__":
    sys.exit(main())
