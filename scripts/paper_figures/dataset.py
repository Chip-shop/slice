"""The October 27 paper snapshot, read without invoking verification tools."""

import csv
import json
import math
import sqlite3
import statistics
from collections import Counter, defaultdict, deque
from contextlib import closing
from datetime import datetime


DESIGNS = ("tiny-tpu", "coral-npu", "PLENA_full")
LABELS = dict(zip(DESIGNS, ("Tiny TPU", "Coral", "PLENA")))
SOURCE_STATES = ("verified", "refuted", "refuted-below", "unknown", "not-run")
RAW_STATES = ("proved", "refuted", "bounded-clean", "unknown")
RECOUNT = "result-repair-20261026/recount/results.sqlite"
CURRENT = "supplement-accounting-20261026/current/results.sqlite"
CAMPAIGN = "isca-20261014-01"
SUPPLEMENTS = (
    "coral-local-3600-20261026",
    "coral-remaining21-20261026",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


class Reader:
    def __init__(self, root):
        self.root = root
        self.sources = set()
        self._json = {}

    def path(self, relative):
        path = self.root / relative
        if not path.is_file():
            raise FileNotFoundError(f"Missing saved input: {path}")
        self.sources.add(str(relative))
        return path

    def rows(self, relative, query):
        uri = self.path(relative).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            connection.row_factory = sqlite3.Row
            return [dict(row) for row in connection.execute(query)]

    def json(self, relative):
        key = str(relative)
        if key not in self._json:
            self._json[key] = json.loads(self.path(relative).read_text())
        return self._json[key]

    def saved_json(self, path):
        # Saved receipts use absolute paths from the original machine.
        _, separator, relative = str(path).partition("/experiment/")
        require(bool(separator), f"Saved input is outside the experiment tree: {path}")
        return self.json(relative)

    def csv(self, relative):
        with self.path(relative).open(newline="") as stream:
            return list(csv.DictReader(stream))


def generation(reader):
    measurements = reader.json(f"{CAMPAIGN}/summary/generation.json")
    records, placements, propagation = [], [], []
    for item in measurements:
        if item["side"] not in ("ports-only", "full"):
            continue
        design, side = item["design"], item["side"]
        directory = f"isca-20261011-01/commands/{design}/{side}/inventory/try-000"
        sources = reader.json(f"{directory}/source.json")
        selected = reader.json(f"{directory}/placements.json")
        entries = {row["entry"] for row in sources["entries"] if row["kind"] == "P"}
        require(entries == {row["source"]["entry"] for row in selected},
                f"Generation inventory differs: {design}/{side}")
        below = root = missing = 0
        for row in selected:
            landing = row.get("selected") or {}
            depth = landing.get("relative_depth")
            below += depth is not None and depth > 0
            root += depth == 0
            missing += depth is None
            placements.append(dict(design=design, side=side,
                                   source_entry=row["source"]["entry"],
                                   instance=landing.get("instance"), depth=depth))
        measure = item["generation_measurement"]
        records.append(dict(design=design, side=side, properties=len(entries),
                            assumptions=sources["counts"]["A"],
                            reset_contracts=sources["counts"]["reset-contract"],
                            below_root=below, root_fallback=root, unavailable=missing,
                            generation_s=measure["wall_s"],
                            generation_commit=measure["execution_commit"]))
        if side == "full":
            local_copies = {(row["source"]["entry"], candidate["instance"])
                            for row in selected for candidate in row["all_candidates"]
                            if candidate["relative_depth"] > 0
                            and candidate["keyword"] == "assert"
                            and candidate["route_evidence"]["complete_source_restatement"]
                            and not candidate.get("excluded_reasons")}
            require(len({entry for entry, _ in local_copies}) == below,
                    f"Propagated-source count differs from selected placements: {design}")
            require(below + root == len(entries) and missing == 0,
                    f"Propagation table has unavailable source properties: {design}")
            propagation.append(dict(design=design, source_properties=len(entries),
                                    propagated_below_top=below, propagated_percent=100 * below / len(entries),
                                    local_property_copies=len(local_copies), top_only=root))
    return records, placements, propagation


def conclusions(current, all_depth):
    combined = [dict(row, snapshot="current") for row in current]
    combined += [dict(row) for row in all_depth]
    seen = set()
    for row in combined:
        key = (row["design"], row["arm"], row["entry"])
        require(key not in seen, f"Duplicate source conclusion: {key}")
        require(row["status"] in SOURCE_STATES, f"Unexpected conclusion: {row}")
        seen.add(key)
    counts = []
    for design in DESIGNS:
        for arm in ("local-replay", "all-depth", "direct"):
            rows = [r for r in combined if r["design"] == design and r["arm"] == arm]
            tally = Counter(r["status"] for r in rows)
            counts.append(dict(design=design, arm=arm, total=len(rows),
                               **{s: tally[s] for s in SOURCE_STATES}))
    return combined, counts


def without_budget(job):
    return {key: ({k: v for k, v in value.items() if k not in ("timeout_s", "memory_gb")}
                  if key == "engine" else value)
            for key, value in job.items() if key != "job_id"}


def updated_all_depth(reader, historical, current):
    """Reuse completed checks only for matching saved All depth tasks."""
    rows = [dict(r, snapshot="historical") for r in historical if r["arm"] == "all-depth"]
    by_entry = {r["entry"]: r for r in rows if r["design"] == "coral-npu"}
    current_by_entry = {r["entry"]: r for r in current
                        if r["design"] == "coral-npu" and r["arm"] == "local-replay"}
    qualification_paths = {r["qualification"] for r in by_entry.values()}
    require(len(qualification_paths) == 1, "Ambiguous Coral All depth qualification")
    original = reader.saved_json(next(iter(qualification_paths)))
    original_sources = {p["entry"]: p["arms"][0]["source"] for p in original["properties"]}
    confirmations = {r["entry"]: r for r in reader.rows(CURRENT, "SELECT * FROM supplement_results")}

    def match(entry, instance, result_path):
        request = reader.saved_json(str(result_path).rsplit("/", 1)[0] + "/request.json")
        for landing in reversed(original_sources[entry]["landings"]):
            if landing["instance"] != instance:
                continue
            old_path = landing["result_ref"]
            prior = reader.saved_json(old_path.rsplit("/", 1)[0] + "/request.json")
            if without_budget(prior) == without_budget(request):
                return old_path, request
        raise ValueError(f"Supplement has no matching All depth task: {entry} at {instance}")

    reused, seen = [], set()
    for batch in SUPPLEMENTS:
        for case in reader.rows(f"{CAMPAIGN}/supplements/{batch}/results.sqlite",
                                "SELECT * FROM cases ORDER BY source_entry"):
            entry = case["source_entry"]
            require(entry not in seen, f"Duplicate All depth supplement: {entry}")
            seen.add(entry)
            row, now = by_entry[entry], current_by_entry[entry]
            require(row["status"] == "unknown", f"Unexpected original All depth status: {entry}")
            old_result, job = match(entry, case["instance"], case["result_path"])
            result = reader.saved_json(case["result_path"])
            require(case["status"] in ("completed", "reused") and
                    case["outcome"] == result["outcome"] == "completed" and
                    result["identity"]["job_id"] == job["job_id"] and result["verdict"] == case["verdict"],
                    f"Supplement receipt differs: {entry}")
            require(result["timing"]["elapsed_s"] == case["elapsed_s"], f"Changed elapsed time: {entry}")
            root_result = original_root_result = qualification = None
            if result["verdict"] == "refuted":
                confirmation = confirmations[entry]
                require(confirmation["local_result"] == case["result_path"], f"Different checked Result: {entry}")
                qualification = now["qualification"]
                checked = reader.saved_json(qualification)
                source = next(p["arms"][0]["source"] for p in checked["properties"] if p["entry"] == entry)
                require(source["status"] == now["status"] == "refuted", f"Unconfirmed source refutation: {entry}")
                local = [l for l in source["landings"] if l["result_ref"] == case["result_path"]]
                require(len(local) == 1 and local[0]["outcome"] == "completed" and local[0]["verdict"] == "refuted",
                        f"Supplement was not read by the source checker: {entry}")
                root_result = confirmation["root_confirmation"]
                roots = [l for l in source["landings"] if l["result_ref"] == root_result]
                require(len(roots) == 1 and roots[0]["outcome"] == "completed" and
                        roots[0]["verdict"] == "refuted" and (roots[0].get("root_context") or {}).get("confirmed"),
                        f"Missing checked Top confirmation: {entry}")
                original_root_result, root_job = match(entry, roots[0]["instance"], root_result)
                root_receipt = reader.saved_json(root_result)
                require(root_receipt["identity"]["job_id"] == root_job["job_id"] and
                        root_receipt["outcome"] == "completed" and root_receipt["verdict"] == "refuted",
                        f"Top receipt differs: {entry}")
            else:
                require(result["verdict"] in ("unknown", "bounded-clean") and now["status"] == "unknown",
                        f"New decisive supplement requires source recount: {entry}")
            reused.append(dict(source_entry=entry, instance=case["instance"], batch=batch,
                               original_all_depth_result=old_result, reused_result=case["result_path"],
                               original_action=case["action"], root_confirmation=root_result,
                               original_all_depth_root_result=original_root_result,
                               qualification=qualification, prior_status=row["status"], status=now["status"],
                               raw_verdict=result["verdict"], elapsed_s=case["elapsed_s"],
                               budget_s=job["engine"]["timeout_s"], memory_gib=job["engine"]["memory_gb"],
                               new_solver_jobs=0, comparison="same Job except id and time/memory budgets"))
            row.update(prior_status=row["status"], status=now["status"], snapshot="current-with-supplement-reuse",
                       reused_result=case["result_path"], original_qualification=row["qualification"],
                       qualification=qualification or row["qualification"])
    return rows, reused


def accepted_below_top(checked):
    root = checked["run"]["design_under_study"]
    nodes = {n["proof_id"]: n for n in checked["proof_nodes"]}
    candidates = {pid: n for pid, n in nodes.items()
                  if n["instance"].startswith(root + ".") and n["d2"]["eligible"]}
    pending, consumers = {}, defaultdict(list)
    for pid, node in candidates.items():
        dependencies = set(node["d2"]["support"])
        require(dependencies <= nodes.keys(), f"Missing recorded proof support: {pid}")
        pending[pid] = len(dependencies)
        for dependency in dependencies:
            consumers[dependency].append(pid)
    ready = deque(pid for pid, count in pending.items() if count == 0)
    accepted = set()
    while ready:
        pid = ready.popleft()
        accepted.add(pid)
        for consumer in consumers[pid]:
            pending[consumer] -= 1
            if pending[consumer] == 0:
                ready.append(consumer)
    return root, accepted


def all_depth_below_top(reader, original, cohort, reused):
    """Exclude root checks and their proof dependencies from the paper arm."""
    original_by_key = {(r["design"], r["entry"]): r for r in original}
    supplement_ces = {("coral-npu", r["source_entry"]): r for r in reused
                      if r["raw_verdict"] == "refuted"}
    rows, evidence = [], []
    for record in reader.rows(RECOUNT, "SELECT design,path FROM qualifications WHERE arm='all-depth'"):
        design = record["design"]
        checked = reader.saved_json(record["path"])
        root, accepted = accepted_below_top(checked)
        for prop in checked["properties"]:
            key = (design, prop["entry"])
            if key not in cohort:
                continue
            old = original_by_key[key]
            source = next(a["source"] for a in prop["arms"] if a["arm_id"] == "all-depth")
            landings = [l for l in source["landings"] if l["instance"].startswith(root + ".")]
            proofs = [l for l in landings if "proof:" + l["attempt"] in accepted]
            refutations = {l["result_ref"] for l in landings
                           if l["outcome"] == "completed" and l["verdict"] == "refuted"}
            supplement = supplement_ces.get(key)
            if supplement:
                require(supplement["instance"].startswith(root + "."), "Top-only supplement in local cohort")
                refutations.add(supplement["reused_result"])
            status = ("verified" if proofs else
                      ("refuted" if old["status"] == "refuted" else "refuted-below")
                      if refutations else "unknown")
            require(status != "verified" or old["status"] == "verified",
                    f"Removing Top unexpectedly created a source proof: {key}")
            rows.append(dict(old, status=status, prior_with_top_status=old["status"],
                             snapshot="below-top-only", scope_qualification=record["path"]))
            evidence.append(dict(design=design, source_entry=prop["entry"],
                                 prior_with_top_status=old["status"], status=status,
                                 local_proofs=sum(l["verdict"] == "proved" for l in landings),
                                 qualified_local_proofs=len(proofs), local_counterexamples=len(refutations),
                                 accepted_proofs=";".join("proof:" + l["attempt"] for l in proofs),
                                 supplement_result=supplement["reused_result"] if supplement else None,
                                 qualification=record["path"]))
    require({(r["design"], r["entry"]) for r in rows} == cohort, "Incomplete below-top All depth cohort")
    return rows, evidence


def comparisons(reader, current):
    pairs = reader.rows(RECOUNT, "SELECT * FROM local_direct ORDER BY design,source_entry")
    by_key = {(r["design"], r["source_entry"]): r for r in pairs}
    source_map = {(r["design"], r["arm"], r["entry"]): r["status"] for r in current}
    for row in pairs:
        row["historical_local_source"] = row.pop("local_source")
        row["historical_all_depth_source"] = row.pop("all_depth_source")
        row.update(old_local_raw=row["local_raw"], old_local_check_s=row["local_check_s"],
                   old_local_budget_s=row["local_budget_s"], old_local_result=row["local_result"],
                   old_local_execution_commit=row["local_execution_commit"],
                   old_local_execution_modes=row["local_execution_modes"], local_evidence="campaign")
        key = (row["design"], "local-replay", row["source_entry"])
        row["local_replay_source"] = source_map[key]
        row["direct_source"] = source_map[(row["design"], "direct", row["source_entry"])]

    supplements, changed = [], set()
    confirmations = {r["entry"]: r for r in reader.rows(CURRENT, "SELECT * FROM supplement_results")}
    for batch in SUPPLEMENTS:
        path = f"{CAMPAIGN}/supplements/{batch}/results.sqlite"
        meta = {r["key"]: r["value"] for r in reader.rows(path, "SELECT * FROM metadata")}
        for case in reader.rows(path, "SELECT * FROM cases ORDER BY source_entry"):
            entry = case["source_entry"]
            require(entry not in changed, f"Overlapping supplement batches: {entry}")
            changed.add(entry)
            require(case["status"] in ("completed", "reused") and case["outcome"] == "completed",
                    f"Supplement is unfinished: {entry}")
            row = by_key[("coral-npu", entry)]
            require(row["local_instance"] == case["instance"], f"Supplement changed landing: {entry}")
            require(row["local_result"] == case["old_local_result"], f"Supplement prior result differs: {entry}")
            before = row["local_raw"]
            if batch == SUPPLEMENTS[1]:
                require(case["verdict"] == before,
                        "The remaining-21 outcomes changed; regenerate source accounting before plotting")
            reused = case["action"] == "reuse-identical-direct"
            confirmation = confirmations.get(entry, {})
            row.update(local_raw=case["verdict"], local_check_s=case["elapsed_s"],
                       local_budget_s=float(meta["timeout_s"]), local_result=case["result_path"],
                       local_execution_commit=(row["direct_execution_commit"] if reused
                                               else meta["execution_commit"]),
                       local_execution_modes=(row["direct_execution_modes"] if reused
                                              else f"shared-pool-{meta['max_workers']}"),
                       local_evidence=case["action"],
                       root_confirmation=confirmation.get("root_confirmation"))
            supplements.append(dict(batch=batch, source_entry=entry, instance=case["instance"],
                                    action=case["action"], before=before, after=case["verdict"],
                                    before_s=case["old_local_elapsed_s"], after_s=case["elapsed_s"],
                                    budget_s=float(meta["timeout_s"]), memory_gib=int(meta["job_memory_gib"]),
                                    workers=int(meta["max_workers"]), reason=case["reason"],
                                    result=case["result_path"],
                                    root_confirmation=confirmation.get("root_confirmation"),
                                    root_confirmation_reused=confirmation.get("root_result_reused", 0)))
    return pairs, supplements


def timing_summary(pairs):
    cohort = [r for r in pairs if r["local_replay_source"] == r["direct_source"] == "verified"
              and r["all_depth_source"] == "verified"
              and r["local_raw"] == r["direct_raw"] == "proved"]
    summaries = []
    for design in DESIGNS:
        rows = [r for r in cohort if r["design"] == design]
        if not rows:
            continue
        local = [r["local_check_s"] for r in rows]
        direct = [r["direct_check_s"] for r in rows]
        require(all(t and t > 0 for t in local + direct), "Missing or zero check time")
        summaries.append(dict(
            design=design, paired_source_proofs=len(rows),
            root_fallbacks=sum(r["local_depth"] == 0 for r in rows),
            local_sum_s=sum(local), direct_sum_s=sum(direct),
            direct_over_local_sum=sum(direct) / sum(local),
            local_median_s=statistics.median(local), direct_median_s=statistics.median(direct),
            median_paired_ratio=statistics.median(d / l for l, d in zip(local, direct)),
            geometric_mean_ratio=math.exp(statistics.mean(math.log(d / l) for l, d in zip(local, direct))),
            local_faster=sum(l < d for l, d in zip(local, direct)),
            prior_local_trials_s=sum(r["local_prior_trial_s"] or 0 for r in rows)))
    return cohort, summaries


def proof_distribution(reader, cohort, all_depth):
    """Sum one adopted check per evaluated below-top placement of each property."""
    by_property = {(p["design"], p["source_entry"]): [] for p in cohort}
    components, seen = [], set()
    for row in reader.rows(RECOUNT, "SELECT data FROM raw WHERE arm='all-depth' "
                           "AND design IN ('tiny-tpu','coral-npu')"):
        raw = json.loads(row["data"])
        key = (raw["design"], raw["source_entry"])
        if key not in by_property or raw["depth"] <= 0:
            continue
        placement = (*key, raw["instance"])
        require(placement not in seen, f"Duplicate All depth placement: {placement}")
        seen.add(placement)
        require(raw["eligibility"] == "ready" and raw["attempts"],
                f"All depth placement has no measured check: {placement}")
        attempt = raw["attempts"][-1]
        require(attempt["outcome"] == raw["outcome"] and attempt["verdict"] == raw["verdict"],
                f"Last attempt differs from adopted All depth result: {placement}")
        elapsed = attempt["elapsed_s"]
        require(elapsed is not None and elapsed > 0, f"Missing All depth check time: {placement}")
        component = dict(design=raw["design"], source_entry=raw["source_entry"],
                         instance=raw["instance"], depth=raw["depth"],
                         outcome=attempt["outcome"], verdict=attempt["verdict"],
                         check_s=elapsed, result=attempt["result"]["path"],
                         budget_s=attempt["budget_s"],
                         prior_trial_s=sum(a.get("elapsed_s") or 0 for a in raw["attempts"][:-1]),
                         execution_commit=attempt["execution_commit"],
                         execution_modes=raw["execution_modes"])
        by_property[key].append(component)
        components.append(component)
    properties = {(row["design"], row["entry"]): row for row in all_depth}
    rows = []
    for pair in cohort:
        key = (pair["design"], pair["source_entry"])
        source = properties[key]
        require(source["status"] == "verified", f"All depth has no source proof: {key}")
        checks = by_property[key]
        require(bool(checks), f"Missing All depth placements: {key}")
        row = {field: pair[field] for field in (
            "design", "source_entry", "local_check_s", "direct_check_s",
            "local_instance", "local_result", "direct_result")}
        row.update(all_depth_check_s=sum(c["check_s"] for c in checks),
                   all_depth_placements=len(checks),
                   all_depth_prior_trial_s=sum(c["prior_trial_s"] for c in checks),
                   all_depth_qualification=source["qualification"],
                   all_depth_basis="sum of adopted checks at every evaluated below-top placement")
        rows.append(row)
    return rows, sorted(components, key=lambda c: (c["design"], c["source_entry"], c["instance"]))


def first_refutation_distribution(reader, pairs, reused):
    """Accumulate adopted checks in recorded order, stopping at the first CE."""
    cohort = [p for p in pairs if p["direct_raw"] == "refuted"
              and p["all_depth_source"] == p["direct_source"] == "refuted"]
    pair_by_key = {(p["design"], p["source_entry"]): p for p in cohort}
    by_property = {key: [] for key in pair_by_key}
    supplements = {("coral-npu", r["source_entry"], r["instance"]): r for r in reused}

    def measured(path, elapsed, outcome, verdict):
        result = reader.saved_json(path)
        timing = result["timing"]
        require(result["outcome"] == outcome and result["verdict"] == verdict
                and (verdict != "refuted" or outcome == "completed"),
                f"Refutation timing receipt differs: {path}")
        require(elapsed is not None and elapsed > 0
                and math.isclose(timing["elapsed_s"], elapsed, rel_tol=0, abs_tol=1e-6),
                f"Missing or inconsistent refutation check time: {path}")
        start, finish = (timing.get(k) for k in ("started_utc", "finished_utc"))
        require(bool(start and finish), f"Missing recorded check order: {path}")
        require(datetime.fromisoformat(start.replace("Z", "+00:00"))
                <= datetime.fromisoformat(finish.replace("Z", "+00:00")),
                f"Invalid recorded check order: {path}")
        return start, finish

    seen = set()
    for row in reader.rows(RECOUNT, "SELECT data FROM raw WHERE arm='all-depth'"):
        raw = json.loads(row["data"])
        key = (raw["design"], raw["source_entry"])
        if key not in by_property or raw["depth"] <= 0:
            continue
        placement = (*key, raw["instance"])
        require(placement not in seen, f"Duplicate refutation placement: {placement}")
        seen.add(placement)
        require(raw["eligibility"] == "ready" and raw["attempts"],
                f"Refutation placement has no measured check: {placement}")
        attempt = raw["attempts"][-1]
        require(attempt["outcome"] == raw["outcome"] and attempt["verdict"] == raw["verdict"],
                f"Last attempt differs from adopted refutation result: {placement}")
        supplement = supplements.get(placement)
        path = supplement["reused_result"] if supplement else attempt["result"]["path"]
        elapsed = supplement["elapsed_s"] if supplement else attempt["elapsed_s"]
        verdict = supplement["raw_verdict"] if supplement else attempt["verdict"]
        outcome = "completed" if supplement else attempt["outcome"]
        start, finish = measured(path, elapsed, outcome, verdict)
        excluded = raw["attempts"] if supplement else raw["attempts"][:-1]
        pair = pair_by_key[key]
        by_property[key].append(dict(
            design=raw["design"], source_entry=raw["source_entry"],
            instance=raw["instance"], depth=raw["depth"], outcome=outcome, verdict=verdict,
            check_s=elapsed, result=path, started_utc=start, finished_utc=finish,
            reused_supplement=int(bool(supplement)),
            budget_s=supplement["budget_s"] if supplement else attempt["budget_s"],
            execution_commit=pair["local_execution_commit"] if supplement else attempt["execution_commit"],
            execution_modes=pair["local_execution_modes"] if supplement else raw["execution_modes"],
            excluded_trial_s=sum(a.get("elapsed_s") or 0 for a in excluded)))

    rows, components, summaries = [], [], []
    for pair in cohort:
        key = (pair["design"], pair["source_entry"])
        checks = sorted(by_property[key], key=lambda c: (c["started_utc"], c["instance"]))
        require(bool(checks), f"Missing All depth refutation checks: {key}")
        total, prior, first = 0, 0, None
        for index, check in enumerate(checks):
            if index:
                require(checks[index - 1]["finished_utc"] <= check["started_utc"],
                        f"Overlapping checks need a separate first-feedback time model: {key}")
            counted = first is None
            if counted:
                total += check["check_s"]
                prior += check["excluded_trial_s"]
                if check["verdict"] == "refuted":
                    first = check
            components.append(dict(check, sequence=index + 1, counted_to_first=int(counted)))
        require(first is not None, f"All depth has no measured refutation: {key}")
        measured(pair["direct_result"], pair["direct_check_s"], "completed", "refuted")
        row = dict(design=pair["design"], source_entry=pair["source_entry"],
                   consflow_first_refute_s=total, top_first_refute_s=pair["direct_check_s"],
                   consflow_first_instance=first["instance"], consflow_first_result=first["result"],
                   consflow_checks_to_first=checks.index(first) + 1,
                   consflow_evaluated_placements=len(checks),
                   consflow_excluded_trial_s=prior,
                   consflow_reused_supplements=sum(c["reused_supplement"] for c in checks[:checks.index(first) + 1]),
                   consflow_basis="recorded all-depth below-top checks, stopping at first counterexample",
                   top_result=pair["direct_result"], top_budget_s=pair["direct_budget_s"],
                   top_execution_commit=pair["direct_execution_commit"],
                   top_execution_modes=pair["direct_execution_modes"])
        rows.append(row)
    for design in DESIGNS:
        group = [r for r in rows if r["design"] == design]
        if not group:
            continue
        summary = dict(design=design, common_refuted_properties=len(group))
        for side in ("consflow", "top"):
            times = [r[f"{side}_first_refute_s"] for r in group]
            summary[f"{side}_sum_s"] = sum(times)
            summary[f"{side}_median_s"] = statistics.median(times)
        summary.update(consflow_faster=sum(r["consflow_first_refute_s"] < r["top_first_refute_s"] for r in group),
                       top_over_consflow_sum=summary["top_sum_s"] / summary["consflow_sum_s"])
        summaries.append(summary)
    return rows, components, summaries


def depth_pairs(reader):
    rows = reader.rows(RECOUNT, "SELECT * FROM same_budget_depth ORDER BY source_entry")
    included = [r for r in rows if r["included_same_conditions"]]
    for row in included:
        for field in ("execution_commit", "budget_s", "memory_gib"):
            require(row[f"root_{field}"] == row[f"deepest_{field}"],
                    f"Unmatched depth pair: {row['source_entry']}/{field}")
        if row["deepest_raw"] == "proved":
            require(row["deepest_d2_eligible"] == 1, "Unqualified depth proof")
    summary = []
    for commit in sorted({r["root_execution_commit"] for r in included}):
        group = [r for r in included if r["root_execution_commit"] == commit]
        for side in ("root", "deepest"):
            tally = Counter(r[f"{side}_raw"] for r in group)
            summary.append(dict(execution_commit=commit, side=side, total=len(group),
                                **{s: tally[s] for s in RAW_STATES}))
    return rows, summary


def plena_cases(reader, historical, current):
    old = {(r["design"], r["arm"], r["entry"]): r["status"] for r in historical}
    recovered = {r["entry"] for r in current if r["design"] == "PLENA_full"
                 and r["arm"] == "local-replay" and r["status"] == "verified"
                 and old[("PLENA_full", "local", r["entry"])] == "refuted-below"}
    cases = reader.csv(f"{CAMPAIGN}/analysis-20261024/depth-cases.csv")
    require(recovered == {r["source_entry"] for r in cases}, "PLENA depth cases differ from source recount")
    raw = reader.rows(RECOUNT, "SELECT * FROM raw WHERE design='PLENA_full' AND arm='all-depth' AND depth>0")
    cells = []
    for case in cases:
        selected = [r for r in raw if r["entry"] == case["source_entry"]]
        by_instance = {r["instance"]: r for r in selected}
        require(by_instance[case["leaf_instance"]]["verdict"] == "refuted", "PLENA leaf is not refuted")
        require(by_instance[case["middle_instance"]]["verdict"] == "proved", "PLENA middle is not proved")
        for row in sorted(selected, key=lambda r: r["depth"]):
            attempt = json.loads(row["data"])["attempts"][-1]
            cells.append(dict(source_entry=row["entry"], instance=row["instance"], depth=row["depth"],
                              verdict=row["verdict"], elapsed_s=attempt["elapsed_s"],
                              budget_s=attempt["budget_s"], execution_commit=attempt["execution_commit"],
                              result=attempt["result"]["path"],
                              source_status="verified", attributed_premise=case["attributed_premise"]))
    return cases, cells


def ablation(reader, cohort):
    pairs = [r for r in reader.json(f"{CAMPAIGN}/summary/ablation-pairs.json")
             if r["eligibility"] == "ready" and (r["design"], r["source_entry"]) in cohort]
    rows = []
    for design in DESIGNS:
        for name in ("all-first-pairs", "same-version-first-pairs"):
            group = [r for r in pairs if r["design"] == design and
                     (name == "all-first-pairs" or r["full"]["execution_commit"] == r["empty"]["execution_commit"])]
            for r in group:
                require(all(r[side]["which"] == "first" and r[side]["budget_s"] == 60
                            for side in ("full", "empty")), "Changed ablation first-attempt protocol")
            counts = Counter((r["full"]["verdict"], r["empty"]["verdict"]) for r in group)
            rows.extend(dict(design=design, cohort=name, total_pairs=len(group),
                             full_raw=full, empty_raw=empty, count=count)
                        for (full, empty), count in sorted(counts.items()))
    summary = []
    for design in DESIGNS:
        group = [r for r in rows if r["design"] == design and r["cohort"] == "same-version-first-pairs"]
        n = sum(r["count"] for r in group)
        require(group and all(r["total_pairs"] == n for r in group), f"Ablation denominator differs: {design}")
        record = dict(design=design, pairs=n)
        for side, column in (("with", "full_raw"), ("without", "empty_raw")):
            for state in RAW_STATES:
                record[f"{side}_{state}"] = sum(r["count"] for r in group if r[column] == state)
        record["changed"] = sum(r["count"] for r in group if r["full_raw"] != r["empty_raw"])
        summary.append(record)
    return rows, summary


def apply_plena_refresh(reader, data):
    """Update counts from an explicitly published, qualified PLENA snapshot."""
    marker = "plena-refresh-20261028/paper-current.txt"
    if not (reader.root / marker).is_file():
        return
    database = reader.path(marker).read_text().strip()
    refreshed = reader.rows(database, "SELECT * FROM source_results ORDER BY arm,entry")
    cohort = {r["source_entry"] for r in data["paper_cohort"] if r["design"] == "PLENA_full"}
    require(len(refreshed) == 3 * len(cohort), "Incomplete PLENA table snapshot")
    pending = {r["source_entry"] for r in reader.rows(database, """
        SELECT m.source_entry FROM members m JOIN jobs j USING(job_id)
        WHERE m.arm='direct' AND j.status IN ('pending','running')""")}
    require(pending == {r["entry"] for r in refreshed if r["arm"] == "direct" and r["status"] == "not-run"},
            "PLENA pending count differs from the saved queue")
    for arm in ("local-replay", "all-depth", "direct"):
        rows = [r for r in refreshed if r["arm"] == arm]
        require({r["entry"] for r in rows} == cohort, f"PLENA {arm} cohort changed")
        for row in rows:
            checked = reader.saved_json(row["qualification"])
            if arm == "direct" and row["status"] == "not-run":
                continue
            source = next(p["arms"][0]["source"] for p in checked["properties"] if p["entry"] == row["entry"])
            expected = source["status"]
            if row["root_confirmation"]:
                root_check = reader.saved_json(row["root_confirmation"])
                root_source = next(p["arms"][0]["source"] for p in root_check["properties"] if p["entry"] == row["entry"])
                require(expected == "refuted-below" and root_source["status"] == "refuted",
                        f"Missing qualified PLENA root confirmation: {row['entry']}")
                expected = "refuted"
            require(row["status"] == expected,
                    f"PLENA source conclusion differs from its saved check: {row['entry']}")
    scope = [r for r in data["all_depth_scope"] if r["design"] != "PLENA_full"]
    for row in (r for r in refreshed if r["arm"] == "all-depth"):
        checked = reader.saved_json(row["qualification"])
        root, accepted = accepted_below_top(checked)
        source = next(p["arms"][0]["source"] for p in checked["properties"] if p["entry"] == row["entry"])
        landings = source["landings"]
        require(all(l["instance"].startswith(root + ".") for l in landings), "Top check entered refreshed All depth")
        proofs = ["proof:" + l["attempt"] for l in landings if "proof:" + l["attempt"] in accepted]
        require(bool(proofs) == (row["status"] == "verified"), "Refreshed All depth proof support differs")
        scope.append(dict(design="PLENA_full", source_entry=row["entry"],
                          prior_with_top_status=None, status=row["status"],
                          local_proofs=sum(l["verdict"] == "proved" for l in landings),
                          qualified_local_proofs=len(proofs),
                          local_counterexamples=sum(l["verdict"] == "refuted" for l in landings),
                          accepted_proofs=";".join(proofs), supplement_result=None,
                          qualification=row["qualification"]))
    data["all_depth_scope"] = scope
    old = {(r["arm"], r["entry"]): r for r in data["source_rows"] if r["design"] == "PLENA_full"}
    refreshed = [dict(old[(r["arm"], r["entry"])], **r,
                      prior_status=old[(r["arm"], r["entry"])]["status"], snapshot="plena-refresh")
                 for r in refreshed]
    combined = [r for r in data["source_rows"] if r["design"] != "PLENA_full"] + refreshed
    data["source_rows"], data["conclusions"] = conclusions(
        [r for r in combined if r["arm"] != "all-depth"],
        [r for r in combined if r["arm"] == "all-depth"])
    data["plena_refresh"] = reader.rows(database, """
        SELECT (SELECT value FROM metadata WHERE key='snapshot_at') snapshot_at,
          count(*) total_jobs,sum(status='completed') completed_jobs,
          sum(status='running') running_jobs,sum(status='pending') pending_jobs,
          (SELECT count(*) FROM members m JOIN jobs j USING(job_id)
           WHERE m.arm='direct' AND j.status='completed') top_completed
        FROM jobs""")
    data["plena_refresh_checks"] = reader.rows(database, """
        SELECT m.arm,m.source_entry,m.instance,j.status,j.outcome,j.verdict,
          j.elapsed_s,j.peak_rss_kb,j.result_path,j.job_path
        FROM members m JOIN jobs j USING(job_id) ORDER BY m.priority,m.source_entry,m.instance""")
    data["plena_confirmation_gaps"] = reader.rows(database, "SELECT * FROM confirmation_gaps ORDER BY entry")


def load(root):
    reader = Reader(root)
    historical = reader.rows(RECOUNT, "SELECT * FROM source_results ORDER BY design,arm,entry")
    all_current = reader.rows(CURRENT, "SELECT * FROM source_results ORDER BY design,arm,entry")
    all_depth, reused = updated_all_depth(reader, historical, all_current)
    _, historical_counts = conclusions(
        [r for r in historical if r["arm"] in ("local-replay", "direct")],
        [dict(r, snapshot="historical") for r in historical if r["arm"] == "all-depth"])
    coverage, placements, propagation = generation(reader)
    paper_cohort = [r for r in placements if r["side"] == "full" and r["depth"] > 0]
    keys = {(r["design"], r["source_entry"]) for r in paper_cohort}
    current = [r for r in all_current if (r["design"], r["entry"]) in keys]
    reused = [r for r in reused if ("coral-npu", r["source_entry"]) in keys]
    all_depth, scope = all_depth_below_top(reader, all_depth, keys, reused)
    records, counts = conclusions(current, all_depth)
    for row in counts:
        expected = next(r["propagated_below_top"] for r in propagation if r["design"] == row["design"])
        require(row["total"] == expected, f"Source denominator differs: {row}")
    pairs, supplements = comparisons(reader, all_current)
    pairs = [r for r in pairs if (r["design"], r["source_entry"]) in keys]
    supplements = [r for r in supplements if ("coral-npu", r["source_entry"]) in keys]
    all_depth_status = {(r["design"], r["entry"]): r["status"] for r in all_depth}
    for row in pairs:
        require(row["local_depth"] > 0, "Top fallback in paper comparison")
        row["all_depth_source"] = all_depth_status[(row["design"], row["source_entry"])]
    cohort, times = timing_summary(pairs)
    distribution, depth_checks = proof_distribution(reader, cohort, all_depth)
    first_refutations, refutation_checks, refutation_times = first_refutation_distribution(reader, pairs, reused)
    depth, strata = depth_pairs(reader)
    cases, cells = plena_cases(reader, historical, current)
    transitions, ablation_counts = ablation(reader, keys)
    gaps = [r for r in pairs if r["direct_source"] in ("verified", "refuted")
            and r["local_replay_source"] not in ("verified", "refuted")]
    raw_gaps = [r for r in pairs if r["direct_raw"] in ("proved", "refuted")
                and r["local_raw"] not in ("proved", "refuted")]
    data = dict(coverage=coverage, placements=placements, propagation=propagation,
                paper_cohort=paper_cohort, all_depth_scope=scope, source_rows=records, conclusions=counts,
                historical_conclusions=historical_counts, all_depth_reuse=reused,
                pairs=pairs, supplements=supplements, proof_pairs=cohort, timing=times,
                proof_distribution=distribution,
                all_depth_timing_components=depth_checks,
                first_refutation_distribution=first_refutations,
                first_refutation_components=refutation_checks, refutation_timing=refutation_times,
                depth_pairs=depth, depth_strata=strata, plena_cases=cases, plena_cells=cells,
                ablation=transitions, ablation_summary=ablation_counts,
                direct_only_sources=gaps, direct_only_raw=raw_gaps)
    apply_plena_refresh(reader, data)
    from .plena_timing import apply as apply_plena_timing
    apply_plena_timing(reader, data)
    from .resource_limits import apply as apply_resource_limits
    apply_resource_limits(reader, data)
    data["sources"] = sorted(reader.sources)
    return data
