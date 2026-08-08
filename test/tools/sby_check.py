#!/usr/bin/env python3
"""Known answers for the SBY ESCALATION ENGINE (`--escalate sby').

Ruled by Leiqi 2026-08-08: sby stops being an external script over a finished
ledger and becomes an ENGINE OF veval, pre-freeze.  What that ruling promises
is only visible from outside, which is what this suite checks:

  A  THE TRANSLATOR.  scripts/sby_engine.py's own known answers -- the printed
     shapes coral's products actually use, and the constructs that must be
     REFUSED rather than approximated.  Run through the adapter's `--self-test'
     so the answers live with the code they pin.

  B  THE FOUR ESCALATION OUTCOMES, end to end on test/tools/sby_unit.sv:
     escalated-proved, escalated-refuted-with-a-passing-premise-audit,
     translator-refusal and liveness-refusal.  Checked on verdicts.json (the
     status, the additive `engine' and `escalated_from' fields, the trace
     pointer) and on the product's own `proof:' lines, because a reader of the
     product must be told which engine answered.

  C  WHAT AN ESCALATED VERDICT IS WORTH DOWNSTREAM.  discharge.json must
     classify an assumption discharged by a sby proof exactly as it classifies
     one discharged in-process, and both decided rows must carry a
     `premise_tier'.  Nothing downstream may branch on the engine.

  D  THE SOUNDNESS GUARDS, on counterexample traces in the exact form
     yosys-smtbmc writes them -- one-bit wires as VECTOR values, `b1 <id>',
     which is the form that made the first audit read every witness as absent.
     A premise false anywhere on the trace WITHHOLDS the refutation; a
     refutation with no trace, or with no witness in the trace, is never
     trusted.  These cannot be produced from a design (a solver does not
     violate an assumption it was given), so they are pinned here, on traces
     copied from a real one this corpus produced.

  E  THE DEFAULT PATH IS UNTOUCHED.  A run without `--escalate' writes no
     `engine' and no `escalated_from' field at all, so the record it produces
     is the record it produced before the flag existed -- which is what makes
     the byte-stability sweep a comparison of files rather than of schemas.
     And `--engine sby' is REFUSED with a message naming `--escalate sby',
     rather than silently selecting the bounded engine.

  G  THE ADAPTER DOES NOT CERTIFY ITS OWN REFUTATION.  Driven by a stub that
     claims `refuted' and reports no premise audit at all -- an older adapter,
     a crash between the FAIL and the read-back, a future edit that forgets the
     field.  The tool must read absence exactly as it reads
     `refuted-unaudited', because "nobody told me" and "nobody checked" are the
     same evidence.  No design can provoke this, so it is handed over.

  F  A PROOF IS NEVER DOWNGRADED, and the product stays rebuildable in one
     command: a regeneration with no `--prove' and no `--escalate' replays the
     escalated verdicts unchanged, engine field included.

USAGE
-----
    python3 test/tools/sby_check.py
    VEVAL=/path/to/veval python3 test/tools/sby_check.py

Two hard prerequisites, neither optional -- this suite is a statement about
what an outside engine decided, so it is made with that engine:

    build/veval (or $VEVAL)
    sby, yosys and boolector on PATH or in ~/.local/oss-cad-suite/bin

A missing one stops the suite rather than shrinking it: a suite that quietly
skips the only section that runs a solver reports success for a flow nobody
ran.  Set $OSS_CAD_BIN to point somewhere else.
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
ADAPTER = os.path.join(ROOT, "scripts/sby_engine.py")
OSS_CAD_BIN = os.environ.get(
    "OSS_CAD_BIN", os.path.join(os.path.expanduser("~"), ".local/oss-cad-suite/bin")
)

CORPUS = os.path.join(ROOT, "test/tools/sby_unit.sv")
DESIGN = os.path.join(ROOT, "test/tools/sby_unit_design.v")
TOP = "sby_unit"
PE = "sby_unit.u_dut.u_pe"
SINK = "sby_unit.u_dut.u_sink"

# The corpus's instrument, documented in its own header: below the isolate's
# poll interval, so every in-process attempt ends `unknown (timeout ...)'
# deterministically, and no BMC scout answers first.
FORCE_UNKNOWN = ["--prove", "--prove-timeout", "0.000000001", "--scout-bound", "0"]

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


def run(extra=(), outDir=None, logDir=None, expect=0):
    cmd = [VEVAL, "transport", CORPUS, DESIGN, "--top", TOP]
    if outDir:
        cmd += ["--out", outDir]
    if logDir:
        cmd += ["--log", logDir]
    cmd += list(extra)
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=3600, cwd=ROOT)
    if expect is not None and done.returncode != expect:
        raise SystemExit(
            "veval exited %d (expected %d):\n%s\n%s"
            % (done.returncode, expect, done.stdout[-3000:], done.stderr[-4000:])
        )
    return done


def verdicts(logDir):
    with open(os.path.join(logDir, "verdicts.json")) as handle:
        return {
            (row["instance"], row["property"]): row
            for row in json.load(handle)["verdicts"]
        }


def proofLines(productText):
    """label -> the text after `proof:' on the entry's own comment block."""
    lines = {}
    label = None
    for line in productText.splitlines():
        m = re.match(r"^  // proof: (.*)$", line)
        if m:
            label = m.group(1)
            continue
        m = re.match(r"^  ([A-Za-z_]\w*)\s*:\s*(assert|assume) property", line)
        if m and label is not None:
            lines[m.group(1)] = label
            label = None
    return lines


# ---------------------------------------------------------------------------
# A. the translator's own known answers
# ---------------------------------------------------------------------------


def translator():
    print("\n== A. the translator: the printed vocabulary, and what it refuses")
    done = subprocess.run(
        [sys.executable, ADAPTER, "--self-test"], capture_output=True, text=True
    )
    check(done.returncode == 0, "scripts/sby_engine.py --self-test passes")
    m = re.search(r"self-test: (\d+)/(\d+) passed", done.stdout)
    check(bool(m) and m.group(1) == m.group(2),
          "every translator known answer holds -- %s" % (m.group(0) if m else done.stdout))
    # The refusals are the soundness surface, so the count is pinned rather
    # than left to whatever the file happens to carry: a refusal silently
    # deleted from the table is a refusal silently deleted from the tool.
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import sby_engine

    check(len(sby_engine.SELF_TESTS) == 5,
          "five accepted shapes, taken off coral's own products")
    check(len(sby_engine.SELF_TEST_REFUSALS) == 7,
          "seven refused shapes, including the four SOURCE spellings a product "
          "must never print (|->, ##1, $stable, disable iff)")
    check(len(sby_engine.DERIVED_PREMISE_TESTS) == 3 and
          len(sby_engine.DERIVED_PREMISE_REFUSALS) == 2,
          "and the derived `premise:' lines carry their own five known answers")
    # `$past' is the one system function the encoder implements. If it ever
    # joined the forbidden list every product using it would be refused, and
    # the suite would still be green without this line.
    check(sby_engine.FORBIDDEN_IN_LEAF.search("$past(x, 2)") is None,
          "$past is NOT forbidden -- it is the one system function encoded")
    check(sby_engine.FORBIDDEN_IN_LEAF.search("$stable(ack)") is not None,
          "$stable IS forbidden even as a whole leaf (the \\b-before-$ hole)")

    # THE DERIVED PREMISES, which reach the product as prose and nowhere else.
    # A clamp dropped from the wrapper leaves a REFUTATION standing on a weaker
    # premise set than the in-process attempt did, and the audit cannot catch
    # what was never made a witness. coral's own product carries the first line
    # below verbatim.
    clamp = ["queue_capacity_i <= 4'b1000 (the parent drives it through a clamp)"]
    got = sby_engine.derived_premises({"premises": clamp, "ports": {"queue_capacity_i": 4}})
    check(got == [("derived_premise_0", "queue_capacity_i <= 4'b1000")],
          "coral's own clamp premise line becomes an assume -- %s" % (got,))
    reset = ["reset asserted at the initial instant, from `x.reset_contract_power_on'"]
    check(sby_engine.derived_premises({"premises": reset, "ports": {}}) == [],
          "and the reset contract is NOT one: it is an initial-instant fact "
          "and becomes the gadget, not an always-assume")
    for bad, ports, why in (
        (["the parent holds it steady while busy"], {"busy": 1},
         "a premise shape nobody taught the adapter to read REFUSES the cell"),
        (clamp, {},
         "and so does one naming a signal the product's header has not got"),
    ):
        try:
            sby_engine.derived_premises({"premises": bad, "ports": ports})
            check(False, why)
        except sby_engine.Unsupported:
            check(True, why)


