#!/usr/bin/env python3
"""Known answers for PLAN-2c milestone 1 -- whole-member concatenation.

Driven through the CLI, because the CLI is what a user runs and because three
of the four things milestone 1 promises are only visible there: the reason
code, the witness that says which member blocked a refusal, and the bits the
PRODUCT prints. The C++ half (src/transport/test_property_transport.cpp,
testWholeMemberConcat*) pins the same arithmetic one level down, in
`claimedRebases'; if the two ever disagree, the disagreement is the finding.

Four sections, and the fourth is the one nobody thinks to write:

  A  the positive corpus carries.  test/tools/concat_cmd_unit.sv is coral's
     RVVCmd command bundle at reduced width; every offset below is copied
     from that file's header, which hand-computes them from the netlist.
  B  the refused corpus stays refused.  test/tools/concat_refused_unit.sv --
     slice members, a repeated bit, constant padding -- must keep answering
     MULTI-SIGNAL-AGGREGATE, and must now say WHICH member.
  C  every (property, instance, signal) triple is accounted for, including
     the ones with no relation at all.  reason_check.py's table cannot tell
     `carried' from `not carried, no code' -- both read as `None' there --
     so the direction is pinned here instead.
  D  the non-concatenation paths are byte-identical to HEAD.  PLAN-2c
     definition 4: "the JSON and the product of the non-concatenation paths
     are unchanged byte for byte".  Three corpora, four outputs each,
     against baselines recorded from the HEAD binary (its md5 is in
     test/tools/baseline/README).  A feature that quietly reformats a product
     is a feature that invalidates every stored result in the repository.

    test/tools/concat_m1_check.py            # expects ./build/veval
    VEVAL=/path/to/veval test/tools/concat_m1_check.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build/veval"))
BASELINE = os.path.join(ROOT, "test/tools/baseline")

failures = []
passes = 0


def check(ok, what):
    global passes
    if ok:
        passes += 1
        print(f"  ok   {what}")
    else:
        failures.append(what)
        print(f"  FAIL {what}")


def run(design, top, outDir=None, logDir=None, asJson=False):
    """(stdout, stderr). Both matter: the per-instance report is on stdout and
    the product summary -- `N module spec(s) ... M notice(s)' -- is on
    stderr, and a check that reads only one of them misses half the tool."""
    argv = [VEVAL, "transport", os.path.join(ROOT, design), "--top", top]
    if asJson:
        argv.append("--json")
    if outDir:
        argv += ["--out", outDir]
    if logDir:
        argv += ["--log", logDir]
    done = subprocess.run(argv, capture_output=True, text=True, timeout=900)
    if done.returncode != 0:
        print(done.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"veval exited {done.returncode} on {design}")
    return done.stdout, done.stderr


def slurp(path):
    """Missing means an empty string, so a missing product FAILS a named check
    instead of raising and hiding every check after it."""
    try:
        return open(path).read()
    except FileNotFoundError:
        return ""


def census(design, top):
    """(property, instance, signal) -> (reached, primary code)."""
    seen = {}
    for transport in json.loads(run(design, top, asJson=True)[0])["transports"]:
        prop = transport["property"].split(".")[-1]
        instance = ".".join(transport["instance"].split(".")[1:])
        for fate in transport["signals"]:
            seen[(prop, instance, fate["parent"].split(".")[-1])] = {
                "reached": fate["reached"],
                "code": fate.get("primary_reason_code"),
                "witness": fate.get("witness", ""),
                "round_trip": transport["round_trip"],
                "result": transport["result"],
            }
    return seen


# ---------------------------------------------------------------------------
# A + C -- the positive corpus.
#
# THE TILING, from test/tools/concat_cmd_unit.sv's header, which copies it off
# benchmark/coral-npu/netlist/design.v:339743-339747:
#
#   member              width   lo_i   occupies
#   force_vta_agnostic    1       0    lcmd[0]
#   force_vma_agnostic    1       1    lcmd[1]
#   evl                   8       2    lcmd[9:2]
#   uop_index_max         5      10    lcmd[14:10]
#   uop_vstart            5      15    lcmd[19:15]
#
# A read of s_i[a:b] lands on port[lo_i+a : lo_i+b]. Each line below is that
# sum, done by hand:
#
#   p_vstart_top     uop_vstart[4:3]     15+4 : 15+3  -> [19:18]
#   p_vstart_whole   uop_vstart[4:0]     15+4 : 15+0  -> [19:15]
#   p_index_mid      uop_index_max[2:0]  10+2 : 10+0  -> [12:10]
#   p_evl_mid        evl[7:4]             2+7 :  2+4  -> [9:6]
#   p_two_members    evl[3:0]             2+3 :  2+0  -> [5:2]
#   p_vma            force_vma_agnostic   1+0 :  1+0  -> [1]
#   p_vta_low        force_vta_agnostic   0+0 :  0+0  -> [0]
#
# The second edge is a whole wire, so the grandchild prints the same bits over
# its own port name.
CMD_MEMBERS = {
    "p_vstart_top": "uop_vstart",
    "p_vstart_whole": "uop_vstart",
    "p_index_mid": "uop_index_max",
    "p_evl_mid": "evl",
    "p_vma": "force_vma_agnostic",
    "p_vta_low": "force_vta_agnostic",
}
# (text, how many times it must appear in the child's product)
CMD_PRINTED = [
    ("lcmd[19:18] != 2'b11", 2),      # p_vstart_top, and again in p_two_members
    ("lcmd[19:15] != 5'b11111", 1),
    ("lcmd[12:10] != 3'b111", 1),
    ("lcmd[9:6] != 4'b1111", 1),
    ("lcmd[5:2] != 4'b0000", 1),
    ("!lcmd[1]", 1),
    ("!lcmd[0]", 1),
]


def positive():
    print("\n== A. test/tools/concat_cmd_unit.sv -- whole members carry")
    seen = census("test/tools/concat_cmd_unit.sv", "concat_cmd_unit")

    # The parent signal is the one the binding on THAT hop mentions. Above
    # the first hop that is the member; below it the members are gone -- the
    # concatenation rewrote all five onto `lcmd', and the second edge binds
    # `cmd_i(lcmd)', a whole wire. So the grandchild's triples are keyed on
    # `lcmd'. HEAD names the signal the same way for a plain slice.
    triples = 0
    for prop, member in CMD_MEMBERS.items():
        for instance, signal in (("u_lcq", member), ("u_lcq.u_sink", "lcmd")):
            fate = seen.get((prop, instance, signal))
            triples += 1
            label = f"{prop} @ {instance} : {signal}"
            if fate is None:
                check(False, f"{label} -- no such triple")
                continue
            check(fate["reached"] and fate["code"] is None,
                  f"{label} carries, no reason code")
            check(fate["result"] == "full" and fate["round_trip"],
                  f"{label} is a full transport that round trips")
    # p_two_members mentions two members at the two ends of the bundle -- and
    # below the concatenation those two are one signal, so three pairs, not
    # four.
    for instance, signal in (("u_lcq", "uop_vstart"), ("u_lcq", "evl"),
                             ("u_lcq.u_sink", "lcmd")):
        fate = seen.get(("p_two_members", instance, signal))
        triples += 1
        check(fate is not None and fate["reached"] and
              fate["code"] is None and fate["round_trip"],
              f"p_two_members @ {instance} : {signal} carries")
    # C: nothing else exists in this corpus. A triple that appears and is not
    # in the table is as much a finding as one that is missing.
    check(len(seen) == triples,
          f"the corpus produces exactly {triples} triples "
          f"(found {len(seen)})")

    out = tempfile.mkdtemp(prefix="veval_m1_cmd_")
    try:
        run("test/tools/concat_cmd_unit.sv", "concat_cmd_unit", outDir=out)
        child = slurp(os.path.join(out, "cmd_queue_spec.sv"))
        grandchild = slurp(os.path.join(out, "cmd_sink_spec.sv"))
        for text, times in CMD_PRINTED:
            check(child.count(text) == times,
                  f"the child's product prints {text} {times}x "
                  f"(found {child.count(text)})")
            deep = text.replace("lcmd", "cmd_i")
            check(grandchild.count(deep) == times,
                  f"the grandchild's prints {deep} {times}x "
                  f"(found {grandchild.count(deep)})")
        # NOT INTO A SENTENCE. Parent names do appear in the file, in the
        # provenance comments: `from:' has always named the boundary
        # property, and D5's `route:' names the (parent signal -> child port)
        # pairs the landing came down. What must never happen is a PROPERTY
        # naming one -- that would be a sentence about a signal the child
        # does not have, which is what the rebasing exists to prevent.
        sentences = "\n".join(line for line in child.splitlines()
                               if not line.lstrip().startswith("//"))
        for name in ("uop_vstart", "uop_index_max", "force_vta_agnostic"):
            check(name not in sentences,
                  f"no parent name `{name}' survives into a sentence of the "
                  f"child's spec")
    finally:
        shutil.rmtree(out, ignore_errors=True)


