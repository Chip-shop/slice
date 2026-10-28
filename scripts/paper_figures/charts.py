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
    fig, axes = page("Verification feedback overview", "Refuted includes Top-confirmed and Top-unresolved counterexamples; see the confirmation figure. Deepest includes replay and Coral supplements/Top reuse. All depth is the original arm.", 3, (11, 4.8))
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


def coverage_plot(data):
    fig, axes = page("Propagation coverage and generation time", "Coverage counts source properties with a selected below-top landing. Properties remaining at the top stay in the denominator. Generation times are the saved Oct. 11 measurements.", 2, (10, 4.6))
    ax, timing = axes
    for offset, side, label, color in ((-0.18, "ports-only", "Ports only", "#56B4E9"),
                                       (0.18, "full", "Full", "#0072B2")):
        rows = [next(r for r in data["coverage"] if r["design"] == d and r["side"] == side) for d in DESIGNS]
        x = [i + offset for i in range(3)]
        bars = ax.bar(x, [100 * r["below_root"] / r["properties"] for r in rows], 0.34, label=label, color=color)
        ax.bar_label(bars, labels=[f"{r['below_root']}/{r['properties']}" for r in rows], fontsize=8, padding=3)
        bars = timing.bar(x, [r["generation_s"] for r in rows], 0.34, color=color, label=label)
        timing.bar_label(bars, labels=[f"{r['generation_s']:.1f}" for r in rows], fontsize=8, padding=3)
    ax.set_ylim(0, 112)
    ax.set_ylabel("Source properties below top (%)")
    timing.set_yscale("log")
    timing.set_ylim(1, 5500)
    timing.set_ylabel("Generation time (s, log scale)")
    for ax in axes:
        ax.set_xticks(range(3), [LABELS[d] for d in DESIGNS])
        ax.legend(frameon=False, loc="upper left")
    return fig


