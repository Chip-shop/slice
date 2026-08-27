#!/usr/bin/env python3
"""Append completed N5 campaign evidence to the premise-tier report."""

import argparse
import json
from pathlib import Path


BENCHES = ("coral-npu", "PLENA_full", "tiny-tpu")


def snapshot_proof(root):
    before = json.loads((root / "frozen-mtimes-before.json").read_text())
    after = json.loads((root / "frozen-mtimes-after.json").read_text())
    return len(before), before == after


def markdown_cell(value):
    return str(value).replace("|", "\\|")


def n5a_section(root, date):
    paths, unchanged = snapshot_proof(root)
    run_name = root.name
    lines = [
        f"## N5a byte-stability campaign ({date})",
        "",
        f"Run root: `{root}/`; console logs: `log/console/{run_name}-<bench>.log`.",
        "",
        "The current binary was run serially with `--no-symeval --prove --escalate sby`. "
        "`test/tools/n5_ledger_diff.py` compared `verdicts.json`, `transport.json`, "
        "and `discharge.json` recursively, allowing only the new ledger-root paths "
        "and a literal `timestamp` field. No SHA validation was used.",
        "",
    ]
    for bench in BENCHES:
        lines += [f"### {bench}", "", "```text",
                  (root / bench / "n5a-diff.log").read_text().rstrip(), "```", ""]
    lines += [
        "Frozen-ledger mtime proof: "
        f"`frozen-mtimes-before.json` and `frozen-mtimes-after.json` "
        f"match for all {paths} recorded frozen paths: **{'PASS' if unchanged else 'BLOCKER'}**.",
    ]
    return "\n".join(lines)


def n5b_section(root, date):
    paths, unchanged = snapshot_proof(root)
    run_name = root.name
    summaries = {
        bench: json.loads((root / bench / "summary.json").read_text())
        for bench in BENCHES
    }
    lines = [
        f"## N5b recovery measurement ({date})",
        "",
        f"Run root: `{root}/`; console logs: `log/console/{run_name}-<bench>.log`.",
        "",
        "Each benchmark used `--symeval` with the default cone cap (2,000), "
        "default symbolic-evaluation timeout (60 s), and no cross-check. The "
        "cvc5 timing wrapper records only obligation calls; extractor-only "
        "partial/failed candidates do not have a solver edge time. Peak RSS is "
        "the 1-second sampled sum of the `veval` child process tree.",
        "",
        "| Benchmark | Candidate edges | Full | Partial | Failed | Timed obligations | Median edge time (s) | Peak RSS (KiB) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for bench, summary in summaries.items():
        rss = summary["peak_rss"]
        median = summary["median_edge_seconds"]
        lines.append(
            f"| {bench} | {summary['candidate_edges']} | {summary['full']} | "
            f"{summary['partial']} | {summary['failed']} | {summary['timed_obligations']} | "
            f"{'n/a' if median is None else f'{median:.6f}'} | "
            f"{rss.get('peak_rss_kb', 'n/a')} |"
        )
    for bench, summary in summaries.items():
        lines += ["", f"### {bench}", ""]
        reasons = summary["top_failure_reasons"]
        if reasons:
            lines.append("Top failure reasons:")
            lines.append("")
            for reason in reasons:
                lines.append(f"- {reason['count']}: `{reason['reason']}`")
        else:
            lines.append("Top failure reasons: none.")
        reached = summary["previously_blocked_now_reached"]
        lines += ["", "Previously blocked landings now reached:", ""]
        if not reached:
            lines.append("None.")
        else:
            lines += [
                "| Origin | Instance | Derived property | Verdict | Tier | Symeval record(s) |",
                "|---|---|---|---|---|---|",
            ]
            for row in reached:
                lines.append(
                    "| " + " | ".join(markdown_cell(value) for value in (
                        row["origin"], row["instance"], row["property"],
                        row["verdict"], row["tier"], ", ".join(row["records"]),
                    )) + " |"
                )
        rss = summary["peak_rss"]
        lines += [
            "",
            f"RSS sampling: {rss.get('samples', 0)} samples at "
            f"{rss.get('sample_interval_s', 'n/a')} s; wall time "
            f"{rss.get('wall_seconds', 'n/a')} s.",
        ]
    lines += [
        "",
        "Frozen-ledger mtime proof: "
        f"`frozen-mtimes-before.json` and `frozen-mtimes-after.json` "
        f"match for all {paths} recorded frozen paths: **{'PASS' if unchanged else 'BLOCKER'}**.",
    ]
    return "\n".join(lines)


def blocker_section(root, stage, date):
    paths = 0
    unchanged = False
    before = root / "frozen-mtimes-before.json"
    after = root / "frozen-mtimes-after.json"
    if before.exists() and after.exists():
        paths, unchanged = snapshot_proof(root)
    lines = [
        f"## {stage} campaign BLOCKER ({date})",
        "",
        f"Run root: `{root}`.",
        "",
        (root / "status.txt").read_text().rstrip(),
    ]
    for bench in BENCHES:
        diff = root / bench / "n5a-diff.log"
        if diff.exists():
            lines += ["", f"### {bench} diff", "", "```text",
                      diff.read_text().rstrip(), "```"]
    if paths:
        lines += [
            "",
            "Frozen-ledger mtime proof: "
            f"{paths} recorded paths, {'unchanged' if unchanged else 'CHANGED'}.",
        ]
    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", required=True)
    parser.add_argument("--n5a", type=Path, required=True)
    parser.add_argument("--n5b", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--blocker", choices=("N5a", "N5b"))
    args = parser.parse_args()
    heading = f"## {args.blocker + ' campaign BLOCKER' if args.blocker else 'N5a byte-stability campaign'} ({args.date})"
    report = args.report.read_text()
    if heading in report:
        raise SystemExit(f"report already contains {heading}")
    if args.blocker:
        root = args.n5a if args.blocker == "N5a" else args.n5b
        addition = blocker_section(root, args.blocker, args.date)
    else:
        addition = n5a_section(args.n5a, args.date) + "\n\n" + n5b_section(args.n5b, args.date)
    args.report.write_text(report.rstrip() + "\n\n" + addition + "\n")


if __name__ == "__main__":
    main()