# ---------------------------------------------------------------------------
# B + C -- the refused corpus.
#
# Three shapes milestone 1 does not admit, each copied off a netlist and each
# named in test/tools/concat_refused_unit.sv's header. What must hold: the
# code stays MULTI-SIGNAL-AGGREGATE, and the witness now names the member
# that blocked it. `p_evl_in_bundle' is the discriminating one -- `evl' is a
# perfectly good whole member and the blocker is somebody else.
REFUSED = {
    ("p_inst_top", "u_slicemem", "inst"): None,
    ("p_evstart_mid", "u_slicemem", "evstart"): None,
    ("p_exp_low", "u_signext", "signed_exp_a"): None,
    ("p_evl_in_bundle", "u_signext", "evl"): "signed_exp_a",
    ("p_csr", "u_pad", "csr_vstart"): None,
}
INSTANCES = ("u_slicemem", "u_signext", "u_pad")


def negative():
    print("\n== B. test/tools/concat_refused_unit.sv -- and what stays refused")
    seen = census("test/tools/concat_refused_unit.sv", "concat_refused_unit")

    for (prop, instance, signal), blocker in REFUSED.items():
        fate = seen.get((prop, instance, signal))
        label = f"{prop} @ {instance} : {signal}"
        if fate is None:
            check(False, f"{label} -- no such triple")
            continue
        check(not fate["reached"] and
              fate["code"] == "MULTI-SIGNAL-AGGREGATE",
              f"{label} stays MULTI-SIGNAL-AGGREGATE")
        check(bool(fate["witness"]),
              f"{label} has a witness saying which member blocked it")
        if blocker:
            check(blocker in fate["witness"],
                  f"{label} names `{blocker}', the blocking member, and not "
                  f"merely the signal asked about")

    # C: the cross-instance triples. Each property mentions one signal, and
    # two of the three instances have nothing to do with it. reason_check
    # cannot distinguish these from a landing; here they are pinned by
    # `reached' rather than by the absent code.
    for prop, instance, signal in REFUSED:
        for other in INSTANCES:
            if other == instance:
                continue
            fate = seen.get((prop, other, signal))
            check(fate is not None and not fate["reached"] and
                  fate["code"] is None,
                  f"{prop} @ {other} : {signal} -- no relation, no code")
    check(len(seen) == len(REFUSED) * len(INSTANCES),
          f"the corpus produces exactly {len(REFUSED) * len(INSTANCES)} "
          f"triples (found {len(seen)})")

    out = tempfile.mkdtemp(prefix="veval_m1_refused_")
    try:
        _, summary = run("test/tools/concat_refused_unit.sv",
                         "concat_refused_unit", outDir=out)
        # PLAN-2d reworded this summary and split the file it counts; the
        # COUNTS are the same counts. `0 Tier-1' was `0 equivalent' and
        # `5 Tier-2 not carried' was `5 notice(s)'.
        check("0 Tier-1" in summary and "5 Tier-2 not carried" in summary,
              "five Tier-2 entries and not one certified entry")
        # Every notes file lives one level down, under `Tier2/' (ruling,
        # Leiqi, 2026-08-05); the Tier-1 root holds the `_spec.sv' files.
        product = slurp(os.path.join(out, "Tier2", "sink16_notes.md"))
        for line in product.splitlines():
            if "refused: MULTI-SIGNAL-AGGREGATE" not in line:
                continue
            check("[" in line,
                  "the Tier-2 entry carries its witness into the notes: " +
                  line.strip()[:100])
        check("p_evl_in_bundle: assume" not in product and
              "p_evl_in_bundle: assert" not in product,
              "and asserts and assumes nothing")
        check(not os.path.exists(os.path.join(out, "sink16_spec.sv")),
              "and there is no .sv for a module with nothing to state")
    finally:
        shutil.rmtree(out, ignore_errors=True)


