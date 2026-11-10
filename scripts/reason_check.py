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
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build/veval"))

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
        # T16 knows this fixed layout; wide[1:0] really is absent.
        ("p_aggregate", "u_agg", "wide"):
            ("WIDTH-TYPE/read-outside", ["WIDTH-TYPE/read-outside"]),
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
    # The per-taxonomy fixed regressions (added by PD2-028 §2). One minimal
    # design per kind, shape copied from a real intent entry; every expected
    # value was written down AFTER being measured, never written first and
    # the code bent to it -- the handshake one's initial expectation was
    # wrong and was corrected to the measurement.
    ("test/tools/class_r7_inertness.sv", "class_r7_inertness", {
        ("p_r7", "u_dec", "opcode"): (None, []),      # R7: lands at the decoder
        ("p_r7", "u_exe", "opcode"): (None, []),      # not at the exe unit, no code
    }),
    ("test/tools/class_handshake.sv", "class_handshake", {
        ("p_hs", "u_sink", "a_valid"): (None, []),
        ("p_hs", "u_sink", "a_ready"): (None, []),
        ("p_hs", "u_stage", "a_ready"): (None, []),   # the pair cannot be split
    }),
    ("test/tools/class_payload.sv", "class_payload", {
        ("p_payload", "u_cons", "payload"): (None, []),  # $stable is expressible
        ("p_payload", "u_cons", "v"): (None, []),
    }),
    ("test/tools/class_transaction.sv", "class_transaction", {
        ("p_tx", "u_port", "a_bits"): (None, []),     # goes in as a slice
        ("p_tx", "u_port", "valid"): (None, []),      # valid stays with the issuer
    }),
    ("test/tools/class_access.sv", "class_access", {
        ("p_access", "u_arr", "req"): (None, []),
        ("p_access", "u_arr", "wen"): (None, []),
        ("p_access", "u_dec", "req"): (None, []),
    }),
    ("test/tools/abort_unit.sv", "abort_unit", {
        # 11-07 assertion policy: only reset is missing, so carry the stronger
        # body and retain its directional route instead of a reset refusal.
        ("p_guarded", "u_nores", "rst"):
            ("abort-dropped", []),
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
    # BLACKBOX-INTERFACE, which returned false unconditionally until
    # PLAN-2-tool T5. One positive and four negatives: the attempt before this
    # one could not fire on any input at all, so a detector with no controls
    # is exactly what must not be trusted here.
    ("test/tools/blackbox_unit.sv", "blackbox_unit", {
        ("p_other", "u_bb", "other"):
            ("BLACKBOX-INTERFACE", ["BLACKBOX-INTERFACE"]),
        # A landing on the blackbox's own PORTS is an ordinary landing -- the
        # interface contract survives the body being abstracted.
        ("p_wdata", "u_bb", "wdata"): (None, []),
        # The same refusal shape at modules that DO have a body. If any of
        # these acquires the code, the criterion has become "every refusal".
        ("p_wdata", "u_body", "wdata"): (None, []),
        ("p_wdata", "u_wrap", "wdata"): (None, []),   # only an instance in it
        ("p_wdata", "u_pass", "wdata"): (None, []),   # only an assign in it
    }),
    # The real select shapes, and what they actually produce (T6). Neither
    # DYNAMIC-SELECT nor WIDTH-TYPE is among them, and the corpus header
    # carries the census that says why: no port binding in any of the four
    # subjects has a runtime index.
    ("test/tools/select_shapes.sv", "select_shapes", {
        # A packed 2-D lane -- mx_mini_systolic_array's PE feed.
        ("p_lane", "u_2d", "vert"): ("COMPUTED-COMB", ["COMPUTED-COMB"]),
        # A part select at a genvar offset -- mx_systolic_mcu.sv:287.
        ("p_part", "u_ps", "v1_element"):
            ("COMPUTED-COMB", ["COMPUTED-COMB"]),
        # The implicit widening TODO.md 8 calls out: it carries.
        ("p_exp", "u_exp", "signed_exp_a"): (None, []),
    }),
    # The T1 and T2 corpora, so that the whole set is driven from one command.
    # Their real regressions are in C++ -- a prove verdict and a printed bit
    # range are not reason codes -- but a transport that stopped carrying
    # these would break both silently otherwise.
    ("test/tools/assume_unit.sv", "assume_unit", {
        ("p_accumulate", "u_pe", "acc_out"): (None, []),
        ("a_no_reset", "u_pe", "rst"): (None, []),
        ("p_clear_not_streaming", "u_pe", "clear_accumulator"): (None, []),
    }),
    ("test/tools/partial_unit.sv", "partial_unit", {
        ("p_lane_high", "u_lane2", "in_top_element"): (None, []),
        ("p_lane_low", "u_lane2", "in_top_element"): (None, []),
        # Two runs of one signal: the monitor carries, the printed form does
        # not. reason_check sees only the first half.
        ("p_exp", "u_exp", "signed_exp_a"): (None, []),
    }),
    # PLAN-2c milestone 1 -- WHOLE-MEMBER CONCATENATION.
    #
    # `port = {s_k, ..., s_0}' with every member the whole of some signal.
    # The shape is coral's RVVCmd command bundle: benchmark/coral-npu/
    # netlist/design.v:339743-339747 tiles `lcmd[19:0]' out of five whole
    # wires, and test/tools/concat_cmd_unit.sv is those five, at their real
    # widths and their real offsets, written as the port binding sigma reads.
    #
    # Every triple carries, so every entry here is `None'. That is a weaker
    # statement than it looks -- reason_check reads `None' as "no code", which
    # a signal with no relation to the instance also satisfies -- so the
    # DIRECTION (reached, round-tripped, and printed at the bits hand-computed
    # in the corpus header) is pinned in test/tools/concat_m1_check.py and in
    # src/transport/test_property_transport.cpp instead. What this table adds
    # is the thing it is for: that no refusal code comes back.
    ("test/tools/concat_cmd_unit.sv", "concat_cmd_unit", {
        # The child, where the concatenation is.
        ("p_vstart_top", "u_lcq", "uop_vstart"): (None, []),
        ("p_vstart_whole", "u_lcq", "uop_vstart"): (None, []),
        ("p_index_mid", "u_lcq", "uop_index_max"): (None, []),
        ("p_evl_mid", "u_lcq", "evl"): (None, []),
        ("p_vma", "u_lcq", "force_vma_agnostic"): (None, []),
        ("p_vta_low", "u_lcq", "force_vta_agnostic"): (None, []),
        ("p_two_members", "u_lcq", "uop_vstart"): (None, []),
        ("p_two_members", "u_lcq", "evl"): (None, []),
        # The grandchild, reached through a WHOLE binding below the
        # concatenation: composition, which is where a rebase applied twice
        # shows up.
        #
        # The parent signal on THIS hop is `lcmd', not a member name. Below
        # the concatenation the members no longer exist: the first hop
        # rewrote every one of them onto `lcmd', and the second edge's
        # binding is `cmd_i(lcmd)' -- a whole wire whose parent signal is
        # `lcmd'. That is what these rows are about, and it is not special to
        # concatenation: HEAD reports the same for a plain slice, naming the
        # signal the binding on the hop actually mentions.
        #
        # Seven rows, not eight, for the same reason: `p_two_members' names
        # two members above the first hop and ONE signal below it.
        ("p_vstart_top", "u_sink", "lcmd"): (None, []),
        ("p_vstart_whole", "u_sink", "lcmd"): (None, []),
        ("p_index_mid", "u_sink", "lcmd"): (None, []),
        ("p_evl_mid", "u_sink", "lcmd"): (None, []),
        ("p_vma", "u_sink", "lcmd"): (None, []),
        ("p_vta_low", "u_sink", "lcmd"): (None, []),
        ("p_two_members", "u_sink", "lcmd"): (None, []),
    }),
    # The other half of milestone 1: the shapes it does NOT admit, which must
    # keep refusing. Members that are slices (coral design.v:339733), a
    # repeated bit (PLENA_full design.v:660085, inside a bundle), constant
    # padding (coral design.v:339726, and design.v:314632 as a port binding).
    #
    # `p_evl_in_bundle' is the discriminating one. `evl' IS a whole member of
    # u_signext's port; it still must not carry, because the port also holds
    # a bit with two homes. Admitting the good members of a bad bundle is
    # milestone 2 done without its per-bit certificates, and no count would
    # show it.
    #
    # The `None' rows here are the OTHER direction -- a property that has
    # nothing to do with an instance -- and they are listed so the table
    # covers every triple these corpora produce. concat_m1_check.py
    # distinguishes them from landings by `reached'.
    ("test/tools/concat_refused_unit.sv", "concat_refused_unit", {
        ("p_inst_top", "u_slicemem", "inst"):
            (None, []),
        ("p_inst_top", "u_signext", "inst"): (None, []),
        ("p_inst_top", "u_pad", "inst"): (None, []),
        ("p_evstart_mid", "u_slicemem", "evstart"):
            (None, []),
        ("p_evstart_mid", "u_signext", "evstart"): (None, []),
        ("p_evstart_mid", "u_pad", "evstart"): (None, []),
        ("p_exp_low", "u_signext", "signed_exp_a"):
            (None, []),
        ("p_exp_low", "u_slicemem", "signed_exp_a"): (None, []),
        ("p_exp_low", "u_pad", "signed_exp_a"): (None, []),
        ("p_evl_in_bundle", "u_signext", "evl"):
            (None, []),
        ("p_evl_in_bundle", "u_slicemem", "evl"): (None, []),
        ("p_evl_in_bundle", "u_pad", "evl"): (None, []),
        ("p_csr", "u_pad", "csr_vstart"):
            (None, []),
        ("p_csr", "u_slicemem", "csr_vstart"): (None, []),
        ("p_csr", "u_signext", "csr_vstart"): (None, []),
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
    stronger = set()
    for transport in run(design, top).get("transports", []):
        prop = transport["property"].split(".")[-1]
        instance = transport["instance"].split(".")[-1]
        if transport.get("abort_dropped") and transport.get("correspondence_direction") == "target-implies-source":
            stronger.add((prop, instance))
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
        if wantPrimary == "abort-dropped":
            passed = key not in seen and key[:2] in stronger
            print(f"  {label:<42}abort-dropped stronger body: {passed}")
            failures += not passed
            continue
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
