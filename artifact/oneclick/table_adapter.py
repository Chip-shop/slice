#!/usr/bin/env python3
"""Small run-directory adapters for the frozen artifact table generators.

The historical generators keep their no-argument frozen-ledger behaviour.
When one-click passes --log, they delegate here and emit a compact, per-run
table from exactly that run's ledgers.
"""

import argparse
import collections
import csv
import json
import statistics
from pathlib import Path


DECIDED = {"proved", "refuted"}
STATUS_ORDER = ("REFUTED", "COVERED_CHECKS_PASSED", "INCONCLUSIVE")


def load_json(path):
    return json.loads(path.read_text())


def load_jsonl(path):
    if not path or not path.is_file():
        return []
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def top_instance(rows):
    instances = sorted({row["instance"] for row in rows},
                       key=lambda value: (value.count("."), value))
    if not instances:
        raise SystemExit("oneclick tables: verdicts.json has no rows")
    return instances[0]


def depth(instance, top):
    return instance.count(".") - top.count(".")


def direct_rows(rows, top):
    """Use the same direct-row preference as the end-to-end report."""
    chosen = {}
    for row in rows:
        if row.get("instance") != top:
            continue
        prop = row.get("property")
        if not prop:
            continue
        old = chosen.get(prop)
        if old is None or (row.get("class") == "baseline" and
                           old.get("class") != "baseline") or \
                (row.get("class") == old.get("class")):
            chosen[prop] = row
    return chosen


def intents(rows, top, baseline):
    grouped = collections.defaultdict(list)
    for row in rows:
        grouped[row["property"]].append(row)
    output = []
    for prop in sorted(grouped):
        all_rows = grouped[prop]
        assert_rows = [row for row in all_rows if row.get("status") != "assume-only"]
        if not assert_rows:
            continue
        assert_rows.sort(key=lambda row: (depth(row["instance"], top), row["instance"]))
        statuses = {row.get("status") for row in assert_rows}
        if "refuted" in statuses:
            consflow = "REFUTED"
        elif "proved" in statuses:
            consflow = "COVERED_CHECKS_PASSED"
        else:
            consflow = "INCONCLUSIVE"
        decided_depths = [depth(row["instance"], top) for row in assert_rows
                          if row.get("status") in DECIDED]
        top_row = next((row for row in assert_rows if row["instance"] == top), None)
        direct = baseline.get(prop)
        output.append({
            "property": prop,
            "consflow_status": consflow,
            "baseline_status": direct.get("status") if direct else
                (top_row.get("status") if top_row else "no top landing"),
            "baseline_source": "direct" if direct else "transported top landing",
            "baseline_seconds": direct.get("seconds") if direct else
                (top_row.get("seconds") if top_row else None),
            "baseline_peak_rss_kb": direct.get("peak_rss_kb") if direct else
                (top_row.get("peak_rss_kb") if top_row else None),
            "landing_statuses": "; ".join(
                f"{row['instance']}={row.get('status', '-')}" for row in assert_rows),
            "shallowest_decided_depth": min(decided_depths) if decided_depths else None,
            "first_refuting_instance": next(
                (row["instance"] for row in assert_rows if row.get("status") == "refuted"), None),
        })
    return output


def numeric(value):
    return value if isinstance(value, (int, float)) else None


def format_value(value):
    if value is None:
        return "-"
    if isinstance(value, float):
        return f"{value:.3f}".rstrip("0").rstrip(".")
    return str(value)


def write_table(kind, title, caption, fields, rows, out_dir):
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / f"{kind}.csv"
    md_path = out_dir / f"{kind}.md"
    with csv_path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({field: "" if row.get(field) is None else row.get(field, "")
                             for field in fields})
    md = [f"# {title}", "", f"> budget: {caption}", "",
          "| " + " | ".join(fields) + " |",
          "|" + "|".join("---" for _ in fields) + "|"]
    for row in rows:
        values = [format_value(row.get(field)).replace("|", "\\|").replace("\n", " ")
                  for field in fields]
        md.append("| " + " | ".join(values) + " |")
    if not rows:
        md.append("| " + " | ".join("-" for _ in fields) + " |")
    md.append("")
    md_path.write_text("\n".join(md))
    return md_path, csv_path


def baseline_table(bench, rows, baseline, caption, out_dir):
    data = intents(rows, top_instance(rows), baseline)
    return write_table(
        "baseline_table", "Matched top baseline and ConsFlow status", caption,
        ["property", "baseline_status", "baseline_source", "consflow_status",
         "shallowest_decided_depth", "baseline_seconds", "baseline_peak_rss_kb",
         "landing_statuses"], data, out_dir)


