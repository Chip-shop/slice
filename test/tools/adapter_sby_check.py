#!/usr/bin/env python3
"""Known answers for THE SBY BACKEND through the adapter -- S2, spec A2.

The corpus is test/tools/sby_unit.sv + sby_unit_design.v, whose header
hand-computes every answer below and whose shapes are copied off real RTL
(Agent.md rule 5): the accumulator of PLENA_systolic's `mx_default_pe.sv',
tiny-tpu's reset contract, coral's `RvvFrontEnd.sv' accept shape.  Four
obligations land at `sby_unit.u_dut.u_pe' and this suite drives all four
through Job -> adapter -> sby and checks the Result against those answers.

FIVE SECTIONS.

  A  the two DECIDED answers: one proved, one refuted.  These are A2.
  B  the evidence a Result has to carry: the command, the versions, the
     timestamps, the budget, the peak memory WITH ITS MEASURE, and log paths
     that point at files which exist.
  C  the two NON-VERDICTS.  A shape the translator refuses is `unsupported'
     with NO verdict -- it must not land in `unknown', because a ledger
     counting unknowns is counting undecided obligations and "this engine
     does not accept this input" is not one (Astra R2).
  D  the refutation stands on its premise audit, and the raw engine words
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
         "--work", os.path.join(work, "attempts"), "--jobs", jobs,
         "--engine", "sby", "--solver", "boolector",
         "--whole-design", "sby_unit.u_dut"],
        capture_output=True, text=True, timeout=300, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("generator exited %d:\n%s" % (done.returncode,
                                                       done.stderr[-3000:]))
    with open(os.path.join(jobs, "index.json")) as handle:
        index = json.load(handle)
    return {row["label"]: os.path.join(jobs, row["file"])
            for row in index["jobs"] if row["instance"] == INSTANCE}


def adapt(path, extra=()):
    environment = dict(os.environ, OSS_CAD_BIN=OSS)
    done = subprocess.run(
        [sys.executable, ADAPTER, "run", "--job", path] + list(extra),
        capture_output=True, text=True, timeout=900, cwd=ROOT, env=environment)
    if done.returncode != 0:
        raise SystemExit("adapter exited %d on %s:\n%s"
                         % (done.returncode, path, done.stderr[-3000:]))
    result = done.stdout.strip().split("\t")[-1]
    with open(result) as handle:
        return json.load(handle)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    if not os.path.exists(os.path.join(OSS, "sby")):
        raise SystemExit(
            "no sby under %s -- this suite drives the REAL backend and will "
            "not report a pass for a backend nobody ran (spec A2). "
            "$OSS_CAD_BIN moves it." % OSS)

    with tempfile.TemporaryDirectory() as work:
        jobs = run(work)
        check(sorted(jobs) == ["p_clear_zeroes", "p_hold_two",
                               "p_stream_eventually", "p_stream_sets"],
              "four Jobs at u_pe, the four sby_unit.sv hand-computes: %s"
              % sorted(jobs))
        results = {label: adapt(path) for label, path in jobs.items()}

        print("\n== A. the two decided answers (A2)")
        proved = results["p_clear_zeroes"]
        check(proved["outcome"] == "decided" and proved["verdict"] == "proved",
              "p_clear_zeroes: the clear arm has priority, so sby closes it "
              "unbounded -- outcome %s, verdict %s"
              % (proved["outcome"], proved["verdict"]))
        check("temporal induction" in (proved["evidence"]["method"] or ""),
              "and the method is named: %r" % proved["evidence"]["method"])
        check(proved["bound"] is None,
              "with no bound, because an unbounded proof does not have one")

        refuted = results["p_stream_sets"]
        check(refuted["outcome"] == "decided" and
              refuted["verdict"] == "refuted",
              "p_stream_sets: the leaf sets the accumulator to `elem', which "
              "the boundary says nothing about -- outcome %s, verdict %s"
              % (refuted["outcome"], refuted["verdict"]))
        check(refuted["trace"]["raw"] and
              os.path.exists(refuted["trace"]["raw"][0]["path"]),
              "and it points at a counterexample file that exists: %s"
              % (refuted["trace"]["raw"][0]["path"]
                 if refuted["trace"]["raw"] else None))

        print("\n== B. the evidence a Result carries")
        for label, result in (("p_clear_zeroes", proved),
                              ("p_stream_sets", refuted)):
            engine = result["engine"]
            check(engine["command"] and "sby_engine.py" in " ".join(
                      engine["command"]),
                  "%s: the command that ran is recorded" % label)
            check("SBY v" in (engine["version"] or "") and
                  "Yosys" in (engine["version"] or ""),
                  "%s: with the engine's own version strings" % label)
            check(engine["requested_solver"] == "boolector" and
                  engine["effective_solver"] == "boolector" and
                  engine["solver_substituted"] is False,
                  "%s: the solver asked for is the solver used" % label)
            attempt = result["attempt"]
            check(attempt["started_at"] and attempt["finished_at"],
                  "%s: start and finish are recorded" % label)
            check(attempt["elapsed_s"].get("stages") is not None and
                  "total" in attempt["elapsed_s"],
                  "%s: the elapsed time is a BREAKDOWN, not one number: %s"
                  % (label, sorted(attempt["elapsed_s"])))
            check(attempt["limits"]["wall_scope"] == "attempt" and
                  attempt["limits"]["memory_scope"].startswith("per-process"),
                  "%s: the budget says what it is the budget OF: %s"
                  % (label, attempt["limits"]))
            check(attempt["peak_memory"]["measure"] == "max-single-process",
                  "%s: and the peak memory says which measure it is -- the "
                  "largest single process, not the sum over the tree"
                  % label)
            check(result["raw"]["record"] and
                  os.path.exists(result["raw"]["record"]),
                  "%s: the backend's own record exists" % label)
            check(result["raw"]["logs"] and
                  all(os.path.exists(p) for p in result["raw"]["logs"]),
                  "%s: and every log path points at a file" % label)
            check(result["job_id"] in attempt["work_dir"],
                  "%s: the result is bound to its attempt directory" % label)

        print("\n== C. the two non-verdicts (Astra R2)")
        for label, quote in (("p_hold_two", "##"),
                             ("p_stream_eventually", "s_eventually")):
            result = results[label]
            check(result["outcome"] == "unsupported",
                  "%s: outcome is `unsupported' -- the translator refused the "
                  "shape" % label)
            check(result["verdict"] is None,
                  "%s: and there is NO verdict; it must not be counted as an "
                  "undecided obligation" % label)
            check(quote in (result["outcome_reason"] or ""),
                  "%s: the refusal quotes the construct by name: %r"
                  % (label, result["outcome_reason"]))
            check(result["raw"]["backend_status"] == "refused-by-translator",
                  "%s: and the backend's own word survives in `raw'" % label)

        print("\n== D. the refutation stands on its audit")
        check(refuted["premise_audit"] == {"checked": True,
                                           "outcome": "all-premises-hold"},
              "the premise audit ran and passed: %s"
              % refuted["premise_audit"])
        check(refuted["raw"]["backend_status"] == "refuted",
              "and the backend's own word is kept beside the published one")
        # THE WITHHOLDING RULE, exercised on the mapping rather than by
        # breaking a corpus: an audit that did not pass turns the same raw
        # answer into an unknown, and the raw answer is not deleted.
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import engine_adapter
        from engines.raw import RawOutcome
        for audit in (None, {"checked": False, "outcome": None},
                      {"checked": True, "outcome": "premise-false-on-trace"}):
            raw = RawOutcome(status="refuted", detail="…", premise_audit=audit)
            outcome, verdict, reason, withheld = engine_adapter.apply_audit(
                "sby", "decided", "refuted", None, raw)
            check(verdict == "unknown" and reason == "inconclusive" and
                  withheld,
                  "an audit that says %r withholds the refutation: %s"
                  % (audit, withheld))

        print("\n== E. an unaccepted solver is refused, not substituted")
        with open(jobs["p_clear_zeroes"]) as handle:
            job = json.load(handle)
        job["engine"]["solver"] = "mathsat"
        job["work_dir"] = os.path.join(work, "mathsat")
        path = os.path.join(work, "mathsat-job.json")
        with open(path, "w") as handle:
            json.dump(job, handle)
        result = adapt(path)
        check(result["outcome"] == "unsupported" and result["verdict"] is None,
              "asking for a solver sby does not accept is `unsupported' with "
              "no verdict: %s / %s" % (result["outcome"], result["verdict"]))
        check(result["engine"]["solver_substituted"] is False and
              result["engine"]["effective_solver"] is None,
              "and nothing was run in its place")
        check("mathsat" in (result["outcome_reason"] or ""),
              "the reason names what was asked for: %r"
              % result["outcome_reason"])

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
