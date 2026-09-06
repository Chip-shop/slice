#!/usr/bin/env python3
"""Known answers for THE JOB CONTRACT -- SPEC-engine-adapter S1, spec §2.

A Job is one property at one instance, complete enough that a backend can
check it without asking anybody anything.  Everything in it has to come from
somewhere a reader can go and look at, so this suite checks the FIELDS
AGAINST THEIR SOURCES rather than against a stored fixture: the product's own
header and entry lines, which broadcast D5 writes.  A fixture would pass
happily after the product format moved underneath it.

FIVE SECTIONS.

  A  which entries become Jobs, and which do not.  A Job is a Tier-1 entry
     the product states as an `assert' (Astra R1): an assume is a premise and
     not an obligation, and a whole-design landing that also lands below is
     not attempted, under the tool's own rule
     (src/prove/ProductProof.cpp:328).  Everything not generated is in
     `skipped[]' with a reason -- a target list that silently omits things is
     a target list nobody can audit.

  B  every field traces to its source, field by field, against the product
     text this run produced.

  C  the premises are COPIED, not judged: the route, the arrival and the
     discharge status the product recorded, with the derived reset-contract
     premise beside them.  A premise list is not a claim that the premises
     are proved.

  D  the schema check refuses an incomplete Job rather than writing it.

  E  the second corpus.  discharge_unit is a different shape -- three leaves,
     seven boundary entries, an assume the author wrote -- and the same rules
     have to produce the same kind of answer on it.

CORPORA.  Both have complete SHAPE PROVENANCE (Agent.md rule 5, Astra R5):
test/tools/sby_unit.sv + sby_unit_design.v, and test/tools/discharge_unit.sv.

USAGE
-----
    python3 test/tools/jobs_check.py
    VEVAL=/path/to/veval python3 test/tools/jobs_check.py
"""

import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
GENERATOR = os.path.join(ROOT, "scripts", "consflow_jobs.py")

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


def transport(work, name, sources, top):
    out = os.path.join(work, name + "-out")
    log = os.path.join(work, name + "-log")
    done = subprocess.run(
        [VEVAL, "transport"] + [os.path.join(ROOT, s) for s in sources] +
        ["--top", top, "--out", out, "--log", log],
        capture_output=True, text=True, timeout=900, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d on %s:\n%s"
                         % (done.returncode, name, done.stderr[-4000:]))
    return out, log


