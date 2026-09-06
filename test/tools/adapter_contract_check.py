#!/usr/bin/env python3
"""The contract, the two identities, the attempt directory and the snapshot.

SPEC-engine-adapeter-wave2 A1 and A2, closing review R3 and the entry half of
R4.  Nothing here runs a solver: every assertion is about what the adapter
does BEFORE an engine starts, or about what identity a Job has.  The engine
side is A3-A5 in U2's checks.

    python3 test/tools/adapter_contract_check.py

Needs `build/veval' for the one real product the Jobs are generated from --
identity is a claim about real material, and a hand-written fixture would let
a generator bug hide behind a fixture that happens to agree with it.
"""

import concurrent.futures
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import consflow_contract as contract          # noqa: E402

VEVAL = os.path.join(ROOT, "build", "veval")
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


def transport(work):
    out = os.path.join(work, "out")
    log = os.path.join(work, "log")
    done = subprocess.run(
        [VEVAL, "transport",
         os.path.join(ROOT, "test/tools/sby_unit.sv"),
         os.path.join(ROOT, "test/tools/sby_unit_design.v"),
         "--top", "sby_unit", "--out", out, "--log", log],
        capture_output=True, text=True, timeout=900, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d:\n%s" % (done.returncode,
                                                   done.stderr[-4000:]))
    return out, log