# ---------------------------------------------------------------------------
# B + C. the four outcomes, end to end, and what they are worth downstream
# ---------------------------------------------------------------------------


def escalation(out, log):
    print("\n== B. the four escalation outcomes, end to end")
    done = run(FORCE_UNKNOWN + ["--escalate", "sby"], outDir=out, logDir=log)
    rows = verdicts(log)
    product = open(os.path.join(out, "sby_acc_pe_spec.sv")).read()
    proofs = proofLines(product)

    # Every in-process attempt must have ended unknown, or the corpus is
    # measuring something other than the escalation.
    considered = re.search(
        r"sby escalation: (\d+) landing\(s\) considered", done.stderr)
    check(bool(considered) and considered.group(1) == "4",
          "four landings were escalated -- the instrument put every in-process "
          "attempt in the one state escalation looks at")

    # -- escalated PROVED ---------------------------------------------------
    row = rows[(PE, "sby_unit.p_clear_zeroes")]
    check(row["status"] == "proved",
          "p_clear_zeroes @ u_pe: escalated PROVED")
    check(row.get("engine") == "sby-smtbmc-boolector",
          "and the record names the engine that answered")
    check(row.get("escalated_from") == "unknown",
          "and says what that answer replaced")
    check("temporal induction" in row["detail"],
          "and how -- temporal induction, the only unbounded rung of the ladder")
    check("depth 5" in row["detail"],
          "closed on the FIRST rung (prove depth 5), so the ladder is ordered "
          "cheapest first -- %s" % row["detail"][:80])
    check("timeout" in row["detail"] and "escalated from unknown" in row["detail"],
          "and carries the unknown it replaced, valve and all")
    check(proofs.get("p_clear_zeroes", "").startswith("proved (sby-smtbmc-boolector"),
          "the PRODUCT's proof: line names the engine too -- a reader of the "
          "file is never left to guess")

    # -- escalated REFUTED, audit passing ------------------------------------
    row = rows[(PE, "sby_unit.p_stream_sets")]
    check(row["status"] == "refuted",
          "p_stream_sets @ u_pe: escalated REFUTED")
    check(row.get("engine") == "sby-smtbmc-boolector" and
          row.get("escalated_from") == "unknown",
          "and is engine-tagged the same way a proof is")
    check("premise audit: all-premises-hold" in row["detail"],
          "and the refutation was AUDITED against the premise set before the "
          "word was written")
    check(row["trace"].endswith(".vcd") and os.path.exists(row["trace"]),
          "and points at a counterexample that is actually on disk")
    check(proofs.get("p_stream_sets", "").startswith("refuted -- sby-smtbmc-boolector"),
          "and the product's proof: line says so")

    # The wrapper the cell was built from: the premise set, in the file.
    cell = os.path.join(log, "sby", PE, "p_stream_sets")
    wrapper = open(os.path.join(cell, "top.v")).read()
    check("always @* assume (veval_started || rst);" in wrapper,
          "the reset-contract gadget is rebuilt at ACTIVE-HIGH polarity "
          "(`veval_started || rst'), which is this benchmark's own")
    check("veval_started || !rst" not in wrapper,
          "and not at the other polarity -- nothing in the tool knows one")
    check(wrapper.count("(* keep *) wire veval_prem_") == 2,
          "two premise witnesses: the reset contract and the carried assumption")
    check("assume (((!(system_top_valid)) || (!clear_accumulator)))" in wrapper,
          "the same-instance assumption is carried into the wrapper as an "
          "assume, not dropped -- a dropped premise answers a weaker question")
    record = json.load(open(os.path.join(cell, "cell.json")))
    traces = record["stages"][-1]["traces"]
    check(record["premise_audit"]["outcome"] == "all-premises-hold" and
          record["premise_audit"]["checked"] == 2 * len(traces) and traces,
          "and BOTH witnesses were read back out of EVERY trace sby left and "
          "found high in every timeframe -- %d witness reading(s) over %d "
          "trace(s)" % (record["premise_audit"]["checked"], len(traces)))
    check(record["wrapper"]["derived_premises"] == [] and
          all("reset asserted at the initial instant" in line
              for line in record["wrapper"]["product_premise_lines"]),
          "and every `premise:' line the product carries was accounted for -- "
          "here the reset contract and nothing else, so nothing was dropped")
    check("'##'" not in row["detail"] or "{" not in row["detail"],
          "no adapter text reaches the record as a Python repr -- a brace in a "
          "`detail' truncates the row its reader is scanning")

    # -- TRANSLATOR refusal ---------------------------------------------------
    row = rows[(PE, "sby_unit.p_hold_two")]
    check(row["status"] == "unknown",
          "p_hold_two @ u_pe: the translator REFUSED it, so the row stays "
          "unknown")
    check("engine" not in row and "escalated_from" not in row,
          "and no engine is claimed for a cell no engine ran")
    check("sby escalation REFUSED" in row["detail"] and "'##'" in row["detail"],
          "and the refusal NAMES the construct -- `##' -- rather than "
          "approximating it")
    check("##1 !acc_out" in row["detail"],
          "and quotes the offending text, so the shape can be found in the "
          "product")

    # -- LIVENESS refusal -----------------------------------------------------
    row = rows[(PE, "sby_unit.p_stream_eventually")]
    check(row["status"] == "unknown",
          "p_stream_eventually @ u_pe: a liveness property is REFUSED, not "
          "vacuously proved")
    check("isSafetyOnly false" in row["detail"],
          "and the reason is stated in the terms the monitor states it in")
    check("vacuous" in row["detail"],
          "and says what the refusal is protecting against")
    check(not os.path.exists(os.path.join(log, "sby", PE, "p_stream_eventually")),
          "and NO cell was written at all -- the tool refuses before the "
          "adapter is started, so no solver ever sees the property")

    # -- the split, printed ---------------------------------------------------
    split = re.search(r"^engine split: (.*)$", done.stderr, re.M)
    check(bool(split), "the run prints a per-engine split")
    check(bool(split) and "decided in-process" in split.group(1) and
          "sby-smtbmc-boolector" in split.group(1),
          "with both engines named and counted apart -- never one merged "
          "number: %s" % (split.group(1)[:90] if split else ""))
    summary = re.search(r"^sby escalation: (.*)$", done.stderr, re.M)
    check(bool(summary) and "1 proved" in summary.group(1) and
          "1 refused as liveness" in summary.group(1) and
          "1 refused by the translator" in summary.group(1),
          "and the refusals are counted apart from the undecideds -- a refusal "
          "is a fact about the adapter, an undecided a fact about the question")

    print("\n== C. what an escalated verdict is worth downstream")
    discharge = json.load(open(os.path.join(log, "discharge.json")))
    assumed = {
        (row["property"], row["instance"]): row for row in discharge["discharge"]
    }
    entry = assumed[("sby_unit.p_clear_zeroes", SINK)]
    check(entry["classification"] == "proved",
          "the assumption p_clear_zeroes grants at u_sink is classified PROVED "
          "-- a sby proof licenses an assume exactly as an in-process one does")
    sites = [d for d in entry["discharge"] if d["instance"] == PE]
    check(len(sites) == 1 and sites[0]["status"] == "proved",
          "and the discharge site it names is the landing sby proved")
    tiers = {(t["instance"], t["property"]): t["tier"]
             for t in discharge["premise_tiers"]}
    check(tiers.get((PE, "sby_unit.p_clear_zeroes")) == "unconditional",
          "the escalated proof gets a premise tier like any other verdict")
    check(tiers.get((PE, "sby_unit.p_stream_sets")) == "unconditional",
          "and so does the escalated refutation")
    check(rows[(PE, "sby_unit.p_clear_zeroes")]["premise_tier"] == "unconditional",
          "and the tier is written back into the record beside the verdict")

    print("\n== F. a proof is never downgraded; one command still rebuilds it")
    again = tempfile.mkdtemp(prefix="veval_sby_replay_")
    try:
        run(outDir=again, logDir=log)
        replayed = verdicts(log)
        row = replayed[(PE, "sby_unit.p_clear_zeroes")]
        check(row["status"] == "proved" and row.get("engine") == "sby-smtbmc-boolector",
              "a regeneration with no --prove and no --escalate replays the "
              "escalated verdict, engine and all")
        rebuilt = open(os.path.join(again, "sby_acc_pe_spec.sv")).read()
        check(rebuilt == product,
              "and the rebuilt product is byte-identical to the escalated one "
              "-- one command, same file")
    finally:
        shutil.rmtree(again, ignore_errors=True)


