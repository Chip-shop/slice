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

Table 1 describes all source properties. Every later figure and table includes
only properties for which a complete check can be generated below the top:
**17 Tiny, 259 Coral, and 106 PLENA properties**. Timing and ablation use
explicitly stated subsets of these same eligible sources. Eligibility is
chosen from generation records before looking at verification outcomes.

## Experiment names

- **Deepest**: check the deepest eligible below-top placement. Source
  conclusions include replay where available.
- **All depth**: check eligible placements **below the top only**. Root checks
  and proofs that require root proof support are excluded.
- **Top**: check the same locally checkable source properties at the design root.

Saved data identifiers remain `local-replay`, `all-depth`, and `direct`,
respectively; columns prefixed `local_` and `direct_` refer to Deepest and Top.
The first-refutation figure instead compares **ConsFlow vs. Top**, measuring
first-counterexample feedback rather than the cost of different depth strategies.

## Reading the results

- **Table 1: Property propagation** reports the production configuration's
  source properties, distinct sources propagated below the top, and generated
  local property copies. A source is counted once in Propagated below top;
  Local property copies counts distinct (source property, module instance)
  pairs below the top. Original top copies and assumptions are excluded from
  that copy count. Top only means no complete below-top assertion was generated.
  These are generation counts, not proof results.
- The overview figure and `tables/source_outcomes.*` use **Refuted** for the
  combined counterexample feedback: Top-confirmed violations plus local
  counterexamples whose feasibility at Top remains unresolved. This column
  is not a count of confirmed whole-design bugs. Its two parts are shown in
  [the confirmation figure](figures/09_refutation_confirmation.pdf) and
  `tables/refutation_confirmation.*`.
- Cases resolved by a qualified intermediate proof remain Verified. The
  below-top All depth count is recomputed from saved local proofs whose
  recorded proof dependencies can also be satisfied below top. No root proof
  is counted, directly or as a premise for a local proof. Confirmation of a
  local counterexample at Top is separate evidence in the confirmation figure.
- In the retained data, `verified` and `refuted` are source-level conclusions.
  `refuted-below` means a local counterexample without a confirmed source
  refutation. `unknown` is the remaining undecided source category, including
  bounded-clean checks and proofs whose use conditions are not satisfied.
- Top-unresolved counterexamples remain open for further investigation. No
  engineer time or manual investigation effort was measured in this campaign.
- Both local arms include the 16 below-top Coral resource extensions. Three
  backend refutations have separate saved Top confirmations; the remaining
  13 add no decisions. Five reused root-only results and eight other root-only
  extensions are outside the paper cohort. All depth reuses a supplement only
  when its saved Job matches an original task except budget and derived ID.
  This reuses completed checks and does not start a new All depth run.
- Three Tiny properties have local engine proofs that require top-level
  premise proofs under the saved qualification rules. Excluding those proofs
  makes the All depth source conclusions Unknown, matching Deepest. The
  three raw local engine answers remain Proved in the original records.

## Time measurements

The proof distribution compares **total check time per source property** across
Deepest, All depth, and Top, using the same 11 Tiny and 223 Coral properties
verified by all three paths. Deepest and Top each contribute one adopted
check. All depth sums the adopted check at **every evaluated below-top placement**
of that property. Top-level check time is excluded. It does not choose the fastest proof or
stop counting after a proof is found. An inconclusive placement still costs
time and would be included. In this common-proof cohort, all recorded final
placement checks happen to be proved.

Each placement contributes its last adopted attempt, including adapter work.
Earlier 60-second scheduling retries are stored separately, as in the existing
Deepest/Top comparison. The sum is accumulated check time, not parallel wall
latency. Generation, qualification, replay, and separate root confirmation
are excluded. A curve counts properties whose summed check times fall within
a threshold; it is not a campaign timeline. No top fallback is included.
The scatter plot still compares individual Deepest/Top checks. The table's
Top / Deepest ratio divides their sums, not their per-property speedups.

