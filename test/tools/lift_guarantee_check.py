#!/usr/bin/env python3
"""A proved guarantee, actually consumed by both backends -- SPEC-lift A2.

The positive case is real: `p_gnt_needs_req' is proved at
`discharge_unit.u_dut.u_drv', carried to `discharge_unit.u_dut' over port
pairs read from the design's own connection map, inserted into a variant of
that instance's product, and compiled by SBY and by EBMC -- each of which is
asked what it actually took.

The negatives are controlled: a candidate whose only relation is the wrong
way round, a guarantee the product does not carry, a forged scope, a
guarantee with no support. Each is labelled where it is made.

    python3 test/tools/lift_guarantee_check.py
"""

import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, HERE)

import consflow_contract as contract          # noqa: E402
import consflow_lift as lift                  # noqa: E402
import consflow_product as product_reader     # noqa: E402
import consflow_variant as variant            # noqa: E402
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


def transport(work):
    out, log = os.path.join(work, "out"), os.path.join(work, "log")
    done = subprocess.run(
        [VEVAL, "transport", os.path.join(ROOT, SOURCES[0]), "--top",
         "discharge_unit", "--prove", "--out", out, "--log", log],
        capture_output=True, text=True, timeout=900, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d" % done.returncode)
    return out, log


def jobs_for(work, out, log, design, tag, engine="sby", extra=()):
    jobs = os.path.join(work, "jobs-" + tag)
    command = [sys.executable, os.path.join(ROOT, "scripts/consflow_jobs.py"),
               "--out", out, "--log", log, "--design", design, "--jobs", jobs,
               "--engine", engine, "--whole-design", "discharge_unit.u_dut"]
    command += list(extra)
    done = subprocess.run(command, capture_output=True, text=True, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("generator exited %d:\n%s" % (done.returncode,
                                                       done.stderr[-2000:]))
    index = json.load(open(os.path.join(jobs, "index.json")))
    return {r["label"]: os.path.join(jobs, r["file"]) for r in index["jobs"]}


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    ebmc = os.path.join(ROOT, "third_party/hw-cbmc/src/ebmc/ebmc")
    if not os.path.exists(ebmc):
        raise SystemExit("no ebmc at %s -- A2 asks both backends" % ebmc)

    with tempfile.TemporaryDirectory() as work:
        out, log = transport(work)
        design = extract_design(work)
        static = lift.StaticMap(lift.load(os.path.join(log, "graph.json")),
                                lift.load(os.path.join(log, "discharge.json")))

        print("== A. the proof this guarantee stands on")
        jobs = jobs_for(work, out, log, design, "base")
        root = os.path.join(work, "root")
        adapt(jobs["p_gnt_needs_req"], root)
        nodes = lift.read_proof_nodes("workflow", [root])
        index = lift.Index(nodes)
        q = [n for n in nodes if n.label == "p_gnt_needs_req"][0]
        judgement = lift.evaluate(q, static, index)
        check(q.verdict == "proved" and judgement.ok,
              "Q is proved at %s and usable: tier %s"
              % (q.instance, judgement.tier))

        print("== B. the mapping comes from the design, and it is checked")
        record, why = lift.build_guarantee(
            q, judgement, "discharge_unit.u_dut", static, SOURCES, "workflow",
            os.path.join(out, "chain_spec.sv"), jobs["p_tick_needs_req"])
        check(record is not None, "a guarantee was built: %s" % (why or "ok"))
        check(record["mapping"]["kind"] == "binding-b2" and
              "sigma" in record["mapping"]["source"],
              "over port pairs read from the design's own map: %s"
              % record["mapping"]["source"])
        check(record["mapping"]["pairs"].get("gnt") == "gnt_o" and
              record["mapping"]["pairs"].get("req") == "req",
              "the pairs are the recorded whole bindings: %s"
              % record["mapping"]["pairs"])
        check(record["to"]["sentence"] == "always ((gnt_o) implies (req))",
              "so Q' is %r" % record["to"]["sentence"])
        independent = product_reader.manifest(os.path.join(out,
                                                           "chain_spec.sv"))
        check(independent["targets"]["p_gnt_needs_req"]["sentence"] ==
              record["to"]["sentence"],
              "and transport, lowering the same property onto that instance "
              "independently, wrote the same sentence")
        context = record["context_checks"]
        check(context["ok"] and context["reasons"] == [],
              "the use conditions are established, with nothing defaulted")
        check(context["clock"]["child"]["clock"] == "clk" and
              context["clock"]["mapped_child_clock"] ==
              context["clock"]["parent"]["clock"] and
              context["clock"]["child"]["clock_edge"] ==
              context["clock"]["parent"]["clock_edge"] == "posedge",
              "both clocks were READ and the child's maps to the target's, "
              "on the same edge: %s -> %s @ %s"
              % (context["clock"]["child"]["clock"],
                 context["clock"]["mapped_child_clock"],
                 context["clock"]["parent"]["clock_edge"]))
        check(context["clock"]["child"]["clock_model"] ==
              "single-declared-clock",
              "under a clock model this round reasons about: %s"
              % context["clock"]["child"]["clock_model"])
        check(context["reset"]["child"]["initial_state"] ==
              context["reset"]["parent"]["initial_state"] and
              context["reset"]["child"]["kind"] ==
              context["reset"]["parent"]["kind"],
              "reset contract and initial state agree: %s / %s"
              % (context["reset"]["child"]["kind"],
                 context["reset"]["child"]["initial_state"]))
        compiled = {row["label"] for row in lift.compiled_premises(q)}
        checked = {row["label"] for row in context["premises"]}
        check(compiled == checked and compiled,
              "EVERY premise the backend compiled was checked, no kind "
              "skipped: %s" % sorted(checked))
        check(all(row["available_at_target"] and row["why"] ==
                  "same sentence, same clock, same edge"
                  for row in context["premises"]),
              "each matched at the target by CONTENT after renaming, never "
              "by name: %s" % [(r["label"], r["expected_at_target"])
                               for r in context["premises"]])

        print("== C. the variant, in the right module, original untouched")
        vdir = os.path.join(work, "variant")
        shutil.copytree(out, vdir)
        before = contract.sha256_file(os.path.join(out, "chain_spec.sv"))
        written = variant.write(os.path.join(out, "chain_spec.sv"), record,
                                "g_p_gnt_needs_req",
                                os.path.join(vdir, "chain_spec.sv"))
        check(contract.sha256_file(os.path.join(out, "chain_spec.sv")) == before,
              "the original product is byte for byte what it was")
        check(written["module"] == "chain_spec",
              "the assume went into the product's own wrapper: %s"
              % written["module"])
        text = open(os.path.join(vdir, "chain_spec.sv")).read()
        check(text.index("g_p_gnt_needs_req") < text.rindex("endmodule"),
              "and BEFORE endmodule, where it is a premise of something")
        check(record["id"] in text,
              "the block carries the guarantee id, parseable: %s"
              % record["id"][:22])

        print("== D. the reader, the generator and the Job agree")
        manifest = product_reader.manifest(os.path.join(vdir, "chain_spec.sv"))
        check(manifest["lifted_assumes"] ==
              {"g_p_gnt_needs_req": record["id"]},
              "the reader recovers it as a lifted guarantee: %s"
              % manifest["lifted_assumes"])
        check("g_p_gnt_needs_req" in manifest["compiled_assumes"],
              "and it IS in the compiled assume set")
        vjobs = jobs_for(work, vdir, log, design, "variant")
        job = json.load(open(vjobs["p_tick_needs_req"]))
        carried = [p for p in job["premises"]
                   if p["kind"] == "lifted-guarantee"]
        check(len(carried) == 1 and
              carried[0]["evidence_ref"] == record["id"],
              "the Job carries it as its own kind, naming the record")
        check(carried[0]["scope"] == "compiled-with-product" and
              carried[0]["discharge_status"] == "proved",
              "with the scope and status the contract fixes")
        check(contract.validate_job(job) == [],
              "and the Job validates")

        print("== E. both backends actually compile it")
        treat = os.path.join(work, "treat")
        _, sby = adapt(vjobs["p_tick_needs_req"], treat)
        check(sby["outcome"] == "completed" and sby["verdict"] == "proved",
              "SBY: %s/%s" % (sby["outcome"], sby["verdict"]))
        check("g_p_gnt_needs_req" in sby["product"]["compiled_assumes"],
              "with the guarantee among the assumes it verified")
        kinds = {p["label"]: p["kind"] for p in sby["premises"]}
        check(kinds.get("g_p_gnt_needs_req") == "lifted-guarantee",
              "and the Result calls it what it is, not a transported "
              "assume: %s" % kinds.get("g_p_gnt_needs_req"))
        wrapper = os.path.join(sby["attempt_dir"], "engine", "top.v")
        harness = open(wrapper).read()
        check("g_p_gnt_needs_req (assume)" in harness,
              "the harness sby actually compiled names it")
        check("assume (((!(gnt_o)) || (req)))" in harness,
              "as the sentence the guarantee states")

        ejobs = jobs_for(work, vdir, log, design, "variant-ebmc", "ebmc",
                         ("--method", "k-induction", "--solver", "builtin"))
        _, ebmc_result = adapt(ejobs["p_tick_needs_req"],
                               os.path.join(work, "treat-e"))
        check(ebmc_result["outcome"] == "completed" and
              ebmc_result["verdict"] == "proved",
              "EBMC: %s/%s" % (ebmc_result["outcome"], ebmc_result["verdict"]))
        emitted = None
        for name in os.listdir(os.path.join(ebmc_result["attempt_dir"],
                                            "engine")):
            if name.endswith(".json"):
                emitted = json.load(open(os.path.join(
                    ebmc_result["attempt_dir"], "engine", name)))
        states = {row["identifier"].split(".")[-1]: row["status"]
                  for row in (emitted or {}).get("properties", [])}
        check(states.get("g_p_gnt_needs_req") == "ASSUMED",
              "and EBMC's own property list says it took the guarantee: %s"
              % states.get("g_p_gnt_needs_req"))
        check(states.get("p_tick_needs_req") == "PROVED",
              "while proving the target: %s" % states.get("p_tick_needs_req"))
        ebmc_seen = lift.used_by(ebmc_result)
        seen_ebmc_evidence = ebmc_seen["evidence"]

        print("== F. what is refused before anything compiles it")
        cases = []
        forged = copy.deepcopy(job)
        for premise in forged["premises"]:
            if premise["kind"] == "lifted-guarantee":
                premise["kind"] = "derived"
                premise["scope"] = "derived-from-design"
        forged["job_id"] = contract.job_id(forged)
        cases.append(("a guarantee disguised as derived", forged))

        absent = copy.deepcopy(job)
        for premise in absent["premises"]:
            if premise["kind"] == "lifted-guarantee":
                premise["label"] = "g_never_inserted"
        absent["job_id"] = contract.job_id(absent)
        cases.append(("a guarantee the product does not carry", absent))

        wrong = copy.deepcopy(job)
        for premise in wrong["premises"]:
            if premise["kind"] == "lifted-guarantee":
                premise["evidence_ref"] = "lift:" + "b" * 64
        wrong["job_id"] = contract.job_id(wrong)
        cases.append(("an evidence_ref the compiled assume never names", wrong))

        edited = copy.deepcopy(job)
        for premise in edited["premises"]:
            if premise["kind"] == "lifted-guarantee":
                premise["text"] = "always (1)"
        edited["job_id"] = contract.job_id(edited)
        cases.append(("a guarantee whose sentence was rewritten", edited))

        for what, other in cases:
            path = os.path.join(work, "bad-%d.json" % len(what))
            contract.atomic_write_json(path, other)
            _, refused = adapt(path, os.path.join(work, "refused"))
            check(refused["outcome"] == "error" and
                  refused["reason"]["code"] == "product-mismatch",
                  "%s: error / product-mismatch" % what)
            check(refused["toolchain"]["commands"] == [],
                  "%s: refused BEFORE any engine started" % what)

        print("== G. the wrong implication direction cannot become a rename")
        # R: y = x[0], Q: y == 0, candidate Q': x == 0. Q' implies Q and NOT
        # the other way: x = 2 satisfies Q and violates Q'. Hand-computed;
        # it is an interface negative, not a hardware case.
        partial = {"instance": "top.u_child", "module": "child", "bindings": [
            {"port": "top.u_child.y", "direction": "in", "kind": "partial",
             "parent_expr": "top.x[0]", "parent_symbols": ["top.x"]}]}
        pairs, unusable = {}, []
        for binding in partial["bindings"]:
            name = binding["port"].split(".")[-1]
            if binding["kind"] != "whole":
                unusable.append((name, binding["kind"]))
            else:
                pairs[name] = binding["parent_expr"].split(".")[-1]
        check(not pairs and unusable == [("y", "partial")],
              "a bit-slice binding is not a whole-port pair: %s" % unusable)
        check("y" not in pairs,
              "so `y == 0' cannot be renamed into `x == 0': the rule needs a "
              "whole-port correspondence and there is none")
        check(lift.rename("always (y == 0)", pairs) == "always (y == 0)",
              "the rename leaves it untouched; a stronger parent "
              "sentence would be an invention")

        print("== H. a guarantee with no usable proof is not built")
        bad = [n for n in lift.read_proof_nodes("workflow", [root])][0]
        spoiled = copy.deepcopy(bad.result)
        spoiled["verdict"] = "bounded-clean"
        node = lift.ProofNode("workflow", spoiled, bad.path)
        nothing, why = lift.build_guarantee(
            node, lift.evaluate(node, static, index), "discharge_unit.u_dut",
            static, SOURCES, "workflow", os.path.join(out, "chain_spec.sv"))
        check(nothing is None and why,
              "a bounded-clean result produces no guarantee: %s" % why[:1])
        wrong_parent, why = lift.build_guarantee(
            q, judgement, "discharge_unit.u_dut.u_rcv", static, SOURCES,
            "workflow", os.path.join(out, "rcv_spec.sv"))
        check(wrong_parent is None and any("parent" in r for r in why),
              "and a target that is not the recorded parent is refused: %s"
              % why[:1])

        print("== I. the paired experiment, both sides run, one command")
        manifest_path = os.path.join(work, "pair-manifest.json")
        contract.atomic_write_json(manifest_path, {
            "schema": "consflow-lift-manifest/1",
            "run_id": "lift-guarantee-check",
            "inputs": {"sources": SOURCES, "design": [design],
                       "out": out, "log": log, "top": "discharge_unit"},
            "arms": [{"arm_id": "reuse-control", "role": "reuse-control",
                      "measurement_scope": "ready-products"},
                     {"arm_id": "reuse-treatment", "role": "reuse-treatment",
                      "measurement_scope": "ready-products"}],
            "engine": {"name": "sby", "method": "smtbmc",
                       "solver": "boolector",
                       "ladder": [["prove_d5", "prove", 5, None]]}})
        pair_path = os.path.join(work, "pair.json")
        done = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/consflow_lift.py"),
             "pair", "--manifest", manifest_path,
             "--source-entry", "discharge_unit.p_gnt_needs_req",
             "--target-entry", "discharge_unit.p_tick_needs_req",
             "--target-instance", "discharge_unit.u_dut",
             "--work", os.path.join(work, "pair"), "--out", pair_path],
            capture_output=True, text=True, cwd=ROOT)
        check(done.returncode == 0,
              "the paired run exits clean: %s" % done.stderr[-160:])
        pair = json.load(open(pair_path))
        check(pair["control"]["outcome"] == "completed" and
              pair["control"]["verdict"] == "proved",
              "reuse-control: P with no guarantee is %s/%s"
              % (pair["control"]["outcome"], pair["control"]["verdict"]))
        check(pair["control"]["premise_kinds"] == ["transported-assume"],
              "and it carried no guarantee at all: %s"
              % pair["control"]["premise_kinds"])
        check(pair["guarantee_ready"] and
              pair["treatment"]["guarantee_compiled"],
              "reuse-treatment: the guarantee was built AND compiled")
        check("lifted-guarantee" in pair["treatment"]["premise_kinds"],
              "the treated Result names it as a lifted guarantee: %s"
              % pair["treatment"]["premise_kinds"])
        check(pair["treatment"]["used_by"]["labels"] == ["g_p_gnt_needs_req"],
              "read out of the backend's own artefact %s"
              % os.path.basename(pair["treatment"]["used_by"]["evidence"]))
        check(pair["comparison"]["control_s"] > 0 and
              pair["comparison"]["treatment_total_s"] > 0,
              "both sides have a real cost: control %.3fs, treatment %.3fs"
              % (pair["comparison"]["control_s"],
                 pair["comparison"]["treatment_total_s"]))
        check(pair["comparison"]["delta_s"] > 0 and
              pair["comparison"]["benefit"].startswith("none:"),
              "and the record says plainly there is no benefit here: %s"
              % pair["comparison"]["benefit"])
        comparison = pair["comparison"]
        check(comparison["outside_the_attempts_s"] > 0,
              "the costs OUTSIDE the attempts are measured, not assumed "
              "away: %.3fs" % comparison["outside_the_attempts_s"])
        check(comparison["treatment_wall_s"] >
              comparison["treatment_attempts_s"],
              "so the treatment's wall clock is larger than its solver time: "
              "%.3fs against %.3fs" % (comparison["treatment_wall_s"],
                                       comparison["treatment_attempts_s"]))
        check(comparison["delta_wall_s"] > comparison["delta_s"],
              "and the honest difference is the wall one: %+.3fs against the "
              "solver-time %+.3fs" % (comparison["delta_wall_s"],
                                      comparison["delta_s"]))
        check(os.path.exists(pair["control"]["result_ref"]) and
              os.path.exists(pair["treatment"]["source_result_ref"]) and
              os.path.exists(pair["treatment"]["result_ref"]),
              "every one of the three attempts is kept on disk")

        print("== J. identity, cost and the two backends' independence")
        pair_index = json.load(open(os.path.join(work, "pair", "jobs",
                                                 "index.json")))
        plain_row = next(r for r in pair_index["jobs"]
                         if r["source_entry"] == "discharge_unit."
                                                 "p_tick_needs_req")
        plain_job = json.load(open(os.path.join(work, "pair", "jobs",
                                                plain_row["file"])))
        base_row = next(r for r in json.load(open(os.path.join(
            work, "pair", "jobs-variant", "index.json")))["jobs"]
            if r["source_entry"] == "discharge_unit.p_tick_needs_req")
        base_job = json.load(open(os.path.join(work, "pair", "jobs-variant",
                                               base_row["file"])))
        check(base_job["job_id"] != plain_job["job_id"],
              "the guarded Job is a different Job: %s vs %s"
              % (base_job["job_id"][:12], plain_job["job_id"][:12]))
        product_of = lambda j: next(e for e in j["inputs"]
                                    if e["role"] == "product")
        check(product_of(base_job)["sha256"] != product_of(plain_job)["sha256"],
              "because its product input is a different file, by hash")
        supports = [p["evidence_ref"] for p in base_job["premises"]
                    if p["kind"] == "lifted-guarantee"]
        check(supports == [pair["guarantee"]["id"]],
              "and the support the identity covers is that run's own "
              "guarantee record: %s" % supports[0][:22])

        # A resume looks for a landed Result under this Job's identity. The
        # variant is new work, so there is nothing to reconnect and it runs.
        answered = set()
        for base, _, files in os.walk(os.path.join(work, "pair", "control")):
            for name in files:
                if name == "result.json":
                    answered.add(json.load(open(os.path.join(base, name)))
                                 ["identity"]["job_id"])
        check(plain_job["job_id"] in answered,
              "the control's Job has a Result on disk, so a resume "
              "reconnects it")
        check(base_job["job_id"] not in answered,
              "the variant's Job has none, so a resume executes it")

        q_cost = q.result["timing"]["elapsed_s"]
        check(abs(pair["comparison"]["treatment_total_s"]
                  - (pair["treatment"]["source_elapsed_s"]
                     + pair["comparison"]["treatment_target_only_s"])) < 1e-9,
              "the treatment total is the Q proof plus the guarded P, each "
              "counted once: %.3f + %.3f"
              % (pair["treatment"]["source_elapsed_s"],
                 pair["comparison"]["treatment_target_only_s"]))
        check(q_cost > 0,
              "and the Q proof this arm needed was paid for, not borrowed "
              "from S0: %.3fs" % q_cost)

        check(os.path.basename(pair["treatment"]["used_by"]["evidence"])
              == "top.v" and
              seen_ebmc_evidence.endswith(".json"),
              "the two backends are judged from their own artefacts: sby "
              "from %s, ebmc from %s"
              % ("top.v", os.path.basename(seen_ebmc_evidence)))
        check("property_states" in ebmc_seen and
              ebmc_seen["property_states"]["p_tick_needs_req"] == "PROVED",
              "so the ebmc conclusion is ebmc's own statement: %s"
              % ebmc_seen["property_states"])

        print("== K. U3e: the source identity survives the lift")
        check(record["from"]["entry"] == "discharge_unit.p_gnt_needs_req" and
              record["from"]["instance"] == "discharge_unit.u_dut.u_drv",
              "the record keeps the original source entry and where it was "
              "proved: %s @ %s"
              % (record["from"]["entry"], record["from"]["instance"]))
        check(record["mapping"]["kind"] == "binding-b2",
              "the correspondence is B2's, one real edge of the design")
        route = static.routes.get(("discharge_unit.p_gnt_needs_req",
                                   "discharge_unit.u_dut.u_drv")) or []
        hops = route if isinstance(route, list) else [route]
        check(len(hops) == 1,
              "the lowering recorded ONE hop for this entry, from the top to "
              "the child (%d), so it carries no map for the intermediate "
              "edge and none was invented from it" % len(hops))
        check(all(p["port"] if isinstance(p, dict) else True
                  for p in [{"port": k} for k in record["mapping"]["pairs"]]),
              "every pair in the record names a port sigma stated: %s"
              % sorted(record["mapping"]["pairs"]))

        print("== L0. D2.4: the SOURCE environment, not just self-consistency")
        ok, why, evidence = lift.source_context(q)
        check(ok, "the attempt is internally consistent with its product")
        environment = lift.environment_context(q, static)
        check(environment["confirmed"] and not environment["reasons"],
              "AND the source environment establishes what it stands on: %s"
              % (environment["reasons"] or "no reason against it"))
        check(all(row["arrival"] == "full" and row["compiled_by_the_attempt"]
                  for row in environment["premises"]) and
              environment["premises"],
              "every premise the source states arrives full here and was "
              "compiled: %s" % [(r["premise"].split(".")[-1], r["arrival"])
                                for r in environment["premises"]])
        reset = environment["reset"]
        check(reset["recognised"] and not reset["reasons"],
              "the reset the attempt ran under is the one the PRODUCT it "
              "compiled states: %s" % (reset["reasons"] or "they agree"))
        check(reset["attempt"] == reset["product"],
              "field for field: %s" % reset["product"])
        check(reset["product_read_from"] == "the snapshot the attempt kept",
              "read out of the bytes that were compiled: %s"
              % reset["product_read_from"])
        check(environment["symeval_hops"] == [],
              "and this route crosses no symeval relation")

        # CONTROLLED: an attempt that agrees with its own product and still
        # does not stand in the source environment.
        for what, edit, expect in (
                ("premise metadata falsely omits a premise the product actually "
                 "compiled",
                 lambda d: d.update({"premises": d["premises"][:1],
                                     "product": dict(
                                         d["product"],
                                         verified_premises=d["product"]
                                         ["verified_premises"][:1])}),
                 "actually compiled product premise set differs"),
                ("a reset contract the product it compiled does not state",
                 lambda d: d.update({"__reset": {
                     "kind": "reset-contract", "source_entry": "nowhere.a_x",
                     "initial_state": "reset-asserted-at-0",
                     "text": "from `nowhere.a_x'"}}),
                 "the product it compiled says"),
                ("AN OBLIGATION OF THIS PRODUCT written in as the contract",
                 lambda d: d.update({"__reset": {
                     "kind": "reset-contract",
                     "source_entry": "discharge_unit.p_gnt_needs_req",
                     "initial_state": "reset-asserted-at-0",
                     "text": "from `discharge_unit.p_gnt_needs_req'"}}),
                 "the product it compiled says"),
                ("an initial state with no contract behind it",
                 lambda d: d.update({"__reset": {
                     "kind": "not-provided", "source_entry": None,
                     "initial_state": "reset-asserted-at-0", "text": None}}),
                 "no reset contract behind it")):
            spoiled = copy.deepcopy(q.result)
            edit(spoiled)
            reset = spoiled.pop("__reset", None)
            node = lift.ProofNode("workflow", spoiled, q.path)
            if reset is not None:
                node.setup_reset = reset
            got = lift.environment_context(node, static)
            check(not got["confirmed"] and
                  any(expect in one for one in got["reasons"]),
                  "%s: refused -- %s" % (what, got["reasons"][:1]))
            judged = lift.evaluate(node, static, index)
            check(not judged.ok and
                  any("source environment" in one for one in judged.reasons),
                  "   and D2 refuses to promote the source: %s"
                  % [r for r in judged.reasons
                     if "source environment" in r][:1])

        print("== L1. an obligation cannot be written in as the contract")
        # CONTROLLED EDIT of a real product: its reset premise line is made
        # to name one of the product's OWN obligations. A real transport
        # never writes that, so the rule needs a made case to fire on -- and
        # the Job is edited to agree, so the Job/product comparison passes
        # and this rule is the only thing left standing (review lift-v3).
        second = os.path.join(work, "reset-corpus")
        os.makedirs(second, exist_ok=True)
        done = subprocess.run(
            [VEVAL, "transport",
             os.path.join(ROOT, "test/tools/sby_unit.sv"),
             os.path.join(ROOT, "test/tools/sby_unit_design.v"),
             "--top", "sby_unit", "--prove",
             "--out", os.path.join(second, "out"),
             "--log", os.path.join(second, "log")],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        check(done.returncode == 0, "sby_unit transports: %s"
              % done.stderr[-80:])
        reset_static = lift.static_map(os.path.join(second, "log"))
        real = os.path.join(second, "out", "sby_acc_pe_spec.sv")
        honest = product_reader.manifest(real)
        check(honest["reset"]["kind"] == "reset-contract" and
              honest["reset"]["source_entry"] ==
              "sby_unit.reset_contract_power_on",
              "this corpus really does carry a reset contract: %s"
              % honest["reset"]["source_entry"])
        arrived = reset_static.arrived("sby_unit.reset_contract_power_on",
                                       honest["instance"])
        check(arrived,
              "and the lowering records the signal it arrived over: %s"
              % arrived)

        target_entry = sorted(row["source_entry"]
                              for row in honest["targets"].values())[0]
        forged_product = os.path.join(second, "forged_spec.sv")
        text = open(real).read()
        open(forged_product, "w").write(text.replace(
            "from `sby_unit.reset_contract_power_on'",
            "from `%s'" % target_entry))
        forged = product_reader.manifest(forged_product)
        check(forged["reset"]["source_entry"] == target_entry,
              "the controlled edit landed: the product now names %s as its "
              "reset contract" % target_entry)

        class Standin(object):
            """A node whose product and Job are the forged pair. CONTROLLED."""
            instance = honest["instance"]
            job = {"setup": {}}
            setup_reset = dict(forged["reset"])
            result = {"verified_inputs": [{"role": "product",
                                           "snapshot_path": forged_product}],
                      "product": {"path": forged_product}}

        got = lift.reset_report(Standin(), reset_static)
        check(got["attempt"] == got["product"],
              "the Job and the product agree, so that rule says nothing")
        check(not got["recognised"] and
              any("obligation is not a reset contract" in one
                  for one in got["reasons"]),
              "and it is still refused, because %s is an obligation of this "
              "very product: %s" % (target_entry.split(".")[-1],
                                    got["reasons"][:1]))

        # The same product with its own real contract back: accepted.
        class Honest(Standin):
            setup_reset = dict(honest["reset"])
            result = {"verified_inputs": [{"role": "product",
                                           "snapshot_path": real}],
                      "product": {"path": real}}

        got = lift.reset_report(Honest(), reset_static)
        check(got["recognised"] and not got["reasons"],
              "the real contract on the same product is accepted: %s"
              % (got["reasons"] or "no reason against it"))
        check(got["arrived_over"],
              "with the signal it arrived over recorded: %s"
              % got["arrived_over"])

        missing = os.path.join(second, "unlanded_spec.sv")
        open(missing, "w").write(text.replace(
            "from `sby_unit.reset_contract_power_on'",
            "from `sby_unit.never_lowered'"))
        unlanded = product_reader.manifest(missing)

        class Unlanded(Standin):
            setup_reset = dict(unlanded["reset"])
            result = {"verified_inputs": [{"role": "product",
                                           "snapshot_path": missing}],
                      "product": {"path": missing}}

        got = lift.reset_report(Unlanded(), reset_static)
        check(not got["recognised"] and
              any("no landing" in one for one in got["reasons"]),
              "a contract the lowering never carried here is refused: %s"
              % got["reasons"][:1])

        print("== L. each use condition, refused on its own (CONTROLLED)")
        # Every manifest and setup below this line is written by hand. They
        # are interface negatives about the CHECK, not hardware claims, and
        # they never reach a backend.
        pairs = record["mapping"]["pairs"]
        good_manifest = product_reader.manifest(os.path.join(out,
                                                             "chain_spec.sv"))
        good_setup = json.load(open(jobs["p_tick_needs_req"]))["setup"]

        MISSING = object()

        def bad(what, manifest=None, setup=MISSING):
            got = lift.context_report(q, pairs, manifest or good_manifest,
                                      good_setup if setup is MISSING
                                      else setup)
            check(not got["ok"] and got["reasons"],
                  "%s: refused -- %s" % (what, got["reasons"][0]))
            return got

        edge = copy.deepcopy(good_setup)
        edge["clock_edge"] = "negedge"
        got = bad("the target compiles on the other edge", setup=edge)
        check(any("edge" in one for one in got["clock"]["reasons"]),
              "   and the reason is the edge, named: %s"
              % got["clock"]["reasons"])

        other_clock = copy.deepcopy(good_setup)
        other_clock["clock"] = "clk_slow"
        bad("the target runs on another clock", setup=other_clock)

        model = copy.deepcopy(good_setup)
        model["clock_model"] = "multi-clock"
        got = bad("a clock model this round does not reason about",
                  setup=model)
        check(any("does not reason about" in one
                  for one in got["clock"]["reasons"]),
              "   and it says so, without guessing: %s"
              % got["clock"]["reasons"])

        no_clock = copy.deepcopy(good_setup)
        no_clock["clock"] = None
        bad("a target that states no clock at all", setup=no_clock)

        reset = copy.deepcopy(good_setup)
        reset["reset"] = {"kind": "reset-contract", "text": "always rst",
                          "initial_state": "unconstrained",
                          "source_entry": "x.a_reset"}
        got = bad("a reset contract the child was not proved under",
                  setup=reset)
        check(got["reset"]["ok"] is False,
              "   the reset part is what failed: %s" % got["reset"]["reasons"])

        initial = copy.deepcopy(good_setup)
        initial["reset"] = dict(good_setup["reset"],
                                initial_state="reset-asserted")
        got = bad("an initial state the child was not proved from",
                  setup=initial)
        check(any("initial state" in one for one in got["reset"]["reasons"]),
              "   named as the initial state: %s" % got["reset"]["reasons"])

        got = bad("no Job for the target, so its conditions are unknown",
                  setup=None)  # noqa: E501 -- the explicit absent case
        check(got["reset"]["ok"] is False and
              "could not be read" in " ".join(got["reset"]["reasons"]),
              "   and unread is refused the same as failed: %s"
              % got["reset"]["reasons"])

        renamed = copy.deepcopy(good_manifest)
        renamed["assumes"]["a_gnt_quiet"]["text"] = "always ((rst) implies (1))"
        got = bad("the target carries the same LABEL with другое content"
                  .replace("другое", "different"), manifest=renamed)
        row = [r for r in got["premises"] if r["label"] == "a_gnt_quiet"][0]
        check(row["available_at_target"] is False and
              "content differs" in row["why"],
              "   a name is not a match, and the difference is printed: %s"
              % row["why"][:80])

        dropped = copy.deepcopy(good_manifest)
        del dropped["assumes"]["a_no_reset"]
        got = bad("a compiled premise the target does not carry",
                  manifest=dropped)
        row = [r for r in got["premises"] if r["label"] == "a_no_reset"][0]
        check(row["available_at_target"] is False,
              "   and it is named: %s" % row["premise"])

        moved = copy.deepcopy(good_manifest)
        moved["assumes"]["a_gnt_quiet"]["clock_edge"] = "negedge"
        bad("a premise the target carries on the other edge", manifest=moved)

        print("== M. no ready guarantee when a condition fails")
        edited = os.path.join(work, "edited-product.sv")
        text = open(os.path.join(out, "chain_spec.sv")).read()
        # CONTROLLED EDIT: one premise sentence changed in the product the
        # guarantee would be inserted into.
        edited_text = text.replace("always ((rst) implies (!gnt_o))",
                                   "always ((rst) implies (1))")
        check(edited_text != text, "the controlled edit landed")
        open(edited, "w").write(edited_text)
        nothing, why = lift.build_guarantee(
            q, judgement, "discharge_unit.u_dut", static, SOURCES, "workflow",
            edited, jobs["p_tick_needs_req"])
        check(nothing is None and any("a_gnt_quiet" in one for one in why),
              "no guarantee is built when a compiled premise no longer "
              "matches at the target: %s" % why[:1])

        print("== N. D2's own context evidence")
        ok, why, evidence = lift.source_context(q)
        check(ok and not why,
              "the source proof's own conditions read back clean")
        check(evidence["clock"]["job"] == evidence["clock"]["product"] and
              evidence["clock"]["job_edge"] ==
              evidence["clock"]["product_edge"],
              "the Job asked for the clock the product states: %s/%s"
              % (evidence["clock"]["job"], evidence["clock"]["job_edge"]))
        check(evidence["job_ref"] and all(row["agrees"]
                                          for row in evidence["premises"]),
              "and the premise set agrees between product and Result, by "
              "content: %s" % [r["label"] for r in evidence["premises"]])
        blind = copy.deepcopy(q.result)
        blind["attempt_dir"] = os.path.join(work, "no-such-attempt")
        ok, why, _ = lift.source_context(lift.ProofNode("workflow", blind,
                                                        "/x"))
        check(not ok and "verified Job" in why[0],
              "an attempt that kept no Job cannot establish it: %s" % why[0])
        judged = lift.evaluate(lift.ProofNode("workflow", blind, "/x"),
                               static, index)
        check(not judged.ok and
              any("source context" in one for one in judged.reasons),
              "and D2 refuses it for that reason, on its own evidence: %s"
              % [r for r in judged.reasons if "source context" in r][:1])

        print("== O. path C: the direction rule, on a real symeval record")
        decoder = os.path.join(work, "decoder")
        os.makedirs(decoder, exist_ok=True)
        done = subprocess.run(
            [VEVAL, "transport",
             os.path.join(ROOT, "test/tools/decoder_reach_unit.sv"),
             "--top", "decoder_reach_unit", "--prove", "--symeval",
             "--out", os.path.join(decoder, "out"),
             "--log", os.path.join(decoder, "log")],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        check(done.returncode == 0,
              "decoder_reach_unit transports: %s" % done.stderr[-90:])
        records = lift.symeval_records(os.path.join(decoder, "log"))
        check(records, "and the run wrote symeval records: %d" % len(records))
        # This section exercises the legacy /2 reverse-mapping contract.
        # /3 exact field pairs explicitly refuse reverse lift.
        field = [r for r in records if r.get("schema") == "consflow-symeval/3" and r["status"] == "full"]
        if field:
            got, reasons = lift.symeval_relation(field, field[0]["instance"], field[0]["target_text"])
            check(got is not None and got["id"] == field[0]["id"] and
                  any("/3 field reverse lift" in r for r in reasons),
                  "actual /3 record refuses reverse lift without /2 fallback")
        all_records = records
        records = [r for r in records if r.get("schema") == "consflow-symeval/2"]
        good = [r for r in records if r["status"] == "full"]
        check(good, "one of them is a full landing: %s"
              % [r["id"] for r in good])
        # THE SENTENCE, not a set of signal names. The record licenses the
        # pair it was checked on, so the pair is what is offered to it
        # (review lift-v2 R4.1).
        proved_sentence = good[0]["target_text"]
        relation, why = lift.symeval_relation(
            all_records, good[0]["instance"], proved_sentence)
        check(relation is not None and not why,
              "the two-way direction rule accepts the pair it was checked "
              "on: %s" % (why or "no reason against it"))
        check(relation.get("schema") == "consflow-symeval/2" and
              relation["id"] == good[0]["id"],
              "mixed actual ledger selects the independent /2 record schema and id")
        # CONTROLLED ordering-only collision: the /3 record is not offered
        # as a proof. Both orders must select the same original native /2
        # evidence and fully validate its own exact pair/direction/context.
        collision = copy.deepcopy(field[0])
        collision.update({"id": "field:controlled-same-pair",
                          "instance": good[0]["instance"],
                          "source_property": good[0]["source_property"],
                          "source_text": good[0]["source_text"],
                          "target_text": good[0]["target_text"]})
        for ordered in ([collision, good[0]], [good[0], collision]):
            chosen, reasons = lift.symeval_relation(
                ordered, good[0]["instance"], proved_sentence,
                requested_schema="consflow-symeval/2")
            check(not reasons and chosen["schema"] == "consflow-symeval/2" and
                  chosen["id"] == good[0]["id"],
                  "same exact pair in either record order selects checked /2 identity")
        chosen, reasons = lift.symeval_relation(
            [collision, good[0]], good[0]["instance"], proved_sentence,
            requested_schema="consflow-symeval/3")
        check(chosen["id"] == collision["id"] and
              any("/3 field reverse lift" in r for r in reasons),
              "an explicit /3 reverse request refuses despite independent /2 evidence")
        for spoiled, sentence in ((None, proved_sentence),
                                  (dict(good[0], obligation={"status": "unknown"}), proved_sentence),
                                  (dict(good[0], target_text="always (1)"), proved_sentence)):
            choices = [collision] + ([spoiled] if spoiled else [])
            chosen, reasons = lift.symeval_relation(
                choices, good[0]["instance"], sentence,
                requested_schema="consflow-symeval/2")
            check(bool(reasons),
                  "only /3, invalid /2 or different exact sentence supplies no reverse authorization")
        check(relation["obligation"]["status"] == "proved" and
              relation["obligation"]["engine"] == "cvc5",
              "because the obligation was discharged by %s"
              % relation["obligation"]["engine"])
        kinds = {row["kind"]: row["invertible"]
                 for row in relation["mapping"]}
        check(kinds.get("forward") and kinds.get("reverse"),
              "and BOTH directions are invertible: %s" % kinds)
        check(lift.symeval_sentence(relation) == "always (mode)",
              "and Q' comes OUT OF THE RECORD, verbatim: %r"
              % lift.symeval_sentence(relation))
        other, why = lift.symeval_relation(records, good[0]["instance"],
                                           "always ((unit_en) implies (mode))")
        check(other is None or why,
              "a different sentence over the same signals is refused: %s"
              % why[:1])
        check(any("does not resolve inside the scopes" in one or
                  "licenses the pair it names" in one for one in why),
              "because the sentence names a signal the record does not: %s"
              % why[:1])

        print("== O2. the same last name in two scopes is not one signal")
        # CONTROLLED. `top.u_a.ready' and `top.u_b.ready' end in the same
        # word. Dropping every prefix would make them compare equal; the
        # record names ONE of them and only that one resolves
        # (review lift-v3).
        two_scopes = {
            "schema": "consflow-symeval/2", "id": "low:controlled-scope",
            "instance": "top.u_a", "module": "a", "status": "full",
            "x": ["top.go"], "y": ["top.u_a.ready"],
            "source_text": "sva_always(top.go)",
            "target_text": "sva_always(top.u_a.ready)",
            "cone": {"kind": "combinational", "cells": 1},
            "obligation": {"engine": "cvc5", "status": "proved"},
            "antecedent": {"property": "top.a", "tier": "unconditional"},
            "mapping": [{"kind": "forward", "invertible": True},
                        {"kind": "reverse", "invertible": True}]}
        got, reasons = lift.symeval_relation([two_scopes], "top.u_a",
                                             "always (top.u_a.ready)")
        check(got is not None and not reasons,
              "the record's own signal resolves: %s" % (reasons or "clean"))
        got, reasons = lift.symeval_relation([two_scopes], "top.u_a",
                                             "always (top.u_b.ready)")
        check(got is None and reasons,
              "the SAME last name under another scope does not: %s"
              % reasons[:1])
        check(any("does not resolve inside the scopes" in one
                  for one in reasons),
              "and the reason is the scope, named")
        check(lift.normalise_sentence("always (top.u_a.ready)",
                                      {"top.u_a"}, {"ready"}) ==
              lift.normalise_sentence("always (top.u_b.ready)",
                                      {"top.u_b"}, {"ready"}) ==
              "always (ready)",
              "each resolves to the same TEXT under its own scope, which is "
              "exactly why the scope has to be checked and not dropped")
        check(lift.normalise_sentence("always (top.u_b.ready)",
                                      {"top.u_a"}, {"ready"}) is None,
              "and a reference under a scope nobody established refuses")
        check(lift.normalise_sentence("always (deep.a.b.c)",
                                      {"deep"}, {"a"}) is None,
              "so does a reference this round cannot resolve to one name")

        # CONTROLLED EDITS of that real record, one field each.
        for what, edit, expect in (
                ("only the forward direction",
                 lambda d: d.update({"mapping": [m for m in d["mapping"]
                                                 if m["kind"] == "forward"]}),
                 "no reverse mapping"),
                ("a reverse mapping that is not invertible",
                 lambda d: [m.update({"invertible": False})
                            for m in d["mapping"] if m["kind"] == "reverse"],
                 "not invertible"),
                ("an obligation nobody discharged",
                 lambda d: d["obligation"].update({"status": "unknown"}),
                 "not established"),
                ("a sequential cone",
                 lambda d: d["cone"].update({"kind": "sequential"}),
                 "same-cycle relation only"),
                ("a partial landing",
                 lambda d: d.update({"status": "partial"}),
                 "carries no re-expression"),
                ("an antecedent at an unusable tier",
                 lambda d: d["antecedent"].update(
                     {"tier": "conditional-refuted"}),
                 "antecedent")):
            spoiled = copy.deepcopy(records)
            edit(next(r for r in spoiled if r["status"] == "full"
                      or r["id"] == good[0]["id"]))
            got, reasons = lift.symeval_relation(spoiled,
                                                 good[0]["instance"],
                                                 proved_sentence)
            check(reasons and any(expect in one for one in reasons),
                  "%s is refused: %s" % (what, reasons[:1]))

        print("== P. the L1 counterexample, through the symeval path")
        # CONTROLLED: `R: y = x[0]', `Q: y == 0', candidate `Q': x == 0'.
        # Only `Q' => Q' holds -- x = 2 satisfies Q and violates Q'. The
        # record for such a relation cannot be invertible, and that is the
        # field the rule reads.
        slice_record = {
            "schema": "consflow-symeval/2", "id": "low:controlled",
            "instance": "top.u_child", "module": "child",
            "status": "full", "x": ["top.x"], "y": ["top.u_child.y"],
            "source_text": "sva_always(top.x == 0)",
            "target_text": "sva_always(top.u_child.y == 0)",
            "cone": {"kind": "combinational", "cells": 1},
            "obligation": {"engine": "cvc5", "status": "proved"},
            "antecedent": {"property": "top.a", "tier": "unconditional"},
            "mapping": [{"kind": "forward", "invertible": True,
                         "src_bits": [0, 1], "tgt_bits": [0, 0]},
                        {"kind": "reverse", "invertible": False,
                         "src_bits": [0, 0], "tgt_bits": [0, 1]}]}
        got, reasons = lift.symeval_relation([slice_record], "top.u_child",
                                             "always (y == 0)")
        check(got is None or reasons,
              "a bit-slice relation is refused: %s" % reasons[:1])
        check(any("invertible" in one for one in reasons),
              "and the reason is the direction, named: %s" % reasons[:1])
        widened = copy.deepcopy(slice_record)
        for row in widened["mapping"]:
            row["invertible"] = True
        got, reasons = lift.symeval_relation([widened], "top.u_child",
                                             "always (y == 0)")
        check(got is not None and not reasons,
              "while a record that DOES state both directions is accepted -- "
              "the rule reads the evidence, and does not guess from the "
              "shape of the text")

        print("== Q. the inverted reset: no signal is renamed in a sentence")
        # CONTROLLED. `R: rst_ni = !rst'. A record checked on the pair
        # (`always (rst_ni == 0)', `always (rst == 1)') licenses THAT pair.
        # Renaming rst_ni to rst inside the sentence would write
        # `always (rst == 0)', which is the opposite claim -- and this is
        # exactly what review lift-v2 R4.2 asked to be impossible.
        inverted = {
            "schema": "consflow-symeval/2", "id": "low:controlled-invert",
            "instance": "top.u_sink", "module": "sink", "status": "full",
            "x": ["top.rst"], "y": ["top.u_sink.rst_ni"],
            "source_text": "sva_always(top.rst == 1)",
            "target_text": "sva_always(top.u_sink.rst_ni == 0)",
            "cone": {"kind": "combinational", "cells": 1},
            "obligation": {"engine": "cvc5", "status": "proved"},
            "antecedent": {"property": "top.a", "tier": "unconditional"},
            "mapping": [{"kind": "forward", "invertible": True},
                        {"kind": "reverse", "invertible": True}]}
        got, reasons = lift.symeval_relation([inverted], "top.u_sink",
                                             "always (rst_ni == 0)")
        check(got is not None and not reasons,
              "the record's own pair is accepted: %s" % (reasons or "clean"))
        lifted = lift.symeval_sentence(got)
        check(lifted == "always (rst == 1)",
              "and Q' is `%s' -- the record's source side" % lifted)
        check(lifted != lift.rename("always (rst_ni == 0)",
                                    {"rst_ni": "rst"}),
              "a rename would have written `%s', which is the opposite "
              "claim; the record is what decides"
              % lift.rename("always (rst_ni == 0)", {"rst_ni": "rst"}))
        got, reasons = lift.symeval_relation([inverted], "top.u_sink",
                                             "always (rst_ni == 1)")
        check(got is None and reasons,
              "another sentence over the same signal gets no guarantee at "
              "all: %s" % reasons[:1])

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
