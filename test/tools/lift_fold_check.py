#!/usr/bin/env python3
"""The lift ledger: evidence-bound proof use -- SPEC-lift A1.

Every positive answer here comes from a real `veval transport --prove' run
and real adapter attempts on `test/tools/discharge_unit.sv', whose answers
are hand-computed in its own header and were written before the tool was run.
Every negative is a CONTROLLED EDIT of that real material, labelled where it
is made: an interface negative is a statement about the ledger's rules, never
a hardware finding.

    python3 test/tools/lift_fold_check.py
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

# The design modules of discharge_unit.sv, which the boundary module's SVA
# shares a file with. sby reads design files with `read_verilog -sv' and no
# `-formal', so the design has to reach it without the properties (report 0.9).
DESIGN_LINES = (127, 177)

LABEL = ("// TEST DATA, NOT A HARDWARE CASE: lift_fold_check edited a copy of "
         "real run material to check a ledger rule.")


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


def prove(work):
    out = os.path.join(work, "out")
    log = os.path.join(work, "log")
    done = subprocess.run(
        [VEVAL, "transport", os.path.join(ROOT, "test/tools/discharge_unit.sv"),
         "--top", "discharge_unit", "--prove", "--out", out, "--log", log],
        capture_output=True, text=True, timeout=900, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d:\n%s" % (done.returncode,
                                                   done.stderr[-3000:]))
    return out, log


def generate(work, out, log, design, jobs):
    done = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts/consflow_jobs.py"),
         "--out", out, "--log", log, "--design", design, "--jobs", jobs,
         "--engine", "sby", "--timeout", "180",
         "--whole-design", "discharge_unit.u_dut"],
        capture_output=True, text=True, timeout=300, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("generator exited %d:\n%s"
                         % (done.returncode, done.stderr[-3000:]))
    index = json.load(open(os.path.join(jobs, "index.json")))
    return {(r["label"], r["instance"]): os.path.join(jobs, r["file"])
            for r in index["jobs"]}


def fold(log, roots, arm="workflow", nodes=None):
    static = lift.StaticMap(lift.load(os.path.join(log, "graph.json")),
                            lift.load(os.path.join(log, "discharge.json")))
    if nodes is None:
        nodes = lift.read_proof_nodes(arm, roots)
    arms = [{"arm_id": arm, "role": "workflow",
             "measurement_scope": "ready-products", "epochs": [], "totals": {}}]
    return static, nodes, lift.build(
        {"id": arm, "design_under_study": static.design_under_study()},
        arms, static, nodes)


def by_entry(ledger, name):
    for row in ledger["properties"]:
        if row["entry"].endswith("." + name):
            return row["arms"][0]["source"]
    return None


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        out, log = prove(work)
        design = extract_design(work)
        jobs = generate(work, out, log, design, os.path.join(work, "jobs"))
        root = os.path.join(work, "root")
        for path in sorted(jobs.values()):
            adapt(path, root)

        static, nodes, ledger = fold(log, [root])

        print("== A. the hierarchy is read, not assumed")
        check(ledger["run"]["design_under_study"] == "discharge_unit.u_dut",
              "the design under study comes from graph.json: %s"
              % ledger["run"]["design_under_study"])
        check(static.nodes["discharge_unit.u_dut"]["module"] == "chain",
              "with its module name, so a design whose root is called "
              "something else is read the same way")
        check(static.ancestors("discharge_unit.u_dut.u_drv") ==
              ["discharge_unit.u_dut"],
              "and the ancestors of a leaf are the recorded ones: %s"
              % static.ancestors("discharge_unit.u_dut.u_drv"))

        print("== B. the corrected known answers (S0(4)) hold on real evidence")
        expected = {
            "p_gnt_needs_req": ("verified", "conditional-granted", True),
            "p_done_needs_gnt": ("unknown", None, False),
            "p_gnt_holds": ("refuted-below", None, False),
        }
        for name, (status, tier, liftable) in expected.items():
            source = by_entry(ledger, name)
            check(source["status"] == status,
                  "%s: source status %s" % (name, status))
            check(source["tier"] == tier,
                  "%s: usable tier %r" % (name, tier))
            eligible = [l for l in source["landings"] if l["d2"]["eligible"]]
            check(bool(eligible) == liftable,
                  "%s: %s"
                  % (name, "a qualifying proof" if liftable
                     else "NO qualifying proof, whatever the local verdict"))

        refused = by_entry(ledger, "p_done_needs_gnt")["landings"][0]
        check(refused["outcome"] == "completed" and
              refused["verdict"] == "proved",
              "p_done_needs_gnt IS locally proved -- the engine's own word is "
              "kept: %s/%s" % (refused["outcome"], refused["verdict"]))
        check(any("conditional-refuted" in reason
                  for reason in refused["d2"]["reasons"]),
              "and it is refused for its tier, naming it: %s"
              % refused["d2"]["reasons"][:1])

        print("== C. a new owner proof updates its dependants, and says why")
        hold = by_entry(ledger, "p_hold_needs_tick")["landings"][0]
        check(hold["history"]["history_tier"] == "conditional-undecided",
              "the recorded history for p_hold_needs_tick is %r"
              % hold["history"]["history_tier"])
        check(hold["history"]["now"] == "conditional-granted" and
              hold["d2"]["eligible"],
              "this arm computes %r, because it obtained the owner proof the "
              "earlier run never attempted" % hold["history"]["now"])
        check(hold["history"]["kind"] == "new-evidence-resolved",
              "the difference is classified as new evidence, not as a "
              "disagreement: %s" % hold["history"]["kind"])
        resolved = hold["history"]["resolved_by"]
        check(resolved and resolved[0]["premise"].endswith("p_tick_needs_req")
              and resolved[0]["was"] == "unknown"
              and resolved[0]["now"] == "proved",
              "and it names the premise, the owner and the attempt: %s"
              % resolved[:1])
        check(by_entry(ledger, "p_gnt_needs_req")["landings"][0]["history"]
              ["kind"] == "agrees",
              "a property that did not depend on it is untouched")

        print("== D. what the ledger refuses (controlled edits of real rows)")
        def mutated(change, arm="workflow"):
            """A copy of the real nodes with one field edited. TEST DATA."""
            edited = []
            for node in lift.read_proof_nodes(arm, [root]):
                result = copy.deepcopy(node.result)
                change(result)
                edited.append(lift.ProofNode(arm, result, node.path))
            return fold(log, [root], arm, edited)

        def only(result, label, fn):
            if (result["target"] or {}).get("label") == label:
                fn(result)

        cases = [
            ("a bounded-clean result",
             lambda r: only(r, "p_gnt_needs_req",
                            lambda x: x.update(verdict="bounded-clean"))),
            ("a method outside the audited unbounded set",
             lambda r: only(r, "p_gnt_needs_req",
                            lambda x: x["evidence"].update(
                                method_token="bounded induction"))),
            ("an attempt whose product was never verified",
             lambda r: only(r, "p_gnt_needs_req",
                            lambda x: x["product"].update(verified=False))),
            ("an outcome that is not completed",
             lambda r: only(r, "p_gnt_needs_req",
                            lambda x: x.update(outcome="unsupported",
                                               verdict=None))),
        ]
        for what, change in cases:
            _, _, spoiled = mutated(change)
            source = by_entry(spoiled, "p_gnt_needs_req")
            check(source["status"] != "verified",
                  "%s does not produce a verified source: %s"
                  % (what, source["status"]))
            reasons = source["landings"][0]["d2"]["reasons"]
            check(bool(reasons), "%s: and the ledger says why: %s"
                  % (what, (reasons or ["-"])[0][:64]))

        print("== E. a premise the ledger cannot resolve blocks the proof")
        def forge_premise(result):
            only(result, "p_gnt_needs_req",
                 lambda x: x["premises"].append({
                     "label": "g_invented", "kind": "lifted-guarantee",
                     "scope": "compiled-with-product",
                     "text": "always (1)", "source_entry": "nowhere.p_x",
                     "discharge_status": "proved",
                     "evidence_ref": "lift:" + "0" * 64}))
        _, _, forged = mutated(forge_premise)
        source = by_entry(forged, "p_gnt_needs_req")
        check(source["status"] != "verified",
              "a lifted guarantee with no registered support blocks the "
              "proof: %s" % source["status"])
        check(any("conditional-undecided" in r
                  for r in source["landings"][0]["d2"]["reasons"]),
              "and it lands at an unusable tier rather than being ignored")

        print("== F. support cycles are refused, legal reuse is not")
        static2, nodes2, _ = fold(log, [root])
        index = lift.Index(nodes2)
        target = [n for n in nodes2 if n.label == "p_gnt_needs_req"][0]
        index.register_guarantee("workflow", "lift:" + "1" * 64,
                                 target.proof_id, "unconditional")
        judgement = lift.evaluate(target, static2, index,
                                  seen={target.proof_id})
        check(not judgement.ok and
              any("cycle" in r for r in judgement.reasons),
              "a proof offered as its own support is refused: %s"
              % judgement.reasons[:1])
        b0 = [n for n in nodes2 if n.label == "p_hold_needs_tick"][0]
        chain = lift.evaluate(b0, static2, lift.Index(nodes2))
        check(chain.ok,
              "while B0 -> A1 -> B2, where each step has its own proof, is "
              "NOT refused: %s" % chain.reasons[:1])

        print("== G. the frozen view says what it can and cannot support")
        for design in ("coral-npu", "PLENA_full", "tiny-tpu"):
            frozen = lift.frozen_fold(os.path.join(ROOT, "log", design))
            check(frozen["recount_view"] and frozen["recount_view"]["rows"] > 0,
                  "%s: the historical view is computable (%d rows)"
                  % (design, frozen["recount_view"]["rows"]))
            check(frozen["new_d2"]["eligible"] == 0 and
                  "evidence-unavailable" in frozen["new_d2"]["reason"],
                  "%s: and the new D2 view is evidence-unavailable, not zero "
                  "by luck" % design)
            missing = {m["what"] for m in frozen["missing_evidence"]}
            check("graph.json" in missing,
                  "%s: naming what is missing: %s" % (design, sorted(missing)))

        print("== H. the ledger is a document, and a bad one fails")
        check(ledger["schema"] == lift.LIFT_SCHEMA,
              "the ledger declares %s" % lift.LIFT_SCHEMA)
        for row in ledger["properties"]:
            for arm in row["arms"]:
                check(arm["source"]["status"] in lift.SOURCE_STATES,
                      "%s: %s is one of D1's states"
                      % (row["entry"].split(".")[-1], arm["source"]["status"]))
        refs = {node["proof_id"] for node in ledger["proof_nodes"]}
        used = set()
        for row in ledger["properties"]:
            for arm in row["arms"]:
                for landing in arm["source"]["landings"]:
                    used.add("proof:" + landing["attempt"])
        check(used <= refs,
              "every landing resolves to a proof node: %d of %d"
              % (len(used & refs), len(used)))
        for node in ledger["proof_nodes"]:
            for ref in node["d2"]["support"]:
                check(ref in refs, "support %s resolves" % ref)
        check(all(a["result_ref"] and os.path.exists(a["result_ref"])
                  for a in ledger["attempts"]),
              "and every attempt points at a Result that is there")

        print("== I. the contract's new kind is a compatible extension")
        check("lifted-guarantee" in contract.PREMISE_KINDS,
              "the contract knows the new kind")
        check(contract.PREMISE_KINDS[:2] == ("derived", "transported-assume"),
              "and the two older kinds keep their meaning and their place")
        job = json.load(open(sorted(jobs.values())[0]))
        for what, over in (
                ("a forged derived scope", {"scope": "derived-from-design"}),
                ("a guarantee that was not proved",
                 {"discharge_status": "conditional-granted"}),
                ("no evidence_ref", {"evidence_ref": None}),
                ("an evidence_ref that is not a digest",
                 {"evidence_ref": "lift:trust-me"}),
                ("no source entry", {"source_entry": None})):
            other = copy.deepcopy(job)
            premise = {"label": "g", "text": "always (1)",
                       "kind": "lifted-guarantee",
                       "scope": "compiled-with-product",
                       "source_entry": "discharge_unit.p_gnt_needs_req",
                       "route": None, "arrival": None, "clock": "clk",
                       "clock_edge": "posedge", "discharge_status": "proved",
                       "evidence_ref": "lift:" + "a" * 64}
            premise.update(over)
            other["premises"].append(premise)
            other["job_id"] = contract.job_id(other)
            errors = contract.validate_job(other)
            check(bool(errors), "%s is refused before anything compiles it: %s"
                  % (what, (errors[0]["path"] if errors else "*** ACCEPTED ***")))
        other = copy.deepcopy(job)
        other["premises"].append({
            "label": "g", "text": "always (1)", "kind": "lifted-guarantee",
            "scope": "compiled-with-product",
            "source_entry": "discharge_unit.p_gnt_needs_req", "route": None,
            "arrival": None, "clock": "clk", "clock_edge": "posedge",
            "discharge_status": "proved", "evidence_ref": "lift:" + "a" * 64})
        other["job_id"] = contract.job_id(other)
        check(contract.validate_job(other) == [],
              "and a well-formed one is accepted")

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
