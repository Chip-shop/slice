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
    text = ''.join(lines)
    with open(os.path.join(work, "discharge_boundary.sv"), "w") as handle:
        handle.write(text[text.index('\nmodule discharge_unit('):])
    return path


# ---------------------------------------------------------------------------
# CONTROLLED TEST DATA -- everything below this line is written by hand.
# It is not engine output and is never presented as one.
# ---------------------------------------------------------------------------

# The environment the source states, carried to every landing. D2.4 and D4
# both read it, so the fixture has to state one.
CONTROLLED_PREMISES = [{"assume": "w.a_env", "arrival": "full",
                        "grade": "claimed-syntactic"}]

CONTROLLED_GRAPH = {
    "nodes": [
        {"instance": "w.u_dut", "module": "arr", "depth": 0, "parent": None,
         "premises": CONTROLLED_PREMISES},
        {"instance": "w.u_dut.u_mid", "module": "mid", "depth": 1,
         "parent": "w.u_dut", "premises": CONTROLLED_PREMISES},
        {"instance": "w.u_dut.u_mid.u_leaf", "module": "leaf", "depth": 2,
         "parent": "w.u_dut.u_mid", "premises": CONTROLLED_PREMISES},
    ],
    "records": [
        {"entry": "w.p", "instance": inst, "result": "full",
         "route": [{"kind": "binding"}]}
        for inst in ("w.u_dut", "w.u_dut.u_mid", "w.u_dut.u_mid.u_leaf")
    ],
}
CONTROLLED_DISCHARGE = {"discharge": [], "premise_tiers": []}


PREMISE_ROW = {"label": "a_env", "kind": "transported-assume",
               "text": "always (env)", "source_entry": "w.a_env",
               "clock": "clk", "clock_edge": "posedge",
               "scope": "named-by-target"}

CONTROLLED_SETUP = {"clock": "clk", "clock_edge": "posedge",
                    "clock_model": "single-declared-clock",
                    "reset": {"kind": "not-provided", "source_entry": None,
                              "initial_state": "unconstrained", "text": None}}


def controlled_result(instance, outcome, verdict, method=None,
                      status_token=None, trace=True, attempt=None,
                      job=None, elapsed=0.25, work=None):
    """One hand-written Result/2-shaped document. CONTROLLED TEST DATA.

    With `work' it also writes the attempt directory the real adapter
    writes, so that D2's own context check has a Job to read back. The
    document is still hand-made and is never presented as engine output.
    """
    attempt_id = attempt or ("A-" + instance)
    document = {
        "schema": "consflow-result/2",
        "identity": {"attempt_id": attempt_id,
                     "job_id": job or ("J-" + instance)},
        "target": {"source_entry": "w.p", "instance": instance,
                   "label": "p", "sentence": "always (a implies b)"},
        "outcome": outcome,
        "verdict": verdict,
        "verdict_reason": None,
        "evidence": {"method_token": method, "status_token": status_token},
        "premises": [PREMISE_ROW],
        "product": {"verified": True, "clock": "clk", "clock_edge": "posedge",
                    "clock_model": "single-declared-clock",
                    "verified_premises": [PREMISE_ROW]},
        "verified_inputs": [],
        "config": {"requested": {"name": "controlled"}},
        "timing": {"elapsed_s": elapsed},
        "trace": {"normalized": "/controlled/trace.json" if trace else None},
    }
    if work:
        directory = os.path.join(work, attempt_id.replace("/", "_"))
        os.makedirs(directory, exist_ok=True)
        with open(os.path.join(directory, "request.json"), "w") as handle:
            json.dump({"schema": "consflow-job/2",
                       "job_id": document["identity"]["job_id"],
                       "target": document["target"],
                       "setup": CONTROLLED_SETUP,
                       "premises": [PREMISE_ROW]}, handle)
        document["attempt_dir"] = directory
        document["request"] = {"path": os.path.join(directory,
                                                    "request.json")}
        product = controlled_product(directory, instance)
        document["verified_inputs"] = [
            {"role": "product", "snapshot_path": product,
             "sha256": contract.sha256_file(product)}]
        document["product"]["path"] = product
    return document


