"""Cumulative timing, the optional deadline, and one owner for the processes.

SPEC-engine-adapeter-wave2 D4, closing review R1 and R2.

THE CLOCK.  `time.clock_gettime(CLOCK_MONOTONIC)' is taken once at the
adapter's entry, before the request is read, and everything is measured
against it: reading, validation, snapshotting, compilation, every rung, the
audit, normalization and the final write.  On Linux this clock is
system-wide, so an absolute value on it means the same instant in the adapter
and in the helper it starts -- which is what lets both of them share ONE
cleanup deadline instead of each restarting its own window.

TWO DEADLINES, NOT ONE (review R10).  The WORK deadline is `t0 + timeout_s'
and it covers everything: reading, validation, snapshotting, compiling, every
rung, the audit and normalization.  The CLEANUP deadline is latched at the
instant work is stopped, and the margin runs from there -- so the window pays
for TERM, KILL, reaping and the minimum Result write, and never becomes extra
solver time.  It is latched once so that neither the adapter nor the helper
can restart it, and every reaper, grace period included, stops at it.

Long operations check the work deadline WHILE THEY RUN.  A copy that hashes
two hundred megabytes and a normalizer that walks a long trace both call
`checkpoint()' as they go, and raise `DeadlineExceeded' where they are rather
than discovering afterwards that the budget went twenty seconds ago.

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

import json
import os
import select
import signal
import subprocess
import time

CLOCK = time.CLOCK_MONOTONIC

# The default window for TERM, KILL, reaping and the minimum result write.
# No new solving and no full trace processing happen inside it (spec 6.1).
DEFAULT_CLEANUP_MARGIN_S = 2.0


def now():
    return time.clock_gettime(CLOCK)


class WorkerFailed(Exception):
    """The bounded worker died without returning anything."""


def run_bounded(name, budget, function, on_kill=None):
    """Run `function()' where the work deadline can actually END it.

    A checkpoint inside a loop stops the common case promptly, and it cannot
    stop a single blocking syscall: `read', `write' and `fsync' are bounded
    in BYTES, not in time, and a stuck filesystem holds any of them for as
    long as it likes (review B2-2). So when a total limit is configured the
    work runs in a forked child that leads its own session, and the parent
    kills that session at the absolute deadline. That is the cancellable
    worker D4 asks for; the in-loop checkpoints stay because a child that
    stops itself is cheaper than one that has to be killed.

    With no total limit there is nothing to enforce, so the function is
    called inline -- no fork, no pipe, no behaviour to explain away.

    `function' must return something json can carry; that is what crosses
    the pipe. Its side effects on disk are the child's and they persist,
    so `on_kill' is where a caller sweeps up after a killed one.
    """
    if budget is None or budget.deadline is None:
        return function()

    read_fd, write_fd = os.pipe()
    pid = os.fork()
    if pid == 0:                                    # the child
        try:
            os.close(read_fd)
            os.setsid()
            payload = {"ok": True, "value": function()}
        except BaseException as failure:            # noqa: BLE001
            payload = {"ok": False, "error": "%s: %s"
                                             % (type(failure).__name__,
                                                failure)}
        try:
            with os.fdopen(write_fd, "wb") as handle:
                handle.write(json.dumps(payload).encode("utf-8"))
        except BaseException:                       # noqa: BLE001
            pass
        os._exit(0)

    os.close(write_fd)
    chunks = []
    try:
        while True:
            remaining = budget.remaining()
            if remaining is not None and remaining <= 0:
                raise DeadlineExceeded(name, -remaining)
            ready, _, _ = select.select([read_fd], [], [],
                                        max(0.0, min(remaining, 0.25)))
            if not ready:
                continue
            block = os.read(read_fd, 1 << 16)
            if not block:
                break
            chunks.append(block)
    except DeadlineExceeded:
        # The child owns a session of its own, so this reaches everything it
        # started, whatever it was blocked in.
        reap_session(pid, budget.stage_cleanup_deadline())
        _collect(pid)
        if on_kill is not None:
            on_kill()
        raise
    finally:
        os.close(read_fd)

    _collect(pid)
    if not chunks:
        raise WorkerFailed("%s produced no result" % name)
    payload = json.loads(b"".join(chunks).decode("utf-8"))
    if not payload["ok"]:
        raise WorkerFailed(payload["error"])
    return payload["value"]


def _collect(pid):
    try:
        os.waitpid(pid, 0)
    except OSError:
        pass


class DeadlineExceeded(Exception):
    """The work deadline passed while this phase was running."""

    def __init__(self, phase, over_s):
        Exception.__init__(
            self, "the attempt's total limit passed during %s, by %.3fs"
                  % (phase, over_s))
        self.phase = phase
        self.over_s = over_s


# TEST INSTRUMENTATION, and nothing else. `CONSFLOW_TEST_STALL' names phases
# and how long to hold them open, e.g. `snapshot:3,normalize:3'. It is read
# once, it is a no-op when unset, and the only thing it can do when set is
# make a phase take longer -- which is what a check needs in order to
# interrupt one. A5/A4(d) ask for controlled blocking in the snapshot, the
# audit and the normalization; the alternative was a two-hundred-megabyte
# fixture whose timing depends on the disk.
_STALLS = {}
for _entry in os.environ.get("CONSFLOW_TEST_STALL", "").split(","):
    if ":" in _entry:
        _name, _, _seconds = _entry.partition(":")
        try:
            _STALLS[_name.strip()] = float(_seconds)
        except ValueError:
            pass


