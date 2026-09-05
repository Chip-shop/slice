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


def path_forms(path):
    forms = {str(path), str(path.resolve())}
    try:
        forms.add(str(path.resolve().relative_to(Path.cwd())))
    except ValueError:
        pass
    return sorted(forms, key=len, reverse=True)


def normalizer(reference, candidate):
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

    return normalize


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
    args = parser.parse_args()
    normalize = normalizer(args.reference, args.candidate)
    failed = False
    for name in FILES:
        left = args.reference / name
        right = args.candidate / name
        if not left.is_file() or not right.is_file():
            print(f"BLOCKER {name}: missing input", file=sys.stderr)
            failed = True
            continue
        differences = compare(
            normalize(json.loads(left.read_text())),
            normalize(json.loads(right.read_text())),
        )
        if differences:
            failed = True
            print(f"BLOCKER {name}: key/value mismatch", file=sys.stderr)
            for difference in differences:
                print(f"  {difference}", file=sys.stderr)
        else:
            print(f"  ok   {name}: key-for-key equal (paths/timestamp normalized)")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
