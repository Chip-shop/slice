#!/usr/bin/env python3
"""Known answers for the SBY ESCALATION ENGINE (`--escalate sby').

Ruled by Leiqi 2026-08-08: sby stops being an external script over a finished
ledger and becomes an ENGINE OF veval, pre-freeze.  What that ruling promises
is only visible from outside, which is what this suite checks:

  A  THE TRANSLATOR.  scripts/sby_engine.py's own known answers -- the printed
     shapes coral's products actually use, and the constructs that must be
     REFUSED rather than approximated.  Run through the adapter's `--self-test'
     so the answers live with the code they pin.

  B  ESCALATED FINITE AND RESPONSE-LIVENESS RESULTS, end to end on
     test/tools/sby_unit.sv: hand-derived proofs/refutations, including a
     response-liveness refutation with premise and native full-state lasso
     audits. Checked on verdicts.json and the product's own `proof:' lines.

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

  I  THE ADAPTER RESOLVES ITS OWN PATHS, asked directly with a relative
     work_dir and product.  The tool absolutises both before writing the
     request, so the tool's fix masks the adapter's; delete the adapter's
     `.resolve()' and every other section stays green.  This drives it without
     veval in front.

  H  THE PATH SHAPES, on test/tools/sby_paths_unit.sv, launched from a foreign
     working directory with a RELATIVE `--log' -- the way `make run' launches
     it, and the way every earlier section does NOT.  Two instances of one
     module whose name needs sanitising, given opposite answers so that a
     lookup reaching into the wrong directory would report the wrong verdict
     rather than merely look untidy.  Both defects of review/bug002.md, which
     every suite above was green through.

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
# The known answers below predate the single-path placement rule (2026-10-21)
# and exercise the transport rewriting, products and discharge with every
# landing placed, so veval runs here with --placement split.
ADAPTER = os.path.join(ROOT, "scripts/sby_engine.py")
OSS_CAD_BIN = os.environ.get(
    "OSS_CAD_BIN", os.path.join(os.path.expanduser("~"), ".local/oss-cad-suite/bin")
)

MACOS = sys.platform == "darwin"
SBY_SOLVER = "z3" if MACOS else "boolector"
SBY_ENGINE = "sby-smtbmc-" + SBY_SOLVER
PROOF_BUDGET = ["--prove-memory", "0"] if MACOS else []
ESCALATION_BUDGET = ["--escalate-memory", "0"] if MACOS else []

CORPUS = os.path.join(ROOT, "test/tools/sby_unit.sv")
DESIGN = os.path.join(ROOT, "test/tools/sby_unit_design.v")
TOP = "sby_unit"
# The specification wrapper's sole child IS the design entire. Since the ruling
# of 2026-08-10 its landings are escalation candidates too, so the corpus's
# four obligations on it are four more known answers -- see section B.
DUT = "sby_unit.u_dut"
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
    cmd = [VEVAL, "transport", "--placement", "split", CORPUS, DESIGN, "--top", TOP]
    if outDir:
        cmd += ["--out", outDir]
    if logDir:
        cmd += ["--log", logDir]
    if "--prove" in extra:
        cmd += PROOF_BUDGET
    if "--escalate" in extra:
        cmd += ESCALATION_BUDGET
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

    check(len(sby_engine.SELF_TESTS) == 9,
          "nine accepted shapes -- five taken off coral's own products, plus "
          "the four `disable iff' rows of the 2026-08-11 abort fix")
    check(len(sby_engine.SELF_TEST_REFUSALS) == 8,
          "eight refused shapes, including the three SOURCE spellings a "
          "product must never print (|->, ##1, $stable) and `disable iff' "
          "anywhere but the head of the property, where it IS implemented")
    check(len(sby_engine.DERIVED_PREMISE_TESTS) == 3 and
          len(sby_engine.DERIVED_PREMISE_REFUSALS) == 2,
          "and the derived `premise:' lines carry their own five known answers")

    # A NAME THE WRAPPER DOES NOT DECLARE. coral's backend product states its
    # obligations over signals INSIDE the instance; yosys does not reject such
    # a name, it IMPLICITLY DECLARES it as a free wire, and the cell would then
    # answer about that wire with a straight face.
    inside = ("(!u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode"
              ".lcmd_valid)")
    check(sby_engine.undeclared_name(inside, {"rstn", "clk"}) == "u_decode_de1",
          "a property stated over a signal inside the instance is caught by "
          "name before yosys can invent a wire for it")
    check(sby_engine.undeclared_name(
              "(veval_d1) || ((vector_csr == veval_past_0_0))",
              {"vector_csr", "veval_d1", "veval_past_0_0"}) is None,
          "while the encoder's own registers and the product's ports pass")
    check(sby_engine.undeclared_name("(inst_ready == 4'b0000)",
                                     {"inst_ready"}) is None,
          "and a sized literal is not mistaken for a name")

    # THE HOLE THE TOKEN SCAN HAS. `rst.elem' splits into two tokens that a
    # product declaring both as ports would pass; yosys reads ONE free wire.
    # Refused on sight, and wired through build_wrapper rather than only
    # checked as a regex -- the guard has to be in the path the cell takes.
    check(sby_engine.dotted_name("(rst.elem)") == "rst.elem",
          "a dotted name whose components are BOTH declared ports is still "
          "refused -- the token scan cannot see it")
    check(sby_engine.undeclared_name("(rst.elem)", {"rst", "elem"}) is None,
          "and the token scan indeed passes it, which is why the dotted check "
          "exists and runs first")
    fake = {"ports": {"clk": 1, "rst": 1, "elem": 1}, "premises": [],
            "blocks": [{"label": "p_dotted", "kind": "assert",
                        "body": "@(posedge clk) always (rst.elem)"}],
            "prelude": "module m(input clk);", "path": "-", "sha256": "-",
            "instance": "-", "module": "m"}
    built = sby_engine.build_wrapper(fake, ["p_dotted"])
    dropped = built["dropped_asserts"]
    check(built["asserts"] == [] and bool(dropped),
          "so the cell drops the target and is refused rather than built")
    # Indexed only after the check above, so a regression that BUILDS the cell
    # reports a failure rather than ending the suite in a traceback -- a suite
    # that crashes on a regression is a suite that reports nothing about the
    # rest of the file.
    reason = dropped[0]["reason"] if dropped else "(the target was not dropped)"
    check("hierarchical name" in reason,
          "with its OWN message, not the undeclared-token one -- %s"
          % reason[:70])
    check(len(sby_engine.DOTTED_TESTS) == 5,
          "and the dotted shapes carry their own five known answers")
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
    print("\n== B. the finite and response-liveness outcomes, end to end")
    done = run(FORCE_UNKNOWN + ["--escalate", "sby"], outDir=out, logDir=log)
    rows = verdicts(log)
    product = open(os.path.join(out, "sby_acc_pe_spec.sv")).read()
    proofs = proofLines(product)

    # Every ordinary attempt is unknown, and the one exact non-safety refusal
    # is offered only because the explicit escalation flag was supplied.
    considered = re.search(
        r"sby escalation: (\d+) landing\(s\) considered", done.stderr)
    check(bool(considered) and considered.group(1) == "8",
          "eight landings were escalated -- three ordinary unknowns and the "
          "exact response-liveness refusal at the leaf, plus four whole-design "
          "landings that the in-process pass declines to attempt")

    # -- escalated PROVED ---------------------------------------------------
    row = rows[(PE, "sby_unit.p_clear_zeroes")]
    check(row["status"] == "proved",
          "p_clear_zeroes @ u_pe: escalated PROVED")
    check(row.get("engine") == SBY_ENGINE,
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
    check(proofs.get("p_clear_zeroes", "").startswith("proved (" + SBY_ENGINE),
          "the PRODUCT's proof: line names the engine too -- a reader of the "
          "file is never left to guess")

    # -- escalated REFUTED, audit passing ------------------------------------
    row = rows[(PE, "sby_unit.p_stream_sets")]
    check(row["status"] == "refuted",
          "p_stream_sets @ u_pe: escalated REFUTED")
    check(row.get("engine") == SBY_ENGINE and
          row.get("escalated_from") == "unknown",
          "and is engine-tagged the same way a proof is")
    check("premise audit: all-premises-hold" in row["detail"],
          "and the refutation was AUDITED against the premise set before the "
          "word was written")
    check(row["trace"].endswith(".vcd") and os.path.exists(row["trace"]),
          "and points at a counterexample that is actually on disk")
    check(proofs.get("p_stream_sets", "").startswith("refuted -- " + SBY_ENGINE),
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
    audit = record["premise_audit"]
    check(audit["outcome"] == "all-premises-hold" and
          audit["traces_audited"] and
          audit["checked"] == 2 * len(audit["traces_audited"]),
          "and BOTH witnesses were read back out of every COUNTEREXAMPLE trace "
          "and found high in every timeframe -- %d witness reading(s) over %d "
          "audited trace(s), %d set aside as induction halves"
          % (audit["checked"], len(audit["traces_audited"]),
             len(audit["traces_skipped"])))
    check(record["wrapper"]["derived_premises"] == [] and
          all("reset asserted at the initial instant" in line
              for line in record["wrapper"]["product_premise_lines"]),
          "and every `premise:' line the product carries was accounted for -- "
          "here the reset contract and nothing else, so nothing was dropped")
    check("'##'" not in row["detail"] or "{" not in row["detail"],
          "no adapter text reaches the record as a Python repr -- a brace in a "
          "`detail' truncates the row its reader is scanning")

    # -- Native sequence delay, proved by induction --------------------------
    row = rows[(PE, "sby_unit.p_hold_two")]
    check(row["status"] == "proved" and
          row.get("engine") == SBY_ENGINE and
          row.get("escalated_from") == "unknown",
          "p_hold_two @ u_pe: native ##1/sequence monitoring is escalated and proved")
    check("temporal induction" in row["detail"] and "k=3" in row["detail"],
          "the answer closes at k=3: clear at t0 makes acc_out zero at t1, "
          "so the non-overlapped consequent's first !acc_out arm holds")

    # -- Response liveness, both independent audits ---------------------------
    row = rows[(PE, "sby_unit.p_stream_eventually")]
    check(row["status"] == "refuted" and
          row.get("engine") == SBY_ENGINE and
          row.get("escalated_from") == "unsupported",
          "p_stream_eventually @ u_pe: explicit escalation offers this exact "
          "upstream liveness refusal and the native response reduction refutes it")
    check("premise audit: all-premises-hold" in row["detail"] and
          "native lasso audit: checked" in row["detail"],
          "both source premises and a checked native full-state lasso are "
          "required for the response-liveness refutation")
    check(row["trace"].endswith(".vcd") and os.path.exists(row["trace"]),
          "and the full-state counterexample lasso is on disk")
    # Hand-read trace: reset is high initially; two stream samples occur while
    # the accumulator remains reset; a later clear occurs with top_valid low.
    # Thereafter acc_out stays zero in the repeated full state, so pending is
    # never discharged, while both premise witnesses stay high.

    # -- THE WHOLE-DESIGN LANDINGS (ruling, Leiqi, 2026-08-10) ----------------
    #
    # `u_dut' is the design entire, and the in-process pass does not attempt a
    # monolithic proof there -- that exclusion is unchanged and is checked in
    # test/tools/obligation_check.py. What the ruling changed is that the
    # chip-level landing is now HANDED TO STOCK SBY, because a monolithic
    # engine is exactly the comparison that landing is interesting for and the
    # deeper landing of the same property is decided by us in the same run.
    #
    # The four `u_dut' landings yield two proofs and two audited refutations,
    # including the response-liveness lasso. The downstream consumer therefore
    # sees exactly the same result words as it does for in-process decisions.
    row = rows[(DUT, "sby_unit.p_clear_zeroes")]
    check(row["status"] == "proved" and row.get("engine") == SBY_ENGINE,
          "p_clear_zeroes @ u_dut -- the WHOLE DESIGN -- is escalated and "
          "PROVED by stock sby, while our own engine proved the same property "
          "one level down: that pair is the comparison")
    check("whole-design instance" in row["detail"],
          "and the row still carries the in-process line it replaced, so a "
          "reader can see the landing was never attempted here")
    check(rows[(PE, "sby_unit.p_clear_zeroes")]["status"] == "proved",
          "and the leaf's own verdict is untouched by the chip-level one")

    row = rows[(DUT, "sby_unit.p_stream_sets")]
    check(row["status"] == "refuted" and
          "premise audit: all-premises-hold" in row["detail"],
          "p_stream_sets @ u_dut is escalated REFUTED -- and the premise audit "
          "is demanded of a whole-design cell exactly as of a leaf cell")
    wholeCell = os.path.join(log, "sby", DUT, "p_stream_sets")
    wrapper = open(os.path.join(wholeCell, "top.v")).read()
    check("always @* assume (veval_started || rst);" in wrapper,
          "its wrapper carries the reset gadget, at this benchmark's polarity")
    check(wrapper.count("(* keep *) wire veval_prem_") == 2,
          "and both premise witnesses -- the premise set of a whole-design "
          "cell is the one the in-process attempt would have stood on, or the "
          "cell is refused")

    row = rows[(DUT, "sby_unit.p_hold_two")]
    check(row["status"] == "proved" and
          row.get("engine") == SBY_ENGINE and
          "k=3" in row["detail"],
          "p_hold_two @ u_dut is likewise proved by native sequence monitoring")

    row = rows[(DUT, "sby_unit.p_stream_eventually")]
    check(row["status"] == "refuted" and
          row.get("engine") == SBY_ENGINE and
          row.get("escalated_from") == "unknown" and
          "native lasso audit: checked" in row["detail"] and
          "premise audit: all-premises-hold" in row["detail"],
          "the whole-design response-liveness counterexample has both audits")

    # AND THE ASSUMPTION THAT LANDS ON THE SAME INSTANCE IS STILL NOT A
    # CANDIDATE. `p_clear_not_streaming' is an assumption at `u_dut', so it is
    # `assume-only' and out of the escalation's reach -- being the design
    # entire does not turn a granted premise into an obligation.
    row = rows[(DUT, "sby_unit.p_clear_not_streaming")]
    check(row["status"] == "assume-only" and "sby escalation" not in row["detail"],
          "while the ASSUMPTION landing on that same whole-design instance is "
          "`assume-only' and was never escalated -- the two rulings meet here "
          "and the assumption one wins")

    whole = re.search(r"^sby escalation, whole-design landings.*?: (.*)$",
                      done.stderr, re.M)
    check(bool(whole) and whole.group(1).startswith("4 landing(s) considered"),
          "the run counts the whole-design cells apart from the rest, so the "
          "paper can quote them verbatim: "
          + (whole.group(1)[:60] if whole else "(no line)"))
    check(bool(whole) and "2 proved" in whole.group(1) and
          "2 refuted" in whole.group(1) and
          "0 refused as liveness" in whole.group(1) and
          "0 refused by the translator" in whole.group(1),
          "the four whole-design requests are decided by finite and response-liveness paths -- %s"
          % (whole.group(1)[:120] if whole else "(no line)"))

    # -- the split, printed ---------------------------------------------------
    split = re.search(r"^engine split: (.*)$", done.stderr, re.M)
    check(bool(split), "the run prints a per-engine split")
    check(bool(split) and "decided in-process" in split.group(1) and
          SBY_ENGINE in split.group(1),
          "with both engines named and counted apart -- never one merged "
          "number: %s" % (split.group(1)[:90] if split else ""))
    summary = re.search(r"^sby escalation: (.*)$", done.stderr, re.M)
    check(bool(summary) and "4 proved" in summary.group(1) and
          "4 refuted" in summary.group(1) and
          "0 refused as liveness" in summary.group(1) and
          "0 refused by the translator" in summary.group(1),
          "all eight eligible landings have hand-derived finite/liveness answers: %s"
          % (summary.group(1)[:110] if summary else "(no line)"))
    check(bool(summary) and "0 adapter failure(s)" in summary.group(1) and
          "0 still undecided" in summary.group(1),
          "and every considered landing ends in a named outcome -- nothing is "
          "silently absent from the count")
    fclosed = re.search(r"^liveness fail-closed: (.*)$", done.stderr, re.M)
    check(bool(fclosed) and "1 landing(s) refused" in fclosed.group(1),
          "the in-process pass is where the liveness refusal is counted now: "
          + (fclosed.group(1)[:70] if fclosed else "(no line)"))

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
        check(row["status"] == "proved" and row.get("engine") == SBY_ENGINE,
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

        empty_path = os.path.join(work, "empty_trace.vcd")
        open(empty_path, "w").write(trace([("1", "1")]))
        check(sby_engine.audit_premises({"traces": [empty_path]}, [],
                    compiled_empty=True)["outcome"] == "all-premises-hold",
              "known compiled empty premise set passes a zero-item audit")
        check(sby_engine.audit_premises({"traces": [empty_path]}, [])
                    ["outcome"] == "witnesses-absent-from-trace",
              "an empty witness list without compiled-empty evidence is refused")
        check(sby_engine.audit_premises({"traces": [empty_path]}, None,
                    compiled_empty=True)["outcome"] == "witnesses-absent-from-trace",
              "unknown witness metadata never passes the empty premise audit")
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

        # Liveness recurrence reduction has a second, independent audit: the
        # full encoded design state must repeat non-emptily on the native
        # counterexample lasso. Premise witnesses alone cannot certify a
        # finite prefix as a liveness counterexample.
        live_stage = {"mode": "prove", "depth": 5, "status": "FAIL",
                      "engine_detail": {},
                      "liveness_reduction": {"status": "compiled"},
                      "liveness_trace": {"status": "checked"}}
        check(sby_engine.map_verdict([live_stage], held, 600)[0] == "refuted",
              "a response-liveness refutation passes only with a checked full-state lasso and held premises")
        unchecked_live = dict(live_stage, liveness_trace={"status": "not-checked"})
        check(sby_engine.map_verdict([unchecked_live], held, 600)[0]
              == "refuted-unaudited",
              "premise witnesses cannot rescue a liveness failure without the native lasso audit")
        cpp_engine = open(os.path.join(ROOT, "src/prove/SbyEngine.cpp")).read()
        check('livenessAudit != "checked"' in cpp_engine and
              'answer.fields["liveness_audit"]' in cpp_engine,
              "and the C++ AdapterResult gate consumes liveness_audit independently of the premise audit")

        check(sby_engine.audit_premises(
                  {"traces": ["/nonexistent/trace.vcd"],
                   "engine_detail": {"basecase": "pass"}},
                  witnesses)["outcome"] == "not-a-basecase-failure",
              "a `mode prove' FAIL whose BASE CASE did not fail is not a "
              "shape this reader understands, and is not certified")
        check(sby_engine.map_verdict(
                  [{"mode": "prove", "depth": 5, "status": "FAIL",
                    "engine_detail": {"basecase": "pass"}}],
                  {"outcome": "not-a-basecase-failure", "checked": 0,
                   "violations": []}, 600)[0] == "refuted-unaudited",
              "and is reported unaudited rather than as a refutation")
        kept, set_aside = sby_engine.counterexample_traces(
            {"traces": ["/w/engine_0/trace.vcd", "/w/engine_0/trace_induct.vcd"]})
        check(kept == ["/w/engine_0/trace.vcd"] and
              set_aside == ["/w/engine_0/trace_induct.vcd"],
              "and the induction half's trace is set aside from the audit, "
              "because it is not a counterexample")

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
# I. the adapter resolves its own paths, asked directly
# ---------------------------------------------------------------------------


def relative_adapter():
    print("\n== I. the adapter, invoked directly with RELATIVE paths")
    # THE ADAPTER ON ITS OWN, with no veval in front of it.
    #
    # main.cpp absolutises `work_dir' and `product' before writing the request,
    # so every path the adapter sees through the tool is already absolute --
    # which means the tool's fix MASKS the adapter's. If sby_engine.py's own
    # `.resolve()' were deleted tomorrow, every section above would stay green
    # and the exit-125 shape would come back the first time anything else drove
    # the adapter. So this hands it the request the tool no longer writes.
    work = tempfile.mkdtemp(prefix="veval_sby_relreq_")
    try:
        products = os.path.join(work, "products")
        subprocess.run(
            [VEVAL, "transport", "--placement", "split", CORPUS, DESIGN, "--top", TOP, "--out", products],
            capture_output=True, text=True, timeout=3600, cwd=ROOT, check=True)
        product = os.path.join(products, "sby_acc_pe_spec.sv")
        check(os.path.exists(product), "a product to build the cell from")

        # RELATIVE, both of them, resolved against the cwd the adapter is run
        # in -- exactly what a caller that had not thought about it would pass.
        request = {
            "product": "products/sby_acc_pe_spec.sv",
            "instance": PE,
            "property": "sby_unit.p_clear_zeroes",
            "label": "p_clear_zeroes",
            "module": "sby_acc_pe",
            "work_dir": "cell",
            "design_files": [DESIGN],
            "include_paths": [],
            "defines": [],
            "systemverilog": True,
            "wall_limit_s": 600,
            "address_space_bytes": 0 if MACOS else 32 * 1024 ** 3,
            "engines": "smtbmc " + SBY_SOLVER,
            "oss_cad_bin": OSS_CAD_BIN,
            "stages": [["prove_d5", "prove", 5]],
        }
        with open(os.path.join(work, "request.json"), "w") as handle:
            json.dump(request, handle)

        done = subprocess.run(
            [sys.executable, ADAPTER, "cell", "--request", "request.json"],
            capture_output=True, text=True, timeout=3600, cwd=work)
        check(done.returncode == 0,
              "the adapter exits 0 when handed relative paths -- %s"
              % done.stderr[-200:])
        fields = dict(line.split("\t", 1)
                      for line in done.stdout.splitlines() if "\t" in line)
        check(fields.get("sby_verdict") == "proved-by-induction",
              "and reaches a real verdict: %s" % fields.get("sby_verdict"))

        record = json.load(open(os.path.join(work, "cell", "cell.json")))
        check(os.path.isabs(record["request"]["work_dir"]),
              "it RESOLVED the relative work_dir before deriving anything from "
              "it -- %s" % record["request"]["work_dir"])
        check(os.path.isabs(record["request"]["product"]),
              "and the relative product path too -- %s"
              % record["request"]["product"])
        stage = record["stages"][0]
        check(stage["returncode"] != 125,
              "so /usr/bin/time is given a path that exists and the stage does "
              "not exit 125 before yosys starts")
        check(stage["status"] == "PASS" and os.path.isdir(stage["work_dir"]),
              "and sby ran to a real status with a real work tree")
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# H. the path shapes -- the two defects the coral precommit run found
# ---------------------------------------------------------------------------

PATHS_CORPUS = os.path.join(ROOT, "test/tools/sby_paths_unit.sv")
PATHS_DESIGN = os.path.join(ROOT, "test/tools/sby_paths_design.v")
PE_A = "sby_paths_unit.u_dut.u_pe_a"
PE_B = "sby_paths_unit.u_dut.u_pe_b"


def paths():
    print("\n== H. the path shapes: a name that must be asked for, and a "
          "relative launch")
    # THE RUN IS THE TEST. Launched from a directory that is NOT the repo, with
    # a RELATIVE --log, exactly as `make run BENCH=coral-npu' launches it
    # (`--log log/coral-npu'). Every earlier section passes an absolute
    # tempdir, which is why every earlier section was green while the real run
    # decided nothing.
    where = tempfile.mkdtemp(prefix="veval_sby_relcwd_")
    try:
        cmd = [VEVAL, "transport", "--placement", "split", PATHS_CORPUS, PATHS_DESIGN,
               "--top", "sby_paths_unit", "--out", "relout", "--log", "rellog",
               "--prove", "--prove-timeout", "0.000000001", "--scout-bound", "0",
               "--escalate", "sby", *PROOF_BUDGET, *ESCALATION_BUDGET]
        done = subprocess.run(cmd, capture_output=True, text=True, timeout=3600,
                              cwd=where)
        check(done.returncode == 0,
              "the run completes from a foreign working directory with a "
              "relative --log")
        log = os.path.join(where, "rellog")
        rows = {(r["instance"], r["property"]): r
                for r in json.load(open(os.path.join(log, "verdicts.json")))["verdicts"]}

        # -- defect 1: the filename is asked of the writer -------------------
        products = os.path.join(log, "sby", "products")
        written = sorted(
            os.path.join(d, f)
            for d, _, names in os.walk(products) for f in names
            if f.endswith("_spec.sv"))
        check(len(written) == 3,
              "one product per escalated instance -- two instances of ONE "
              "module, so two renders in two directories, plus the "
              "whole-design instance the 2026-08-10 ruling added (%d)"
              % len(written))
        names = {os.path.basename(p) for p in written}
        check(names == {"acc_SbyPaths_leaf_spec.sv", "sby_paths_array_spec.sv"},
              "and the writer SANITISED the specialised module name into the "
              "filename -- %s" % sorted(names))
        # The exact reconstruction that failed on coral, spelt out: a caller
        # that rebuilds `<module>_spec.sv' looks for this and finds nothing.
        rebuilt = "acc$SbyPaths.leaf_spec.sv"
        check(rebuilt not in names,
              "so rebuilding the name as `<module>_spec.sv' would look for "
              "`%s', which does not exist -- the 229-row coral failure" % rebuilt)
        check(len({os.path.dirname(p) for p in written}) == 3,
              "and every instance renders into its OWN directory, so one cell "
              "can never be built from another instance's product")
        leafDirs = {os.path.dirname(p) for p in written
                    if os.path.basename(p) == "acc_SbyPaths_leaf_spec.sv"}
        check(len(leafDirs) == 2,
              "the two instances of the shared module in particular -- one "
              "name, two directories (%d)" % len(leafDirs))
        for row in rows.values():
            check("no product was written" not in row["detail"],
                  "no row reports `no product was written for this instance'"
                  if row is next(iter(rows.values())) else
                  "  ... and nor does %s @ %s"
                  % (row["property"].rsplit(".", 1)[-1], row["instance"].rsplit(".", 1)[-1]))

        # -- the answers, which are what tells the two instances apart -------
        a = rows[(PE_A, "sby_paths_unit.p_clear_zeroes_a")]
        check(a["status"] == "proved" and a.get("engine") == SBY_ENGINE,
              "p_clear_zeroes_a @ u_pe_a: escalated PROVED")
        b = rows[(PE_B, "sby_paths_unit.p_stream_sets_b")]
        check(b["status"] == "refuted" and b.get("engine") == SBY_ENGINE,
              "p_stream_sets_b @ u_pe_b: escalated REFUTED -- the OPPOSITE "
              "answer, from the other instance of the same module")
        check("premise audit: all-premises-hold" in b["detail"],
              "and its counterexample was audited, so a refutation still costs "
              "a premise check even here")

        # -- defect 2: the stages actually started ---------------------------
        cell = os.path.join(log, "sby", PE_A, "p_clear_zeroes_a")
        record = json.load(open(os.path.join(cell, "cell.json")))
        stages = record["stages"]
        check(all(s["returncode"] != 125 for s in stages),
              "not one stage exits 125 -- the shape every whole-chip coral "
              "cell had, /usr/bin/time dying on a path resolved twice")
        check(all(s["status"] in ("PASS", "FAIL", "UNKNOWN", "TIMEOUT")
                  for s in stages),
              "every stage returns a real sby status: %s"
              % [s["status"] for s in stages])
        check(all(os.path.isdir(s["work_dir"]) for s in stages),
              "and leaves a real sby work tree behind, so yosys was reached")
        check(all(s["wall_s"] > 0.05 for s in stages),
              "and took solver time rather than milliseconds: %ss"
              % [s["wall_s"] for s in stages])
        check(os.path.isabs(record["request"]["work_dir"]) and
              os.path.isabs(record["request"]["product"]),
              "the adapter resolved the cell and the product to ABSOLUTE paths "
              "before deriving anything from them")
        check(all(os.path.isabs(f) for f in record["request"]["design_files"]),
              "and the tool handed it absolute design files")

        # -- the audit reads the counterexample, not the induction half ------
        failing = json.load(open(os.path.join(
            log, "sby", PE_B, "p_stream_sets_b", "cell.json")))
        audit = failing["premise_audit"]
        check(audit["outcome"] == "all-premises-hold",
              "the refutation's audit passes")
        # THE INVARIANT, not the artefact count. Whether sby's induction half
        # gets far enough to dump its own VCD before the base case fails and
        # terminates it is a race -- this cell has produced both one trace and
        # two on the same machine. What is not a race is the SCOPE: whatever
        # sby leaves behind, an induction trace is never audited and a
        # counterexample trace always is. The rule itself is pinned on fixed
        # paths in section D.
        check(audit["traces_audited"] and
              all("induct" not in os.path.basename(f)
                  for f in audit["traces_audited"]),
              "and audited the base-case trace, which is what the verdict is "
              "about -- %d audited" % len(audit["traces_audited"]))
        check(all("induct" in os.path.basename(f)
                  for f in audit["traces_skipped"]),
              "and SET ASIDE nothing but induction traces (%d this run) -- sby "
              "labels that one `counterexample trace [induction]', but an "
              "induction half that did not close is not a counterexample and "
              "its initial state is free, so its witnesses read `x'"
              % len(audit["traces_skipped"]))
    finally:
        shutil.rmtree(where, ignore_errors=True)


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

        # Every cell the stub is handed, at BOTH instances: the leaf's three
        # safety unknowns plus its explicit response-liveness candidate, and
        # the four whole-design landings.
        # A whole-design cell gets no easier treatment than a leaf cell -- an
        # unaudited claim about the design entire is the one a table would be
        # most tempted to print, and it is refused identically.
        for instance, label in [(PE, name) for name in
                                ("p_clear_zeroes", "p_stream_sets", "p_hold_two",
                                 "p_stream_eventually")] + \
                               [(DUT, name) for name in
                                ("p_clear_zeroes", "p_stream_sets", "p_hold_two",
                                 "p_stream_eventually")]:
            row = rows[(instance, "sby_unit." + label)]
            check(row["status"] == "unknown",
                  "%s @ %s: the tool refuses a `refuted' the adapter did not "
                  "audit -- the row stays unknown"
                  % (label, instance.rsplit(".", 1)[-1]))
            check("NOT TRUSTED" in row["detail"],
                  "  and says so on the line rather than dropping it silently")
            check("premise audit: ABSENT" in row["detail"],
                  "  and names the reason: no audit was reported at all")
            if label == "p_stream_eventually":
                check("native lasso audit: ABSENT" in row["detail"],
                      "  and a liveness trace cannot pass on premises alone")
            check("engine" not in row and "escalated_from" not in row,
                  "  and claims no engine for an answer it did not take")

        summary = re.search(r"^sby escalation: (.*)$", done.stderr, re.M)
        check(bool(summary) and "8 refutation(s) WITHHELD" in summary.group(1),
              "and all eight are counted as WITHHELD, not as refutations: %s"
              % (summary.group(1)[:120] if summary else ""))
        whole = re.search(r"^sby escalation, whole-design landings.*?: (.*)$",
                          done.stderr, re.M)
        check(bool(whole) and "4 refutation(s) WITHHELD" in whole.group(1),
              "four of them on the whole design, counted apart: %s"
              % (whole.group(1)[:110] if whole else "(no line)"))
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
        check("escalating" not in done.stderr,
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
    paths()
    relative_adapter()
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
