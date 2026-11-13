#!/usr/bin/env python3
"""Known answers for WHICH LANDINGS ARE OBLIGATIONS, and which of the rest the
sby escalation may take.

Two rulings by Leiqi on 2026-08-10, and this suite is the outside view of both:

  RULING 1 -- AN ASSUME LANDING IS NOT AN UNDECIDED OBLIGATION.  A landing that
  exists only because the property is ASSUMED at that instance was never a proof
  obligation: proving it there would be proving what has just been granted.  It
  used to be recorded `unknown (not attempted: assumed here, discharged where it
  is asserted)', which put a non-obligation into the one column that is supposed
  to mean "we tried and could not".  It now has a word of its own,
  `assume-only' -- the term the paper's three specification tables already print
  in their fate cell, so the record and the table spell one fact one way.

  RULING 2 -- THE WHOLE-DESIGN LANDINGS ARE OFFERED TO THE ESCALATION.  A
  property that lands both at the whole-design instance and deeper is still not
  proved monolithically IN PROCESS -- that exclusion is unchanged, and this
  suite checks that it is unchanged -- but the chip-level landing is now handed
  to `--escalate sby', because an external monolithic engine is exactly the
  comparison that landing is interesting for, and the deep landings it would be
  compared against are decided by us in the same run.

FOUR SECTIONS, ON TWO CORPORA THIS REPOSITORY ALREADY HAS.

  A + B  test/tools/discharge_unit.sv, the corpus written for the discharge
     report: it states a property ASSERTED at one instance and ASSUMED at
     another (`p_gnt_needs_req' -- an obligation of `u_drv', which drives
     `gnt_o', and an assumption at `u_rcv', which reads it), ten assumed
     landings in all, and five obligations that land on the whole design.
     Every assumed landing must read `assume-only'; the ASSERTED copy of the
     same property must keep its own verdict, so the word is about the landing
     and not about the property; no row may be `unknown' for an assumption;
     the run must count them in a bucket of their own; and discharge.json must
     be untouched -- its sites have always been the asserted copies, so there
     is nothing here to double-count.

  C + D  test/tools/sby_unit.sv with test/tools/sby_unit_design.v, the
     escalation corpus, where `p_clear_zeroes' lands BOTH on the whole design
     (`u_dut') and on the leaf (`u_dut.u_pe').  The leaf is decided in-process
     and the whole-design landing is OFFERED to the escalation -- measured at
     the adapter, by a stub that records every cell it is handed and answers
     nothing, so the offered set is read directly and no solver is needed.
     The same run settles the case where the two rulings meet:
     `p_clear_not_streaming' is an ASSUMPTION that lands ON the whole-design
     instance, and it must be `assume-only' AND never escalated -- ruling 1
     wins, because being the design entire does not turn a granted premise
     into an obligation.

The escalation's other half -- what stock sby actually ANSWERS about a
whole-design cell, and that a cell it cannot encode is refused with its reason
rather than silently skipped -- is pinned by test/tools/sby_check.py, which has
the solver this suite deliberately does not need.

USAGE
-----
    python3 test/tools/obligation_check.py
    VEVAL=/path/to/veval python3 test/tools/obligation_check.py

Needs build/veval (or $VEVAL) and Spot's ltl2tgba, as every monitor does.  A
missing one stops the suite rather than shrinking it, because a suite that
silently skipped a section would report success for a rule nobody exercised.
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

# A + B: the assume/assert pair, one file.
DISCHARGE = [os.path.join(ROOT, "test", "tools", "discharge_unit.sv")]
DISCHARGE_TOP = "discharge_unit"
D_DUT = DISCHARGE_TOP + ".u_dut"      # the whole-design instance
D_DRV = D_DUT + ".u_drv"              # drives gnt_o: the obligation lives here
D_RCV = D_DUT + ".u_rcv"              # reads it: the same property is assumed

# C + D: the escalation corpus. Two files, because `--escalate sby' needs a
# design for stock yosys that is not the boundary specification.
SBY = [os.path.join(ROOT, "test", "tools", "sby_unit.sv"),
       os.path.join(ROOT, "test", "tools", "sby_unit_design.v")]
SBY_TOP = "sby_unit"
S_DUT = SBY_TOP + ".u_dut"            # the whole-design instance
S_PE = S_DUT + ".u_pe"                # the leaf, decided in-process
S_SINK = S_DUT + ".u_sink"            # reads acc_out: assumption only

# The details these landings have always carried. The rulings changed the
# status word beside them and nothing else, so the sentences are pinned too: a
# reader who greps for either must still find the same rows.
ASSUMED = "not attempted: assumed here, discharged where it is asserted"
WHOLE = "not attempted: whole-design instance; monolithic proof is out of scope"

# A STUB ADAPTER. It answers no cell -- an unrecognised verdict leaves the row
# exactly as it found it -- and writes down every cell it was handed, which is
# the measurement this suite is built on: what the escalation OFFERS is what
# reaches an adapter. Deliberately solver-free, so the scope can be pinned on a
# machine with no OSS CAD Suite.
STUB = (
    "import json, os, sys\n"
    "request = json.load(open(sys.argv[sys.argv.index('--request') + 1]))\n"
    "with open(os.environ['VEVAL_STUB_LOG'], 'a') as log:\n"
    "    log.write('%s\\t%s\\t%s\\n' % (request['instance'], request['property'],\n"
    "                                   request['selection_reason']))\n"
    "sys.stdout.write('sby_verdict\\tno-answer-from-the-stub\\n')\n"
    "sys.stdout.write('sby_detail\\tthe stub adapter decides nothing\\n')\n"
)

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


def run(files, top, extra=(), outDir=None, logDir=None, environment=None):
    cmd = [VEVAL, "transport", "--placement", "split"] + files + ["--top", top]
    if outDir:
        cmd += ["--out", outDir]
    if logDir:
        cmd += ["--log", logDir]
    if sys.platform == "darwin":
        if "--prove" in extra:
            cmd += ["--prove-memory", "0"]
        if "--escalate" in extra:
            cmd += ["--escalate-memory", "0"]
    cmd += list(extra)
    where = dict(os.environ)
    where.update(environment or {})
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=1800,
                          cwd=ROOT, env=where)
    if done.returncode != 0:
        raise SystemExit("veval exited %d:\n%s" % (done.returncode,
                                                   done.stderr[-4000:]))
    return done


def verdicts(logDir):
    with open(os.path.join(logDir, "verdicts.json")) as handle:
        return {(row["instance"], row["property"]): row
                for row in json.load(handle)["verdicts"]}


def proofLines(text):
    """label -> the text after `proof:' on that entry's own comment block."""
    lines, label = {}, None
    for line in text.splitlines():
        head = re.match(r"^  // proof: (.*)$", line)
        if head:
            label = head.group(1)
            continue
        entry = re.match(r"^  ([A-Za-z_]\w*)\s*:\s*(assert|assume) property",
                         line)
        if entry and label is not None:
            lines[entry.group(1)] = label
            label = None
    return lines


# ---------------------------------------------------------------------------
# A + B. the word, and the column it is no longer in
# ---------------------------------------------------------------------------


def word(work):
    out, log = os.path.join(work, "out"), os.path.join(work, "log")
    print("\n== A. an assumed landing has a word of its own")
    done = run(DISCHARGE, DISCHARGE_TOP, ["--prove"], outDir=out, logDir=log)
    rows = verdicts(log)

    assumed = {key for key, row in rows.items() if ASSUMED in row["detail"]}
    check(len(assumed) == 10,
          "the corpus states ten assumed landings, hand-counted in its own "
          "header -- %d found" % len(assumed))
    check(all(rows[key]["status"] == "assume-only" for key in assumed),
          "and every one of them is `assume-only' -- %s"
          % sorted({rows[key]["status"] for key in assumed}))

    # THE WORD IS ABOUT THE LANDING, NOT THE PROPERTY. One sentence, two
    # instances, two different answers: an obligation where the signal is
    # driven, an assumption where it is read.
    check(rows[(D_RCV, DISCHARGE_TOP + ".p_gnt_needs_req")]["status"]
          == "assume-only",
          "p_gnt_needs_req @ u_rcv, which only READS gnt_o, is assume-only")
    check(rows[(D_DRV, DISCHARGE_TOP + ".p_gnt_needs_req")]["status"] == "proved",
          "while the same property @ u_drv, which DRIVES it, is proved -- the "
          "word is about the landing, not about the property")
    check(all(ASSUMED in rows[key]["detail"] for key in assumed),
          "the detail beside the new word is the sentence it always was, so "
          "nothing that greps for it has to be rewritten")

    check(all("engine" not in rows[key] and "escalated_from" not in rows[key]
              for key in assumed),
          "and no engine is claimed for a landing no engine was asked")
    check(all(rows[key].get("premise_tier", "") == "" for key in assumed),
          "nor a premise tier: a tier qualifies a RESULT, and there is none")

    print("\n== B. and it is out of the undecided column")
    unknown = {key for key, row in rows.items() if row["status"] == "unknown"}
    check(not any(ASSUMED in rows[key]["detail"] for key in unknown),
          "not one `unknown' row is an assumption any more")
    check(len(unknown) == 5 and
          all(WHOLE in rows[key]["detail"] for key in unknown),
          "the five undecided rows are the whole-design landings and nothing "
          "else -- %d found" % len(unknown))

    summary = re.search(r"^assume-only: (.*)$", done.stderr, re.M)
    check(bool(summary) and "10 landing(s)" in summary.group(1),
          "the run reports them in a BUCKET OF THEIR OWN, so the tail of the "
          "log never folds them into the unknowns: "
          + (summary.group(1)[:70] if summary else "(no line)"))
    check(bool(summary) and "not obligations" in summary.group(1),
          "and says what they are")

    # DISCHARGE.JSON IS UNTOUCHED, which is the "do not double-count" half of
    # the ruling: these landings have always been tracked there, as the
    # CONSUMERS of an assumption, and the discharge SITES have always been the
    # asserted copies.
    report = json.load(open(os.path.join(log, "discharge.json")))
    check(len(report["discharge"]) == 10,
          "discharge.json still carries one record per assumed landing -- the "
          "ten, unchanged (%d)" % len(report["discharge"]))
    sites = {site["status"] for record in report["discharge"]
             for site in record["discharge"]}
    check("assume-only" not in sites,
          "and not one DISCHARGE SITE is `assume-only': the sites are the "
          "asserted copies, so the new word cannot be counted twice -- %s"
          % sorted(sites))
    check((report["summary"]["proved"], report["summary"]["refuted"],
           report["summary"]["undecided"], report["summary"]["host_promise"])
          == (1, 1, 1, 7),
          "and the four classifications are what the corpus computes by hand, "
          "unchanged by the new word: %s" % report["summary"])

    print("\n== and no `proof:' line calls an assumption an undecided "
          "obligation")
    for name in ("chain_spec.sv", "rcv_spec.sv", "drv_spec.sv"):
        body = proofLines(open(os.path.join(out, name)).read())
        check(body and
              not any(line.startswith("unknown (not attempted: assumed here")
                      for line in body.values()),
              "%s: the assumed entries print their discharge sentence, and "
              "the old `unknown' one appears nowhere" % name)


