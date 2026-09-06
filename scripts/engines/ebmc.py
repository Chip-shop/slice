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
import signal
import subprocess
import time

from .raw import RawOutcome

BINARY = os.path.join(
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


def version():
    try:
        done = subprocess.run([BINARY, "--version"], capture_output=True,
                              text=True, timeout=60)
        return (done.stdout or done.stderr).strip().splitlines()[0]
    except Exception as exc:                             # noqa: BLE001
        return "unavailable: %s" % exc


def run(job, deadline, work_dir):
    started = time.time()
    engine = job["engine"]
    requested = engine.get("solver")
    method = engine.get("method")

    if requested not in SOLVERS:
        return _refuse(job, started,
                       "ebmc accepts %s; asked for %r"
                       % (", ".join(sorted(str(k) for k in SOLVERS)),
                          requested), requested)
    if method not in METHODS:
        return _refuse(job, started,
                       "ebmc accepts methods %s; asked for %r"
                       % (", ".join(sorted(str(k) for k in METHODS)), method),
                       requested)
    if not os.path.exists(BINARY):
        return _refuse(job, started, "no ebmc binary at %s" % BINARY,
                       requested)

    os.makedirs(work_dir, exist_ok=True)
    result_path = os.path.join(work_dir, "ebmc-result.json")
    vcd_path = os.path.join(work_dir, "ebmc-trace.vcd")
    log_path = os.path.join(work_dir, "ebmc.log")

    top = job["design"]["product"]["top"]
    # The bound: the deepest rung of the ladder the Job carries, so the two
    # backends are asked the same depth rather than one of them taking a
    # default nobody chose.
    bound = max([int(rung[2]) for rung in engine.get("ladder") or []]
                or [1])
    engine_command = [BINARY, job["design"]["product"]["path"]]
    engine_command += [f["path"] for f in job["design"]["files"]]
    engine_command += ["--top", top]
    if job["design"].get("systemverilog", True):
        engine_command += ["--systemverilog"]
    for path in job["design"].get("include_paths", []):
        engine_command += ["-I", path]
    for define in job["design"].get("defines", []):
        engine_command += ["-D", define]
    engine_command += ["--property", "%s.%s" % (top, job["target"]["label"])]
    engine_command += ["--bound", str(bound)]
    engine_command += METHODS[method]
    engine_command += SOLVERS[requested]
    engine_command += ["--json-result", result_path, "--vcd", vcd_path]

    # THE SOLVER HAS TO BE FINDABLE. ebmc shells out to `boolector', `z3',
    # `yices' by name, and this repository keeps them in the OSS CAD Suite
    # rather than on the system path -- scripts/sby_engine.py prepends the
    # same directory for the same reason. Without this the flags are accepted
    # and every one of them comes back FAILURE, which reads as "the engine
    # could not decide" and is nothing of the kind.
    environment = os.environ.copy()
    oss_bin = environment.get(
        "OSS_CAD_BIN", os.path.expanduser("~/.local/oss-cad-suite/bin"))
    if os.path.isdir(oss_bin):
        environment["PATH"] = "%s:%s" % (oss_bin, environment.get("PATH", ""))

    # THE SAME RESOURCE ENVELOPE THE OTHER BACKEND HAS (checkpoint 3).
    # The Result contract asks every attempt to record its limits and a peak
    # with a stated measure, and the evaluation compares the two backends
    # under one total resource -- a backend missing both cannot go in that
    # table. So: `/usr/bin/time -v' for the peak, exactly the tool and the
    # field sby's cells already use, and RLIMIT_AS for the cap, set the way
    # scripts/sby_engine.py sets it.
    time_path = os.path.join(work_dir, "ebmc.time")
    address_space = int(engine["memory_gb"] * 1024 ** 3)

    def child_limits():
        os.setsid()
        if address_space > 0:
            resource.setrlimit(resource.RLIMIT_AS,
                               (address_space, address_space))

    command = ["/usr/bin/time", "-v", "-o", time_path] + engine_command

    prepared = time.time()
    with open(log_path, "w") as handle:
        proc = subprocess.Popen(command, stdout=handle,
                                stderr=subprocess.STDOUT, text=True,
                                env=environment, preexec_fn=child_limits)
        try:
            proc.wait(timeout=(None if deadline is None
                               else max(5, deadline - time.monotonic())))
            done = proc
        except subprocess.TimeoutExpired:
            # REAPED, not abandoned: the group goes, not just the process
            # this one waited on.
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.wait(timeout=15)
            return RawOutcome(
                status="adapter-timeout", adapter_status="deadline",
                detail="the attempt deadline passed while ebmc ran",
                command=command, log_paths=[log_path],
                requested_solver=requested,
                effective_solver=requested or "default",
                engine_version=version(),
                started_at=_iso(started), finished_at=_iso(time.time()),
                elapsed_s={"prepare": round(prepared - started, 3),
                           "total": round(time.time() - started, 3)},
                limits=_limits(job, bound))

    peak = peak_rss(time_path)

    if not os.path.exists(result_path):
        return RawOutcome(
            status="adapter-error", adapter_status="exit=%d" % done.returncode,
            detail="ebmc wrote no JSON result; see the log",
            command=command, log_paths=[log_path],
            requested_solver=requested, effective_solver=requested or "default",
            engine_version=version(),
            started_at=_iso(started), finished_at=_iso(time.time()),
            elapsed_s={"prepare": round(prepared - started, 3),
                       "total": round(time.time() - started, 3)},
            limits=_limits(job, bound))

    with open(result_path) as handle:
        document = json.load(handle)
    properties = document.get("properties", [])
    target = "%s.%s" % (top, job["target"]["label"])
    mine = next((p for p in properties
                 if p.get("identifier", "").endswith("." + target)
                 or p.get("identifier", "").endswith(target)), None)

    audit = _audit(job, properties)

    if mine is None:
        return RawOutcome(
            status="adapter-error", adapter_status="target absent",
            detail="ebmc's result names no property %r; it named %s"
                   % (target, [p.get("identifier") for p in properties]),
            command=command, log_paths=[log_path],
            requested_solver=requested, effective_solver=requested or "default",
            engine_version=version(), record_path=result_path,
            started_at=_iso(started), finished_at=_iso(time.time()),
            elapsed_s={"prepare": round(prepared - started, 3),
                       "total": round(time.time() - started, 3)},
            limits=_limits(job, bound), premise_audit=audit)

    # ebmc renders its status enum as prose (`ebmc_properties.cpp:36-56'):
    # `PROVED', `PROVED up to bound 5', `REFUTED', `UNSUPPORTED: <reason>'.
    # The word is the first token; the bound and the reason are what follow.
    rendered = mine.get("status", "")
    word = rendered.split(":", 1)[0].split(" ", 1)[0].strip()
    detail = rendered
    bounded = PROOF_VIA_BOUND.search(rendered) or REFUTED_BOUND.search(rendered)
    if PROOF_VIA_BOUND.search(rendered):
        word = "PROVED_WITH_BOUND"
    elif REFUTED_BOUND.search(rendered):
        word = "REFUTED_WITH_BOUND"

    traces = []
    if "trace" in mine:
        traces.append({"path": result_path, "format": "ebmc-json"})
    for candidate in sorted(os.listdir(work_dir)):
        if candidate.startswith(os.path.basename(vcd_path)) and \
                candidate.endswith(".vcd"):
            traces.append({"path": os.path.join(work_dir, candidate),
                           "format": "vcd-ebmc"})

    return RawOutcome(
        status=word, detail=detail,
        command=command, log_paths=[log_path], record_path=result_path,
        trace_paths=traces,
        requested_solver=requested, effective_solver=requested or "default",
        engine_version=version(),
        started_at=_iso(started), finished_at=_iso(time.time()),
        elapsed_s={"prepare": round(prepared - started, 3),
                   "engine": round(time.time() - prepared, 3),
                   "total": round(time.time() - started, 3)},
        limits=_limits(job, bound),
        peak_memory={"value_kb": peak, "measure": "max-single-process",
                     "source": "/usr/bin/time -v (Maximum resident set size)"},
        premise_audit=audit,
        extra={"method": mine.get("proof_via") or _method_name(method),
               "bound": int(bounded.group(1)) if bounded else None,
               "properties": [{"identifier": p.get("identifier"),
                               "status": p.get("status")}
                              for p in properties]})


def _method_name(method):
    return {None: "k-induction", "k-induction": "k-induction",
            "bmc": "bounded model checking", "aig": "bit-level BMC (--aig)",
            "bdd": "bdd", "ic3": "ic3"}.get(method, method or "")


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


def peak_rss(path):
    """`Maximum resident set size' from a `/usr/bin/time -v' file.

    The largest SINGLE PROCESS in the tree, which is what that tool reports
    and what every published escalation used -- not the sum over the tree.
    The Result says which measure it is, in `peak_memory.measure'
    (checkpoint 1 Q6).
    """
    if not os.path.exists(path):
        return None
    for line in open(path, errors="replace"):
        if "Maximum resident set size (kbytes):" in line:
            try:
                return int(line.rsplit(":", 1)[1].strip())
            except ValueError:
                return None
    return None


def _limits(job, bound):
    return {"wall_s": job["engine"]["timeout_s"], "wall_scope": "attempt",
            "bound": bound,
            "memory_bytes": int(job["engine"]["memory_gb"] * 1024 ** 3),
            "memory_scope": "per-process (RLIMIT_AS)"}


def _refuse(job, started, why, requested):
    return RawOutcome(
        status="unsupported-solver", detail=why,
        requested_solver=requested, effective_solver=None,
        started_at=_iso(started), finished_at=_iso(time.time()),
        elapsed_s={"total": round(time.time() - started, 3)})


def _iso(when):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when))