def generate(work, name, out, log, design, extra=()):
    jobs = os.path.join(work, name + "-jobs")
    done = subprocess.run(
        [sys.executable, GENERATOR, "--out", out, "--log", log,
         "--jobs", jobs]
        + [a for f in design for a in ("--design", os.path.join(ROOT, f))]
        + list(extra),
        capture_output=True, text=True, timeout=300, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("generator exited %d:\n%s"
                         % (done.returncode, done.stderr[-4000:]))
    with open(os.path.join(jobs, "index.json")) as handle:
        index = json.load(handle)
    loaded = {}
    for row in index["jobs"]:
        with open(os.path.join(jobs, row["file"])) as handle:
            job = json.load(handle)
        loaded[(job["target"]["label"], job["target"]["instance"])] = job
    return index, loaded, jobs


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        out, log = transport(work, "sby",
                             ["test/tools/sby_unit.sv",
                              "test/tools/sby_unit_design.v"], "sby_unit")
        index, jobs, jobsDir = generate(
            work, "sby", out, log, ["test/tools/sby_unit_design.v"],
            ("--engine", "sby", "--solver", "boolector",
             "--whole-design", "sby_unit.u_dut"))

        print("== A. which entries become Jobs")
        pe = "sby_unit.u_dut.u_pe"
        targets = sorted(label for label, instance in jobs if instance == pe)
        check(targets == ["p_clear_zeroes", "p_hold_two",
                          "p_stream_eventually", "p_stream_sets"],
              "the four obligations sby_unit.sv hand-computes are the four "
              "Jobs at u_pe: %s" % targets)
        check(all(instance == pe for _, instance in jobs),
              "and they are the only Jobs at all: %s"
              % sorted({i for _, i in jobs}))

        skipped = {(s["label"], s["instance"]): s["reason"]
                   for s in index["skipped"]}
        check(any("premise, not an obligation" in reason
                  for (label, _), reason in skipped.items()
                  if label == "p_clear_not_streaming"),
              "the assume the product plants is skipped as a premise, not "
              "generated as an obligation")
        check(("p_clear_zeroes", "sby_unit.u_dut") in skipped and
              "whole-design" in skipped[("p_clear_zeroes", "sby_unit.u_dut")],
              "the whole-design landing is skipped under the tool's own rule")
        check(("p_clear_zeroes", "sby_unit.u_dut.u_sink") in skipped,
              "and the same property where it lands as an ASSUME (u_sink, "
              "which reads acc_out) is skipped there too")

        print("\n== B. every field traces to its source")
        job = jobs[("p_clear_zeroes", pe)]
        inputs = {entry["role"]: entry for entry in job["inputs"]}
        product = open(inputs["product"]["path"]).read()

        check(job["schema"] == "consflow-job/2", "schema is consflow-job/2")
        check(job["target"]["source_entry"] == "sby_unit.p_clear_zeroes" and
              ("// from: " + job["target"]["source_entry"]) in product,
              "source_entry is the product's own `from:' line")
        check(("// instance: " + job["target"]["instance"]) in product,
              "instance is the product's `instance:' header line")
        check(("// module:   " + job["target"]["module"]) in product,
              "module is the product's `module:' header line")
        check(("  %s: assert property" % job["target"]["label"]) in product,
              "label is the label the product declares")
        check(job["target"]["sentence"] in " ".join(product.split()),
              "sentence is the product's own text: %s"
              % job["target"]["sentence"])
        check(("// binary:   " + job["provenance"]["veval_binary_sha256"])
              in product,
              "the veval binary sha256 is the product's `binary:' line")
        check(job["target"]["top"] == "sby_acc_pe_spec" and
              ("module " + job["target"]["top"]) in product,
              "the compile top is the wrapper the product declares, not the "
              "DUT module: %s" % job["target"]["top"])
        check(job["target"]["sentence_sha256"] ==
              hashlib.sha256(job["target"]["sentence"].encode()).hexdigest(),
              "and the sentence carries the hash of its own text")
        check(job["setup"]["clock"] == "clk" and
              job["setup"]["clock_edge"] == "posedge" and
              "@(posedge clk)" in product,
              "the clock and its edge are read off the property's own "
              "sampling expression")
        check(sorted(entry["role"] for entry in job["inputs"]) ==
              ["design", "product"],
              "the compile inputs are the design and the product, in order")
        check(all(entry["sha256"] and len(entry["sha256"]) == 64 and
                  os.path.isabs(entry["path"]) for entry in job["inputs"]),
              "each with an absolute path and the sha256 of its contents")
        check(job["provenance"]["effective_config"]["path"] and
              os.path.exists(job["provenance"]["effective_config"]["path"]),
              "and the run's effective_config.json is referenced and exists")
        check(job["engine"] == {"name": "sby", "method": "smtbmc",
                                "solver": "boolector", "timeout_s": None,
                                "memory_gb": 32.0,
                                "ladder": [["prove_d5", "prove", 5, None]]},
              "the engine block is explicit in every field: %s" % job["engine"])
        check(job["engine"]["timeout_s"] is None and
              any("timeout_s=null" in row
                  for row in job["provenance"]["defaults_applied"]),
              "no --timeout means null and a note saying so, never a 60 "
              "nobody asked for")
        check("work_dir" not in job,
              "there is no work_dir: the caller says where output goes")

        # THE IDENTITY IS A FUNCTION OF THE QUESTION. Two different targets
        # must not share a job_id, and the same target must produce the same
        # one -- that is what lets a result be bound back to its job.
        ids = {j["job_id"] for j in jobs.values()}
        check(len(ids) == len(jobs), "every Job has its own job_id")
        again, jobsAgain, _ = generate(
            work, "sby2", out, log, ["test/tools/sby_unit_design.v"],
            ("--engine", "sby", "--solver", "boolector",
             "--whole-design", "sby_unit.u_dut"))
        check({j["job_id"] for j in jobsAgain.values()} == ids,
              "and regenerating gives the same ids: a job_id is a function "
              "of the question, not of when it was asked")

        print("\n== C. the premises are copied, not judged")
        premises = {p["label"]: p for p in job["premises"]}
        check("p_clear_not_streaming" in premises,
              "the assume the product plants at this instance is in the "
              "premises: %s" % sorted(k for k in premises if k))
        carried = premises["p_clear_not_streaming"]
        check(carried["source_entry"] == "sby_unit.p_clear_not_streaming" and
              carried["arrival"] == "full" and
              carried["route"].startswith("binding"),
              "with the route it came down and how much of it arrived: %s"
              % {k: carried[k] for k in ("route", "arrival")})
        check("trusted" in (carried["discharge_status"] or ""),
              "and the discharge status the product recorded, COPIED: %r"
              % carried["discharge_status"])
        derived = [p for p in job["premises"] if p["kind"] == "derived"]
        check(len(derived) == 1 and "reset asserted" in derived[0]["text"],
              "the derived reset-contract premise is carried beside it: %s"
              % (derived[0]["text"] if derived else None))
        check(job["setup"]["reset"]["kind"] == "reset-contract" and
              job["setup"]["reset"]["source_entry"] ==
              "sby_unit.reset_contract_power_on" and
              job["setup"]["reset"]["initial_state"] == "reset-asserted-at-0",
              "and the initial state is READ from it, not guessed: %s"
              % job["setup"]["reset"])

        print("\n== D. an incomplete Job is refused, not written")
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        import consflow_jobs
        check(consflow_jobs.validate(job) == [],
              "a complete Job validates")
        for path in (("target", "sentence"), ("setup", "clock_edge"),
                     ("engine", "name"), ("engine", "ladder"),
                     ("engine", "timeout_s")):
            broken = json.loads(json.dumps(job))
            node = broken
            for key in path[:-1]:
                node = node[key]
            del node[path[-1]]
            missing = consflow_jobs.validate(broken)
            check(any(m.startswith(".".join(path) + ":") for m in missing),
                  "removing %s is reported as missing: %s"
                  % (".".join(path), missing[:2]))
        wrong = json.loads(json.dumps(job))
        wrong["schema"] = "consflow-job/99"
        check(any("schema" in m for m in consflow_jobs.validate(wrong)),
              "and a Job of another schema version is refused")
        edited = json.loads(json.dumps(job))
        edited["engine"]["solver"] = "z3"
        check(any("job_id" in m for m in consflow_jobs.validate(edited)),
              "a Job edited after it was fingerprinted no longer validates")

        print("\n== E. the second corpus")
        out2, log2 = transport(work, "dis", ["test/tools/discharge_unit.sv"],
                               "discharge_unit")
        index2, jobs2, _ = generate(
            work, "dis", out2, log2, ["test/tools/discharge_unit.sv"],
            ("--engine", "ebmc", "--whole-design", "discharge_unit.u_dut"))
        drv = "discharge_unit.u_dut.u_drv"
        atDrv = sorted(label for label, instance in jobs2 if instance == drv)
        check(atDrv == ["p_gnt_holds", "p_gnt_needs_req"],
              "u_drv gets the two obligations discharge_unit.sv hand-computes "
              "for it, and not its two assumes: %s" % atDrv)
        job2 = jobs2[("p_gnt_holds", drv)]
        check(job2["engine"]["name"] == "ebmc" and
              job2["engine"]["method"] == "k-induction" and
              job2["engine"]["solver"] == "builtin",
              "an ebmc Job carries ebmc's own defaults, written out rather "
              "than left for the backend to assume: %s" % job2["engine"])
        check(sorted(job2["provenance"]["defaults_applied"])[:2] ==
              ["engine.memory_gb=32.0", "engine.method=k-induction"],
              "and provenance says which of them the generator filled in: %s"
              % job2["provenance"]["defaults_applied"])
        names = {p["label"] for p in job2["premises"] if p["label"]}
        check(names == {"a_gnt_quiet", "a_no_reset"},
              "and both authored assumes are premises of it: %s"
              % sorted(names))
        check(not consflow_jobs.validate(job2),
              "and it validates")

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
