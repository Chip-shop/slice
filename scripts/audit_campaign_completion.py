#!/usr/bin/env python3
"""Write the final evidence checklist for the N6--N9 serial campaign."""
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def load(path):
    with path.open() as stream:
        return json.load(stream)


def jsonl_count(path):
    with path.open(newline="") as stream:
        count = 0
        for line in stream:
            if not line.endswith("\n"):
                raise ValueError(f"uncommitted streaming JSONL tail: {path}")
            if line.strip():
                json.loads(line)
                count += 1
        return count


def complete_ledger(base, errors, name):
    try:
        return jsonl_count(base / "redemption.jsonl") == target_count(base / "targets.tsv")
    except (OSError, ValueError) as error:
        errors[name] = f"{base}: {error}"
        return False


def target_count(path):
    return sum(bool(line.strip()) and not line.startswith("#")
               for line in path.read_text().splitlines())


def resource_ok(path):
    data = load(path)
    return (data.get("exit_code") == 0 and not data.get("limit_exceeded") and
            data.get("peak_rss_kb", 0) <= 128 * 1024 * 1024)


def n8_resume_resource_ok(root):
    paths = sorted(root.glob("resource-resume-*-summary.json"))
    return any(resource_ok(path) for path in paths)


def mtime_recorded(path):
    data = load(path)
    return "checked" in data and all(key in data for key in
                                     ("changed", "missing", "added"))


def main():
    runs = ROOT / "log" / "runs"
    n6 = runs / "N6-20260830"
    n9 = runs / "N9-20260830"
    n7 = runs / "N7-20260830"
    n8 = runs / "N8-20260830"
    report = (ROOT / "docs" / "REPORT-campaigns-N6-N9.md").read_text()

    checks = {}
    errors = {}
    for bench in ("coral-npu", "PLENA_full"):
        base = n6 / f"{bench}-baseline"
        name = f"N6:{bench}:complete-ledger"
        checks[name] = complete_ledger(base, errors, name)
        checks[f"N6:{bench}:resource-cap"] = resource_ok(base / "resource-summary.json")
    checks["N6:mtime-recorded"] = mtime_recorded(n6 / "reference-input-mtimes-after.json")

    n9_base = n9 / "tiny-tpu-baseline"
    checks["N9:complete-ledger"] = complete_ledger(n9_base, errors, "N9:complete-ledger")
    checks["N9:resource-cap"] = resource_ok(n9_base / "resource-summary.json")
    checks["N9:mtime-recorded"] = mtime_recorded(n9 / "reference-input-mtimes-after.json")

    n7_summary = load(n7 / "n7-summary.json")
    n7_population = load(n7 / "n7-population.json")
    n7_expected = sum(len(entries) for entries in n7_population.values())
    checks["N7:preflight"] = (n7 / "preflight.ok").is_file()
    checks["N7:complete-marker"] = (n7 / "campaign.ok").is_file()
    checks["N7:complete-population"] = len(n7_summary) == n7_expected
    checks["N7:resource-cap"] = resource_ok(n7 / "resource-summary.json")
    checks["N7:mtime-recorded"] = mtime_recorded(n7 / "reference-input-mtimes-after.json")

    n8_summary = load(n8 / "n8-summary.json")
    n8_population = sum(len(bench["population"])
                        for bench in n8_summary["benches"].values())
    n8_results = sum(len(bench["results"])
                     for bench in n8_summary["benches"].values())
    checks["N8:complete-marker"] = (n8 / "campaign.ok").is_file()
    checks["N8:complete-population"] = n8_results == n8_population
    checks["N8:population:coral-npu"] = len(
        n8_summary["benches"].get("coral-npu", {}).get("population", [])) == 6
    checks["N8:population:PLENA_full"] = len(
        n8_summary["benches"].get("PLENA_full", {}).get("population", [])) == 76
    checks["N8:population:tiny-tpu"] = len(
        n8_summary["benches"].get("tiny-tpu", {}).get("population", [])) == 0
    checks["N8:initial-watch-interruption-recorded"] = load(
        n8 / "resource-summary.json").get("limit_exceeded") is True
    checks["N8:resumed-resource-cap"] = n8_resume_resource_ok(n8)
    checks["N8:mtime-recorded"] = mtime_recorded(n8 / "reference-input-mtimes-after.json")

    for heading in (
        "## N6 — direct top baseline (complete)",
        "## N9 — tiny-tpu top long-budget baseline (complete)",
        "## N7 — runtime assumption isolation and antecedent cover (complete)",
        "## N8 — ancestor replay of module-level refutations (complete)",
    ):
        checks[f"report:{heading[3:5]}"] = heading in report

    result = {"complete": all(checks.values()), "checks": checks, "errors": errors}
    output = runs / "N6-N9-completion-audit.json"
    output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, sort_keys=True))
    if not result["complete"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