# ---------------------------------------------------------------------------
# D -- byte stability of the paths milestone 1 does not touch.
#
#   computed_unit.sv   whole bindings and a computed one; no concatenation
#                      anywhere in it
#   register_shapes.sv slice bindings; no concatenation anywhere in it
#   partial_unit.sv    a slice binding AND `.exp_a({signed_exp_a[6],
#                      signed_exp_a})' -- ONE signal in two runs. This is the
#                      sharpest of the three: milestone 1 is about bindings
#                      that mention SEVERAL signals, and if it swallowed the
#                      single-signal multi-run route the sign extension would
#                      start printing a select for a bit that has two homes.
#
# test/tools/reason_unit.sv is deliberately NOT here. Its `u_agg' binding is a
# concatenation, so its refusal is expected to gain a witness in milestone 1;
# its stability is a matter for reason_check.py's codes, not for bytes.
GUARDS = [
    ("test/tools/computed_unit.sv", "computed_unit"),
    ("test/tools/register_shapes.sv", "register_shapes"),
    ("test/tools/partial_unit.sv", "partial_unit"),
]


def capture(design, top):
    """The four outputs, as one normalised text. Absolute paths are the only
    volatile part -- the tool prints where it wrote -- so they are replaced by
    a placeholder rather than left to make every baseline machine-specific."""
    out = tempfile.mkdtemp(prefix="veval_m1_guard_out_")
    log = tempfile.mkdtemp(prefix="veval_m1_guard_log_")
    try:
        text, summary = run(design, top, outDir=out, logDir=log)
        clean = lambda s: re.sub(re.escape(ROOT) + "/?", "<ROOT>/",
                                 s.replace(out, "<OUT>").replace(log, "<LOG>"))
        pieces = ["### text\n" + clean(text),
                  "### summary\n" + clean(summary),
                  "### json\n" + run(design, top, asJson=True)[0]]
        # The product is two directories now: `_spec.sv' at the root and
        # `Tier2/_notes.md' one level down (ruling, Leiqi, 2026-08-05). Each
        # file is captured under the path a reader would give it, so a file
        # that changed tier or moved shows up as a section that moved.
        for name in sorted(os.listdir(out)):
            path = os.path.join(out, name)
            if os.path.isdir(path):
                for note in sorted(os.listdir(path)):
                    pieces.append(f"### product {name}/{note}\n" +
                                  clean(slurp(os.path.join(path, note))))
                continue
            pieces.append(f"### product {name}\n" + clean(slurp(path)))
        pieces.append("### log transport.json\n" +
                      clean(slurp(os.path.join(log, "transport.json"))))
        return "\n".join(pieces)
    finally:
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(log, ignore_errors=True)


