#!/usr/bin/env python3
"""Run N8's ancestor replays through the normal transport/redeem path."""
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


EXCLUDED = {
    "PLENA_full": {
        "plena_spec.rst_instr_d_rdy": "deleted-by-ruling: ready is free in reset",
        "plena_spec.rst_m_ele_d_rdy": "deleted-by-ruling: ready is free in reset",
        "plena_spec.rst_v_ele_d_rdy": "deleted-by-ruling: ready is free in reset",
        "plena_spec.rst_m_scl_d_rdy": "deleted-by-ruling: ready is free in reset",
        "plena_spec.rst_v_scl_d_rdy": "deleted-by-ruling: ready is free in reset",
        "plena_spec.wf_m_ele_a_putfull_mask": "isolation-study split verdict",
        "plena_spec.wf_v_ele_a_putfull_mask": "isolation-study split verdict",
        "plena_spec.data_m_ele_a_is_ul": "isolation-study split verdict",
        "plena_spec.data_v_ele_a_is_ul": "isolation-study split verdict",
        "plena_spec.rst_m_ele_a": "isolation-study split verdict",
        "plena_spec.rst_v_ele_a": "isolation-study split verdict",
    },
}


# The outer campaign monitor is a 128 GiB hard ceiling.  A 128 GiB solver
# budget leaves no room for the driver/process tree itself, so high-budget N8
# attempts use this measured-safe inner cap.
HIGH_MEMORY_GIB = 96


def load(path):
    with path.open() as stream:
        return json.load(stream)


def top_instance(rows):
    return min({row["instance"] for row in rows},
               key=lambda instance: (instance.count("."), instance))


def parent(instance):
    return instance.rsplit(".", 1)[0] if "." in instance else ""


def candidates(bench):
    rows = load(ROOT / "log" / bench / "verdicts.json")["verdicts"]
    top = top_instance(rows)
    by_property = {}
    for row in rows:
        by_property.setdefault(row["property"], []).append(row)

    selected, skipped = [], []
    excluded = EXCLUDED.get(bench, {})
    for prop, entries in sorted(by_property.items()):
        refuted = [row for row in entries if row.get("status") == "refuted"]
        if not refuted:
            continue
        if any(row["instance"] == top for row in refuted):
            skipped.append({"property": prop, "reason": "already-refuted-at-top"})
            continue
        if prop in excluded:
            skipped.append({"property": prop, "reason": excluded[prop]})
            continue
        child = min(refuted,
                    key=lambda row: (row["instance"].count("."), row["instance"]))
        ancestor = parent(child["instance"])
        if not ancestor or not any(row["instance"] == ancestor for row in entries):
            skipped.append({"property": prop,
                            "reason": "no parent landing in the ledger"})
            continue
        selected.append({"property": prop, "child": child["instance"],
                         "ancestor": ancestor})
    return top, selected, skipped


def result_row(path, instance, prop, filename="verdicts.json"):
    for row in load(path / filename)["verdicts"]:
        if row["instance"] == instance and row["property"] == prop:
            return row
    return {"instance": instance, "property": prop, "status": "unknown",
            "detail": "target produced no verdict row"}


def write_summary(path, summary):
    path.write_text(json.dumps(summary, indent=2) + "\n")


def stage_records(run_root, bench, case, base):
    """Return previously started records for a stage and its resume suffixes."""
    case_root = run_root / bench / case
    records = []
    for directory in sorted(case_root.glob(f"{base}*")):
        if directory.name != base and not directory.name.startswith(base + "-resume-"):
            continue
        command = directory / "command.json"
        if command.is_file():
            records.append((directory.name, load(command)))
    return records


def completed_stage(run_root, bench, case, base):
    for _, record in stage_records(run_root, bench, case, base):
        if "finished" in record and "verdict" in record:
            return record
    return None


def start_or_resume(bench, run_id, case, base, instance, prop, timeout, memory,
                    run_root, cover=False):
    completed = completed_stage(run_root, bench, case, base)
    if completed is not None:
        return completed, []

    previous = [record for _, record in stage_records(run_root, bench, case, base)]
    if previous:
        stage = f"{base}-resume-{len(previous)}"
    else:
        stage = base
    attempt = invoke(bench, run_id, case, stage, instance, prop, timeout, memory,
                     cover=cover)
    interrupted = []
    for record in previous:
        record = dict(record)
        record["interruption"] = "outer 128 GiB resource watcher stopped this attempt"
        interrupted.append(record)
    return attempt, interrupted


def invoke(bench, run_id, case, stage, instance, prop, timeout, memory,
           cover=False):
    log_dir = ROOT / "log" / "runs" / run_id / bench / case / stage
    out_dir = ROOT / "Result" / "runs" / run_id / bench / case / stage
    log_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    target = log_dir / "targets.tsv"
    target.write_text("# instance\tproperty\tclass\n" +
                      f"{instance}\t{prop}\tN8-{stage}\n")

    args = argparse.Namespace(bench=bench, spec=None, top=None)
    spec, top, includes, defines, prelude, netlist = consflow.benchmark_inputs(args)
    command = [str(consflow.VEVAL), "transport"]
    if prelude:
        command.append(prelude)
    command += [spec, consflow.rel(netlist), "--top", top, "--verilog",
                *includes, *defines, "--out", consflow.rel(out_dir),
                "--log", consflow.rel(log_dir), "--prove",
                "--prove-timeout", str(timeout), "--prove-memory", str(memory),
                "--redeem", consflow.rel(target),
                "--redeem-shared-memory", str(memory),
                "--environment-profile", "full"]
    if cover:
        command += ["--cover-antecedent", "--cover-bound", "25"]

    record = {"bench": bench, "case": case, "stage": stage,
              "instance": instance, "property": prop, "timeout_s": timeout,
              "memory_gib": memory, "kind": "antecedent-cover" if cover else "replay",
              "command": command, "started": time.time()}
    (log_dir / "command.json").write_text(json.dumps(record, indent=2) + "\n")
    print(f"N8 {bench} {case} {stage}: {instance} {prop}", flush=True)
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