# ---------------------------------------------------------------------------
# D. the soundness guards, on traces in the form yosys-smtbmc writes
# ---------------------------------------------------------------------------

# Copied from the counterexample this corpus produces for p_stream_sets --
# `<log>/sby/sby_unit.u_dut.u_pe/p_stream_sets/prove_d5.work/engine_0/
# trace.vcd', header and value syntax verbatim, cut to two timeframes and to
# the signals the audit reads. Copied and not invented (Agent.md rule 5): the
# VECTOR form for a one-bit wire (`b1 n17', never `1n17') is the whole reason
# the reader has the branch it has, and a hand-invented trace would have used
# the scalar form and certified a reader that finds nothing real.
TRACE_HEAD = """$version Generated by Yosys-SMTBMC $end
$timescale 1ns $end
$var integer 32 t smt_step $end
$var event 1 ! smt_clock $end
$scope module sby_acc_pe_spec $end
$var wire 1 n0 acc_out $end
$var wire 1 n17 veval_prem_0 $end
$var wire 1 n18 veval_prem_1 $end
$upscope $end
$enddefinitions $end
"""


def trace(frames, scalar=False):
    """`frames' is a list of (prem_0, prem_1) values, one per timeframe."""
    text = TRACE_HEAD
    for step, (a, b) in enumerate(frames):
        text += "#%d\n1!\n" % (step * 20)
        text += "b%s t\n" % format(step, "032b")
        if scalar:
            text += "%sn17\n%sn18\n" % (a, b)
        else:
            text += "b%s n17\nb%s n18\n" % (a, b)
    return text


