#!/usr/bin/env python3
"""Run one engine Job and write a Result -- SPEC-engine-adapeter-wave2 D1/D2.

    python3 scripts/engine_adapter.py run --job JOB.json --out ROOT
                                          [--cleanup-margin S]

THE CALLER SAYS WHERE THE OUTPUT GOES, the Job says what to check.  There is
no `--engine' and no `--work': a Job's contents are the Job's contents (spec
§5), and a CLI flag that quietly overrode one would produce a run whose
job_id described a different problem than the one that ran.  Changing the
configuration means generating a new Job, which gets a new identity.

THE EXIT CODE IS ABOUT THE ADAPTER, NOT THE PROPERTY.  0 whenever a Result
was written, whatever it says; 2 when not even a Result could be written, and
then stderr says why.  A driver that reads verdicts out of exit codes is a
driver that reads `the engine crashed' as `the property is false'.

THE ENTRY ORDER, and why the attempt directory comes first (spec §4):

    1  t0 on the monotonic clock, before anything is read
    2  create ROOT/attempts/<attempt_id>/ exclusively; copy the request
       bytes in beside their SHA256
    3  parse, then validate against consflow-job/2
    4  recompute job_id over the body and compare it with the file's
    5  read timeout_s: null = no total deadline, a finite positive number
       = the one deadline, t0 + timeout_s
    6  snapshot every input and verify the copied bytes
    7  check the (name, method, solver, ladder) combination

Everything from step 2 onward reaches the finalizer, so a malformed request
still leaves a Result somebody can locate: bad JSON is not a reason for a run
to vanish.  Before step 4 there is no lawful content identity, so `job_id' is
null -- and the attempt_id and the request hash are still there, because
inventing a plausible job_id would be worse than admitting there is none.

SIX HARD RULES, ruled at wave 1 checkpoint 1 and still enforced:

  1. `proved' requires an UNBOUNDED method, from the table in this file.
     Anything bounded is `bounded-clean' with its bound.
  2. `unsupported', `error' and `not-run' never become a verdict.
  3. `refuted' requires the premise audit to have passed.
  4. A trace that will not normalize does not change the verdict.
  5. A solver that was asked for and not used is `unsupported', never a
     silent substitution.
  6. Job, Result, raw evidence and normalized trace bind to ONE attempt.

Rule 6 is the one wave 2 changes: the binding is job_id + attempt_id, and a
re-run cannot write into an earlier run's directory because the directory is
created exclusively and named after the attempt.
"""

import argparse
import importlib
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import consflow_contract as contract

SCHEMA = contract.RESULT_SCHEMA

# THE UNBOUNDED METHODS. A `proved' may only be reported when the evidence
# names one of these. U3 replaces this with a restricted grammar over parsed
# tokens (review R8); until then it stays as wave 1 left it, and the report
# says so rather than claiming the substring match is gone.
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
# (outcome, verdict, verdict_reason). `verdict' None means "no judgment".
# `completed' is wave 2's name for what wave 1 called `decided': it says an
# attempt produced a reportable logical state, NOT that the property was
# settled -- `unknown' is a perfectly ordinary thing for a completed attempt
# to report.
SBY_WORDS = {
    "refuted":                  ("completed", "refuted", None),
    "refuted-unaudited":        ("completed", "unknown", "inconclusive"),
    "DROPPED-PREMISE":          ("completed", "unknown", "inconclusive"),
    "refused-by-translator":    ("unsupported", None, None),
    "blocked":                  ("error", None, None),
    "timeout":                  ("completed", "unknown", "timeout"),
    "unknown-after-escalation": ("completed", "unknown", "inconclusive"),
    "not-run":                  ("not-run", None, None),
    "unsupported-solver":       ("unsupported", None, None),
    "adapter-error":            ("error", None, None),
    "adapter-timeout":          ("completed", "unknown", "timeout"),
    "no-verdict":               ("error", None, None),
}

