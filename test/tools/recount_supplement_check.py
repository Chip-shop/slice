#!/usr/bin/env python3
"""Check the Coral supplement summary against retained Jobs and Results."""
import csv
import json
import sqlite3
import sys
from collections import Counter
from pathlib import Path

out = Path(sys.argv[1]).resolve()
config = json.loads((out / "inputs.json").read_text())
db = sqlite3.connect(f"file:{out / 'results.sqlite'}?mode=ro", uri=True)
db.row_factory = sqlite3.Row
base = sqlite3.connect(f"file:{config['base']}?mode=ro", uri=True)
checks = 0


def check(condition, message):
    global checks
    assert condition, message
    checks += 1


def load(path):
    return json.loads(Path(path).read_text())


def without_budget(job):
    job = json.loads(json.dumps(job))
    del job["job_id"]
    del job["engine"]["timeout_s"]
    del job["engine"]["memory_gb"]
    return job


cases = list(db.execute("SELECT * FROM supplement_results"))
check(len(cases) == 8, "all eight completed cases included")
check(Counter(r["action"] for r in cases) == {"run-local": 3, "reuse-identical-direct": 5},
      "three actual local runs and five identical-root reuses")
lift = load(config["qualification"])
properties = {p["entry"]: p["arms"][0]["source"] for p in lift["properties"]}
for row in cases:
    local, root, prior = (load(row[key]) for key in
                          ("local_result", "root_confirmation", "prior_local_result"))
    check(local["outcome"] == root["outcome"] == "completed" and
          local["verdict"] == root["verdict"] == "refuted", "actual backend answers")
    check(prior["verdict"] == "unknown", "extension follows an inconclusive attempt")
    for result, field in ((local, "extended_local_elapsed_s"),
                          (root, "root_confirmation_elapsed_s"),
                          (prior, "prior_local_elapsed_s")):
        check(row[field] == result["timing"]["elapsed_s"], "saved elapsed time unchanged")
    job = load(Path(row["local_result"]).with_name("request.json"))
    prior_job = load(Path(row["prior_local_result"]).with_name("request.json"))
    check(without_budget(job) == without_budget(prior_job), "only resource settings changed")
    check(job["engine"]["timeout_s"] == 3600 and job["engine"]["memory_gb"] == 192,
          "actual finite supplement budget retained")
    check(bool(row["new_local_run"]) == (row["local_result"] != row["root_confirmation"]),
          "root reuse is not a new independent execution")
    source = properties[row["entry"]]
    check(source["status"] == "refuted", "native source conclusion")
    root_landings = [l for l in source["landings"] if l["result_ref"] == row["root_confirmation"]]
    check(len(root_landings) == 1 and root_landings[0]["root_context"]["confirmed"],
          "actual root confirmation accepted by the native checker")
    if not row["new_local_run"]:
        check(job == load(Path(row["root_confirmation"]).with_name("request.json")),
              "reused root Job exactly identical")

old = {(d, a, e): s for d, a, e, s in base.execute(
    "SELECT design,arm,entry,status FROM source_results WHERE arm IN ('local-replay','direct')")}
new = {(r["design"], r["arm"], r["entry"]): r["status"] for r in db.execute("SELECT * FROM source_results")}
check(old.keys() == new.keys(), "same complete original-source inventory")
changed = {key for key in old if old[key] != new[key]}
expected = {(config["design"], "local-replay", r["entry"]) for r in cases}
check(changed == expected and all(old[k] == "unknown" and new[k] == "refuted" for k in changed),
      "exactly the eight selected source conclusions changed")
for arm, expected_counts in (("local-replay", {"verified": 224, "refuted": 30, "refuted-below": 2, "unknown": 21}),
                             ("direct", {"verified": 224, "refuted": 30, "unknown": 23})):
    counts = Counter(s for (d, a, _), s in new.items() if d == config["design"] and a == arm)
    check(counts == expected_counts, "Coral counts from individual source entries")
confirmed = {
    arm: {(e, s) for (d, a, e), s in new.items()
          if d == config["design"] and a == arm and s in ("verified", "refuted")}
    for arm in ("local-replay", "direct")
}
check(confirmed["local-replay"] == confirmed["direct"], "same confirmed properties, not merely equal totals")
check(config["new_solver_jobs"] == 0, "recount launches no solver")
for table in ("source_results", "source_conclusions", "supplement_results", "changes"):
    records = db.execute(f"SELECT * FROM {table}")
    columns = [c[0] for c in records.description]
    expected_rows = [columns] + [["" if v is None else str(v) for v in r] for r in records]
    with (out / f"{table.replace('_', '-')}.csv").open(newline="") as stream:
        check(list(csv.reader(stream)) == expected_rows, "CSV faithfully exports SQLite")
print(f"{checks} retained-supplement checks passed")
