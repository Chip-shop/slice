#!/usr/bin/env python3
"""Run one engine Job and write a Result -- SPEC-engine-adapter S2/S3.

    python3 scripts/engine_adapter.py run --job JOB.json [--engine NAME]
                                          [--work DIR]

Reads the Job, picks the backend (the Job's `engine.name', or --engine),
runs it, and writes `<work_dir>/result.json' -- and, when the engine produced
a counterexample, the raw trace references beside it.  THE EXIT CODE IS ABOUT
THE ADAPTER, NOT THE PROPERTY: 0 whenever a Result was written, whatever it
says.  A driver that reads verdicts out of exit codes is a driver that reads
`the engine crashed' as `the property is false'.

WHERE THE VOCABULARY IS DECIDED, and why here.  Each backend returns its own
words (scripts/engines/raw.py).  The single table below says what each word
is worth in the tool's vocabulary.  It lives in the driver rather than in the
backends for the reason src/prove/SbyEngine.cpp gives about the same
boundary: the thing being driven does not get to decide what its own answer
is worth.

EXECUTION STATUS AND LOGICAL VERDICT ARE TWO FIELDS (Astra R2, ruled at
checkpoint 1).  `outcome' says whether the run produced a judgment at all;
`verdict' is the judgment.  `unsupported', `error' and `not-run' are outcomes
with NO verdict -- they must not land in `unknown', because a ledger counting
unknowns is counting undecided OBLIGATIONS, and "this engine does not accept
this input" is not one.

SIX HARD RULES, ruled at checkpoint 1 and enforced below:

  1. `proved' requires an UNBOUNDED method, from the table in this file.
     Anything bounded is `bounded-clean' with its bound.
  2. `unsupported' / `error' / `not-run' never become a verdict.
  3. `refuted' requires the premise audit to have passed. A refutation whose
     audit did not pass keeps the engine's own words in `raw' and reports
     `unknown' -- the engine's result is not deleted, it is not published.
  4. A trace that will not normalize does not change the verdict.
  5. A solver that was asked for and not used is `unsupported', never a
     silent substitution.
  6. Job, Result, raw evidence and normalized trace bind to one attempt
     through job_id and work_dir; a re-run writes a new directory.
"""

import argparse
import importlib
import json
import os
import sys
import time

SCHEMA = "consflow-result/1"

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# THE UNBOUNDED METHODS. A `proved' may only be reported when the evidence
# names one of these. The list is short and explicit on purpose: a method
# missing from it is reported as bounded-clean, which is the safe direction,
# and adding one is a deliberate edit somebody reviews.
UNBOUNDED_METHODS = (
    "temporal induction",   # sby, `mode prove' through smtbmc
    "abc pdr",              # sby, PDR/IC3 -- unbounded, no smtbmc
    "k-induction",          # ebmc, `--k-induction' with a proof_via
    "induction",            # ebmc renders proof_via as `<k>-induction'
    "bdd",                  # ebmc, unbounded BDD engine
    "ic3",                  # ebmc, IC3
)


def unbounded(method):
    lowered = (method or "").lower()
    return any(name in lowered for name in UNBOUNDED_METHODS)


# ---------------------------------------------------------------------------
# the mapping table, one row per raw word each backend can produce
# ---------------------------------------------------------------------------
#
# (outcome, verdict, verdict_reason). `verdict` None means "no judgment".
# `PROVED*` and `bounded-clean*` are decided by the rules below rather than
# by a row, because both depend on the METHOD and not only on the word.
SBY_WORDS = {
    "refuted":                  ("decided", "refuted", None),
    "refuted-unaudited":        ("decided", "unknown", "inconclusive"),
    "DROPPED-PREMISE":          ("decided", "unknown", "inconclusive"),
    "refused-by-translator":    ("unsupported", None, None),
    "blocked":                  ("error", None, None),
    "timeout":                  ("decided", "unknown", "timeout"),
    "unknown-after-escalation": ("decided", "unknown", "inconclusive"),
    "not-run":                  ("not-run", None, None),
    "unsupported-solver":       ("unsupported", None, None),
    "adapter-error":            ("error", None, None),
    "adapter-timeout":          ("decided", "unknown", "timeout"),
    "no-verdict":               ("error", None, None),
}

