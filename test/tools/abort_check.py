#!/usr/bin/env python3
"""Known answers for the `disable iff' ABORT WINDOW.

THE DEFECT.  `disable iff (C) BODY' aborts an evaluation attempt if C holds at
ANY cycle the attempt occupies (1800-2017 16.12.1).  The vendored normaliser
rewrites the node to `C or BODY'
(third_party/hw-cbmc/src/temporal-logic/normalize_property.cpp:112-146) and
the implicit `always' is wrapped round the result afterwards, so what was
compiled read C at the attempt's FIRST cycle and at no other.  veval built its
monitors from that rewritten form and the sby exporter inherited it visibly --
`veval_dN <= (!rstn) || !antecedent', the guard latched at one sample.

The rewrite's obligations strictly contain the SVA sentence's, so the rewrite
is STRONGER.  That settles both kinds of entry, and settles them oppositely:

    on an ASSERT   proofs carry, REFUTATIONS may be false
    on an ASSUME   refutations carry, PROOFS may rest on an environment the
                   specification does not actually forbid

ONE CORRECTION FIXES BOTH, because it weakens the property by the same
disjunct whichever side it is on.  The abort is taken back off the vendored
fold (`original_expr' still carries the node) and re-applied at the automaton
(src/automaton/BuechiMonitor.cpp): `errorSignal &&= !C', and the transition
relation becomes `C ? (the next state is an initial state) : trans' -- so a
cycle at which C holds does not merely excuse the check, it KILLS the attempt
in flight.  That is exact for a safety body, which is the only kind this tool
decides (the liveness fail-closed refusal, c5a35dd, is what makes that true).

WHAT THIS CHECKS, on test/tools/abort_window_unit.sv (the assert side) and
test/tools/abort_assume_unit.sv (the assume side):

  A  THE ABORT IS AT THE AUTOMATON, NOT IN THE BODY.  `veval automaton' shows
     `&& !C' on the error line and the conditional restart on the transition
     relation, and shows the BODY's own transitions no longer mentioning C at
     all -- which is the difference between a guard that is read every cycle
     and a disjunct that is read once.  A property with no abort is untouched.

  B  THE VERDICTS MOVE, AND ONLY WHERE THEY SHOULD.  Two assert landings go
     refuted -> proved (a two-cycle window and a four-cycle one); one assume
     landing takes a false `proved' to a real `refuted'; and the three W=0
     shapes the fold was EXACT for -- `|->' with a boolean consequent, a bare
     boolean, a `$past' reference -- keep their verdicts and their failing
     cycles to the letter.

  C  THE PRODUCT PRINTS WHAT WAS WRITTEN.  Every guarded entry reads
     `disable iff (rst) (...)', no entry prints the fold, and every product
     still parses under the vendored ebmc.

  D  THE SBY EXPORTER MIRRORS IT.  scripts/sby_engine.py encodes the abort at
     every cycle of the window -- C bare for the current cycle plus one
     delayed copy per cycle of depth -- instead of latching one sample; at
     depth 0 it emits byte-for-byte what the fold used to emit.  Shapes whose
     window it cannot count are REFUSED, never approximated.

WHAT IS NOT CHECKED HERE, and why.  The C++ side also REFUSES a `disable iff'
that is not at the head of the property (AbortShape::Refused).  That branch
cannot be reached from SVA source: the vendored grammar rejects
`always (disable iff (rst) a)' with `syntax error, unexpected disable', so
there is no corpus that produces it.  It is kept as a fail-closed floor for
any future path into the same code -- `default disable iff (rst)' builds the
identical node one level up (verilog_synthesis.cpp:3763) and is handled by the
same split -- and the sby exporter's half of the same refusal IS reachable and
is pinned in scripts/sby_engine.py's SELF_TEST_REFUSALS, checked in section D.

USAGE
-----
    python3 test/tools/abort_check.py
    VEVAL=/path/to/veval python3 test/tools/abort_check.py

Needs Spot's ltl2tgba (as every monitor does) and the vendored ebmc; stops
rather than skips when either is missing, because a suite that silently
skipped a section would report success for a fix nobody exercised.  It does
NOT need the OSS CAD Suite: section D calls the translator directly, and the
solver half of the sby path is test/tools/sby_check.py's business.
"""