def stall_for(phase, expired):
    """Hold this turn of `phase' open for its configured stall.

    TEST INSTRUMENTATION. It never shortens anything and never runs at all
    unless CONSFLOW_TEST_STALL names the phase.

    WHERE IT IS CALLED FROM is what makes it worth anything: every call site
    is now inside a real scanning loop -- after the file is open and the
    first block or line has been read -- so a deadline that lands during the
    stall lands with the scan started and unfinished. An earlier cut called
    the checkpoint once BEFORE the loop, which only ever proved that
    entering the operation could be stopped (review B2.1). The uninstrumented
    proof of the same property is the large-input snapshot case, which needs
    no stall at all.
    """
    seconds = _STALLS.get(phase)
    if not seconds:
        return False
    end = now() + seconds
    while now() < end:
        if expired():
            return True
        time.sleep(0.005)
    return expired()


class Budget:
    """One attempt's clock. `total_s' may be None, and that is a real state."""

    def __init__(self, t0, total_s, cleanup_margin_s=DEFAULT_CLEANUP_MARGIN_S):
        self.t0 = t0
        self.total_s = None if total_s is None else float(total_s)
        self.cleanup_margin_s = float(cleanup_margin_s)
        self.deadline = None if self.total_s is None else t0 + self.total_s
        # Latched the first time work is stopped, never recomputed.
        self._cleanup_deadline = None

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

    def begin_cleanup(self):
        """Latch the cleanup window at THIS instant, and return its end.

        The margin pays for TERM, KILL, reaping and the minimum Result
        write, counted from the moment work stopped. Calling this again
        returns the same instant: a window that restarts every time somebody
        asks for it is not a window (spec 6.1, review R10).

        With a total limit it may not end later than `deadline + margin'
        either -- cancelling late does not buy a later window (PLAN:228-230).
        """
        if self._cleanup_deadline is None:
            latest = now() + self.cleanup_margin_s
            if self.deadline is not None:
                latest = min(latest, self.deadline + self.cleanup_margin_s)
            self._cleanup_deadline = latest
        return self._cleanup_deadline

    def cleanup_deadline(self):
        """The attempt's window: latched, and latching it now if work stops now."""
        return self.begin_cleanup()

    def stage_cleanup_deadline(self):
        """A window for reaping ONE rung, when the ladder is going to continue.

        Not latched: a rung that hits its own cap while the attempt still has
        budget is not the attempt ending, and reusing the attempt's window
        for it would either extend that window or hand the rung an instant
        that has already passed. It is still bounded by the margin, and once
        the attempt's window IS latched, by that.
        """
        latest = now() + self.cleanup_margin_s
        # AND NEVER PAST THE WORK DEADLINE. The plan is explicit: a rung's
        # cleanup is `now + margin' or the total deadline, whichever is
        # smaller, "因此阶段回收消耗工作时间" (PLAN:221-223). Without this a
        # rung timing out just before the limit could spend a further two
        # seconds and the finalizer could then latch a fresh window on top
        # (review B2.2).
        if self.deadline is not None:
            latest = min(latest, self.deadline)
        if self._cleanup_deadline is not None:
            latest = min(latest, self._cleanup_deadline)
        return latest

    def checkpoint(self, phase):
        """Stop HERE if the work deadline has gone. Called inside long loops.

        Raising is the point: a phase that discovers afterwards that it ran
        twenty seconds past the budget has already spent them.
        """
        stall_for(phase, lambda: False if self.remaining() is None
                  else self.remaining() <= 0)
        self._raise_if_expired(phase)

    def _raise_if_expired(self, phase):
        remaining = self.remaining()
        if remaining is not None and remaining <= 0:
            raise DeadlineExceeded(phase, -remaining)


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
    except (FileNotFoundError, ProcessLookupError):
        return None
    try:
        rest = raw[raw.rindex(")") + 2:].split()
    except ValueError as exc:
        raise ValueError("malformed /proc stat for %d" % pid) from exc
    if len(rest) < 4:
        raise ValueError("incomplete /proc stat for %d" % pid)
    return rest[0], int(rest[1]), int(rest[2]), int(rest[3])