def guards():
    print("\n== D. the soundness guards, on real-form counterexample traces")
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import sby_engine
    from pathlib import Path

    witnesses = [{"index": 0, "label": "reset_contract_power_on"},
                 {"index": 1, "label": "p_clear_not_streaming"}]
    work = tempfile.mkdtemp(prefix="veval_sby_trace_")
    try:
        def audit(text):
            path = os.path.join(work, "trace.vcd")
            open(path, "w").write(text)
            return sby_engine.audit_premises({"traces": [path]}, witnesses)

        held = audit(trace([("1", "1"), ("1", "1"), ("1", "1")]))
        check(held["outcome"] == "all-premises-hold" and held["checked"] == 2,
              "every witness high in every timeframe: the refutation stands")
        check(sby_engine.map_verdict(
                  [{"mode": "prove", "depth": 5, "status": "FAIL",
                    "engine_detail": {}}], held, 600)[0] == "refuted",
              "and the verdict is `refuted'")

        broken = audit(trace([("1", "1"), ("1", "0"), ("1", "1")]))
        check(broken["outcome"] == "premise-false-on-trace",
              "one witness low in one timeframe: the engine answered a WEAKER "
              "question")
        check(broken["violations"][0]["premise"] == "p_clear_not_streaming" and
              broken["violations"][0]["frame"] == 1,
              "and the audit names which premise, in which timeframe")
        check(sby_engine.map_verdict(
                  [{"mode": "prove", "depth": 5, "status": "FAIL",
                    "engine_detail": {}}], broken, 600)[0] == "DROPPED-PREMISE",
              "and the verdict is WITHHELD -- never reported as a refutation")

        check(sby_engine.audit_premises({"traces": []}, witnesses)["outcome"]
              == "no-trace",
              "a FAIL with no trace at all cannot be audited")
        check(sby_engine.map_verdict(
                  [{"mode": "prove", "depth": 5, "status": "FAIL",
                    "engine_detail": {}}],
                  {"outcome": "no-trace", "checked": 0, "violations": []},
                  600)[0] == "refuted-unaudited",
              "and is `refuted-unaudited' -- a witness-free refutation is "
              "never trusted")

        empty = audit(TRACE_HEAD.replace("veval_prem_0", "something_else")
                                .replace("veval_prem_1", "something_else_2"))
        check(empty["outcome"] == "witnesses-absent-from-trace",
              "a trace carrying no witness is not evidence that the premises "
              "held")

        # The vector form is what yosys-smtbmc actually writes; the scalar form
        # is legal VCD and is accepted too. Both, because a reader that only
        # handled the form it was written against read every witness as absent.
        scalarHeld = audit(trace([("1", "1"), ("1", "1")], scalar=True))
        check(scalarHeld["outcome"] == "all-premises-hold",
              "the scalar VCD form (`1n17') is read as well as the vector form")
        bits = sby_engine.read_vcd_bits(
            Path(os.path.join(work, "trace.vcd")), "veval_prem_")
        check(sorted(bits) == ["veval_prem_0", "veval_prem_1"],
              "and only the witness wires are read -- the reader is keyed on "
              "the prefix, not on the scope")
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# G. the adapter does not get to certify its own refutation
# ---------------------------------------------------------------------------

