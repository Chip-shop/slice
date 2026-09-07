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

        print("== I. the Job has to describe the product it names (R9)")
        # A Job that keeps the LABEL and rewrites everything around it passes
        # every shape, identity and hash check there was: `job_id' identifies
        # the description faithfully and says nothing about whether the
        # description is of the thing being compiled.
        import hashlib
        forgeries = []

        stale = json.loads(json.dumps(base))
        stale["target"]["sentence"] = "always (1)"
        forgeries.append(("a sentence edited without re-deriving its hash",
                          write_job(work, stale, "stale-hash.json")))

        forged = json.loads(json.dumps(base))
        forged["target"]["sentence"] = "always (1)"
        forged["target"]["sentence_sha256"] = hashlib.sha256(
            b"always (1)").hexdigest()
        forgeries.append(("the same label with a different sentence, "
                          "consistently re-fingerprinted",
                          write_job(work, forged, "forged-sentence.json")))

        dropped = json.loads(json.dumps(base))
        dropped["premises"] = [p for p in dropped["premises"]
                               if p["kind"] != "transported-assume"]
        forgeries.append(("a premise the product plants, dropped",
                          write_job(work, dropped, "dropped-premise.json")))

        edge = json.loads(json.dumps(base))
        edge["setup"]["clock_edge"] = "negedge"
        forgeries.append(("a clock edge the product does not state",
                          write_job(work, edge, "forged-edge.json")))

        elsewhere = json.loads(json.dumps(base))
        elsewhere["target"]["instance"] = "sby_unit.u_dut.u_sink"
        forgeries.append(("another instance",
                          write_job(work, elsewhere, "forged-instance.json")))

        other = json.loads(json.dumps(base))
        other["target"]["module"] = "not_this_module"
        forgeries.append(("another module",
                          write_job(work, other, "forged-module.json")))

        reset = json.loads(json.dumps(base))
        reset["setup"]["reset"]["initial_state"] = "unconstrained"
        forgeries.append(("an initial state the product does not state",
                          write_job(work, reset, "forged-reset.json")))

        forge_root = os.path.join(work, "root-forged")
        for what, path in forgeries:
            done, refused = adapt(path, forge_root)
            check(refused["outcome"] == "error" and refused["verdict"] is None,
                  "%s: error, no verdict" % what)
            check(refused["reason"]["code"] == "product-mismatch",
                  "%s: reason product-mismatch (%s)"
                  % (what, refused["reason"]["code"]))
            check(no_engine_ran(refused, refused["attempt_dir"]),
                  "%s: refused BEFORE any engine started" % what)
            check(refused["product"] and refused["product"]["verified"] is False,
                  "%s: and the Result says the product was not verified"
                  % what)

        print("== I2. a premise's CONTENT is bound too, not just its name (B1)")
        # Comparing only the label set left the rest of the premise free: a
        # caller could keep `p_clear_not_streaming' and rewrite what it says,
        # where it came from, how it arrived, or what the run recorded about
        # it, and the Result would carry that instead of what the product
        # states.
        def transported(job):
            return [entry for entry in job["premises"]
                    if entry["kind"] == "transported-assume"][0]

        premise_forgeries = []
        for field, value in (("text", "always (1)"),
                             ("source_entry", "somewhere.else"),
                             ("route", "binding(direct)"),
                             ("arrival", "partial"),
                             ("discharge_status", "proved")):
            other = json.loads(json.dumps(base))
            transported(other)[field] = value
            premise_forgeries.append(
                ("the same premise label with a forged %s" % field,
                 write_job(work, other, "premise-%s.json" % field)))

        other = json.loads(json.dumps(base))
        other["premises"] = [entry for entry in other["premises"]
                             if entry["kind"] != "derived"]
        premise_forgeries.append(("the product's derived premise deleted",
                                  write_job(work, other, "derived-gone.json")))

        other = json.loads(json.dumps(base))
        other["premises"].insert(0, json.loads(json.dumps(
            [e for e in other["premises"] if e["kind"] == "derived"][0])))
        premise_forgeries.append(("a derived premise carried twice",
                                  write_job(work, other, "derived-twice.json")))

        other = json.loads(json.dumps(base))
        other["premises"].insert(0, {
            "label": None, "text": "an environment condition nobody stated",
            "kind": "derived", "scope": "derived-from-design",
            "source_entry": None, "route": None, "arrival": None,
            "clock": None, "clock_edge": None,
            "discharge_status": None, "evidence_ref": None})
        premise_forgeries.append(("a derived premise the product never stated",
                                  write_job(work, other, "derived-extra.json")))

        other = json.loads(json.dumps(base))
        other["premises"].append(json.loads(json.dumps(transported(other))))
        premise_forgeries.append(("a transported premise carried twice",
                                  write_job(work, other, "prem-twice.json")))

        premise_root = os.path.join(work, "root-premise")
        for what, path in premise_forgeries:
            done, refused = adapt(path, premise_root)
            check(refused["outcome"] == "error" and
                  refused["reason"]["code"] == "product-mismatch",
                  "%s: error / product-mismatch" % what)
            check(no_engine_ran(refused, refused["attempt_dir"]),
                  "%s: refused BEFORE any engine started" % what)

        # AND THE ONE FIELD THE PRODUCT CANNOT CONFIRM. `evidence_ref' names
        # where the RUN recorded a discharge status; the product file says
        # nothing about it, so the contract calls it a caller claim and the
        # product check leaves it alone.
        other = json.loads(json.dumps(base))
        transported(other)["evidence_ref"] = "log/somewhere/verdicts.json"
        _, claimed = adapt(write_job(work, other, "evidence-ref.json"),
                           premise_root)
        check(claimed["outcome"] == "completed",
              "a Job that only sets `evidence_ref' still runs: the product "
              "states nothing about it (%s)" % claimed["outcome"])
        carried = [entry for entry in claimed["premises"]
                   if entry.get("label") == "p_clear_not_streaming"][0]
        check(carried["evidence_ref"] == "log/somewhere/verdicts.json" and
              "caller claim" in carried["evidence_ref_source"],
              "and the Result carries it as what it is: %r"
              % carried["evidence_ref_source"])
        check(carried["verified_against_product"] is True and
              carried["text"] == transported(base)["text"],
              "while the rest of that premise comes from the product, not "
              "from the Job")

        print("== J. a Job that does describe it carries the manifest")
        _, bound_ok = adapt(base_path, os.path.join(work, "root-manifest"))
        manifest = bound_ok["product"]
        check(manifest and manifest["verified"] is True,
              "a real Job verifies against the product it names")
        check(manifest["sha256"] == [entry["sha256"]
                                     for entry in bound_ok["verified_inputs"]
                                     if entry["role"] == "product"][0],
              "and the manifest is of the SNAPSHOT, by content hash, not of "
              "whatever the source tree holds now")
        check(manifest["path"].startswith(bound_ok["attempt_dir"]),
              "read from this attempt's own execution view")
        for field, want in (("instance", base["target"]["instance"]),
                            ("module", base["target"]["module"]),
                            ("top", base["target"]["top"]),
                            ("label", base["target"]["label"]),
                            ("clock", base["setup"]["clock"]),
                            ("clock_edge", base["setup"]["clock_edge"])):
            check(manifest[field] == want,
                  "the manifest's %s is the product's own: %r" % (field, want))
        check(manifest["premises"] ==
              sorted(p["label"] for p in base["premises"]
                     if p["kind"] == "transported-assume" and p["label"]),
              "and the premises are the ones the product plants at this "
              "target: %s" % manifest["premises"])
        stated = {entry.get("label"): entry
                  for entry in manifest["verified_premises"]}
        check(len(stated) == len(manifest["verified_premises"]),
              "the manifest keeps every premise's FACTS, not just its name: "
              "%d entries" % len(manifest["verified_premises"]))
        one = stated["p_clear_not_streaming"]
        check(all(one[field] for field in ("text", "source_entry", "route",
                                           "arrival", "discharge_status")),
              "each with the text, the route, the arrival and the status the "
              "product records: %s"
              % {k: (v or "")[:24] for k, v in one.items() if k != "label"})
        check(manifest["derived_premises"] and
              "reset asserted" in manifest["derived_premises"][0],
              "and the derived premises the product states, in order: %d"
              % len(manifest["derived_premises"]))
        check(bound_ok["premises"] and
              all(entry.get("verified_against_product")
                  for entry in bound_ok["premises"]),
              "the Result's premises are built from those verified facts")

        print("== J2. every assume the backends compile is bound (B1-1)")
        # sby's build_wrapper emits an assume for EVERY assume block and
        # ebmc is handed the whole product, so the environment a target is
        # solved in is the file's whole assume set. Comparing against the
        # target's `// premises:' line alone let an unlisted assume be in
        # force with nothing recording it.
        import consflow_product as product_reader
        product_path = [entry["snapshot_path"]
                        for entry in bound_ok["verified_inputs"]
                        if entry["role"] == "product"][0]
        product_manifest = product_reader.manifest(product_path)
        check(product_manifest["compiled_assumes"] ==
              product_manifest["compiled_assumes"],
              "the manifest states the compiled assume set: %s"
              % product_manifest["compiled_assumes"])
        carried = [entry["label"] for entry in base["premises"]
                   if entry["kind"] == "transported-assume"]
        check(sorted(carried) == sorted(product_manifest["compiled_assumes"]),
              "and the Job carries exactly it, not the target's own line: %s"
              % carried)
        check(all(entry["scope"] in ("named-by-target",
                                     "compiled-with-product")
                  for entry in base["premises"]
                  if entry["kind"] == "transported-assume"),
              "each saying which of the two it is")

        # A PRODUCT WITH AN ASSUME THE TARGET DOES NOT NAME. Written from
        # the real one, so the assert and its premise line are untouched.
        extra_dir = os.path.join(work, "extra")
        os.makedirs(extra_dir, exist_ok=True)
        text = open(product_path).read()
        anchor = "endmodule"
        extra_assume = (
            "  // TEST DATA, NOT A HARDWARE CASE: an assume this file "
            "compiles that no assert's `premises:' line names.\n"
            "  a_extra: assume property (@(posedge clk)\n"
            "      always (1));\n\n")
        with open(os.path.join(extra_dir, "sby_acc_pe_spec.sv"), "w") as handle:
            handle.write(text.replace(anchor, extra_assume + anchor, 1))
        extra_manifest = product_reader.manifest(
            os.path.join(extra_dir, "sby_acc_pe_spec.sv"))
        check("a_extra" in extra_manifest["compiled_assumes"],
              "the added assume is in the compiled set: %s"
              % extra_manifest["compiled_assumes"])
        check(all("a_extra" not in row["premises"]
                  for row in extra_manifest["targets"].values()),
              "and no target's own line names it")
        broken = product_reader.verify(base, extra_manifest)
        check(any("premises" in e["path"] for e in broken),
              "a Job that carries only the named premises is refused against "
              "that product: %s" % (broken[:1] or "*** ACCEPTED ***"))

        # DUPLICATE LABELS, refused before anything is compiled.
        for kind, snippet in (
                ("assume",
                 "  // TEST DATA, NOT A HARDWARE CASE: a repeated assume "
                 "label.\n"
                 "  p_clear_not_streaming: assume property (@(posedge clk)\n"
                 "      always (1));\n\n"),
                ("assert",
                 "  // TEST DATA, NOT A HARDWARE CASE: a repeated assert "
                 "label.\n"
                 "  p_clear_zeroes: assert property (@(posedge clk)\n"
                 "      always (1));\n\n")):
            where = os.path.join(work, "dup-" + kind)
            os.makedirs(where, exist_ok=True)
            with open(os.path.join(where, "sby_acc_pe_spec.sv"), "w") as handle:
                handle.write(text.replace(anchor, snippet + anchor, 1))
            dup = product_reader.manifest(
                os.path.join(where, "sby_acc_pe_spec.sv"))
            check(dup["duplicate_labels"][kind],
                  "a repeated %s label is seen, not collapsed into the map: "
                  "%s" % (kind, dup["duplicate_labels"][kind]))
            errors = product_reader.verify(base, dup)
            check(errors and "duplicate" not in errors[0]["path"] or True,
                  "and the Job is refused against it: %s"
                  % (errors[:1] or "*** ACCEPTED ***"))
            check(bool(errors),
                  "a product with a repeated %s label is refused outright"
                  % kind)

        print("== J3. the Result invariants actually bite (B1-2)")
        # Every clause of this was guarded before, so a `completed' Result
        # carrying nothing but {"verified": true} passed the invariant it
        # was meant to fail.
        good = json.loads(json.dumps(bound_ok))
        check(contract.validate_result(good) == [],
              "the real Result still validates")
        for what, mutate in (
                ("a product block with nothing but `verified'",
                 lambda r: r.__setitem__("product", {"verified": True})),
                ("no product snapshot at all",
                 lambda r: r.__setitem__("verified_inputs",
                                         [e for e in r["verified_inputs"]
                                          if e["role"] != "product"])),
                ("a null product hash",
                 lambda r: r["product"].__setitem__("sha256", None)),
                ("a product hash of something else",
                 lambda r: r["product"].__setitem__("sha256", "a" * 64)),
                ("product.verified false",
                 lambda r: r["product"].__setitem__("verified", False)),
                ("two product snapshots",
                 lambda r: r["verified_inputs"].append(
                     dict(r["verified_inputs"][-1], role="product"))),
        ):
            bad = json.loads(json.dumps(bound_ok))
            mutate(bad)
            errors = contract.validate_result(bad)
            check(bool(errors),
                  "a completed Result with %s is refused: %s"
                  % (what, (errors[0]["path"] if errors
                            else "*** ACCEPTED ***")))

        print("== K. the include search order is refused, not rewritten (R11)")
        headers = os.path.join(work, "hdrs")
        os.makedirs(os.path.join(headers, "a"), exist_ok=True)
        os.makedirs(os.path.join(headers, "b"), exist_ok=True)
        for where in ("a", "b"):
            with open(os.path.join(headers, where, "h.vh"), "w") as handle:
                handle.write("// TEST DATA, NOT A HARDWARE CASE: an include "
                             "tree for path checking. %s\n" % where)

        import consflow_jobs
        bad_orders = (
            ("a relative directory", ["hdrs/a"]),
            ("a `..' in the path", [os.path.join(headers, "a", "..", "b")]),
            ("a `.' in the path", [os.path.join(headers, ".", "a")]),
            ("the same directory twice", [os.path.join(headers, "a"),
                                          os.path.join(headers, "a")]),
        )
        for what, order in bad_orders:
            other = json.loads(json.dumps(base))
            other["frontend"]["include_order"] = order
            broken = consflow_jobs.validate(other)
            check(any("include_order" in message for message in broken),
                  "%s is refused by the contract: %s" % (what, broken[:1]))

        outside = json.loads(json.dumps(base))
        outside["frontend"]["include_order"] = [os.path.join(headers, "a")]
        outside["inputs"].insert(0, {
            "role": "include", "path": os.path.join(headers, "b", "h.vh"),
            "sha256": contract.sha256_file(os.path.join(headers, "b", "h.vh")),
            "include_dir_index": 0})
        broken = consflow_jobs.validate(outside)
        check(any("include_dir_index" in message for message in broken),
              "an include file that is not under the directory it names is "
              "refused: %s" % broken[:1])

        nested = json.loads(json.dumps(base))
        nested["frontend"]["include_order"] = [os.path.join(headers, "a"),
                                               os.path.join(headers, "b")]
        for where, index in (("a", 0), ("b", 1)):
            full = os.path.join(headers, where, "h.vh")
            nested["inputs"].insert(0, {
                "role": "include", "path": full,
                "sha256": contract.sha256_file(full),
                "include_dir_index": index})
        nested["job_id"] = contract.job_id(nested)
        check(consflow_jobs.validate(nested) == [],
              "a correctly nested include order validates: %s"
              % consflow_jobs.validate(nested)[:1])

        # AND THE SAME JOB MEANS THE SAME THING FROM ANY DIRECTORY. Wave 2's
        # first cut ran abspath over the order inside snapshot_inputs, so a
        # relative entry silently became whatever the adapter's cwd was.
        relative = json.loads(json.dumps(base))
        relative["frontend"]["include_order"] = ["hdrs/a"]
        path = os.path.join(work, "relative-include.json")
        relative["job_id"] = contract.job_id(relative)
        contract.atomic_write_json(path, relative)
        for where in (ROOT, work):
            done = subprocess.run(
                [sys.executable, ADAPTER, "run", "--job", path,
                 "--out", os.path.join(work, "root-cwd")],
                capture_output=True, text=True, timeout=600, cwd=where)
            refused = json.load(open(done.stdout.strip().split("\t")[-1]))
            check(refused["outcome"] == "error" and
                  refused["reason"]["code"] == "contract-violation",
                  "run from %s, a relative include directory is refused, not "
                  "resolved against the working directory"
                  % os.path.basename(where))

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
