"""Small, inspectable table exports; no raw solver files are copied."""

import csv

from .dataset import DESIGNS, LABELS, RAW_STATES


ARM_LABELS = {"local-replay": "Deepest", "all-depth": "All depth", "direct": "Top"}
OVERVIEW_STATES = ("verified", "refuted", "unknown", "not-run")


def overview_counts(row):
    """Combine counterexample feedback without changing source-level records."""
    return {"verified": row["verified"],
            "refuted": row["refuted"] + row["refuted-below"],
            "unknown": row["unknown"], "not-run": row["not-run"]}


NOTES = """# ConsFlow evaluation snapshot — 2026-10-27

Start with [all figures and tables (PDF)](evaluation.pdf) or the
[HTML gallery](index.html). Editable summaries are in [tables/](tables/).

All counts come from retained records. The PLENA Top arm is not run in this snapshot.

## Experiment names

- **Deepest**: check the deepest eligible placement for each property, with a
  top fallback when no lowering is possible. Source conclusions include replay.
- **All depth**: check every available eligible placement, including the top.
- **Top**: check at the design root.

Saved data identifiers remain `local-replay`, `all-depth`, and `direct`,
respectively; columns prefixed `local_` and `direct_` refer to Deepest and Top.

## Reading the results

- The overview figure and `tables/source_outcomes.*` use **Refuted** for the
  combined counterexample feedback: Top-confirmed violations plus local
  counterexamples whose feasibility at Top remains unresolved. This column
  is not a count of confirmed whole-design bugs. Its two parts are shown in
  [the confirmation figure](figures/09_refutation_confirmation.pdf) and
  `tables/refutation_confirmation.*`.
- Cases resolved by a qualified higher-level proof remain Verified. This
  presentation change only merges `refuted` and `refuted-below`; it does not
  reclassify any proofs or unknowns.
- In the retained data, `verified` and `refuted` are source-level conclusions.
  `refuted-below` means a local counterexample without a confirmed source
  refutation. `unknown` is the remaining undecided source category, including
  bounded-clean checks and proofs whose use conditions are not satisfied.
- Top-unresolved counterexamples remain open for further investigation. No
  engineer time or manual investigation effort was measured in this campaign.
- Current Deepest includes replay and both Coral resource supplements. Five identical
  root Jobs reuse Top Results; three backend extensions use their existing
  Top Results for root confirmation. This is not eight independent new
  local solves. All depth remains the historical, unsupplemented arm.
- The Tiny Deepest source result retains three unknowns despite local
  engine proofs: required premise-owner copies are absent at the root. The
  All depth inputs contain those copies. The figures do not change this rule.

## Time measurements

The time figures compare the same source properties verified by both paths.
They use the **adopted single Deepest/Top check**, including adapter work,
not solver CPU time or complete workflow latency. Generation, qualification,
replay, prior 60-second attempts, and root confirmation are not included in
these time axes. Top fallbacks are retained and identified. A curve counts
checks finishing within a per-check time threshold; it is not a campaign
timeline. The ratio of sums is the sum of Top check times divided by the
sum of Deepest check times, not the mean or median of per-property speedups.

The main Deepest/Top measurements have different resource limits, runtime
versions, and concurrency. Treat these as observed check-time comparisons,
not a controlled end-to-end speedup. `data/proof_pairs.csv` retains budgets,
versions, modes, prior trials, instances, and Result paths. Supplemental
timeouts are censored at the recorded budget; they are not predicted solve
times. No timeout is treated as a proof or refutation.

The same-budget depth plot separately uses pairs with the same runtime,
60 seconds and 32 GiB on both sides; it retains runtime strata in the CSV.
Its local refutations are local engine answers. The large decode family is
identified; property counts do not imply independent workloads.

## Other experiments

- Coverage counts source properties with a selected below-root landing, not
  the number of output copies. Generation seconds are reused measurements
  from October 11, not newly measured by this plotting command.
- PLENA's seven cases are seven properties from four templates. The matrix
  shows original All depth checks, including 600-second top attempts, not
  the deferred 3600-second PLENA Top experiment. A middle proof excludes
  the deep counterexample in that context; no specific premise is credited.
- Assume ablation shows matched first attempts on the same runtime version.
  Empty-assumption outcomes are local engine answers, not source guarantees.
  The data show no added proof-count benefit from retaining these assumptions
  in this cohort. Two Coral outcomes change in the other direction.
- The remaining 21 Coral supplements add no decisions: 15 remain unknown
  at one hour and six are bounded-clean (induction did not prove them).

## Files and reproduction

- `evaluation.pdf`: all figures and table previews in one PDF.
- `figures/*.pdf`: vector figures for the paper; `*.png`: previews.
- `tables/*`: each summary in CSV, Markdown, and LaTeX (`booktabs` required).
- `data/*.csv`: per-property data behind the summaries.
- `index.html`: local gallery; `sources.txt`: input file list relative to the
  experiment root. No copied netlists, traces, VCDs, or large inventories.

Run `experiment/plot-env/bin/python scripts/plot_evaluation.py` from the
repository, or use any Python >= 3.9 with the supplied plotting requirements.
The default output is `docs/evaluation/`; retained input data stays in `experiment/`.
This command reads saved data; it never starts verification or changes results.
"""