EBMC_WORDS = {
    "REFUTED":            ("decided", "refuted", None),
    "REFUTED_WITH_BOUND": ("decided", "refuted", None),
    "UNSUPPORTED":        ("unsupported", None, None),
    "DISABLED":           ("not-run", None, None),
    "DROPPED":            ("decided", "unknown", "inconclusive"),
    "FAILURE":            ("error", None, None),
    "INCONCLUSIVE":       ("decided", "unknown", "inconclusive"),
    "UNKNOWN":            ("decided", "unknown", "inconclusive"),
    "ASSUMED":            ("error", None, None),   # the target is not a premise
    "adapter-error":      ("error", None, None),
    "adapter-timeout":    ("decided", "unknown", "timeout"),
    "unsupported-solver": ("unsupported", None, None),
    "no-verdict":         ("error", None, None),
}

# The fake backend (S5) speaks sby's vocabulary on purpose: it exists to
# exercise the DRIVER's handling of process failure, and giving it words of
# its own would exercise a table nothing else uses.
WORDS = {"sby": SBY_WORDS, "ebmc": EBMC_WORDS, "fake": SBY_WORDS}


def classify(engine, raw):
    """(outcome, verdict, verdict_reason, bound, method) from a RawOutcome."""
    status = raw.status
    method = (raw.extra or {}).get("method") or ""
    bound = (raw.extra or {}).get("bound")

    # RULE 1, for both backends: a proof is a proof only when the method is
    # unbounded. sby says `proved-by-induction' for every passing `mode
    # prove' stage and puts the method in the detail; ebmc says PROVED with a
    # `proof_via', and says `PROVED up to bound N' when it is bounded.
    if engine in ("sby", "fake") and status == "proved-by-induction":
        if unbounded(raw.detail) or unbounded(method):
            return "decided", "proved", None, None, raw.detail or method
        return ("decided", "bounded-clean", None, bound,
                raw.detail or method)
    if engine in ("sby", "fake") and status.startswith("bounded-clean-to-K="):
        return ("decided", "bounded-clean", None,
                int(status.split("=", 1)[1]), raw.detail)
    if engine == "ebmc" and status == "PROVED":
        if unbounded(method):
            return "decided", "proved", None, None, method
        # PROVED with no method named is not a proof this adapter will
        # report. Fail-closed: the safe direction is bounded.
        return ("decided", "bounded-clean", None, bound,
                method or "no method reported")
    if engine == "ebmc" and status == "PROVED_WITH_BOUND":
        return "decided", "bounded-clean", None, bound, method

    row = WORDS[engine].get(status)
    if row is None:
        return "error", None, None, None, method
    return row[0], row[1], row[2], bound, method


