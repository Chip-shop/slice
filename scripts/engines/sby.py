"""The sby backend: a Job, translated into scripts/sby_engine.py's request.

WRAPPED, NOT REWRITTEN.  sby_engine.py owns the translation into the yosys
subset, the sby invocation, the VCD read-back and the premise audit.  Those
are a soundness surface with known answers pinned on them
(test/tools/sby_check.py, 151 checks), and its own header says why they live
there rather than in a driver: "a rule that lives in the thing being driven is
a rule the driver can be talked out of".  This file builds a request and reads
the flat `key<TAB>value' block back.  It contains no second translator.

THE ATTEMPT BUDGET.  sby_engine.py gives each ladder stage its own
`wall_limit_s', so a three-rung ladder could take three times the configured
number.  The adapter holds an attempt-level deadline and passes the REMAINING
time down as `wall_remaining_s' (checkpoint 1 Q5); the per-stage cap is then
the smaller of the two.
"""

import json
import os
import subprocess
import time

from .raw import RawOutcome

DEFAULT_SOLVER = "boolector"
# `[engines] smtbmc <solver>' takes these; all five are in the OSS CAD Suite
# this repository builds against (report §1.1). `abc <mode>' is the other
# shape the line has, and it is an ENGINE rather than a solver -- PDR is
# unbounded and does not go through smtbmc at all.
SMTBMC_SOLVERS = ("boolector", "yices", "bitwuzla", "z3", "cvc5")
ABC_MODES = ("pdr",)


def engines_line(solver):
    """The `[engines]' line for a requested solver, or None if unsupported."""
    if solver is None:
        return "smtbmc " + DEFAULT_SOLVER
    if solver in SMTBMC_SOLVERS:
        return "smtbmc " + solver
    if solver.startswith("abc "):
        return solver if solver.split(None, 1)[1] in ABC_MODES else None
    if solver in ABC_MODES:
        return "abc " + solver
    return None


def version(oss_bin):
    out = {}
    for tool, args in (("sby", ["--version"]), ("yosys", ["-V"])):
        path = os.path.join(oss_bin, tool)
        try:
            done = subprocess.run([path] + args, capture_output=True,
                                  text=True, timeout=60)
            out[tool] = (done.stdout or done.stderr).strip().splitlines()[0]
        except Exception as exc:                       # noqa: BLE001
            out[tool] = "unavailable: %s" % exc
    return out