The main Deepest/Top measurements have different resource limits, runtime
versions, and concurrency. Treat these as observed check-time comparisons,
not a controlled end-to-end speedup. `data/proof_pairs.csv` retains budgets,
versions, modes, prior trials, instances, and Result paths. Supplemental
timeouts are censored at the recorded budget; they are not predicted solve
times. No timeout is treated as a proof or refutation.

The **first-refutation distribution** compares **ConsFlow vs. Top**, using the
same 2 Tiny and 21 Coral properties refuted by both. ConsFlow measures its
first local counterexample, before replay or Top confirmation; Top measures
its own direct root check. This paired cohort excludes two
additional Coral local counterexamples whose Top checks remain unknown.
PLENA has no completed Top arm and is not included in this timing comparison.

ConsFlow's curve uses the saved All depth sequence: it orders the adopted
below-top checks by their saved start times and accumulates check time until
the first counterexample, including any preceding inconclusive checks.
It does not choose the faster of the separate Deepest and All depth runs,
sum checks after the first counterexample, or use a top-level check. In this
snapshot every common refutation already appears at the first, deepest
placement. All depth is the measurement source, not a third curve here.

The three Coral backend supplements replace their original resource-limited
attempts, just as in the proof-time figure. Their measurements are explicitly
reused by All depth after matching the original Jobs; these are not three
new All depth measurements. Generation and previous trials, including earlier
60/600-second attempts, are excluded from the curves; prior trial times are
recorded separately. The time
axis is adopted check time, not the wall-clock duration of the historical
campaign or the latency of confirming a local counterexample at Top.

The same-budget Coral depth comparison is omitted from the paper figures and
PDF table previews. Its table and `data/depth_pairs.csv` remain available as
supporting data: the same runtime, 60 seconds and 32 GiB within each pair.
Its local refutations are local engine answers.

## Other experiments

- The Ports only / Full comparison is omitted from the paper figures and
  summary tables. Its saved measurements remain in `data/coverage.csv` and
  `data/placements.csv`. Generation times there were measured on October 11.
- PLENA's seven cases are seven locally checkable properties from four templates.
  The matrix shows only original below-top checks. A middle proof excludes
  the deep counterexample in that context; no specific premise is credited.
- The assumption comparison checks each property at the same module twice:
  with and without the propagated assumptions. It shows only the first
  60-second attempt, using the same runtime version within each comparison.
  The resulting subsets contain 15 Tiny, 45 Coral and 85 PLENA properties.
  The two bars show counts of Proved, Local counterexample, Bounded only, and
  Unknown. Bounded only is not a proof. These are local engine results.
  Tiny and PLENA outcomes are unchanged. In Coral, removing assumptions turns
  one Unknown into Proved and another into Bounded only. This sample shows
  no extra proofs from retaining the assumptions; it does not establish that
  assumptions are unnecessary in general.
- The remaining 13 below-top Coral supplements add no decisions: seven remain unknown
  at one hour and six are bounded-clean (induction did not prove them).

## Files and reproduction

- `evaluation.pdf`: all figures and table previews in one PDF.
- `figures/*.pdf`: vector figures for the paper; `*.png`: previews.
- `tables/*`: each summary in CSV, Markdown, and LaTeX (`booktabs` required).
- `data/*.csv`: per-property data behind the summaries.
- `data/paper_cohort.csv`: the 382 source properties eligible for below-top checking.
- `data/all_depth_scope.csv`: below-top proof support and the three Tiny changes
  caused by excluding root proof dependencies.
- `data/all_depth_reuse.csv`: each matching original task, reused Result,
  confirmation, actual budget/time, and source-status change.
- `data/historical_conclusions.csv`: original unsupplemented counts over all
  source properties, including root checks; not used in the current figures.
  Current restricted-cohort counts are in `data/conclusions.csv`.
- `data/proof_distribution.csv`: per-property check-time totals for the common
  three-path cohort and the number of below-top All depth placements included.
- `data/all_depth_timing_components.csv`: each All depth placement's adopted
  time, Result, budget, runtime version, and separately excluded retry time.
  Every component has depth greater than zero.
