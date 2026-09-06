"""What a backend hands back: the engine's own answer, and nothing decided.

Deliberately not a verdict. `status' here is the backend's own word --
`proved-by-induction', `PROVED up to bound 5', `refused-by-translator' -- and
engine_adapter.py owns the single table that says what each of those is
worth. A backend that could name its own verdict could name a wrong one.
"""

import dataclasses
import os
import typing


@dataclasses.dataclass
class RawOutcome:
    # The engine's own word for what happened, verbatim.
    status: str
    # The engine's own prose beside it, verbatim.
    detail: str = ""
    # `ok' when the backend ran to completion, whatever the engine said;
    # anything else is an adapter-level failure with this as its reason.
    adapter_status: str = "ok"

    # What ran.
    command: typing.List[str] = dataclasses.field(default_factory=list)
    engine_version: str = ""
    solver_version: str = ""
    requested_solver: typing.Optional[str] = None
    effective_solver: typing.Optional[str] = None
    # True only when the backend deliberately ran something other than what
    # was asked for. It never should: an unsupported request is refused.
    solver_substituted: bool = False

    # Where the evidence is.
    log_paths: typing.List[str] = dataclasses.field(default_factory=list)
    record_path: typing.Optional[str] = None
    trace_paths: typing.List[dict] = dataclasses.field(default_factory=list)

    # What it cost. `elapsed_s' is a breakdown, not one number: preparation,
    # compilation, each ladder stage and the audit are separately recorded
    # (Astra R5).
    started_at: str = ""
    finished_at: str = ""
    elapsed_s: dict = dataclasses.field(default_factory=dict)
    peak_memory: typing.Optional[dict] = None
    limits: dict = dataclasses.field(default_factory=dict)

    # The premise audit, when the backend performs one.
    premise_audit: typing.Optional[dict] = None
    # Anything else worth keeping, backend-specific.
    extra: dict = dataclasses.field(default_factory=dict)


# ---------------------------------------------------------------------------
# the resource record every end path carries
# ---------------------------------------------------------------------------
#
# Review R6: wave 1 attached `peak_memory' only on the path that got as far
# as parsing the engine's JSON. Timeout, no-output, missing-target and
# resource-cap failures returned with nothing, even where the `/usr/bin/time'
# file was already on the disk and readable. These two helpers give every
# return in every backend the same shape, so a failure Result carries the
# same fields a success does -- with a STATUS where a measurement failed,
# never a 0 standing in for one.

def peak_from_time_file(path, source="/usr/bin/time -v (Maximum resident set size)"):
    """The peak, or an explicit reason there is none. Never 0 for `unknown'."""
    record = {"value_kb": None, "measure": "max-single-process",
              "source": source, "time_file": path, "status": None}
    if not path:
        record["status"] = "not-measured: no time file was requested"
        return record
    if not os.path.exists(path):
        record["status"] = ("not-measured: the time file was never written, so "
                            "the process did not reach /usr/bin/time's report")
        return record
    try:
        with open(path, errors="replace") as handle:
            text = handle.read()
    except OSError as failure:
        record["status"] = "not-measured: %s could not be read (%s)" % (path,
                                                                       failure)
        return record
    for line in text.splitlines():
        if "Maximum resident set size (kbytes):" in line:
            try:
                value = int(line.rsplit(":", 1)[1].strip())
                if value <= 0:
                    # No process peaks at zero. GNU time prints 0 when the
                    # child never got far enough to have a resident set --
                    # a failure to measure, and it says so instead of
                    # letting a 0 stand in for a number (spec 7).
                    record["status"] = ("not-measured: /usr/bin/time reported "
                                        "a peak of %d, so the process never "
                                        "had a resident set" % value)
                else:
                    record["value_kb"] = value
                    record["status"] = "measured"
            except ValueError:
                record["status"] = ("not-measured: the time file's peak line "
                                    "did not parse: %r" % line.strip())
            return record
    record["status"] = ("not-measured: the time file exists but carries no "
                        "peak line, so the process was killed before "
                        "/usr/bin/time could report")
    return record


def best_peak(records):
    """The largest measured peak across rungs, keeping every status honest."""
    measured = [r for r in records if isinstance(r.get("value_kb"), int)]
    if not measured:
        if not records:
            return {"value_kb": None, "measure": "max-single-process",
                    "source": None, "time_file": None,
                    "status": "not-measured: no rung produced a time file"}
        return dict(records[0])
    best = max(measured, key=lambda r: r["value_kb"])
    if len(records) > 1:
        best = dict(best, source="%s; largest of %d rung(s)"
                    % (best["source"], len(records)))
    return best


def limits_record(memory_bytes, applied, error=None):
    """What was asked for, whether it was actually imposed, and why not."""
    return {"memory_bytes": memory_bytes,
            "memory_scope": "per-process (RLIMIT_AS)",
            "memory_applied": applied,
            "memory_error": error}