def apply_audit(engine, outcome, verdict, verdict_reason, raw):
    """RULE 3. A refutation stands on its premise audit, or it is not published."""
    if verdict != "refuted":
        return outcome, verdict, verdict_reason, None
    audit = raw.premise_audit or {"checked": False, "outcome": None}
    if audit.get("checked") and audit.get("outcome") == "all-premises-hold":
        return outcome, verdict, verdict_reason, None
    # The engine's own result is KEPT in `raw'; what is withheld is the
    # published verdict. "Nobody checked" and "the check failed" are the same
    # evidence here, and absence is the untrusted case by construction.
    return ("decided", "unknown", "inconclusive",
            "counterexample not published: premise audit %s"
            % (audit.get("outcome") or "absent"))


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    runner = sub.add_parser("run")
    runner.add_argument("--job", required=True)
    runner.add_argument("--engine", choices=("sby", "ebmc", "fake"))
    runner.add_argument("--work", help="override the Job's work_dir")
    runner.add_argument("--deadline-slack", type=float, default=120.0,
                        metavar="S",
                        help="seconds allowed on top of the engine budget for "
                             "elaboration, synthesis and writing files "
                             "(default 120)")
    args = parser.parse_args()

    with open(args.job) as handle:
        job = json.load(handle)
    if job.get("schema") != "consflow-job/1":
        raise SystemExit("not a consflow-job/1: %r" % job.get("schema"))

    engine = args.engine or job["engine"]["name"]
    work_dir = args.work or job["work_dir"]
    os.makedirs(work_dir, exist_ok=True)

    backend = importlib.import_module("engines." + engine)
    # THE ATTEMPT DEADLINE, and the slack in it. The engine's budget is for
    # SOLVING; a run also has to elaborate, synthesise and write files, and
    # those are not free -- src/prove/SbyEngine.cpp allows the same shape of
    # slack for the same reason. The ladder multiplies the solving half only:
    # the attempt budget itself is per attempt, not per stage (checkpoint 1
    # Q5), and the backend is passed the REMAINING time at each rung.
    rungs = max(1, len(job["engine"].get("ladder") or [1]))
    deadline = (time.time() + float(job["engine"]["timeout_s"]) * rungs +
                args.deadline_slack)
    started = time.time()
    raw = backend.run(job, deadline, work_dir)

    outcome, verdict, reason, bound, method = classify(engine, raw)
    outcome, verdict, reason, withheld = apply_audit(
        engine, outcome, verdict, reason, raw)

    result = {
        "schema": SCHEMA,
        "job_id": job["job_id"],
        "target": job["target"],
        "outcome": outcome,
        "verdict": verdict,
        "verdict_reason": reason,
        "outcome_reason": (withheld or (raw.detail if outcome != "decided"
                                        else None)),
        "bound": bound,
        "evidence": {"method": method or None,
                     "engine_words": raw.detail or None,
                     "stages": (raw.extra or {}).get("stage_records")},
        "engine": {
            "name": engine,
            "version": raw.engine_version or None,
            "requested_solver": raw.requested_solver,
            "effective_solver": raw.effective_solver,
            "solver_version": raw.solver_version or None,
            "solver_substituted": raw.solver_substituted,
            "command": raw.command,
        },
        "raw": {"backend_status": raw.status,
                "backend_detail": raw.detail or None,
                "adapter_status": raw.adapter_status,
                "record": raw.record_path,
                "logs": raw.log_paths},
        "attempt": {
            "started_at": raw.started_at,
            "finished_at": raw.finished_at,
            "elapsed_s": dict(raw.elapsed_s,
                              adapter=round(time.time() - started, 3)),
            "limits": dict(raw.limits,
                           adapter_deadline_s=round(deadline - started, 3),
                           deadline_slack_s=args.deadline_slack),
            "peak_memory": raw.peak_memory,
            "work_dir": work_dir,
        },
        "premise_audit": raw.premise_audit,
        "trace": {"raw": raw.trace_paths, "normalized": None, "reason": None},
    }

    # THE NORMALIZED TRACE, and RULE 4: a trace that will not convert does
    # not change the verdict. The result keeps the engine's answer and the
    # raw file, and `trace.normalized' is null with the reason beside it --
    # never a fabricated trace that a lifting stage would believe.
    if raw.trace_paths:
        from engines import trace as tracer
        normalized, why = tracer.normalize(job, raw.trace_paths[0])
        if normalized is None:
            result["trace"]["reason"] = why
        else:
            path = os.path.join(work_dir, "trace.json")
            with open(path, "w") as handle:
                json.dump(normalized, handle, indent=1)
            result["trace"]["normalized"] = path
            result["trace"]["liftable"] = normalized["liftable"]
            result["trace"]["liftable_reason"] = normalized["liftable_reason"]
    elif verdict == "refuted":
        result["trace"]["reason"] = "the backend reported no counterexample file"

    path = os.path.join(work_dir, "result.json")
    with open(path, "w") as handle:
        json.dump(result, handle, indent=1)
    print("%s\t%s\t%s" % (outcome, verdict, path))
    return 0


if __name__ == "__main__":
    sys.exit(main())
