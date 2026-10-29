#!/usr/bin/env python3
"""One command to export the retained ConsFlow paper tables and figures."""

import argparse
import os
import sys
from pathlib import Path


def main():
    repository = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment-root", type=Path, default=repository / "experiment",
                        help="Root containing the retained October 27 snapshot inputs")
    parser.add_argument("--out", type=Path,
                        help="Output directory under docs/ or the experiment root (default: docs/evaluation)")
    parser.add_argument("--dpi", type=int, default=180, help="PNG resolution; PDF remains vector")
    args = parser.parse_args()
    root = args.experiment_root.resolve()
    docs = (repository / "docs").resolve()
    out = (args.out or docs / "evaluation").resolve()
    if docs not in out.parents and root not in out.parents:
        parser.error("--out must be a subdirectory of docs/ or --experiment-root")
    if not 72 <= args.dpi <= 600:
        parser.error("--dpi must be between 72 and 600")
    # Keep both bytecode and the Matplotlib font cache in the experiment tree.
    sys.dont_write_bytecode = True
    os.environ["MPLCONFIGDIR"] = str(root / ".plot-cache")
    from paper_figures.dataset import load
    from paper_figures.resource_limits import write_database
    from paper_figures.export import ARM_LABELS, OVERVIEW_STATES, export, overview_counts
    try:
        from paper_figures.charts import render
    except ImportError as error:
        parser.exit(2, f"Plotting dependency unavailable: {error}\n"
                    "Install with: python -m pip install -r scripts/paper_figures/requirements.txt\n")
    try:
        data = load(root)
        write_database(data, root / "paper-resources" / "results.sqlite")
        tables = export(data, out)
        figures = render(data, tables, out, args.dpi)
    except (OSError, ValueError) as error:
        parser.exit(1, f"Cannot render retained results: {error}\n")
    print(f"Saved {len(figures)} PDF/PNG figures (including table previews), {len(tables)} summary tables.")
    print(f"Gallery: {out / 'index.html'}")
    print(f"Combined PDF: {out / 'evaluation.pdf'}")
    print(f"Resource accounting: {root / 'paper-resources' / 'results.sqlite'}")
    print("Verification feedback: verified / refuted (Top confirmed + local CE) / unknown / pending")
    for row in data["conclusions"]:
        overview = overview_counts(row)
        counts = " / ".join(str(overview[s]) for s in OVERVIEW_STATES)
        print(f"  {row['design']:12} {ARM_LABELS[row['arm']]:12} {counts}")
    print("Read saved results only; no verification task was started.")


if __name__ == "__main__":
    main()
