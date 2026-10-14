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
   6b  read the shared product and check that the Job describes IT --
       the target's label, sentence, premises, clock, reset and initial
       state, against what the file itself states
    7  check the (name, method, solver, ladder) combination

Everything from step 2 onward reaches the finalizer, so a malformed request
still leaves a Result somebody can locate: bad JSON is not a reason for a run
to vanish.  Before step 4 there is no lawful content identity, so `job_id' is
null -- and the attempt_id and the request hash are still there, because
inventing a plausible job_id would be worse than admitting there is none.

SIX HARD RULES, ruled at wave 1 checkpoint 1 and still enforced:

  1. `proved' requires an UNBOUNDED method, from the audited TOKEN table in
     scripts/engines/verdict.py. Anything bounded is `bounded-clean' with
     its bound.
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
import signal
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import consflow_contract as contract
import consflow_product as product_reader
from engines import Context
from engines import config as engine_config
from engines.attempt import (Budget, DeadlineExceeded, Supervisor,
                             WorkerFailed, now as mono, run_bounded)
from engines.raw import best_peak, peak_from_time_file
from engines import verdict as verdicts

SCHEMA = contract.RESULT_SCHEMA

# ---------------------------------------------------------------------------
# the finalizer
# ---------------------------------------------------------------------------

def utcnow():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Cancelled(Exception):
    """The attempt was cancelled from outside."""


def install_cancel_handler():
    """TERM means `stop this attempt and write what happened'.

    Raising from the handler is what makes it reach the finalizer: the
    adapter spends its time inside `proc.wait', and a flag nobody polls would
    be read only after the wait it was meant to interrupt had finished. The
    finalizer then reaps the session and writes a Result, so a cancelled
    attempt leaves a record rather than an empty directory and a solver.
    """

    def handler(number, frame):                    # noqa: ARG001
        raise Cancelled("signal %d" % number)

    for number in (signal.SIGTERM, signal.SIGINT):
        try:
            signal.signal(number, handler)
        except (ValueError, OSError):
            pass


class Attempt:
    """Everything the finalizer can report, filling in as the entry runs.

    Written as one object rather than a pile of locals because EVERY end path
    goes through `finish' -- success, refusal, timeout, a backend that raised
    -- and a field that is not known yet has to come out as null with a
    reason, not as a KeyError inside the error handler (spec §7).
    """

    def __init__(self, t0, attempt_id, attempt_dir, request_path,
                 cleanup_margin=2.0):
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
        self.raw = None
        self.phases = {}
        self.cleanup_margin = cleanup_margin
        # No total limit until the request says there is one. Never a default.
        self.budget = Budget(t0, None, cleanup_margin)
        self.supervisor = Supervisor(self.budget)
        self.effective = None
        self.tools = None
        # The verified facts about the product this attempt compiles. Set
        # once the manifest has been checked against the Job (review R9).
        self.product = None
        # The backend's running record, so a cancelled or raised attempt can
        # still report what it started (review R6).
        self.progress = {"commands": [], "logs": [], "time_files": [],
                         "stage_records": [], "limits": None}

    @property
    def budget_s(self):
        return self.budget.total_s

    def set_budget(self, total_s):
        self.budget = Budget(self.t0, total_s, self.cleanup_margin)
        self.supervisor.budget = self.budget

    def mark(self, phase, since):
        self.phases[phase] = round(mono() - since, 6)

    # -- the pieces of a Result/2, each honest when nothing ran -------------

    def _toolchain(self):
        raw = self.raw
        # The tool lookup is recorded even when nothing ran, because
        # "implemented, but this machine has no yices" is a fact about the
        # machine and the Result has to be able to say so (spec 5).
        paths = dict(self.tools or {})
        prefix = engine_config.default_oss_bin()
        if raw is None:
            return {"paths": paths, "versions": {}, "sha256": {},
                    "commands": [list(c) for c in self.progress["commands"]],
                    "path_prefix": prefix}
        commands = [record["command"]
                    for record in ((raw.extra or {}).get("stage_records") or [])
                    if record.get("command")]
        if not commands and raw.command:
            commands = [raw.command]
        return {
            "paths": paths,
            "versions": {"engine": raw.engine_version or None,
                         "solver": raw.solver_version or None},
            "sha256": (raw.extra or {}).get("tool_sha256", {}),
            "commands": commands,
            "path_prefix": prefix,
        }

    def _config(self):
        if self.job is None:
            return {"requested": None, "effective": None,
                    "defaults_applied": None}
        requested = dict(self.job["engine"])
        # The effective configuration is what the combination table resolved,
        # including the exact `[engines]' line or ebmc flag set and where each
        # program was found. It is never a rewrite of the request: a solver
        # this adapter would have to substitute is refused instead (R5).
        effective = self.effective if self.effective is not None \
            else dict(requested)
        return {"requested": requested, "effective": effective,
                "defaults_applied":
                    list(self.job["provenance"]["defaults_applied"])}

    def _premises(self):
        if self.product and self.product.get("verified"):
            claims = {}
            for entry in (self.job or {}).get("premises", []):
                if entry.get("label"):
                    claims[entry["label"]] = entry.get("evidence_ref")
            out = []
            for entry in self.product["verified_premises"]:
                row = dict(entry, verified_against_product=True)
                row["evidence_ref"] = claims.get(entry.get("label"))
                row["evidence_ref_source"] = "caller claim; the product does "\
                                             "not state it"
                out.append(row)
            return out
        return self.job["premises"] if self.job else None

    def _limits(self):
        # The backend's own record when it returned one; otherwise what it
        # noted before it was cancelled or raised. Only when NOTHING was
        # launched does this say so.
        raw_limits = ((self.raw.limits if self.raw else None) or
                      self.progress.get("limits") or {})
        launched = bool(self.raw or self.progress["commands"])
        memory = self.job["engine"]["memory_gb"] if self.job else None
        return {
            "memory_bytes": {
                "requested": (int(memory * 1024 ** 3)
                              if memory is not None else None),
                "applied": raw_limits.get(
                    "memory_applied",
                    "recorded-as-requested" if launched
                    else "not-applied: no engine was started"),
                "error": raw_limits.get("memory_error"),
            },
            # null and "not enabled" when the Job set no total limit. Never a
            # hidden 60 (spec §6.1).
            "wall_s": self.budget_s,
        }

    def _resources(self):
        peak = (self.raw.peak_memory if self.raw else None) or {}
        if not peak and self.progress["time_files"]:
            # The backend never returned, and the time files it left behind
            # are readable. A cancelled attempt that reached /usr/bin/time's
            # report has a peak, and wave 1 threw it away (review R6).
            peak = best_peak([peak_from_time_file(path)
                              for path in self.progress["time_files"]])
        value = peak.get("value_kb")
        launched = bool(self.raw or self.progress["commands"])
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
                    else ("not-measured: no engine was started" if not launched
                          else "not-measured: the backend reported no peak")),
            },
            "tree_rss": {"status": "not-measured"},
        }

    def finish(self, outcome, verdict=None, verdict_reason=None,
               code=None, text=None, evidence=None, trace=None,
               cleanup=None, stages=None):
        # EVERY END PATH REAPS. A Result written while a solver is still
        # running is a Result that describes an attempt that has not ended.
        self.supervisor.reap_all(self.budget.cleanup_deadline())
        finished = mono()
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
            "product": self.product,
            # BUILT FROM WHAT THE PRODUCT STATES, not from the Job's
            # account of it (review B1). The one field the product cannot
            # confirm -- `evidence_ref', which names where the RUN recorded a
            # discharge status -- is carried through and labelled as the
            # caller's claim.
            "premises": self._premises(),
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
                "stages": (stages if stages is not None
                           else self.progress["stage_records"]),
                "cleanup": cleanup or self.supervisor.summary(),
                "overrun": {
                    "seconds": overrun,
                    "reason": ("the attempt ran past its configured total limit"
                               if overrun else None),
                },
            },
            "limits": self._limits(),
            "resources": self._resources(),
            "raw": {"record": self.raw.record_path if self.raw else None,
                    "logs": (list(self.raw.log_paths) if self.raw
                             else list(self.progress["logs"]))},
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

def stage_timings(raw):
    """The per-rung records, whichever backend produced them."""
    return (raw.extra or {}).get("stage_records") or []


# ---------------------------------------------------------------------------

def run_command(args):
    t0 = mono()
    root = os.path.abspath(args.out)
    # Armed before anything else, so that a cancellation arriving in the
    # first millisecond is reported rather than killing the process silently.
    install_cancel_handler()

    # STEP 1-2. Before the request is even read, because a request that
    # cannot be read still has to leave a record somebody can find.
    try:
        os.makedirs(root, exist_ok=True)
        attempt_id, attempt_dir = contract.new_attempt_dir(root)
    except Cancelled as cancellation:
        sys.stderr.write(
            "NO RESULT WAS WRITTEN. The attempt was cancelled (%s) before an "
            "attempt directory existed, so there is nowhere to write one. "
            "Nothing was started.\n" % cancellation)
        return 2
    except (OSError, contract.ContractError) as failure:
        sys.stderr.write(
            "NO RESULT WAS WRITTEN. The output root %s could not be prepared: "
            "%s\n" % (root, failure))
        return 2

    state = Attempt(t0, attempt_id, attempt_dir, os.path.abspath(args.job),
                    args.cleanup_margin)
    # ONE PLACE WHERE EVERY PATH ENDS. Below this the attempt directory
    # exists, so there is nowhere left for an attempt to disappear to: a
    # cancellation arriving in the middle of validation, and a bug in this
    # file, both come out as a Result with a reason (spec 4, spec 7).
    try:
        return _attempt(state, args, root, attempt_dir)
    except Cancelled as cancellation:
        launched = bool(state.raw or state.progress["commands"])
        if launched:
            return report(state.finish(
                "completed", "unknown", "cancelled", code="cancelled",
                text="the attempt was cancelled (%s) after the engine "
                     "started; cleanup status is recorded" % cancellation))
        return report(state.finish(
            "not-run", code="cancelled-before-launch",
            text="the attempt was cancelled (%s) before any engine started"
                 % cancellation))
    except DeadlineExceeded as expiry:
        launched = bool(state.raw or state.progress["commands"])
        if launched:
            # Verification work HAD started and produced nothing usable.
            return report(state.finish(
                "completed", "unknown", "timeout", code="budget-exhausted",
                text=str(expiry)))
        return report(state.finish(
            "not-run", code="budget-gone-before-launch", text=str(expiry)))
    except contract.ContractError:
        raise
    except Exception as failure:                       # noqa: BLE001
        return report(state.finish(
            "error", code="adapter-failed",
            text="the adapter itself failed with %s: %s"
                 % (type(failure).__name__, failure)))


def _attempt(state, args, root, attempt_dir):
    t0 = state.t0
    since = mono()
    try:
        with open(args.job, "rb") as handle:
            raw_bytes = handle.read()
    except Cancelled:
        return report(state.finish(
            "not-run", code="cancelled-before-launch",
            text="the attempt was cancelled while the request was being read; "
                 "no engine was started"))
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
    since = mono()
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
    state.set_budget(job["engine"]["timeout_s"])

    # STEP 6. Use the run's shared inputs. File identities were recorded by
    # the generator; this stage checks availability, not a per-task archive.
    def snapshot():
        # THE KNOWN REFUSALS COME BACK AS VALUES, not as exceptions. A
        # worker's exception can only cross the pipe as text, and
        # `input-changed' and `snapshot-corrupted' are reasons a Result has
        # to name exactly.
        try:
            verified, view = contract.snapshot_inputs(
                job, root, attempt_dir, state.budget.checkpoint)
            return {"ok": True, "verified": verified, "view": view}
        except contract.SnapshotError as failure:
            return {"ok": False, "outcome": "error", "code": failure.code,
                    "text": failure.text}
        except contract.ContractError as failure:
            return {"ok": False, "outcome": "unsupported",
                    "code": "unsupported-reference", "text": str(failure)}

    since = mono()
    try:
        # Keep the existing deadline handling for filesystem availability.
        bound = run_bounded("snapshot", state.budget, snapshot)
        if not bound["ok"]:
            state.mark("snapshot", since)
            return report(state.finish(bound["outcome"], code=bound["code"],
                                       text=bound["text"]))
        verified, view = bound["verified"], bound["view"]
    except DeadlineExceeded as expiry:
        state.mark("snapshot", since)
        # THE BUDGET WENT WHILE THE INPUTS WERE BEING BOUND. No engine was
        # started, so nothing was attempted and there is nothing to be
        # unknown about (spec 4). The overrun is reported, not rounded away.
        return report(state.finish(
            "not-run", code="budget-gone-before-launch", text=str(expiry)))
    except Cancelled:
        state.mark("snapshot", since)
        # Cancelled during snapshotting: nothing was verified, so nothing was
        # attempted. not-run, with no verdict (spec 4).
        return report(state.finish(
            "not-run", code="cancelled-before-launch",
            text="the attempt was cancelled while inputs were being "
                 "bound; no engine was started"))
    state.mark("snapshot", since)
    state.verified_inputs = verified
    state.view = view
    contract.atomic_write_json(
        os.path.join(attempt_dir, "verified_inputs.json"), verified)

    # STEP 6b. THE JOB HAS TO DESCRIBE THE PRODUCT THIS ATTEMPT COMPILES
    # (review R9). Everything above establishes that the request is
    # well-formed and that its inputs are the bytes it claims. None of it
    # says the DESCRIPTION matches: a caller can keep the label, rewrite the
    # sentence, recompute job_id and get a self-consistent Job for a property
    # the product does not state. So the manifest is read from the
    # shared product -- the bytes the engine will read -- and compared
    # field by field before anything starts.
    since = mono()
    try:
        manifest = run_bounded(
            "manifest", state.budget,
            lambda: product_reader.manifest(view["product"],
                                            state.budget.checkpoint))
    except DeadlineExceeded as expiry:
        state.mark("manifest", since)
        return report(state.finish(
            "not-run", code="budget-gone-before-launch", text=str(expiry)))
    except Exception as failure:                       # noqa: BLE001
        state.mark("manifest", since)
        return report(state.finish(
            "error", code="product-unreadable",
            text="the product this attempt would compile could not be read: "
                 "%s: %s" % (type(failure).__name__, failure)))
    mismatches = product_reader.verify(job, manifest)
    state.mark("manifest", since)
    if mismatches:
        state.product = product_reader.summary(manifest, job["target"]["label"])
        state.product["verified"] = False
        return report(state.finish(
            "error", code="product-mismatch",
            text="the Job describes a different problem from the product it "
                 "names:\n%s" % contract.describe(mismatches)))
    state.product = product_reader.summary(manifest, job["target"]["label"])
    state.product["verified"] = True
    contract.atomic_write_json(os.path.join(attempt_dir, "product.json"),
                               state.product)

    # STEP 7. THE COMBINATION DECIDES WHAT RUNS (review R5). Acceptance is
    # decided by what this adapter implements; a program that is missing is a
    # separate answer, and neither is an execution failure.
    engine = job["engine"]["name"]
    refusal = engine_config.check_combination(job)
    state.tools = engine_config.tool_lookup(
        job, ebmc_binary=_ebmc_binary())
    if refusal is None:
        refusal = engine_config.missing_programs(state.tools)
    state.effective = engine_config.effective_engine(job, state.tools)
    if refusal is not None:
        outcome, code, text = refusal.as_tuple()
        return report(state.finish(outcome, code=code, text=text))

    # A total limit that is already gone before any engine starts is not-run:
    # nothing was attempted, so there is nothing to be unknown about
    # (spec 4, last paragraph).
    if state.budget.expired():
        return report(state.finish(
            "not-run", code="budget-gone-before-launch",
            text="the attempt's %.3fs limit was spent on reading, validating "
                 "and snapshotting; no engine was started"
                 % state.budget.total_s))

    backend = importlib.import_module("engines." + engine)
    work_dir = os.path.join(attempt_dir, "engine")
    context = Context(job, view, state.budget, state.supervisor, work_dir,
                      state.effective, state.tools,
                      control_path=os.path.join(attempt_dir, "control.json"))
    state.progress = context.progress
    since = mono()
    try:
        state.raw = backend.run(context)
    except Cancelled as cancellation:
        # THE VERIFICATION WORK HAD STARTED. An engine ran, produced no
        # evidence anybody can use, and was stopped: that is a completed
        # attempt reporting `unknown', not a program failure (spec 4, last
        # paragraph). Whatever it wrote is still in the attempt directory.
        state.mark("backend", since)
        return report(state.finish(
            "completed", "unknown", "cancelled",
            code="cancelled",
            text="the attempt was cancelled (%s) after the engine started; "
                 "cleanup status is recorded" % cancellation))
    except Exception as failure:                       # noqa: BLE001
        # The backend raising is an adapter-level error WITH a Result, not a
        # traceback and no record (review R4). Whatever the engine already
        # produced -- commands, logs, the reaping evidence -- is still in the
        # attempt directory and still referenced.
        state.mark("backend", since)
        return report(state.finish(
            "error", code="backend-raised",
            text="the %s backend raised %s: %s"
                 % (engine, type(failure).__name__, failure)))
    state.mark("backend", since)
    raw = state.raw

    # THE GRAMMAR DECIDES, not a substring (review R8). Each backend's output
    # is parsed into a status token and a method token first; the unbounded
    # table is a set of those tokens.
    decision = verdicts.decide(engine, raw)
    decision, withheld = verdicts.apply_audit(decision, raw)
    decision, after_deadline = verdicts.apply_deadline(decision, state.budget,
                                                       raw)
    outcome, verdict, reason = (decision.outcome, decision.verdict,
                                decision.verdict_reason)

    evidence = {
        "status_token": decision.status_token,
        "method_token": decision.method_token,
        "raw_status": raw.status,
        "raw_detail": raw.detail or None,
        "bound": decision.bound,
        "after_deadline": after_deadline,
    }

    # RULE 4: a trace that will not convert does not change the verdict.
    trace = {"raw": list(raw.trace_paths), "status": "no-trace"}
    if raw.trace_paths:
        since = mono()
        from engines import trace as tracer
        material = {"view": view, "attempt_id": state.attempt_id,
                    "record": raw.record_path,
                    "engine_version": raw.engine_version or None,
                    # The work deadline reaches into the normalizer too
                    # (review R10): a long trace is work, and the cleanup
                    # window is not for it.
                    "checkpoint": state.budget.checkpoint}
        try:
            normalized, why = run_bounded(
                "normalize", state.budget,
                lambda: tracer.normalize(job, raw.trace_paths[0], material))
        except DeadlineExceeded as expiry:
            normalized, why = None, "DeadlineExceeded: %s" % expiry
        except WorkerFailed as failure:
            normalized, why = None, "the normalizer did not return: %s" % failure
        except Cancelled:
            # RULE 4, under cancellation: a verdict that is already valid
            # stands, and the trace records what stopped it (spec 8).
            normalized, why = None, ("the attempt was cancelled while the "
                                     "trace was being normalized")
        state.mark("normalize", since)
        if normalized is None:
            # A VERDICT THAT WAS ALREADY VALID STANDS (spec 8). What is
            # recorded is that the trace did not finish, and why -- a
            # deadline reads the same way here as a malformed file does.
            trace["status"] = ("incomplete: stopped at the attempt's total "
                               "limit" if "DeadlineExceeded" in (why or "")
                               else "not-normalized")
            trace["reason"] = why
        else:
            broken = contract.validate_trace(normalized)
            if broken:
                # The adapter's own bug. A Trace that does not satisfy the
                # contract is not published as one.
                trace["status"] = "not-normalized"
                trace["reason"] = ("the normalizer produced a document that "
                                   "is not %s:\n%s"
                                   % (contract.TRACE_SCHEMA,
                                      contract.describe(broken)))
            else:
                path = os.path.join(attempt_dir, "trace.json")
                contract.atomic_write_json(path, normalized)
                trace["status"] = "normalized"
                trace["normalized"] = path
                trace["liftable"] = normalized["liftable"]
                trace["reason"] = "; ".join(
                    "%s: %s" % (name, row["evidence"])
                    for name, row in sorted(
                        normalized["liftable_conditions"].items())
                    if not row["ok"]) or None
    elif verdict == "refuted":
        trace["reason"] = "the backend reported no counterexample file"

    return report(state.finish(
        outcome, verdict, reason,
        code=decision.reason_code or (None if outcome == "completed"
                                      else raw.adapter_status),
        text=withheld or decision.reason_text
             or (raw.detail if outcome != "completed" else None),
        evidence=evidence, trace=trace, stages=stage_timings(raw)))


def report(finished):
    result, path = finished
    # Trace normalization, premise extraction and process cleanup have finished.
    # Later qualification/replay read Result, Job, product and trace; they do not
    # consume the solver's compiler intermediates. Keep failed attempts intact.
    if (result["outcome"] == "completed" and result["timing"]["cleanup"].get("status") in
            ("reaped", "not-needed: every process exited on its own")):
        from pathlib import Path
        import shutil
        engine = Path(path).parent / "engine"
        removed = 0
        errors = []
        for work in engine.glob("*.work"):
            for folder in (work / "model", work / "src"):
                if not folder.is_dir() or folder.is_symlink():
                    continue
                try:
                    removed += sum(p.stat().st_size for p in folder.rglob("*") if p.is_file())
                    shutil.rmtree(folder)
                except OSError as exc:
                    errors.append(str(exc))
        observed_design = engine / "observation-design.v"
        if observed_design.is_file():
            try:
                removed += observed_design.stat().st_size
                observed_design.unlink()
            except OSError as exc:
                errors.append(str(exc))
        print("solver scratch released: %d bytes%s" % (
            removed, "; " + "; ".join(errors) if errors else ""), file=sys.stderr)
    print("%s\t%s\t%s" % (result["outcome"], result["verdict"], path))
    return 0


def _ebmc_binary():
    from engines import ebmc
    return ebmc.BINARY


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