def display(value):
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def write_csv(path, rows, fields=None):
    path.parent.mkdir(parents=True, exist_ok=True)
    if fields is None:
        fields = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def tex(value):
    replacements = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
                    "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
                    "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "—": "--"}
    return "".join(replacements.get(ch, ch) for ch in display(value))


def summary_tables(data):
    tables = []

    def add(name, title, headers, rows, note):
        tables.append(dict(name=name, title=title, headers=headers, rows=rows, note=note))

    coverage = {(r["design"], r["side"]): r for r in data["coverage"]}
    rows = []
    for design in DESIGNS:
        full, ports = coverage[(design, "full")], coverage[(design, "ports-only")]
        rows.append([LABELS[design], full["properties"], full["assumptions"],
                     ports["below_root"], full["below_root"], full["root_fallback"],
                     full["generation_s"]])
    add("coverage", "Generation and below-top coverage",
        ["Design", "Source P", "Source A", "Ports below", "Full below", "Top only", "Full gen. (s)"], rows,
        "Each design also has one reset contract. Coverage counts source properties, not output copies. Generation measured Oct. 11.")

    rows = [[LABELS[r["design"]], ARM_LABELS[r["arm"]], r["total"]] +
            [overview_counts(r)[s] for s in OVERVIEW_STATES] for r in data["conclusions"]]
    add("source_outcomes", "Verification feedback overview",
        ["Design", "Evidence", "Total", "Verified", "Refuted", "Unknown", "Not run"], rows,
        "Refuted combines Top-confirmed violations and local CEs awaiting Top confirmation; see the confirmation breakdown. Deepest includes replay and Coral supplements/Top reuse. All depth is the original arm.")

    rows = [[LABELS[r["design"]], ARM_LABELS[r["arm"]],
             r["refuted"] + r["refuted-below"], r["refuted"], r["refuted-below"], r["not-run"]]
            for r in data["conclusions"]]
    add("refutation_confirmation", "Confirmation of counterexample feedback",
        ["Design", "Evidence", "Refuted total", "Top confirmed", "Top unresolved", "Not run"], rows,
        "Refuted total is the overview's combined category. Top unresolved means a local CE with no confirmed source refutation or qualifying source proof. It does not mean the CE is spurious. Manual investigation effort was not measured.")

    rows = [[LABELS[r["design"]], r["paired_source_proofs"], r["root_fallbacks"],
             r["local_sum_s"], r["direct_sum_s"],
             r["direct_over_local_sum"], r["local_median_s"], r["direct_median_s"], r["local_faster"]]
            for r in data["timing"]]
    add("proof_check_times", "Adopted check times for common source proofs",
        ["Design", "Pairs", "At top", "Deepest sum (s)", "Top sum (s)", "Top / Deepest", "Deepest med. (s)", "Top med. (s)", "Deepest faster"], rows,
        "Same source-proof cohort; single adopted checks, not end-to-end. Different budgets/runtime versions/concurrency; top fallbacks included.")

    included = [r for r in data["depth_pairs"] if r["included_same_conditions"]]
    rows = [[{"root": "Top", "deepest": "Deepest"}[side], len(included)] + [sum(r[f"{side}_raw"] == s for r in included) for s in RAW_STATES]
            for side in ("root", "deepest")]
    add("matched_depth", "Coral: same-budget Top and Deepest checks",
        ["Landing", "Pairs", "Proved", "Local CE", "Bounded", "Unknown"], rows,
        "Each pair uses the same runtime version, 60 s and 32 GiB. Local CE is not a confirmed source refutation.")

    rows = []
    for r in data["ablation_summary"]:
        rows.append([LABELS[r["design"]], r["pairs"], r["with_proved"], r["without_proved"],
                     r["with_refuted"], r["without_refuted"], r["changed"]])
    add("assumption_ablation", "Assumption ablation: matched first attempts",
        ["Design", "Pairs", "Proof + A", "Proof - A", "Local CE + A", "Local CE - A", "Changed"], rows,
        "Same runtime version within each pair. Engine verdicts, not source conclusions. This cohort shows no extra proof-count benefit from retained A.")

    rows = []
    for batch in dict.fromkeys(r["batch"] for r in data["supplements"]):
        group = [r for r in data["supplements"] if r["batch"] == batch]
        rows.append(["First 8" if batch.endswith("local-3600-20261026") else "Remaining 21", len(group),
                     sum(r["action"] != "reuse-identical-direct" for r in group),
                     sum(r["action"] == "reuse-identical-direct" for r in group)] +
                    [sum(r["after"] == s for r in group) for s in RAW_STATES])
    add("coral_supplements", "Coral resource extensions: 3600 s / 192 GiB",
        ["Batch", "Cases", "New checks", "Reused Top", "Proved", "CE", "Bounded", "Unknown"], rows,
        "Five Top Results reused; three new backend CEs confirmed using existing Top Results. The remaining 21 add no decisions. Pool memory is shared.")
    return tables


