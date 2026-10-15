#!/usr/bin/env python3
"""Trace/2: facts, the sampling relation, and consumability -- A7 (R7).

R7: wave 1 returned `posedge <clk>' whenever the clock was 1 at every
recorded step.  That is a statement about values at points, not about an
edge; it never read the Job's own `clock_edge', so a negedge Job came back
marked posedge; and `liftable: true' followed from it.

Here a sampling relation needs three pieces of evidence and each is recorded:
the Job's declared edge, the solved model's own `yosys-smt2-clock' line, and
the VCD matching the producer's documented convention.  The positive case is
one REAL single-clock sby counterexample, checked value by value against the
raw VCD.  Every negative case is a controlled edit of that same real
material, labelled where it is made: none of them is a new hardware case.

    python3 test/tools/adapter_trace_check.py
"""

import copy
import json
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "scripts"))

import consflow_contract as contract              # noqa: E402
from adapter_common import (EBMC, Report, adapt, generate,        # noqa: E402
                            retune, transport, VEVAL)
from engines import trace as tracer               # noqa: E402

report = Report()
check = report.check

# Every controlled file this check writes carries this line, so that nothing
# it produces can be mistaken for engine output or for a hardware case.
LABEL = ("TEST DATA, NOT A HARDWARE CASE: adapter_trace_check edited a copy "
         "of a real trace to check the reader's refusals.")


def raw_vcd(result):
    for entry in result["trace"]["raw"]:
        if entry["format"] == "vcd":
            return entry["path"]
    return None


def read_normalized(result):
    with open(result["trace"]["normalized"]) as handle:
        return json.load(handle)


