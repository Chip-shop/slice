#!/usr/bin/env python3
"""Regenerate the shipped tables and derived one-click outputs from frozen data.

Round 0 never starts veval.  It runs the historical table generators against a
temporary view whose log/ and Result/ point at /artifact/frozen, then compares
the bytes with the shipped table files.  It also makes the new CSV/SVG outputs
deterministic by comparing them with goldens created while the image is built.
"""

import argparse
import filecmp
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


PAPER_TABLES = (
    ("artifact/baseline/baseline_table.py", "artifact/baseline/baseline_table.md", True),
    ("artifact/baseline/mem_by_depth.py", "artifact/baseline/mem_by_depth.md", True),
    ("artifact/rq/rq1_tables.py", "artifact/rq/rq1_tables.md", False),
    ("artifact/rq/rq2_tables.py", "artifact/rq/rq2_tables.md", False),
    ("artifact/rq/rq3_tables.py", "artifact/rq/rq3_tables.md", False),
    ("artifact/rq/rq4_tables.py", "artifact/rq/rq4_tables.md", False),
)

BENCHES = {
    "coral-npu": ("coral-npuSpec", "redemption-20260813/coral-npu-wholedesign"),
    "PLENA_full": ("PLENA_fullSpec", "redemption-20260813/PLENA_full"),
    "tiny-tpu": ("tiny-tpuSpec", "redemption-20260813/tiny-tpu"),
}


def run(command, cwd):
    try:
        return subprocess.run(command, cwd=cwd, text=True, capture_output=True, check=True)
    except subprocess.CalledProcessError as error:
        raise SystemExit("Round 0 generator failed: " + " ".join(command) + "\n" + error.stderr)


def copy_and_compare(source, target, expected, mismatches):
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, target)
    if not filecmp.cmp(source, expected, shallow=False):
        mismatches.append(str(expected))


def regenerate_paper_tables(root, frozen, out, mismatches):
    """Isolate legacy writers so the shipped sources remain untouched."""
    with tempfile.TemporaryDirectory(prefix="consflow-round0-") as temporary:
        work = Path(temporary)
        shutil.copytree(root / "artifact", work / "artifact")
        os.symlink(frozen / "log", work / "log")
        os.symlink(frozen / "Result", work / "Result")
        os.symlink(root / "docs", work / "docs")
        for script_rel, expected_rel, stdout_table in PAPER_TABLES:
            script = work / script_rel
            expected = root / expected_rel
            result = run([sys.executable, str(script)], work)
            actual = work / expected_rel
            if stdout_table:
                actual.write_text(result.stdout)
            copy_and_compare(actual, out / "paper-tables" / expected.name, expected, mismatches)


def generate_oneclick_outputs(root, frozen, out):
    for bench, (products_name, baseline_rel) in BENCHES.items():
        destination = out / "oneclick" / bench
        tables = destination / "tables"
        figures = destination / "figures"
        caption = "frozen-ledger reproduction; budget recorded by the source ledger"
        for script_rel in (
            "artifact/baseline/baseline_table.py",
            "artifact/baseline/mem_by_depth.py",
            "artifact/rq/rq1_tables.py",
            "artifact/rq/rq2_tables.py",
            "artifact/rq/rq3_tables.py",
            "artifact/rq/rq4_tables.py",
        ):
            run([sys.executable, str(root / script_rel),
                 "--log", str(frozen / "log" / bench),
                 "--baseline-log", str(frozen / "log" / baseline_rel),
                 "--products", str(frozen / "Result" / products_name),
                 "--out-dir", str(tables), "--bench", bench, "--budget", caption], root)
        run([sys.executable, str(root / "artifact/oneclick/make_figures.py"),
             "--tables", str(tables), "--out-dir", str(figures),
             "--bench", bench, "--budget", caption], root)


def compare_tree(actual, expected, mismatches):
    actual_files = sorted(path.relative_to(actual) for path in actual.rglob("*") if path.is_file())
    expected_files = sorted(path.relative_to(expected) for path in expected.rglob("*") if path.is_file())
    if actual_files != expected_files:
        mismatches.append(f"file set: {expected}")
        return
    for relative in expected_files:
        if not filecmp.cmp(actual / relative, expected / relative, shallow=False):
            mismatches.append(str(expected / relative))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--frozen", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--golden-dir", type=Path, required=True)
    parser.add_argument("--write-golden", action="store_true",
                        help="image-build mode: replace the derived-output goldens")
    args = parser.parse_args(argv)
    root, frozen, out, golden = (path.resolve() for path in
                                 (args.root, args.frozen, args.out, args.golden_dir))
    if not (frozen / "log").is_dir() or not (frozen / "Result").is_dir():
        parser.error("--frozen must contain log/ and Result/")
    out.mkdir(parents=True, exist_ok=True)
    mismatches = []
    regenerate_paper_tables(root, frozen, out, mismatches)
    generated = out / "derived"
    generate_oneclick_outputs(root, frozen, generated)
    if args.write_golden:
        if golden.exists():
            raise SystemExit(f"refusing to overwrite existing Round 0 goldens: {golden}")
        shutil.copytree(generated, golden)
    elif not golden.is_dir():
        mismatches.append(f"missing derived-output goldens: {golden}")
    else:
        compare_tree(generated, golden, mismatches)
    lines = ["# Round 0 — frozen-ledger reproduction", "",
             "No solver was run. Historical paper tables were regenerated from /artifact/frozen "
             "and compared byte-for-byte with the shipped table files.", "",
             f"paper tables checked: {len(PAPER_TABLES)}",
             f"derived one-click benchmarks checked: {len(BENCHES)}"]
    if mismatches:
        lines.extend(["", "## FAIL", "", *[f"- {item}" for item in mismatches]])
        (out / "ROUND0.md").write_text("\n".join(lines) + "\n")
        raise SystemExit("Round 0 parity failure: " + "; ".join(mismatches))
    lines.extend(["", "## PASS", "", "All checked table and figure bytes match their shipped golden outputs."])
    (out / "ROUND0.md").write_text("\n".join(lines) + "\n")
    print("Round 0 PASS")


if __name__ == "__main__":
    main()