def process_identity(pid):
    """The kernel birth token as well as PID/session; never a name match."""
    try:
        with open("/proc/%d/stat" % pid, "rb") as handle:
            raw = handle.read().decode("latin-1")
    except FileNotFoundError:
        return None
    rest = raw[raw.rindex(")") + 2:].split()
    if len(rest) < 20:
        raise ValueError("incomplete /proc identity for %d" % pid)
    return {"pid": pid, "state": rest[0], "ppid": int(rest[1]),
            "pgid": int(rest[2]), "sid": int(rest[3]),
            "starttime_ticks": int(rest[19])}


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
        try:
            identity = process_identity(pid)
            identity_error = None
        except (OSError, ValueError) as exc:
            identity = None
            identity_error = str(exc)
        rows.append({"pid": pid, "state": stat[0], "ppid": stat[1],
                     "pgid": stat[2], "sid": stat[3],
                     "starttime_ticks": (identity or {}).get("starttime_ticks"),
                     "identity_error": identity_error,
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
    try:
        before = process_table(sid)
    except (OSError, ValueError) as exc:
        record.update(s=now()-started, status="incomplete: session snapshot unavailable",
                      snapshot_error=str(exc), before=[], after=[])
        return record

    # Reserve kernel KILL completion and direct-child wait inside THIS
    # absolute window. Waiting for TERM to the very end left zero wait time.
    remaining = max(0.0, cleanup_deadline - started)
    kill_at = cleanup_deadline - min(0.5, remaining / 2)
    record["cleanup_deadline_monotonic"] = cleanup_deadline
    record["kill_at_monotonic"] = kill_at
    def members(phase):
        try:
            return session_members(sid, skip_pid)
        except (OSError, ValueError) as exc:
            record.setdefault("scan_errors", []).append({"phase": phase, "reason": str(exc)})
            # This empty work list is NOT a confirmation of absence.
            # The record stays incomplete until a later verified snapshot.
            return []
    def signal_owned(pid, sig):
        identity = process_identity(pid)
        if identity is None or identity["sid"] != sid:
            return False
        again = process_identity(pid)
        if again is None or again["starttime_ticks"] != identity["starttime_ticks"]:
            return False
        os.kill(pid, sig)
        return True

    for pid in members("term-list"):
        try:
            if signal_owned(pid, signal.SIGTERM):
                record["termed"].append(pid)
        except (OSError, ValueError) as exc:
            record.setdefault("signal_errors", []).append({"pid": pid, "signal": "TERM", "reason": str(exc)})

    while now() < kill_at:
        if not members("term-wait"):
            break
        time.sleep(0.02)

    for pid in members("kill-list"):
        try:
            if signal_owned(pid, signal.SIGKILL):
                record["killed"].append(pid)
        except (OSError, ValueError) as exc:
            record.setdefault("signal_errors", []).append({"pid": pid, "signal": "KILL", "reason": str(exc)})

    # A short grace for the kernel to finish the KILLs, AND NOT PAST THE
    # CLEANUP DEADLINE (review R10): a reaper that adds half a second of its
    # own to an absolute window is not stopping where its name says it does.
    grace = min(now() + 0.5, cleanup_deadline)
    while now() < grace:
        if not members("kill-wait"):
            break
        time.sleep(0.01)

    record["survivors"] = members("final-survivors")
    record["s"] = round(now() - started, 3)
    record["status"] = ("incomplete: member scan unavailable" if record.get("scan_errors")
                        else "reaped" if not record["survivors"]
                        else "incomplete: %d process(es) still alive"
                             % len(record["survivors"]))
    record["before"] = before
    try:
        record["after"] = process_table(sid)
    except (OSError, ValueError) as exc:
        record["after"] = []
        record["snapshot_error"] = str(exc)
        record["status"] = "incomplete: final session snapshot unavailable"
    record["final_snapshot_monotonic"] = now()
    return record


def cleanup_confirmed(record):
    """No cancellation needed, or a positively verified empty final session."""
    return record is None or (record.get("status") == "reaped" and not record.get("survivors"))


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
        self.children = {}
        self.identities = {}

    def spawn(self, command, **kwargs):
        for sid in self.sessions:
            expected = self.identities.get(sid)
            actual = process_identity(sid)
            if actual and expected and actual["starttime_ticks"] != expected["starttime_ticks"]:
                raise RuntimeError("previous session identity cannot be verified; refusing next launch")
            try:
                live = session_members(sid)
            except (OSError, ValueError) as exc:
                raise RuntimeError("previous member ownership unavailable; refusing next launch") from exc
            if live:
                raise RuntimeError("previous owned session still live; refusing next launch: %s" % sid)
        kwargs.setdefault("stdin", subprocess.DEVNULL)
        proc = subprocess.Popen(command, start_new_session=True, **kwargs)
        self.sessions.append(proc.pid)
        self.children[proc.pid] = proc
        self.identities[proc.pid] = process_identity(proc.pid)
        return proc

    def wait(self, proc, cap_s):
        """(returncode, timed_out). A None cap means wait as long as it takes."""
        try:
            return proc.wait(timeout=cap_s), False
        except subprocess.TimeoutExpired:
            return None, True

    def cancel(self, proc, cleanup_deadline):
        """Reap the whole session this process leads, then collect it."""
        expected = self.identities.get(proc.pid)
        try:
            actual = process_identity(proc.pid)
        except (OSError, ValueError) as exc:
            record = {"sid": proc.pid, "s": 0.0, "survivors": [],
                      "status": "incomplete: owner identity unavailable",
                      "snapshot_error": str(exc), "owner_identity": expected}
            self.reaped.append(record)
            return record
        if actual and expected and actual["starttime_ticks"] != expected["starttime_ticks"]:
            record = {"sid": proc.pid, "s": 0.0, "survivors": [],
                      "status": "incomplete: session identity changed; no signals sent",
                      "owner_identity": expected, "observed_identity": actual}
            self.reaped.append(record)
            return record
        record = reap_session(proc.pid, cleanup_deadline)
        try:
            # BOUNDED BY THE SAME INSTANT. The half second this used to add
            # was half a second past the window it was told to stop at.
            proc.wait(timeout=max(0.0, cleanup_deadline - now()))
        except subprocess.TimeoutExpired:
            record["status"] = "incomplete: the direct child did not exit"
        self._refresh(record)
        self.reaped.append(record)
        return record

    def reap_all(self, cleanup_deadline):
        """Every session this attempt started. Called on every end path."""
        for sid in self.sessions:
            old = next((r for r in reversed(self.reaped) if r["sid"] == sid), None)
            try:
                actual = process_identity(sid)
            except (OSError, ValueError) as exc:
                record = {"sid": sid, "s": 0.0, "survivors": [],
                          "status": "incomplete: owner identity unavailable",
                          "snapshot_error": str(exc)}
                if old is not None:
                    self.reaped.remove(old)
                self.reaped.append(record)
                continue
            expected = self.identities.get(sid)
            if actual and expected and actual["starttime_ticks"] != expected["starttime_ticks"]:
                record = {"sid": sid, "s": 0.0, "survivors": [],
                          "status": "incomplete: session identity changed; no signals sent",
                          "owner_identity": expected, "observed_identity": actual}
                if old is not None:
                    self.reaped.remove(old)
                self.reaped.append(record)
                continue
            try:
                live = session_members(sid)
            except (OSError, ValueError) as exc:
                record = {"sid": sid, "s": 0.0, "survivors": [],
                          "status": "incomplete: member snapshot unavailable",
                          "snapshot_error": str(exc), "owner_identity": expected}
                if old is not None:
                    self.reaped.remove(old)
                self.reaped.append(record)
                continue
            if live:
                current = reap_session(sid, cleanup_deadline)
                if old is not None:
                    current["prior_reap"] = old
                    self.reaped.remove(old)
                self._refresh(current)
                self.reaped.append(current)
            elif old is not None:
                # Refresh even the empty session: prior survivors are history,
                # not the final state written by finish().
                old["prior_survivors"] = list(old["survivors"])
                self._refresh(old)
        return self.reaped

    def _refresh(self, record):
        sid = record["sid"]
        proc = self.children.get(sid)
        if proc is not None:
            record["direct_child_returncode"] = proc.poll()
        record["owner_identity"] = self.identities.get(sid)
        try:
            record["after"] = process_table(sid)
            snapshot_error = any(r.get("identity_error") for r in record["after"])
        except (OSError, ValueError) as exc:
            record["after"] = []
            record["snapshot_error"] = str(exc)
            snapshot_error = True
        record["survivors"] = [r["pid"] for r in record["after"] if r["state"] != "Z"]
        record["final_snapshot_monotonic"] = now()
        record["status"] = ("reaped" if not record["survivors"] and not snapshot_error and
                            (proc is None or proc.returncode is not None)
                            else "incomplete: owned process or direct wait remains")

    def summary(self):
        survivors = [pid for record in self.reaped
                     for pid in record["survivors"]]
        incomplete = any(record["status"].startswith("incomplete") for record in self.reaped)
        return {
            "s": round(sum(record["s"] or 0 for record in self.reaped), 3)
                 if self.reaped else None,
            "status": ("not-needed: every process exited on its own"
                       if not self.reaped
                       else ("reaped" if not survivors and not incomplete
                             else "incomplete: %d survivor(s) or unverified wait/ownership" % len(survivors))),
            "reaped": self.reaped or None,
        }
