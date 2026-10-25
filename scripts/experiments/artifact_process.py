"""Linux command owner for the public artifact runner (no solver semantics).

The caller is a subreaper: grandchildren which leave their parent's session
remain observable after that parent exits. Signals target recorded PID/birth
pairs, never process names. An incomplete scan is an infrastructure failure.
"""
import ctypes
import errno
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time

from experiments.evaluation_measurement import memory


def identity(pid):
    try:
        raw = Path('/proc/%d/stat' % pid).read_text()
    except OSError as exc:
        if exc.errno in (errno.ENOENT, errno.ESRCH):
            return None
        raise
    fields = raw[raw.rindex(')') + 2:].split()
    return dict(pid=pid, state=fields[0], ppid=int(fields[1]),
                starttime=int(fields[19]), rss=int(fields[21]) * os.sysconf('SC_PAGE_SIZE'))


def children(owner, tracked):
    table = {}
    for item in Path('/proc').iterdir():
        if item.name.isdigit():
            row = identity(int(item.name))
            if row:
                table[row['pid']] = row
    by_parent = {}
    for row in table.values():
        by_parent.setdefault(row['ppid'], []).append(row)
    queue = [owner]
    queue += [pid for pid, old in tracked.items()
              if pid in table and table[pid]['starttime'] == old['starttime']]
    seen = set()
    while queue:
        parent = queue.pop()
        if parent in seen:
            continue
        seen.add(parent)
        for row in by_parent.get(parent, []):
            tracked[row['pid']] = row
            queue.append(row['pid'])
    return [row for pid, row in table.items() if pid in tracked
            and row['starttime'] == tracked[pid]['starttime']]


def send(rows, signum):
    for old in rows:
        current = identity(old['pid'])
        if current and current['starttime'] == old['starttime'] and current['state'] != 'Z':
            try:
                os.kill(current['pid'], signum)
            except ProcessLookupError:
                pass


def enable_subreaper():
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), 'PR_SET_CHILD_SUBREAPER failed')


def execute(argv, directory, cwd, env, timeout_s, memory_gb, reserve_gb,
            cleanup_s, save, shared_memory=False):
    """Run one command, preserving a receipt even for cancellation or refusal.

    This function owns every child of its calling CLI process. Do not call it
    from an application which also spawns unrelated children concurrently.
    RLIMIT_AS is per process; sampled RSS is not a hard tree memory limit.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    enable_subreaper()
    owner = os.getpid()
    if children(owner, {}):
        raise RuntimeError('runner already has children; refusing ambiguous ownership')
    started = time.monotonic()
    record = dict(argv=argv, cwd=str(cwd), started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                  owner=identity(owner), boot_id=Path('/proc/sys/kernel/random/boot_id').read_text().strip(),
                  pid_namespace=os.readlink('/proc/self/ns/pid'), timeout_s=timeout_s,
                  memory_gb=memory_gb, reserve_gb=reserve_gb, cleanup_s=cleanup_s,
                  memory_scope='RLIMIT_AS per process; sampled descendant RSS sum is observational',
                  status='running', returncode=None, cleanup_confirmed=False, owned=[])
    if shared_memory:
        record['memory_admission'] = 'coordinator admits against aggregate cgroup headroom; host reserve retained'
    receipt = directory / 'command.json'
    save(receipt, record)
    proc = None
    tracked = {}
    interrupted = []
    peak = 0
    scan_error = None
    old_handlers = {s: signal.getsignal(s) for s in (signal.SIGINT, signal.SIGTERM)}
    for sig in old_handlers:
        signal.signal(sig, lambda s, _frame: interrupted.append(s))
    try:
        before = memory()
        record['memory_before'] = before
        required = reserve_gb if shared_memory else memory_gb + reserve_gb
        available_before = before['MemAvailable'] if shared_memory else before['effective_available_bytes']
        if before.get('controller_gap') or available_before < required * 1024**3:
            record.update(status='not-started', reason='insufficient available memory plus reserve')
            return record

        def limit():
            n = int(memory_gb * 1024**3)
            resource.setrlimit(resource.RLIMIT_AS, (n, n))

        with (directory / 'stdout.log').open('w') as out, (directory / 'stderr.log').open('w') as err:
            proc = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                    stdout=out, stderr=err, start_new_session=True,
                                    preexec_fn=limit)
            first = identity(proc.pid)
            if first:
                tracked[proc.pid] = first
            next_receipt = 0
            while True:
                rows = children(owner, tracked)
                rss = sum(r['rss'] for r in rows)
                peak = max(peak, rss)
                elapsed = time.monotonic() - started
                available = memory()
                # Keep resource sampling in memory. Only the final measured
                # peak is a paper result; no permanent 10 Hz sample stream.
                if elapsed >= next_receipt:
                    record['owned'] = list(tracked.values())
                    record['live_rss_sum_bytes'] = rss
                    record['sampled_rss_sum_peak_bytes'] = peak
                    save(receipt, record)
                    next_receipt = elapsed + 1
                if interrupted:
                    record.update(status='interrupted', reason='signal %d' % interrupted[0])
                    break
                if proc.poll() is not None:
                    record['status'] = 'success' if proc.returncode == 0 else 'failed'
                    break
                if timeout_s is not None and elapsed >= timeout_s:
                    record.update(status='failed', reason='outer command deadline (not a solver verdict)')
                    break
                remaining = available['MemAvailable'] if shared_memory else available['effective_available_bytes']
                if available.get('controller_gap') or remaining < reserve_gb * 1024**3:
                    record.update(status='failed', reason='available memory fell below reserve')
                    break
                time.sleep(.1)
    except BaseException as exc:
        scan_error = '%s: %s' % (type(exc).__name__, exc)
        record.update(status='failed', reason=scan_error)
    finally:
        deadline = time.monotonic() + cleanup_s
        cleanup_error = None
        try:
            # Let the adapter finalize its own Result before stopping descendants.
            if proc is not None and proc.poll() is None:
                current = identity(proc.pid)
                if current:
                    send([current], signal.SIGINT)
                while proc.poll() is None and time.monotonic() < deadline - min(2, cleanup_s / 2):
                    children(owner, tracked)
                    time.sleep(.05)
            rows = children(owner, tracked)
            if proc is not None and proc.returncode == 0 and any(r['state'] != 'Z' for r in rows):
                record.update(status='failed', reason='command exited leaving live descendants')
            send(rows, signal.SIGTERM)
            while time.monotonic() < deadline:
                if proc is not None:
                    proc.poll()
                while True:
                    try:
                        pid, _ = os.waitpid(-1, os.WNOHANG)
                    except ChildProcessError:
                        break
                    if pid == 0:
                        break
                rows = children(owner, tracked)
                if not rows:
                    break
                send(rows, signal.SIGKILL)
                time.sleep(.05)
            rows = children(owner, tracked)
            record['cleanup_confirmed'] = not rows and scan_error is None
            record['survivors'] = rows
        except (OSError, ValueError) as exc:
            cleanup_error = str(exc)
            record['cleanup_confirmed'] = False
        if not record['cleanup_confirmed']:
            record.update(status='failed', reason='cleanup/ownership incomplete')
        record.update(returncode=proc.poll() if proc else None, wall_s=time.monotonic() - started,
                      owned=list(tracked.values()), cleanup_error=cleanup_error,
                      ownership_error=scan_error, sampled_rss_sum_peak_bytes=peak,
                      interrupted_signals=interrupted)
        save(receipt, record)
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
    return record