def mem_by_depth(bench, rows, baseline_rows, caption, out_dir):
    top = top_instance(rows)
    grouped = collections.defaultdict(list)
    for row in rows:
        seconds, peak = numeric(row.get("seconds")), numeric(row.get("peak_rss_kb"))
        if seconds is None or peak is None:
            continue
        grouped[("module", depth(row["instance"], top))].append((seconds, peak, row.get("status")))
    for row in baseline_rows:
        seconds, peak = numeric(row.get("seconds")), numeric(row.get("peak_rss_kb"))
        if seconds is None or peak is None:
            continue
        grouped[("baseline", 0)].append((seconds, peak, row.get("status")))
    data = []
    for (side, level), values in sorted(grouped.items()):
        seconds = [value[0] for value in values]
        peaks = [value[1] / (1024 * 1024) for value in values]
        data.append({"bench": bench, "side": side, "depth": level,
                     "attempts": len(values),
                     "mean_seconds": round(statistics.mean(seconds), 3),
                     "mean_peak_rss_gib": round(statistics.mean(peaks), 3),
                     "max_peak_rss_gib": round(max(peaks), 3),
                     "decided": sum(value[2] in DECIDED for value in values)})
    return write_table(
        "mem_by_depth", "Per-landing time and peak memory by depth", caption,
        ["bench", "side", "depth", "attempts", "mean_seconds",
         "mean_peak_rss_gib", "max_peak_rss_gib", "decided"], data, out_dir)


def rq1_table(bench, rows, caption, out_dir):
    transport = collections.Counter(row.get("result", "not recorded") for row in rows)
    data = [{"bench": bench, "transport_result": result, "landings": count}
            for result, count in sorted(transport.items())]
    return write_table("rq1_tables", "RQ1 transport outcomes", caption,
                       ["bench", "transport_result", "landings"], data, out_dir)


def rq2_table(bench, verdicts, caption, out_dir):
    tiers = collections.Counter(row.get("premise_tier") or "not recorded"
                                for row in verdicts
                                if row.get("status") != "assume-only")
    data = [{"bench": bench, "premise_tier": tier, "landings": count}
            for tier, count in sorted(tiers.items())]
    return write_table("rq2_tables", "RQ2 premise tiers", caption,
                       ["bench", "premise_tier", "landings"], data, out_dir)


def rq3_table(bench, intent_rows, caption, out_dir):
    data = [{"bench": bench, "property": row["property"],
             "first_refuting_instance": row["first_refuting_instance"],
             "consflow_status": row["consflow_status"],
             "landing_statuses": row["landing_statuses"]}
            for row in intent_rows if row["consflow_status"] == "REFUTED"]
    return write_table("rq3_tables", "RQ3 refutation attribution", caption,
                       ["bench", "property", "first_refuting_instance",
                        "consflow_status", "landing_statuses"], data, out_dir)


def rq4_table(bench, intent_rows, caption, out_dir):
    return write_table(
        "rq4_tables", "RQ4 matched feasibility by source intent", caption,
        ["bench", "property", "baseline_status", "baseline_source",
         "consflow_status", "shallowest_decided_depth", "baseline_seconds",
         "baseline_peak_rss_kb"],
        [{"bench": bench, **row} for row in intent_rows], out_dir)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kind", required=True,
                        choices=("baseline_table", "mem_by_depth", "rq1_tables",
                                 "rq2_tables", "rq3_tables", "rq4_tables"))
    parser.add_argument("--log", type=Path, required=True,
                        help="run ledger directory containing verdicts.json")
    parser.add_argument("--baseline-log", type=Path,
                        help="paired direct-baseline ledger directory")
    parser.add_argument("--products", type=Path,
                        help="paired product directory (accepted for a uniform adapter API)")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--bench", help="benchmark label (default: ledger directory name)")
    parser.add_argument("--budget", default="budget not recorded")
    args = parser.parse_args(argv)

    verdicts = load_json(args.log / "verdicts.json").get("verdicts")
    if not isinstance(verdicts, list):
        raise SystemExit(f"oneclick tables: missing verdicts list in {args.log / 'verdicts.json'}")
    transport_doc = load_json(args.log / "transport.json")
    transport = transport_doc.get("transports", [])
    baseline_rows = load_jsonl(args.baseline_log / "redemption.jsonl"
                               if args.baseline_log else None)
    bench = args.bench or args.log.name
    top = top_instance(verdicts)
    baseline = direct_rows(baseline_rows, top)
    intent_rows = intents(verdicts, top, baseline)

    if args.kind == "baseline_table":
        baseline_table(bench, verdicts, baseline, args.budget, args.out_dir)
    elif args.kind == "mem_by_depth":
        mem_by_depth(bench, verdicts, baseline_rows, args.budget, args.out_dir)
    elif args.kind == "rq1_tables":
        rq1_table(bench, transport, args.budget, args.out_dir)
    elif args.kind == "rq2_tables":
        rq2_table(bench, verdicts, args.budget, args.out_dir)
    elif args.kind == "rq3_tables":
        rq3_table(bench, intent_rows, args.budget, args.out_dir)
    else:
        rq4_table(bench, intent_rows, args.budget, args.out_dir)


if __name__ == "__main__":
    main()