EBMC_WORDS = {
    "REFUTED":            ("completed", "refuted", None),
    "REFUTED_WITH_BOUND": ("completed", "refuted", None),
    "UNSUPPORTED":        ("unsupported", None, None),
    "DISABLED":           ("not-run", None, None),
    "DROPPED":            ("completed", "unknown", "inconclusive"),
    "FAILURE":            ("error", None, None),
    "INCONCLUSIVE":       ("completed", "unknown", "inconclusive"),
    "UNKNOWN":            ("completed", "unknown", "inconclusive"),
    "ASSUMED":            ("error", None, None),   # the target is not a premise
    "adapter-error":      ("error", None, None),
    "adapter-timeout":    ("completed", "unknown", "timeout"),
    "unsupported-solver": ("unsupported", None, None),
    "no-verdict":         ("error", None, None),
}

# The fake backend speaks sby's vocabulary on purpose: it exists to exercise
# the DRIVER's handling of process failure, and giving it words of its own
# would exercise a table nothing else uses.
WORDS = {"sby": SBY_WORDS, "ebmc": EBMC_WORDS, "fake": SBY_WORDS}


def classify(engine, raw):
    """(outcome, verdict, verdict_reason, bound, method) from a RawOutcome."""
    status = raw.status
    method = (raw.extra or {}).get("method") or ""
    bound = (raw.extra or {}).get("bound")

    if engine in ("sby", "fake") and status == "proved-by-induction":
        if unbounded(raw.detail) or unbounded(method):
            return "completed", "proved", None, None, raw.detail or method
        return "completed", "bounded-clean", None, bound, raw.detail or method
    if engine in ("sby", "fake") and status.startswith("bounded-clean-to-K="):
        return ("completed", "bounded-clean", None,
                int(status.split("=", 1)[1]), raw.detail)
    if engine == "ebmc" and status == "PROVED":
        if unbounded(method):
            return "completed", "proved", None, None, method
        return ("completed", "bounded-clean", None, bound,
                method or "no method reported")
    if engine == "ebmc" and status == "PROVED_WITH_BOUND":
        return "completed", "bounded-clean", None, bound, method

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
    # The engine's own result is KEPT in `evidence'; what is withheld is the
    # published verdict. "Nobody checked" and "the check failed" are the same
    # evidence here, and absence is the untrusted case by construction.
    return ("completed", "unknown", "inconclusive",
            "counterexample not published: premise audit %s"
            % (audit.get("outcome") or "absent"))


# ---------------------------------------------------------------------------
# the finalizer
# ---------------------------------------------------------------------------

