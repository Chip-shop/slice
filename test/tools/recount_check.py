#!/usr/bin/env python3
"""Audit a recount of retained experiment records; no hardware is generated/run."""
import json
import math
import sqlite3
import sys
from pathlib import Path

out = Path(sys.argv[1]).resolve()
config = json.loads((out / "inputs.json").read_text())
raw = json.loads((Path(config["run"]) / "summary/raw-results.json").read_text())
selected = config["design"]
raw = [r for r in raw if not selected or r["design"] == selected]
db = sqlite3.connect(f"file:{out / 'results.sqlite'}?mode=ro", uri=True)
db.row_factory = sqlite3.Row
checks = 0


def check(condition, message):
    global checks
    assert condition, message
    checks += 1


cohort = {(r["design"], r["source_entry"]) for r in raw if r["arm"] == "local"}
check({tuple(r) for r in db.execute("SELECT design,entry FROM sources")} == cohort,
      "original-source inventory")
check(db.execute("SELECT count(*) FROM source_results").fetchone()[0] == len(cohort) * 4,
      "each original source has all four conclusion rows")
check(db.execute("SELECT count(*) FROM raw").fetchone()[0] == len(raw), "raw work-item inventory")
by_key = {(r["design"], r["arm"], r["source_entry"]): r for r in raw if r["arm"] in ("local", "direct")}
paired = set()
for row in db.execute("SELECT * FROM local_direct"):
    paired.add((row["design"], row["source_entry"]))
    for arm in ("local", "direct"):
        saved = by_key[row["design"], arm, row["source_entry"]]
        last = saved["attempts"][-1]
        actual = json.loads(Path(last["result"]["path"]).read_text())
        check(row[f"{arm}_raw"] == saved["verdict"], "raw verdict unchanged")
        check(actual["verdict"] == saved["verdict"] and actual["outcome"] == saved["outcome"],
              "summary agrees with saved backend Result")
        check(row[f"{arm}_result"] == last["result"]["path"], "same adopted Result")
        check(row[f"{arm}_check_s"] == last["elapsed_s"], "same adopted runtime")
        check(row[f"{arm}_check_s"] == actual["timing"]["elapsed_s"], "runtime comes from actual Result")
        check(row[f"{arm}_budget_s"] == last["budget_s"], "same budget")
        check(row[f"{arm}_execution_commit"] == last["execution_commit"], "runtime stratum retained")
    local = by_key[row["design"], "local", row["source_entry"]]
    check(math.isclose(row["local_prior_trial_s"], sum(a["elapsed_s"] for a in local["attempts"][:-1])),
          "prior trials stay separate")
expected = {(r["design"], r["source_entry"]) for r in raw if r["arm"] == "direct" and r["command_status"] == "success"}
check(paired == expected, "pairing includes every completed source, including root fallbacks")
for row in db.execute("SELECT * FROM source_conclusions"):
    fields = ("verified", "refuted", "refuted_below", "unknown", "not_run", "missing", "conflict")
    check(sum(row[f] for f in fields) == row["original_sources"], "status buckets partition original sources")
    if row["arm"] == "direct" and row["design"] == "PLENA_full":
        check(row["not_run"] == row["original_sources"], "unrun PLENA is not an unknown verdict")
check(config["new_solver_jobs"] == 0, "read-only experiment processing")
check(db.execute("SELECT count(*) FROM source_results WHERE status='missing'").fetchone()[0] == 0,
      "every original property accounted for")
if not selected or selected == "coral-npu":
    check(db.execute("SELECT count(*) FROM same_budget_depth").fetchone()[0] == 259,
          "all below-root Coral source pairs retained")
    check(db.execute("SELECT count(*) FROM same_budget_depth WHERE included_same_conditions").fetchone()[0] == 258,
          "same-budget/version subset unchanged")
    check(db.execute("SELECT count(*) FROM same_budget_depth WHERE included_same_conditions AND deepest_raw='proved' AND deepest_d2_eligible").fetchone()[0] == 216,
          "216 retained deepest proofs remain eligible")
print(f"{checks} retained-data recount checks passed")
