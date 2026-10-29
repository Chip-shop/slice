"""Re-account saved measurements; changing a limit never launches a solver.

Historical max-process RSS is kept as that metric, not renamed tree memory.
A measured enclosing-pool peak can additionally establish a tree upper bound.
"""
import math
import sqlite3
from collections import Counter, defaultdict
from datetime import datetime

WALL_S = 3600
MEMORY_BYTES = 120_000_000_000


def classify(outcome, verdict, elapsed, measured_bytes, original_wall):
    if outcome != "completed":
        return "backend-failure"
    if elapsed is None or not math.isfinite(elapsed) or measured_bytes is None:
        return "missing-measurement"
    if measured_bytes > MEMORY_BYTES:
        return "over-memory"
    if verdict in ("proved", "refuted"):
        return "reuse" if elapsed <= WALL_S else "over-time"
    if original_wall is not None and original_wall < WALL_S:
        return "unresolved-short-budget"
    return "unresolved"


def apply(reader, data):
    from .dataset import RECOUNT
    uses = {}
    qualifications = {}

    def use(design, arm, entry, path, role):
        if path:
            uses[design, arm, entry, path] = dict(
                design=design, arm=arm, source_entry=entry, result=path, role=role)

    # Source reports contain the adopted checks, including intermediate proofs
    # and confirmation. They do not require opening discarded solver scratch.
    for row in data["source_rows"]:
        path = row.get("qualification")
        if not path:
            continue
        if path not in qualifications:
            checked = reader.saved_json(path)
            qualifications[path] = {p["entry"]: p for p in checked["properties"]}
        prop = qualifications[path][row["entry"]]
        for arm in prop["arms"]:
            for landing in arm["source"].get("landings", []):
                use(row["design"], row["arm"], row["entry"],
                    landing.get("result_ref"), "adopted-source-evidence")

    # Also retain the exact inputs of timing plots, including adopted refreshes.
    for row in data["pairs"]:
        for side, arm in (("local", "local-replay"), ("direct", "direct")):
            use(row["design"], arm, row["source_entry"], row.get(side + "_result"), "placement")
    for row in data["all_depth_timing_components"] + data["first_refutation_components"]:
        use(row["design"], "all-depth", row["source_entry"], row["result"], "placement")
    for row in data.get("plena_refresh_checks", []):
        arm = "local-replay" if row["arm"] == "local" else row["arm"]
        use("PLENA_full", arm, row["source_entry"], row.get("result_path"), "placement")

    # The displayed assumption ablation is explicitly the historical first
    # attempt; do not substitute a later attempt just because it is longer.
    import json
    cohort = {(r["design"], r["source_entry"]) for r in data["paper_cohort"]}
    for row in reader.rows(RECOUNT, "SELECT design,data FROM raw WHERE arm='ablation'"):
        raw = json.loads(row["data"])
        if (row["design"], raw["source_entry"]) not in cohort:
            continue
        first = next((a for a in raw["attempts"] if a["which"] == "first"), None)
        if first:
            use(row["design"], "ablation-first", raw["source_entry"],
                first["result"]["path"], "historical-first-attempt")

    pool_bounds = []
    job_peaks = {}
    for directory in ("plena-refresh-20261028", "plena-upstream-verify-20261028"):
        database = reader.root / directory / "results.sqlite"
        if database.is_file():
            with sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True) as db:
                for started, finished, peak, status in db.execute("SELECT * FROM pool"):
                    if finished and peak:
                        pool_bounds.append((directory, started, finished, peak))
                tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
                if "job_resources" in tables:
                    job_peaks.update(db.execute("SELECT a.result_path,r.peak_tree_bytes FROM attempts a "
                                                "JOIN job_resources r USING(case_id,attempt) WHERE a.result_path IS NOT NULL"))

    measurements = {}
    for item in uses.values():
        path = item["result"]
        if path in measurements:
            continue
        result = reader.saved_json(path)
        timing, resources = result["timing"], result.get("resources", {})
        peak = resources.get("peak_memory", {})
        value = peak.get("value_kb")
        measured = value * 1024 if value is not None else None
        tree_peak = job_peaks.get(path)
        tree_upper = tree_peak
        basis = ""
        for directory, began, ended, total in pool_bounds:
            if f"/experiment/{directory}/" not in path:
                continue
            # A pool peak bounds every job that ran completely within that epoch.
            parse = lambda t: datetime.fromisoformat(t.replace("Z", "+00:00"))
            if parse(began) <= parse(timing["started_utc"]) and parse(timing["finished_utc"]) <= parse(ended):
                if tree_peak is None:
                    tree_upper = total
                    basis = directory + "/results.sqlite:pool"
                else:
                    basis = directory + "/results.sqlite:job_resources"
                break
        limits = result.get("limits", {})
        assessed_memory = tree_peak if tree_peak is not None else measured
        if assessed_memory is None and tree_upper is not None and tree_upper <= MEMORY_BYTES:
            assessed_memory = tree_upper
        classification = classify(result["outcome"], result.get("verdict"),
                                  timing.get("elapsed_s"), assessed_memory, timing.get("budget_s"))
        target = result.get("target") or {}
        measurements[path] = dict(
            result=path, design=item["design"], source_entry=target.get("source_entry", item["source_entry"]),
            instance=target.get("instance"), outcome=result["outcome"], verdict=result.get("verdict"),
            elapsed_s=timing.get("elapsed_s"), original_wall_s=timing.get("budget_s"),
            original_memory_bytes=limits.get("memory_bytes", {}).get("requested"),
            measured_memory_bytes=measured, memory_measure=peak.get("measure"),
            peak_tree_bytes=tree_peak, tree_upper_bytes=tree_upper, tree_upper_source=basis,
            memory_evidence="job-cgroup-peak" if tree_peak is not None else
                            "tree-upper-bound" if tree_upper is not None and tree_upper <= MEMORY_BYTES
                            else "recorded-" + str(peak.get("measure", "not-measured")),
            resource_class=classification,
            cpu_evidence="historical allocation/concurrency retained; not remeasured")

    source_status = {(r["design"], r["arm"], r["entry"]): r["status"] for r in data["source_rows"]}
    remaining = defaultdict(bool)
    for u in uses.values():
        if source_status.get((u["design"], u["arm"], u["source_entry"])) in ("unknown", "not-run"):
            remaining[u["result"]] = True
    for path, row in measurements.items():
        row["used_by_unresolved_source"] = int(remaining[path])
    rows = list(measurements.values())
    summaries = []
    for design, arm in sorted({(u["design"], u["arm"]) for u in uses.values()}):
        selected = {u["result"] for u in uses.values() if (u["design"], u["arm"]) == (design, arm)}
        count = Counter(measurements[p]["resource_class"] for p in selected)
        summaries.append(dict(design=design, arm=arm, checks=len(selected),
                              reused=count["reuse"], unresolved=count["unresolved"],
                              unresolved_short_budget=count["unresolved-short-budget"],
                              over_time=count["over-time"], over_memory=count["over-memory"],
                              missing_measurement=count["missing-measurement"],
                              backend_failure=count["backend-failure"]))
    data["resource_measurements"] = sorted(rows, key=lambda r: (r["design"], r["result"]))
    data["resource_uses"] = sorted(uses.values(), key=lambda r: (r["design"], r["arm"], r["source_entry"], r["result"]))
    data["resource_summary"] = summaries
    data["resource_followup"] = [r for r in rows if r["used_by_unresolved_source"] and r["resource_class"] in
                                 ("over-time", "over-memory", "missing-measurement", "unresolved-short-budget", "backend-failure")]
    # A changed source proof must be folded again after removing its excluded
    # evidence. Never silently publish the old source count as a new result.
    excluded_decisions = [r for r in rows if r["verdict"] in ("proved", "refuted")
                          and r["resource_class"] != "reuse"]
    if excluded_decisions:
        raise ValueError(f"{len(excluded_decisions)} decided checks exceed or lack recorded costs; "
                         "source conclusions require a resource-filtered fold before publication")