def utcnow():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Attempt:
    """Everything the finalizer can report, filling in as the entry runs.

    Written as one object rather than a pile of locals because EVERY end path
    goes through `finish' -- success, refusal, timeout, a backend that raised
    -- and a field that is not known yet has to come out as null with a
    reason, not as a KeyError inside the error handler (spec §7).
    """

    def __init__(self, t0, attempt_id, attempt_dir, request_path):
        self.t0 = t0
        self.started_utc = utcnow()
        self.attempt_id = attempt_id
        self.attempt_dir = attempt_dir
        self.request_path = request_path
        self.request_sha256 = None
        self.job = None
        self.job_id = None
        self.verified_inputs = None
        self.view = None
        self.deadline = None
        self.budget_s = None
        self.raw = None
        self.phases = {}
        self.cleanup_margin = 2.0

    def mark(self, phase, since):
        self.phases[phase] = round(time.monotonic() - since, 6)

    # -- the pieces of a Result/2, each honest when nothing ran -------------

    def _toolchain(self):
        raw = self.raw
        if raw is None:
            return {"paths": {}, "versions": {}, "sha256": {},
                    "commands": [], "path_prefix": None}
        return {
            "paths": (raw.extra or {}).get("tool_paths", {}),
            "versions": {"engine": raw.engine_version or None,
                         "solver": raw.solver_version or None},
            "sha256": (raw.extra or {}).get("tool_sha256", {}),
            "commands": [raw.command] if raw.command else [],
            "path_prefix": (raw.extra or {}).get("path_prefix"),
        }

    def _config(self):
        if self.job is None:
            return {"requested": None, "effective": None,
                    "defaults_applied": None}
        requested = dict(self.job["engine"])
        effective = dict(requested)
        if self.raw is not None:
            effective["solver"] = self.raw.effective_solver
        return {"requested": requested, "effective": effective,
                "defaults_applied":
                    list(self.job["provenance"]["defaults_applied"])}

    def _limits(self):
        raw_limits = (self.raw.limits if self.raw else None) or {}
        memory = self.job["engine"]["memory_gb"] if self.job else None
        return {
            "memory_bytes": {
                "requested": (int(memory * 1024 ** 3)
                              if memory is not None else None),
                "applied": raw_limits.get(
                    "memory_applied",
                    "recorded-as-requested" if self.raw
                    else "not-applied: no engine was started"),
                "error": raw_limits.get("memory_error"),
            },
            # null and "not enabled" when the Job set no total limit. Never a
            # hidden 60 (spec §6.1).
            "wall_s": self.budget_s,
        }

    def _resources(self):
        peak = (self.raw.peak_memory if self.raw else None) or {}
        value = peak.get("value_kb")
        return {
            "peak_memory": {
                # A measurement that failed writes its status, never a 0.
                "value_kb": value if isinstance(value, int) else None,
                "measure": peak.get("measure", "max-single-process"),
                "source": peak.get("source"),
                "time_file": peak.get("time_file"),
                "status": peak.get(
                    "status",
                    "measured" if isinstance(value, int)
                    else ("not-measured: no engine was started" if self.raw is None
                          else "not-measured: the backend reported no peak")),
            },
            "tree_rss": {"status": "not-measured"},
        }

    def finish(self, outcome, verdict=None, verdict_reason=None,
               code=None, text=None, evidence=None, trace=None,
               cleanup=None, stages=None):
        finished = time.monotonic()
        elapsed = round(finished - self.t0, 6)
        overrun = None
        if self.budget_s is not None and elapsed > self.budget_s:
            overrun = round(elapsed - self.budget_s, 6)
        evidence = dict({
            "status_token": None, "method_token": None, "raw_status": None,
            "raw_detail": None,
            "bound": {"value": None, "unit": None, "source": None},
            # null, not false: with no total budget there is nothing to be
            # after (spec §6.1).
            "after_deadline": None,
        }, **(evidence or {}))
        trace = dict({"raw": [], "normalized": None,
                      "status": "no-trace", "liftable": None, "reason": None},
                     **(trace or {}))
        result = {
            "schema": SCHEMA,
            "identity": {
                "job_id": self.job_id,
                "job_id_short": contract.short_id(self.job_id),
                "attempt_id": self.attempt_id,
            },
            "request": {"path": self.request_path,
                        "sha256": self.request_sha256},
            "verified_inputs": self.verified_inputs,
            "target": self.job["target"] if self.job else None,
            "premises": self.job["premises"] if self.job else None,
            "config": self._config(),
            "toolchain": self._toolchain(),
            "outcome": outcome,
            "verdict": verdict,
            "verdict_reason": verdict_reason,
            "reason": {"code": code, "text": text},
            "evidence": evidence,
            "timing": {
                "started_utc": self.started_utc,
                "finished_utc": utcnow(),
                "t0_monotonic": round(self.t0, 6),
                "budget_s": self.budget_s,
                "elapsed_s": elapsed,
                "phases": dict(self.phases),
                "stages": stages or [],
                "cleanup": cleanup or {
                    "s": None,
                    "status": "not-needed: no engine process was started"
                              if self.raw is None else "not-recorded: U2",
                    "reaped": None,
                },
                "overrun": {
                    "seconds": overrun,
                    "reason": ("the attempt ran past its configured total limit"
                               if overrun else None),
                },
            },
            "limits": self._limits(),
            "resources": self._resources(),
            "raw": {"record": self.raw.record_path if self.raw else None,
                    "logs": list(self.raw.log_paths) if self.raw else []},
            "trace": trace,
            "attempt_dir": self.attempt_dir,
        }
        broken = contract.validate_result(result)
        if broken:
            # The adapter's own bug, and it is not allowed to be quiet about
            # it: an invalid Result published as a valid one is a corrupt
            # ledger entry that reads like a finding.
            raise contract.ContractError(
                "the adapter assembled a Result that is not %s:\n%s"
                % (SCHEMA, contract.describe(broken)))
        path = os.path.join(self.attempt_dir, "result.json")
        contract.atomic_write_json(path, result)
        return result, path


