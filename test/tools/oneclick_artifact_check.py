#!/usr/bin/env python3
"""Fast deterministic checks for the one-click artifact glue."""

import filecmp
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
LOG = ROOT / "log" / "tiny-tpu"
BASELINE = ROOT / "log" / "redemption-20260813" / "tiny-tpu"
PRODUCTS = ROOT / "Result" / "tiny-tpuSpec"
GENERATORS = (
    "artifact/baseline/baseline_table.py",
    "artifact/baseline/mem_by_depth.py",
    "artifact/rq/rq1_tables.py",
    "artifact/rq/rq2_tables.py",
    "artifact/rq/rq3_tables.py",
    "artifact/rq/rq4_tables.py",
)
NAMES = ("baseline_table", "mem_by_depth", "rq1_tables", "rq2_tables",
         "rq3_tables", "rq4_tables")
BUDGET = "60 s / 4 GiB / 1 cores; enforced by prlimit"


def run(command):
    result = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    if result.returncode:
        raise AssertionError("command failed: " + " ".join(map(str, command)) +
                             "\n" + result.stdout + result.stderr)
    return result


def generate(output):
    for generator in GENERATORS:
        run([sys.executable, ROOT / generator, "--log", LOG,
             "--baseline-log", BASELINE, "--products", PRODUCTS,
             "--out-dir", output, "--bench", "tiny-tpu", "--budget", BUDGET])


def main():
    if not (LOG.is_dir() and BASELINE.is_dir() and PRODUCTS.is_dir()):
        raise SystemExit("oneclick artifact check: frozen Tiny inputs are missing")
    scratch = Path(tempfile.mkdtemp(prefix="oneclick-artifact-check-"))
    try:
        first, second = scratch / "first", scratch / "second"
        generate(first)
        generate(second)
        for name in NAMES:
            for extension in (".md", ".csv"):
                left, right = first / (name + extension), second / (name + extension)
                if not left.is_file() or not right.is_file() or not filecmp.cmp(left, right, shallow=False):
                    raise AssertionError(f"non-deterministic table: {name}{extension}")
            if f"> budget: {BUDGET}" not in (first / (name + ".md")).read_text():
                raise AssertionError(f"budget caption missing from {name}.md")
        figures = scratch / "figures"
        run([sys.executable, ROOT / "artifact/oneclick/make_figures.py", "--tables", first,
             "--out-dir", figures, "--bench", "tiny-tpu", "--budget", BUDGET])
        rendered = [figures / name for name in
                    ("status_by_side.svg", "memory_by_depth.svg", "decided_by_depth.svg")]
        if not all(path.is_file() for path in rendered) and not (figures / "SKIPPED.md").is_file():
            raise AssertionError("figures neither rendered nor named as skipped")
        help_text = run(["bash", ROOT / "artifact/oneclick/run_experiment.sh", "--help"]).stdout
        if "--memory GiB --cores N --timeout S" not in help_text or "benchmark-specific budget" not in help_text:
            raise AssertionError("one-click entry point does not require an explicit budget")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    print("oneclick_artifact_check: OK")


if __name__ == "__main__":
    main()
