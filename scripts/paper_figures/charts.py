"""Publication plots and legible table previews from the retained snapshot."""

import html
import math
import textwrap
from collections import Counter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Patch
from matplotlib.ticker import FuncFormatter, MaxNLocator

from .dataset import DESIGNS, LABELS, RAW_STATES
from .export import ARM_LABELS, OVERVIEW_STATES, display, overview_counts


COLORS = {"verified": "#0072B2", "proved": "#0072B2", "refuted": "#D55E00",
          "refuted-below": "#E69F00", "bounded-clean": "#56B4E9", "unknown": "#B7BEC7",
          "not-run": "#F1F2F4", "reused": "#CC79A7"}
NAMES = {"verified": "Verified", "proved": "Proved", "refuted": "Refuted",
         "refuted-below": "Top unresolved", "bounded-clean": "Bounded-clean",
         "unknown": "Unknown", "not-run": "Not run"}


def setup():
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 9, "axes.titlesize": 11,
        "axes.labelsize": 9, "legend.fontsize": 8, "xtick.labelsize": 8,
        "ytick.labelsize": 8, "pdf.fonttype": 42, "ps.fonttype": 42,
        "axes.spines.top": False, "axes.spines.right": False,
        "savefig.facecolor": "white", "axes.axisbelow": True,
    })


def page(title, note, ncols=1, size=(10, 4.3)):
    fig, axes = plt.subplots(1, ncols, figsize=size, squeeze=False, layout="constrained")
    fig.get_layout_engine().set(rect=(0, 0.16, 1, 0.76))
    fig.suptitle(title, fontsize=13, fontweight="bold", y=0.99)
    fig.text(0.02, 0.025, textwrap.fill(note, 130), fontsize=8, va="bottom", color="#4B5563")
    return fig, list(axes[0])


def outcome_plot(data):
    fig, axes = page("Verification feedback for locally checkable properties", "Same locally checkable properties in every row. All depth excludes top-level checks and proofs that depend on them. Refuted includes local counterexamples; Top confirmation is shown separately. Completed local Coral supplements are included.", 3, (11, 4.8))
    for ax, design in zip(axes, DESIGNS):
        rows = [r for r in data["conclusions"] if r["design"] == design]
        for y, row in enumerate(rows):
            left = 0
            counts = overview_counts(row)
            for state in OVERVIEW_STATES:
                n = counts[state]
                if not n:
                    continue
                width = 100 * n / row["total"]
                ax.barh(y, width, left=left, color=COLORS[state], height=0.58,
                        edgecolor="white", hatch="///" if state == "not-run" else None)
                if width >= 7:
                    ax.text(left + width / 2, y, str(n), ha="center", va="center",
                            color="white" if state in ("verified", "refuted") else "#202C3D", fontsize=9)
                else:
                    ax.annotate(str(n), xy=(left + width / 2, y - 0.29),
                                xytext=(left + width / 2, y - 0.43),
                                ha="center", va="bottom", fontsize=9, color="#202C3D",
                                arrowprops={"arrowstyle": "-", "color": "#4B5563", "lw": 0.7})
                left += width
        ax.set_title(f"{LABELS[design]} · {rows[0]['total']} properties")
        ax.set_yticks(range(3), [ARM_LABELS[r["arm"]] for r in rows])
        ax.set_ylim(len(rows) - 0.5, -0.65)
        ax.set_xlim(0, 100)
        ax.set_xlabel("Source properties (%)")
    fig.legend(handles=[Patch(facecolor=COLORS[s], label=NAMES[s], hatch="///" if s == "not-run" else None)
                        for s in OVERVIEW_STATES], ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.11), frameon=False)
    return fig