def controlled_product(directory, instance):
    """A minimal product file, in the shape transport writes. CONTROLLED.

    The reset check reads the product the attempt compiled, so a
    hand-written attempt needs a hand-written product beside it. This one
    states no reset contract, which is what CONTROLLED_SETUP says too.
    """
    path = os.path.join(directory, "controlled_spec.sv")
    with open(path, "w") as handle:
        handle.write(
            "// controlled_spec.sv -- CONTROLLED TEST DATA, hand written in\n"
            "// test/tools/lift_replay_check.py. Not a transport product.\n"
            "//\n"
            "// module:   %s\n"
            "// instance: %s\n"
            "// boundary: w (controlled)\n"
            "\n"
            "module controlled_spec(input logic clk);\n"
            "\n"
            "  // Tier-1 -- carried whole, round-trip checked; route depth 0\n"
            "  // from: w.a_env\n"
            "  // route: binding\n"
            "  a_env: assume property (@(posedge clk)\n"
            "      always (env));\n"
            "\n"
            "  // Tier-1 -- carried whole, round-trip checked; route depth 0\n"
            "  // from: w.p\n"
            "  // route: binding\n"
            "  // premises: a_env\n"
            "  p: assert property (@(posedge clk)\n"
            "      always (a implies b));\n"
            "endmodule\n" % (instance.split(".")[-1], instance))
    return path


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
    # Includes controlled full-trace omission checks; opt into trace export.
    os.environ['CONSFLOW_RETAIN_DEBUG'] = '1'
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        out, log = os.path.join(work, "out"), os.path.join(work, "log")
        design = extract_design(work)
        boundary = os.path.join(work, "discharge_boundary.sv")
        done = subprocess.run(
            [VEVAL, "transport", boundary, design, "--top",
             "discharge_unit", "--prove", "--out", out, "--log", log],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        if done.returncode != 0:
            raise SystemExit("veval exited %d" % done.returncode)
        static = lift.StaticMap(lift.load(os.path.join(log, "graph.json")),
                                lift.load(os.path.join(log, "discharge.json")))

        manifest_path = os.path.join(work, "manifest.json")
        contract.atomic_write_json(manifest_path, {
            "schema": "consflow-lift-manifest/1",
            "run_id": "lift-replay-check",
            "inputs": {"sources": [boundary, design], "design": [design], "out": out,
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
              rung["source"] == "executed",
              "the ancestor is the design under study, and replay ACTUALLY "
              "solved it there: %s" % rung["source"])
        check(rung["outcome"] == "completed" and rung["verdict"] == "refuted",
              "its own independent answer is %s/%s"
              % (rung["outcome"], rung["verdict"]))
        check(rung["attempt_id"] != chain["candidate"]["attempt_id"],
              "a different attempt from the child's: %s" % rung["attempt_id"])
        check(chain["stop_reason"] == "root-reached" and
              chain["highest_refuted"] == "discharge_unit.u_dut",
              "the chain reaches the root still refuting: %s at %s"
              % (chain["stop_reason"], chain["highest_refuted"]))
        confirmed = chain["root_context"]
        check(confirmed["confirmed"] and confirmed["reasons"] == [],
              "and the root context is CHECKED from the run's own records, "
              "with no reason against it")
        check(all(row["arrival"] == "full" and row["compiled_by_the_attempt"]
                  for row in confirmed["premises"]) and confirmed["premises"],
              "every premise the source states arrives full at the root and "
              "was compiled by the attempt: %s"
              % [row["premise"] for row in confirmed["premises"]])
        check(chain["source_effect"]["source_status"] == "refuted",
              "so THIS source is promoted to refuted, on evidence: %s"
              % chain["source_effect"]["basis"])
        check(replay["executed_jobs"] and replay["reused_jobs"] == [],
              "and the ancestor Job was executed: %d" %
              len(replay["executed_jobs"]))
        check(replay["root_context_source"] == "checked from the run's own "
              "records",
              "the root context was never taken on the caller's word")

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
        check(schain["ladder"][0]["source"] == "executed" and
              schain["ladder"][0]["instance"] == "sby_unit.u_dut",
              "its ancestor is solved for real too: %s at %s"
              % (schain["ladder"][0]["source"],
                 schain["ladder"][0]["instance"]))
        check(schain["stop_reason"] == "root-reached",
              "and this chain also reaches the root: %s"
              % schain["stop_reason"])
        check(schain["source_effect"]["source_status"] == "refuted",
              "and its source is promoted on evidence: %s"
              % schain["source_effect"]["basis"][:60])
        sreset = schain["root_context"]["reset"]
        check(sreset["recognised"] and not sreset["reasons"],
              "including the reset contract: %s"
              % (sreset["reasons"] or "the Job and the product agree"))
        check(sreset["product"]["kind"] == "reset-contract" and
              sreset["product"]["source_entry"] ==
              "sby_unit.reset_contract_power_on",
              "which the PRODUCT the attempt compiled states: %s"
              % sreset["product"]["source_entry"])
        check(sreset["arrived_over"],
              "and the lowering records the signal it arrived over: %s"
              % sreset["arrived_over"])

        print("== A3. what an unconfirmed root context refuses")
        # CONTROLLED: one field of the kept root Result changed, so the
        # attempt no longer stands under the source's own environment.
        top = json.load(open(schain["ladder"][0]["result_ref"]))
        stripped = copy.deepcopy(top)
        stripped["premises"] = []
        stripped["product"] = dict(stripped["product"], verified_premises=[])
        got = lift.root_context(lift.ProofNode("workflow", stripped,
                                               "/controlled"),
                                lift.StaticMap(
                                    lift.load(os.path.join(slog,
                                                           "graph.json")),
                                    lift.load(os.path.join(slog,
                                                           "discharge.json"))))
        check(not got["confirmed"] and
              any("not compiled" in one for one in got["reasons"]),
              "an attempt that compiled none of the source's premises does "
              "not confirm the root context: %s" % got["reasons"][:1])
        check(lift.source_effect({"stop_reason": "root-reached",
                                  "stopped_at": "sby_unit.u_dut"},
                                 False)["source_status"] == "refuted-below",
              "and the source stays at refuted-below")

        print("== A4. a REAL excluded-at: leaf refuted, parent proves it")
        third = os.path.join(work, "handshake")
        os.makedirs(third, exist_ok=True)
        hout, hlog = os.path.join(third, "out"), os.path.join(third, "log")
        done = subprocess.run(
            [VEVAL, "transport",
             os.path.join(ROOT, "test/tools/handshake_valid_unit.sv"),
             "--top", "handshake_valid_unit", "--prove",
             "--out", hout, "--log", hlog],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        check(done.returncode == 0, "handshake_valid_unit transports: %s"
              % done.stderr[-80:])
        hjobs = os.path.join(third, "jobs")
        subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/consflow_jobs.py"),
             "--out", hout, "--log", hlog, "--design",
             os.path.join(ROOT, "test/tools/handshake_valid_unit_design.v"),
             "--jobs", hjobs, "--engine", "sby",
             "--whole-design", "handshake_valid_unit.u_dut"],
            capture_output=True, text=True, cwd=ROOT, check=True)
        hindex = json.load(open(os.path.join(hjobs, "index.json")))
        leaf_row = next(r for r in hindex["jobs"]
                        if r["instance"].endswith("valid_reg"))
        harm = os.path.join(third, "arm")
        _, leaf_result = adapt(os.path.join(hjobs, leaf_row["file"]), harm)
        check(leaf_result["verdict"] == "refuted",
              "the leaf `valid_reg' refutes p_holds_while_stalled, as the "
              "corpus computes by hand: %s" % leaf_result["verdict"])

        hmanifest = os.path.join(third, "manifest.json")
        contract.atomic_write_json(hmanifest, {
            "schema": "consflow-lift-manifest/1", "run_id": "replay-check-a3",
            "inputs": {"sources": ["test/tools/handshake_valid_unit.sv"],
                       "design": ["test/tools/handshake_valid_unit_design.v"],
                       "out": hout, "log": hlog,
                       "top": "handshake_valid_unit"},
            "arms": [{"arm_id": "workflow", "role": "workflow",
                      "measurement_scope": "ready-products"}],
            "engine": {"name": "sby", "method": "smtbmc",
                       "solver": "boolector",
                       "ladder": [["prove_d5", "prove", 5, None]]}})
        hreplay = os.path.join(third, "replay.json")
        done = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/consflow_lift.py"),
             "replay", "--manifest", hmanifest, "--arm", "workflow",
             "--attempts", harm, "--work", os.path.join(third, "rp"),
             "--out", hreplay], capture_output=True, text=True, cwd=ROOT)
        check(done.returncode == 0,
              "the replay runs: %s" % done.stderr[-140:])
        third_run = json.load(open(hreplay))
        hchain = third_run["chains"][0]
        rung = hchain["ladder"][0]
        check(rung["source"] == "executed" and rung["verdict"] == "proved",
              "the parent `handshake_ff' is solved independently and PROVES "
              "it: %s/%s" % (rung["outcome"], rung["verdict"]))
        check(rung["tier"] in lift.USABLE_TIERS,
              "under a qualifying D2 proof, tier %s" % rung["tier"])
        check(hchain["stop_reason"] == "excluded-at" and
              hchain["stopped_at"] == "handshake_valid_unit.u_dut",
              "so the chain stops at excluded-at, and says where: %s at %s"
              % (hchain["stop_reason"], hchain["stopped_at"]))
        effect = hchain["source_effect"]
        check(effect["source_status"] == "verified" and
              effect["diagnosis"] == "excluded",
              "the SOURCE is verified and the local violation is diagnosed "
              "excluded -- two verdicts, two questions")
        check(effect["attributed_premise"] is None,
              "with no premise blamed: %s" % effect["basis"][:52])
        check(hchain["highest_refuted"] ==
              "handshake_valid_unit.u_dut.valid_reg",
              "the highest refuted landing is still the leaf: %s"
              % hchain["highest_refuted"])
        check(hchain["lifted_trace"] is None and
              hchain["candidate"]["trace_ref"],
              "the leaf's own Trace/2 is kept, and nothing claims it was "
              "carried up")
        check(third_run["source_states"]
              ["handshake_valid_unit.p_holds_while_stalled"]["status"] ==
              "verified",
              "and the ledger's source row says verified")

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
        controlled = os.path.join(work, "controlled")
        leaf = node_of(controlled_result("w.u_dut.u_mid.u_leaf", "completed",
                                         "refuted", work=controlled))

        branches = [
            ("excluded-at", "verified",
             controlled_result("w.u_dut.u_mid", "completed", "proved",
                               method="k-induction", work=controlled)),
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
                                       method="k-induction",
                                       work=controlled),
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
              "with the original source context UNCONFIRMED the source stays "
              "refuted-below")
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
