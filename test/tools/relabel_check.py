#!/usr/bin/env python3
"""Known answers for THE RELABELLED-GUARANTEE HAZARD and the two fixes for it.

THE HAZARD, measured on coral 2026-08-10 (Papers reports/case_decode_ladder.md
section 4).  An `assume' whose body is a character-for-character copy of a
guarantee, written under a DIFFERENT LABEL, was not recognised as the same
obligation at all.  Discharge paired an assumed copy with its asserted copies by
property NAME (src/transport/Discharge.cpp), and the content hash beside it
guards only verdict staleness, so the copy paired with nothing, was classified
`host-promise' -- "no module inside owes it" -- and a host promise is disclosed
trust that never degrades a premise tier.  Injecting a guarantee that is REFUTED
at its driver, relabelled, therefore turned `rvvcore_decode_map_vcpop_mvv' from
`refuted at cycle 0' into `proved, premise tier unconditional' at all three
decode landings: a genuine finding erased and reprinted as an unconditional
proof, disclosed nowhere a table looks.

TWO CORPORA, ONE LINE APART.

  CONTROL   test/tools/discharge_unit.sv, the corpus the discharge report was
            written against.  `p_gnt_holds' is REFUTED at `u_drv'.

  TREATMENT test/tools/relabel_unit.sv, which is the control plus

                a_gnt_holds_copy: assume property (@(posedge clk) req |=> gnt_o);

            -- `p_gnt_holds' word for word, relabelled, keyword flipped.

Each corpus states its own hand-computed answers in its header, and this suite
is the outside view of both.

WHAT IS BEING PINNED, AND WHAT IS DELIBERATELY NOT.

  Section A  the control still finds what it always found, and the FIX-B tier
             now shows on it too: `u_drv' is handed `a_gnt_quiet', a sentence
             about a net `u_drv' drives, so neither of its verdicts is
             unconditional any more.  This is a CHANGE to a shipped answer and
             it is written down here rather than absorbed.

  Section B  the injection still erases the refutation -- the tool takes the
             specification as its author wrote it (ruling, Leiqi, 2026-08-06)
             and nothing here overrides that.  What must never happen again is
             the SILENCE.

  Section C  FIX A: the relabelled copy is paired by its sentence, so it is no
             longer `host-promise'.  And the honest half: pairing alone does
             NOT restore the refutation, because the copy is granted at the
             driver too and the asserted copy there is `proved' by the time the
             pairing looks.

  Section D  FIX B: no verdict at an instance that was handed a premise over a
             net it drives is `unconditional'.  Both of `u_drv's read
             `conditional-granted'.

  Section E  the negative case, which is the whole reason fix B is a
             per-LANDING test: the same copy at `u_rcv', which RECEIVES
             `gnt_o', is not flagged.  That is ordinary assume-guarantee -- the
             shape of tiny-tpu's genuine producer/consumer discharges -- and a
             rule keyed on `internally_driven' being non-empty would have
             swallowed it.

  Section F  the fail-closed invariants, stated as invariants rather than as
             values: nothing may be `unconditional' at an instance holding a
             granted premise, in either corpus, ever.

USAGE
-----
    python3 test/tools/relabel_check.py
    VEVAL=/path/to/veval python3 test/tools/relabel_check.py

Needs build/veval (or $VEVAL) and Spot's ltl2tgba, as every monitor does.  A
missing one stops the suite rather than shrinking it.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
# The known answers below predate the single-path placement rule (2026-10-21)
# and exercise the transport rewriting, products and discharge with every
# landing placed, so veval runs here with --placement split.

CONTROL = os.path.join(ROOT, "test", "tools", "discharge_unit.sv")
TREATMENT = os.path.join(ROOT, "test", "tools", "relabel_unit.sv")

passes = 0
failures = []


def check(ok, what):
    global passes
    if ok:
        passes += 1
        print("  ok   " + what)
    else:
        failures.append(what)
        print("  FAIL " + what)


def run(spec, top, work):
    out, log = os.path.join(work, "out"), os.path.join(work, "log")
    memory = ["--prove-memory", "0"] if sys.platform == "darwin" else []
    done = subprocess.run(
        [VEVAL, "transport", "--placement", "split", spec, "--top", top, "--prove", "--out", out,
         "--log", log, *memory],
        capture_output=True, text=True, timeout=1800, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d on %s:\n%s"
                         % (done.returncode, spec, done.stderr[-4000:]))
    with open(os.path.join(log, "discharge.json")) as handle:
        report = json.load(handle)
    with open(os.path.join(log, "verdicts.json")) as handle:
        rows = {(row["instance"], row["property"]): row
                for row in json.load(handle)["verdicts"]}
    return Run(top, out, done.stderr, report, rows)


class Run:
    def __init__(self, top, out, stderr, report, rows):
        self.top = top
        self.out = out
        self.stderr = stderr
        self.report = report
        self.rows = rows
        self.dut = top + ".u_dut"
        self.drv = self.dut + ".u_drv"
        self.rcv = self.dut + ".u_rcv"
        self.snk = self.dut + ".u_snk"
        self.tier = {(t["instance"], t["property"]): t["tier"]
                     for t in report["premise_tiers"]}
        self.record = {(r["instance"], r["property"]): r
                       for r in report["discharge"]}

    def p(self, label):
        return self.top + "." + label

    def verdict(self, instance, label):
        return self.rows[(instance, self.p(label))]["status"]

    def tierOf(self, instance, label):
        return self.tier.get((instance, self.p(label)))

    def rec(self, instance, label):
        return self.record[(instance, self.p(label))]


# ---------------------------------------------------------------------------
# A. the control, and the tier fix B puts on it
# ---------------------------------------------------------------------------


def control(run):
    print("\n== A. the control: the finding is there, and its proof is no "
          "longer called unconditional")

    check(run.verdict(run.drv, "p_gnt_holds") == "refuted",
          "p_gnt_holds @ u_drv is REFUTED -- `req' may drop before the next "
          "edge, which is the finding this corpus exists to state")
    check(run.rec(run.rcv, "p_gnt_holds")["classification"] == "refuted",
          "and the consumer standing on it is told so: the record at u_rcv is "
          "classified refuted")
    check(run.tierOf(run.rcv, "p_done_needs_gnt") == "conditional-refuted",
          "so u_rcv's own proof is conditional-refuted, unchanged by either "
          "fix")

    # THE CHANGE, WRITTEN DOWN. `a_gnt_quiet' is an authored assume over
    # `gnt_o', which `u_drv' drives -- the same shape as the hazard, benign
    # here only because the sentence happens to be true, which the tool cannot
    # know. Both of u_drv's verdicts were `unconditional' before fix B.
    check(run.tierOf(run.drv, "p_gnt_holds") == "conditional-granted" and
          run.tierOf(run.drv, "p_gnt_needs_req") == "conditional-granted",
          "both verdicts at u_drv are conditional-granted, NOT unconditional: "
          "u_drv was handed `a_gnt_quiet', a sentence about a net it drives "
          "-- %s / %s" % (run.tierOf(run.drv, "p_gnt_holds"),
                          run.tierOf(run.drv, "p_gnt_needs_req")))
    check(run.tierOf(run.snk, "p_hold_needs_tick") == "conditional-undecided",
          "and u_snk, which was handed no such thing, keeps the tier it had")

    # THE FOUR CLASSIFICATIONS ARE UNTOUCHED, which is fix A's whole ledger
    # story on a corpus with no duplicated sentence: content-keying reduces to
    # name-keying when every sentence is written once.
    summary = run.report["summary"]
    check((summary["proved"], summary["refuted"], summary["undecided"],
           summary["host_promise"]) == (1, 1, 1, 7),
          "the four classifications are the corpus's hand-computed ones, "
          "unmoved by content-keying: %s" % summary)
    check(summary["granted_over_driven"] == 2 and summary["driven_elsewhere"] == 3,
          "two of the ten landings are granted AT a driver of what they name "
          "(a_gnt_quiet @ u_dut and @ u_drv), of the three whose property "
          "something inside drives: %s" % summary)


# ---------------------------------------------------------------------------
# B. the injection still erases the verdict -- and that is the author's doing
# ---------------------------------------------------------------------------


def erased(run):
    print("\n== B. the hazard reproduced: one relabelled line erases a "
          "refutation")

    check(run.verdict(run.drv, "p_gnt_holds") == "proved",
          "p_gnt_holds @ u_drv is now PROVED where the control refutes it -- "
          "the engine was handed the sentence it was asked to establish")
    check(run.rec(run.rcv, "p_gnt_holds")["classification"] == "proved",
          "and the record at u_rcv follows it: the refutation is gone from "
          "the discharge report too")

    # NOT A BUG BY ITSELF, and the suite says so where it measures it: the tool
    # takes the specification as written. The bug was that no column said the
    # proof stood on a gift.
    check(len(run.report["discharge"]) == 13,
          "the copy is three more assumed landings -- everywhere p_gnt_holds "
          "lands, because a copy of a sentence names the same signals (%d)"
          % len(run.report["discharge"]))


# ---------------------------------------------------------------------------
# C. fix A -- pairing by the sentence, and what it cannot do
# ---------------------------------------------------------------------------


def paired(run):
    print("\n== C. FIX A: the relabelled copy is the same obligation")

    for where in (run.dut, run.drv, run.rcv):
        record = run.rec(where, "a_gnt_holds_copy")
        check(record["classification"] != "host-promise",
              "a_gnt_holds_copy @ %s is NOT `host-promise' -- the sentence is "
              "asserted inside this design, so `no module inside owes it' "
              "would be false (%s)"
              % (where.split(".", 1)[-1], record["classification"]))
        check([site["instance"] for site in record["discharge"]] ==
              [site["instance"] for site in
               run.rec(run.rcv, "p_gnt_holds")["discharge"]],
              "and it pairs with exactly p_gnt_holds's asserted copies, "
              "although no label anywhere connects the two")

    # THE HONEST HALF. Content-keying restores the PAIRING; it cannot restore
    # the verdict that the injection destroyed, and this check is here to stop
    # anybody claiming it does.
    check(run.rec(run.drv, "a_gnt_holds_copy")["classification"] == "proved",
          "the pairing finds `proved', not `refuted': the copy is granted at "
          "the driver too, so the asserted copy there had already been proved "
          "against it. FIX A ALONE LEAVES THE TIER UNCONDITIONAL -- this is "
          "the measurement, not a wish")


# ---------------------------------------------------------------------------
# D. fix B -- no verdict at a driver of its own premise is unconditional
# ---------------------------------------------------------------------------


def granted(run):
    print("\n== D. FIX B: the proof that stands on the gift says so")

    check(run.rec(run.drv, "a_gnt_holds_copy")["granted_over_driven"] is True,
          "a_gnt_holds_copy @ u_drv is flagged `granted_over_driven': u_drv "
          "drives `gnt_o' and was handed a sentence about it")
    check(run.rec(run.dut, "a_gnt_holds_copy")["granted_over_driven"] is True,
          "so is its landing on the whole-design instance, which drives it too")

    check(run.tierOf(run.drv, "p_gnt_holds") == "conditional-granted",
          "and the erased finding's replacement proof is `conditional-granted' "
          "-- the word a table prints, where before it printed `unconditional' "
          "(%s)" % run.tierOf(run.drv, "p_gnt_holds"))
    check(run.tierOf(run.drv, "p_gnt_needs_req") == "conditional-granted",
          "every other verdict at that instance too: the gift is in force for "
          "the whole attempt, not for one property")

    summary = run.report["summary"]
    check(summary["conditional_granted"] == 2 and summary["unconditional"] == 1,
          "two of the four decided verdicts carry the new tier: %s" % summary)
    check(summary["granted_over_driven"] == 4,
          "four landings are granted at a driver of what they name -- the "
          "copy's two and a_gnt_quiet's two (%d)"
          % summary["granted_over_driven"])

    # AND ON THE PRODUCT'S OWN LINE, because discharge.json is not what a
    # reader of a generated specification opens.
    body = open(os.path.join(run.out, "r_drv_spec.sv")).read()
    body = " ".join(line.strip().lstrip("/") .strip()
                    for line in body.splitlines())
    check("granted at a driver of what it names" in body,
          "and r_drv_spec.sv says it on the entry's own `proof:' line, not "
          "only in the log")

    # THE RESIDUAL, PINNED SO A LATER TRANSITIVE FIX HAS SOMETHING TO DIFF
    # AGAINST. Fix B is one hop: u_rcv was handed no gift, so its verdict is
    # unconditional even though the premise it stands on is `proved' only
    # because of what happened at u_drv.
    check(run.tierOf(run.rcv, "p_done_needs_gnt") == "unconditional",
          "KNOWN RESIDUAL: u_rcv's own verdict is still unconditional -- fix "
          "B disqualifies the instance that was handed the premise, not the "
          "instances downstream of it. Transitive tiers are a separate ruling")


# ---------------------------------------------------------------------------
# E. the negative case: ordinary assume-guarantee is untouched
# ---------------------------------------------------------------------------


def composition(run):
    print("\n== E. the fix does not fire on genuine composition")

    consumer = run.rec(run.rcv, "a_gnt_holds_copy")
    check(consumer["granted_over_driven"] is False,
          "the SAME copy at u_rcv is not flagged: u_rcv receives `gnt_o' "
          "through an input, so the assumption tells it something it cannot "
          "determine itself -- which is assume-guarantee working")
    check(consumer["internally_driven"] != [],
          "and its `internally_driven' list is NOT empty, which is exactly "
          "why the flag had to be a per-landing test: a rule keyed on that "
          "list would have flagged this landing too -- %s"
          % [x.split(".", 1)[-1] for x in consumer["internally_driven"]])
    check(run.rec(run.rcv, "a_gnt_quiet")["granted_over_driven"] is False,
          "same for a_gnt_quiet at u_rcv, for the same reason")
    check(run.rec(run.drv, "a_no_reset")["granted_over_driven"] is False,
          "and a_no_reset is flagged nowhere: `rst' is a chip input at every "
          "landing, so no instance inside drives it")


# ---------------------------------------------------------------------------
# F. the invariants
# ---------------------------------------------------------------------------


def invariants(runs):
    print("\n== F. fail-closed, stated as invariants")

    for run in runs:
        grantedAt = {instance for (instance, _), record in run.record.items()
                     if record["granted_over_driven"]}
        offenders = [(instance, prop) for (instance, prop), tier
                     in run.tier.items()
                     if tier == "unconditional" and instance in grantedAt]
        check(not offenders,
              "%s: not one verdict at an instance holding a granted premise "
              "is `unconditional' -- %s" % (run.top, offenders or "none"))

        check(all(tier in ("unconditional", "conditional-refuted",
                           "conditional-undecided", "conditional-granted")
                  for tier in run.tier.values()),
              "%s: every tier is one of the four words, so a reader of the "
              "column never meets a fifth -- %s"
              % (run.top, sorted(set(run.tier.values()))))

        counted = (run.report["summary"]["unconditional"] +
                   run.report["summary"]["conditional_refuted"] +
                   run.report["summary"]["conditional_undecided"] +
                   run.report["summary"]["conditional_granted"])
        check(counted == len(run.tier),
              "%s: the summary's four tier counts add up to the tiers written "
              "(%d of %d)" % (run.top, counted, len(run.tier)))

        line = re.search(r"^premise tiers: (.*)$", run.stderr, re.M)
        check(bool(line) and "conditional-granted" in line.group(1),
              "%s: and the run's own summary names the new tier, so a console "
              "log is as complete as the file -- %s"
              % (run.top, line.group(1)[:88] if line else "(no line)"))


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s; build first or set $VEVAL" % VEVAL)
    if subprocess.run(["sh", "-c", "ltl2tgba --version >/dev/null 2>&1"]
                      ).returncode != 0:
        raise SystemExit("ltl2tgba (Spot) is not on PATH; every section here "
                         "needs a monitor, so nothing can be checked without it")

    work = tempfile.mkdtemp(prefix="veval_relabel_")
    try:
        before = run(CONTROL, "discharge_unit", os.path.join(work, "control"))
        after = run(TREATMENT, "relabel_unit", os.path.join(work, "treatment"))
        control(before)
        erased(after)
        paired(after)
        granted(after)
        composition(after)
        invariants((before, after))
    finally:
        shutil.rmtree(work, ignore_errors=True)

    print()
    if failures:
        print("%d FAILURE(S)" % len(failures))
        for one in failures:
            print("  FAILED: " + one)
        return 1
    print("%d of %d checks as expected" % (passes, passes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