# ---------------------------------------------------------------------------
# the bridge to the wave 1 backends
# ---------------------------------------------------------------------------

def legacy_job_view(job, view):
    """A wave 1 `design' block, built from the VERIFIED execution view.

    TEMPORARY, and removed in U2 when the backends read the execution view
    directly. It earns its place now because it is what binds the backends to
    the snapshot: every path a backend puts on a command line comes from
    `view', so editing the source tree while the engine runs cannot change
    what was compiled.
    """
    bridged = dict(job)
    bridged["design"] = {
        "product": {"path": view["product"], "top": job["target"]["top"]},
        "files": [{"path": path}
                  for path in (view["by_role"].get("design", []) +
                               view["by_role"].get("harness", []))],
        "include_paths": list(view["include_order"]),
        "defines": ["%s=%s" % (name, value) if value else name
                    for name, value in sorted(job["frontend"]["defines"].items())],
        "systemverilog": job["frontend"]["systemverilog"],
    }
    # The wave 1 helper reads three-element rungs. The stage cap is wave 2's
    # and lands in U2 with the rest of the budget protocol.
    bridged["engine"] = dict(job["engine"],
                             ladder=[list(rung[:3])
                                     for rung in job["engine"]["ladder"]])
    return bridged


def combination_error(job):
    """Step 7. The full table is U2's; this is the interface and the one
    restriction wave 1's helper actually imposes."""
    engine = job["engine"]
    if engine["name"] in ("sby", "fake") and engine["timeout_s"] is None:
        return ("no-total-limit",
                "this Job sets no total limit, and the wave 1 sby helper "
                "request interface requires one. The optional-deadline "
                "protocol lands in U2; no timeout is invented here.")
    return None


# ---------------------------------------------------------------------------

