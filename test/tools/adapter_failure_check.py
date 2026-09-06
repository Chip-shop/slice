#!/usr/bin/env python3
"""Known answers for THE FAILURE MODES -- SPEC-engine-adapter S5, spec A3.

A3 is "confirm that bounded-clean, an exhausted budget, an unsupported input
or an execution error never produce a wrong `proved'".  The words are cheap
to write and the behaviours are not, so this drives a REAL SUBPROCESS through
each of them: one that runs past its deadline, one the kernel kills for its
address space, one that exits non-zero, one that prints rubbish, one that
exits cleanly and says nothing.

WHAT A FAKE BACKEND IS AND IS NOT FOR (Astra R5).  It verifies process
management and failure handling.  It is not evidence that a backend produces
proofs, refutations or bounded results -- those come from the real corpora
through the real engines (adapter_sby_check.py, adapter_ebmc_check.py), and
no acceptance of this project is closed with a fake.

The Job is a real one, generated from test/tools/sby_unit.sv, so the failure
path carries a real target and real premises rather than a stub.

FIVE SECTIONS.  A the six behaviours; B the invariant that matters -- not one
of them is a verdict; C the deadline actually reaps the process group;
D the address-space cap is the Job's number and the kill is reported as an
error; E the evidence survives every failure.

USAGE
-----
    python3 test/tools/adapter_failure_check.py
"""

import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
GENERATOR = os.path.join(ROOT, "scripts", "consflow_jobs.py")
ADAPTER = os.path.join(ROOT, "scripts", "engine_adapter.py")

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


def base_job(work):
    """A real Job, so a failure carries a real target and real premises."""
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
         "--jobs", jobs, "--engine", "fake",
         "--whole-design", "sby_unit.u_dut"],
        check=True, capture_output=True, text=True, timeout=300, cwd=ROOT)
    with open(os.path.join(jobs, "index.json")) as handle:
        index = json.load(handle)
    path = next(os.path.join(jobs, r["file"]) for r in index["jobs"]
                if r["label"] == "p_clear_zeroes")
    with open(path) as handle:
        return json.load(handle)