def refutation_confirmation(data):
    fig, axes = page("Confirmation of counterexample feedback", "Breakdown of the overview's Refuted category. Top-unresolved cases have local counterexamples whose feasibility at Top remains unknown. Manual investigation effort was not measured.", 3, (11, 4.8))
    states = ("refuted", "refuted-below")
    for ax, design in zip(axes, DESIGNS):
        rows = [r for r in data["conclusions"] if r["design"] == design]
        maximum = max(1, max(sum(r[s] for s in states) for r in rows))
        for y, row in enumerate(rows):
            left = 0
            for state in states:
                n = row[state]
                if not n:
                    continue
                ax.barh(y, n, left=left, color=COLORS[state], height=0.58, edgecolor="white")
                if n / maximum >= 0.07:
                    ax.text(left + n / 2, y, str(n), ha="center", va="center",
                            color="white" if state == "refuted" else "#202C3D", fontsize=9)
                else:
                    ax.annotate(str(n), xy=(left + n / 2, y - 0.29),
                                xytext=(left + n / 2, y - 0.43),
                                ha="center", va="bottom", fontsize=9, color="#202C3D",
                                arrowprops={"arrowstyle": "-", "color": "#4B5563", "lw": 0.7})
                left += n
            if left == 0:
                ax.text(0, y, "Not run" if row["not-run"] == row["total"] else "0",
                        ha="left", va="center", color="#4B5563", fontsize=9)
        ax.set_title(LABELS[design])
        ax.set_yticks(range(len(rows)), [ARM_LABELS[r["arm"]] for r in rows])
        ax.set_ylim(len(rows) - 0.5, -0.65)
        ax.set_xlim(0, maximum * 1.08)
        ax.xaxis.get_major_locator().set_params(integer=True)
        ax.set_xlabel("Properties in Refuted category")
    fig.legend(handles=[Patch(facecolor=COLORS["refuted"], label="Top confirmed"),
                        Patch(facecolor=COLORS["refuted-below"], label="Top unresolved")],
               ncol=2, loc="lower center", bbox_to_anchor=(0.5, 0.11), frameon=False)
    return fig


def time_scatter(data):
    fig, axes = page("Deepest and Top check times for locally checkable properties", "Only locally checkable properties proved by all three approaches. Single adopted checks, excluding generation, replay, qualification and earlier trials. Budgets, runtime versions and concurrency differ.", 2, (10, 5.1))
    for ax, design, summary in zip(axes, DESIGNS[:2], data["timing"]):
        rows = [r for r in data["proof_pairs"] if r["design"] == design]
        ax.scatter([r["direct_check_s"] for r in rows], [r["local_check_s"] for r in rows],
                   marker="o", c="#0072B2", alpha=0.65, s=28, label=f"Properties (n={len(rows)})",
                   linewidths=0.4, edgecolors="white")
        times = [r[k] for r in rows for k in ("local_check_s", "direct_check_s")]
        lo, hi = 10 ** math.floor(math.log10(min(times))), 10 ** math.ceil(math.log10(max(times)))
        ax.plot([lo, hi], [lo, hi], "--", color="#77808E", linewidth=1, label="Equal time")
        ax.set(xscale="log", yscale="log", xlim=(lo, hi), ylim=(lo, hi),
               xlabel="Top check (s)", ylabel="Deepest check (s)")
        ax.set_title(f"{LABELS[design]} · n={len(rows)}\nSum(Top) / sum(Deepest) = {summary['direct_over_local_sum']:.2f}×")
        ax.legend(loc="upper left", frameon=False)
        ax.grid(True, which="major", color="#E5E7EB", linewidth=0.6)
    return fig


def time_curve(data):
    fig, axes = page("Total proof-check time per locally checkable property", "Same properties on all three curves. All depth sums checks below top only; Deepest and Top each use one check. Earlier retries and generation/replay are excluded. Budgets, runtime versions and concurrency differ.", 2, (10, 4.7))
    for ax, design in zip(axes, DESIGNS[:2]):
        rows = [r for r in data["proof_distribution"] if r["design"] == design]
        for key, label, color, style in (
                ("local_check_s", "Deepest", "#0072B2", "-"),
                ("all_depth_check_s", "All depth", "#009E73", "--"),
                ("direct_check_s", "Top", "#D55E00", "-")):
            times = sorted(r[key] for r in rows)
            ax.step([times[0] * 0.95] + times, [0] + list(range(1, len(times) + 1)),
                    where="post", label=label, color=color, linestyle=style, linewidth=1.8)
        ax.set_xscale("log")
        ax.set_title(f"{LABELS[design]} · {len(rows)} common source proofs")
        ax.set_xlabel("Total check time per property (s)")
        ax.set_ylabel("Properties within time threshold")
        ax.set_ylim(0, len(rows) * 1.06)
        ax.legend(frameon=False)
        ax.grid(True, color="#E5E7EB", linewidth=0.6)
    return fig


