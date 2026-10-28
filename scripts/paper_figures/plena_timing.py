"""Add final PLENA measurements to the existing, source-matched timing plots."""
import json
import math
import statistics


def apply(reader, data):
    from .dataset import RECOUNT, require, timing_summary
    if not data.get("plena_refresh") or data["plena_refresh"][0]["top_completed"] != 106:
        return
    database = reader.path("plena-refresh-20261028/paper-current.txt").read_text().strip()
    latest = {(r["arm"], r["source_entry"], r["instance"]): r
              for r in data["plena_refresh_checks"]}
    source = {(r["arm"], r["entry"]): r for r in data["source_rows"]
              if r["design"] == "PLENA_full"}
    metadata = {r["key"]: r["value"] for r in reader.rows(database, "SELECT * FROM metadata")}
    checks = {"local": {}, "all-depth": {}}

    def receipt(path, entry, instance, elapsed):
        result = reader.saved_json(path)
        job = reader.saved_json(path.rsplit("/", 1)[0] + "/request.json")
        require(job["target"]["source_entry"] == entry and job["target"]["instance"] == instance,
                f"PLENA timing target differs: {path}")
        require(result["identity"]["job_id"] == job["job_id"], f"PLENA timing Job differs: {path}")
        actual = result["timing"]["elapsed_s"]
        require(elapsed is not None and elapsed > 0 and math.isclose(actual, elapsed, abs_tol=1e-6),
                f"PLENA timing receipt differs: {path}")
        return result, job

    for record in reader.rows(RECOUNT, "SELECT data FROM raw WHERE design='PLENA_full' "
                              "AND arm IN ('local','all-depth') AND depth>0"):
        raw = json.loads(record["data"])
        arm, entry, instance = (raw[k] for k in ("arm", "source_entry", "instance"))
        require(raw["eligibility"] == "ready" and raw["attempts"], "Unmeasured PLENA placement")
        old = raw["attempts"][-1]
        old_path = old["result"]["path"]
        replacement = latest.get((arm, entry, instance))
        path = replacement["result_path"] if replacement else old_path
        elapsed = replacement["elapsed_s"] if replacement else old["elapsed_s"]
        result, job = receipt(path, entry, instance, elapsed)
        # A refreshed measurement replaces a check's cost, not its position in
        # the recorded original All depth schedule. This is check work, not
        # concurrent campaign wall time or a newly observed end-to-end latency.
        original = reader.saved_json(old_path)
        row = dict(design="PLENA_full", source_entry=entry, instance=instance,
                   depth=raw["depth"], outcome=result["outcome"], verdict=result["verdict"],
                   check_s=elapsed, result=path, budget_s=job["engine"]["timeout_s"],
                   prior_trial_s=sum(a.get("elapsed_s") or 0 for a in
                                     (raw["attempts"] if replacement else raw["attempts"][:-1])),
                   execution_commit=metadata["runner_commit"] if replacement else old["execution_commit"],
                   execution_modes="shared-pool-2-then-4" if replacement else raw["execution_modes"],
                   started_utc=result["timing"]["started_utc"], finished_utc=result["timing"]["finished_utc"],
                   schedule_started_utc=original["timing"]["started_utc"],
                   replaced_measurement=int(bool(replacement)))
        require(instance not in checks[arm].setdefault(entry, {}), "Duplicate PLENA check")
        checks[arm][entry][instance] = row

    pairs = []
    for (arm, entry, instance), top in latest.items():
        if arm != "direct":
            continue
        require(len(checks["local"][entry]) == 1, "Deepest must have one adopted placement")
        local = next(iter(checks["local"][entry].values()))
        result, job = receipt(top["result_path"], entry, instance, top["elapsed_s"])
        pair = dict.fromkeys(data["pairs"][0])
        pair.update(design="PLENA_full", source_entry=entry, local_instance=local["instance"],
                    local_depth=local["depth"], local_raw=local["verdict"], direct_raw=result["verdict"],
                    local_check_s=local["check_s"], direct_check_s=top["elapsed_s"],
                    local_result=local["result"], direct_result=top["result_path"],
                    local_budget_s=local["budget_s"], direct_budget_s=job["engine"]["timeout_s"],
                    local_prior_trial_s=local["prior_trial_s"], local_evidence="plena-refresh-or-retained",
                    local_execution_commit=local["execution_commit"], local_execution_modes=local["execution_modes"],
                    direct_execution_commit=metadata["runner_commit"], direct_execution_modes="shared-pool-4",
                    local_replay_source=source[("local-replay", entry)]["status"],
                    all_depth_source=source[("all-depth", entry)]["status"],
                    direct_source=source[("direct", entry)]["status"])
        pairs.append(pair)
    require(len(pairs) == 106, "Incomplete final PLENA timing cohort")
    data["pairs"].extend(sorted(pairs, key=lambda r: r["source_entry"]))
    cohort, data["timing"] = timing_summary(data["pairs"])
    data["proof_pairs"] = cohort
    for pair in (p for p in cohort if p["design"] == "PLENA_full"):
        entry = pair["source_entry"]
        components = list(checks["all-depth"][entry].values())
        require(bool(components), "Missing PLENA All depth proof costs")
        data["all_depth_timing_components"].extend(components)
        row = {key: pair[key] for key in ("design", "source_entry", "local_check_s", "direct_check_s",
                                          "local_instance", "local_result", "direct_result")}
        row.update(all_depth_check_s=sum(r["check_s"] for r in components),
                   all_depth_placements=len(components),
                   all_depth_prior_trial_s=sum(r["prior_trial_s"] for r in components),
                   all_depth_qualification=source[("all-depth", entry)]["qualification"],
                   all_depth_basis="sum of adopted checks at every evaluated below-top placement")
        data["proof_distribution"].append(row)

    refuted = [p for p in pairs if p["direct_raw"] == "refuted"
               and p["all_depth_source"] == p["direct_source"] == "refuted"]
    rows = []
    for pair in refuted:
        entry = pair["source_entry"]
        ordered = sorted(checks["all-depth"][entry].values(),
                         key=lambda r: (r["schedule_started_utc"], r["instance"]))
        total = excluded = 0
        first = None
        for index, check in enumerate(ordered):
            counted = first is None
            if counted:
                total += check["check_s"]
                excluded += check["prior_trial_s"]
                if check["outcome"] == "completed" and check["verdict"] == "refuted":
                    first = index
            data["first_refutation_components"].append(dict(
                check, sequence=index + 1, counted_to_first=int(counted), reused_supplement=0,
                excluded_trial_s=check["prior_trial_s"]))
        require(first is not None, "No measured PLENA local counterexample")
        rows.append(dict(design="PLENA_full", source_entry=entry, consflow_first_refute_s=total,
                         top_first_refute_s=pair["direct_check_s"],
                         consflow_first_instance=ordered[first]["instance"],
                         consflow_first_result=ordered[first]["result"], consflow_checks_to_first=first + 1,
                         consflow_evaluated_placements=len(ordered), consflow_excluded_trial_s=excluded,
                         consflow_reused_supplements=0,
                         consflow_basis="original below-top placement order with final adopted check costs",
                         top_result=pair["direct_result"], top_budget_s=pair["direct_budget_s"],
                         top_execution_commit=pair["direct_execution_commit"],
                         top_execution_modes=pair["direct_execution_modes"]))
    data["first_refutation_distribution"].extend(rows)
    summary = dict(design="PLENA_full", common_refuted_properties=len(rows))
    for side in ("consflow", "top"):
        times = [r[f"{side}_first_refute_s"] for r in rows]
        summary[f"{side}_sum_s"] = sum(times)
        summary[f"{side}_median_s"] = statistics.median(times)
    summary.update(consflow_faster=sum(r["consflow_first_refute_s"] < r["top_first_refute_s"] for r in rows),
                   top_over_consflow_sum=summary["top_sum_s"] / summary["consflow_sum_s"])
    data["refutation_timing"].append(summary)
    # The seven depth examples also contain shallower checks repaired by the
    # final refresh. Preserve their instances, but do not display stale
    # unknowns/times where an adopted replacement now proves the property.
    for cell in data["plena_cells"]:
        check = checks["all-depth"][cell["source_entry"]][cell["instance"]]
        cell.update(verdict=check["verdict"], elapsed_s=check["check_s"],
                    budget_s=check["budget_s"], execution_commit=check["execution_commit"],
                    result=check["result"])
    for case in data["plena_cases"]:
        entry = case["source_entry"]
        top = next(p for p in pairs if p["source_entry"] == entry)
        case.update(prior_root_verdict=case["root_verdict"], prior_root_result=case["root_result"],
                    root_verdict=top["direct_raw"], root_result=top["direct_result"],
                    root_budget_s=top["direct_budget_s"], root_memory_gib=192,
                    root_execution_commit=top["direct_execution_commit"])
        require(checks["all-depth"][entry][case["leaf_instance"]]["verdict"] == "refuted"
                and checks["all-depth"][entry][case["middle_instance"]]["verdict"] == "proved",
                f"Final PLENA refresh changed the advertised depth example: {entry}")
    data["direct_only_sources"] = [r for r in data["pairs"] if r["direct_source"] in ("verified", "refuted")
                                   and r["local_replay_source"] not in ("verified", "refuted")]
    data["direct_only_raw"] = [r for r in data["pairs"] if r["direct_raw"] in ("proved", "refuted")
                               and r["local_raw"] not in ("proved", "refuted")]
