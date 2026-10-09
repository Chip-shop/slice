#!/usr/bin/env python3
"""Append the measured N7--N9 campaign results to the campaign report."""
import argparse
import collections
import json
import statistics
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "docs" / "REPORT-campaigns-N6-N9.md"


def load(path):
    with path.open() as stream:
        return json.load(stream)


def rows(path):
    with path.open(newline="") as stream:
        result = []
        for line in stream:
            if not line.endswith("\n"):
                raise ValueError(f"uncommitted streaming JSONL tail: {path}")
            if line.strip():
                result.append(json.loads(line))
        return result


def text(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def gib(kb):
    return f"{kb / 1024 / 1024:.2f} GiB"


def status_counts(items):
    counts = collections.Counter(item.get("status", "unknown") for item in items)
    return ", ".join(f"{name} {counts[name]}" for name in sorted(counts))


def command_from(path):
    for line in path.read_text().splitlines():
        if line.startswith("command: "):
            return line.removeprefix("command: ")
    return "(command record unavailable)"


def mtime_note(path):
    record = load(path)
    changed = record.get("changed", [])
    missing = record.get("missing", [])
    added = record.get("added", [])
    if not (changed or missing or added):
        return (f"`checked: {record.get('checked', 0)}`; no historical input "
                "file mtime changed.")
    return (f"`checked: {record.get('checked', 0)}`; historical-input changes "
            f"were recorded, not treated as blockers: changed={len(changed)}, "
            f"missing={len(missing)}, added={len(added)}. The campaign used "
            "the latest available input.")


def resource_note(path):
    resource = load(path)
    return (f"outer peak {gib(resource['peak_rss_kb'])}, wall "
            f"{resource['wall_seconds']:.2f} s, 128 GiB limit exceeded: "
            f"{resource['limit_exceeded']}")


def n8_resource_notes(root):
    notes = []
    for path in sorted(root.glob("resource*-summary.json")):
        resource = load(path)
        notes.append(f"`{path.name}`: {resource_note(path)}")
    return "; ".join(notes) if notes else "resource summary unavailable"


def n9_section(run_id):
    root = ROOT / "log" / "runs" / run_id / "tiny-tpu-baseline"
    ledger = rows(root / "redemption.jsonl")
    target_count = sum(1 for line in (root / "targets.tsv").read_text().splitlines()
                       if line and not line.startswith("#"))
    decided = sum(row["status"] in {"proved", "refuted", "bounded-clean"}
                  for row in ledger)
    median = statistics.median(row["seconds"] for row in ledger)
    max_rss = max(row["peak_rss_kb"] for row in ledger)
    table = ["| status | count |", "|---|---:|"]
    for status, count in sorted(collections.Counter(row["status"] for row in ledger).items()):
        table.append(f"| {text(status)} | {count} |")
    per_target = [
        "| property | status | seconds | peak RSS | detail |",
        "|---|---|---:|---:|---|",
    ]
    for row in ledger:
        per_target.append(
            f"| `{text(row['property'])}` | {text(row['status'])} | "
            f"{row['seconds']:.2f} | {gib(row['peak_rss_kb'])} | "
            f"{text(row.get('detail', ''))} |")
    return "\n".join([
        "## N9 — tiny-tpu top long-budget baseline (complete)",
        "",
        f"Run ID: `{run_id}`. Command, verbatim from `command.txt`:",
        "",
        "```text",
        command_from(root / "command.txt"),
        "```",
        "",
        "| benchmark | targets | direct decisions | median seconds / max per-attempt RSS | outer watcher |",
        "|---|---:|---:|---:|---|",
        f"| tiny-tpu | {target_count} | {decided}/{target_count} | {median:.2f} s / {gib(max_rss)} | {resource_note(root / 'resource-summary.json')} |",
        "",
        "Direct status split:",
        "",
        *table,
        "",
        f"Ruled result: tiny-tpu @ 1800 s / 32 GiB / 1 core: baseline {decided}/{target_count} direct top decisions; {status_counts(ledger)}.",
        "",
        "Per-target ledger:",
        "",
        *per_target,
        "",
        "Reference-input mtime audit: " +
        mtime_note(ROOT / "log" / "runs" / run_id / "reference-input-mtimes-after.json"),
        "",
        "Least-sure claim: an `unknown` is a budget outcome, not a source-intent verdict; a direct top result has no module-level implication beyond the recorded attempt.",
        "",
    ])


def names(values):
    return "<br>".join(f"`{text(value)}`" for value in values) if values else "—"


def n7_section(run_id):
    root = ROOT / "log" / "runs" / run_id
    summary = load(root / "n7-summary.json")
    by_bench = collections.defaultdict(list)
    for row in summary:
        by_bench[row["bench"]].append(row)
    out = [
        "## N7 — runtime assumption isolation and antecedent cover (complete)",
        "",
        f"Run ID: `{run_id}`. Launch command:",
        "",
        "```text",
        f"python3 scripts/run_n7_isolation.py --run-id {run_id}",
        "```",
        "",
        "The source default is the `full` environment profile. `isolation` removes only transported assumptions; reset/clamp premises remain. `allowlist` adds transported assumptions back in the recorded order.",
        "",
        f"Outer watcher: {resource_note(root / 'resource-summary.json')}.",
        "",
    ]
    for bench in ("coral-npu", "PLENA_full", "tiny-tpu"):
        entries = by_bench.get(bench, [])
        full_proved = sum(entry["full"]["verdict"].get("status") == "proved"
                          for entry in entries)
        zero = sum(entry["outcome"] == "needed-zero" for entry in entries)
        outcomes = collections.Counter(entry["outcome"] for entry in entries)
        out += [
            f"### {bench}",
            "",
            f"Population: {len(entries)} historical proved landing(s) carrying environment assumptions; of {full_proved} re-proved under the full profile, {zero} needed zero transported assumptions. Outcomes: " +
            ", ".join(f"{name} {outcomes[name]}" for name in sorted(outcomes)) + ".",
            "",
            "| landing | carried | in force | minimal transported set | classes | vacuity | outcome |",
            "|---|---:|---:|---|---|---|---|",
        ]
        for entry in entries:
            minimal = entry.get("minimal")
            minimal = [] if minimal is None else minimal
            classes = entry.get("minimal_classes", {})
            class_text = "<br>".join(
                f"`{text(name)}`: {text(kind)}" for name, kind in classes.items()) or "—"
            out.append(
                f"| `{text(entry['instance'])}` / `{text(entry['property'])}` | "
                f"{entry['carried_in_reference']} | {len(entry.get('in_force', []))} | "
                f"{names(minimal)} | {class_text} | "
                f"{text(entry.get('vacuity', {}).get('outcome', 'not-run'))} | "
                f"{text(entry['outcome'])} |")
        out.append("")
    out += [
        "The full per-attempt commands, verdicts, named in-force/dropped sets and cover records are in `log/runs/" + run_id + "/<bench>/<case>/<stage>/command.json` and `n7-summary.json`.",
        "",
        "Reference-input mtime audit: " +
        mtime_note(root / "reference-input-mtimes-after.json"),
        "",
        "Least-sure claim: `greedy-proved` is a measured ordered add-back set, not a globally minimal proof basis. `undecided-at-budget` is never counted as needed, and `unreached-at-depth` is bounded cover evidence only.",
        "",
    ]
    return "\n".join(out)


def attempt_summary(attempt):
    verdict = attempt.get("verdict", {})
    rss = verdict.get("peak_rss_kb")
    rss_text = gib(rss) if isinstance(rss, (float, int)) else "—"
    seconds = verdict.get("seconds")
    seconds_text = f"{seconds:.2f}s" if isinstance(seconds, (float, int)) else "—"
    return (f"{attempt['stage']}: {verdict.get('status', 'unknown')} "
            f"@ {attempt['timeout_s']}s/{attempt['memory_gib']}GiB, "
            f"{seconds_text}, {rss_text}")


def n8_section(run_id):
    root = ROOT / "log" / "runs" / run_id
    summary = load(root / "n8-summary.json")
    out = [
        "## N8 — ancestor replay of module-level refutations (complete)",
        "",
        f"Run ID: `{run_id}`. Launch command:",
        "",
        "```text",
        f"python3 scripts/run_n8_replay.py --run-id {run_id}",
        "```",
        "",
        "Primary replays used 60 s / 32 GiB. The initial 128 GiB retry reached the outer watch threshold and was interrupted before a result; it is retained as a diagnostic, not counted as an outcome. Newly started 600 s retry/cover attempts use 96 GiB, leaving process-tree headroom under the 128 GiB campaign ceiling rather than using the specification's 200 GiB.",
        "",
        f"Outer watcher records: {n8_resource_notes(root)}.",
        "",
    ]
    for bench in ("coral-npu", "PLENA_full", "tiny-tpu"):
        data = summary["benches"].get(bench, {"population": [], "excluded": [], "results": []})
        outcomes = collections.Counter(result["outcome"] for result in data["results"])
        out += [
            f"### {bench}",
            "",
            f"Population: {len(data['population'])} replay candidate(s), {len(data['excluded'])} excluded. Outcomes: " +
            (", ".join(f"{name} {outcomes[name]}" for name in sorted(outcomes)) or "none") + ".",
            "",
            "| property | refuted child | ancestor tried | outcome | mechanism records |",
            "|---|---|---|---|---|",
        ]
        for result in data["results"]:
            attempts = "; <br>".join(text(attempt_summary(a)) for a in result["attempts"])
            out.append(
                f"| `{text(result['property'])}` | `{text(result['refuted_child'])}` | "
                f"`{text(result['ancestor'])}` | {text(result['outcome'])} | {attempts} |")
        interrupted = sum(len(result.get("interrupted_attempts", []))
                          for result in data["results"])
        if interrupted:
            out += ["", f"Interrupted high-budget attempt records retained: {interrupted}."]
        if data["excluded"]:
            out += ["", "Excluded rows:", ""]
            for excluded in data["excluded"]:
                out.append(f"- `{text(excluded['property'])}` — {text(excluded['reason'])}")
        out.append("")
    out += [
        "Per-attempt command records and full verdict details are in `log/runs/" + run_id + "/<bench>/<case>/<stage>/command.json` and `n8-summary.json`.",
        "",
        "Reference-input mtime audit: " +
        mtime_note(root / "reference-input-mtimes-after.json"),
        "",
        "Least-sure claim: `replayed-at-ancestor` and `input-producible` are distinct observations. `environment-excludes` identifies an ancestor-level result under its recorded premises; it does not by itself establish a source-intent proof. `could-not-fit` is only a resource-bound result.",
        "",
    ]
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n9", default="N9-20260830")
    parser.add_argument("--n7", default="N7-20260830")
    parser.add_argument("--n8", default="N8-20260830")
    args = parser.parse_args()

    if "## N9 — tiny-tpu top long-budget baseline (complete)" in REPORT.read_text():
        raise SystemExit("campaign result sections already appended")
    sections = n9_section(args.n9) + n7_section(args.n7) + n8_section(args.n8)
    with REPORT.open("a") as stream:
        stream.write("\n" + sections)


if __name__ == "__main__":
    main()