import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
EBMC = os.path.join(ROOT, "third_party/hw-cbmc/src/ebmc/ebmc")
ASSERT_CORPUS = os.path.join(ROOT, "test", "tools", "abort_window_unit.sv")
ASSUME_CORPUS = os.path.join(ROOT, "test", "tools", "abort_assume_unit.sv")

# Every landing this file speaks about is the one module strictly inside the
# design under study, which is the only kind of obligation this tool takes on.
LEAF = "u_pe"

failures = 0
checks = 0


def check(ok, what):
    global failures, checks
    checks += 1
    print(("ok   " if ok else "FAIL ") + what)
    if not ok:
        failures += 1


def run(args, timeout=1800):
    if sys.platform == "darwin" and "--prove" in args:
        args = [*args, "--prove-memory", "0"]
    done = subprocess.run([VEVAL] + args, capture_output=True, text=True,
                          timeout=timeout)
    if done.returncode != 0:
        print(done.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"veval exited {done.returncode} on {' '.join(args)}")
    return done


def automaton(corpus, top):
    """{property: {'kind':…, 'error':…, 'trans':…}} from `veval automaton'."""
    text = run(["automaton", corpus, "--top", top]).stdout
    out, current = {}, None
    for line in text.splitlines():
        head = re.match(r"^(\S+):\s", line)
        if head:
            current = head.group(1).split(".")[-1]
            out[current] = {}
            continue
        field = re.match(r"^  (kind|error|trans|init)\s+(.*)$", line)
        if field and current:
            out[current][field.group(1)] = field.group(2)
    return out


def prove(corpus, top, work):
    """{label: verdict row} for the landings at the leaf."""
    outdir, logdir = os.path.join(work, "out"), os.path.join(work, "log")
    run(["transport", corpus, "--top", top, "--out", outdir, "--log", logdir,
         "--prove"])
    rows = {}
    with open(os.path.join(logdir, "verdicts.json")) as handle:
        for row in json.load(handle)["verdicts"]:
            if row["instance"].split(".")[-1] == LEAF:
                rows[row["property"].split(".")[-1]] = row
    return rows, outdir


def cycle_of(row):
    m = re.search(r"counterexample at cycle (\d+)", row.get("detail", ""))
    return int(m.group(1)) if m else None


# ---------------------------------------------------------------------------


def section_a():
    print("== A. the abort is applied at the automaton, not folded into the body")

    guarded = automaton(ASSERT_CORPUS, "abort_window_unit")
    plain = automaton(ASSUME_CORPUS, "abort_assume_unit")

    # Every property of both corpora converts: the split must not cost a
    # monitor.
    check(len(guarded) == 7 and len(plain) == 2,
          "both corpora convert whole -- 7 monitors and 2, none unsupported")

    acc = guarded["p_stream_sets_acc"]
    check(acc["error"].endswith("∧ ¬abort_window_unit.rst"),
          "the error line carries `&& !C': an attempt may not FAIL on a cycle "
          "at which the abort condition holds")
    check(acc["trans"].startswith(
              '(abort_window_unit.rst ? next_symbol identifier='
              '"buechi::state" = 1 : '),
          "and the transition relation RESTARTS the automaton at such a cycle "
          "-- the attempt is killed, not merely excused")

    # The sharpest statement of what changed: the body's own transitions no
    # longer mention the guard anywhere. Before the fix `rst' appeared as a
    # disjunct INSIDE every edge label, which is exactly the once-only reading.
    body = acc["trans"].split(" : ", 1)[1]
    check("rst" not in body,
          "the body's own edges no longer mention the guard at all -- it is "
          "read once per cycle by the restart, not once per attempt by a "
          "disjunct")

    for label in ("p_stream_sets_within_three", "p_stream_sets_now",
                  "p_never_set_while_clearing", "p_stream_sets_from_past",
                  "p_acc_low_until_stream"):
        row = guarded[label]
        check(row["error"].endswith("∧ ¬abort_window_unit.rst") and
              row["trans"].startswith("(abort_window_unit.rst ? "),
              "%s carries the same two lines -- the treatment is by shape, "
              "not by family" % label)

    check("∧ ¬abort_window_unit.clear_accumulator" not in
          guarded["a_no_clear"]["error"] and
          "? next_symbol" not in guarded["a_no_clear"]["trans"],
          "a property with no `disable iff' is untouched: no mask, no restart")
    check("? next_symbol" not in plain["p_no_dropped_offer"]["trans"],
          "and so is the unguarded assertion of the assume-side corpus")

    # THE LIVENESS CLASSIFIER MUST NOT MOVE. The restart is applied to the
    # transition relation, which is what `is_safety_only' does NOT look at --
    # it reads the acceptance structure of the automaton Spot built. A weak
    # `until' under an abort has to stay SAFETY, or the fail-closed refusal
    # (c5a35dd) would start swallowing the PLENA `rc_*' rows.
    check(guarded["p_acc_low_until_stream"]["kind"] == "safety",
          "the weak-until shape under an abort is still classified SAFETY -- "
          "the abort does not disturb the liveness fail-closed criterion")
    check(all(row["kind"] == "safety" for row in guarded.values()),
          "and so is every other entry of the corpus")


