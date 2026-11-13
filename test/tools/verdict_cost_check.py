#!/usr/bin/env python3
"""Pin the additive per-landing cost ledger fields used by the artifact."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
VEVAL = Path(os.environ.get("VEVAL", ROOT / "build" / "veval"))
LEDGER_DIFF = ROOT / "test" / "tools" / "n5_ledger_diff.py"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    if not VEVAL.is_file():
        raise SystemExit(f"missing test binary: {VEVAL}")
    scratch = Path(tempfile.mkdtemp(prefix="verdict-cost-check-"))
    try:
        log = scratch / "log"
        done = subprocess.run(
            [str(VEVAL), "transport", "test/tools/prove_verdicts_unit.sv",
             "--top", "prove_verdicts_unit", "--out", str(scratch / "out"),
             "--log", str(log), "--prove", "--prove-timeout", "10",
             "--prove-memory", "0" if sys.platform == "darwin" else "2"],
            cwd=ROOT, capture_output=True, text=True,
        )
        check(done.returncode == 0, done.stdout + done.stderr)
        rows = json.loads((log / "verdicts.json").read_text())["verdicts"]
        check(rows, "the proof corpus wrote no verdict rows")
        check(all("seconds" in row and "peak_rss_kb" in row for row in rows),
              "every verdict row carries the additive cost keys")
        attempted = [row for row in rows if row["seconds"] is not None]
        check(attempted, "the proof corpus produced no measured attempt")
        check(all(isinstance(row["seconds"], (int, float)) and
                  isinstance(row["peak_rss_kb"], int) for row in attempted),
              "measured attempts carry numeric seconds and peak RSS")
        check(all(row["peak_rss_kb"] is None for row in rows
                  if row["seconds"] is None),
              "unattempted rows carry null for both cost fields")

        reference = scratch / "reference"
        candidate = scratch / "candidate"
        reference.mkdir()
        candidate.mkdir()
        (reference / "verdicts.json").write_text(
            json.dumps({"verdicts": [{"instance": "top.u", "property": "p",
                                        "status": "unknown"}]}))
        (candidate / "verdicts.json").write_text(
            json.dumps({"verdicts": [{"instance": "top.u", "property": "p",
                                        "status": "unknown", "seconds": None,
                                        "peak_rss_kb": None}]}))
        for name in ("transport.json", "discharge.json"):
            (reference / name).write_text("{}\n")
            (candidate / name).write_text("{}\n")
        diff = subprocess.run(
            ["python3", str(LEDGER_DIFF), str(reference), str(candidate)],
            cwd=ROOT, capture_output=True, text=True,
        )
        check(diff.returncode == 0, diff.stdout + diff.stderr)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print("verdict_cost_check: OK")


if __name__ == "__main__":
    main()