def main():
    # This suite tests optional full trace export, not compact campaign retention.
    os.environ['CONSFLOW_RETAIN_DEBUG'] = '1'
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    if not os.path.exists(EBMC):
        raise SystemExit("no ebmc at %s" % EBMC)

    with tempfile.TemporaryDirectory() as work:
        out, log = transport(work, "sby", ["test/tools/sby_unit.sv",
                                           "test/tools/sby_unit_design.v"],
                             "sby_unit")
        jobs, _ = generate(work, "sby", out, log,
                           ["test/tools/sby_unit_design.v"],
                           ("--engine", "sby", "--timeout", "120",
                            "--whole-design", "sby_unit.u_dut"))
        job = jobs["p_stream_sets"]
        root = os.path.join(work, "root")
        path = retune(job, work, "t-real",
                      ladder=[["prove_d5", "prove", 5, None]])
        _, result = adapt(path, root)

        print("== A. the real counterexample, value by value against the VCD")
        check(result["verdict"] == "refuted",
              "the corpus still refutes p_stream_sets")
        check(result["trace"]["status"] == "normalized",
              "and the trace normalized")
        document = read_normalized(result)
        check(contract.validate_trace(document) == [],
              "the normalized trace satisfies %s" % contract.TRACE_SCHEMA)
        check(document["job_id"] == result["identity"]["job_id"] and
              document["attempt_id"] == result["identity"]["attempt_id"],
              "and binds to this job AND this attempt")
        check(document["source"]["sha256"] ==
              contract.sha256_file(raw_vcd(result)),
              "the raw VCD is referenced by content, not replaced")

        signals, frames = tracer.read_vcd(raw_vcd(result))
        steps, _ = tracer.vcd_steps(signals, frames)
        compared = 0
        for step, mine in zip(steps, document["steps"]):
            check_step = step["step"] == mine["step"]
            if not check_step:
                break
            for signal in document["signals"]:
                want = step["values"].get(signal["engine_id"])
                got = mine["values"].get(signal["engine_name"])
                if want is None:
                    continue
                if want != got:
                    check(False, "step %d, %s: VCD says %r, trace says %r"
                          % (step["step"], signal["engine_name"], want, got))
                    break
                compared += 1
            else:
                continue
            break
        check(compared > 0,
              "every value in the trace is the value the VCD carries: "
              "%d compared across %d step(s)" % (compared, len(steps)))
        check([s["step"] for s in document["steps"]] ==
              [s["step"] for s in steps],
              "and the engine's own step numbering is kept")

        print("== B. the sampling relation, with its three pieces of evidence")
        sampling = document["sampling"]
        check(sampling["status"] == "established",
              "a single-clock sby trace establishes a sampling relation")
        check("posedge clk" in (sampling["relation"] or ""),
              "which names the edge and the clock: %s" % sampling["relation"])
        check("smtio.py" in (sampling["rule"] or ""),
              "the rule cites the producer's own convention")
        check("NOT an observed RTL edge" in (sampling["rule"] or ""),
              "and says plainly that the half-cycle is a representation, not "
              "a measured edge")
        evidence = sampling["evidence"]
        check(evidence["job"]["clock_edge"] == "posedge" and
              evidence["job"]["clock_model"] == "single-declared-clock",
              "evidence 1: the Job's own declaration")
        check(evidence["smt2"] and evidence["smt2"]["edge"] == "posedge" and
              os.path.exists(evidence["smt2"]["path"]),
              "evidence 2: the solved model's `yosys-smt2-clock' line, with "
              "its file and line")
        check(evidence["waveform"]["agrees"] is True,
              "evidence 3: the waveform matches the convention -- %s"
              % evidence["waveform"]["detail"][:70])

        print("== C. roles come from declaration tables, not from names")
        by_role = {}
        for signal in document["signals"]:
            by_role.setdefault(signal["role"], []).append(signal)
        check(set(by_role) >= {"target", "boundary", "internal",
                               "encoding-gadget", "premise-witness"},
              "all five roles appear: %s" % sorted(by_role))
        for signal in by_role.get("encoding-gadget", []):
            check("wrapper.generated" in signal["role_source"],
                  "%s is a gadget because the wrapper builder declared it, "
                  "not because of its name" % signal["local_name"])
        for signal in by_role.get("premise-witness", []):
            check("premise_witnesses" in signal["role_source"],
                  "%s is a premise witness from the wrapper's own list"
                  % signal["local_name"])
        for signal in by_role.get("boundary", [])[:3]:
            check(signal["role_source"].startswith("declared as a port") or
                  "wrapper scope" in signal["role_source"],
                  "%s says where its boundary role came from"
                  % signal["local_name"])
        check(all(s["scalar"] is True or s["declared_range"] is not None
                  for s in by_role.get("boundary", []) +
                  by_role.get("target", [])),
              "every boundary/target vector has a declared range, or is a "
              "scalar")

        print("== D. all six consumability conditions, each with its evidence")
        conditions = document["liftable_conditions"]
        check(len(conditions) == 6, "six conditions: %s" % sorted(conditions))
        for name, row in sorted(conditions.items()):
            check(row["ok"] is True and row["evidence"],
                  "%s: true, because %s" % (name, row["evidence"][:64]))
        check(document["liftable"] is True,
              "and `liftable' is their conjunction")

        print("== E. the negative cases, from controlled edits of that trace")
        material = {"view": {"product": None},
                    "attempt_id": document["attempt_id"],
                    "record": os.path.join(result["attempt_dir"], "engine",
                                           "cell.json")}
        source = raw_vcd(result)
        real_job = json.load(open(path))

        def normalize_with(job, vcd=None, record=None):
            hand = dict(material)
            if record is not None:
                hand["record"] = record
            return tracer.normalize(job, {"format": "vcd",
                                          "path": vcd or source}, hand)

        negedge = copy.deepcopy(real_job)
        negedge["setup"]["clock_edge"] = "negedge"
        document2, why = normalize_with(negedge)
        check(document2 is not None and
              document2["sampling"]["status"] == "unknown",
              "a Job declaring negedge is NOT marked posedge (R7)")
        check(document2["liftable"] is False,
              "and the trace is not consumable")
        check(document2["sampling"]["evidence"]["smt2"]["edge"] == "posedge",
              "the model's own line still says posedge, which is what "
              "disagrees with the Job")
        check("model says" in document2["liftable_conditions"]
              ["sampling_relation_established"]["evidence"],
              "and the disagreement is what the condition reports")

        noclock = copy.deepcopy(real_job)
        noclock["setup"]["clock"] = None
        noclock["setup"]["clock_edge"] = "not-provided"
        document3, _ = normalize_with(noclock)
        check(document3["sampling"]["status"] == "unknown" and
              document3["liftable"] is False,
              "a Job with no clock gives sampling unknown and liftable false")

        multi = copy.deepcopy(real_job)
        multi["setup"]["clock_model"] = "multiple-declared-clocks"
        document4, _ = normalize_with(multi)
        check(document4["sampling"]["status"] == "unknown" and
              document4["liftable"] is False,
              "a waveform that agrees is not enough when the Job does not "
              "claim a single clock")
        check("clock_model" in document4["liftable_conditions"]
              ["sampling_relation_established"]["evidence"],
              "and the missing piece is named")

        # A copy of the real VCD with one clock sample flipped. Labelled in a
        # sidecar, since a VCD has no comment syntax the reader would keep.
        edited = os.path.join(work, "edited.vcd")
        shutil.copyfile(source, edited)
        with open(edited + ".README", "w") as handle:
            handle.write(LABEL + "\nOne `clk' sample was flipped to 0.\n")
        with open(source, errors="replace") as handle:
            text = handle.read()
        identifier = [i for i, s in signals.items()
                      if s["name"] == "clk" and len(s["scope"]) == 1][0]
        lines = text.splitlines()
        flipped = False
        seen = 0
        # A VCD writes a one-bit change either as `1<id>' or, when the
        # producer treats it as a vector, as `b1 <id>'. Yosys-SMTBMC writes
        # the second form, and a check that only knew the first would edit
        # nothing and then pass for the wrong reason.
        forms = {"1" + identifier: "0" + identifier,
                 "b1 " + identifier: "b0 " + identifier}
        for index, line in enumerate(lines):
            if line.strip() in forms:
                seen += 1
                if seen == 2:
                    lines[index] = forms[line.strip()]
                    flipped = True
                    break
        with open(edited, "w") as handle:
            handle.write("\n".join(lines) + "\n")
        check(flipped, "the edited copy really did change a clock sample")
        document5, _ = normalize_with(real_job, vcd=edited)
        check(document5["sampling"]["status"] == "unknown" and
              document5["liftable"] is False,
              "a clock sample that does not match the convention gives "
              "sampling unknown")
        check("clk" in (document5["liftable_conditions"]
                        ["sampling_relation_established"]["evidence"]),
              "and the evidence names the step it failed at")

        # The model's clock line removed from a copy of the rung directory.
        stage_work = document["sampling"]["evidence"]["smt2"]["path"]
        copied_root = os.path.join(work, "nomodel", "model")
        os.makedirs(copied_root, exist_ok=True)
        with open(stage_work, errors="replace") as handle:
            model_text = handle.read()
        with open(os.path.join(copied_root, "design_smt2.smt2"), "w") as handle:
            handle.write("; " + LABEL + "\n" +
                         "\n".join(line for line in model_text.splitlines()
                                   if "yosys-smt2-clock" not in line) + "\n")
        cell = json.load(open(material["record"]))
        cell["stages"][-1]["work_dir"] = os.path.join(work, "nomodel")
        stripped_record = os.path.join(work, "cell-nomodel.json")
        with open(stripped_record, "w") as handle:
            json.dump(cell, handle)
        document6, _ = normalize_with(real_job, record=stripped_record)
        check(document6["sampling"]["status"] == "unknown" and
              document6["liftable"] is False,
              "without the model's own clock line there is no relation")
        check("yosys-smt2-clock" in
              document6["liftable_conditions"]
              ["sampling_relation_established"]["evidence"],
              "and the missing evidence is named")

        print("== E2. a missing bit order blocks consumption on its own")
        # This corpus's boundary is all scalars, so the vector case is built
        # from the wrapper's real header with one range taken out. The trace
        # rule under test is `_conditions', driven directly.
        wrapper = cell["wrapper"]["path"]
        with open(wrapper, errors="replace") as handle:
            wrapper_text = handle.read()
        check("module " in wrapper_text, "the real wrapper header is readable")
        edited_wrapper = os.path.join(work, "top-norange.v")
        with open(edited_wrapper, "w") as handle:
            handle.write("// " + LABEL + "\n" +
                         wrapper_text.replace("input logic elem",
                                              "input logic [3:0] elem"))
        ports, header = tracer.declared_ports(edited_wrapper)
        check(ports.get("elem", {}).get("msb") == 3 and
              ports["elem"]["lsb"] == 0 and
              ports["elem"]["source"].startswith(edited_wrapper),
              "a declared range is read from the header with its file and line")
        check(ports["elem"]["scalar"] is False and
              ports["clk"]["scalar"] is True,
              "and a scalar port is a scalar, not a one-bit range")

        vector = {"engine_name": "top.bus", "engine_id": "v", "width": 4,
                  "scalar": False, "declared_range": None, "role": "boundary",
                  "local_name": "bus", "hierarchy": ["top"],
                  "original_type": "wire", "value_encoding": "binary",
                  "role_source": "declared as a port"}
        steps = [{"step": 0, "engine_time": 0.0, "values": {"top.bus": "0000"}}]
        conditions = tracer._conditions(
            [vector], steps, document["sampling"],
            [{"what": "bit-order", "which": "top.bus", "step": None,
              "reason": "no `[msb:lsb]' for this 4-bit signal"}],
            document["context"])
        failing = sorted(name for name, row in conditions.items()
                         if not row["ok"])
        check(failing == ["boundary_and_target_vectors_have_a_declared_range",
                          "no_unrecovered_item_touches_boundary_or_target"],
              "a boundary vector with no declared range fails exactly the two "
              "conditions about it: %s" % failing)
        check("top.bus" in
              conditions["boundary_and_target_vectors_have_a_declared_range"]
              ["evidence"],
              "and the evidence names the signal")
        ranged = dict(vector, declared_range={"msb": 3, "lsb": 0,
                                              "source": "top.v:4"})
        conditions = tracer._conditions([ranged], steps, document["sampling"],
                                        [], document["context"])
        check(all(row["ok"] for row in conditions.values()),
              "giving it its declaration back makes all six true again")

        print("== F0. actual EBMC vector trace range metadata")
        vout, vlog = transport(work, "vector", ["test/tools/adapter_trace_vector_unit.sv"],
                               "adapter_trace_vector_unit")
        vjobs, _ = generate(work, "vector", vout, vlog,
                            ["test/tools/adapter_trace_vector_unit.sv"],
                            ("--engine", "ebmc", "--timeout", "120",
                             "--whole-design", "adapter_trace_vector_unit.u_reg"))
        _, vresult = adapt(retune(vjobs["p_bad"], work, "trace-vector",
                                  method="bmc", solver="builtin",
                                  ladder=[["bmc_d2", "bmc", 2, None]]),
                            os.path.join(work, "vector-attempt"))
        check(vresult["verdict"] == "refuted" and
              vresult["trace"]["status"] == "normalized",
              "real false vector observation refutes and normalizes")
        vtrace = read_normalized(vresult)
        check(contract.validate_trace(vtrace) == [],
              "actual vector trace including declared_range validates")
        vectors = [row for row in vtrace["signals"]
                   if row["width"] == 8 and row["declared_range"] is not None]
        check(bool(vectors) and all(row["declared_range"]["msb"] == 7 and
                                   row["declared_range"]["lsb"] == 0 and
                                   row["declared_range"]["source"] for row in vectors),
              "actual EBMC 8-bit vectors preserve exact declaration endpoints/source")
        check(vtrace["sampling"]["status"] == "unknown" and not vtrace["liftable"],
              "vector format compatibility does not invent clock sampling")

        print("== F. ebmc: widths kept, sampling unknown, verdict unchanged")
        dout, dlog = transport(work, "dis", ["test/tools/discharge_unit.sv"],
                               "discharge_unit")
        djobs, _ = generate(work, "dis", dout, dlog,
                            ["test/tools/discharge_unit.sv"],
                            ("--engine", "ebmc", "--timeout", "120",
                             "--whole-design", "discharge_unit.u_dut"))
        droot = os.path.join(work, "droot")
        _, eresult = adapt(retune(djobs["p_gnt_holds"], work, "t-ebmc",
                                  method="bmc", solver="builtin",
                                  ladder=[["bmc_d5", "bmc", 5, None]]), droot)
        check(eresult["verdict"] == "refuted",
              "the ebmc counterexample is a real refutation")
        check(eresult["trace"]["status"] == "normalized",
              "and it normalized")
        etrace = read_normalized(eresult)
        check(contract.validate_trace(etrace) == [],
              "the ebmc trace satisfies %s" % contract.TRACE_SCHEMA)
        check(etrace["sampling"]["status"] == "unknown" and
              etrace["liftable"] is False,
              "with sampling unknown and liftable false: the format states "
              "no relation between a state index and a clock event")
        check(any(u["what"] == "timing" for u in etrace["unrecovered"]),
              "which is listed in unrecovered, not silently dropped")
        check(all(s["original_type"] is not None for s in etrace["signals"]),
              "every signal keeps ebmc's own type verbatim")
        check(all(s["value_encoding"] == "decimal" for s in etrace["signals"]),
              "and the values stay in the engine's own encoding")
        check(eresult["verdict"] == "refuted",
              "an unknown sampling relation did not change the verdict")

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