def section_b(work):
    print("\n== B. the verdicts: two move on the assert side, one on the assume "
          "side, three do not move at all")

    rows, _ = prove(ASSERT_CORPUS, "abort_window_unit",
                    os.path.join(work, "assert"))

    # THE DEFECT, REPRODUCED AND REMOVED. Before the fix this landing came
    # back `refuted' with a counterexample at cycle 1 whose whole content is a
    # reset at the consequent cycle -- `acc = 1' (the accumulator did load)
    # and `acc_out = 0' (the output is held quiet by the reset the property
    # said to ignore). The window is [0,1], the reset is at 1, and 1 is inside
    # it.
    check(rows["p_stream_sets_acc"]["status"] == "proved",
          "p_stream_sets_acc (`|=>', a two-cycle window): PROVED. Before the "
          "fix: refuted at cycle 1, on a reset strictly inside the window")

    # The same statement over PLENA's widest family shape. Before the fix:
    # refuted at cycle 5.
    check(rows["p_stream_sets_within_three"]["status"] == "proved",
          "p_stream_sets_within_three (`|-> ##[1:3]', a four-cycle window): "
          "PROVED. Before the fix: refuted -- three of the four cycles were "
          "unguarded")

    # THE IMMUNITY REGRESSION. The fold is EXACT at W=0 -- "C at the first
    # cycle" and "C at any cycle" are the same predicate when the attempt is
    # one cycle long -- so these three must not move, verdict or cycle. The
    # failing cycle is pinned as well as the verdict: a correction that
    # over-disabled would most likely show up as a refutation surviving with a
    # different witness rather than disappearing.
    check(rows["p_stream_sets_now"]["status"] == "refuted" and
          cycle_of(rows["p_stream_sets_now"]) == 0,
          "p_stream_sets_now (`|->', boolean consequent, W=0): refuted at "
          "cycle 0, exactly as before -- the fold was exact here")
    check(rows["p_never_set_while_clearing"]["status"] == "proved",
          "p_never_set_while_clearing (bare boolean, W=0): proved, exactly as "
          "before")
    check(rows["p_stream_sets_from_past"]["status"] == "refuted" and
          cycle_of(rows["p_stream_sets_from_past"]) == 1,
          "p_stream_sets_from_past (`$past', W=0): refuted at cycle 1, "
          "exactly as before -- `$past' samples history, it does not widen "
          "the attempt, and the reset its witness turns on is at cycle 0, "
          "BEFORE the attempt and so outside any abort")
    check(rows["p_acc_low_until_stream"]["status"] == "proved",
          "p_acc_low_until_stream (weak `until' under an abort): proved, "
          "exactly as before")
    check(rows["a_no_clear"]["status"] == "assume-only",
          "and the unguarded assumption is still `assume-only' -- discharged "
          "where it is asserted")

    # THE ASSUME SIDE: the same defect, costing a proof instead of a
    # refutation. The over-strong assumption forbade the host from dropping an
    # untaken offer even on the cycle reset arrives, which is behaviour the
    # specification allows; the tool proved the consumer never sees a dropped
    # offer, and that proof was false.
    arows, _ = prove(ASSUME_CORPUS, "abort_assume_unit",
                     os.path.join(work, "assume"))
    check(arows["p_no_dropped_offer"]["status"] == "refuted" and
          cycle_of(arows["p_no_dropped_offer"]) == 1,
          "p_no_dropped_offer: REFUTED at cycle 1. Before the fix: `proved' "
          "-- a false proof, standing on an environment the specification "
          "does not forbid")
    check(arows["p_no_dropped_offer"].get("premise_tier") == "unconditional",
          "and it is a refutation on an UNCONDITIONAL premise set, so the "
          "answer is not itself resting on an undecided promise")
    check(arows["a_offer_persists"]["status"] == "assume-only",
          "the guarded assumption itself lands `assume-only', as every "
          "assumption does")


