#!/usr/bin/env python3
"""Isolated arms, feedback events and resume -- SPEC-lift A4, A5.

Real runs of `test/tools/discharge_unit.sv' through the real transport, the
real generator and the real adapter. What is checked is the RUNNER: that an
arm's evidence and clock are its own, that a settled source stops only the
work that served it, that the six feedback events carry their references,
and that a resume can tell `the Result landed and nobody folded it in' from
`this work item never ran'.

    python3 test/tools/lift_run_check.py
"""

import copy
import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, HERE)

import consflow_lift as lift                  # noqa: E402
from adapter_common import Report, VEVAL      # noqa: E402

report = Report()
check = report.check

DESIGN_LINES = (127, 177)


def extract_design(work):
    with open(os.path.join(ROOT, "test/tools/discharge_unit.sv")) as handle:
        lines = handle.read().splitlines(True)
    path = os.path.join(work, "discharge_design.v")
    with open(path, "w") as handle:
        handle.write("// EXTRACTED, NOT AUTHORED: lines %d-%d of "
                     "test/tools/discharge_unit.sv, the design modules only.\n"
                     % DESIGN_LINES)
        handle.writelines(lines[DESIGN_LINES[0] - 1:DESIGN_LINES[1]])
    return path


def manifest_for(work, design, arms, targets=None, scope="full"):
    document = {
        "schema": lift.MANIFEST_SCHEMA,
        "run_id": "lift-run-check",
        "inputs": {"sources": ["test/tools/discharge_unit.sv"],
                   "design": [design], "top": "discharge_unit", "prove": True},
        "targets": targets,
        "arms": [{"arm_id": a, "role": r, "measurement_scope": scope}
                 for a, r in arms],
        "engine": {"name": "sby", "method": "smtbmc", "solver": "boolector",
                   "timeout_s": None,
                   "ladder": [["prove_d5", "prove", 5, None]]},
    }
    path = os.path.join(work, "manifest.json")
    with open(path, "w") as handle:
        json.dump(document, handle, indent=1)
    document["path"] = path
    return path, document


