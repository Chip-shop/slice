#!/usr/bin/env python3
"""Known answers for TRACE NORMALIZATION -- SPEC-engine-adapter S4, spec A4.

A4 is "from the normalized trace you can get back to the raw one and to the
local signals; what is missing is stated".  Both halves are checked here, and
the second is the one that decides whether the file is worth anything: a
normalizer that quietly fills a gap produces a counterexample the engine did
not produce, which is the one way a trace can lie.

FIVE SECTIONS.

  A  A4, on the real refutation of test/tools/sby_unit.sv: every value of
     every signal at every step equals what an INDEPENDENT read of the VCD
     gives, and every signal carries the engine name and id that read it.

  B  the sampling relation is ESTABLISHED, with the evidence recorded --
     never assumed. A lifting stage that lines the parent up against the
     wrong edge produces a trace about a cycle that did not happen.

  C  unknown and high-impedance bits survive. Neither engine left a free bit
     on these corpora, so this drives the reader on a small VCD written for
     the purpose. That file is a FORMAT fixture, not a hardware shape: it
     declares no RTL and Agent.md rule 5 is about the shapes known answers
     are computed from.

  D  the ebmc reader, on a real ebmc counterexample. It carries names and
     values and NOT widths or time, so the normalizer reports those as
     unrecovered with a reason and `liftable' is false -- rather than
     inventing a bit range or an edge.

  E  a trace that will not convert leaves the verdict alone (spec §3): the
     raw file and the engine's answer stand, `normalized' is null, and the
     reason says what stopped it.

USAGE
-----
    python3 test/tools/adapter_trace_check.py
    OSS_CAD_BIN=~/.local/oss-cad-suite/bin python3 test/tools/adapter_trace_check.py
"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
OSS = os.environ.get("OSS_CAD_BIN",
                     os.path.expanduser("~/.local/oss-cad-suite/bin"))
EBMC = os.path.join(ROOT, "third_party", "hw-cbmc", "src", "ebmc", "ebmc")
GENERATOR = os.path.join(ROOT, "scripts", "consflow_jobs.py")
ADAPTER = os.path.join(ROOT, "scripts", "engine_adapter.py")

sys.path.insert(0, os.path.join(ROOT, "scripts"))
from engines import trace as tracer                      # noqa: E402

passes = 0
failures = []


def check(ok, what):
    global passes
    if ok:
        passes += 1
        print("  ok   " + what)
    else:
        failures.append(what)
        print("  FAIL " + what)


def sby_refutation(work):
    """The real one: sby_unit's p_stream_sets, through Job -> adapter -> sby."""
    out, log = os.path.join(work, "out"), os.path.join(work, "log")
    subprocess.run(
        [VEVAL, "transport", os.path.join(ROOT, "test/tools/sby_unit.sv"),
         os.path.join(ROOT, "test/tools/sby_unit_design.v"),
         "--top", "sby_unit", "--out", out, "--log", log],
        check=True, capture_output=True, text=True, timeout=900, cwd=ROOT)
    jobs = os.path.join(work, "jobs")
    subprocess.run(
        [sys.executable, GENERATOR, "--out", out, "--log", log,
         "--design", os.path.join(ROOT, "test/tools/sby_unit_design.v"),
         "--work", os.path.join(work, "attempts"), "--jobs", jobs,
         "--engine", "sby", "--solver", "boolector",
         "--whole-design", "sby_unit.u_dut"],
        check=True, capture_output=True, text=True, timeout=300, cwd=ROOT)
    with open(os.path.join(jobs, "index.json")) as handle:
        index = json.load(handle)
    path = next(os.path.join(jobs, r["file"]) for r in index["jobs"]
                if r["label"] == "p_stream_sets"
                and r["instance"] == "sby_unit.u_dut.u_pe")
    done = subprocess.run(
        [sys.executable, ADAPTER, "run", "--job", path],
        capture_output=True, text=True, timeout=900, cwd=ROOT,
        env=dict(os.environ, OSS_CAD_BIN=OSS))
    if done.returncode != 0:
        raise SystemExit("adapter exited %d:\n%s" % (done.returncode,
                                                     done.stderr[-3000:]))
    with open(done.stdout.strip().split("\t")[-1]) as handle:
        result = json.load(handle)
    with open(path) as handle:
        job = json.load(handle)
    return job, result


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    if not os.path.exists(os.path.join(OSS, "sby")):
        raise SystemExit("no sby under %s -- this suite normalizes a REAL "
                         "counterexample and will not report a pass without "
                         "one. $OSS_CAD_BIN moves it." % OSS)
    if not os.path.exists(EBMC):
        raise SystemExit("no ebmc at %s -- section D needs a real ebmc "
                         "counterexample" % EBMC)

    with tempfile.TemporaryDirectory() as work:
        job, result = sby_refutation(work)
        check(result["verdict"] == "refuted",
              "the corpus still refutes p_stream_sets: %s" % result["verdict"])
        check(result["trace"]["normalized"] and
              os.path.exists(result["trace"]["normalized"]),
              "and a normalized trace was written beside the raw one")
        with open(result["trace"]["normalized"]) as handle:
            normalized = json.load(handle)

        print("\n== A. A4: the normalized values ARE the raw values")
        rawPath = result["trace"]["raw"][0]["path"]
        check(normalized["source"]["path"] == os.path.abspath(rawPath) and
              normalized["source"]["sha256"] == tracer.sha256(rawPath),
              "the raw file is named and hashed, so the two can be compared "
              "at any later date")

        # Read the VCD again, here, without the normalizer's help.
        signals, frames = tracer.read_vcd(rawPath)
        counter = next(i for i, s in signals.items()
                       if s["name"] == "smt_step")
        state, byStep = {}, {}
        for _, changes in frames:
            state.update(changes)
            if counter in changes:
                byStep[int(state[counter], 2)] = dict(state)
        check(len(byStep) == len(normalized["steps"]),
              "the same number of engine steps: %d" % len(byStep))

        wrong = []
        for step in normalized["steps"]:
            raw = byStep[step["step"]]
            for signal in normalized["signals"]:
                mine = step["values"].get(signal["engine_name"])
                theirs = raw.get(signal["engine_id"])
                if mine != theirs:
                    wrong.append("%s @ %d: %r != %r"
                                 % (signal["engine_name"], step["step"],
                                    mine, theirs))
        check(not wrong,
              "every value of every signal at every step equals an "
              "independent read of the VCD (%d signals x %d steps)%s"
              % (len(normalized["signals"]), len(normalized["steps"]),
                 "" if not wrong else ": " + "; ".join(wrong[:3])))

        ids = {s["engine_id"] for s in normalized["signals"]}
        check(len(ids) == len(normalized["signals"]) and
              all(i in signals for i in ids),
              "every normalized signal carries the VCD identifier it was read "
              "from, and they are distinct -- the mapping is invertible")
        target = [s for s in normalized["signals"] if s["role"] == "target"]
        witness = [s for s in normalized["signals"]
                   if s["role"] == "premise-witness"]
        gadget = [s for s in normalized["signals"]
                  if s["role"] == "encoding-gadget"]
        check(target and witness and gadget,
              "roles separate the property's signals (%d), the premise "
              "witnesses (%d) and the translator's own gadgets (%d) -- a "
              "lifting stage that mistook `veval_d1' for RTL would be looking "
              "for a register that does not exist"
              % (len(target), len(witness), len(gadget)))
        check(all(s["width"] == 1 and s["msb"] == 0 and s["lsb"] == 0
                  for s in normalized["signals"]),
              "and every signal carries its width and bit range, read off the "
              "VCD's own `$var' lines")

        print("\n== B. the sampling relation is established, not assumed")
        check(normalized["context"]["sampling"] == "posedge clk",
              "the relation is `posedge clk': %s"
              % normalized["context"]["sampling"])
        check("1 at every recorded step" in
              normalized["context"]["sampling_evidence"],
              "and the EVIDENCE for it is recorded: %r"
              % normalized["context"]["sampling_evidence"])
        check(all(s["sampling"] == "posedge clk"
                  for s in normalized["steps"]),
              "every step carries it, rather than a reader having to assume "
              "it holds throughout")
        # And the negative: a clock the trace does not carry is unknown.
        relation, why = tracer.sampling_of(signals, [], "not_a_signal")
        check(relation == "unknown" and "not a signal" in why,
              "a clock the trace does not carry gives `unknown' with a "
              "reason: %r" % why)
        check(normalized["context"]["reset"]["kind"] == "reset-contract" and
              normalized["context"]["initial_state"] == "reset-asserted-at-0",
              "the reset and initial state come from the Job, not from the "
              "trace: %s" % normalized["context"]["initial_state"])
        check(normalized["liftable"] is True and
              normalized["liftable_reason"] is None,
              "so this trace is consumable -- which says nothing about "
              "whether it has been lifted (Astra R4)")

        print("\n== C. unknown and high-impedance bits survive")
        # A FORMAT FIXTURE, not a hardware shape: neither engine left a free
        # bit on these corpora, and padding one to 0 is the failure this
        # rule exists to prevent.
        fixture = os.path.join(work, "xz.vcd")
        with open(fixture, "w") as handle:
            handle.write(
                "$var integer 32 t smt_step $end\n"
                "$scope module w $end\n"
                "$var wire 4 n0 bus $end\n"
                "$var wire 1 n1 bit $end\n"
                "$var wire 1 n2 clk $end\n"
                "$upscope $end\n$enddefinitions $end\n"
                "#0\nb00000000000000000000000000000000 t\n"
                "b01xz n0\nxn1\nb1 n2\n"
                "#10\nb00000000000000000000000000000001 t\n"
                "b1zzz n0\nzn1\nb1 n2\n")
        fake = {"job_id": "x", "target": {"label": "p", "sentence": "bus"},
                "design": {"product": {"top": "w"}},
                "setup": {"clock": "clk", "reset": None}, "premises": []}
        got, why = tracer.from_vcd(fake, fixture)
        check(got is not None, "the fixture reads: %s" % why)
        values = [step["values"]["w.bus"] for step in got["steps"]]
        check(values == ["01xz", "1zzz"],
              "a 4-bit bus keeps its x and z bits exactly: %s" % values)
        bits = [step["values"]["w.bit"] for step in got["steps"]]
        check(bits == ["x", "z"],
              "and a scalar x or z is the value, not 0: %s" % bits)

        print("\n== D. the ebmc reader reports what the format does not carry")
        out = os.path.join(work, "dis-out")
        subprocess.run(
            [VEVAL, "transport",
             os.path.join(ROOT, "test/tools/discharge_unit.sv"),
             "--top", "discharge_unit", "--out", out,
             "--log", os.path.join(work, "dis-log")],
            check=True, capture_output=True, text=True, timeout=900, cwd=ROOT)
        json_result = os.path.join(work, "ebmc.json")
        subprocess.run(
            [EBMC, os.path.join(out, "drv_spec.sv"),
             os.path.join(ROOT, "test/tools/discharge_unit.sv"),
             "--top", "drv_spec", "--systemverilog",
             "--property", "drv_spec.p_gnt_holds", "--bound", "10",
             "--json-result", json_result],
            capture_output=True, text=True, timeout=600, cwd=ROOT)
        check(os.path.exists(json_result), "ebmc wrote a JSON result")
        ebmcJob = {"job_id": "e", "target": {"label": "p_gnt_holds",
                                             "sentence": "gnt req"},
                   "design": {"product": {"top": "drv_spec"}},
                   "setup": {"clock": "clk", "reset": None}, "premises": []}
        got, why = tracer.from_ebmc(ebmcJob, json_result)
        check(got is not None, "and the reader reads it: %s" % why)
        check(got["steps"] and all("values" in s for s in got["steps"]),
              "with %d states of values" % len(got["steps"]))
        widths = [u for u in got["unrecovered"] if u["what"] == "width"]
        check(widths and all(s["width"] is None for s in got["signals"]),
              "widths are reported as UNRECOVERED, not guessed: the format "
              "names a type and not a bit range (%d signals)" % len(widths))
        timing = [u for u in got["unrecovered"] if u["what"] == "timing"]
        check(timing and got["context"]["sampling"] == "unknown",
              "and the sampling relation is `unknown' with a reason, because "
              "the format records states with no time and no edge: %r"
              % (timing[0]["reason"] if timing else None))
        check(got["liftable"] is False and got["liftable_reason"],
              "so `liftable' is false and says why: %r"
              % got["liftable_reason"])
        names = {s["engine_name"] for s in got["signals"]}
        check("drv_spec.u_dut.gnt" in names and "drv_spec.gnt" in names,
              "the hierarchical names survive, wrapper and DUT alike")

        print("\n== E. a trace that will not convert leaves the verdict alone")
        for raw, expect, what in (
                ({"path": os.path.join(work, "nope.vcd"), "format": "vcd"},
                 "not there", "a raw file that is gone"),
                ({"path": fixture, "format": "who-knows"},
                 "no reader", "a format nobody wrote a reader for"),
                # ARBITRARY GARBAGE, not a near-miss: a reader handed a file
                # of the wrong kind entirely must come back with a reason
                # rather than an exception the caller has to catch.
                ({"path": os.path.join(ROOT, "README.md"), "format": "vcd"},
                 "Error", "a file that is not a VCD at all")):
            got, why = tracer.normalize(job, raw)
            check(got is None and expect in why,
                  "%s -> normalized null, and the reason says what stopped "
                  "it: %r" % (what, why))
        check(result["verdict"] == "refuted" and result["trace"]["raw"],
              "and the real result still says refuted with its raw file: a "
              "conversion is a derived view, not the answer")

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
