#!/usr/bin/env python3
"""Write the one-click landing page from its report and generated tables."""

import argparse
import json
from pathlib import Path


def relative_links(directory, prefix):
    return [f"- [{path.name}]({prefix}/{path.name})" for path in sorted(directory.glob("*"))
            if path.is_file()]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--budget", required=True)
    args = parser.parse_args(argv)
    report = json.loads(args.report.read_text())
    summary = report["summary"]
    counts = summary["status_counts"]
    tables = args.run_dir / "tables"
    figures = args.run_dir / "figures"
    matched = tables / "baseline_table.md"
    lines = [
        f"# ConsFlow one-click experiment — {args.bench}",
        "",
        f"> budget: {args.budget}",
        "",
        f"Benchmark: {summary['caption']}.",
        "",
        "## Per-intent status counts",
        "",
        "| status | count |",
        "|---|---:|",
        *[f"| {status} | {counts.get(status, 0)} |" for status in
          ("REFUTED", "COVERED_CHECKS_PASSED", "INCONCLUSIVE")],
        "",
        "## Matched baseline table",
        "",
    ]
    if matched.is_file():
        lines.extend(matched.read_text().strip().splitlines())
    else:
        lines.append("`baseline_table.md` was not produced.")
    lines.extend([
        "",
        "## Claim boundary",
        "",
        summary["claim_boundary"],
        "",
        "## Outputs",
        "",
        "- [Driver report](tables/report.md)",
        "- [Report JSON](tables/report.json)",
        *relative_links(tables, "tables"),
        *relative_links(figures, "figures"),
        "",
        "The driver report and JSON are also copied into `tables/` for this artifact run.",
        "",
    ])
    (args.run_dir / "SUMMARY.md").write_text("\n".join(lines))


if __name__ == "__main__":
    main()