def first_refutation_curve(data):
    fig, axes = page("First refutation time per property", "Same properties refuted by all three approaches. All depth counts below-top checks up to the first counterexample. Earlier trials and replay/confirmation are excluded. Budgets and runtime versions differ. PLENA Top is not run.", 2, (10, 4.7))
    for ax, design in zip(axes, DESIGNS[:2]):
        rows = [r for r in data["first_refutation_distribution"] if r["design"] == design]
        all_times = [r[f"{side}_first_refute_s"] for r in rows for side in ("local", "all_depth", "direct")]
        lo, hi = min(all_times) * 0.9, max(all_times) * 1.08
        for key, label, color, style, width in (
                ("local_first_refute_s", "Deepest", "#0072B2", "-", 2.6),
                ("all_depth_first_refute_s", "All depth", "#009E73", "--", 1.8),
                ("direct_first_refute_s", "Top", "#D55E00", "-", 1.8)):
            times = sorted(r[key] for r in rows)
            ax.step([lo] + times + [hi], [0] + list(range(1, len(times) + 1)) + [len(times)],
                    where="post", label=label, color=color, linestyle=style, linewidth=width)
        ax.set_xscale("log")
        ax.set_xlim(lo, hi)
        if hi / lo < 10:
            ax.xaxis.set_major_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
            ax.xaxis.set_minor_formatter(FuncFormatter(lambda value, _: f"{value:g}"))
        ax.set_title(f"{LABELS[design]} · {len(rows)} common refuted properties")
        ax.set_xlabel("Check time to first counterexample (s)")
        ax.set_ylabel("Properties within time threshold")
        ax.set_ylim(0, len(rows) * 1.06)
        ax.yaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        ax.legend(frameon=False)
        ax.grid(True, color="#E5E7EB", linewidth=0.6)
    return fig


def plena_depth(data):
    fig, (ax,) = page("PLENA: deep counterexamples excluded at an intermediate level", "Seven locally checkable properties from four templates. Only below-top checks are shown. Each cell gives its adopted check time, excluding earlier retries. A qualifying intermediate proof excludes the deeper counterexample.", size=(10.5, 5.4))
    entries = [r["source_entry"] for r in data["plena_cases"]]
    max_depth = max(r["depth"] for r in data["plena_cells"])
    cells = {(r["source_entry"], r["depth"]): r for r in data["plena_cells"]}
    for y, entry in enumerate(entries):
        for x in range(1, max_depth + 1):
            row = cells.get((entry, x))
            color = COLORS[row["verdict"]] if row else "#F6F7F9"
            ax.add_patch(plt.Rectangle((x - 0.5, y - 0.5), 1, 1, facecolor=color, edgecolor="white", linewidth=2))
            label = "—"
            if row:
                word = "Local CE" if row["verdict"] == "refuted" else NAMES[row["verdict"]]
                label = f"{word}\n{row['elapsed_s']:.1f} s"
            ax.text(x, y, label, ha="center", va="center", fontsize=8,
                    color="white" if row and row["verdict"] in ("proved", "refuted") else "#202C3D")
    ax.set(xlim=(0.5, max_depth + 0.5), ylim=(len(entries) - 0.5, -0.5))
    ax.set_xticks(range(1, max_depth + 1), [f"Depth {i}" for i in range(1, max_depth + 1)])
    ax.set_yticks(range(len(entries)), [entry.split(".")[-1] for entry in entries])
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    return fig