def replay_outcome(record, top):
    status = record["verdict"].get("status")
    if status == "refuted":
        return "replayed-at-top" if record["instance"] == top else "replayed-at-ancestor"
    if status == "proved":
        return "environment-excludes"
    return "undecided"


def run_case(bench, run_id, ordinal, row, top, run_root):
    prop, ancestor = row["property"], row["ancestor"]
    case = f"{ordinal:03d}-{re.sub(r'[^A-Za-z0-9_.-]+', '_', prop.split('.')[-1])}"
    primary, interrupted = start_or_resume(
        bench, run_id, case, "primary", ancestor, prop, 60, 32, run_root)
    attempts = [primary]
    outcome = replay_outcome(primary, top)
    result = {"bench": bench, "case": case, "property": prop,
              "refuted_child": row["child"], "ancestor": ancestor,
              "attempts": attempts, "outcome": outcome}
    if interrupted:
        result["interrupted_attempts"] = interrupted
    if outcome != "undecided":
        return result

    retry, interrupted = start_or_resume(
        bench, run_id, case, "retry", ancestor, prop, 600, HIGH_MEMORY_GIB,
        run_root)
    attempts.append(retry)
    result["budget_deviation"] = (
        f"retry/cover use {HIGH_MEMORY_GIB} GiB: below the specification's "
        "200 GiB and the 128 GiB campaign ceiling to retain process-tree headroom")
    if interrupted:
        result.setdefault("interrupted_attempts", []).extend(interrupted)
    outcome = replay_outcome(retry, top)
    if outcome != "undecided":
        result["outcome"] = outcome
        return result

    cover, interrupted = start_or_resume(
        bench, run_id, case, "cover", ancestor, prop, 600, HIGH_MEMORY_GIB,
        run_root, cover=True)
    attempts.append(cover)
    if interrupted:
        result.setdefault("interrupted_attempts", []).extend(interrupted)
    status = cover["verdict"].get("status")
    if status == "refuted":
        result["outcome"] = "input-producible"
    elif status == "bounded-clean":
        result["outcome"] = "not-producible-at-depth"
    else:
        result["outcome"] = "could-not-fit"
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--resume", action="store_true",
                        help="continue a run without repeating completed cases")
    parser.add_argument("--bench", action="append",
                        choices=("coral-npu", "PLENA_full", "tiny-tpu"))
    args = parser.parse_args()
    benches = args.bench or ["coral-npu", "PLENA_full", "tiny-tpu"]
    run_root = ROOT / "log" / "runs" / args.run_id
    run_root.mkdir(parents=True, exist_ok=True)
    summary_path = run_root / "n8-summary.json"
    if args.resume:
        if not summary_path.is_file():
            parser.error("--resume needs an existing n8-summary.json")
        summary = load(summary_path)
        summary.setdefault("resumes", []).append({
            "started": time.time(),
            "high_memory_gib": HIGH_MEMORY_GIB,
            "reason": "preserve completed cases after the outer 128 GiB watcher interrupted a high-budget attempt",
        })
    else:
        subprocess.run([sys.executable, "artifact/oneclick/frozen_mtime.py", "snapshot",
                        "--root", str(ROOT), "--output",
                        str(run_root / "reference-input-mtimes-before.json")],
                       cwd=ROOT, check=True)
        summary = {"run_id": args.run_id, "benches": {}}

    for bench in benches:
        top, rows, skipped = candidates(bench)
        print(f"N8 {bench}: {len(rows)} replay candidate(s), {len(skipped)} excluded",
              flush=True)
        previous = summary["benches"].get(bench, {})
        bench_summary = {"top": top, "population": rows, "excluded": skipped,
                         "results": previous.get("results", [])}
        summary["benches"][bench] = bench_summary
        write_summary(summary_path, summary)
        completed = {result["property"] for result in bench_summary["results"]}
        for ordinal, row in enumerate(rows, 1):
            if row["property"] in completed:
                continue
            bench_summary["results"].append(run_case(bench, args.run_id, ordinal,
                                                       row, top, run_root))
            write_summary(summary_path, summary)

    subprocess.run([sys.executable, "artifact/oneclick/frozen_mtime.py", "check",
                    "--root", str(ROOT), "--before",
                    str(run_root / "reference-input-mtimes-before.json"),
                    "--output", str(run_root / "reference-input-mtimes-after.json"),
                    "--allow-changes"],
                   cwd=ROOT, check=True)
    (run_root / "campaign.ok").write_text(f"N8 completed {time.time()}\n")


if __name__ == "__main__":
    main()
