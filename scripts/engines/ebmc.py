"""The ebmc backend: a Job, handed to the ebmc binary -- S7, option (b).

INDEPENDENT BINARY, NOT A WRAPPER AROUND veval.  `third_party/hw-cbmc/src/
ebmc/ebmc' is in the tree and built; the adapter runs it as a subprocess the
way it runs sby.  Wrapping `veval transport --prove' would have made the
second backend a second view of the first, and "the tool does not carry an
engine" would not be true of it (plan S7, Astra R3).

WHAT ebmc GIVES THAT THE VCD ROUTE DOES NOT.  `--json-result' returns one
record per property with a status, the method that proved it (`proof_via'),
and -- for a refutation -- a structured trace: every signal of every state
with its hierarchical name, its type and its value.  So this backend does not
need a name table, and the normalizer reads widths off the engine's own type.

ONE PROCESS PER RUNG ("已定的事" 6).  sby keeps its ladder inside the helper
loop; ebmc has no ladder of its own, so the adapter drives it -- a separate
ebmc process per rung, each with its own log, time file and JSON, each asking
the budget what is left before it starts, and each cancelled through the
shared session scan rather than a process group (review R1, R2).  The peak is
the largest over the rungs, and it says so.

THE PREMISE AUDIT IS DIFFERENT HERE, AND IT IS STILL AN AUDIT.  sby turns each
premise into a witness wire and reads the counterexample back, because its
translator might have dropped one silently.  ebmc takes the product's `assume
property' entries as assumptions of the model, so a counterexample satisfies
them by construction -- but only the ones it actually took.  The audit is
therefore: every premise the Job names must appear in ebmc's own property
list as ASSUMED.  A premise absent from that list was dropped, and a
counterexample found without it answers a weaker question (SbyEngine.cpp's
rule 5, the same rule by a different route).
"""

import json
import os
import re
import resource
import subprocess
import time

from . import config
from .attempt import cleanup_confirmed
from .raw import RawOutcome, best_peak, limits_record, peak_from_time_file

# The vendored binary. `EBMC_BINARY' overrides it so that a check can point
# at a labelled protocol shim -- one that writes broken JSON, or none -- and
# exercise this backend's handling of a misbehaving engine without waiting
# for the real one to misbehave.
BINARY = os.environ.get("EBMC_BINARY") or os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "third_party", "hw-cbmc", "src", "ebmc", "ebmc")

# Verified against this binary's own `--help' and by running each one on a
# real property (report §1.9). `mathsat' and `cvc4' are in the help text;
# mathsat is not installed here and reports `Error from decision procedure',
# so it is not in the supported set. A name outside this table is refused,
# never substituted (checkpoint 1 Q4).
SOLVERS = {
    None: [],                 # the built-in SAT solver, ebmc's own default
    "default": [],
    "boolector": ["--boolector"],
    "z3": ["--z3"],
    "yices": ["--yices"],
    "cvc4": ["--cvc4"],
}

# `--aig' is NOT a solver: it is a bit-level method, and it turns an
# unbounded question into a bounded one -- the same property that proves by
# k-induction comes back `PROVED up to bound 5' under it. It belongs here.
METHODS = {
    None: ["--k-induction"],
    "k-induction": ["--k-induction"],
    "bmc": [],
    "aig": ["--aig"],
    "bdd": ["--bdd"],
    "ic3": ["--ic3"],
}

PROOF_VIA_BOUND = re.compile(r"PROVED up to bound (\d+)")
REFUTED_BOUND = re.compile(r"REFUTED up to bound (\d+)")


def version(budget=None):
    """The binary's own version string, inside the attempt's budget.

    A metadata probe is work like any other (review R10): a fixed 60-second
    timeout on it is 60 seconds the total limit never authorised. When the
    budget has already gone, the probe is skipped and says so rather than
    running anyway.
    """
    patience = 60.0
    if budget is not None and budget.deadline is not None:
        remaining = budget.remaining()
        if remaining is not None and remaining <= 0:
            return "not probed: the attempt's total limit had passed"
        # EXACTLY WHAT IS LEFT. `max(0.1, remaining)' could still step over
        # the deadline by up to a tenth of a second (review B2.3); if that
        # is not enough time to run the probe, the probe does not run.
        patience = min(patience, remaining)
    try:
        done = subprocess.run([BINARY, "--version"], capture_output=True,
                              text=True, timeout=patience)
        return (done.stdout or done.stderr).strip().splitlines()[0]
    except Exception as exc:                             # noqa: BLE001
        return "unavailable: %s" % exc


