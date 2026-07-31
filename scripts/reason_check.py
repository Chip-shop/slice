#!/usr/bin/env python3
"""Do the attribution codes still say what benchmark/reason_unit.sv expects?

The third known-answer corpus in this repository, after the SVA fragment and
the entailment criterion. The pattern is the same and it is the only defence
against a criterion drifting: a design small enough to reason about by hand,
the correct answers written down, and a script that fails when they change.

Two properties are pinned here and the second is the reason the file exists.

Each premise fires on a case that violates it and stays quiet on cases that do
not -- ordinary regression. And when SEVERAL premises fail at once, all of
them are recorded and the frozen precedence table picks the label. An earlier
design reported only the first failure with the catch-all tested inside a
stage, and `p_aggregate' at `u_agg' proved it unworkable: the catch-all always
won, and MULTI-SIGNAL-AGGREGATE could not be produced by any input at all.
That case is the regression, and it is why `--json' is parsed rather than the
human line: the human line shows the primary, the JSON shows the set.

  scripts/reason_check.py            # builds nothing, expects ./build/veval
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VEVAL = os.path.join(ROOT, "build/veval")
DESIGN = os.path.join(ROOT, "benchmark/reason_unit.sv")

# (property, instance, signal) -> (expected primary, expected full set)
#
# `None' as the primary means the signal must carry: no codes at all. The
# expectations are duplicated in comments in the design itself, so a reader of
# either file sees the intent without the other.
EXPECTED = {
    ("p_whole", "u_whole", "wide"): (None, []),
    ("p_aggregate", "u_agg", "wide"):
        ("MULTI-SIGNAL-AGGREGATE", ["MULTI-SIGNAL-AGGREGATE"]),
    ("p_outside", "u_slice", "wide"):
        ("WIDTH-TYPE/read-outside", ["WIDTH-TYPE/read-outside"]),
    # A tied-off port mentions no parent signal, so no observation can fail
    # because of it: the honest answer is that the property has nothing to say
    # about this instance. See the design's comment -- CONSTANT is a fact
    # about the binding census, not a refusal reason.
    ("p_whole", "u_const", "wide"): (None, []),
}


def run():
    result = subprocess.run(
        [VEVAL, "transport", DESIGN, "--top", "reason_unit", "--json"],
        capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        print(result.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"veval exited {result.returncode}")
    return json.loads(result.stdout)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("build/veval not found; cmake --build build first")

    seen = {}
    for transport in run().get("transports", []):
        prop = transport["property"].split(".")[-1]
        instance = transport["instance"].split(".")[-1]
        for fate in transport.get("signals", []):
            signal = fate["parent"].split(".")[-1]
            seen[(prop, instance, signal)] = (
                fate.get("primary_reason_code"),
                fate.get("all_reason_codes", []),
                fate.get("reached", False))

    failures = 0
    print(f"{'CASE':<44}{'EXPECTED':<26}{'ACTUAL'}")
    print("-" * 92)
    for key, (wantPrimary, wantAll) in sorted(EXPECTED.items()):
        label = f"{key[0]} @ {key[1]} : {key[2]}"
        if key not in seen:
            print(f"{label:<44}{str(wantPrimary):<26}MISSING")
            failures += 1
            continue
        gotPrimary, gotAll, reached = seen[key]
        if wantPrimary is None:
            ok = gotPrimary is None
            actual = "carried" if reached and gotPrimary is None else \
                     (gotPrimary or "not carried, no code")
        else:
            ok = gotPrimary == wantPrimary and sorted(gotAll) == sorted(wantAll)
            actual = f"{gotPrimary} {sorted(gotAll)}"
        expected = "carried" if wantPrimary is None else \
            f"{wantPrimary} {sorted(wantAll)}"
        print(f"{label:<44}{expected:<26}{actual}"
              f"{'' if ok else '   <-- MISMATCH'}")
        if not ok:
            failures += 1

    print("-" * 92)
    print(f"{len(EXPECTED) - failures} of {len(EXPECTED)} cases as expected")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
