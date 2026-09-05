#!/usr/bin/env python3
"""Render optional one-click figures from table CSVs only."""

import argparse
import collections
import csv
from pathlib import Path


SVG_METADATA = {"Date": "1970-01-01T00:00:00"}


def save_svg(fig, path):
    fig.savefig(path, format="svg", metadata=SVG_METADATA)


def rows(path):
    if not path.is_file():
        return []
    with path.open(newline="") as handle:
        return list(csv.DictReader(handle))


def number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def status_figure(plt, table_dir, out_dir, bench, budget):
    data = rows(table_dir / "baseline_table.csv")
    if not data:
        return "status_by_side: baseline_table.csv has no rows"
    left = collections.Counter(row["baseline_status"] for row in data)
    right = collections.Counter(row["consflow_status"] for row in data)
    labels = sorted(set(left) | set(right))
    fig, ax = plt.subplots(figsize=(7, 4))
    bottoms = [0, 0]
    colors = plt.get_cmap("tab20").colors
    for index, label in enumerate(labels):
        values = [left[label], right[label]]
        ax.bar([0, 1], values, bottom=bottoms, label=label,
               color=colors[index % len(colors)])
        bottoms = [bottom + value for bottom, value in zip(bottoms, values)]
    ax.set_xticks([0, 1], ["Baseline (top)", "ConsFlow intents"])
    ax.set_ylabel("source intents")
    ax.set_title(f"{bench}: status by side ({budget})")
    ax.legend(fontsize="small")
    fig.tight_layout()
    save_svg(fig, out_dir / "status_by_side.svg")
    plt.close(fig)
    return None


def memory_figure(plt, table_dir, out_dir, bench, budget):
    data = [row for row in rows(table_dir / "mem_by_depth.csv")
            if row.get("side") == "module"]
    points = [(number(row.get("depth")), number(row.get("max_peak_rss_gib")),
               number(row.get("mean_peak_rss_gib"))) for row in data]
    points = [point for point in points if None not in point]
    if not points:
        return "memory_by_depth: no measured module-level cost rows"
    points.sort()
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot([point[0] for point in points], [point[1] for point in points],
            marker="o", label=f"{bench} max")
    ax.scatter([point[0] for point in points], [point[2] for point in points],
               marker="x", label=f"{bench} mean")
    memory_gib = number(budget.split(" / ")[1].split()[0]) if " / " in budget else None
    if memory_gib is not None:
        ax.axhline(memory_gib, linestyle="--", color="red", label="per-attempt cap")
    ax.set_xlabel("landing depth (top = 0)")
    ax.set_ylabel("peak RSS (GiB)")
    ax.set_title(f"{bench}: memory by depth ({budget})")
    ax.legend(fontsize="small")
    fig.tight_layout()
    save_svg(fig, out_dir / "memory_by_depth.svg")
    plt.close(fig)
    return None


def decided_figure(plt, table_dir, out_dir, bench, budget):
    data = rows(table_dir / "baseline_table.csv")
    counts = collections.Counter()
    for row in data:
        value = number(row.get("shallowest_decided_depth"))
        if value is not None:
            counts[int(value)] += 1
    if not counts:
        return "decided_by_depth: no decided intents in baseline_table.csv"
    depths = sorted(counts)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(depths, [counts[depth] for depth in depths])
    ax.set_xlabel("shallowest deciding landing depth (top = 0)")
    ax.set_ylabel("source intents")
    ax.set_title(f"{bench}: where intents are decided ({budget})")
    fig.tight_layout()
    save_svg(fig, out_dir / "decided_by_depth.svg")
    plt.close(fig)
    return None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tables", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--bench", required=True)
    parser.add_argument("--budget", required=True)
    args = parser.parse_args(argv)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    try:
        import matplotlib.pyplot as plt
    except ImportError as error:
        (args.out_dir / "SKIPPED.md").write_text(
            f"figures skipped: matplotlib is unavailable ({error})\n")
        print("figures skipped: matplotlib is unavailable")
        return
    plt.rcParams["svg.hashsalt"] = "consflow-oneclick"
    skipped = []
    for render in (status_figure, memory_figure, decided_figure):
        reason = render(plt, args.tables, args.out_dir, args.bench, args.budget)
        if reason:
            skipped.append(reason)
    if skipped:
        (args.out_dir / "SKIPPED.md").write_text("\n".join(skipped) + "\n")
        print("; ".join(skipped))


if __name__ == "__main__":
    main()