RUNG_FLAGS = {
    # (method, mode) -> the flags that rung adds, given its depth.
    ("k-induction", "prove"): lambda depth: ["--k-induction", "--bound",
                                             str(depth)],
    ("bdd", "prove"): lambda depth: ["--bdd"],
    ("bmc", "bmc"): lambda depth: ["--bound", str(depth)],
    ("aig", "bmc"): lambda depth: ["--aig", "--bound", str(depth)],
}

# A rung that answered. The ladder stops here; anything else escalates.
DECISIVE = ("PROVED", "PROVED_WITH_BOUND", "REFUTED", "REFUTED_WITH_BOUND",
            "FAILURE", "ASSUMED")


def _base_command(context, top):
    job, view = context.job, context.view
    command = [BINARY, view["product"]]
    command += view["by_role"].get("design", []) + view["by_role"].get("harness", [])
    command += ["--top", top]
    if job["frontend"]["systemverilog"]:
        command += ["--systemverilog"]
    for path in view["include_order"]:
        command += ["-I", path]
    for name, value in sorted(job["frontend"]["defines"].items()):
        command += ["-D", "%s=%s" % (name, value) if value else name]
    command += ["--property", "%s.%s" % (top, job["target"]["label"])]
    return command


def _environment():
    # THE SOLVER HAS TO BE FINDABLE. ebmc shells out to `boolector', `z3',
    # `yices' by name, and this repository keeps them in the OSS CAD Suite
    # rather than on the system path -- scripts/sby_engine.py prepends the
    # same directory for the same reason. Without this the flags are accepted
    # and every one of them comes back FAILURE, which reads as "the engine
    # could not decide" and is nothing of the kind.
    environment = os.environ.copy()
    oss_bin = config.default_oss_bin()
    if os.path.isdir(oss_bin):
        environment["PATH"] = "%s:%s" % (oss_bin, environment.get("PATH", ""))
    return environment


def _read_status(result_path, target):
    """(word, rendered, bound, proof_via, properties, mine) from one rung's JSON."""
    if not os.path.exists(result_path):
        return None, None, None, None, [], None
    try:
        with open(result_path) as handle:
            document = json.load(handle)
    except (OSError, ValueError):
        return "corrupt-json", None, None, None, [], None
    properties = document.get("properties", [])
    mine = next((p for p in properties
                 if p.get("identifier", "").endswith("." + target)
                 or p.get("identifier", "").endswith(target)), None)
    if mine is None:
        return None, None, None, None, properties, None
    # ebmc renders its status enum as prose (`ebmc_properties.cpp:36-56'):
    # `PROVED', `PROVED up to bound 5', `REFUTED', `UNSUPPORTED: <reason>'.
    # The word is the first token; the bound and the reason are what follow.
    rendered = mine.get("status", "")
    word = rendered.split(":", 1)[0].split(" ", 1)[0].strip()
    bounded = PROOF_VIA_BOUND.search(rendered) or REFUTED_BOUND.search(rendered)
    if PROOF_VIA_BOUND.search(rendered):
        word = "PROVED_WITH_BOUND"
    elif REFUTED_BOUND.search(rendered):
        word = "REFUTED_WITH_BOUND"
    return (word, rendered, int(bounded.group(1)) if bounded else None,
            mine.get("proof_via"), properties, mine)