def arm_row(ledger, arm_id):
    return next(a for a in ledger["arms"] if a["arm_id"] == arm_id)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        design = extract_design(work)
        path, document = manifest_for(
            work, design, [("workflow", "workflow"), ("direct", "direct")])
        ledger_path = os.path.join(work, "lift.json")

        print("== A. one arm, run serially, with its own clock")
        runner = lift.run_arm(document, document["arms"][0], ledger_path,
                              os.path.join(work, "workflow"))
        ledger = json.load(open(ledger_path))
        arm = arm_row(ledger, "workflow")
        check(arm["input_ready"]["measurement_scope"] == "full" and
              arm["input_ready"]["transport_s"] > 0,
              "an arm that ran transport itself measured it: %.3fs"
              % arm["input_ready"]["transport_s"])
        check(arm["totals"]["active_s"] > arm["input_ready"]["transport_s"],
              "and its active time covers more than the solving: %.3fs"
              % arm["totals"]["active_s"])
        check(arm["totals"]["timing_quality"] == "continuous",
              "one epoch, so the timing is continuous")
        check(ledger["run"]["design_under_study"] == "discharge_unit.u_dut",
              "the root instance was read from the run, not hardcoded")

        print("== B. the queue order is the recorded one, fallbacks named")
        queue = arm["policy"]["queue"]
        depths = [row["instance"].count(".") for row in queue]
        check(depths == sorted(depths, reverse=True),
              "deepest first: %s" % depths)
        check(all(isinstance(row["fallbacks"], list) for row in queue),
              "and every row says which keys it had to fall back on")

        print("== C. a settled source stops the work that served it")
        states = {item["work_id"]: item for item in ledger["work_items"]}
        check(all(item["state"] in ("done", "skipped", "reconnected")
                  for item in states.values()),
              "every work item reached a terminal state: %s"
              % sorted({i["state"] for i in states.values()}))
        verified = [p for p in ledger["properties"]
                    if p["arms"][0]["source"]["status"] == "verified"]
        check(verified, "%d source(s) verified in this arm" % len(verified))

        print("== D. the six events, with their references and honest nulls")
        events = arm["events"]
        check(sorted(events) == sorted(lift.EVENTS),
              "all six are present: %s" % sorted(events))
        local = events["t_first_local"]
        check(local and local.get("attempt") and local.get("work"),
              "t_first_local names the work and the attempt it happened in")
        promote = events["t_first_proof_lift"]
        check(promote and promote.get("entry"),
              "t_first_proof_lift names the entry it published: %s"
              % (promote or {}).get("entry"))
        check(local["monotonic"] <= promote["monotonic"],
              "and a local answer came before the source it promoted "
              "(%.3f <= %.3f)" % (local["monotonic"], promote["monotonic"]))
        for name in ("t_first_guarantee", "t_first_replay", "t_direct"):
            row = events[name]
            check(row.get("occurred") is False and row.get("reason"),
                  "%s is null WITH a reason, not missing: %s"
                  % (name, (row or {}).get("reason", "")[:48]))
        check(all(e.get("epoch") is not None
                  for e in events.values() if e.get("occurred") is not False),
              "every event that happened records its epoch")

        print("== E. the direct arm is independent, in evidence and in clock")
        direct_ledger = os.path.join(work, "direct.json")
        direct = lift.run_arm(document, document["arms"][1], direct_ledger,
                              os.path.join(work, "direct"))
        other = json.load(open(direct_ledger))
        drow = arm_row(other, "direct")
        check(drow["input_ready"]["transport_s"] > 0,
              "the direct arm ran its own transport: %.3fs"
              % drow["input_ready"]["transport_s"])
        check(drow["events"]["t_direct"] and
              drow["events"]["t_direct"].get("occurred") is not False,
              "and it records t_direct on its own clock")
        check(drow["input_ready"]["ready_utc"] != arm["input_ready"]["ready_utc"]
              or drow["totals"]["active_s"] != arm["totals"]["active_s"],
              "its clock is not the workflow arm's")
        arms_in_workflow = {a["arm_id"] for a in ledger["arms"]}
        check(arms_in_workflow == {"workflow"},
              "and the workflow ledger carries no evidence of it: %s"
              % sorted(arms_in_workflow))
        wids = {i["work_id"] for i in ledger["work_items"]}
        dids = {i["work_id"] for i in other["work_items"]}
        check(not (wids & dids),
              "the two arms share no work item: %d and %d, no overlap"
              % (len(wids), len(dids)))

        print("== E2. the direct arm checks the design under study itself")
        root = other["run"]["design_under_study"]
        places = {i["obligation"]["instance"] for i in other["work_items"]}
        check(places == {root},
              "every direct target IS the design under study: %s"
              % sorted(places))
        check(drow["policy"]["root_jobs"] == "keep",
              "because this arm asks the generator to keep the root Jobs: %s"
              % drow["policy"]["root_jobs"])
        check("design under study only" in drow["policy"]["selection"],
              "and it selects nothing else: %s" % drow["policy"]["selection"])
        deeper = {i["obligation"]["instance"] for i in ledger["work_items"]}
        check(deeper - {root},
              "while the workflow arm does the local queue: %s"
              % sorted(deeper))
        check(arm["policy"]["root_jobs"] == "drop-when-below",
              "under the historic rule, which is untouched: %s"
              % arm["policy"]["root_jobs"])
        kinds = {s.get("kind") for s in arm["policy"]["skipped"]}
        check("skipped-by-policy" in kinds,
              "and what that rule left out is recorded by KIND, apart from "
              "a landing that was never complete: %s" % sorted(kinds))
        skipped_here = {s["instance"] for s in arm["policy"]["skipped"]
                        if s.get("kind") == "skipped-by-policy"}
        check(skipped_here == {root},
              "every policy skip is at the design under study: %s"
              % sorted(skipped_here))
        check(not [s for s in drow["policy"]["skipped"]
                   if s.get("kind") == "skipped-by-policy"],
              "and the direct arm has no policy skips at all")

        print("== F. a Result on disk that the ledger never folded in")
        # The recovery window: the attempt wrote its Result and the run died
        # before the work item was updated. Built by editing a COPY of the
        # real ledger, labelled here as what it is.
        spoiled_path = os.path.join(work, "spoiled.json")
        spoiled = copy.deepcopy(ledger)
        victim = next(i for i in spoiled["work_items"]
                      if i["state"] == "done" and i["attempts"])
        lost = victim["attempts"][0]
        victim["state"] = "running"
        victim["attempts"] = []
        spoiled["attempts"] = [a for a in spoiled["attempts"]
                               if a["attempt_id"] != lost]
        with open(spoiled_path, "w") as handle:
            json.dump(spoiled, handle, indent=1)
        resumed = lift.Runner(document, document["arms"][0],
                              os.path.join(work, "workflow", "root"),
                              spoiled_path)
        item = next(i for i in resumed.items if i.work_id == victim["work_id"])
        landed = resumed.landed_result(item)
        check(landed is not None,
              "resume finds the Result that was already on disk")
        check(landed[0] == lost,
              "and it is the one the ledger lost: %s" % landed[0])
        result = resumed.run_item(item)
        check(result is not None and item.state == "reconnected",
              "it is reconnected, with no solver asked twice: state=%s"
              % item.state)
        check(item.attempts == [lost],
              "with no second attempt: %s" % item.attempts)

        print("== G. a finished obligation does not swallow a second Job")
        # The same obligation with a different purpose is a different work
        # item. This is what keeps U3's guarantee-carrying Job from being
        # skipped because the original one finished (review L7).
        base = next(i for i in resumed.items if i.state in ("done",
                                                            "reconnected"))
        again = resumed.enqueue(base.job_id, base.obligation,
                                "with-guarantee", base.job_path)
        check(again.work_id != base.work_id,
              "a second purpose at the same obligation is its own work item: "
              "%s" % again.work_id)
        check(again.state == "pending",
              "and it is still pending even though the first one finished")
        same = resumed.enqueue(base.job_id, base.obligation, "obligation",
                               base.job_path)
        check(same.work_id == base.work_id,
              "while the same purpose at the same Job is not duplicated")

        print("== H. an execution nobody can account for is not restarted")
        stranded = resumed.enqueue("f" * 64, base.obligation, "obligation",
                                   base.job_path)
        stranded.state = "running"
        outcome = resumed.run_item(stranded)
        check(outcome is None and stranded.state == "interrupted",
              "a work item left `running' with no Result becomes interrupted, "
              "not a second solver: state=%s" % stranded.state)
        check(stranded.note and "ownership" in stranded.note,
              "and it says why: %s" % (stranded.note or "")[:60])

        print("== I. epochs accumulate, and the gap between them is not zero")
        epochs = lift.Epochs(arm["epochs"])
        check(len(epochs.rows) == 1 and epochs.rows[0]["active_s"] > 0,
              "one epoch with a measured active time")
        second = lift.Epochs(copy.deepcopy(arm["epochs"]))
        second.open("resumed")
        second.close()
        check(len(second.rows) == 2,
              "a resume opens a second epoch, and the clock keeps running")
        check(second.rows[1]["gap_quality"] == "timing-incomplete",
              "the interval between them is marked timing-incomplete: %s"
              % second.rows[1]["gap_quality"])
        check(second.active_total() > epochs.active_total(),
              "active time accumulates across epochs (%s > %s)"
              % (second.active_total(), epochs.active_total()))
        check("resumed" in second.quality(),
              "and the arm's timing quality says it was resumed: %s"
              % second.quality())

        print("== J. the tables read the ledger and add nothing")
        tables = lift.render_tables(ledger)
        check(set(tables) >= {"arms, and what their clocks cover",
                              "feedback events, per arm",
                              "source status, per arm", "work items"},
              "four views: %s" % sorted(tables))
        text = "\n".join(sum(tables.values(), []))
        check("null --" in text,
              "an event that did not happen shows as null with its reason")
        ready = lift.render_tables({
            "arms": [{"arm_id": "a", "role": "workflow",
                      "input_ready": {"measurement_scope": "ready-products",
                                      "transport_s": None,
                                      "transport_reason": "handed products"},
                      "totals": {}, "events": {}}],
            "properties": [], "work_items": []})
        joined = "\n".join(sum(ready.values(), []))
        check("ready-products" in joined and "null (handed products)" in joined,
              "and an arm handed existing products says so, leaving the "
              "transport cost null with its reason")

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