def run(job, deadline, work_dir):
    started = time.time()
    oss_bin = os.environ.get(
        "OSS_CAD_BIN", os.path.expanduser("~/.local/oss-cad-suite/bin"))
    engine = job["engine"]
    requested = engine.get("solver")

    line = engines_line(requested)
    if line is None:
        # REFUSED, NOT SUBSTITUTED (checkpoint 1 Q4). A solver this backend
        # does not accept is an unsupported request; running a different one
        # would answer the same question with evidence nobody asked for and
        # nobody could see in the result.
        return RawOutcome(
            status="unsupported-solver",
            detail="sby accepts `smtbmc <%s>' or `abc <%s>'; asked for %r"
                   % ("|".join(SMTBMC_SOLVERS), "|".join(ABC_MODES), requested),
            requested_solver=requested, effective_solver=None,
            started_at=_iso(started), finished_at=_iso(time.time()),
            elapsed_s={"prepare": round(time.time() - started, 3), "total":
                       round(time.time() - started, 3)})

    os.makedirs(work_dir, exist_ok=True)
    request = {
        "product": job["design"]["product"]["path"],
        "instance": job["target"]["instance"],
        "property": job["target"]["source_entry"],
        "label": job["target"]["label"],
        "module": job["target"]["module"],
        "work_dir": work_dir,
        "design_files": [f["path"] for f in job["design"]["files"]],
        "include_paths": job["design"].get("include_paths", []),
        "defines": job["design"].get("defines", []),
        "systemverilog": job["design"].get("systemverilog", True),
        "wall_limit_s": int(engine["timeout_s"]),
        # MONOTONIC. `deadline' is measured on time.monotonic(), which
        # shares no origin with time.time(); subtracting one from the
        # other produces a number with no meaning. null when the Job set
        # no total limit -- U2 replaces this one-shot value with the
        # per-rung remaining time the budget protocol owes each stage.
        "wall_remaining_s": (None if deadline is None
                             else max(1, int(deadline - time.monotonic()))),
        "address_space_bytes": int(engine["memory_gb"] * 1024 ** 3),
        "oss_cad_bin": oss_bin,
        "engines": line,
        "stages": [list(s) for s in engine["ladder"]],
        "job_id": job["job_id"],
    }
    request_path = os.path.join(work_dir, "request.json")
    with open(request_path, "w") as handle:
        json.dump(request, handle, indent=1)
    prepared = time.time()

    command = [os.environ.get("PYTHON", "python3"),
               os.path.join(os.path.dirname(os.path.dirname(
                   os.path.abspath(__file__))), "sby_engine.py"),
               "cell", "--request", request_path]
    try:
        done = subprocess.run(command, capture_output=True, text=True,
                              timeout=(None if deadline is None
                                       else max(5, deadline - time.monotonic())))
    except subprocess.TimeoutExpired:
        return RawOutcome(
            status="adapter-timeout", adapter_status="deadline",
            detail="the attempt deadline passed while sby_engine.py ran",
            command=command, requested_solver=requested,
            effective_solver=requested or DEFAULT_SOLVER,
            started_at=_iso(started), finished_at=_iso(time.time()),
            elapsed_s={"prepare": round(prepared - started, 3),
                       "total": round(time.time() - started, 3)})

    if done.returncode != 0:
        return RawOutcome(
            status="adapter-error", adapter_status="exit=%d" % done.returncode,
            detail=(done.stderr or "").strip()[-400:],
            command=command, requested_solver=requested,
            started_at=_iso(started), finished_at=_iso(time.time()),
            elapsed_s={"prepare": round(prepared - started, 3),
                       "total": round(time.time() - started, 3)})

    fields = {}
    for row in done.stdout.splitlines():
        if "\t" in row:
            key, value = row.split("\t", 1)
            fields[key] = value

    record = fields.get("record")
    cell = {}
    if record and os.path.exists(record):
        with open(record) as handle:
            cell = json.load(handle)

    stages = cell.get("stages", [])
    # Peak memory: the LARGEST SINGLE PROCESS in the tree, which is what
    # `/usr/bin/time -v' reports and what every published escalation used.
    # It is NOT the sum over the tree; the field says so (checkpoint 1 Q6).
    peaks = [s.get("peak_rss_kb") for s in stages if s.get("peak_rss_kb")]
    return RawOutcome(
        status=fields.get("sby_verdict", "no-verdict"),
        detail=fields.get("sby_detail", ""),
        adapter_status="ok" if "sby_verdict" in fields else "no verdict emitted",
        command=command,
        engine_version=json.dumps(cell.get("tools", {}), sort_keys=True),
        solver_version=str(cell.get("tools", {}).get(
            (requested or DEFAULT_SOLVER), "")),
        requested_solver=requested, effective_solver=requested or DEFAULT_SOLVER,
        log_paths=[s["stdout"] for s in stages if s.get("stdout")],
        record_path=record,
        trace_paths=[{"path": fields["trace"], "format": "vcd"}]
                    if fields.get("trace") else [],
        started_at=cell.get("started_at", _iso(started)),
        finished_at=cell.get("finished_at", _iso(time.time())),
        elapsed_s={
            "prepare": round(prepared - started, 3),
            "stages": [{"name": s["stage"], "s": s.get("wall_s")}
                       for s in stages],
            "total": round(time.time() - started, 3),
        },
        peak_memory={"value_kb": max(peaks) if peaks else None,
                     "measure": "max-single-process",
                     "source": "/usr/bin/time -v (Maximum resident set size)"},
        limits={"wall_s": request["wall_limit_s"],
                "wall_remaining_s": request["wall_remaining_s"],
                "wall_scope": "attempt",
                "memory_bytes": request["address_space_bytes"],
                "memory_scope": "per-process (RLIMIT_AS)"},
        premise_audit=({"checked": True, "outcome": fields["audit"]}
                       if fields.get("audit") else
                       {"checked": False, "outcome": None}),
        extra={"engines_line": line,
               "stage_records": [{k: s.get(k) for k in
                                  ("stage", "mode", "depth", "status",
                                   "engines", "wall_limit_s", "engine_detail")}
                                 for s in stages]},
    )


def _iso(when):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when))