def attempt(work, job, mode, timeout=None, memory=None):
    job = json.loads(json.dumps(job))
    job["engine"]["name"] = "fake"
    job["engine"]["solver"] = mode
    if timeout is not None:
        job["engine"]["timeout_s"] = timeout
    if memory is not None:
        job["engine"]["memory_gb"] = memory
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import consflow_contract as contract
    job["job_id"] = contract.job_id(job)
    path = os.path.join(work, "job-%s.json" % mode)
    contract.atomic_write_json(path, job)
    # A SMALL SLACK, because this suite is about the deadline itself. In
    # production the slack pays for elaboration and synthesis; here the
    # "engine" is a one-line program and waiting 120 s to watch a 2-second
    # budget expire would test patience rather than reaping.
    done = subprocess.run(
        [sys.executable, ADAPTER, "run", "--job", path,
         "--out", os.path.join(work, "root")],
        capture_output=True, text=True, timeout=600, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("the ADAPTER itself exited %d on mode %s -- its exit "
                         "code is about the adapter, not the property:\n%s"
                         % (done.returncode, mode, done.stderr[-2000:]))
    with open(done.stdout.strip().split("\t")[-1]) as handle:
        return json.load(handle)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        job = base_job(work)
        results = {}

        print("== A. the six behaviours")
        expected = {
            "bounded":     ("completed", "bounded-clean", None),
            "unsupported": ("unsupported", None, None),
            "not-run":     ("not-run", None, None),
            "exit":        ("error", None, None),
            "garbage":     ("error", None, None),
            "silent":      ("error", None, None),
        }
        for mode, (outcome, verdict, reason) in expected.items():
            result = attempt(work, job, mode)
            results[mode] = result
            check((result["outcome"], result["verdict"],
                   result["verdict_reason"]) == (outcome, verdict, reason),
                  "%-11s -> %s/%s" % (mode, result["outcome"],
                                      result["verdict"]))
        check(results["bounded"]["evidence"]["bound"]["value"] == 7,
              "and a bounded-clean carries its bound: %s"
              % results["bounded"]["evidence"]["bound"])
        check("exited 0 and printed" in
              (results["silent"]["evidence"]["raw_detail"] or ""),
              "a process that exits 0 and says nothing is an adapter error "
              "with that as its reason: %r"
              % results["silent"]["evidence"]["raw_detail"])
        check("exit=3" in (results["exit"]["evidence"]["raw_detail"] or "")
              or "exited 3" in (results["exit"]["evidence"]["raw_detail"] or ""),
              "and a non-zero exit keeps the code: %s"
              % results["exit"]["evidence"]["raw_detail"])

        print("\n== B. not one of them is a verdict (A3)")
        wrong = [m for m, r in results.items()
                 if r["verdict"] in ("proved", "refuted")]
        check(not wrong,
              "no failure mode produces a proved or a refuted%s"
              % ("" if not wrong else ": " + ", ".join(wrong)))
        for mode in ("unsupported", "not-run", "exit", "garbage", "silent"):
            check(results[mode]["verdict"] is None,
                  "%s: no verdict at all, so it cannot be counted as an "
                  "undecided obligation" % mode)

        print("\n== C. the deadline reaps the process group")
        started = time.time()
        result = attempt(work, job, "sleep", timeout=2)
        elapsed = time.time() - started
        results["sleep"] = result
        check(result["outcome"] == "completed" and
              result["verdict"] == "unknown" and
              result["verdict_reason"] == "timeout",
              "a process that runs past its deadline -> unknown/timeout, "
              "which IS a verdict about the question: the engine was asked "
              "and did not answer (%s/%s/%s)"
              % (result["outcome"], result["verdict"],
                 result["verdict_reason"]))
        check(elapsed < 60,
              "and the adapter came back at its own deadline rather than "
              "waiting out the child's hour: %.1f s" % elapsed)
        check(result["timing"]["budget_s"] == 2.0 and
              result["limits"]["wall_s"] == 2.0,
              "the budget it used is recorded: %s s"
              % result["timing"]["budget_s"])
        reaped = result["timing"]["cleanup"]["reaped"]
        check(reaped and all(row["survivors"] == [] for row in reaped),
              "the cleanup record shows the whole session reaped: %s"
              % [row["status"] for row in (reaped or [])])
        # The child asked for an hour. If the group had leaked, it would still
        # be running now.
        stray = subprocess.run(
            ["pgrep", "-f", "time.sleep(3600)"],
            capture_output=True, text=True)
        check(stray.returncode != 0,
              "and no child of it is still alive: %r" % stray.stdout.strip())

        print("\n== D. the address-space cap is the Job's number")
        result = attempt(work, job, "memory", memory=0.25)
        results["memory"] = result
        check(result["outcome"] == "error" and result["verdict"] is None,
              "a process the kernel kills for its address space is an ERROR "
              "with no verdict, not an undecided obligation (%s/%s)"
              % (result["outcome"], result["verdict"]))
        check("address space" in (result["evidence"]["raw_detail"] or ""),
              "and the reason says so: %r" % result["evidence"]["raw_detail"])
        limits = result["limits"]["memory_bytes"]
        check(limits["requested"] == int(0.25 * 1024 ** 3),
              "the cap enforced is the Job's number: %d bytes"
              % limits["requested"])
        check(limits["applied"].startswith("applied: RLIMIT_AS"),
              "and the record says what the cap is a cap ON -- RLIMIT_AS is "
              "per process, and every descendant inherits its own copy; it "
              "is not a cap on the tree's total: %r" % limits["applied"])

        print("\n== E. the evidence survives every failure")
        for mode, result in sorted(results.items()):
            check(result["identity"]["job_id"] and
                  result["identity"]["attempt_id"] in result["attempt_dir"],
                  "%s: the result is bound to the Job and the attempt it "
                  "came from" % mode)
            check(result["target"] == job["target"],
                  "%s: and carries the target back unchanged" % mode)
            check(result["evidence"]["raw_status"],
                  "%s: the backend's own word is kept: %r"
                  % (mode, result["evidence"]["raw_status"]))
            check(result["timing"]["started_utc"] and
                  result["timing"]["finished_utc"],
                  "%s: start and finish are recorded even on a failure" % mode)
            check(result["toolchain"]["commands"],
                  "%s: and the command that ran" % mode)
            logs = result["raw"]["logs"]
            check(logs and all(os.path.exists(p) for p in logs),
                  "%s: with a log that exists" % mode)

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
