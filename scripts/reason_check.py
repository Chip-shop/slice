#!/usr/bin/env python3
"""Do the attribution codes still say what test/tools/reason_unit.sv expects?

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

# design -> top -> {(property, instance, signal): (expected primary, full set)}
#
# `None' as the primary means the signal must carry: no codes at all. The
# expectations are duplicated in comments in the designs themselves, so a
# reader of either file sees the intent without the other.
#
# All three corpora run from one command on purpose. crossclock_unit was
# checked by hand and nothing else, which is how a CROSS-CLOCK case silently
# became REGISTERED for the length of one edit: the clock domain was being
# read off whichever alias name the search happened to end on. A known-answer
# case nobody runs is a comment.
CORPORA = [
    ("test/tools/reason_unit.sv", "reason_unit", {
        ("p_whole", "u_whole", "wide"): (None, []),
        ("p_aggregate", "u_agg", "wide"):
            ("MULTI-SIGNAL-AGGREGATE", ["MULTI-SIGNAL-AGGREGATE"]),
        ("p_outside", "u_slice", "wide"):
            ("WIDTH-TYPE/read-outside", ["WIDTH-TYPE/read-outside"]),
        # A tied-off port mentions no parent signal, so no observation can
        # fail because of it: the honest answer is that the property has
        # nothing to say about this instance. See the design's comment --
        # CONSTANT is a fact about the binding census, not a refusal reason.
        ("p_whole", "u_const", "wide"): (None, []),
        # The register whose input is the observation itself, written whole.
        # The easy shape; register_shapes.sv covers the ones that need an
        # auxiliary wire.
        ("p_staged", "u_staged", "wide"):
            ("NO-SAME-CYCLE-WITNESS",
             ["NO-SAME-CYCLE-WITNESS", "REGISTERED"]),
    }),
    ("test/tools/register_shapes.sv", "register_shapes", {
        # Written field by field -- what a packed struct becomes, and what
        # PLENA's drift actually does.
        ("p_shapes", "u_lo", "wide"):
            ("NO-SAME-CYCLE-WITNESS",
             ["NO-SAME-CYCLE-WITNESS", "REGISTERED"]),
        # Written from a slice.
        ("p_shapes", "u_plain", "wide"):
            ("NO-SAME-CYCLE-WITNESS",
             ["NO-SAME-CYCLE-WITNESS", "REGISTERED"]),
        # Written whole, read as a slice: the control, which must not break.
        ("p_shapes", "u_slice", "wide"):
            ("NO-SAME-CYCLE-WITNESS",
             ["NO-SAME-CYCLE-WITNESS", "REGISTERED"]),
    }),
    # 按类型学的固定回归(PD2-028 §2 追加)。每类一份最小设计,形状抄自
    # 真实 intent 条目;期望值全部由实测确定后写下,不是先写期望再让代码
    # 迎合它 —— 握手那一份的初始期望就是错的,已按实测改正。
    ("test/tools/class_r7_inertness.sv", "class_r7_inertness", {
        ("p_r7", "u_dec", "opcode"): (None, []),      # R7:落到译码器
        ("p_r7", "u_exe", "opcode"): (None, []),      # 不到执行单元,无码
    }),
    ("test/tools/class_handshake.sv", "class_handshake", {
        ("p_hs", "u_sink", "a_valid"): (None, []),
        ("p_hs", "u_sink", "a_ready"): (None, []),
        ("p_hs", "u_stage", "a_ready"): (None, []),   # 握手对拆不开
    }),
    ("test/tools/class_payload.sv", "class_payload", {
        ("p_payload", "u_cons", "payload"): (None, []),  # $stable 可表达
        ("p_payload", "u_cons", "v"): (None, []),
    }),
    ("test/tools/class_transaction.sv", "class_transaction", {
        ("p_tx", "u_port", "a_bits"): (None, []),     # 切片进去了
        ("p_tx", "u_port", "valid"): (None, []),      # valid 留在发起方
    }),
    ("test/tools/class_access.sv", "class_access", {
        ("p_access", "u_arr", "req"): (None, []),
        ("p_access", "u_arr", "wen"): (None, []),
        ("p_access", "u_dec", "req"): (None, []),
    }),
    ("test/tools/abort_unit.sv", "abort_unit", {
        # The `disable iff' guard has nowhere to land: a combinational child
        # with no reset port. A different failure from an observation that
        # did not carry, and 32 pairs in the frozen corpus.
        ("p_guarded", "u_nores", "rst"):
            ("DISABLE-IFF-INCOMPATIBLE", ["DISABLE-IFF-INCOMPATIBLE"]),
        ("p_guarded", "u_nores", "wide"): (None, []),
        # Control: a child that does have a reset carries the whole property.
        ("p_guarded", "u_res", "rst"): (None, []),
        ("p_guarded", "u_res", "wide"): (None, []),
    }),
    ("test/tools/computed_unit.sv", "computed_unit", {
        # The parent computes what it drives; from inside the child there is
        # no way to recover `a'.
        ("p_a", "u_comp", "a"):
            ("NO-SAME-CYCLE-WITNESS",
             ["NO-SAME-CYCLE-WITNESS", "REGISTERED", "COMPUTED-COMB"]),
        ("p_a", "u_whole", "a"): (None, []),
    }),
    ("test/tools/crossclock_unit.sv", "crossclock_unit", {
        # A genuine domain crossing.
        ("xclk_source_bounded", "u_cons", "source"):
            ("NO-SAME-CYCLE-WITNESS",
             ["NO-SAME-CYCLE-WITNESS", "CROSS-CLOCK"]),
        # Identical topology on ONE clock. Without this control a detector
        # that called every registered path a crossing would look healthy.
        ("xclk_control_bounded", "u_cons2", "source"):
            ("NO-SAME-CYCLE-WITNESS",
             ["NO-SAME-CYCLE-WITNESS", "REGISTERED"]),
    }),
]


def run(design, top):
    result = subprocess.run(
        [VEVAL, "transport", os.path.join(ROOT, design), "--top", top,
         "--json"],
        capture_output=True, text=True, timeout=600)
    if result.returncode != 0:
        print(result.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"veval exited {result.returncode} on {design}")
    return json.loads(result.stdout)


def check(design, top, expected):
    seen = {}
    for transport in run(design, top).get("transports", []):
        prop = transport["property"].split(".")[-1]
        instance = transport["instance"].split(".")[-1]
        for fate in transport.get("signals", []):
            signal = fate["parent"].split(".")[-1]
            seen[(prop, instance, signal)] = (
                fate.get("primary_reason_code"),
                fate.get("all_reason_codes", []),
                fate.get("reached", False))

    failures = 0
    print(f"\n== {design}")
    for key, (wantPrimary, wantAll) in sorted(expected.items()):
        label = f"{key[0]} @ {key[1]} : {key[2]}"
        if key not in seen:
            print(f"  {label:<42}{str(wantPrimary):<26}MISSING")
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
        want = "carried" if wantPrimary is None else \
            f"{wantPrimary} {sorted(wantAll)}"
        print(f"  {label:<42}{want:<44}{actual}"
              f"{'' if ok else '   <-- MISMATCH'}")
        if not ok:
            failures += 1
    return failures, len(expected)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("build/veval not found; cmake --build build first")

    failures = cases = 0
    for design, top, expected in CORPORA:
        bad, total = check(design, top, expected)
        failures += bad
        cases += total

    print(f"\n{cases - failures} of {cases} cases as expected")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