def run(context):
    started = time.time()
    job, engine = context.job, context.engine
    method, solver = engine["method"], engine["solver"]
    os.makedirs(context.work_dir, exist_ok=True)

    # The ordinary EBMC product path has no instrumentation that binds
    # read-only internal observations, and does not install the Job's t0-only
    # reset setup. Refuse those contexts rather than silently checking an
    # unconstrained initial state or a hierarchy the frontend cannot bind.
    setup = (job.get("setup") or {}).get("reset") or {}
    if setup.get("kind") == "reset-contract":
        return RawOutcome(status="UNSUPPORTED", detail="EBMC adapter does not implement t0-only setup.reset; no run was started",
                          requested_solver=solver, effective_solver=solver,
                          elapsed_s={"setup_refusal": time.time() - started})
    with open(context.view["product"]) as product_file:
        has_observations = any(line.startswith("// observation:") for line in product_file)
    if has_observations:
        return RawOutcome(status="UNSUPPORTED", detail="EBMC adapter does not implement read-only internal observation binding; no run was started",
                          requested_solver=solver, effective_solver=solver,
                          elapsed_s={"observation_refusal": time.time() - started})

    top = job["target"]["top"]
    target = "%s.%s" % (top, job["target"]["label"])
    memory_bytes = context.memory_bytes()
    address_space = memory_bytes or 0
    base = _base_command(context, top)
    solver_flags = config.EBMC_SOLVER_FLAGS.get(solver or "builtin", [])
    environment = _environment()

    def child_limits():
        # THE SAME RESOURCE ENVELOPE THE OTHER BACKEND HAS. No setsid: the
        # supervisor already made this process a session leader, and a second
        # session is exactly the structure review R2 is about.
        if address_space > 0:
            resource.setrlimit(resource.RLIMIT_AS,
                               (address_space, address_space))

    stage_records, peaks, logs, commands = [], [], [], []
    last = {"word": None, "rendered": None, "bound": None, "proof_via": None,
            "properties": [], "mine": None, "result_path": None,
            "vcd_prefix": None}
    audit = None
    timed_out = False
    reaped = None
    stopped_early = None

    for index, rung in enumerate(engine["ladder"]):
        name, mode, depth = rung[0], rung[1], rung[2]
        remaining = context.budget.remaining()
        if remaining is not None and remaining <= 0:
            stopped_early = ("the attempt's total limit was gone before this "
                             "rung started")
            for later in engine["ladder"][index:]:
                stage_records.append({
                    "stage": later[0], "mode": later[1], "depth": later[2],
                    "status": "NOT-STARTED", "reason": stopped_early,
                    "wall_s": 0.0, "cap_s": None,
                    "remaining_at_start_s": round(remaining, 3)})
            break

        result_path = os.path.join(context.work_dir, "ebmc-%s.json" % name)
        vcd_path = os.path.join(context.work_dir, "ebmc-%s.vcd" % name)
        log_path = os.path.join(context.work_dir, "ebmc-%s.log" % name)
        time_path = os.path.join(context.work_dir, "ebmc-%s.time" % name)
        flags = RUNG_FLAGS[(method, mode)](depth)
        command = (["/usr/bin/time", "-v", "-o", time_path] + base + flags +
                   solver_flags +
                   ["--json-result", result_path, "--vcd", vcd_path])
        commands.append(command)
        logs.append(log_path)

        cap = context.cap_for(rung)
        context.note_launch(command, log=log_path, time_file=time_path,
                            limits=_limits(job, memory_bytes, address_space))
        rung_started = time.monotonic()
        with open(log_path, "w") as handle:
            proc = context.supervisor.spawn(
                command, stdout=handle, stderr=subprocess.STDOUT,
                env=environment, preexec_fn=child_limits)
            returncode, rung_timed_out = context.supervisor.wait(proc, cap)
        if rung_timed_out:
            # A RUNG'S WINDOW, not the attempt's: the ladder may still have
            # budget and go on to the next rung.
            reaped = context.supervisor.cancel(
                proc, context.budget.stage_cleanup_deadline())
        elapsed = round(time.monotonic() - rung_started, 3)

        peak = peak_from_time_file(time_path)
        peaks.append(peak)
        word, rendered, bound, proof_via, properties, mine = _read_status(
            result_path, target)
        stage_records.append({
            "stage": name, "mode": mode, "depth": depth,
            "status": ("TIMEOUT" if rung_timed_out
                       else (word or ("NO-JSON" if not os.path.exists(result_path)
                                      else "TARGET-ABSENT"))),
            "cap_s": cap,
            "remaining_at_start_s": (None if remaining is None
                                     else round(remaining, 3)),
            "wall_s": elapsed, "returncode": returncode,
            "rendered": rendered, "proof_via": proof_via,
            "peak_rss_kb": peak["value_kb"], "time_file": time_path,
            "command": command, "log": log_path,
            "result": result_path if os.path.exists(result_path) else None,
            "reaped": reaped if rung_timed_out else None,
        })
        context.progress["stage_records"] = list(stage_records)
        if properties:
            audit = _audit(job, properties)
        if word or properties:
            last = {"word": word, "rendered": rendered, "bound": bound,
                    "proof_via": proof_via, "properties": properties,
                    "mine": mine, "result_path": result_path,
                    "vcd_prefix": os.path.basename(vcd_path)}
        if rung_timed_out:
            timed_out = True
            # NOTHING FROM THIS RUNG MAY OUTLIVE IT (PLAN:221-224, review
            # B2-3). sby's helper had this gate and this path did not, so
            # ebmc could start the next rung while the last one's processes
            # were still running against the same budget.
            survivors = (reaped or {}).get("survivors") or []
            if not cleanup_confirmed(reaped):
                stopped_early = ("a process of rung %s survived its cleanup "
                                 "window or cleanup is unconfirmed: %s" % (name, reaped))
                for later in engine["ladder"][index + 1:]:
                    stage_records.append({
                        "stage": later[0], "mode": later[1], "depth": later[2],
                        "status": "NOT-STARTED", "reason": stopped_early,
                        "wall_s": 0.0, "cap_s": None,
                        "remaining_at_start_s": None})
                context.progress["stage_records"] = list(stage_records)
                break
            if context.budget.expired():
                break
            continue
        if word in DECISIVE:
            break

    common = dict(
        command=commands[-1] if commands else [],
        log_paths=logs,
        requested_solver=solver,
        effective_solver=solver,
        engine_version=version(context.budget),
        started_at=_iso(started), finished_at=_iso(time.time()),
        limits=_limits(job, memory_bytes, address_space),
        peak_memory=best_peak(peaks),
        premise_audit=audit,
    )
    elapsed_s = {"total": round(time.time() - started, 3),
                 "stages": [{"name": s["stage"], "s": s["wall_s"]}
                            for s in stage_records]}
    extra = {"method": last["proof_via"] or _method_name(method),
             "requested_method": method,
             "bound": last["bound"],
             "stage_records": stage_records,
             "reaped": reaped,
             "stopped_early": stopped_early,
             "properties": [{"identifier": p.get("identifier"),
                             "status": p.get("status")}
                            for p in last["properties"]]}

    if not stage_records or all(s["status"] == "NOT-STARTED"
                                for s in stage_records):
        return RawOutcome(
            status="not-run", adapter_status="cancelled before any rung ran",
            detail=stopped_early or "no rung was started",
            elapsed_s=elapsed_s, extra=extra, **common)

    if timed_out and last["word"] is None:
        return RawOutcome(
            status="adapter-timeout", adapter_status="deadline",
            detail="the attempt's limit passed while ebmc ran; the session "
                   "was reaped",
            elapsed_s=elapsed_s, extra=extra, **common)

    if last["word"] == "corrupt-json":
        return RawOutcome(
            status="adapter-error", adapter_status="corrupt output",
            detail="ebmc wrote a --json-result file that is not JSON; see "
                   "the log", record_path=last["result_path"],
            elapsed_s=elapsed_s, extra=extra, **common)

    if last["result_path"] is None or not last["properties"]:
        return RawOutcome(
            status="adapter-error", adapter_status="no output",
            detail="ebmc wrote no JSON result; see the log",
            elapsed_s=elapsed_s, extra=extra, **common)

    if last["mine"] is None:
        return RawOutcome(
            status="adapter-error", adapter_status="target absent",
            detail="ebmc's result names no property %r; it named %s"
                   % (target, [p.get("identifier") for p in last["properties"]]),
            record_path=last["result_path"],
            elapsed_s=elapsed_s, extra=extra, **common)

    traces = []
    if "trace" in last["mine"]:
        traces.append({"path": last["result_path"], "format": "ebmc-json"})
    for candidate in sorted(os.listdir(context.work_dir)):
        if last["vcd_prefix"] and candidate.startswith(last["vcd_prefix"]) \
                and candidate.endswith(".vcd"):
            traces.append({"path": os.path.join(context.work_dir, candidate),
                           "format": "vcd-ebmc"})

    return RawOutcome(
        status=last["word"], detail=last["rendered"],
        record_path=last["result_path"], trace_paths=traces,
        elapsed_s=elapsed_s, extra=extra, **common)