def assume_ablation(data):
    fig, axes = page("Local verification with and without propagated assumptions", "Locally checkable properties with matching first attempts: same below-top module and runtime version, with/without generated assumptions. Only the first 60-second attempt is shown. Bounded only is not a proof.", 3, (11, 4.8))
    for ax, design in zip(axes, DESIGNS):
        row = next(r for r in data["ablation_summary"] if r["design"] == design)
        for y, side in enumerate(("with", "without")):
            left = 0
            for state in RAW_STATES:
                count = row[f"{side}_{state}"]
                if count:
                    ax.barh(y, count, left=left, color=COLORS[state], height=0.45, edgecolor="white")
                    center = left + count / 2
                    if count / row["pairs"] < 0.07:
                        ax.annotate(str(count), (center, y - 0.225), xytext=(0, 10),
                                    textcoords="offset points", ha="center", va="bottom",
                                    arrowprops=dict(arrowstyle="-", color="#4B5563", lw=0.7))
                    else:
                        ax.text(center, y, str(count), ha="center", va="center",
                                color="white" if state in ("proved", "refuted") else "#202C3D")
                left += count
        ax.set_title(f"{LABELS[design]} · {row['pairs']} properties")
        ax.set_yticks([0, 1], ["With\nassumptions", "Without\nassumptions"])
        ax.set_ylim(1.5, -0.65)
        ax.set_xlim(0, row["pairs"] * 1.03)
        ax.set_xlabel("Properties")
        ax.xaxis.set_major_locator(MaxNLocator(nbins=5, integer=True))
        ax.grid(axis="x", color="#E5E7EB", linewidth=0.6)
    labels = ("Proved", "Local counterexample", "Bounded only", "Unknown")
    fig.legend(handles=[Patch(facecolor=COLORS[s], label=label) for s, label in zip(RAW_STATES, labels)],
               ncol=4, loc="lower center", bbox_to_anchor=(0.5, 0.11), frameon=False)
    return fig


def supplements(data):
    rows = data["supplements"]
    before = Counter(r["before"] for r in rows)
    after = Counter("reused" if r["action"] == "reuse-identical-direct" else r["after"] for r in rows)
    fig, (ax,) = page(f"Coral: extending {len(rows)} unresolved local checks", "3600 s / 192 GiB per below-top Job, with shared pool memory. Three new backend counterexamples have separate Top confirmations. The other 13 checks add no decisions.", size=(10, 4.1))
    states = tuple(s for s in ("proved", "refuted", "reused", "bounded-clean", "unknown")
                   if before[s] or after[s])
    for y, tally in enumerate((before, after)):
        left = 0
        for state in states:
            n = tally[state]
            if n:
                ax.barh(y, n, left=left, color=COLORS[state], height=0.55, edgecolor="white", hatch="//" if state == "reused" else None)
                ax.text(left + n / 2, y, str(n), ha="center", va="center", color="white" if state in ("proved", "refuted", "reused") else "#202C3D")
            left += n
    ax.set_yticks([0, 1], ["Before", "After"])
    ax.invert_yaxis()
    ax.set_xlim(0, len(rows))
    ax.set_xlabel("Source properties in the extension cohort")
    labels = {"proved": "Proved", "refuted": "New local CE", "reused": "Reused Top CE", "bounded-clean": "Bounded only", "unknown": "Unknown"}
    ax.legend(handles=[Patch(facecolor=COLORS[s], label=labels[s], hatch="//" if s == "reused" else None)
                       for s in states], loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=len(states), frameon=False)
    return fig


def table_figure(table):
    height = 1.8 + 0.35 * (len(table["rows"]) + 1)
    fig, (ax,) = page(table["title"], table["note"], size=(12, height))
    ax.axis("off")
    header = ["\n".join(textwrap.wrap(v, 15)) for v in table["headers"]]
    rendered = ax.table(cellText=[[display(v) for v in row] for row in table["rows"]],
                        colLabels=header, cellLoc="center", loc="center")
    rendered.auto_set_font_size(False)
    rendered.set_fontsize(8)
    rendered.auto_set_column_width(list(range(len(header))))
    rendered.scale(1, 1.65)
    for (row, col), cell in rendered.get_celld().items():
        cell.set_edgecolor("white")
        if row == 0:
            cell.set_facecolor("#21354D")
            cell.set_text_props(color="white", weight="bold")
            cell.set_height(cell.get_height() * 1.4)
        else:
            cell.set_facecolor("#EDF3F8" if row % 2 else "#F8FAFC")
    return fig