# A STUB ADAPTER that claims a refutation and says nothing about the premises.
#
# This is the one case no real run can produce on demand and no design can be
# written to provoke: the shipped adapter always audits, so the only way to see
# what the TOOL does with an unaudited claim is to hand it one. An older
# adapter, a crash between the FAIL and the read-back, or a future edit that
# forgets to emit the field all arrive looking exactly like this, and the
# reading has to be the same in every case -- the absence of an audit is not
# evidence that the premises held.
STUB = (
    "import sys\n"
    "# Answers every cell the same way: a refutation, with a record and a\n"
    "# trace pointer, and NO `audit' line at all.\n"
    'sys.stdout.write("sby_verdict\\trefuted\\n")\n'
    'sys.stdout.write("sby_detail\\ta stub adapter that performed no premise audit\\n")\n'
    'sys.stdout.write("record\\t/dev/null\\n")\n'
    'sys.stdout.write("trace\\t/dev/null\\n")\n'
)


def unaudited():
    print("\n== G. a refutation with no premise audit is never trusted")
    work = tempfile.mkdtemp(prefix="veval_sby_stub_")
    out = tempfile.mkdtemp(prefix="veval_sby_stubout_")
    log = tempfile.mkdtemp(prefix="veval_sby_stublog_")
    try:
        stub = os.path.join(work, "stub_adapter.py")
        open(stub, "w").write(STUB)
        done = run(FORCE_UNKNOWN + ["--escalate", "sby",
                                    "--escalate-adapter", stub],
                   outDir=out, logDir=log)
        rows = verdicts(log)

        for label in ("p_clear_zeroes", "p_stream_sets", "p_hold_two"):
            row = rows[(PE, "sby_unit." + label)]
            check(row["status"] == "unknown",
                  "%s: the tool refuses a `refuted' the adapter did not audit "
                  "-- the row stays unknown" % label)
            check("NOT TRUSTED" in row["detail"],
                  "  and says so on the line rather than dropping it silently")
            check("premise audit: ABSENT" in row["detail"],
                  "  and names the reason: no audit was reported at all")
            check("engine" not in row and "escalated_from" not in row,
                  "  and claims no engine for an answer it did not take")

        summary = re.search(r"^sby escalation: (.*)$", done.stderr, re.M)
        check(bool(summary) and "3 refutation(s) WITHHELD" in summary.group(1),
              "and all three are counted as WITHHELD, not as refutations: %s"
              % (summary.group(1)[:120] if summary else ""))
        check(bool(summary) and "0 refuted" in summary.group(1),
              "with the refuted count at zero -- an unaudited claim never "
              "reaches it")
        # Keyed on the VERDICT WORD each line opens with, not on the line's
        # text: the withheld rows quote the stub's own word back
        # (`NOT TRUSTED (refuted: ...)') and a substring search would read
        # that as a reported refutation, which is the opposite of what it is.
        product = open(os.path.join(out, "sby_acc_pe_spec.sv")).read()
        opened = [line.split()[0] for line in proofLines(product).values()]
        check("refuted" not in opened,
              "and not one `proof:' line in the product OPENS with `refuted' "
              "-- %s" % sorted(set(opened)))
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(log, ignore_errors=True)


