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

import consflow_contract as contract           # noqa: E402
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
    # The frontend and solver must consume the same actual RTL bytes.
    # Keep the original boundary module verbatim in a separate source, so
    # both files enter the public transport invocation's input identity.
    text = ''.join(lines)
    with open(os.path.join(work, "discharge_boundary.sv"), "w") as handle:
        handle.write(text[text.index('\nmodule discharge_unit('):])
    return path


def manifest_for(work, design, arms, targets=None, scope="full"):
    document = {
        "schema": lift.MANIFEST_SCHEMA,
        "run_id": "lift-run-check",
        "inputs": {"sources": [os.path.join(work, "discharge_boundary.sv"), design],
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
        for name in ("t_first_guarantee", "t_first_replay"):
            row = events[name]
            check(row.get("occurred") is not False and
                  row.get("since_input_ready_s") is not None,
                  "%s happened in this arm, on this arm's clock: +%.3fs"
                  % (name, row.get("since_input_ready_s") or 0.0))
        check(events["t_direct"].get("occurred") is False and
              events["t_direct"].get("reason"),
              "t_direct is null WITH a reason, not missing: %s"
              % events["t_direct"].get("reason", "")[:48])
        check(promote["monotonic"] <= events["t_first_guarantee"]["monotonic"],
              "a guarantee is prepared only after the proof it stands on "
              "(%.3f <= %.3f)" % (promote["monotonic"],
                                  events["t_first_guarantee"]["monotonic"]))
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
        per_property = json.load(open(direct_ledger))["events"]
        arrivals = {entry: rows["direct"]["t_direct"]
                    for entry, rows in per_property.items()
                    if "direct" in rows}
        check(arrivals and all(row.get("occurred") is not False
                               for row in arrivals.values()),
              "EVERY requirement has its own direct arrival, not just the "
              "arm: %s" % {k.split(".")[-1]: round(v["since_input_ready_s"], 3)
                           for k, v in arrivals.items()})
        check(all(row.get("attempt") and row.get("instance")
                  for row in arrivals.values()),
              "each naming the attempt and the instance it happened at")
        times = sorted(row["since_input_ready_s"]
                       for row in arrivals.values())
        check(times[0] < times[-1],
              "and they are spread over the arm's clock, %.3fs to %.3fs"
              % (times[0], times[-1]))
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
        # A Job carrying a guarantee is a DIFFERENT Job by identity, so it
        # gets its own item and a resume executes it (review L7). A second
        # PURPOSE on the same Job is not a second item: that would be a way
        # to ask a solver the same question twice (review R3).
        base = next(i for i in resumed.items if i.state in ("done",
                                                            "reconnected"))
        again = resumed.enqueue(base.job_id, base.obligation,
                                "with-guarantee", base.job_path)
        check(again.work_id == base.work_id,
              "a second purpose on the same Job is the same work item: %s"
              % again.work_id)
        check(again.purposes == ["obligation", "with-guarantee"],
              "with the purpose kept as a reference: %s" % again.purposes)
        check(again.state in ("done", "reconnected"),
              "and no second solve is created for it: %s" % again.state)
        guarded = resumed.enqueue("a" * 64, dict(base.obligation,
                                                 guarantee="lift:x"),
                                  "with-guarantee", base.job_path)
        check(guarded.work_id != base.work_id and guarded.state == "pending",
              "while a Job with a different premise set IS its own item, "
              "still pending after the first finished: %s" % guarded.work_id)
        same = resumed.enqueue(base.job_id, base.obligation, "obligation",
                               base.job_path)
        check(same.work_id == base.work_id,
              "and the same Job is never duplicated")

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
                              "feedback events, per property",
                              "source status, per arm",
                              "what each arm prepared and replayed",
                              "work items"},
              "six views: %s" % sorted(tables))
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

        print("== K. one manifest, all three stages, one ledger")
        arm_row_now = arm_row(ledger, "workflow")
        check(arm_row_now["stages"] == {"guarantees": True, "replay": True},
              "the workflow arm ran the guarantee and replay stages: %s"
              % arm_row_now["stages"])
        prepared = arm_row_now["guarantees"]
        ready_ones = [g for g in prepared if g["ready"]]
        check(ready_ones,
              "a guarantee was prepared inside the arm: %s"
              % [(g["source"].split(".")[-1], g["target"].split(".")[-1])
                 for g in ready_ones])
        one = ready_ones[0]
        check(one["used_by"]["labels"] == ["g_%s" % one["source"].split(".")[-1]],
              "and the backend's own artefact says it took it: %s"
              % one["used_by"]["labels"])
        check(one["verdict"] == "proved" and one["variant"]["module"],
              "the guarded obligation was answered %s, from a variant of %s"
              % (one["verdict"], one["variant"]["module"]))
        cost = one["cost"]
        check(cost["mapping_and_context_s"] > 0 and cost["prepare_s"] > 0,
              "the mapping, the context check and the variant preparation "
              "are measured: %.3fs and %.3fs"
              % (cost["mapping_and_context_s"], cost["prepare_s"]))
        check(cost["source_proof_wall_s"] is not None and
              cost["source_proof_wall_s"] >= cost["source_proof_s"],
              "the Q stage has its OWN wall figure, at least its solver "
              "time: %.3fs against %.3fs"
              % (cost["source_proof_wall_s"], cost["source_proof_s"]))
        check(abs(cost["path_total_wall_s"] -
                  (cost["source_proof_wall_s"] +
                   cost["mapping_and_context_s"] + cost["prepare_s"] +
                   cost["attempt_wall_s"])) < 1e-6,
              "and the path total is those four WALL figures, one unit "
              "throughout: %.3fs" % cost["path_total_wall_s"])
        check("wall clock of every stage" in cost["path_total_basis"],
              "with the basis stated on the row: %s"
              % cost["path_total_basis"][:44])
        check(cost["path_total_wall_s"] > cost["source_proof_s"] +
              (cost["attempt_s"] or 0.0),
              "so the path costs more than the two attempts: %.3fs against "
              "%.3fs" % (cost["path_total_wall_s"],
                         cost["source_proof_s"] + (cost["attempt_s"] or 0.0)))
        check(one["paths_tried"][0]["path"] == "binding-b2" and
              one["paths_tried"][0]["built"],
              "the run tried B2 first and it answered: %s"
              % [p["path"] for p in one["paths_tried"]])
        chains = arm_row_now["replay"]["chains"]
        check(chains and chains[0]["stop_reason"] == "root-reached",
              "and the arm's own refutation was replayed to the root: %s"
              % (chains[0]["stop_reason"] if chains else "no chain"))
        check(chains[0]["root_context"]["confirmed"],
              "with the root context checked from the run's own records")

        purposes = {}
        for item in ledger["work_items"]:
            purposes[item["work_id"]] = item["purposes"]
        check(any(p == ["with-guarantee"] for p in purposes.values()),
              "the guarded Job is its own work item")
        check(any(p == ["replay"] for p in purposes.values()),
              "and so is the replayed ancestor Job")
        identities = [(i["arm_id"], i["job_id"]) for i in ledger["work_items"]]
        check(len(identities) == len(set(identities)),
              "no arm answers the same Job twice: %d items, %d identities"
              % (len(identities), len(set(identities))))

        print("== L. the ledger is a checked contract, not a shape by habit")
        check(contract.validate_lift(ledger) == [],
              "the runner's ledger validates as %s: %s"
              % (contract.LIFT_SCHEMA,
                 contract.describe(contract.validate_lift(ledger), 3)))
        check(contract.validate_lift(json.load(open(direct_ledger))) == [],
              "and so does the direct arm's")
        arm_log = os.path.join(work, "workflow", "log")
        static = lift.StaticMap(
            lift.load(os.path.join(arm_log, "graph.json")),
            lift.load(os.path.join(arm_log, "discharge.json")))
        folded = lift.build(ledger["run"], ledger["arms"], static,
                            lift.read_proof_nodes("workflow",
                                                  [os.path.join(work,
                                                                "workflow",
                                                                "root")]),
                            events=ledger["events"])
        check(contract.validate_lift(folded) == [],
              "a folded ledger validates against the same contract")
        for what, edit in (
                ("a work item naming an arm nobody declared",
                 lambda d: d["work_items"][0].update({"arm_id": "ghost"})),
                ("two work items for one arm and one Job",
                 lambda d: d["work_items"].append(
                     dict(d["work_items"][0], work_id="work:dup"))),
                ("a source status outside the six",
                 lambda d: d["properties"][0]["arms"][0]["source"]
                 .update({"status": "probably-fine"})),
                ("an event name the contract does not know",
                 lambda d: d["arms"][0]["events"].update({"t_vibes": {}}))):
            spoiled = copy.deepcopy(ledger)
            edit(spoiled)
            broken = contract.validate_lift(spoiled)
            check(broken, "%s is refused: %s"
                  % (what, contract.describe(broken, 1)))

        print("== M. per-property arrivals, and the merge that made them")
        rows = {p["entry"]: p["arms"][0] for p in ledger["properties"]}
        lifted = rows["discharge_unit.p_gnt_needs_req"]
        check(lifted["events"]["t_first_proof_lift"] and
              lifted["events"]["t_first_proof_lift"]["since_input_ready_s"]
              is not None,
              "the promoted property has its own arrival: +%.3fs"
              % lifted["events"]["t_first_proof_lift"]["since_input_ready_s"])
        guarded_entry = rows[one["target"]]
        check(guarded_entry["events"]["t_first_guarantee"],
              "the property a guarantee was prepared FOR records when: +%.3fs"
              % guarded_entry["events"]["t_first_guarantee"]
              ["since_input_ready_s"])
        replayed = rows[chains[0]["entry"]]
        check(replayed["events"]["t_first_replay"],
              "and the replayed property records its own replay arrival")
        for row in ledger["attempts"]:
            check(row["work_id"] and row["epoch"] is not None and
                  row["elapsed_s"] is not None and row["wall_s"] is not None,
                  "the final fold KEPT the run fields of %s: work=%s epoch=%s "
                  "elapsed=%s wall=%s"
                  % (row["attempt_id"][:22], row["work_id"], row["epoch"],
                     row["elapsed_s"], row["wall_s"]))
            check(row["method"] is not None or row["verdict"] != "proved",
                  "and the fold's own fields are there too: method=%s"
                  % row["method"])
        check(replayed["source"]["from_landings"] and
              replayed["source"]["replay_claims"],
              "its source row keeps BOTH what the landings said and what the "
              "chain claims: %s + %s"
              % (replayed["source"]["from_landings"],
                 [c["status"] for c in replayed["source"]["replay_claims"]]))
        quiet = rows["discharge_unit.p_done_needs_gnt"]
        check(quiet["events"]["t_first_replay"] is None or
              quiet["events"]["t_first_replay"].get("occurred") is False,
              "a property with no replay says so per property too")

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
