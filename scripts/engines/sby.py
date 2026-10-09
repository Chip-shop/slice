"""The sby backend: a Job, translated into scripts/sby_engine.py's request.

WRAPPED, NOT REWRITTEN.  sby_engine.py owns the translation into the yosys
subset, the sby invocation, the VCD read-back and the premise audit.  Those
are a soundness surface with known answers pinned on them
(test/tools/sby_check.py, 151 checks), and its own header says why they live
there rather than in a driver: "a rule that lives in the thing being driven is
a rule the driver can be talked out of".  This file builds a request and reads
the flat `key<TAB>value' block back.  It contains no second translator.

WHAT WAVE 2 CHANGED HERE.

  * The helper is started by the attempt's SUPERVISOR with
    `start_new_session=True', so it leads the session and every descendant --
    /usr/bin/time, sby, both yosys-smtbmc processes, both solvers -- carries
    its session id.  Cancelling scans /proc for that id.  Wave 1 used a plain
    `subprocess.run' and, on the timeout branch, returned without killing
    anything at all (review R2).
  * The budget is not passed as one static number any more.  The adapter
    writes a control file with an absolute deadline on CLOCK_MONOTONIC and
    the helper asks what is left before EVERY rung (review R1).
  * Every return path carries limits, the time-file reference and either a
    measured peak or a stated reason there is none (review R6).
  * The `[engines]' line comes from `engine.method' and `engine.solver'
    through the combination table, not from a string in the solver field
    (review R5).
"""

import json
import os
import time

from . import config
from .attempt import now as mono
from .raw import RawOutcome, best_peak, limits_record, peak_from_time_file

HELPER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      "sby_engine.py")


def _iso(when):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when))


def version(oss_bin):
    out = {}
    import subprocess
    for tool, args in (("sby", ["--version"]), ("yosys", ["-V"])):
        path = os.path.join(oss_bin, tool)
        try:
            done = subprocess.run([path] + args, capture_output=True,
                                  text=True, timeout=60)
            out[tool] = (done.stdout or done.stderr).strip().splitlines()[0]
        except Exception as exc:                       # noqa: BLE001
            out[tool] = "unavailable: %s" % exc
    return out


def write_control(path, budget):
    """The one window both processes read. Absolute instants, not durations.

    The cleanup deadline is NOT latched here: work has not stopped yet, and a
    window that starts when the file is written is a window the solver spends
    (review R10). Until `request_stop', the helper only learns the work
    deadline and how long the margin will be when it comes.
    """
    document = {
        "deadline_monotonic": budget.deadline,
        "cleanup_deadline_monotonic": None,
        # The instant a stage-level cleanup may not run past, so the helper
        # derives its own window from the SAME absolute numbers rather than
        # starting a fresh `now + margin' of its own (review B2.2).
        "cleanup_margin_s": budget.cleanup_margin_s,
        "stop": False,
    }
    with open(path, "w") as handle:
        json.dump(document, handle, indent=1)
    return document


def request_stop(path, budget):
    """Tell the helper to stop, and by when. Written before the signal."""
    try:
        with open(path) as handle:
            document = json.load(handle)
    except (OSError, ValueError):
        document = {}
    document["stop"] = True
    # LATCHED HERE, at the instant work stops. Both processes then reap
    # against the same absolute instant, and neither restarts it.
    document["cleanup_deadline_monotonic"] = budget.begin_cleanup()
    with open(path, "w") as handle:
        json.dump(document, handle, indent=1)
    return document["cleanup_deadline_monotonic"]


def _stage_peaks(cell):
    records = []
    preprocessing = ((cell.get("observations") or {}).get("preprocess") or
                     cell.get("observation_preprocess") or {})
    times = [row.get("time_file") for row in preprocessing.get("phases", [])]
    if preprocessing.get("time_file"):
        times.append(preprocessing["time_file"])
    for time_file in filter(None, times):
        records.append(peak_from_time_file(time_file, "observation preprocessing: /usr/bin/time -v"))
    for stage in cell.get("stages", []):
        time_file = stage.get("time_file")
        if time_file is None and stage.get("stdout"):
            time_file = stage["stdout"].rsplit(".stdout", 1)[0] + ".time"
        record = peak_from_time_file(time_file)
        if record["value_kb"] is None and stage.get("peak_rss_kb"):
            record["value_kb"] = stage["peak_rss_kb"]
            record["status"] = "measured"
        records.append(record)
    return records


def _stage_records(cell):
    keys = ("stage", "mode", "depth", "status", "engines", "wall_limit_s",
            "sby_timeout_s", "remaining_at_start_s", "wall_s", "solving_s",
            "cleanup_s", "reason", "reaped", "engine_detail")
    rows = []
    for stage in cell.get("stages", []):
        row = {key: stage.get(key) for key in keys}
        for key in ("liveness_reduction", "liveness_trace"):
            if key in stage:
                row[key] = stage[key]
        rows.append(row)
    return rows


