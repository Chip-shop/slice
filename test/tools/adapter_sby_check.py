#!/usr/bin/env python3
"""Known answers for THE SBY BACKEND through the adapter -- S2, spec A2.

The corpus is test/tools/sby_unit.sv + sby_unit_design.v, whose header
hand-computes every answer below and whose shapes are copied off real RTL
(Agent.md rule 5): the accumulator of PLENA_systolic's `mx_default_pe.sv',
tiny-tpu's reset contract, coral's `RvvFrontEnd.sv' accept shape.  Four
obligations land at `sby_unit.u_dut.u_pe' and this suite drives all four
through Job -> adapter -> sby and checks the Result against those answers.

FIVE SECTIONS.

  A  safety and response-liveness decisions, with their actual methods.
  B  the evidence a Result has to carry: the command, the versions, the
     timestamps, the budget, the peak memory WITH ITS MEASURE, and log paths
     that point at files which exist.
  C  response liveness keeps its method and checked lasso in the Result;
     a bounded-clean recurrence prefix is never a proof of the source
     property, and a prefix trace is never a lasso.
  D  refutations stand on their premise audits, and the raw engine words
     survive into the Result whatever the adapter published.
  E  a solver this backend does not accept is REFUSED, not substituted.

SKIP IS NOT A PASS.  Without the OSS CAD Suite this suite exits non-zero
saying so, rather than reporting a green run for a backend nobody ran
(spec A2).

USAGE
-----
    python3 test/tools/adapter_sby_check.py
    OSS_CAD_BIN=~/.local/oss-cad-suite/bin python3 test/tools/adapter_sby_check.py
"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
OSS = os.environ.get("OSS_CAD_BIN",
                     os.path.expanduser("~/.local/oss-cad-suite/bin"))
GENERATOR = os.path.join(ROOT, "scripts", "consflow_jobs.py")
ADAPTER = os.path.join(ROOT, "scripts", "engine_adapter.py")
INSTANCE = "sby_unit.u_dut.u_pe"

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


def run(work):
    out = os.path.join(work, "out")
    log = os.path.join(work, "log")
    done = subprocess.run(
        [VEVAL, "transport",
         os.path.join(ROOT, "test/tools/sby_unit.sv"),
         os.path.join(ROOT, "test/tools/sby_unit_design.v"),
         "--top", "sby_unit", "--out", out, "--log", log],
        capture_output=True, text=True, timeout=900, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d:\n%s" % (done.returncode,
                                                   done.stderr[-3000:]))
    jobs = os.path.join(work, "jobs")
    done = subprocess.run(
        [sys.executable, GENERATOR, "--out", out, "--log", log,
         "--design", os.path.join(ROOT, "test/tools/sby_unit_design.v"),
         "--jobs", jobs, "--engine", "sby", "--solver", "boolector",
         "--timeout", "180",
         "--whole-design", "sby_unit.u_dut"],
        capture_output=True, text=True, timeout=300, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("generator exited %d:\n%s" % (done.returncode,
                                                       done.stderr[-3000:]))
    with open(os.path.join(jobs, "index.json")) as handle:
        index = json.load(handle)
    return {row["label"]: os.path.join(jobs, row["file"])
            for row in index["jobs"] if row["instance"] == INSTANCE}


def adapt(path, out, extra=()):
    environment = dict(os.environ, OSS_CAD_BIN=OSS)
    done = subprocess.run(
        [sys.executable, ADAPTER, "run", "--job", path, "--out", out]
        + list(extra),
        capture_output=True, text=True, timeout=900, cwd=ROOT, env=environment)
    if done.returncode != 0:
        raise SystemExit("adapter exited %d on %s:\n%s"
                         % (done.returncode, path, done.stderr[-3000:]))
    result = done.stdout.strip().split("\t")[-1]
    with open(result) as handle:
        return json.load(handle)


def main():
    # This suite inspects full exported waveforms and compiler diagnostics.
    os.environ['CONSFLOW_RETAIN_DEBUG'] = '1'
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    if not os.path.exists(os.path.join(OSS, "sby")):
        raise SystemExit(
            "no sby under %s -- this suite drives the REAL backend and will "
            "not report a pass for a backend nobody ran (spec A2). "
            "$OSS_CAD_BIN moves it." % OSS)

    with tempfile.TemporaryDirectory() as work:
        jobs = run(work)
        root = os.path.join(work, "root")
        check(sorted(jobs) == ["p_clear_zeroes", "p_hold_two",
                               "p_stream_eventually", "p_stream_sets"],
              "four Jobs at u_pe, the four sby_unit.sv hand-computes: %s"
              % sorted(jobs))
        results = {label: adapt(path, root)
                   for label, path in jobs.items()}
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from engines import verdict as verdicts
        from engines.raw import RawOutcome

        print("\n== A. completed safety and response-liveness answers (A2)")
        proved = results["p_clear_zeroes"]
        check(proved["outcome"] == "completed" and
              proved["verdict"] == "proved",
              "p_clear_zeroes: the clear arm has priority, so sby closes it "
              "unbounded -- outcome %s, verdict %s"
              % (proved["outcome"], proved["verdict"]))
        check(proved["evidence"]["method_token"] == "temporal-induction",
              "and the method is an audited token: %r"
              % proved["evidence"]["method_token"])
        check(proved["evidence"]["bound"]["value"] is None,
              "with no bound, because an unbounded proof does not have one")

        delayed = results["p_hold_two"]
        check(delayed["outcome"] == "completed" and
              delayed["verdict"] == "proved",
              "p_hold_two: both admitted response offsets are safe -- outcome "
              "%s, verdict %s" % (delayed["outcome"], delayed["verdict"]))
        check(delayed["evidence"]["method_token"] == "temporal-induction" and
              delayed["evidence"]["bound"]["value"] is None,
              "p_hold_two: the unbounded method is explicitly recorded: %r"
              % delayed["evidence"])

        refuted = results["p_stream_sets"]
        check(refuted["outcome"] == "completed" and
              refuted["verdict"] == "refuted",
              "p_stream_sets: the leaf sets the accumulator to `elem', which "
              "the boundary says nothing about -- outcome %s, verdict %s"
              % (refuted["outcome"], refuted["verdict"]))
        check(refuted["trace"]["raw"] and
              os.path.exists(refuted["trace"]["raw"][0]["path"]),
              "and it points at a counterexample file that exists: %s"
              % (refuted["trace"]["raw"][0]["path"]
                 if refuted["trace"]["raw"] else None))

        live_bad = results["p_stream_eventually"]
        check(live_bad["outcome"] == "completed" and
              live_bad["verdict"] == "refuted",
              "p_stream_eventually: an input stream can fail to produce an "
              "eventual response -- outcome %s, verdict %s"
              % (live_bad["outcome"], live_bad["verdict"]))
        live_stages = live_bad["timing"]["stages"]
        live_failures = [stage for stage in live_stages
                         if stage.get("status") == "FAIL"]
        check(len(live_failures) == 1 and
              live_failures[0].get("liveness_reduction", {}).get("status") ==
              "compiled" and
              live_failures[0]["liveness_reduction"].get("schema") ==
              "consflow-live2safety/1",
              "p_stream_eventually: a real full-state response-liveness "
              "reduction is recorded")
        loop = (live_failures[0].get("liveness_trace", {})
                if len(live_failures) == 1 else {})
        reduction = (live_failures[0].get("liveness_reduction", {})
                     if len(live_failures) == 1 else {})
        audit = reduction.get("audit_ref", {})
        loop_audit = loop.get("audit_ref", {})
        trace_path = loop.get("trace")
        if isinstance(trace_path, dict):
            trace_path = trace_path.get("path")
        check(loop.get("status") == "checked" and
              loop.get("kind") == "lasso" and
              isinstance(loop.get("loop_start"), int) and
              isinstance(loop.get("loop_end"), int) and
              loop["loop_start"] < loop["loop_end"] and
              loop.get("state_bits", 0) > 0 and
              loop.get("state_bits") == reduction.get("state_bits") and
              audit.get("path") and loop_audit.get("path") == audit.get("path")
              and os.path.exists(audit["path"]) and trace_path and
              os.path.exists(trace_path),
              "p_stream_eventually: the saved nonempty lasso is checked against "
              "the same full-state audit: %s" % loop)
        normalized_path = live_bad["trace"].get("normalized")
        # The default path must perform the same full-state lasso audit before
        # discarding the waveform; compact storage cannot weaken the verdict.
        os.environ.pop('CONSFLOW_RETAIN_DEBUG')
        compact_live = adapt(jobs['p_stream_eventually'], os.path.join(work, 'compact'))
        os.environ['CONSFLOW_RETAIN_DEBUG'] = '1'
        compact_loops = [s.get('liveness_trace', {}) for s in compact_live['timing']['stages']
                         if s.get('status') == 'FAIL']
        check(compact_live['verdict'] == live_bad['verdict'] and compact_loops and
              compact_loops[0].get('status') == 'checked' and
              compact_live['trace']['status'] == 'audited-not-retained' and
              compact_live['trace']['normalized'] is None,
              'compact liveness retains the checked lasso verdict without saving a waveform')
        normalized = {}
        if normalized_path and os.path.exists(normalized_path):
            with open(normalized_path) as handle:
                normalized = json.load(handle)
        live_evidence = (normalized.get("sampling", {})
                         .get("evidence", {}).get("liveness", {}))
        check(live_evidence.get("status") == "checked" and
              live_evidence.get("kind") == "lasso" and
              live_evidence.get("loop_start") == loop.get("loop_start") and
              live_evidence.get("loop_end") == loop.get("loop_end"),
              "p_stream_eventually: the Result's saved trace retains the same "
              "checked loop rather than flattening it to a prefix")

        print("\n== B. the evidence a Result carries")
        for label, result in (("p_clear_zeroes", proved),
                              ("p_stream_sets", refuted),
                              ("p_hold_two", delayed),
                              ("p_stream_eventually", live_bad)):
            check(result["toolchain"]["commands"] and
                  "sby_engine.py" in " ".join(
                      result["toolchain"]["commands"][0]),
                  "%s: the command that ran is recorded" % label)
            check("SBY v" in (result["toolchain"]["versions"]["engine"] or "")
                  and "Yosys" in
                  (result["toolchain"]["versions"]["engine"] or ""),
                  "%s: with the engine's own version strings" % label)
            check(result["config"]["requested"]["solver"] == "boolector" and
                  result["config"]["effective"]["solver"] == "boolector",
                  "%s: the solver asked for is the solver used" % label)
            timing = result["timing"]
            check(timing["started_utc"] and timing["finished_utc"],
                  "%s: start and finish are recorded" % label)
            check(timing["phases"] and timing["stages"],
                  "%s: the elapsed time is a BREAKDOWN, not one number: %s"
                  % (label, sorted(timing["phases"])))
            check(result["limits"]["memory_bytes"]["applied"].startswith(
                      "applied") and result["limits"]["wall_s"] == 180.0,
                  "%s: the budget says what it is the budget OF: %s"
                  % (label, result["limits"]))
            check(result["resources"]["peak_memory"]["measure"] ==
                  "max-single-process",
                  "%s: and the peak memory says which measure it is -- the "
                  "largest single process, not the sum over the tree"
                  % label)
            check(result["raw"]["record"] and
                  os.path.exists(result["raw"]["record"]),
                  "%s: the backend's own record exists" % label)
            check(result["raw"]["logs"] and
                  all(os.path.exists(p) for p in result["raw"]["logs"]),
                  "%s: and every log path points at a file" % label)
            check(result["identity"]["job_id"] and
                  result["identity"]["attempt_id"] in result["attempt_dir"],
                  "%s: the result is bound to its attempt directory" % label)

        print("\n== C. bounded recurrence is not a liveness verdict")
        live_prefix = RawOutcome(
            status="bounded-clean-to-K=8", detail="bounded recurrence only",
            extra={"stage_records": [{"stage": "bmc", "mode": "prove",
                                      "depth": 8, "status": "PASS",
                                      "engines": "smtbmc boolector",
                                      "engine_detail": {},
                                      "liveness_reduction": {
                                          "status": "compiled",
                                          "schema": "consflow-live2safety/1",
                                          "state_bits": 4,
                                          "audit_ref": {"path": "/tmp/audit"}}}]})
        live_decision = verdicts.decide("sby", live_prefix)
        check(live_decision.verdict == "unknown" and
              live_decision.bound["value"] is None,
              "a clean recurrence prefix is not promoted to a source-property "
              "verdict or bound")

        live_proof = RawOutcome(
            status="proved-by-induction", detail="induction closed",
            extra={"stage_records": [{"stage": "prove", "mode": "prove",
                                      "depth": 8, "status": "PASS",
                                      "engines": "smtbmc boolector",
                                      "engine_detail": {
                                          "induction_closed": True,
                                          "induction": "pass"},
                                      "liveness_reduction": {
                                          "status": "compiled",
                                          "schema": "consflow-live2safety/1",
                                          "state_bits": 4,
                                          "audit_ref": {"path": "/tmp/audit"}}}]})
        live_proof_decision = verdicts.decide("sby", live_proof)
        check(live_proof_decision.verdict == "proved" and
              live_proof_decision.method_token == "temporal-induction" and
              live_proof_decision.bound["value"] is None,
              "response liveness is proved only by an audited unbounded method "
              "on its compiled reduction")

        print("\n== D. refutations stand on their audits")
        check(refuted["evidence"]["raw_status"] == "refuted",
              "the backend's own word is kept beside the published one")
        # THE WITHHOLDING RULE, exercised on the mapping rather than by
        # breaking a corpus: an audit that did not pass turns the same raw
        # answer into an unknown, and the raw answer is not deleted.
        for audit in (None, {"checked": False, "outcome": None},
                      {"checked": True, "outcome": "premise-false-on-trace"}):
            raw = RawOutcome(status="refuted", detail="...",
                             premise_audit=audit,
                             extra={"stage_records": [
                                 {"stage": "s", "mode": "prove", "depth": 5,
                                  "status": "FAIL", "engines": "smtbmc boolector",
                                  "engine_detail": {}}]})
            decision = verdicts.decide("sby", raw)
            decision, withheld = verdicts.apply_audit(decision, raw)
            check(decision.verdict == "unknown" and
                  decision.verdict_reason == "inconclusive" and withheld,
                  "an audit that says %r withholds the refutation: %s"
                  % (audit, withheld))

        no_lasso = RawOutcome(
            status="refuted", detail="response recurrence hit",
            premise_audit={"checked": True, "outcome": "all-premises-hold"},
            extra={"stage_records": [{"stage": "bmc", "mode": "prove",
                                      "depth": 8, "status": "FAIL",
                                      "engines": "smtbmc boolector",
                                      "engine_detail": {},
                                      "liveness_reduction": {
                                          "status": "compiled",
                                          "schema": "consflow-live2safety/1",
                                          "state_bits": 4,
                                          "audit_ref": {"path": "/tmp/audit"}}}]})
        no_lasso_decision = verdicts.decide("sby", no_lasso)
        check(no_lasso_decision.verdict == "unknown",
              "a liveness refutation without a checked lasso is withheld even "
              "when its premise audit passed")

        print("\n== E. an unaccepted solver is refused, not substituted")
        with open(jobs["p_clear_zeroes"]) as handle:
            job = json.load(handle)
        job["engine"]["solver"] = "mathsat"
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import consflow_contract as contract
        job["job_id"] = contract.job_id(job)
        path = os.path.join(work, "mathsat-job.json")
        contract.atomic_write_json(path, job)
        result = adapt(path, root)
        check(result["outcome"] == "unsupported" and result["verdict"] is None,
              "asking for a solver sby does not accept is `unsupported' with "
              "no verdict: %s / %s" % (result["outcome"], result["verdict"]))
        check(result["toolchain"]["commands"] == [],
              "and nothing was run in its place")
        check("mathsat" in (result["reason"]["text"] or ""),
              "the reason names what was asked for: %r"
              % (result["reason"]["text"] or "")[:80])

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