def export(data, out):
    out.mkdir(parents=True, exist_ok=True)
    (out / "README.md").write_text(NOTES)
    (out / "sources.txt").write_text("\n".join(data["sources"]) + "\n")
    for key, rows in data.items():
        if key == "sources":
            continue
        fields = list(data["pairs"][0]) if key.startswith("direct_only_") else None
        write_csv(out / "data" / f"{key}.csv", rows, fields)
    tables = summary_tables(data)
    (out / "tables").mkdir(exist_ok=True)
    for table in tables:
        stem = out / "tables" / table["name"]
        records = [dict(zip(table["headers"], row)) for row in table["rows"]]
        write_csv(stem.with_suffix(".csv"), records, table["headers"])
        markdown = [f"# {table['title']}", "", " | ".join(table["headers"]),
                    " | ".join("---" for _ in table["headers"])]
        markdown += [" | ".join(display(v) for v in row) for row in table["rows"]]
        markdown += ["", table["note"], ""]
        stem.with_suffix(".md").write_text("\n".join(markdown))
        latex = ["% Requires \\usepackage{booktabs}", "% " + table["note"],
                 r"\begin{tabular}{" + "l" * len(table["headers"]) + "}", r"\toprule",
                 " & ".join(tex(v) for v in table["headers"]) + r" \\", r"\midrule"]
        latex += [" & ".join(tex(v) for v in row) + r" \\" for row in table["rows"]]
        latex += [r"\bottomrule", r"\end{tabular}", ""]
        stem.with_suffix(".tex").write_text("\n".join(latex))
    return tables