def time_scatter(data):
    fig, axes = page("Adopted proof-check times on the same source properties", "Only properties verified by both paths; top fallbacks included. Single adopted checks, excluding generation, replay, qualification and earlier trials. Budgets, runtime versions and concurrency differ.", 2, (10, 5.1))
    for ax, design, summary in zip(axes, DESIGNS[:2], data["timing"]):
        rows = [r for r in data["proof_pairs"] if r["design"] == design]
        for root, marker, color, label in ((False, "o", "#0072B2", "Below-top check"),
                                           (True, "^", "#E69F00", "Top fallback")):
            group = [r for r in rows if (r["local_depth"] == 0) == root]
            if group:
                ax.scatter([r["direct_check_s"] for r in group], [r["local_check_s"] for r in group],
                           marker=marker, c=color, alpha=0.65, s=28, label=f"{label} (n={len(group)})",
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
    fig, axes = page("Distribution of individual proof-check times", "The common source-proof cohort is the same on both curves. The x-axis is a per-check threshold, not total experiment time or end-to-end feedback latency. No unresolved property is counted as proved.", 2, (10, 4.7))
    for ax, design in zip(axes, DESIGNS[:2]):
        rows = [r for r in data["proof_pairs"] if r["design"] == design]
        for key, label, color in (("local_check_s", "Deepest", "#0072B2"), ("direct_check_s", "Top", "#D55E00")):
            times = sorted(r[key] for r in rows)
            ax.step([times[0] * 0.95] + times, [0] + list(range(1, len(times) + 1)), where="post", label=label, color=color, linewidth=1.8)
        ax.set_xscale("log")
        ax.set_title(f"{LABELS[design]} · {len(rows)} common source proofs")
        ax.set_xlabel("Individual check time threshold (s)")
        ax.set_ylabel("Checks completed within threshold")
        ax.set_ylim(0, len(rows) * 1.06)
        ax.legend(frameon=False)
        ax.grid(True, color="#E5E7EB", linewidth=0.6)
    return fig


def matched_depth(data):
    rows = [r for r in data["depth_pairs"] if r["included_same_conditions"]]
    proofs = [r for r in rows if r["deepest_raw"] == "proved"]
    decode = sum(".rvvcore_decode_" in r["source_entry"] for r in proofs)
    excluded = len(data["depth_pairs"]) - len(rows)
    fig, (ax,) = page("Coral depth comparison under matched limits", f"Each of {len(rows)} pairs uses the same runtime version, 60 s and 32 GiB. {excluded} cross-version pair excluded. {decode}/{len(proofs)} deepest proofs belong to the decode family. Local CEs are unconfirmed at the source.", size=(9, 3.8))
    for y, side in enumerate(("root", "deepest")):
        tally = Counter(r[f"{side}_raw"] for r in rows)
        left = 0
        for state in RAW_STATES:
            n = tally[state]
            if n:
                ax.barh(y, n, left=left, color=COLORS[state], height=0.5, edgecolor="white")
                ax.text(left + n / 2, y, str(n), ha="center", va="center", color="white" if state in ("proved", "refuted") else "#202C3D")
            left += n
    ax.set_yticks([0, 1], ["Top", "Deepest"])
    ax.invert_yaxis()
    ax.set_xlabel("Matched property checks")
    ax.set_xlim(0, len(rows))
    ax.legend(handles=[Patch(facecolor=COLORS[s], label="Local CE" if s == "refuted" else NAMES[s])
                       for s in ("proved", "refuted", "unknown")], loc="upper center", bbox_to_anchor=(0.5, -0.23), ncol=3, frameon=False)
    return fig


def plena_depth(data):
    fig, (ax,) = page("PLENA: deep counterexamples excluded at an intermediate level", "Seven properties from four templates. Original All depth checks; each cell shows its last attempt, not summed retries. Top unknowns use 600 s, not the deferred 3600 s Top arm. Source conclusions become verified after replay.", size=(10.5, 5.4))
    entries = [r["source_entry"] for r in data["plena_cases"]]
    max_depth = max(r["depth"] for r in data["plena_cells"])
    cells = {(r["source_entry"], r["depth"]): r for r in data["plena_cells"]}
    for y, entry in enumerate(entries):
        for x in range(max_depth + 1):
            row = cells.get((entry, x))
            color = COLORS[row["verdict"]] if row else "#F6F7F9"
            ax.add_patch(plt.Rectangle((x - 0.5, y - 0.5), 1, 1, facecolor=color, edgecolor="white", linewidth=2))
            label = "—"
            if row:
                word = "Local CE" if row["verdict"] == "refuted" else NAMES[row["verdict"]]
                label = f"{word}\n{row['elapsed_s']:.1f} s"
            ax.text(x, y, label, ha="center", va="center", fontsize=8,
                    color="white" if row and row["verdict"] in ("proved", "refuted") else "#202C3D")
    ax.set(xlim=(-0.5, max_depth + 0.5), ylim=(len(entries) - 0.5, -0.5))
    ax.set_xticks(range(max_depth + 1), ["Top (depth 0)"] + [f"Depth {i}" for i in range(1, max_depth + 1)])
    ax.set_yticks(range(len(entries)), [entry.split(".")[-1] for entry in entries])
    ax.tick_params(length=0)
    for spine in ax.spines.values():
        spine.set_visible(False)
    return fig


def assume_ablation(data):
    fig, axes = page("Assumption ablation: paired first-attempt outcomes", "Same-runtime pairs only; cells show property counts. Rows retain propagated assumptions; columns remove them. These are local engine answers. The observed cohort has no proof-count gain from retaining assumptions.", 3, (11, 5.0))
    ticks = ["Proved", "Local CE", "Bounded", "Unknown"]
    maximum = max(r["count"] for r in data["ablation"] if r["cohort"] == "same-version-first-pairs")
    for ax, design in zip(axes, DESIGNS):
        rows = [r for r in data["ablation"] if r["design"] == design and r["cohort"] == "same-version-first-pairs"]
        values = {(r["full_raw"], r["empty_raw"]): r["count"] for r in rows}
        matrix = [[values.get((a, b), 0) for b in RAW_STATES] for a in RAW_STATES]
        ax.imshow(matrix, cmap="Blues", vmin=0, vmax=maximum)
        for y, row in enumerate(matrix):
            for x, count in enumerate(row):
                ax.text(x, y, str(count), ha="center", va="center",
                        color="white" if count > maximum * 0.55 else "#202C3D")
        ax.set_title(f"{LABELS[design]} · n={sum(r['count'] for r in rows)}")
        ax.set_xticks(range(4), ticks, rotation=35, ha="right")
        ax.set_yticks(range(4), ticks)
        ax.set_xlabel("Without propagated A")
        ax.set_ylabel("With propagated A")
        ax.spines[["left", "bottom"]].set_visible(False)
    return fig


def supplements(data):
    rows = data["supplements"]
    before = Counter(r["before"] for r in rows)
    after = Counter("reused" if r["action"] == "reuse-identical-direct" else r["after"] for r in rows)
    fig, (ax,) = page("Coral: results after extending the 29 unresolved Deepest checks", "3600 s / 192 GiB per Job, with shared pool memory. Five identical Top Results are reused; three new backend CEs use existing Top Results for root confirmation. The other 21 checks add no decisions.", size=(10, 4.1))
    states = ("proved", "refuted", "reused", "bounded-clean", "unknown")
    for y, tally in enumerate((before, after)):
        left = 0
        for state in states:
            n = tally[state]
            if n:
                ax.barh(y, n, left=left, color=COLORS[state], height=0.55, edgecolor="white", hatch="//" if state == "reused" else None)
                ax.text(left + n / 2, y, str(n), ha="center", va="center", color="white" if state in ("proved", "refuted", "reused") else "#202C3D")
            left += n
    ax.set_yticks([0, 1], ["Before", "After / reused"])
    ax.invert_yaxis()
    ax.set_xlim(0, len(rows))
    ax.set_xlabel("Source properties in the extension cohort")
    labels = {"refuted": "New local CE", "reused": "Reused Top CE", "bounded-clean": "Bounded-clean", "unknown": "Unknown"}
    ax.legend(handles=[Patch(facecolor=COLORS[s], label=labels[s], hatch="//" if s == "reused" else None)
                       for s in labels], loc="upper center", bbox_to_anchor=(0.5, -0.24), ncol=4, frameon=False)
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
        ("01_source_outcomes", outcome_plot), ("02_generation", coverage_plot),
        ("03_proof_time_pairs", time_scatter), ("04_proof_time_distribution", time_curve),
        ("05_matched_depth", matched_depth), ("06_plena_depth_cases", plena_depth),
        ("07_assumption_ablation", assume_ablation), ("08_coral_supplements", supplements),
        ("09_refutation_confirmation", refutation_confirmation),
    ]
    gallery = []
    with PdfPages(out / "evaluation.pdf", metadata={"Title": "ConsFlow evaluation — October 27 snapshot"}) as pdf:
        def save(name, fig):
            fig.savefig(directory / f"{name}.pdf", bbox_inches="tight")
            fig.savefig(directory / f"{name}.png", dpi=dpi, bbox_inches="tight")
            pdf.savefig(fig, bbox_inches="tight")
            gallery.append(name)
            plt.close(fig)

        for name, plot in charts:
            save(name, plot(data))
        for table in tables:
            save("table_" + table["name"], table_figure(table))
    body = ["<!doctype html><html lang='en'><meta charset='utf-8'><title>ConsFlow evaluation</title>",
            "<style>body{max-width:1100px;margin:2em auto;font:16px sans-serif;color:#21354d}img{width:100%;height:auto}section{border-top:1px solid #ddd;padding-top:1em;margin-top:2em}a{color:#0072b2}</style>",
            "<h1>ConsFlow evaluation — October 27 snapshot</h1>",
            "<p><a href='evaluation.pdf'>All figures (PDF)</a> · <a href='README.md'>Definitions and limits</a> · <a href='tables/'>Tables</a> · <a href='data/'>Per-property data</a></p>",
            "<p><b>Deepest</b>: deepest eligible placement (top fallback if needed). <b>All depth</b>: every eligible placement. <b>Top</b>: the design root. Source conclusions include replay where applicable.</p>",
            "<p>The overview merges local counterexamples and Top-confirmed violations into <b>Refuted</b>. See <a href='figures/09_refutation_confirmation.pdf'>confirmation breakdown</a> for the distinction; unresolved cases need further investigation. Manual effort was not measured.</p>",
            "<p>The PLENA Top arm is not run in this snapshot. Time plots show adopted individual checks, not end-to-end latency.</p>"]
    body += [f"<section><h2>{html.escape(name)}</h2><a href='figures/{name}.pdf'>Vector PDF</a><img src='figures/{name}.png' alt='{html.escape(name)}'></section>" for name in gallery]
    body.append("</html>")
    (out / "index.html").write_text("\n".join(body))
    return gallery