def _read_cell(path):
    if path and os.path.exists(path):
        try:
            with open(path) as handle:
                return json.load(handle)
        except (OSError, ValueError):
            return {}
    return {}


def run(context):
    started = time.time()
    job, engine = context.job, context.engine
    oss_bin = config.default_oss_bin()
    memory_bytes = context.memory_bytes()
    os.makedirs(context.work_dir, exist_ok=True)

    line = context.effective.get("engines_line")
    if line is None:
        # REFUSED, NOT SUBSTITUTED. The combination table already accepted
        # this Job, so reaching here means the table and this file disagree,
        # which is a bug rather than a configuration.
        return RawOutcome(
            status="unsupported-solver",
            detail="no [engines] line for method %r with solver %r"
                   % (engine["method"], engine["solver"]),
            requested_solver=engine["solver"], effective_solver=None,
            started_at=_iso(started), finished_at=_iso(time.time()),
            elapsed_s={"prepare": 0.0, "total": 0.0},
            limits=limits_record(memory_bytes, "not-applied: no engine was "
                                               "started"),
            peak_memory=peak_from_time_file(None))

    control_path = context.control_path or os.path.join(context.work_dir,
                                                        "control.json")
    write_control(control_path, context.budget)

    request = {
        "product": context.view["product"],
        "instance": job["target"]["instance"],
        "property": job["target"]["source_entry"],
        "label": job["target"]["label"],
        "module": job["target"]["module"],
        "work_dir": context.work_dir,
        "design_files": (context.view["by_role"].get("design", []) +
                         context.view["by_role"].get("harness", [])),
        "include_paths": list(context.view["include_order"]),
        "defines": ["%s=%s" % (name, value) if value else name
                    for name, value in
                    sorted(job["frontend"]["defines"].items())],
        "systemverilog": job["frontend"]["systemverilog"],
        # NOT SENT UNDER SUPERVISION (review B2.3). `int(timeout_s)' turned
        # a 0.4-second total limit into a cap of 0 and a 2.5-second one into
        # 2, and the helper took the minimum of it and the real remaining
        # time -- so the integer, which is neither the Job's stage cap nor
        # the live remaining time, silently won. The only total limit the
        # helper reads is the absolute deadline in the control file.
        "wall_limit_s": None,
        "address_space_bytes": memory_bytes or 0,
        "oss_cad_bin": oss_bin,
        "engines": line,
        "stages": [list(rung) for rung in engine["ladder"]],
        "job_id": job["job_id"],
        # The optional typed $unit bridge binds to this exact validated Job.
        "job": job,
        # THE HELPER IS NOT ITS OWN OWNER any more (review R2).
        "supervised": True,
        "control": control_path,
        "cleanup_margin_s": context.budget.cleanup_margin_s,
    }
    request_path = os.path.join(context.work_dir, "request.json")
    with open(request_path, "w") as handle:
        json.dump(request, handle, indent=1)
    prepared = time.time()
    record_path = os.path.join(context.work_dir, "cell.json")

    command = [os.environ.get("PYTHON", "python3"), HELPER,
               "cell", "--request", request_path]
    stdout_path = os.path.join(context.work_dir, "helper.stdout")
    stderr_path = os.path.join(context.work_dir, "helper.stderr")

    # Files rather than pipes: the helper's output is evidence that has to
    # survive a cancellation, and a pipe nobody is draining is a deadlock
    # waiting for a long ladder.
    limits = limits_record(
        memory_bytes,
        "applied: RLIMIT_AS on every engine process"
        if memory_bytes else "not-applied: the Job set no memory limit")
    limits["wall_s"] = engine["timeout_s"]
    limits["wall_scope"] = "attempt"
    context.note_launch(command, log=stdout_path, limits=limits)
    # The helper names each rung's time file after the rung, so they can be
    # registered before it starts. A cancelled attempt then reports whether
    # /usr/bin/time got as far as writing its report, instead of a blanket
    # "the backend reported no peak".
    context.progress["time_files"] = [
        os.path.join(context.work_dir, "%s.time" % rung[0])
        for rung in engine["ladder"]]

    with open(stdout_path, "w") as out, open(stderr_path, "w") as err:
        proc = context.supervisor.spawn(command, stdout=out, stderr=err,
                                        cwd=os.path.dirname(HELPER))
        # THE WAIT ENDS AT THE WORK DEADLINE (review R10). Wave 2's first
        # cut waited `remaining + cleanup_margin', so the margin -- which
        # the spec reserves for TERM, KILL, reaping and the minimum Result
        # write -- was handed to the solver before anybody asked it to stop.
        # The helper's own room to write its cell record comes out of the
        # cleanup window that `request_stop' latches below, which is what
        # that window is for.
        returncode, timed_out = context.supervisor.wait(
            proc, context.budget.remaining())

    reaped = None
    if timed_out:
        deadline = request_stop(control_path, context.budget)
        reaped = context.supervisor.cancel(proc, deadline)

    cell = _read_cell(record_path)
    peaks = _stage_peaks(cell)
    if not peaks:
        # No stage record at all -- the helper died before writing one. The
        # rung time files were registered before the launch, so the Result
        # can still say whether /usr/bin/time got as far as its report
        # instead of falling back to "no peak" with nothing behind it.
        peaks = [peak_from_time_file(path)
                 for path in context.progress["time_files"]]
    context.progress["stage_records"] = _stage_records(cell)
    # Only when the helper actually named them: an empty list here would
    # throw away the paths registered before the launch, and with them the
    # difference between "the file was never written" and "no peak at all".
    named = [stage.get("time_file") for stage in cell.get("stages", [])
             if stage.get("time_file")]
    if named:
        context.progress["time_files"] = named
    common = dict(
        command=command,
        requested_solver=engine["solver"],
        effective_solver=engine["solver"],
        engine_version=json.dumps(cell.get("tools", {}), sort_keys=True),
        solver_version=str(cell.get("tools", {}).get(engine["solver"] or "", "")),
        log_paths=([stage["stdout"] for stage in cell.get("stages", [])
                    if stage.get("stdout")] + [stdout_path, stderr_path]),
        record_path=record_path if os.path.exists(record_path) else None,
        started_at=cell.get("started_at", _iso(started)),
        finished_at=cell.get("finished_at", _iso(time.time())),
        limits=limits,
        peak_memory=best_peak(peaks),
    )

    if timed_out:
        # A REFUTATION WHOSE AUDIT WAS CUT OFF is not a timeout with nothing
        # in it: the engine produced a counterexample and the check that
        # would let it be published did not finish. Reporting it as
        # `refuted-unaudited' keeps the engine's own result in the record and
        # still refuses to publish the verdict (spec 8, review R10).
        audit = cell.get("premise_audit") or {}
        stages = cell.get("stages") or []
        refuted = any(stage.get("status") == "FAIL" for stage in stages)
        if refuted and audit and not audit.get("checked"):
            return RawOutcome(
                status="refuted-unaudited", adapter_status="deadline",
                detail="the engine found a counterexample and the attempt's "
                       "total limit passed before its premise audit "
                       "finished: %s" % (audit.get("detail") or "no detail"),
                premise_audit=audit,
                elapsed_s={"prepare": round(prepared - started, 3),
                           "total": round(time.time() - started, 3)},
                extra={"engines_line": line,
                       "stage_records": _stage_records(cell),
                       "reaped": reaped, "method": engine["method"]},
                **common)
        return RawOutcome(
            status="adapter-timeout", adapter_status="deadline",
            detail="the attempt's total limit passed while the sby helper "
                   "ran; cleanup status: %s" % reaped["status"],
            elapsed_s={"prepare": round(prepared - started, 3),
                       "total": round(time.time() - started, 3)},
            extra={"engines_line": line, "stage_records": _stage_records(cell),
                   "reaped": reaped, "method": engine["method"]},
            **common)

    if returncode != 0:
        with open(stderr_path, errors="replace") as handle:
            stderr = handle.read().strip()
        return RawOutcome(
            status="adapter-error", adapter_status="exit=%s" % returncode,
            detail=stderr[-400:] or "the helper exited %s and said nothing"
                                    % returncode,
            elapsed_s={"prepare": round(prepared - started, 3),
                       "total": round(time.time() - started, 3)},
            extra={"engines_line": line, "stage_records": _stage_records(cell),
                   "method": engine["method"]},
            **common)

    fields = {}
    with open(stdout_path, errors="replace") as handle:
        for row in handle.read().splitlines():
            if "\t" in row:
                key, value = row.split("\t", 1)
                fields[key] = value

    detail = fields.get("sby_detail", "")
    if (cell.get("wrapper") or {}).get("liveness") or any(
            stage.get("liveness_reduction") for stage in cell.get("stages", [])):
        detail += "; method operates on full-state liveness-to-safety recurrence reduction"
    return RawOutcome(
        status=fields.get("sby_verdict", "no-verdict"),
        detail=detail,
        adapter_status="ok" if "sby_verdict" in fields else "no verdict emitted",
        trace_paths=[{"path": fields["trace"], "format": "vcd"}]
                    if fields.get("trace") else [],
        elapsed_s={
            "prepare": round(prepared - started, 3),
            "stages": [{"name": stage["stage"], "s": stage.get("wall_s")}
                       for stage in cell.get("stages", [])],
            "total": round(time.time() - started, 3),
        },
        premise_audit=({"checked": True, "outcome": fields["audit"]}
                       if fields.get("audit") else
                       {"checked": False, "outcome": None}),
        extra={"engines_line": line, "stage_records": _stage_records(cell),
               "method": engine["method"], "reaped": reaped,
               "stopped_early": cell.get("stopped_early")},
        **common)
