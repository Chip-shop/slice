#!/usr/bin/env python3
"""Compare an N5 ledger to its frozen source without masking semantic drift.

Only the two run roots embedded in record paths and a literal `timestamp`
field are normalized. Every other JSON key and value is compared recursively.
"""

import argparse
import json
from pathlib import Path
import sys


FILES = ("verdicts.json", "transport.json", "discharge.json")
OPTIONAL_NULL_FIELDS = frozenset(("seconds", "peak_rss_kb"))

# --- the D6 normalization (SPEC-broadcast A5) -------------------------------
#
# Widening `part arrived' into its own answer is allowed to change a frozen
# ledger in exactly two ways, and this switch names them so that anything
# else is still a finding:
#
#   NEW KEYS      `arrived', `dropped' and `assume_grade' are derived from
#                 `signals[]', which is compared unchanged. Dropping them is
#                 not masking a difference; keeping them would make every
#                 pre-D6 ledger differ from every post-D6 one on records
#                 nothing about the transport moved.
#
#   partial       a record whose signals partly arrived read `blocked'
#                 before D6. Mapping it back is what lets `did the transport
#                 SEMANTICS move?' be asked at all. A record that changed in
#                 any other way -- a signal that used to reach and no longer
#                 does, a reason code that moved -- survives the mapping and
#                 is reported.
#
# Both are off unless asked for: a diff of two ledgers from the same side of
# D6 must stay exact.
D6_ADDED_KEYS = ("arrived", "dropped", "assume_grade", "certified")


def fold_d6(value, key=""):
    """Drop D6's added keys and map `partial' back to `blocked'."""
    if isinstance(value, dict):
        return {name: fold_d6(item, name)
                for name, item in value.items()
                if name not in D6_ADDED_KEYS}
    if isinstance(value, list):
        return [fold_d6(item) for item in value]
    if key == "result" and value == "partial":
        return "blocked"
    return value


def path_forms(path):
    forms = {str(path), str(path.resolve())}
    try:
        forms.add(str(path.resolve().relative_to(Path.cwd())))
    except ValueError:
        pass
    return sorted(forms, key=len, reverse=True)


# --- the ordered-tiling fix (2026-09-05) -----------------------------------
#
# `signalAliases' used to treat any concatenation of slices of one signal
# whose widths add up as a rename of that signal, without checking that the
# slices tile it IN ORDER. `{instr[3:0], instr[7:4]}' is built from every bit
# of `instr' exactly once and is not `instr'; accepted as a rename, a
# boundary assumption about `instr[3:0]' was planted at the child as a
# sentence about the wrong four bits, recorded `path: ["whole"]' with a round
# trip that passed.
#
# A record the fix re-judges loses a signal it used to carry: `reached' goes
# true -> false and the signal's path becomes `no-relation'. Those records are
# LISTED, one by one, and taken out of the comparison; every other difference
# is still reported. Folding them in silently would hide the next bug of the
# same shape behind this one's allowance.


def alias_refix(before, after):
    """True when this record differs only by losing carried signals."""
    if before.get("result") == after.get("result"):
        return False
    if after.get("result") != "blocked":
        return False
    was = {s["parent"]: s for s in before.get("signals", [])}
    now = {s["parent"]: s for s in after.get("signals", [])}
    if set(was) != set(now):
        return False
    lost = False
    for name, signal in was.items():
        other = now[name]
        if signal["reached"] and not other["reached"]:
            if other.get("path") != ["no-relation"]:
                return False
            lost = True
        elif signal["reached"] != other["reached"]:
            return False
    return lost


def split_refixed(reference, candidate):
    """Remove the re-judged records from both sides; return them."""
    if not (isinstance(reference, dict) and isinstance(candidate, dict)):
        return []
    if "transports" not in reference or "transports" not in candidate:
        return []
    before = {(r["property"], r["instance"]): r for r in reference["transports"]}
    after = {(r["property"], r["instance"]): r for r in candidate["transports"]}
    refixed = [key for key in sorted(set(before) & set(after))
               if alias_refix(before[key], after[key])]
    if not refixed:
        return []
    keep = set(refixed)
    reference["transports"] = [r for r in reference["transports"]
                               if (r["property"], r["instance"]) not in keep]
    candidate["transports"] = [r for r in candidate["transports"]
                               if (r["property"], r["instance"]) not in keep]
    return refixed