# WHAT PLAN-2d MOVED, AND WHAT IT MUST NOT HAVE.
#
# PLAN-2d rewrites the product by ruling: two files instead of one, Tier-1/
# Tier-2 instead of the four claim labels, a `proof:' line on every carried
# entry. So the product sections of these baselines cannot be compared byte
# for byte any more, and re-recording them against the implementation under
# review would turn the guard into a tautology -- the failure mode the README
# warns about.
#
# The guard is therefore split rather than weakened. The three outputs
# PLAN-2d does not touch stay byte-identical to the HEAD recording, which is
# still the HEAD recording. The product's own reconciliation moves to
# test/tools/product_check.py section C, which checks item by item that
# nothing in the old single file is missing from the new pair. And the
# SUMMARY's counts are checked here: the split moved entries between files,
# and it must have moved none between tiers.
UNTOUCHED = ("### text", "### json", "### log transport.json")

# Two of the three are JSON documents, and SPEC-broadcast D6 adds keys to
# them. The baseline stays what the HEAD binary of 2026-08-01 wrote -- the
# README's rule, and re-recording it against the implementation under review
# would turn this guard into a tautology -- so the comparison folds D6's two
# ALLOWED differences instead, using the same normalizer A5 uses on the
# frozen ledgers. Anything else still fails byte for byte.
JSON_SECTIONS = ("### json", "### log transport.json")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from n5_ledger_diff import fold_d6, D6_ADDED_KEYS  # noqa: E402

