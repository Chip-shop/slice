"""A controlled backend for the failure modes -- SPEC-engine-adapter S5.

Not a verification engine.  It exists to make a real subprocess behave in the
ways a real engine can behave badly -- run past its deadline, exhaust its
address space, exit non-zero, print rubbish, exit cleanly and say nothing --
so that the adapter's handling of each can be checked without waiting for a
solver to do it by accident.

WHAT IT IS NOT FOR (Astra R5).  It verifies process management and failure
handling.  It is not evidence that a real backend produces proofs,
refutations or bounded results; those come from the real corpora through the
real engines, and no section of this project's acceptance is closed with a
fake.

The behaviour is chosen by `engine.solver' in the Job.  Every one of them
spawns an actual child process, THROUGH THE ATTEMPT'S SUPERVISOR: a mode that
only returned a value from Python would test the mapping table, which
adapter_map_check.py already does directly, and would not test the reaping.

WAVE 2: this backend no longer has a reaping path of its own.  Wave 1 gave it
a `killpg' that worked, and review R2 pointed out that a fake backend passing
its own cancellation test says nothing about sby's nested session.  It now
uses the same `Supervisor' and the same `reap_session' the real backends use,
so what it exercises is the shared code.
"""

import os
import subprocess
import sys
import time

from .raw import RawOutcome, limits_record, peak_from_time_file

MODES = ("bounded", "unsupported", "not-run", "sleep", "memory", "exit",
         "garbage", "silent", "raise-after-launch")

# Each mode is a one-line program. They are small on purpose: the point is the
# process lifecycle, not the work.
PROGRAM = {
    "sleep": "import time; time.sleep(3600)",
    "memory": ("x = bytearray()\n"
               "while True: x += bytearray(1 << 20)"),
    "exit": "import sys; sys.stderr.write('the engine fell over\\n'); "
            "sys.exit(3)",
    "garbage": "print('\\x00\\x01 not a verdict at all')",
    "silent": "pass",
    "bounded": "print('bounded-clean-to-K=7')",
    "unsupported": "print('refused-by-translator')",
    "not-run": "print('not-run')",
    # Starts, succeeds, and then the backend raises. The finalizer has to
    # keep what already exists rather than losing the attempt to a traceback.
    "raise-after-launch": "print('bounded-clean-to-K=7')",
}


def run(context):
    job = context.job
    mode = (job["engine"].get("solver") or "bounded")
    started = time.time()
    memory_bytes = context.memory_bytes()
    if mode not in MODES:
        return RawOutcome(
            status="unsupported-solver",
            detail="the fake backend has no mode %r; it has %s"
                   % (mode, ", ".join(MODES)),
            requested_solver=mode, started_at=_iso(started),
            finished_at=_iso(time.time()), elapsed_s={"total": 0.0},
            limits=limits_record(memory_bytes,
                                 "not-applied: no process was started"),
            peak_memory=peak_from_time_file(None))

    os.makedirs(context.work_dir, exist_ok=True)
    log = os.path.join(context.work_dir, "fake.log")
    out_path = os.path.join(context.work_dir, "fake.stdout")
    time_path = os.path.join(context.work_dir, "fake.time")
    limit = memory_bytes or 0
    inner = [sys.executable, "-c", PROGRAM[mode]]
    command = (["/usr/bin/time", "-v", "-o", time_path] + inner
               if os.path.exists("/usr/bin/time") else inner)

    def child_limits():
        # The address-space cap the Job asked for. No setsid: the supervisor
        # already made this a session leader.
        if limit > 0:
            import resource
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

    rung = job["engine"]["ladder"][0] if job["engine"]["ladder"] else None
    cap = context.cap_for(rung) if rung else context.budget.remaining()
    limits = limits_record(
        memory_bytes,
        "applied: RLIMIT_AS on the engine process" if limit
        else "not-applied: the Job set no memory limit")
    limits["wall_s"] = job["engine"]["timeout_s"]
    limits["wall_scope"] = "attempt"
    context.note_launch(command, log=log, time_file=time_path, limits=limits)
    reaped = None
    with open(log, "w") as err, open(out_path, "w") as out:
        proc = context.supervisor.spawn(command, stdout=out, stderr=err,
                                        preexec_fn=child_limits)
        returncode, timed_out = context.supervisor.wait(proc, cap)
    if timed_out:
        reaped = context.supervisor.cancel(proc,
                                           context.budget.cleanup_deadline())

    finished = time.time()
    common = dict(command=command, log_paths=[log, out_path],
                  requested_solver=mode, effective_solver=mode,
                  started_at=_iso(started), finished_at=_iso(finished),
                  elapsed_s={"total": round(finished - started, 3)},
                  limits=limits,
                  peak_memory=peak_from_time_file(time_path),
                  extra={"mode": mode, "returncode": returncode,
                         "reaped": reaped, "cap_s": cap,
                         # THE SAME EVIDENCE SHAPE A REAL RUNG PRODUCES. The
                         # verdict grammar takes a bound only from a
                         # completed prefix with a source, and this backend
                         # is held to that rule like any other: the `bounded'
                         # mode reports a bmc rung that passed, so the bound
                         # has somewhere to come from.
                         "stage_records": (
                             [{"stage": "fake_bmc", "mode": "bmc", "depth": 7,
                               "status": "PASS", "engines": "fake",
                               "wall_limit_s": cap, "wall_s": None,
                               "engine_detail": {"mode": "bmc", "depth": 7}}]
                             if mode == "bounded" else [])})

    if timed_out:
        return RawOutcome(
            status="adapter-timeout", adapter_status="deadline",
            detail="the attempt's limit passed; the whole session was reaped",
            **common)

    if mode == "raise-after-launch":
        # A legal request whose engine DID start, and then the adapter's own
        # code failed. The Result has to keep the command, the logs and the
        # reaping evidence (spec 7).
        raise RuntimeError("the fake backend raised after launching its engine")

    with open(out_path, errors="replace") as handle:
        lines = handle.read().strip().splitlines()
    word = lines[-1].strip() if lines else ""

    if returncode != 0:
        # A process the kernel killed for its address space and a process that
        # exited non-zero are both `the run itself failed'; the reason says
        # which, and neither is ever a property result.
        killed = returncode < 0 or mode == "memory"
        return RawOutcome(
            status="adapter-error",
            adapter_status="exit=%s" % returncode,
            detail=("the process was killed after exhausting the %d-byte "
                    "address space cap" % limit) if killed else
                   ("the engine exited %s" % returncode),
            **common)

    if word in ("bounded-clean-to-K=7", "refused-by-translator", "not-run"):
        return RawOutcome(status=word, detail="fake backend, mode %s" % mode,
                          **common)
    return RawOutcome(status="no-verdict",
                      adapter_status="no verdict emitted",
                      detail="the process exited 0 and printed %r" % word,
                      **common)


def _iso(when):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(when))
