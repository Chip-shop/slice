#!/usr/bin/env python3
"""Independent ancestor replay -- SPEC-lift D4, A3.

Section A is real: `p_gnt_holds' is genuinely refuted at
`discharge_unit.u_dut.u_drv' by sby, the refutation carries a normalized
Trace/2, and the chain is walked over the hierarchy this run recorded.

Sections C onward drive the branch table with CONTROLLED Result documents
built in this file. They are labelled where they are made, they never claim
to be engine output, and no acceptance line is closed with them: what they
check is the classification, the source-state rule and the conflict rule.

    python3 test/tools/lift_replay_check.py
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

import consflow_contract as contract          # noqa: E402
import consflow_lift as lift                  # noqa: E402
from adapter_common import Report, adapt, VEVAL   # noqa: E402

report = Report()
check = report.check
DESIGN_LINES = (127, 177)
SOURCES = ["test/tools/discharge_unit.sv"]


def extract_design(work):
    with open(os.path.join(ROOT, SOURCES[0])) as handle:
        lines = handle.read().splitlines(True)
    path = os.path.join(work, "discharge_design.v")
    with open(path, "w") as handle:
        handle.write("// EXTRACTED, NOT AUTHORED: lines %d-%d of %s.\n"
                     % (DESIGN_LINES[0], DESIGN_LINES[1], SOURCES[0]))
        handle.writelines(lines[DESIGN_LINES[0] - 1:DESIGN_LINES[1]])
    return path


# ---------------------------------------------------------------------------
# CONTROLLED TEST DATA -- everything below this line is written by hand.
# It is not engine output and is never presented as one.
# ---------------------------------------------------------------------------

CONTROLLED_GRAPH = {
    "nodes": [
        {"instance": "w.u_dut", "module": "arr", "depth": 0, "parent": None},
        {"instance": "w.u_dut.u_mid", "module": "mid", "depth": 1,
         "parent": "w.u_dut"},
        {"instance": "w.u_dut.u_mid.u_leaf", "module": "leaf", "depth": 2,
         "parent": "w.u_dut.u_mid"},
    ],
    "records": [
        {"entry": "w.p", "instance": inst, "result": "full",
         "route": [{"kind": "binding"}]}
        for inst in ("w.u_dut", "w.u_dut.u_mid", "w.u_dut.u_mid.u_leaf")
    ],
}
CONTROLLED_DISCHARGE = {"discharge": [], "premise_tiers": []}


def controlled_result(instance, outcome, verdict, method=None,
                      status_token=None, trace=True, attempt=None,
                      job=None, elapsed=0.25):
    """One hand-written Result/2-shaped document. CONTROLLED TEST DATA."""
    return {
        "schema": "consflow-result/2",
        "identity": {"attempt_id": attempt or ("A-" + instance),
                     "job_id": job or ("J-" + instance)},
        "target": {"source_entry": "w.p", "instance": instance,
                   "label": "p", "sentence": "always (a implies b)"},
        "outcome": outcome,
        "verdict": verdict,
        "verdict_reason": None,
        "evidence": {"method_token": method, "status_token": status_token},
        "premises": [],
        "product": {"verified": True},
        "verified_inputs": [],
        "config": {"requested": {"name": "controlled"}},
        "timing": {"elapsed_s": elapsed},
        "trace": {"normalized": "/controlled/trace.json" if trace else None},
    }


def node_of(document):
    return lift.ProofNode("controlled", document,
                          "/controlled/%s.json"
                          % document["identity"]["attempt_id"])


class ScriptedSource(object):
    """An AncestorSource whose answers are fixed. CONTROLLED TEST DATA."""

    def __init__(self, answers):
        self.arm_id = "controlled"
        self.answers = answers
        self.asked = []

    def answer(self, entry, instance):
        self.asked.append(instance)
        return self.answers[instance]


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        out, log = os.path.join(work, "out"), os.path.join(work, "log")
        done = subprocess.run(
            [VEVAL, "transport", os.path.join(ROOT, SOURCES[0]), "--top",
             "discharge_unit", "--prove", "--out", out, "--log", log],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        if done.returncode != 0:
            raise SystemExit("veval exited %d" % done.returncode)
        design = extract_design(work)
        static = lift.StaticMap(lift.load(os.path.join(log, "graph.json")),
                                lift.load(os.path.join(log, "discharge.json")))

        manifest_path = os.path.join(work, "manifest.json")
        contract.atomic_write_json(manifest_path, {
            "schema": "consflow-lift-manifest/1",
            "run_id": "lift-replay-check",
            "inputs": {"sources": SOURCES, "design": [design], "out": out,
                       "log": log, "top": "discharge_unit"},
            "arms": [{"arm_id": "workflow", "role": "workflow",
                      "measurement_scope": "ready-products"}],
            "engine": {"name": "sby", "method": "smtbmc",
                       "solver": "boolector",
                       "ladder": [["prove_d5", "prove", 5, None]]}})

        print("== A. a real refutation, and the chain it can walk")
        jobs_dir = os.path.join(work, "jobs")
        gen = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/consflow_jobs.py"),
             "--out", out, "--log", log, "--design", design,
             "--jobs", jobs_dir, "--engine", "sby",
             "--whole-design", "discharge_unit.u_dut"],
            capture_output=True, text=True, cwd=ROOT)
        if gen.returncode != 0:
            raise SystemExit("generator exited %d:\n%s"
                             % (gen.returncode, gen.stderr[-2000:]))
        index = json.load(open(os.path.join(jobs_dir, "index.json")))
        row = next(r for r in index["jobs"]
                   if r["source_entry"] == "discharge_unit.p_gnt_holds")
        arm_root = os.path.join(work, "arm")
        _, refuted = adapt(os.path.join(jobs_dir, row["file"]), arm_root)
        check(refuted["outcome"] == "completed" and
              refuted["verdict"] == "refuted",
              "sby refutes p_gnt_holds at u_drv for real: %s/%s"
              % (refuted["outcome"], refuted["verdict"]))
        node = lift.ProofNode("workflow", refuted,
                              os.path.join(arm_root, "x"))
        ok, why = lift.audited_refutation(node)
        check(ok, "and it is a replay candidate: %s" % why)
        check(refuted["trace"]["normalized"] and
              os.path.exists(refuted["trace"]["normalized"]),
              "its Trace/2 is on disk and is kept, not rewritten")

        replay_out = os.path.join(work, "replay.json")
        done = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/consflow_lift.py"),
             "replay", "--manifest", manifest_path, "--arm", "workflow",
             "--attempts", arm_root, "--work", os.path.join(work, "rp"),
             "--out", replay_out], capture_output=True, text=True, cwd=ROOT)
        check(done.returncode == 0,
              "the replay command exits clean: %s" % done.stderr[-200:])
        replay = json.load(open(replay_out))
        check(replay["candidates"] == 1,
              "one candidate on this corpus: %d" % replay["candidates"])
        chain = replay["chains"][0]
        check(chain["candidate"]["trace_ref"] ==
              refuted["trace"]["normalized"],
              "the chain names the original Trace/2 by path")
        check(chain["lifted_trace"] is None,
              "and `lifted_trace' is null: no ancestor claims the child's "
              "counterexample values were carried up")
        rung = chain["ladder"][0]
        check(rung["instance"] == "discharge_unit.u_dut" and
              rung["source"] == "no-job" and rung["from_generator"],
              "the one ancestor is the design under study, and the reason "
              "for having no Job is the generator's own words")
        check("whole-design instance" in rung["reason"],
              "verbatim: %s" % rung["reason"][:60])
        check(chain["stop_reason"] == "no-landing-at",
              "so the chain stops at no-landing-at: %s" % chain["stop_reason"])
        check(chain["source_effect"]["source_status"] == "refuted-below",
              "and the source is NOT promoted to refuted: %s"
              % chain["source_effect"]["source_status"])
        check(replay["executed_jobs"] == [] and replay["reused_jobs"] == [],
              "nothing was solved for a chain that had nowhere to go")

        print("== A2. the second corpus with provenance, same walk")
        sout, slog = os.path.join(work, "s-out"), os.path.join(work, "s-log")
        done = subprocess.run(
            [VEVAL, "transport", os.path.join(ROOT, "test/tools/sby_unit.sv"),
             os.path.join(ROOT, "test/tools/sby_unit_design.v"),
             "--top", "sby_unit", "--prove", "--out", sout, "--log", slog],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        check(done.returncode == 0, "sby_unit transports: %s"
              % done.stderr[-120:])
        smanifest = os.path.join(work, "s-manifest.json")
        contract.atomic_write_json(smanifest, {
            "schema": "consflow-lift-manifest/1", "run_id": "replay-check-sby",
            "inputs": {"sources": ["test/tools/sby_unit.sv"],
                       "design": ["test/tools/sby_unit_design.v"],
                       "out": sout, "log": slog, "top": "sby_unit"},
            "arms": [{"arm_id": "workflow", "role": "workflow",
                      "measurement_scope": "ready-products"}],
            "engine": {"name": "sby", "method": "smtbmc",
                       "solver": "boolector",
                       "ladder": [["prove_d5", "prove", 5, None]]}})
        sjobs = os.path.join(work, "s-jobs")
        gen = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/consflow_jobs.py"),
             "--out", sout, "--log", slog,
             "--design", os.path.join(ROOT, "test/tools/sby_unit_design.v"),
             "--jobs", sjobs, "--engine", "sby",
             "--whole-design", "sby_unit.u_dut"],
            capture_output=True, text=True, cwd=ROOT)
        sindex = json.load(open(os.path.join(sjobs, "index.json")))
        srow = next(r for r in sindex["jobs"]
                    if r["source_entry"] == "sby_unit.p_stream_sets")
        sarm = os.path.join(work, "s-arm")
        _, srefuted = adapt(os.path.join(sjobs, srow["file"]), sarm)
        check(srefuted["verdict"] == "refuted",
              "sby refutes p_stream_sets at u_pe: %s" % srefuted["verdict"])
        sreplay = os.path.join(work, "s-replay.json")
        done = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/consflow_lift.py"),
             "replay", "--manifest", smanifest, "--arm", "workflow",
             "--attempts", sarm, "--work", os.path.join(work, "s-rp"),
             "--out", sreplay], capture_output=True, text=True, cwd=ROOT)
        second_run = json.load(open(sreplay))
        check(done.returncode == 0 and second_run["candidates"] == 1,
              "and it enters replay as a candidate")
        schain = second_run["chains"][0]
        check(schain["stop_reason"] == "no-landing-at" and
              schain["stopped_at"] == "sby_unit.u_dut",
              "its only ancestor is the design under study again: %s at %s"
              % (schain["stop_reason"], schain["stopped_at"]))
        check(schain["source_effect"]["source_status"] == "refuted-below",
              "so both provenance-carrying corpora stop the same way, and "
              "neither promotes its source")

        print("== B. what does not become a candidate")
        for other in replay["not_candidates"]:
            check(other["verdict"] != "refuted",
                  "%s @ %s: %s" % (other["entry"].split(".")[-1],
                                   other["instance"].split(".")[-1],
                                   other["reason"]))
        forged = copy.deepcopy(refuted)
        forged["evidence"]["status_token"] = lift.UNAUDITED_TOKEN
        ok, why = lift.audited_refutation(lift.ProofNode("workflow", forged,
                                                         "/x"))
        check(not ok and "premise audit" in why,
              "a document claiming `refuted' beside an unaudited token is "
              "refused: %s" % why)
        traceless = copy.deepcopy(refuted)
        traceless["trace"] = {"normalized": None}
        ok, why = lift.audited_refutation(lift.ProofNode("workflow",
                                                         traceless, "/x"))
        check(not ok and "Trace/2" in why,
              "and a refutation with no Trace/2 is refused: %s" % why)

        print("== C. the branch table (CONTROLLED test data)")
        cstatic = lift.StaticMap(CONTROLLED_GRAPH, CONTROLLED_DISCHARGE)
        check(cstatic.ancestors("w.u_dut.u_mid.u_leaf") ==
              ["w.u_dut.u_mid", "w.u_dut"],
              "the controlled hierarchy has an ancestor BELOW the design "
              "under study: %s" % cstatic.ancestors("w.u_dut.u_mid.u_leaf"))
        leaf = node_of(controlled_result("w.u_dut.u_mid.u_leaf", "completed",
                                         "refuted"))

        branches = [
            ("excluded-at", "verified",
             controlled_result("w.u_dut.u_mid", "completed", "proved",
                               method="k-induction")),
            ("conditional-proof-at", "refuted-below",
             controlled_result("w.u_dut.u_mid", "completed", "proved",
                               method="bmc")),
            ("undecided-at", "refuted-below",
             controlled_result("w.u_dut.u_mid", "completed",
                               "bounded-clean")),
            ("undecided-at", "refuted-below",
             controlled_result("w.u_dut.u_mid", "completed", "unknown")),
            ("not-decided-at", "refuted-below",
             controlled_result("w.u_dut.u_mid", "unsupported", None)),
            ("not-decided-at", "refuted-below",
             controlled_result("w.u_dut.u_mid", "error", None)),
            ("not-decided-at", "refuted-below",
             controlled_result("w.u_dut.u_mid", "not-run", None)),
        ]
        for expected, status, document in branches:
            source = ScriptedSource({"w.u_dut.u_mid":
                                     ("executed", {"job_id": "J-mid",
                                                   "result_ref": "/c/mid.json",
                                                   "result": document,
                                                   "note": "controlled"})})
            chain = lift.replay_chain(leaf, cstatic, source, [])
            effect = lift.source_effect(chain, False)
            check(chain["stop_reason"] == expected,
                  "%s/%s stops at %s" % (document["outcome"],
                                         document["verdict"], expected))
            check(effect["source_status"] == status,
                  "   and the source becomes %s" % status)
            check(chain["stopped_at"] == "w.u_dut.u_mid",
                  "   named at the instance it happened: %s"
                  % chain["stopped_at"])

        print("== D. excluded-at names its basis and blames no premise")
        source = ScriptedSource({"w.u_dut.u_mid":
                                 ("executed",
                                  {"job_id": "J-mid",
                                   "result_ref": "/c/mid.json",
                                   "result": controlled_result(
                                       "w.u_dut.u_mid", "completed", "proved",
                                       method="k-induction"),
                                   "note": "controlled"})})
        chain = lift.replay_chain(leaf, cstatic, source, [])
        effect = lift.source_effect(chain, False)
        check(effect["diagnosis"] == "excluded" and
              effect["excluded_at"] == "w.u_dut.u_mid",
              "the diagnosis is `excluded', and it says where")
        check(effect["attributed_premise"] is None and
              "legal context" in effect["basis"],
              "the basis is the ancestor's legal context, with no premise "
              "blamed: %s" % effect["basis"][:50])
        check(effect["source_status"] == "verified",
              "and the SOURCE is verified while the child stays refuted -- "
              "two separate verdicts about two separate questions")
        check(chain["ladder"][0]["verdict"] == "proved" and
              chain["highest_refuted"] == "w.u_dut.u_mid.u_leaf",
              "the highest refuted landing is still the leaf: %s"
              % chain["highest_refuted"])

        print("== E. a chain that keeps going, and the root")
        answers = {
            "w.u_dut.u_mid": ("executed",
                              {"job_id": "J-mid", "result_ref": "/c/mid.json",
                               "result": controlled_result(
                                   "w.u_dut.u_mid", "completed", "refuted"),
                               "note": "controlled"}),
            "w.u_dut": ("executed",
                        {"job_id": "J-dut", "result_ref": "/c/dut.json",
                         "result": controlled_result("w.u_dut", "completed",
                                                     "refuted"),
                         "note": "controlled"}),
        }
        chain = lift.replay_chain(leaf, cstatic, ScriptedSource(answers), [])
        check(chain["stop_reason"] == "root-reached" and
              chain["highest_refuted"] == "w.u_dut",
              "a refuting chain climbs to the root: highest_refuted %s"
              % chain["highest_refuted"])
        check(lift.source_effect(chain, False)["source_status"] ==
              "refuted-below",
              "with the original source context UNCONFIRMED the source is "
              "refuted-below, not refuted")
        check(lift.source_effect(chain, True)["source_status"] == "refuted",
              "and only a confirmed source context promotes it to refuted")
        check(len(chain["ladder"]) == 2,
              "every rung is kept, each its own independent check: %d"
              % len(chain["ladder"]))

        print("== F. caps are off unless configured")
        chain = lift.replay_chain(leaf, cstatic, ScriptedSource(answers), [],
                                  cap={"levels": 1})
        check(chain["stop_reason"] == "cap-at" and
              chain["stopped_at"] == "w.u_dut",
              "a level cap of 1 stops the second rung: %s at %s"
              % (chain["stop_reason"], chain["stopped_at"]))
        check(chain["cap"] == {"levels": 1} and
              chain["cost_s"] > 0,
              "the configuration and the cost actually paid are both kept: "
              "%s, %.3fs" % (chain["cap"], chain["cost_s"]))
        chain = lift.replay_chain(leaf, cstatic, ScriptedSource(answers), [])
        check(chain["stop_reason"] == "root-reached" and chain["cap"] == {},
              "with no cap configured there is no cap: %s" % chain["cap"])

        print("== G. conflict, and the last row not winning")
        states = lift.merge_source_states([
            ("w.p", {"source_status": "verified", "diagnosis": "excluded"}),
            ("w.p", {"source_status": "refuted", "diagnosis": None}),
        ])
        check(states["w.p"]["status"] == "conflict",
              "a qualifying ancestor proof and a valid source refutation "
              "make a conflict: %s" % states["w.p"]["status"])
        flipped = lift.merge_source_states([
            ("w.p", {"source_status": "refuted", "diagnosis": None}),
            ("w.p", {"source_status": "verified", "diagnosis": "excluded"}),
        ])
        check(flipped["w.p"]["status"] == "conflict",
              "and the order the rows arrive in does not change it")
        mixed = lift.merge_source_states([
            ("w.p", {"source_status": "refuted-below"}),
            ("w.p", {"source_status": "verified"}),
        ])
        check(mixed["w.p"]["status"] == "verified",
              "refuted-below beside verified is not a conflict: %s"
              % mixed["w.p"]["status"])

        print("== H. reuse: the same Job is not solved twice")
        second = os.path.join(work, "replay-2.json")
        done = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/consflow_lift.py"),
             "replay", "--manifest", manifest_path, "--arm", "workflow",
             "--attempts", arm_root, "--work", os.path.join(work, "rp"),
             "--out", second], capture_output=True, text=True, cwd=ROOT)
        again = json.load(open(second))
        check(done.returncode == 0 and again["executed_jobs"] == [],
              "a second replay over the same arm executes nothing new")
        check(again["chains"][0]["stop_reason"] ==
              chain_stop(replay), "and reaches the same stop: %s"
              % again["chains"][0]["stop_reason"])

        source = lift.AncestorSource(
            "workflow", index, jobs_dir, [arm_root], os.path.join(work, "rs"))
        kind, payload = source.answer("discharge_unit.p_gnt_holds",
                                      "discharge_unit.u_dut.u_drv")
        check(kind == "reused" and
              payload["result"]["identity"]["job_id"] == row["job_id"],
              "a Job this arm already answered is reused, by job_id")
        check(source.executed == [],
              "and no solver was asked a second time")
        check("already answered this Job" in payload["note"],
              "the record says where the answer came from: %s"
              % payload["note"])

        print("== I. one arm's answers stay in that arm")
        empty = lift.AncestorSource("direct", index, jobs_dir, [],
                                    os.path.join(work, "rs2"))
        found = empty.landed(row["job_id"])
        check(found is None,
              "an arm with no roots of its own finds nothing to reuse, even "
              "though the answer exists in another arm's root")

    return report.finish()


def chain_stop(replay):
    return replay["chains"][0]["stop_reason"]


if __name__ == "__main__":
    sys.exit(main())
