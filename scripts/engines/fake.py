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
spawns an actual child process: a mode that only returned a value from
Python would test the mapping table, which adapter_map_check.py already does
directly, and would not test the reaping.
"""

import os
import subprocess
import sys
import time

from .raw import RawOutcome

MODES = ("bounded", "unsupported", "not-run", "sleep", "memory", "exit",
         "garbage", "silent")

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
}


def run(job, deadline, work_dir):
    mode = (job["engine"].get("solver") or "bounded")
    started = time.time()
    if mode not in MODES:
        return RawOutcome(
            status="unsupported-solver",
            detail="the fake backend has no mode %r; it has %s"
                   % (mode, ", ".join(MODES)),
            requested_solver=mode, started_at=_iso(started),
            finished_at=_iso(time.time()), elapsed_s={"total": 0.0})

    os.makedirs(work_dir, exist_ok=True)
    log = os.path.join(work_dir, "fake.log")
    limit = int(job["engine"]["memory_gb"] * 1024 ** 3)
    command = [sys.executable, "-c", PROGRAM[mode]]

    def child_limits():
        # A new session, so the whole group can be reaped, and the address
        # space cap the Job asked for -- both the things a real backend does.
        os.setsid()
        import resource
        resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

    peak = None
    with open(log, "w") as handle:
        proc = subprocess.Popen(command, stdout=subprocess.PIPE,
                                stderr=handle, text=True,
                                preexec_fn=child_limits)
        try:
            out, _ = proc.communicate(
                timeout=(None if deadline is None
                         else max(1, deadline - time.monotonic())))
            status_word = (out or "").strip().splitlines()[-1:] or [""]
            word = status_word[0].strip()
        except subprocess.TimeoutExpired:
            # REAPED, not abandoned (Astra R5): the group goes, not just the
            # process this one waited on.
            import signal
            os.killpg(proc.pid, signal.SIGTERM)
            try:
                proc.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid, signal.SIGKILL)
                proc.communicate(timeout=10)
            return RawOutcome(
                status="adapter-timeout", adapter_status="deadline",
                detail="the attempt deadline passed; the process group was "
                       "reaped", command=command, log_paths=[log],
                requested_solver=mode, effective_solver=mode,
                started_at=_iso(started), finished_at=_iso(time.time()),
                elapsed_s={"total": round(time.time() - started, 3)},
                limits={"wall_s": job["engine"]["timeout_s"],
                        "wall_scope": "attempt",
                        "memory_bytes": limit,
                        "memory_scope": "per-process (RLIMIT_AS)"},
                extra={"mode": mode, "reaped": True})

    finished = time.time()
    limits = {"wall_s": job["engine"]["timeout_s"], "wall_scope": "attempt",
              "memory_bytes": limit,
              "memory_scope": "per-process (RLIMIT_AS)"}
    common = dict(command=command, log_paths=[log], requested_solver=mode,
                  effective_solver=mode, started_at=_iso(started),
                  finished_at=_iso(finished),
                  elapsed_s={"total": round(finished - started, 3)},
                  limits=limits,
                  peak_memory={"value_kb": peak,
                               "measure": "max-single-process",
                               "source": "not measured by the fake backend"},
                  extra={"mode": mode, "returncode": proc.returncode})

    if proc.returncode != 0:
        # A process the kernel killed for its address space and a process that
        # exited non-zero are both `the run itself failed'; the reason says
        # which, and neither is ever a property result.
        killed = proc.returncode < 0 or mode == "memory"
        return RawOutcome(
            status="adapter-error",
            adapter_status="exit=%d" % proc.returncode,
            detail=("the process was killed after exhausting the %d-byte "
                    "address space cap" % limit) if killed else
                   ("the engine exited %d" % proc.returncode),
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