def write_database(data, destination):
    """A compact, separate account; original campaign databases stay read-only."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_suffix(".tmp.sqlite")
    temporary.unlink(missing_ok=True)
    with sqlite3.connect(temporary) as db:
        db.execute("CREATE TABLE policy(wall_s INTEGER,memory_bytes INTEGER,physical_cores INTEGER,mode TEXT)")
        db.execute("INSERT INTO policy VALUES (?,?,?,?)", (WALL_S, MEMORY_BYTES, 16, "reuse-retained-measurements"))
        for table, key in (("measurements", "resource_measurements"), ("uses", "resource_uses"),
                           ("summary", "resource_summary"), ("followup", "resource_followup")):
            rows = data[key]
            fields = list(dict.fromkeys(k for r in rows for k in r))
            if not fields:
                db.execute(f'CREATE TABLE "{table}" (result TEXT)')
                continue
            numeric = {f for f in fields if any(isinstance(r.get(f), (float, int)) for r in rows)}
            columns = ",".join(f'"{f}" ' + ("NUMERIC" if f in numeric else "TEXT") for f in fields)
            db.execute(f'CREATE TABLE "{table}" ({columns})')
            db.executemany(f'INSERT INTO "{table}" VALUES ({",".join("?" for _ in fields)})',
                           [[r.get(f) for f in fields] for r in rows])
    temporary.replace(destination)