def section_c(work):
    print("\n== C. the product prints the abort the author wrote")

    _, outdir = prove(ASSERT_CORPUS, "abort_window_unit",
                      os.path.join(work, "print"))
    leaf = os.path.join(outdir, "abort_pe_spec.sv")
    text = open(leaf).read()

    entries = dict(re.findall(
        r"^  (\w+): (?:assert|assume) property \(@\(posedge clk\)\s*\n\s*(.*?)\);$",
        text, re.M | re.S))
    check(len(entries) == 7, "the leaf product carries all 7 entries")

    guarded = [label for label in entries if label != "a_no_clear"]
    check(all(entries[label].startswith("disable iff (rst) (")
              for label in guarded),
          "every guarded entry prints `disable iff (rst) (...)' -- the abort "
          "at the head of the property, where SVA puts it")
    check(not any(re.search(r"always \(\((?:!?rst)\) or ", entries[label])
                  for label in entries),
          "and NO entry prints the vendored fold `always ((rst) or ...)', "
          "which is the sentence this fix stopped asking")
    check("disable" not in entries["a_no_clear"],
          "an entry with no abort prints none")

    # A Tier-1 product is a compilable obligation, and this is the acceptance
    # criterion: hand the file to the prover its own header names.
    for name in sorted(os.listdir(outdir)):
        if not name.endswith(".sv"):
            continue
        done = subprocess.run([EBMC, os.path.join(outdir, name),
                               "--show-modules"],
                              capture_output=True, text=True)
        check(done.returncode == 0,
              "%s parses under the vendored ebmc" % name)


