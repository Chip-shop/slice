#!/usr/bin/env python3
"""Run N7's assumption-isolation arms through the normal transport driver."""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import consflow  # noqa: E402


def load(path):
    with path.open() as stream:
        return json.load(stream)


def assumption_count(row):
    found = re.search(r"assuming (\d+) environment constraint", row.get("detail", ""))
    return int(found.group(1)) if found else 0


def candidates(bench):
    rows = load(ROOT / "log" / bench / "verdicts.json")["verdicts"]
    return [row for row in rows
            if row.get("status") == "proved" and assumption_count(row) != 0]


def assumption_classes(bench):
    rows = load(ROOT / "log" / bench / "discharge.json")["discharge"]
    return {(row["instance"], row["property"]): row["classification"]
            for row in rows}


def unique(values):
    return list(dict.fromkeys(values))


def result_row(path, instance, prop, filename="verdicts.json"):
    verdicts = load(path / filename)["verdicts"]
    for row in verdicts:
        if row["instance"] == instance and row["property"] == prop:
            return row
    return {"instance": instance, "property": prop, "status": "unknown",
            "detail": "target produced no verdict row"}


def invoke(bench, run_id, case, stage, instance, prop, profile, allowlist,
           cover=False):
    log_dir = ROOT / "log" / "runs" / run_id / bench / case / stage
    out_dir = ROOT / "Result" / "runs" / run_id / bench / case / stage
    log_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = log_dir / "targets.tsv"
    target.write_text("# instance\tproperty\tclass\n" +
                      f"{instance}\t{prop}\tN7-{stage}\n")

    args = argparse.Namespace(bench=bench, spec=None, top=None)
    spec, top, includes, defines, prelude, netlist = consflow.benchmark_inputs(args)
    command = [str(consflow.VEVAL), "transport"]
    if prelude:
        command.append(prelude)
    command += [spec, consflow.rel(netlist), "--top", top, "--verilog",
                *includes, *defines, "--out", consflow.rel(out_dir),
                "--log", consflow.rel(log_dir), "--prove",
                "--prove-timeout", "60", "--prove-memory", "32",
                "--redeem", consflow.rel(target),
                "--redeem-shared-memory", "32", "--environment-profile",
                profile]
    if cover:
        command += ["--cover-antecedent", "--cover-bound", "25"]
    if profile == "allowlist":
        names = log_dir / "allowlist.txt"
        names.write_text("".join(f"{instance}\t{name}\n" for name in allowlist))
        command += ["--environment-allowlist", consflow.rel(names)]

    record = {"bench": bench, "case": case, "stage": stage,
              "instance": instance, "property": prop, "profile": profile,
              "allowlist": allowlist, "kind": "antecedent-cover" if cover else "proof",
              "command": command,
              "started": time.time()}
    (log_dir / "command.json").write_text(json.dumps(record, indent=2) + "\n")
    print(f"N7 {bench} {case} {stage}: {profile}", flush=True)
    completed = subprocess.run(command, cwd=ROOT, stdout=subprocess.DEVNULL)
    record["finished"] = time.time()
    record["exit_code"] = completed.returncode
    result_file = "cover.json" if cover else "verdicts.json"
    if completed.returncode == 0 and (log_dir / result_file).is_file():
        record["verdict"] = result_row(log_dir, instance, prop, result_file)
    else:
        record["verdict"] = {"instance": instance, "property": prop,
                             "status": "unknown",
                             "detail": f"veval exited {completed.returncode}"}
    (log_dir / "command.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def vacuity(bench, run_id, case, instance, prop, profile, allowlist):
    cover = invoke(bench, run_id, case, "cover", instance, prop, profile,
                   allowlist, cover=True)
    verdict = cover["verdict"]
    status = verdict.get("status")
    if status == "refuted":
        outcome = "reached"
    elif status == "bounded-clean":
        outcome = "unreached-at-depth"
    elif status == "unsupported":
        outcome = "not-an-applicable-implication"
    else:
        outcome = "unreached-at-budget"
    return {"outcome": outcome, "attempt": cover}


def minimise(bench, run_id, ordinal, row, classes):
    instance, prop = row["instance"], row["property"]
    case = f"{ordinal:03d}-{re.sub(r'[^A-Za-z0-9_.-]+', '_', prop.split('.')[-1])}"
    full = invoke(bench, run_id, case, "full", instance, prop, "full", [])
    full_verdict = full["verdict"]
    in_force = unique(full_verdict.get("assumptions_in_force", []))
    dropped = unique(full_verdict.get("assumptions_dropped", []))
    result = {
        "bench": bench, "case": case, "instance": instance,
        "property": prop, "carried_in_reference": assumption_count(row),
        "full": full, "in_force": in_force, "dropped": dropped,
        "minimal": None, "minimal_classes": {}, "outcome": "",
        "vacuity": {"outcome": "not-run"}, "attempts": [full],
    }
    if full_verdict.get("status") != "proved":
        result["outcome"] = "full-profile-not-proved"
        return result

    result["vacuity"] = vacuity(bench, run_id, case, instance, prop, "full", [])

    isolated = invoke(bench, run_id, case, "isolation", instance, prop,
                      "isolation", [])
    result["attempts"].append(isolated)
    if isolated["verdict"].get("status") == "proved":
        result["minimal"] = []
        result["outcome"] = "needed-zero"
        return result

    selected = []
    for index, name in enumerate(in_force, 1):
        selected.append(name)
        addback = invoke(bench, run_id, case, f"add-{index:02d}", instance,
                         prop, "allowlist", selected)
        result["attempts"].append(addback)
        status = addback["verdict"].get("status")
        if status == "proved":
            result["minimal"] = list(selected)
            result["minimal_classes"] = {
                item: classes.get((instance, item), "unclassified")
                for item in selected
            }
            result["outcome"] = "greedy-proved"
            return result
        if status == "unknown":
            result["outcome"] = "undecided-at-budget"
            return result

    result["outcome"] = "no-proof-after-all-in-force"
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--bench", action="append",
                        choices=("coral-npu", "PLENA_full", "tiny-tpu"))
    args = parser.parse_args()
    benches = args.bench or ["coral-npu", "PLENA_full", "tiny-tpu"]
    run_root = ROOT / "log" / "runs" / args.run_id
    run_root.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, "artifact/oneclick/frozen_mtime.py", "snapshot",
                    "--root", str(ROOT), "--output",
                    str(run_root / "reference-input-mtimes-before.json")],
                   cwd=ROOT, check=True)

    all_results = []
    population = {}
    for bench in benches:
        rows = candidates(bench)
        population[bench] = [
            {"instance": row["instance"], "property": row["property"]}
            for row in rows
        ]
        (run_root / "n7-population.json").write_text(
            json.dumps(population, indent=2) + "\n")
        print(f"N7 {bench}: {len(rows)} proved landing(s) with environment assumptions",
              flush=True)
        classes = assumption_classes(bench)
        for ordinal, row in enumerate(rows, 1):
            result = minimise(bench, args.run_id, ordinal, row, classes)
            all_results.append(result)
            (run_root / "n7-summary.json").write_text(
                json.dumps(all_results, indent=2) + "\n")

    subprocess.run([sys.executable, "artifact/oneclick/frozen_mtime.py", "check",
                    "--root", str(ROOT), "--before",
                    str(run_root / "reference-input-mtimes-before.json"),
                    "--output", str(run_root / "reference-input-mtimes-after.json"),
                    "--allow-changes"],
                   cwd=ROOT, check=True)
    (run_root / "campaign.ok").write_text(f"N7 completed {time.time()}\n")


if __name__ == "__main__":
    main()
