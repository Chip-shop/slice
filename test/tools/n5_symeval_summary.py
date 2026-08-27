#!/usr/bin/env python3
"""Summarize one N5b ledger with its N5a baseline for the campaign report."""

import argparse
from collections import Counter
import json
from pathlib import Path
import statistics


def load(path):
    return json.loads(path.read_text())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("baseline", type=Path)
    parser.add_argument("recovery", type=Path)
    parser.add_argument("--times", type=Path, required=True)
    parser.add_argument("--rss", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    baseline_transport = load(args.baseline / "transport.json")["transports"]
    blocked = {
        (row["property"], row["instance"])
        for row in baseline_transport
        if row["result"] == "blocked"
    }
    recovered_transport = load(args.recovery / "transport.json")["transports"]
    verdicts = {
        (row["property"], row["instance"]): row
        for row in load(args.recovery / "verdicts.json")["verdicts"]
    }
    records = load(args.recovery / "symeval.json")
    counts = Counter(record["status"] for record in records)
    reasons = Counter(
        record["reason"] for record in records
        if record["status"] != "full" and record.get("reason")
    )

    timed = []
    if args.times.is_file():
        for line in args.times.read_text().splitlines()[1:]:
            record_id, exit_code, elapsed_seconds = line.split("\t")
            timed.append({
                "record": record_id,
                "exit_code": int(exit_code),
                "seconds": float(elapsed_seconds),
            })

    reached = []
    seen = set()
    for row in recovered_transport:
        edges = row.get("edges", [])
        if not any(edge.get("kind") == "symeval" for edge in edges):
            continue
        origin = row.get("evidence_origin", "")
        if (origin, row["instance"]) not in blocked:
            continue
        key = (origin, row["instance"], row["property"])
        if key in seen:
            continue
        seen.add(key)
        verdict = verdicts.get((row["property"], row["instance"]), {})
        reached.append({
            "origin": origin,
            "instance": row["instance"],
            "property": row["property"],
            "transport_result": row["result"],
            "verdict": verdict.get("status", "not-recorded"),
            "tier": verdict.get("premise_tier", "n/a") or "n/a",
            "records": [edge["record"] for edge in edges
                        if edge.get("kind") == "symeval" and "record" in edge],
        })
    reached.sort(key=lambda row: (row["origin"], row["instance"], row["property"]))

    report = {
        "candidate_edges": len(records),
        "full": counts["full"],
        "partial": counts["partial"],
        "failed": len(records) - counts["full"] - counts["partial"],
        "top_failure_reasons": [
            {"reason": reason, "count": count}
            for reason, count in sorted(reasons.items(), key=lambda item: (-item[1], item[0]))[:5]
        ],
        "previously_blocked_now_reached": reached,
        "timed_obligations": len(timed),
        "median_edge_seconds": statistics.median(item["seconds"] for item in timed)
        if timed else None,
        "peak_rss": load(args.rss),
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