def section_d(work):
    print("\n== D. the sby exporter ORs the abort across the window, or refuses")

    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import sby_engine
    from pathlib import Path

    _, outdir = prove(ASSERT_CORPUS, "abort_window_unit",
                      os.path.join(work, "sby"))
    _, aoutdir = prove(ASSUME_CORPUS, "abort_assume_unit",
                       os.path.join(work, "sbyassume"))

    def encoded(product_path):
        product = sby_engine.parse_product(Path(product_path))
        out = {}
        for block in product["blocks"]:
            encoder = sby_engine.Encoder(product["ports"])
            try:
                out[block["label"]] = (encoder.encode(block["body"]),
                                       list(encoder.decls))
            except sby_engine.Unsupported as error:
                out[block["label"]] = (None, str(error))
        return out

    leaf = encoded(os.path.join(outdir, "abort_pe_spec.sv"))
    aleaf = encoded(os.path.join(aoutdir, "abort_req_pe_spec.sv"))

    # DEPTH 1 -- the fix, visible in the emitted Verilog. Three abort terms
    # for a two-cycle window would be wrong and one would be the old defect;
    # it is two, one per cycle: `rst' bare for the consequent cycle and
    # `veval_d2' (a register of `rst') for the antecedent cycle.
    code, decls = leaf["p_stream_sets_acc"]
    check(code is not None and code["delay"] == 1 and
          code["expr"] == "(rst) || (veval_d2) || ((veval_d1) || ((acc_out)))",
          "p_stream_sets_acc: `(rst) || (veval_d2) || ((veval_d1) || "
          "((acc_out)))' -- the abort read at BOTH cycles of the window")
    check("  always @(posedge clk) veval_d2 <= (rst);" in decls,
          "and veval_d2 is a one-deep register of the abort condition itself, "
          "not of the antecedent")
    check("  always @(posedge clk) veval_d1 <= ((!(system_top_valid && "
          "system_left_valid && elem)));" in decls,
          "while veval_d1 still holds the antecedent alone -- before the fix "
          "the guard was latched INSIDE this register, which is why a reset "
          "at the consequent cycle could not excuse the check")

    # DEPTH 0 -- byte-for-byte what the fold used to emit. The abort is the
    # first disjunct, exactly where `always ((rst) or BODY)' put it.
    code, _ = leaf["p_stream_sets_now"]
    check(code is not None and code["delay"] == 0 and
          code["expr"] == "(rst) || ((!(system_top_valid && "
                          "system_left_valid)) || (acc_out))",
          "p_stream_sets_now (W=0): one abort term and no register -- "
          "character-for-character the wrapper the fold produced")
    code, _ = leaf["p_never_set_while_clearing"]
    check(code is not None and code["delay"] == 0 and
          code["expr"] == "(rst) || (!(acc_out && clear_accumulator))",
          "p_never_set_while_clearing (W=0, bare boolean): likewise")

    # THE ASSUME SIDE, where the same wrapper text is what weakens the
    # environment rather than the obligation.
    code, decls = aleaf["a_offer_persists"]
    check(code is not None and
          code["expr"] == "(rst) || (veval_d2) || ((veval_d1) || ((req)))",
          "a_offer_persists exports with both abort terms too -- one change, "
          "both directions")
    code, _ = aleaf["p_no_dropped_offer"]
    check(code is not None and code["expr"] == "(veval_d1) || ((!dropped))",
          "and the unguarded assertion beside it exports with none")

    # REFUSED, NOT APPROXIMATED. The two shapes whose window this translator
    # cannot count stop the cell rather than being exported with a guard read
    # at one sample. `##' is why PLENA's 88-label widest family was
    # translator-refused in the frozen run, and it stays refused.
    code, reason = leaf["p_stream_sets_within_three"]
    check(code is None and "##" in reason,
          "the `##[1:3]' window is REFUSED by the translator, as it was "
          "before -- an abort it cannot place is not exported at all")
    code, reason = leaf["p_acc_low_until_stream"]
    check(code is None and "until" in reason,
          "and so is the unbounded `until' window")

    # The head position is the only one implemented; anywhere else the abort
    # stops the cell. This is the reachable half of the same fail-closed rule
    # the C++ split states.
    for body in ("@(posedge clk) always (disable iff (rst) a)",
                 "@(posedge clk) always ((disable iff (rst) a) or b)"):
        try:
            sby_engine.Encoder({"rst": 1, "a": 1, "b": 1}).encode(body)
            check(False, "%r must be refused" % body)
        except sby_engine.Unsupported:
            check(True, "a `disable iff' anywhere but the head of the "
                        "property refuses the cell: %r" % body)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit(f"no veval at {VEVAL}; build first or set $VEVAL")
    if not os.path.exists(EBMC):
        raise SystemExit(
            f"no vendored ebmc at {EBMC}; section C hands every product to it, "
            "and skipping that would report success for a file nobody parsed")
    if subprocess.run(["sh", "-c", "ltl2tgba --version >/dev/null 2>&1"]
                      ).returncode != 0:
        raise SystemExit("ltl2tgba (Spot) is not on PATH; every section here "
                         "needs a monitor, so nothing can be checked without "
                         "it")

    with tempfile.TemporaryDirectory(prefix="veval_abort_") as work:
        section_a()
        section_b(work)
        section_c(work)
        section_d(work)

    print("\n%d of %d checks as expected" % (checks - failures, checks))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
