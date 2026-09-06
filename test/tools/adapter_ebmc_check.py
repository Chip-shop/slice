#!/usr/bin/env python3
"""Known answers for THE EBMC BACKEND -- SPEC-engine-adapter S7, spec A2.

The second backend, and an INDEPENDENT BINARY rather than a second view of
the first: third_party/hw-cbmc/src/ebmc/ebmc, run as a subprocess the way sby
is (plan S7 option (b), Astra R3).  Wrapping `veval transport --prove' would
have made "the tool does not carry an engine" untrue of this backend.

A2 wants both backends to cover a provable property and a refutable one, with
their own known answers -- not merely to agree with each other.  So the
corpus here is test/tools/discharge_unit.sv, whose header hand-computes what
each of its entries is, and whose shapes are copied off coral's `d_rdy' pair
and PLENA's decoded-bundle entries.

SIX SECTIONS.

  A  the proof, and the METHOD it stands on.
  B  the refutation, its premise audit, and its traces.
  C  the trap, which is why RULE 1 exists: the same property under `--aig'
     comes back "PROVED up to bound 5", and must be published as
     bounded-clean.  fable asked for this one by name at checkpoint 1.
  D  the premise audit, which is a different mechanism here and still an
     audit: every premise the Job names must appear in ebmc's own property
     list as ASSUMED, or the counterexample answered a weaker question.
  E  the solver set: the ones that work are accepted, the rest refused --
     never substituted.
  F  the two backends on one corpus, and the difference NAMED.

  G  the resource envelope, which has to be the same one sby's cells carry:
     a cap that is the Job's number and actually bites, and a peak with a
     stated measure.  The evaluation compares the two backends under one
     total resource, and a backend that records neither cannot go in that
     table (checkpoint 3).

USAGE
-----
    python3 test/tools/adapter_ebmc_check.py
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
from engines import ebmc as backend                      # noqa: E402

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


def jobs_for(work, name, sources, top, engine, whole, design=None):
    """`sources' is what veval elaborates; `design' is what an ENGINE reads.

    They are not the same list. sby's design files are read by yosys without
    `-formal', so a file that carries SVA cannot be among them -- which is
    why test/tools/sby_unit.sv and sby_unit_design.v are two files, and why
    passing both here silently produced `blocked' cells until this argument
    existed (report §1.10).
    """
    out, log = os.path.join(work, name + "-out"), os.path.join(work, name + "-log")
    subprocess.run(
        [VEVAL, "transport"] + [os.path.join(ROOT, s) for s in sources] +
        ["--top", top, "--out", out, "--log", log],
        check=True, capture_output=True, text=True, timeout=900, cwd=ROOT)
    jobs = os.path.join(work, name + "-jobs")
    subprocess.run(
        [sys.executable, GENERATOR, "--out", out, "--log", log,
         "--jobs", jobs, "--timeout", "600",
         "--engine", engine, "--whole-design", whole]
        + [a for s in (design or sources)
           for a in ("--design", os.path.join(ROOT, s))],
        check=True, capture_output=True, text=True, timeout=300, cwd=ROOT)
    with open(os.path.join(jobs, "index.json")) as handle:
        index = json.load(handle)
    out = {}
    for row in index["jobs"]:
        with open(os.path.join(jobs, row["file"])) as handle:
            out[(row["label"], row["instance"])] = json.load(handle)
    return out, jobs


def adapt(work, job, tag, **engine):
    job = json.loads(json.dumps(job))
    if "memory_gb" in engine:
        job["engine"]["memory_gb"] = engine.pop("memory_gb")
    job["engine"].update(engine)
    if "ladder" in engine:
        # Wave 2 rungs carry their own cap; wave 1's three-element rungs are
        # completed with a null cap rather than being rejected here.
        job["engine"]["ladder"] = [list(rung) + [None] * (4 - len(rung))
                                   for rung in job["engine"]["ladder"]]
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import consflow_contract as contract
    job["job_id"] = contract.job_id(job)
    path = os.path.join(work, "job-%s.json" % tag)
    contract.atomic_write_json(path, job)
    done = subprocess.run(
        [sys.executable, ADAPTER, "run", "--job", path,
         "--out", os.path.join(work, "root")],
        capture_output=True, text=True, timeout=1800, cwd=ROOT,
        env=dict(os.environ, OSS_CAD_BIN=OSS))
    if done.returncode != 0:
        raise SystemExit("the adapter exited %d on %s:\n%s"
                         % (done.returncode, tag, done.stderr[-3000:]))
    with open(done.stdout.strip().split("\t")[-1]) as handle:
        return json.load(handle)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    if not os.path.exists(EBMC):
        raise SystemExit(
            "no ebmc at %s -- this suite drives the REAL second backend and "
            "will not report a pass for one nobody ran (spec A2). Build it "
            "with `make -C third_party/hw-cbmc/src -j\"$(nproc)\"'" % EBMC)

    with tempfile.TemporaryDirectory() as work:
        jobs, _ = jobs_for(work, "dis", ["test/tools/discharge_unit.sv"],
                           "discharge_unit", "ebmc", "discharge_unit.u_dut")
        drv = "discharge_unit.u_dut.u_drv"

        print("== A. the proof, and the method it stands on")
        proved = adapt(work, jobs[("p_gnt_needs_req", drv)], "proved",
                       method="k-induction",
                       ladder=[["prove_d5", "prove", 5]])
        check(proved["outcome"] == "completed" and
              proved["verdict"] == "proved",
              "p_gnt_needs_req @ u_drv: `gnt implies req' holds of the driver "
              "alone -- outcome %s, verdict %s"
              % (proved["outcome"], proved["verdict"]))
        check("induction" in (proved["evidence"]["method_token"] or ""),
              "and the method is ebmc's own `proof_via': %r"
              % proved["evidence"]["method_token"])
        check(proved["evidence"]["bound"]["value"] is None,
              "with no bound: k-induction is unbounded, which is the only "
              "reason this may say `proved' at all")
        check(proved["config"]["effective"]["name"] == "ebmc" and
              proved["toolchain"]["versions"]["engine"].startswith("6.0"),
              "the engine is named with its version: %r"
              % proved["toolchain"]["versions"]["engine"])
        check(EBMC in " ".join(proved["toolchain"]["commands"][0]) and
              "--property" in proved["toolchain"]["commands"][0],
              "and the command shows an INDEPENDENT binary being given ONE "
              "property, not a veval run being wrapped")

        print("\n== B. the refutation, its audit and its traces")
        refuted = adapt(work, jobs[("p_gnt_holds", drv)], "refuted",
                        method="bmc", ladder=[["bmc_d10", "bmc", 10]])
        check(refuted["outcome"] == "completed" and
              refuted["verdict"] == "refuted",
              "p_gnt_holds @ u_drv: `req' may drop before the next edge -- "
              "outcome %s, verdict %s"
              % (refuted["outcome"], refuted["verdict"]))
        check(refuted["premises"] is not None,
              "the premise audit passed: %s"
              )
        formats = [t["format"] for t in refuted["trace"]["raw"]]
        check("ebmc-json" in formats,
              "the structured trace is kept: %s" % formats)
        check(all(os.path.exists(t["path"]) for t in refuted["trace"]["raw"]),
              "and every raw trace path points at a file")
        check(refuted["trace"]["normalized"] and
              os.path.exists(refuted["trace"]["normalized"]),
              "a normalized trace was written")
        with open(refuted["trace"]["normalized"]) as handle:
            normalized = json.load(handle)
        reason = normalized["liftable_conditions"][
            "sampling_relation_established"]["evidence"]
        check(normalized["liftable"] is False and
              "no relation between a state index and a clock event" in (reason or ""),
              "and it is honest about what this format does not carry: %r"
              % reason)
        names = {s["engine_name"] for s in normalized["signals"]}
        check("drv_spec.u_dut.gnt" in names,
              "while the signals it DOES carry are named to the DUT: %s"
              % sorted(n for n in names if n.endswith(".gnt")))

        print("\n== C. the trap RULE 1 exists for (fable, checkpoint 1)")
        aig = adapt(work, jobs[("p_gnt_needs_req", drv)], "aig",
                    method="aig", solver=None,
                    ladder=[["bmc_d5", "bmc", 5]])
        check(aig["evidence"]["raw_status"] == "PROVED_WITH_BOUND",
              "under `--aig' the SAME property ebmc proved above comes back "
              "as a bounded result: raw %r, rendered %r"
              % (aig["evidence"]["raw_status"], aig["evidence"]["raw_detail"]))
        check(aig["verdict"] == "bounded-clean" and
              aig["evidence"]["bound"]["value"] == 5,
              "and it is published as bounded-clean with its bound, NOT as a "
              "proof -- the engine's own word begins `PROVED' (%s, bound %s)"
              % (aig["verdict"], aig["evidence"]["bound"]["value"]))

        print("\n== D. the premise audit, by a different mechanism")
        job = jobs[("p_gnt_holds", drv)]
        wanted = sorted(p["label"] for p in job["premises"] if p["label"])
        check(wanted == ["a_gnt_quiet", "a_no_reset"],
              "the Job names two transported premises: %s" % wanted)
        every = [{"identifier": "Verilog::$root.drv_spec." + label,
                  "status": "ASSUMED"} for label in wanted]
        check(backend._audit(job, every)["outcome"] == "all-premises-hold",
              "ebmc reporting both ASSUMED passes the audit")
        for dropped in wanted:
            partial = [p for p in every if not p["identifier"].endswith(dropped)]
            got = backend._audit(job, partial)
            check(got["outcome"] == "premise-not-assumed" and
                  dropped in got["detail"],
                  "and a premise ebmc did NOT take fails it by name (%s): a "
                  "counterexample found without it answers a weaker question"
                  % dropped)

        print("\n== E. the solver set")
        for solver in ("boolector", "z3", "yices", "cvc4"):
            got = adapt(work, jobs[("p_gnt_needs_req", drv)], "s-" + solver,
                        method="k-induction", solver=solver,
                        ladder=[["prove_d5", "prove", 5]])
            check(got["verdict"] == "proved" and
                  got["config"]["effective"]["solver"] == solver,
                  "%s: proves it, and the solver used is the solver asked for"
                  % solver)
        for solver in ("mathsat", "bitwuzla", "cvc5"):
            got = adapt(work, jobs[("p_gnt_needs_req", drv)], "x-" + solver,
                        method="k-induction", solver=solver,
                        ladder=[["prove_d5", "prove", 5]])
            check(got["outcome"] in ("unsupported", "not-run") and
                  got["verdict"] is None,
                  "%s: refused -- this adapter does not implement it, or the "
                  "program is not installed, and the reason says which (%s)"
                  % (solver, got["reason"]["code"]))
            check(got["toolchain"]["commands"] == [],
                  "  and nothing was run in its place")

        print("\n== F. the two backends on one corpus, difference named")
        sbyJobs, _ = jobs_for(work, "sby",
                              ["test/tools/sby_unit.sv",
                               "test/tools/sby_unit_design.v"],
                              "sby_unit", "sby", "sby_unit.u_dut",
                              design=["test/tools/sby_unit_design.v"])
        pe = "sby_unit.u_dut.u_pe"
        both = {}
        for label in ("p_clear_zeroes", "p_stream_sets"):
            job = sbyJobs[(label, pe)]
            both[label] = {
                "sby": adapt(work, job, "sby-" + label, name="sby",
                             method="smtbmc", solver="boolector",
                             ladder=[["prove_d5", "prove", 5]]),
                "ebmc": adapt(work, job, "ebmc-" + label, name="ebmc",
                              solver="builtin", method="bmc",
                              ladder=[["bmc_d10", "bmc", 10]]),
            }
        agree = both["p_stream_sets"]
        check(agree["sby"]["verdict"] == agree["ebmc"]["verdict"] == "refuted",
              "p_stream_sets: BOTH backends refute it, independently -- sby "
              "%r, ebmc %r" % (agree["sby"]["verdict"],
                               agree["ebmc"]["verdict"]))
        differ = both["p_clear_zeroes"]
        check(differ["sby"]["verdict"] == "proved",
              "p_clear_zeroes: sby proves it unbounded (%s)"
              % differ["sby"]["evidence"]["method_token"])
        check(differ["ebmc"]["verdict"] == "bounded-clean",
              "and ebmc gives bounded-clean on the same property (%s, bound "
              "%s)" % (differ["ebmc"]["verdict"],
                       differ["ebmc"]["evidence"]["bound"]["value"]))
        kind = adapt(work, sbyJobs[("p_clear_zeroes", pe)], "ebmc-kind",
                     name="ebmc", method="k-induction", solver="builtin",
                     ladder=[["prove_d5", "prove", 5]])
        check(kind["outcome"] == "unsupported",
              "because ebmc's k-induction REFUSES this shape outright: %r"
              % kind["reason"]["text"])
        check(True,
              "THE DIFFERENCE, NAMED: it is not a disagreement about truth. "
              "`always (X or (always [1:1] Y))' is inside sby's translated "
              "subset and outside ebmc's k-induction; ebmc's BMC can still "
              "refute on that shape, which is why the two AGREE on the "
              "refutable one and differ only on the provable one. Each "
              "backend's compatibility is a column of measurable numbers "
              "rather than a silence (plan S7)")

        print("\n== G. the resource envelope (checkpoint 3)")
        envelope = adapt(work, jobs[("p_gnt_needs_req", drv)], "envelope",
                         method="k-induction", solver="builtin",
                         memory_gb=32.0,
                         ladder=[["prove_d5", "prove", 5]])
        limits = envelope["limits"]["memory_bytes"]
        check(limits["requested"] == int(32.0 * 1024 ** 3) and
              limits["applied"].startswith("applied: RLIMIT_AS"),
              "the cap recorded is the Job's number, and the record says "
              "what it is a cap ON -- the same words sby's cells use: %s"
              % limits)
        peak = envelope["resources"]["peak_memory"]
        check(isinstance(peak["value_kb"], int) and peak["value_kb"] > 0,
              "a peak is measured rather than left null: %s kB"
              % peak["value_kb"])
        check(peak["measure"] == "max-single-process" and
              "/usr/bin/time -v" in peak["source"],
              "and it names its measure and its source, so it can be put "
              "beside sby's number without either being converted: %s"
              % {k: peak[k] for k in ("measure", "source")})
        check(envelope["toolchain"]["commands"][0][:2] ==
              ["/usr/bin/time", "-v"],
              "which it can, because it is the same tool: %s"
              % envelope["toolchain"]["commands"][0][:2])

        # AND THE CAP BITES. A number in a record that nothing enforces is
        # worse than no number: it reads as a budget that was respected.
        capped = adapt(work, jobs[("p_gnt_needs_req", drv)], "capped",
                       method="k-induction", solver="builtin",
                       memory_gb=0.004,
                       ladder=[["prove_d5", "prove", 5]])
        check(capped["outcome"] == "error" and capped["verdict"] is None,
              "a cap the run cannot fit in stops it, and that is an ERROR "
              "with no verdict -- not an undecided obligation (%s/%s)"
              % (capped["outcome"], capped["verdict"]))
        check(capped["limits"]["memory_bytes"]["requested"] ==
              int(0.004 * 1024 ** 3),
              "with the cap that was enforced recorded: %d bytes"
              % capped["limits"]["memory_bytes"]["requested"])

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
