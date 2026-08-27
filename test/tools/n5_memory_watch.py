#!/usr/bin/env python3
"""Watch one running N5 process tree and stop it before a memory limit."""

import argparse
import os
from pathlib import Path
import signal
import subprocess
import time


def tree_rss_kb(root_pid):
    rows = subprocess.run(
        ["ps", "-eo", "pid=,ppid=,rss="],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    children = {}
    resident = {}
    for row in rows:
        fields = row.split()
        if len(fields) != 3:
            continue
        pid, parent, rss = map(int, fields)
        children.setdefault(parent, []).append(pid)
        resident[pid] = rss

    pending = [root_pid]
    seen = set()
    total = 0
    while pending:
        pid = pending.pop()
        if pid in seen:
            continue
        seen.add(pid)
        total += resident.get(pid, 0)
        pending.extend(children.get(pid, ()))
    return total


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root-pid", type=int, required=True)
    parser.add_argument("--limit-gib", type=float, required=True)
    parser.add_argument("--samples", type=Path, required=True)
    parser.add_argument("--status", type=Path, required=True)
    parser.add_argument("--interval", type=float, default=0.25)
    args = parser.parse_args()

    limit_kb = int(args.limit_gib * 1024 * 1024)
    args.samples.parent.mkdir(parents=True, exist_ok=True)
    peak_kb = 0
    with args.samples.open("w") as output:
        output.write("epoch_s\trss_kb\n")
        while os.path.exists(f"/proc/{args.root_pid}"):
            resident_kb = tree_rss_kb(args.root_pid)
            peak_kb = max(peak_kb, resident_kb)
            output.write(f"{time.time():.3f}\t{resident_kb}\n")
            output.flush()
            if resident_kb >= limit_kb:
                process_group = os.getpgid(args.root_pid)
                os.killpg(process_group, signal.SIGTERM)
                args.status.write_text(
                    "MEMORY BLOCKER: process-tree RSS reached "
                    f"{resident_kb}kB (protective limit {limit_kb}kB); "
                    f"sent SIGTERM to process group {process_group}\n"
                )
                return 2
            time.sleep(args.interval)

    args.status.write_text(
        f"memory guard complete: peak process-tree RSS {peak_kb}kB\n"
    )


if __name__ == "__main__":
    main()
