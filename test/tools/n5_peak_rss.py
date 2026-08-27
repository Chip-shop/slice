#!/usr/bin/env python3
"""Run one N5 benchmark and sample the resident memory of its process tree."""

import argparse
import json
from pathlib import Path
import subprocess
import time


def process_tree_rss(root):
    rows = subprocess.run(
        ["ps", "-eo", "pid=,ppid=,rss="],
        check=True, capture_output=True, text=True,
    ).stdout.splitlines()
    children = {}
    rss = {}
    for row in rows:
        pid, parent, resident = row.split()
        children.setdefault(int(parent), []).append(int(pid))
        rss[int(pid)] = int(resident)
    pending = [root]
    seen = set()
    total = 0
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        total += rss.get(pid, 0)
        pending.extend(children.get(pid, ()))
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", required=True, type=Path)
    parser.add_argument("--summary", required=True, type=Path)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("command", nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if not command:
        parser.error("a command is required after --")

    args.samples.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    peak = 0
    samples = 0
    with args.samples.open("w") as output:
        output.write("epoch_s\trss_kb\n")
        child = subprocess.Popen(command)
        while child.poll() is None:
            resident = process_tree_rss(child.pid)
            peak = max(peak, resident)
            output.write(f"{time.time():.3f}\t{resident}\n")
            output.flush()
            samples += 1
            time.sleep(args.interval)
        resident = process_tree_rss(child.pid)
        peak = max(peak, resident)
        output.write(f"{time.time():.3f}\t{resident}\n")
        samples += 1
    summary = {
        "command": command,
        "exit_code": child.returncode,
        "peak_rss_kb": peak,
        "sample_interval_s": args.interval,
        "samples": samples,
        "wall_seconds": round(time.monotonic() - started, 3),
    }
    args.summary.write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, sort_keys=True))
    raise SystemExit(child.returncode)


if __name__ == "__main__":
    main()