def run_command(args):
    t0 = time.monotonic()
    root = os.path.abspath(args.out)

    # STEP 1-2. Before the request is even read, because a request that
    # cannot be read still has to leave a record somebody can find.
    try:
        os.makedirs(root, exist_ok=True)
        attempt_id, attempt_dir = contract.new_attempt_dir(root)
    except (OSError, contract.ContractError) as failure:
        sys.stderr.write(
            "NO RESULT WAS WRITTEN. The output root %s could not be prepared: "
            "%s\n" % (root, failure))
        return 2

    state = Attempt(t0, attempt_id, attempt_dir, os.path.abspath(args.job))
    state.cleanup_margin = args.cleanup_margin

    since = time.monotonic()
    try:
        with open(args.job, "rb") as handle:
            raw_bytes = handle.read()
    except OSError as failure:
        state.mark("read", since)
        return report(state.finish(
            "error", code="request-unreadable",
            text="the request file could not be read: %s" % failure))
    state.request_sha256 = contract.sha256_bytes(raw_bytes)
    contract.atomic_write_bytes(
        os.path.join(attempt_dir, "request.json"), raw_bytes)
    contract.atomic_write_bytes(
        os.path.join(attempt_dir, "request.sha256"),
        ("%s  request.json\n" % state.request_sha256).encode("utf-8"))

    try:
        job = json.loads(raw_bytes.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as failure:
        state.mark("read", since)
        return report(state.finish(
            "error", code="bad-json",
            text="the request is not JSON this adapter can read: %s" % failure))
    state.mark("read", since)

    # STEP 3. Shape, types, enums, nullability and the cross-field
    # invariants, all from the contract module the generator used.
    since = time.monotonic()
    broken = contract.validate_job(job)
    state.mark("validate", since)
    if broken:
        unknown = any(e["path"] == "schema" for e in broken)
        return report(state.finish(
            "unsupported" if unknown else "error",
            code="unknown-version" if unknown else "contract-violation",
            text="the request does not satisfy %s:\n%s"
                 % (contract.JOB_SCHEMA, contract.describe(broken))))
    state.job = job

    # STEP 4. The identity in the file has to be the identity of the file.
    recomputed = contract.job_id(job)
    if recomputed != job["job_id"]:
        return report(state.finish(
            "error", code="identity-mismatch",
            text="the request carries job_id %s while its body hashes to %s; "
                 "it was edited after it was fingerprinted, and this adapter "
                 "will not run a problem under another problem's identity"
                 % (job["job_id"], recomputed)))
    state.job_id = recomputed

    # STEP 5. null = no total deadline. Nothing is invented.
    budget = job["engine"]["timeout_s"]
    if budget is not None:
        state.budget_s = float(budget)
        state.deadline = t0 + float(budget)

    # STEP 6. Bind every input to verified content.
    since = time.monotonic()
    try:
        verified, view = contract.snapshot_inputs(job, root, attempt_dir)
    except contract.SnapshotError as failure:
        state.mark("snapshot", since)
        return report(state.finish("error", code=failure.code,
                                   text=failure.text))
    except contract.ContractError as failure:
        state.mark("snapshot", since)
        return report(state.finish("unsupported", code="unsupported-reference",
                                   text=str(failure)))
    state.mark("snapshot", since)
    state.verified_inputs = verified
    state.view = view
    contract.atomic_write_json(
        os.path.join(attempt_dir, "verified_inputs.json"), verified)

    # STEP 7. The combination. The full table arrives in U2.
    refusal = combination_error(job)
    if refusal:
        return report(state.finish("unsupported", code=refusal[0],
                                   text=refusal[1]))

    engine = job["engine"]["name"]
    backend = importlib.import_module("engines." + engine)
    work_dir = os.path.join(attempt_dir, "engine")
    since = time.monotonic()
    try:
        state.raw = backend.run(legacy_job_view(job, view),
                                state.deadline, work_dir)
    except Exception as failure:                       # noqa: BLE001
        # The backend raising is an adapter-level error with a Result, not a
        # traceback and no record (review R4).
        state.mark("backend", since)
        return report(state.finish(
            "error", code="backend-raised",
            text="the %s backend raised %s: %s"
                 % (engine, type(failure).__name__, failure)))
    state.mark("backend", since)
    raw = state.raw

    outcome, verdict, reason, bound, method = classify(engine, raw)
    outcome, verdict, reason, withheld = apply_audit(
        engine, outcome, verdict, reason, raw)

    evidence = {
        "status_token": raw.status,
        "method_token": method or None,
        "raw_status": raw.status,
        "raw_detail": raw.detail or None,
        "bound": {"value": bound,
                  "unit": "engine-reported bound" if bound is not None else None,
                  "source": raw.detail or None if bound is not None else None},
    }

    # RULE 4: a trace that will not convert does not change the verdict.
    trace = {"raw": list(raw.trace_paths), "status": "no-trace"}
    if raw.trace_paths:
        since = time.monotonic()
        from engines import trace as tracer
        normalized, why = tracer.normalize(legacy_job_view(job, view),
                                           raw.trace_paths[0])
        state.mark("normalize", since)
        if normalized is None:
            trace["status"] = "not-normalized"
            trace["reason"] = why
        else:
            path = os.path.join(attempt_dir, "trace.json")
            contract.atomic_write_json(path, normalized)
            trace["status"] = "normalized"
            trace["normalized"] = path
            trace["liftable"] = normalized["liftable"]
            trace["reason"] = normalized["liftable_reason"]
    elif verdict == "refuted":
        trace["reason"] = "the backend reported no counterexample file"

    return report(state.finish(
        outcome, verdict, reason,
        code=None if outcome == "completed" else raw.adapter_status,
        text=withheld or (raw.detail if outcome != "completed" else None),
        evidence=evidence, trace=trace,
        stages=(raw.extra or {}).get("stage_records") or []))


def report(finished):
    result, path = finished
    print("%s\t%s\t%s" % (result["outcome"], result["verdict"], path))
    return 0


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    runner = sub.add_parser("run")
    runner.add_argument("--job", required=True)
    runner.add_argument("--out", required=True, metavar="ROOT",
                        help="where this attempt's directory and the shared "
                             "input snapshots go")
    runner.add_argument("--cleanup-margin", type=float, default=2.0,
                        metavar="S",
                        help="seconds allowed for termination, reaping and "
                             "writing the Result after the attempt ends "
                             "(default 2)")
    args = parser.parse_args()
    return run_command(args)


if __name__ == "__main__":
    sys.exit(main())