# ---------------------------------------------------------------------------
# E. the default path is untouched
# ---------------------------------------------------------------------------


def default():
    print("\n== E. with no flag, nothing about this feature is reachable")
    out = tempfile.mkdtemp(prefix="veval_sby_plain_")
    log = tempfile.mkdtemp(prefix="veval_sby_plainlog_")
    try:
        done = run(FORCE_UNKNOWN, outDir=out, logDir=log)
        text = open(os.path.join(log, "verdicts.json")).read()
        check('"engine"' not in text,
              "a run without --escalate writes no `engine' field at all")
        check('"escalated_from"' not in text,
              "and no `escalated_from' -- the record is the record it always "
              "was, byte for byte")
        check("engine split" not in done.stderr,
              "and prints no per-engine split: one engine has nothing to split")
        check("escalating unknown landings" not in done.stderr,
              "and says nothing about an escalation that did not happen")
        check(not os.path.exists(os.path.join(log, "sby")),
              "and writes no cell directory")

        # The refusals of a bad invocation, which cost one elaboration each
        # rather than an evening -- they are checked BEFORE anything is proved.
        bad = run(["--prove", "--engine", "sby"], expect=1)
        check("--escalate sby" in bad.stderr,
              "`--engine sby' is refused, and the message names `--escalate "
              "sby' rather than silently selecting the bounded engine")
        bad = run(["--escalate", "sby"], expect=1)
        check("needs --prove" in bad.stderr,
              "`--escalate sby' without --prove is refused: there is nothing "
              "for it to escalate")
        bad = run(["--escalate", "ic3", "--prove"], expect=1)
        check("the only engine is `sby'" in bad.stderr,
              "and no other escalation engine is silently accepted")
        bad = run(FORCE_UNKNOWN + ["--escalate", "sby"], outDir=out, expect=1)
        check("--escalate-work" in bad.stderr,
              "with no --log and no --escalate-work the run stops: evidence a "
              "verdict points at has to be written somewhere")
    finally:
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(log, ignore_errors=True)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("build/veval not found; cmake --build build first")
    if not os.path.exists(ADAPTER):
        raise SystemExit("scripts/sby_engine.py not found")
    path = os.environ.get("PATH", "")
    if not shutil.which("sby", path=OSS_CAD_BIN + os.pathsep + path):
        raise SystemExit(
            "sby not found in %s or on PATH. This suite is a statement about "
            "what an outside engine decided, so it is made with that engine; "
            "install the OSS CAD Suite or set $OSS_CAD_BIN." % OSS_CAD_BIN
        )
    os.environ["PATH"] = OSS_CAD_BIN + os.pathsep + path

    translator()
    guards()
    default()
    unaudited()
    out = tempfile.mkdtemp(prefix="veval_sby_out_")
    log = tempfile.mkdtemp(prefix="veval_sby_log_")
    try:
        escalation(out, log)
    finally:
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(log, ignore_errors=True)

    print("\n%d of %d checks as expected" % (passes, passes + len(failures)))
    for what in failures:
        print("  FAILED: " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
