#!/usr/bin/env python3
"""Record historical log/ and Result/ mtimes without content hashes."""

import argparse
import json
from pathlib import Path


def frozen_files(root):
    files = {}
    for name in ("log", "Result"):
        base = root / name
        if not base.is_dir():
            continue
        for path in sorted(base.rglob("*")):
            parts = path.relative_to(root).parts
            if not path.is_file() or parts[:2] in (("log", "runs"), ("Result", "runs"),
                                                    ("log", "console")):
                continue
            files[str(path.relative_to(root))] = path.stat().st_mtime_ns
    return files


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("snapshot", "check"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--before", type=Path)
    parser.add_argument("--allow-changes", action="store_true",
                        help="compatibility flag; changes are recorded")
    parser.add_argument("--strict", action="store_true",
                        help="treat a historical-input change as a blocker")
    args = parser.parse_args(argv)
    current = frozen_files(args.root)
    if args.mode == "snapshot":
        args.output.write_text(json.dumps({"files": current}, indent=2) + "\n")
        print(f"frozen mtime snapshot: {len(current)} files")
        return
    if not args.before:
        parser.error("check requires --before")
    before = json.loads(args.before.read_text())["files"]
    changed = sorted(path for path in set(before) & set(current)
                     if before[path] != current[path])
    missing = sorted(set(before) - set(current))
    added = sorted(set(current) - set(before))
    result = {"checked": len(before), "changed": changed,
              "missing": missing, "added": added}
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    if (changed or missing or added) and args.strict:
        raise SystemExit("frozen mtime blocker: " + json.dumps(result))
    if changed or missing or added:
        print("reference-input mtime changes recorded: " + json.dumps(result))
    else:
        print(f"reference-input mtime check: {len(before)} files unchanged")


if __name__ == "__main__":
    main()