- `data/first_refutation_distribution.csv`: per-property ConsFlow/Top
  first-counterexample times for the common-refuted cohort;
  `data/refutation_timing.csv` gives their medians and sums.
- `data/first_refutation_components.csv`: the saved below-top checks used
  for ConsFlow, which contribute before the first counterexample, their Result
  paths, excluded earlier trials, and supplemental reuse.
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

    rows = [[LABELS[r["design"]], r["source_properties"], r["propagated_below_top"],
             f"{r['propagated_percent']:.1f}", r["local_property_copies"], r["top_only"]]
            for r in data["propagation"]]
    add("propagation", "Table 1. Property propagation",
        ["Design", "Source properties", "Propagated below top", "Propagated (%)", "Local property copies", "Top only"], rows,
        "Propagated counts distinct source properties. Local copies counts distinct (source property, module instance) pairs below top, excluding assumptions. Top only has no complete below-top assertion. Generation counts, not proof results.")

    rows = [[LABELS[r["design"]], ARM_LABELS[r["arm"]], r["total"]] +
            [overview_counts(r)[s] for s in OVERVIEW_STATES] for r in data["conclusions"]]
    add("source_outcomes", "Verification feedback for locally checkable properties",
        ["Design", "Evidence", "Total", "Verified", "Refuted", "Unknown", "Not run"], rows,
        "Same below-top-checkable sources in every arm. All depth excludes Top checks and their proof support. Refuted includes Top-unresolved local CEs. Completed below-top Coral supplements are included; Top confirmations are separate.")

    rows = [[LABELS[r["design"]], ARM_LABELS[r["arm"]],
             r["refuted"] + r["refuted-below"], r["refuted"], r["refuted-below"], r["not-run"]]
            for r in data["conclusions"]]
    add("refutation_confirmation", "Confirmation of counterexample feedback",
        ["Design", "Evidence", "Refuted total", "Top confirmed", "Top unresolved", "Not run"], rows,
        "Locally checkable sources only. Refuted total is the overview's combined category. Top confirmation is separate evidence, not a local check. Top unresolved does not mean spurious. Manual investigation effort was not measured.")

    all_depth_s = {design: sum(r["all_depth_check_s"] for r in data["proof_distribution"]
                              if r["design"] == design) for design in DESIGNS[:2]}
    rows = [[LABELS[r["design"]], r["paired_source_proofs"],
             r["local_sum_s"], all_depth_s[r["design"]], r["direct_sum_s"],
             r["direct_over_local_sum"], r["local_median_s"], r["direct_median_s"], r["local_faster"]]
            for r in data["timing"]]
    add("proof_check_times", "Check times for common source proofs",
        ["Design", "Properties", "Deepest sum (s)", "All depth sum (s)", "Top sum (s)", "Top / Deepest", "Deepest med. (s)", "Top med. (s)", "Deepest faster"], rows,
        "Same locally checkable properties proved by all three approaches. All depth sums adopted checks below top only; Deepest/Top use one each. Earlier retries excluded. Budgets/runtime versions/concurrency differ; not end-to-end latency.")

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
    add("assumption_ablation", "Local checks with and without propagated assumptions",
        ["Design", "Properties", "Proved with", "Proved without", "Local CE with", "Local CE without", "Changed"], rows,
        "With/without refers to propagated assumptions. Only below-top checks at matching modules/runtime versions; first 60-second attempt. These are local results. Keeping assumptions adds no proofs in this sample.")

    rows = []
    for batch in dict.fromkeys(r["batch"] for r in data["supplements"]):
        group = [r for r in data["supplements"] if r["batch"] == batch]
        rows.append(["First extension" if batch.endswith("local-3600-20261026") else "Remaining local checks", len(group)] +
                    [sum(r["after"] == s for r in group) for s in RAW_STATES])
    add("coral_supplements", "Coral below-top extensions: 3600 s / 192 GiB",
        ["Batch", "Cases", "Proved", "Local CE", "Bounded", "Unknown"], rows,
        "Below-top cases only: three new backend CEs, with separate existing Top confirmations; the other 13 checks add no decisions. Top-only extensions are excluded. Pool memory is shared.")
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