def render(data, tables, out, dpi=180):
    setup()
    directory = out / "figures"
    directory.mkdir(exist_ok=True)
    charts = [
        ("01_source_outcomes", outcome_plot),
        ("04_proof_time_distribution", time_curve),
        ("10_first_refutation_time", first_refutation_curve), ("06_plena_depth_cases", plena_depth),
        ("07_assumption_ablation", assume_ablation), ("08_coral_supplements", supplements),
        ("09_refutation_confirmation", refutation_confirmation),
        ("03_proof_time_pairs", time_scatter),
    ]
    gallery = []
    with PdfPages(out / "evaluation.pdf", metadata={"Title": "ConsFlow evaluation — October 27 snapshot"}) as pdf:
        def save(name, fig):
            fig.savefig(directory / f"{name}.pdf", bbox_inches="tight")
            fig.savefig(directory / f"{name}.png", dpi=dpi, bbox_inches="tight")
            pdf.savefig(fig, bbox_inches="tight")
            gallery.append(name)
            plt.close(fig)

        first_table = next(table for table in tables if table["name"] == "propagation")
        save("table_propagation", table_figure(first_table))
        for name, plot in charts:
            save(name, plot(data))
        for table in tables:
            if table["name"] not in ("propagation", "matched_depth"):
                save("table_" + table["name"], table_figure(table))
    body = ["<!doctype html><html lang='en'><meta charset='utf-8'><title>ConsFlow evaluation</title>",
            "<style>body{max-width:1100px;margin:2em auto;font:16px sans-serif;color:#21354d}img{width:100%;height:auto}section{border-top:1px solid #ddd;padding-top:1em;margin-top:2em}a{color:#0072b2}</style>",
            "<h1>ConsFlow evaluation — October 27 snapshot</h1>",
            "<p><a href='evaluation.pdf'>All figures (PDF)</a> · <a href='README.md'>Definitions and limits</a> · <a href='tables/'>Tables</a> · <a href='data/'>Per-property data</a></p>",
            "<p>Table 1 covers all source properties. Every later figure/table uses only properties with a complete below-top check: Tiny 17, Coral 259, PLENA 106 (or a stated subset of these).</p>",
            "<p><b>Deepest</b>: deepest eligible below-top placement. <b>All depth</b>: eligible placements below top only. <b>Top</b>: the root check for those same properties. Replay and Top confirmations are reported separately from local check times.</p>",
            "<p>The overview merges local counterexamples and Top-confirmed violations into <b>Refuted</b>. See <a href='figures/09_refutation_confirmation.pdf'>confirmation breakdown</a> for the distinction; unresolved cases need further investigation. Manual effort was not measured.</p>",
            "<p>Both Deepest and All depth include the 16 below-top Coral extensions. All depth proof support excludes top-level proofs. <a href='data/paper_cohort.csv'>Included properties</a> · <a href='data/all_depth_scope.csv'>All depth proof support</a> · <a href='data/all_depth_reuse.csv'>Supplement reuse</a>.</p>",
            "<p>The PLENA Top arm is not run in this snapshot. All depth proof time sums adopted below-top checks for each property; first-refutation time stops at the first counterexample in recorded check order. Deepest and Top use one check. These are check times, excluding earlier trials and replay/confirmation, not end-to-end latency.</p>",
            "<p>The first-refutation curves compare the same 2 Tiny and 21 Coral properties refuted by all three approaches. Two additional Coral local CEs with unresolved Top checks are outside this paired time comparison. Three Coral supplemental check times are reused by both local approaches.</p>"]
    body += [f"<section><h2>{html.escape(name)}</h2><a href='figures/{name}.pdf'>Vector PDF</a><img src='figures/{name}.png' alt='{html.escape(name)}'></section>" for name in gallery]
    body.append("</html>")
    (out / "index.html").write_text("\n".join(body))
    return gallery