def normalizer(reference, candidate, d6=False):
    forms = [(form, "<ledger-root>") for form in path_forms(reference)]
    forms += [(form, "<ledger-root>") for form in path_forms(candidate)]

    def normalize(value, key=""):
        if isinstance(value, dict):
            return {name: normalize(item, name) for name, item in value.items()}
        if isinstance(value, list):
            return [normalize(item) for item in value]
        if key == "timestamp":
            return "<timestamp>"
        if isinstance(value, str):
            for old, new in forms:
                value = value.replace(old, new)
        return value

    if not d6:
        return normalize
    return lambda value, key="": fold_d6(normalize(value, key), key)


def compare(reference, candidate, where="$"):
    if type(reference) is not type(candidate):
        return [f"{where}: type {type(reference).__name__} != {type(candidate).__name__}"]
    if isinstance(reference, dict):
        # New per-landing cost fields are appended by the one-click artifact.
        # Frozen ledgers predate them, so an absent field and explicit null
        # both mean no recorded in-process attempt. A numeric value remains a
        # real difference and is never masked.
        missing = sorted(
            key for key in set(reference) - set(candidate)
            if not (key in OPTIONAL_NULL_FIELDS and reference[key] is None)
        )
        extra = sorted(
            key for key in set(candidate) - set(reference)
            if not (key in OPTIONAL_NULL_FIELDS and candidate[key] is None)
        )
        differences = []
        if missing:
            differences.append(f"{where}: missing keys {missing}")
        if extra:
            differences.append(f"{where}: extra keys {extra}")
        for key in sorted(set(reference) & set(candidate)):
            differences += compare(reference[key], candidate[key], f"{where}.{key}")
            if len(differences) >= 20:
                return differences
        return differences
    if isinstance(reference, list):
        if len(reference) != len(candidate):
            return [f"{where}: length {len(reference)} != {len(candidate)}"]
        differences = []
        for index, (left, right) in enumerate(zip(reference, candidate)):
            differences += compare(left, right, f"{where}[{index}]")
            if len(differences) >= 20:
                return differences
        return differences
    if reference != candidate:
        return [f"{where}: {reference!r} != {candidate!r}"]
    return []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("reference", type=Path)
    parser.add_argument("candidate", type=Path)
    parser.add_argument(
        "--list-alias-refix", action="store_true",
        help="take the records the ordered-tiling fix re-judged out of the "
             "comparison and LIST them one by one. Not a fold: every other "
             "difference is still reported, and a run with none of these "
             "prints nothing extra.")
    parser.add_argument(
        "--fold-d6", action="store_true",
        help="tolerate exactly the two differences SPEC-broadcast D6 is "
             "allowed to make: the added keys %s, and `result: partial\' "
             "where the frozen ledger says `blocked\'. Everything else is "
             "still compared key for key." % (", ".join(D6_ADDED_KEYS),))
    args = parser.parse_args()
    normalize = normalizer(args.reference, args.candidate, args.fold_d6)
    failed = False
    for name in FILES:
        left = args.reference / name
        right = args.candidate / name
        if not left.is_file() or not right.is_file():
            print(f"BLOCKER {name}: missing input", file=sys.stderr)
            failed = True
            continue
        leftJson = normalize(json.loads(left.read_text()))
        rightJson = normalize(json.loads(right.read_text()))
        if args.list_alias_refix:
            refixed = split_refixed(leftJson, rightJson)
            if refixed:
                print(f"  note {name}: {len(refixed)} record(s) re-judged by "
                      f"the ordered-tiling fix, listed and excluded:")
                for entry, instance in refixed:
                    print(f"    {entry} @ {instance}")
        differences = compare(leftJson, rightJson)
        if differences:
            failed = True
            print(f"BLOCKER {name}: key/value mismatch", file=sys.stderr)
            for difference in differences:
                print(f"  {difference}", file=sys.stderr)
        else:
            folded = ", D6 folded" if args.fold_d6 else ""
            print(f"  ok   {name}: key-for-key equal "
                  f"(paths/timestamp normalized{folded})")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