# ---------------------------------------------------------------------------
# C + D. what the escalation is offered, measured at the adapter
# ---------------------------------------------------------------------------


def offered(work):
    print("\n== C. the whole-design landing is OFFERED to the escalation")
    os.makedirs(work, exist_ok=True)
    stub = os.path.join(work, "stub_adapter.py")
    with open(stub, "w") as handle:
        handle.write(STUB)
    out, log = os.path.join(work, "out"), os.path.join(work, "log")
    offeredLog = os.path.join(work, "offered.txt")

    done = run(SBY, SBY_TOP,
               ["--prove", "--escalate", "sby", "--escalate-adapter", stub],
               outDir=out, logDir=log,
               environment={"VEVAL_STUB_LOG": offeredLog})
    handed = [line.split("\t") for line in
              open(offeredLog).read().splitlines() if line]
    rows = verdicts(log)

    # THE PAIR THAT IS THE KNOWN ANSWER. One property, two landings: the leaf
    # is ours and is decided here; the chip-level copy is the monolithic
    # question, and it is now asked of somebody who might answer it.
    leaf = rows[(S_PE, SBY_TOP + ".p_clear_zeroes")]
    check(leaf["status"] == "proved" and "engine" not in leaf,
          "p_clear_zeroes @ u_pe is decided IN-PROCESS -- proved, by our own "
          "engine, exactly as before the ruling")
    check((S_DUT, SBY_TOP + ".p_clear_zeroes") in
          {(instance, prop) for instance, prop, _ in handed},
          "and the same property's WHOLE-DESIGN landing is handed to the "
          "escalation, which is the comparison the ruling is about")

    whole = {(instance, prop) for instance, prop, _ in handed
             if instance == S_DUT}
    check(len(whole) == 4,
          "all four whole-design landings reach an adapter, the liveness one "
          "included: since 2026-10-09 a liveness landing is encoded for SBY "
          "through liveness-to-safety instead of being refused (%d)" % len(whole))
    check(all(reason == "whole-design-not-attempted"
              for instance, _, reason in handed if instance == S_DUT),
          "each with the selection reason that says WHY it is a candidate, so "
          "the cell's request.json carries it verbatim")
    check(all(os.path.exists(os.path.join(log, "sby", S_DUT,
                                          prop.rsplit(".", 1)[-1]))
              for _, prop in whole),
          "and each got a cell directory of its own, holding the request the "
          "run can be reproduced from")

    # THE LIVENESS LANDING GOES TOO. Until 2026-10-09 rule 4 refused
    # `p_stream_eventually' before any file was written, because no encoding
    # could carry it without proving it vacuously. The liveness-to-safety
    # encoding for SBY (commit 2fe0a29) changed that: the landing is now a
    # candidate like the safety ones, handed over with its reason, and gets a
    # cell of its own. The in-process line still never attempts it.
    live = (S_DUT, SBY_TOP + ".p_stream_eventually")
    check(live in {(instance, prop) for instance, prop, _ in handed},
          "the whole-design LIVENESS landing reaches the adapter through the "
          "liveness-to-safety encoding")
    check("REFUSED" not in rows[live]["detail"],
          "and nothing on its row calls it refused: %s"
          % rows[live]["detail"][:70].strip())
    check(os.path.exists(os.path.join(log, "sby", S_DUT,
                                      "p_stream_eventually")),
          "and it got a cell directory like every other candidate")

    # THE IN-PROCESS BEHAVIOUR IS UNCHANGED, which is the other half of the
    # ruling: no monolithic proof is attempted here, and the line still says
    # so. Only the escalation gained the candidate.
    check(all(rows[key]["status"] == "unknown" and WHOLE in rows[key]["detail"]
              for key in whole | {live}),
          "the in-process line is what it always was: `unknown (not attempted: "
          "whole-design instance...)'. No child was forked for a monolithic "
          "proof")

    considered = re.search(r"^sby escalation: (\d+) landing\(s\) considered",
                           done.stderr, re.M)
    check(bool(considered) and considered.group(1) == str(len(handed)),
          "the escalation summary's `considered' counts every candidate handed "
          "over, none refused -- %d reached the adapter, %s counted"
          % (len(handed), considered.group(1) if considered else "(no line)"))
    split = re.search(r"^sby escalation, whole-design landings.*?: "
                      r"(\d+) landing\(s\) considered(.*)$", done.stderr, re.M)
    check(bool(split) and split.group(1) == "4",
          "and they are counted APART as well, so the paper can quote what "
          "became of the chip-level cells without re-deriving it")
    check(bool(split) and "0 refused as liveness" in split.group(2),
          "and the liveness bucket there reads zero -- %s"
          % (split.group(2)[:90].strip() if split else "(no line)"))

    # NOTHING WAS DOWNGRADED, and nothing went silently missing: the stub
    # answered no cell, so every row it was handed reads what it read before,
    # with the outcome recorded on its line.
    check(all(rows[key]["status"] == "unknown" for key in whole),
          "the stub decided nothing and no row moved: an adapter cannot "
          "downgrade a verdict")
    check(all("sby escalation also failed" in rows[key]["detail"]
              for key in whole),
          "and every cell's outcome is on its own line -- a cell is never "
          "silently skipped")

    print("\n== D. where the two rulings meet: an assumption ON the whole "
          "design")
    assumed = {key for key, row in rows.items() if row["status"] == "assume-only"}
    check(len(assumed) == 4,
          "the corpus's four assumed landings are `assume-only' (%d)"
          % len(assumed))
    check(not (assumed & {(instance, prop) for instance, prop, _ in handed}),
          "not one of them is offered to the outside engine: the escalation "
          "reads `unknown' and reads nothing else, so the word does the work "
          "and no second rule has to be remembered")
    check(not os.path.exists(os.path.join(log, "sby", S_SINK)),
          "and the instance whose only landings are assumptions gets no cell "
          "directory at all -- nothing was even prepared for it")

    # THE INTERACTION ITSELF. `p_clear_not_streaming' lands on the whole-design
    # instance AND is an assumption there. RULING 1 WINS, and it wins by
    # construction: prove/ProductProof.cpp asks `is this an assumption here?'
    # before it asks `is this the design entire?'.
    both = (S_DUT, SBY_TOP + ".p_clear_not_streaming")
    check(rows[both]["status"] == "assume-only" and ASSUMED in rows[both]["detail"],
          "an assumption that lands ON the whole-design instance is "
          "`assume-only', not `unknown (whole-design)' -- ruling 1 wins")
    check(both not in {(instance, prop) for instance, prop, _ in handed},
          "and it is NOT escalated, although every other landing on that same "
          "instance now is: it is not an obligation anywhere, so there is "
          "nothing for an outside engine to be asked")


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s; build first or set $VEVAL" % VEVAL)
    if subprocess.run(["sh", "-c", "ltl2tgba --version >/dev/null 2>&1"]
                      ).returncode != 0:
        raise SystemExit("ltl2tgba (Spot) is not on PATH; every section here "
                         "needs a monitor, so nothing can be checked without it")

    work = tempfile.mkdtemp(prefix="veval_obligation_")
    try:
        word(os.path.join(work, "word"))
        offered(os.path.join(work, "escalate"))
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