def _method_name(method):
    return {"k-induction": "k-induction", "bmc": "bounded model checking",
            "aig": "bit-level BMC (--aig)", "bdd": "bdd"}.get(method,
                                                              method or "")


def _audit(job, properties):
    """Every premise the Job names has to be ASSUMED by the engine.

    A premise ebmc did not take is a premise the counterexample never had to
    satisfy, and a refutation found without it answers a weaker question.
    """
    wanted = [p["label"] for p in job.get("premises", []) if p.get("label")]
    if not wanted:
        return {"checked": True, "outcome": "all-premises-hold",
                "detail": "the Job names no transported premise"}
    assumed = {p.get("identifier", "").rsplit(".", 1)[-1]
               for p in properties if p.get("status") == "ASSUMED"}
    missing = [label for label in wanted if label not in assumed]
    if missing:
        return {"checked": True, "outcome": "premise-not-assumed",
                "detail": "ebmc did not take %s as an assumption; it took %s"
                          % (", ".join(missing), sorted(assumed))}
    return {"checked": True, "outcome": "all-premises-hold",
            "detail": "ebmc reports every premise ASSUMED: %s"
                      % ", ".join(sorted(wanted))}


def _limits(job, memory_bytes, address_space):
    record = limits_record(
        memory_bytes,
        "applied: RLIMIT_AS on every ebmc process" if address_space
        else "not-applied: the Job set no memory limit")
    record["wall_s"] = job["engine"]["timeout_s"]
    record["wall_scope"] = "attempt"
    return record


def _iso(when):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when))
