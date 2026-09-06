"""Cumulative timing, the optional deadline, and one owner for the processes.

SPEC-engine-adapeter-wave2 D4, closing review R1 and R2.

THE CLOCK.  `time.clock_gettime(CLOCK_MONOTONIC)' is taken once at the
adapter's entry, before the request is read, and everything is measured
against it: reading, validation, snapshotting, compilation, every rung, the
audit, normalization and the final write.  On Linux this clock is
system-wide, so an absolute value on it means the same instant in the adapter
and in the helper it starts -- which is what lets both of them share ONE
cleanup deadline instead of each restarting its own window.

THE BUDGET IS OPTIONAL.  `timeout_s = null' means there is no total deadline:
no fabricated one, no fallback to 60 seconds, no `timeout x rungs'.  A stage
cap is a separate, independent limit.  When a rung starts, its cap is the
SMALLEST OF THE LIMITS THAT EXIST -- its own cap, and the remaining time when
a total deadline exists.  When neither exists there is no time cap, and the
code says so with None rather than 0, infinity or a hidden default.

Review R1 was the other direction: wave 1 set the external deadline to
`timeout_s * rungs + slack' and handed every stage the same static
`wall_remaining_s'.  A three-rung ladder with a 60-second budget could
therefore solve for about 180 seconds.  Here there is one deadline for the
attempt and each rung asks what is left of it.

PROCESS OWNERSHIP (R2).  Every backend process is started with
`start_new_session=True', so it is a session leader and its session id equals
its pid.  Cancellation is then a SCAN OF /proc FOR THAT SESSION -- not a
process group, because a real sby attempt puts its two yosys-smtbmc
processes and their solvers in three different process groups inside one
session (report 0.2), and `killpg' on the top one leaves four processes
alive.  Nothing escapes the session: the same capture showed one session-wide
TERM leaving zero survivors.
"""

import os
import signal
import subprocess
import time

CLOCK = time.CLOCK_MONOTONIC

# The default window for TERM, KILL, reaping and the minimum result write.
# No new solving and no full trace processing happen inside it (spec 6.1).
DEFAULT_CLEANUP_MARGIN_S = 2.0


def now():
    return time.clock_gettime(CLOCK)


class Budget:
    """One attempt's clock. `total_s' may be None, and that is a real state."""

    def __init__(self, t0, total_s, cleanup_margin_s=DEFAULT_CLEANUP_MARGIN_S):
        self.t0 = t0
        self.total_s = None if total_s is None else float(total_s)
        self.cleanup_margin_s = float(cleanup_margin_s)
        self.deadline = None if self.total_s is None else t0 + self.total_s

    def elapsed(self):
        return now() - self.t0

    def remaining(self):
        """Seconds left, or None when no total limit was configured."""
        if self.deadline is None:
            return None
        return self.deadline - now()

    def expired(self):
        remaining = self.remaining()
        return remaining is not None and remaining <= 0

    def stage_cap(self, cap_s):
        """The smallest limit that exists, or None when none does.

        Not 0 and not infinity: a rung with no configured cap under no total
        deadline runs until it finishes or until somebody cancels it, and
        writing a number there would be inventing a policy.
        """
        limits = [limit for limit in (cap_s, self.remaining())
                  if limit is not None]
        return min(limits) if limits else None

    def cleanup_deadline(self):
        """The absolute instant cleanup must be finished by.

        One window per attempt, shared with the helper through the control
        file, so neither side restarts it. When a total deadline exists,
        cleanup may not run past it plus the margin.
        """
        latest = now() + self.cleanup_margin_s
        if self.deadline is not None:
            latest = min(latest, self.deadline + self.cleanup_margin_s)
        return latest


# ---------------------------------------------------------------------------
# the session scan
# ---------------------------------------------------------------------------

def read_stat(pid):
    """(state, ppid, pgid, sid) from /proc/<pid>/stat, or None.

    The command name is in parentheses and may itself contain spaces and
    parentheses, so the fields are taken after the LAST `)'. Splitting on
    whitespace from the left reads a process called `yosys (smt)' wrong.
    """
    try:
        with open("/proc/%d/stat" % pid, "rb") as handle:
            raw = handle.read().decode("latin-1")
    except OSError:
        return None
    try:
        rest = raw[raw.rindex(")") + 2:].split()
    except ValueError:
        return None
    if len(rest) < 4:
        return None
    return rest[0], int(rest[1]), int(rest[2]), int(rest[3])