def generate(work, out, log, name, extra=()):
    jobs = os.path.join(work, name)
    done = subprocess.run(
        [sys.executable, GENERATOR, "--out", out, "--log", log,
         "--jobs", jobs,
         "--design", os.path.join(ROOT, "test/tools/sby_unit_design.v"),
         "--engine", "sby", "--whole-design", "sby_unit.u_dut"] + list(extra),
        capture_output=True, text=True, timeout=300, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("generator exited %d:\n%s"
                         % (done.returncode, done.stderr[-4000:]))
    index = json.load(open(os.path.join(jobs, "index.json")))
    loaded = {}
    for row in index["jobs"]:
        loaded[row["label"]] = json.load(open(os.path.join(jobs, row["file"])))
    return jobs, loaded


def adapt(job_path, out, expect_zero=True):
    done = subprocess.run(
        [sys.executable, ADAPTER, "run", "--job", job_path, "--out", out],
        capture_output=True, text=True, timeout=600, cwd=ROOT)
    if expect_zero and done.returncode != 0:
        raise SystemExit("adapter exited %d:\n%s\n%s"
                         % (done.returncode, done.stdout, done.stderr[-4000:]))
    result = None
    if done.stdout.strip():
        result = json.load(open(done.stdout.strip().split("\t")[-1]))
    return done, result


def write_job(directory, job, name):
    """Write a Job, re-fingerprinted so the file is self-consistent."""
    job = dict(job)
    job["job_id"] = contract.job_id(job)
    path = os.path.join(directory, name)
    contract.atomic_write_json(path, job)
    return path


def attempts_of(root):
    parent = os.path.join(root, "attempts")
    return sorted(os.listdir(parent)) if os.path.isdir(parent) else []


def digest_tree(directory):
    out = {}
    for base, _, names in os.walk(directory):
        for name in sorted(names):
            full = os.path.join(base, name)
            out[os.path.relpath(full, directory)] = contract.sha256_file(full)
    return out


def no_engine_ran(result, directory):
    """The three independent ways to see that nothing was launched."""
    logs = []
    engine_dir = os.path.join(directory, "engine")
    if os.path.isdir(engine_dir):
        logs = os.listdir(engine_dir)
    return (result["toolchain"]["commands"] == [] and
            result["raw"]["logs"] == [] and not logs)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        out, log = transport(work)
        jobs_dir, jobs = generate(work, out, log, "jobs",
                                  ("--timeout", "180"))
        base = jobs["p_clear_zeroes"]
        base_path = os.path.join(jobs_dir, base["job_id"] + ".json")

        print("== A. content identity: what changes it and what does not")
        check(len(base["job_id"]) == 64 and
              all(c in "0123456789abcdef" for c in base["job_id"]),
              "job_id is a full SHA256, not a 16-digit prefix (R3)")
        check(contract.job_id(base) == base["job_id"],
              "the generator's job_id is the hash of the Job it wrote")

        # Each of these is a SEMANTIC input that wave 1's fingerprint left
        # out. One at a time, so a failure names the field that is missing.
        variants = {
            "engine.solver": lambda j: j["engine"].update(solver="yices"),
            "engine.method": lambda j: j["engine"].update(method="abc pdr"),
            "a premise": lambda j: j["premises"][0].update(text="x"),
            "setup.reset": lambda j: j["setup"]["reset"].update(kind="none"),
            "a design file's contents":
                lambda j: j["inputs"][0].update(sha256="0" * 64),
            "engine.timeout_s": lambda j: j["engine"].update(timeout_s=90.0),
            "engine.ladder depth":
                lambda j: j["engine"]["ladder"].__setitem__(
                    0, ["prove_d5", "prove", 9, None]),
            "frontend.systemverilog":
                lambda j: j["frontend"].update(systemverilog=False),
        }
        seen = {base["job_id"]: "the unchanged Job"}
        for what, mutate in variants.items():
            other = json.loads(json.dumps(base))
            mutate(other)
            identity = contract.job_id(other)
            check(identity not in seen,
                  "changing %s changes the content identity" % what)
            seen[identity] = what

        # And the one input that must NOT change it.
        root_a = os.path.join(work, "root-a")
        root_b = os.path.join(work, "root-b")
        _, first = adapt(base_path, root_a)
        _, second = adapt(base_path, root_b)
        check(first["identity"]["job_id"] == second["identity"]["job_id"] ==
              base["job_id"],
              "a different --out is the same problem: job_id is unchanged")
        check(first["identity"]["attempt_id"] != second["identity"]["attempt_id"],
              "and a different execution: attempt_id differs")
        check(first["identity"]["job_id_short"] == base["job_id"][:12],
              "the short form is for display and is a prefix of the full one")

        print("== B. a re-run never lands on an earlier run's evidence")
        root = os.path.join(work, "root-c")
        _, one = adapt(base_path, root)
        before = digest_tree(one["attempt_dir"])
        _, two = adapt(base_path, root)
        after = digest_tree(one["attempt_dir"])
        check(one["attempt_dir"] != two["attempt_dir"],
              "two sequential runs of one Job get two attempt directories")
        check(before == after and before,
              "the first attempt's files are byte-identical afterwards (R3)")

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            both = [pool.submit(adapt, base_path, root) for _ in range(2)]
            three, four = [f.result()[1] for f in both]
        check(len({one["attempt_dir"], two["attempt_dir"],
                   three["attempt_dir"], four["attempt_dir"]}) == 4,
              "two concurrent runs get two more directories, four in all")
        check(len(attempts_of(root)) == 4,
              "and the root holds exactly those four attempts")
        check(digest_tree(one["attempt_dir"]) == before,
              "the concurrent pair did not touch the first attempt either")

        print("== C. the entry refuses before any engine starts (R4)")
        broken_dir = os.path.join(work, "broken")
        os.makedirs(broken_dir)
        refusals = []

        path = os.path.join(broken_dir, "bad.json")
        open(path, "w").write('{"schema": "consflow-job/2", oops')
        refusals.append(("bad JSON", path, "error", "bad-json"))

        legacy = dict(base, schema="consflow-job/1")
        path = os.path.join(broken_dir, "legacy.json")
        contract.atomic_write_json(path, legacy)
        refusals.append(("a wave 1 request", path, "unsupported",
                         "unknown-version"))

        missing = json.loads(json.dumps(base))
        del missing["engine"]["ladder"]
        refusals.append(("no engine.ladder",
                         write_job(broken_dir, missing, "no-ladder.json"),
                         "error", "contract-violation"))

        typed = json.loads(json.dumps(base))
        typed["engine"]["timeout_s"] = "180"
        refusals.append(("timeout_s as a string",
                         write_job(broken_dir, typed, "str-timeout.json"),
                         "error", "contract-violation"))

        zero = json.loads(json.dumps(base))
        zero["engine"]["timeout_s"] = 0
        refusals.append(("timeout_s = 0",
                         write_job(broken_dir, zero, "zero-timeout.json"),
                         "error", "contract-violation"))

        absent = json.loads(json.dumps(base))
        del absent["engine"]["timeout_s"]
        refusals.append(("timeout_s absent altogether",
                         write_job(broken_dir, absent, "no-timeout.json"),
                         "error", "contract-violation"))

        wrong_hash = json.loads(json.dumps(base))
        wrong_hash["inputs"][0]["sha256"] = "f" * 64
        refusals.append(("an input hash that does not match the file",
                         write_job(broken_dir, wrong_hash, "bad-hash.json"),
                         "error", "input-changed"))

        edited = json.loads(json.dumps(base))
        edited["job_id"] = "0" * 64
        path = os.path.join(broken_dir, "edited.json")
        contract.atomic_write_json(path, edited)
        refusals.append(("a Job edited after it was fingerprinted", path,
                         "error", "identity-mismatch"))

        refuse_root = os.path.join(work, "root-refuse")
        for what, path, outcome, code in refusals:
            done, result = adapt(path, refuse_root)
            check(done.returncode == 0,
                  "%s: exit 0, because a Result WAS written" % what)
            check(result["outcome"] == outcome and result["verdict"] is None,
                  "%s: outcome %s, no verdict" % (what, outcome))
            check(result["reason"]["code"] == code,
                  "%s: reason code %s" % (what, code))
            check(result["identity"]["attempt_id"] and
                  result["request"]["sha256"],
                  "%s: the attempt and the request bytes are identified"
                  % what)
            check(no_engine_ran(result, result["attempt_dir"]),
                  "%s: no engine was started" % what)
        check(all(r["identity"]["job_id"] is None
                  for r in [adapt(refusals[0][1], refuse_root)[1],
                            adapt(refusals[1][1], refuse_root)[1]]),
              "before a lawful identity exists, job_id is null and not "
              "invented")

        print("== D. a corrupted snapshot entry is caught, not reused")
        corrupt_root = os.path.join(work, "root-corrupt")
        _, seeded = adapt(base_path, corrupt_root)
        entry = seeded["verified_inputs"][0]["snapshot_path"]
        check(not os.access(entry, os.W_OK),
              "a published snapshot entry is read-only")
        # Deliberately lifted, to check that the store is VERIFIED and not
        # merely protected: a filesystem permission is not a proof.
        os.chmod(entry, 0o644)
        with open(entry, "a") as handle:
            handle.write("\n// TEST DATA, NOT A HARDWARE CASE: "
                         "adapter_contract_check corrupts one snapshot entry "
                         "to check that the store is verified, not trusted.\n")
        _, spoiled = adapt(base_path, corrupt_root)
        check(spoiled["outcome"] == "error" and
              spoiled["reason"]["code"] == "snapshot-corrupted",
              "a snapshot whose bytes stopped matching its name is an error")
        check(no_engine_ran(spoiled, spoiled["attempt_dir"]),
              "and no engine ran on it")

        print("== E. an unwritable output root produces no Result, loudly")
        locked = os.path.join(work, "locked")
        os.makedirs(locked)
        os.chmod(locked, 0o500)
        try:
            done, _ = adapt(base_path, os.path.join(locked, "root"),
                            expect_zero=False)
            check(done.returncode == 2,
                  "an unwritable root exits 2, not 0")
            check("NO RESULT WAS WRITTEN" in done.stderr,
                  "and stderr says plainly that there is no Result")
        finally:
            os.chmod(locked, 0o700)

        print("== F. the engine reads the snapshot, not the source tree")
        # A private copy of the design, so the source this section edits is
        # its own and no shared corpus is touched.
        private = os.path.join(work, "private")
        os.makedirs(private)
        design = os.path.join(private, "sby_unit_design.v")
        shutil.copyfile(os.path.join(ROOT, "test/tools/sby_unit_design.v"),
                        design)
        bound = json.loads(json.dumps(base))
        bound["inputs"][0]["path"] = design
        bound["inputs"][0]["sha256"] = contract.sha256_file(design)
        bound_path = write_job(private, bound, "bound.json")
        bind_root = os.path.join(work, "root-bind")
        attempt_id, attempt_dir = contract.new_attempt_dir(bind_root)
        verified, view = contract.snapshot_inputs(
            json.load(open(bound_path)), bind_root, attempt_dir)
        original = contract.sha256_file(design)
        with open(design, "a") as handle:
            handle.write("\n// TEST DATA, NOT A HARDWARE CASE: "
                         "adapter_contract_check edits its own copy of the "
                         "design after validation, to check that the run is "
                         "bound to the snapshot.\n")
        check(contract.sha256_file(design) != original,
              "the source file really did change after validation")
        # The controlled reader: read the bytes the way a backend would, from
        # the paths the backend is handed. U2 repeats this against the real
        # sby and ebmc command lines.
        for entry in verified:
            check(contract.sha256_file(entry["execution_path"]) ==
                  entry["sha256"],
                  "the execution copy of %s still hashes to the verified "
                  "content" % os.path.basename(entry["original_path"]))
        check(all(entry["execution_path"].startswith(attempt_dir) and
                  entry["snapshot_path"].startswith(
                      os.path.join(bind_root, "inputs"))
                  for entry in verified),
              "every path handed to a backend points into the snapshot store "
              "or its execution view, never at the source tree")

        print("== G. the execution view keeps the include search order")
        # TEST DATA, NOT A HARDWARE CASE: a nested include tree built to
        # check path layout. It is not compiled and states nothing about
        # hardware.
        tree = os.path.join(work, "inc")
        for relative, body in (("a/h.vh", "// A\n"),
                               ("b/h.vh", "// B\n"),
                               ("b/sub/deep.vh", "// deep\n")):
            full = os.path.join(tree, relative)
            os.makedirs(os.path.dirname(full), exist_ok=True)
            open(full, "w").write(body)
        nested = json.loads(json.dumps(base))
        nested["frontend"]["include_order"] = [os.path.join(tree, "a"),
                                               os.path.join(tree, "b")]
        for relative, index in (("a/h.vh", 0), ("b/sub/deep.vh", 1)):
            full = os.path.join(tree, relative)
            nested["inputs"].insert(0, {
                "role": "include", "path": full,
                "sha256": contract.sha256_file(full),
                "include_dir_index": index})
        nested_path = write_job(tree, nested, "nested.json")
        view_root = os.path.join(work, "root-view")
        _, view_dir = contract.new_attempt_dir(view_root)
        verified, view = contract.snapshot_inputs(
            json.load(open(nested_path)), view_root, view_dir)
        check([os.path.basename(d) for d in view["include_order"]] ==
              ["a", "b"],
              "include_order is remapped in order, not sorted or de-duplicated")
        deep = [entry for entry in verified
                if entry["original_path"].endswith("deep.vh")][0]
        check(deep["execution_path"].endswith(os.path.join("b", "sub",
                                                           "deep.vh")),
              "a nested include keeps its nesting under the execution root")
        check(deep["execution_path"].startswith(view["include_order"][1]),
              "and it sits under the include directory it was found in")
        check(open(deep["execution_path"]).read() == "// deep\n",
              "with its contents intact")
        both_h = sorted(entry["execution_path"] for entry in verified
                        if entry["original_path"].endswith("h.vh"))
        check(len(both_h) == 1 and both_h[0].startswith(
            view["include_order"][0]),
              "two same-named headers in two directories stay distinct: the "
              "one the Job names resolves under its own directory")

        print("== H. a wave 2 Result is a wave 2 Result")
        for name, result in (("a proved run", first),
                             ("a refused run", spoiled)):
            check(contract.validate_result(result) == [],
                  "%s satisfies %s" % (name, contract.RESULT_SCHEMA))
        check(first["limits"]["wall_s"] == 180.0 and
              first["timing"]["budget_s"] == 180.0,
              "a configured total limit is reported as itself")
        nolimit_dir, nolimit = generate(work, out, log, "jobs-nolimit")
        job = nolimit["p_clear_zeroes"]
        _, unlimited = adapt(
            os.path.join(nolimit_dir, job["job_id"] + ".json"),
            os.path.join(work, "root-nolimit"))
        check(job["engine"]["timeout_s"] is None,
              "no --timeout means the Job records null, not 60 (spec 6.1)")
        check(unlimited["timing"]["budget_s"] is None and
              unlimited["limits"]["wall_s"] is None,
              "and the Result reports null, not a deadline nobody set")
        check(unlimited["evidence"]["after_deadline"] is None,
              "with no budget there is nothing to be after: null, not false")
        check(job["job_id"] != base["job_id"],
              "null and 180 are different configurations with different "
              "identities")

    print("\n%d checks passed" % passes)
    if failures:
        print("%d FAILED:" % len(failures))
        for what in failures:
            print("  - " + what)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