# `-- N equivalent, M design-stated, P partial, Q notice(s)' (HEAD) against
# `-- N Tier-1, M design constant(s), P Tier-2 not whole, Q Tier-2 not
# carried' (now). The same four numbers in the same order.
HEAD_COUNTS = re.compile(r"-- (\d+) equivalent, (\d+) design-stated, "
                         r"(\d+) partial, (\d+) notice")
NOW_COUNTS = re.compile(r"-- (\d+) Tier-1, (\d+) design constant\(s\), "
                        r"(\d+) Tier-2 not whole, (\d+) Tier-2 not carried")


def sections(text):
    """`### <name>' blocks into {name: body}."""
    out = {}
    name = None
    for line in text.splitlines(keepends=True):
        if line.startswith("### "):
            name = line.rstrip("\n")
            out[name] = ""
        elif name is not None:
            out[name] += line
    return out


def stability(record=False):
    print("\n== D. the paths PLAN-2c and PLAN-2d do not touch, byte for byte")
    for design, top in GUARDS:
        path = os.path.join(BASELINE, top + ".head.txt")
        now = capture(design, top)
        if record:
            os.makedirs(BASELINE, exist_ok=True)
            open(path, "w").write(now)
            print(f"  recorded {path}")
            continue
        if not os.path.exists(path):
            check(False, f"{top}: no baseline at {path}")
            continue
        was = slurp(path)
        before, after = sections(was), sections(now)
        for name in UNTOUCHED:
            was_text, now_text = before.get(name), after.get(name)
            if was_text == now_text:
                check(True, f"{top}: {name[4:]} is byte-identical to HEAD")
                continue
            # Not byte-identical. The one difference this guard admits is
            # D6's, and it admits it only after proving that is ALL it is:
            # both sides are parsed, D6's added keys dropped and `partial'
            # mapped back, and the documents must then be equal.
            if name in JSON_SECTIONS:
                try:
                    folded = (fold_d6(json.loads(was_text)) ==
                              fold_d6(json.loads(now_text)))
                except (TypeError, ValueError):
                    folded = False
                if folded:
                    check(True,
                          f"{top}: {name[4:]} equals HEAD once D6's added "
                          f"keys ({', '.join(D6_ADDED_KEYS)}) are dropped and "
                          f"`partial' is mapped back to `blocked'")
                    continue
            check(False, f"{top}: {name[4:]} is byte-identical to HEAD")
            if True:
                import difflib
                diff = list(difflib.unified_diff(
                    (before.get(name) or "").splitlines(),
                    (after.get(name) or "").splitlines(),
                    "HEAD", "now", lineterm=""))
                print("\n".join("    " + line for line in diff[:40]))
        headCounts = HEAD_COUNTS.search(before.get("### summary", ""))
        nowCounts = NOW_COUNTS.search(after.get("### summary", ""))
        check(headCounts is not None and nowCounts is not None and
              headCounts.groups() == nowCounts.groups(),
              f"{top}: the split reworded the summary and changed none of "
              f"its four counts "
              f"({headCounts.groups() if headCounts else None} -> "
              f"{nowCounts.groups() if nowCounts else None})")


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit(f"{VEVAL} not found; cmake --build build first")
    record = "--record-baseline" in sys.argv
    positive()
    negative()
    stability(record)
    print(f"\n{passes} of {passes + len(failures)} checks as expected")
    for what in failures:
        print(f"  FAILED: {what}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
