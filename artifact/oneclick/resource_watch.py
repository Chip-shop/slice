#!/usr/bin/env python3
"""Run one command while recording and enforcing a process-tree RSS ceiling."""

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import time


def process_tree_rss_kb(root_pid):
    listing = subprocess.run(
        ["ps", "-eo", "pid=,ppid=,rss="], check=True,
        capture_output=True, text=True,
    ).stdout.splitlines()
    children, resident = {}, {}
    for line in listing:
        fields = line.split()
        if len(fields) != 3:
            continue
        pid, parent, rss = map(int, fields)
        children.setdefault(parent, []).append(pid)
        resident[pid] = rss
    pending, seen, total = [root_pid], set(), 0
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        total += resident.get(pid, 0)
        pending.extend(children.get(pid, ()))
    return total


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit-gib", type=float, required=True)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("a command is required after --")
    limit_kb = int(args.limit_gib * 1024 * 1024)
    args.samples.parent.mkdir(parents=True, exist_ok=True)
    started, peak, exceeded = time.monotonic(), 0, False
    child = subprocess.Popen(command, start_new_session=True)
    with args.samples.open("w") as output:
        output.write("epoch_s\trss_kb\n")
        while child.poll() is None:
            resident = process_tree_rss_kb(child.pid)
            peak = max(peak, resident)
            output.write(f"{time.time():.3f}\t{resident}\n")
            output.flush()
            if resident >= limit_kb:
                exceeded = True
                os.killpg(child.pid, signal.SIGTERM)
                break
            time.sleep(args.interval)
        child.wait()
        resident = process_tree_rss_kb(child.pid)
        peak = max(peak, resident)
        output.write(f"{time.time():.3f}\t{resident}\n")
    summary = {
        "command": command,
        "exit_code": child.returncode,
        "peak_rss_kb": peak,
        "limit_gib": args.limit_gib,
        "limit_exceeded": exceeded,
        "wall_seconds": round(time.monotonic() - started, 3),
    }
    args.summary.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, sort_keys=True))
    if exceeded:
        raise SystemExit(125)
    raise SystemExit(child.returncode)


if __name__ == "__main__":
    main()