def session_members(sid, skip_pid=None, include_zombies=False):
    """Every live pid whose session is `sid'.

    Zombies are excluded by default: a zombie holds no resources and goes
    away when its parent waits for it, so counting one as a survivor would
    report a leak that is not there.
    """
    found = []
    for name in os.listdir("/proc"):
        if not name.isdigit():
            continue
        pid = int(name)
        if pid == skip_pid:
            continue
        stat = read_stat(pid)
        if stat is None or stat[3] != sid:
            continue
        if stat[0] == "Z" and not include_zombies:
            continue
        found.append(pid)
    return sorted(found)


def process_table(sid):
    """The session, as the report's before/after tables print it."""
    rows = []
    for pid in session_members(sid, include_zombies=True):
        stat = read_stat(pid)
        if stat is None:
            continue
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as handle:
                command = handle.read().decode("latin-1").replace("\0", " ")
        except OSError:
            command = ""
        rows.append({"pid": pid, "state": stat[0], "ppid": stat[1],
                     "pgid": stat[2], "sid": stat[3],
                     "command": command.strip()[:160]})
    return rows


def reap_session(sid, cleanup_deadline, skip_pid=None):
    """TERM the session, wait to an ABSOLUTE deadline, KILL, then re-scan.

    `cleanup_deadline' is an instant on CLOCK_MONOTONIC, not a duration, so
    that the adapter and the helper it started share one window rather than
    each starting a fresh one.

    sby installs its own SIGTERM handler and kills its task groups
    (sby_core.py:43,159); TERMing every member of the session reaches those
    processes directly as well, so the outcome does not depend on sby
    cooperating.
    """
    started = now()
    record = {"sid": sid, "termed": [], "killed": [], "survivors": [],
              "s": None, "status": None}
    before = process_table(sid)

    for pid in session_members(sid, skip_pid):
        try:
            os.kill(pid, signal.SIGTERM)
            record["termed"].append(pid)
        except OSError:
            pass

    while now() < cleanup_deadline:
        if not session_members(sid, skip_pid):
            break
        time.sleep(0.02)

    for pid in session_members(sid, skip_pid):
        try:
            os.kill(pid, signal.SIGKILL)
            record["killed"].append(pid)
        except OSError:
            pass

    # A short grace for the kernel to finish the KILLs, bounded so that a
    # cleanup window cannot be extended indefinitely by a stuck process.
    grace = now() + 0.5
    while now() < grace:
        if not session_members(sid, skip_pid):
            break
        time.sleep(0.01)

    record["survivors"] = session_members(sid, skip_pid)
    record["s"] = round(now() - started, 3)
    record["status"] = ("reaped" if not record["survivors"]
                        else "incomplete: %d process(es) still alive"
                             % len(record["survivors"]))
    record["before"] = before
    record["after"] = process_table(sid)
    return record


class Supervisor:
    """The one owner of an attempt's processes.

    Every spawn is its own session, so two concurrent attempts can never
    reach into each other: cancelling one scans for one session id and finds
    only that attempt's processes. Nothing is ever matched by process name.
    """

    def __init__(self, budget):
        self.budget = budget
        self.sessions = []           # session ids, which are the leaders' pids
        self.reaped = []

    def spawn(self, command, **kwargs):
        kwargs.setdefault("stdin", subprocess.DEVNULL)
        proc = subprocess.Popen(command, start_new_session=True, **kwargs)
        self.sessions.append(proc.pid)
        return proc

    def wait(self, proc, cap_s):
        """(returncode, timed_out). A None cap means wait as long as it takes."""
        try:
            return proc.wait(timeout=cap_s), False
        except subprocess.TimeoutExpired:
            return None, True

    def cancel(self, proc, cleanup_deadline):
        """Reap the whole session this process leads, then collect it."""
        record = reap_session(proc.pid, cleanup_deadline)
        try:
            proc.wait(timeout=max(0.1, cleanup_deadline - now() + 0.5))
        except subprocess.TimeoutExpired:
            record["status"] = "incomplete: the direct child did not exit"
        self.reaped.append(record)
        return record

    def reap_all(self, cleanup_deadline):
        """Every session this attempt started. Called on every end path."""
        for sid in self.sessions:
            if session_members(sid):
                self.reaped.append(reap_session(sid, cleanup_deadline))
        return self.reaped

    def summary(self):
        survivors = [pid for record in self.reaped
                     for pid in record["survivors"]]
        return {
            "s": round(sum(record["s"] or 0 for record in self.reaped), 3)
                 if self.reaped else None,
            "status": ("not-needed: every process exited on its own"
                       if not self.reaped
                       else ("reaped" if not survivors
                             else "incomplete: %d survivor(s)" % len(survivors))),
            "reaped": self.reaped or None,
        }
