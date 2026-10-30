#!/usr/bin/env python3
"""Turn a broadcast run's products into engine Jobs -- SPEC-engine-adapter S1.

A Job is ONE PROPERTY AT ONE INSTANCE, complete enough that a backend can
check it without asking anybody anything: the files to compile, the label to
select, the premises in force, the clock and reset, the budget.  The adapter
consumes Jobs; it does not lower properties, recover graphs, or pick targets.

WHAT IS AND IS NOT A JOB (Astra R1, ruled at checkpoint 1).  "One Full landing
per Job" is too loose: a landing is a statement about ARRIVAL, and arrival is
not the same question as "is there an executable complete assertion here?".
So a Job is generated for a Tier-1 entry the product states as an `assert',
and for nothing else:

    an assume the product plants          -> no Job. It is a premise, and it
                                             appears in the premises[] of
                                             every Job at that instance.
    a Tier-2 note                         -> no Job. Nothing arrived whole.
    a shape with no SystemVerilog form    -> no Job; the product has no
                                             sentence to check.

Everything not generated is written down with its reason in `skipped[]`,
because a target list that silently omits things is a target list nobody can
audit.

WHAT THE PREMISES FIELD IS AND IS NOT.  It carries the premises the PRODUCT
says are in force, with the route each came down and the discharge status the
run recorded -- copied, not judged.  A premise list is not a claim that those
premises are proved; the result an engine returns is a result IN THAT LOCAL
ENVIRONMENT, and `discharge_status' is there so a reader can see what the
environment was worth.

CONTRACT /2 (SPEC-engine-adapeter-wave2 D1).  A Job no longer carries a
`work_dir'.  The Job says WHAT to check; the caller says where the output
goes (`engine_adapter.py run --job F --out ROOT').  `job_id' is now the full
SHA256 of the canonical Job -- every semantic input, including the contents
of every design file, the premises, the setup, the whole engine
configuration and the budget.  Change any one of them and it is a different
problem with a different identity; change only the output directory and it is
the same problem.  The rules live in scripts/consflow_contract.py, which the
generator, the adapter and the checks all import, so there is one contract
rather than three opinions.

THE ENGINE CONFIGURATION IS EXPLICIT.  A Job that leaves `method' empty is
not a request for the default, it is a request that does not say what to run.
So this generator writes the defaults INTO the Job and lists what it filled
in under `provenance.defaults_applied'.  `timeout_s' is the exception in one
direction: when the caller sets no total limit the Job records null, which
means "no total deadline", and no 60 seconds is invented on anybody's behalf.

USAGE
-----
    python3 scripts/consflow_jobs.py --out RESULT_DIR --log LOG_DIR \
        --design FILE [--design FILE ...] --jobs JOBS_DIR \
        [--engine sby|ebmc] [--whole-design INSTANCE]

Writes `<jobs>/<job_id>.json` per target and `<jobs>/index.json` listing the
jobs and the skipped entries.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import consflow_contract as contract
# ONE PARSER, imported by the generator that writes Jobs and by the adapter
# that runs them. A second copy is a second thing that can be wrong about the
# same file format (review R9).
from consflow_product import (clock_model_of, parse_product,     # noqa: F401
                              reset_of, sha256, sha256_text)

SCHEMA = contract.JOB_SCHEMA
GENERATOR = "scripts/consflow_jobs.py"

# The default the generator fills in when the caller names no method or
# solver, per backend. `null' as a solver means THIS METHOD TAKES NONE.
DEFAULT_METHOD = {"sby": "smtbmc", "ebmc": "k-induction", "fake": "smtbmc"}
DEFAULT_SOLVER = {"sby": "boolector", "ebmc": "builtin", "fake": "boolector"}
# Methods that drive their own engine and accept no separate solver.
SOLVERLESS = ("abc pdr", "aig", "bdd")

def engine_config(args):
    """The engine block, every field explicit, and what was filled in."""
    applied = []
    method = args.method
    if method is None:
        method = DEFAULT_METHOD[args.engine]
        applied.append("engine.method=%s" % method)
    solver = args.solver
    if solver is None and not args.solver_given:
        if method in SOLVERLESS:
            solver = None
            applied.append("engine.solver=null (%s takes no solver)" % method)
        else:
            solver = DEFAULT_SOLVER[args.engine]
            applied.append("engine.solver=%s" % solver)
    memory = args.memory
    if getattr(args, "no_memory_limit", False):
        memory = None
    elif memory is None:
        memory = 32.0
        applied.append("engine.memory_gb=%s" % memory)
    # NO DEFAULT TOTAL BUDGET. null means the caller set none; a 60 that
    # nobody asked for would be indistinguishable from one they did.
    if args.timeout is None:
        applied.append("engine.timeout_s=null (no total limit was requested)")
    return {
        "name": args.engine,
        "method": method,
        "solver": solver,
        "ladder": [list(rung) for rung in json.loads(args.ladder)],
        "timeout_s": args.timeout,
        "memory_gb": memory,
    }, applied


def premises_for(entry, assumes, head, compiled):
    """Every premise the backends will actually compile, never judged.

    `compiled' is the product's whole assume list, in file order. sby emits
    an assume for every assume BLOCK and ebmc is handed the whole product, so
    an assume this target's `// premises:' line does not mention is in force
    all the same -- `scope' says which is which (review B1-1).
    """
    out = []
    for line in head["derived_premises"]:
        out.append({"label": None, "text": line, "kind": "derived",
                    "scope": "derived-from-design",
                    "source_entry": None, "route": None, "arrival": None,
                    "clock": None, "clock_edge": None,
                    "discharge_status": "derived-from-design",
                    "evidence_ref": None})
    named = set(entry["premises"])
    for label in compiled:
        assume = assumes.get(label)
        # A LIFTED GUARANTEE IS ITS OWN KIND. It is compiled alongside the
        # product like any other assume, and what makes it different is that
        # the product says which proof it stands on -- so the Job says so
        # too, and never disguises it as one of the other two (SPEC-lift D3).
        if assume is not None and assume.get("guarantee"):
            out.append({
                "label": label, "text": assume["body"],
                "kind": "lifted-guarantee",
                "scope": "compiled-with-product",
                "source_entry": assume["source_entry"],
                "route": assume["route"], "arrival": assume["arrival"],
                "clock": assume["clock"], "clock_edge": assume["clock_edge"],
                "discharge_status": "proved",
                "evidence_ref": assume["guarantee"],
            })
            continue
        if assume is not None and assume.get("environment_relation"):
            out.append({"label": label, "text": assume["body"],
                        "kind": "environment-relation", "scope": "compiled-with-product",
                        "source_entry": assume["source_entry"], "route": assume["route"],
                        "arrival": assume["arrival"], "clock": assume["clock"],
                        "clock_edge": assume["clock_edge"], "discharge_status": assume["proof"],
                        "evidence_ref": assume["environment_relation"]})
            continue
        if assume is not None and assume.get("design_binding"):
            from consflow_product import design_binding_ref
            out.append({"label": label, "text": assume["body"], "kind": "design-binding",
                        "scope": "derived-from-design", "source_entry": None,
                        "route": None, "arrival": None, "clock": assume["clock"],
                        "clock_edge": assume["clock_edge"], "discharge_status": "design-fixed",
                        "evidence_ref": design_binding_ref(assume["design_binding"])})
            continue
        scope = "named-by-target" if label in named else "compiled-with-product"
        if assume is None:
            out.append({"label": label, "text": None,
                        "kind": "transported-assume", "scope": "named-but-absent",
                        "source_entry": None,
                        "route": None, "arrival": None,
                        "clock": None, "clock_edge": None,
                        "discharge_status": "named-but-absent",
                        "evidence_ref": None})
            continue
        out.append({
            "label": label,
            "text": assume["body"],
            "kind": "transported-assume",
            "scope": scope,
            "source_entry": assume["source_entry"],
            "route": assume["route"],
            "arrival": assume["arrival"],
            "clock": assume["clock"],
            "clock_edge": assume["clock_edge"],
            # COPIED. `proof:' is what the run recorded about this assume --
            # `assumed here; trusted (host promise ...)', a verdict, or
            # `unknown'. It is not this generator's judgment and not a claim
            # that the premise is proved.
            "discharge_status": assume["proof"],
            # Where the run recorded that status. There is no such file in
            # this generator's inputs yet, so it says so instead of pointing
            # at something that does not exist.
            "evidence_ref": None,
        })
    return out


def inputs_for(product, args):
    """The ordered compile inputs, each with the SHA256 of its contents.

    Order is part of the identity because it is part of the compile: the
    canonical form keeps array order for exactly this reason.
    """
    # One input set per generator invocation, shared by all property Jobs.
    # The generator never rewrites these files; do not reread a chip netlist
    # for every assertion just to repeat the same provenance digest.
    digests = vars(args).setdefault('_input_digests', {})
    def identity(path):
        path = os.path.abspath(path)
        if path not in digests:
            digests[path] = sha256(path)
        return digests[path]
    entries = []
    for design in args.design:
        entries.append({"role": "design", "path": os.path.abspath(design),
                        "sha256": identity(design), "include_dir_index": None})
    for harness in args.harness:
        entries.append({"role": "harness", "path": os.path.abspath(harness),
                        "sha256": identity(harness), "include_dir_index": None})
    directories = [os.path.abspath(d) for d in args.include]
    for header in args.include_file:
        full = os.path.abspath(header)
        owner = None
        for index, directory in enumerate(directories):
            if full.startswith(directory + os.sep):
                owner = index
                break
        entries.append({"role": "include", "path": full,
                        "sha256": identity(header), "include_dir_index": owner})
    entries.append({"role": "product", "path": os.path.abspath(product),
                    "sha256": identity(product), "include_dir_index": None})
    return entries


def jobs_for_product(path, args):
    head, entries = parse_product(path)
    assume_entries = [e for e in entries if e["keyword"] == "assume"]
    assumes = {e["label"]: e for e in assume_entries}
    compiled = [e["label"] for e in assume_entries]
    engine, applied = engine_config(args)
    jobs, skipped = [], []

    for entry in entries:
        if entry["keyword"] == "assume":
            skipped.append({"label": entry["label"],
                            "source_entry": entry["source_entry"],
                            "instance": head["instance"],
                            "kind": "not-an-obligation",
                            "reason": "premise, not an obligation: the product "
                                      "plants it as an assumption at this "
                                      "instance"})
            continue
        if not entry["body"]:
            skipped.append({"label": entry["label"],
                            "source_entry": entry["source_entry"],
                            "instance": head["instance"],
                            "reason": "no SystemVerilog sentence in the product"})
            continue

        job = {
            "schema": SCHEMA,
            "job_id": "0" * 64,          # replaced below, once the body is set
            "target": {
                "source_entry": entry["source_entry"],
                "instance": head["instance"],
                "label": entry["label"],
                "module": head["module"],
                "top": head["wrapper"],
                "sentence": entry["body"],
                "sentence_sha256": sha256_text(entry["body"]),
            },
            "inputs": inputs_for(path, args),
            "frontend": {
                "include_order": [os.path.abspath(d) for d in args.include],
                "defines": args.defines,
                "systemverilog": not args.verilog,
            },
            "premises": premises_for(entry, assumes, head, compiled),
            "setup": {
                "clock": entry["clock"],
                "clock_edge": entry["clock_edge"],
                "clock_model": clock_model_of(entry, assumes),
                "reset": reset_of(head, entries),
            },
            "engine": engine,
            "provenance": {
                "effective_config": {
                    "path": (os.path.abspath(args.effective_config)
                             if args.effective_config else None),
                    "sha256": (sha256(args.effective_config)
                               if args.effective_config else None),
                },
                "generator": GENERATOR,
                "defaults_applied": list(applied),
            },
        }
        # THE IDENTITY IS TAKEN LAST, over everything above. It is not a
        # summary of the target's name: two Jobs that differ only in a
        # premise, a solver or one byte of one design file get different
        # identities, which is what review R3 asked for.
        job["job_id"] = contract.job_id(job)
        jobs.append(job)
    return jobs, skipped


def validate(job):
    """The contract module's rules, not a second list kept in step by hand.

    Returns a list of "path: reason" lines, empty when the Job is valid.
    Identity is checked here too, because a generator that writes a job_id
    its own body does not hash has produced a file nobody can trust.
    """
    broken = ["%s: %s" % (e["path"] or "<document>", e["reason"])
              for e in contract.validate_job(job)]
    if not broken:
        recomputed = contract.job_id(job)
        if recomputed != job["job_id"]:
            broken.append("job_id: %s does not match the body, which hashes "
                          "to %s" % (job["job_id"], recomputed))
    return broken


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="the product directory")
    parser.add_argument("--log", help="the run's log directory")
    parser.add_argument("--design", action="append", default=[], required=True)
    parser.add_argument("--harness", action="append", default=[],
                        help="a testbench or driver compiled with the design")
    parser.add_argument("--include-file", action="append", default=[],
                        dest="include_file", metavar="FILE",
                        help="an include the design pulls in; its contents "
                             "enter the Job's identity like any other input")
    parser.add_argument("--jobs", required=True,
                        help="where the job files go")
    # `fake' is the controlled test backend of S5 (scripts/engines/fake.py).
    # It is offered here so that a Job aimed at it carries `fake' in its
    # identity rather than borrowing another backend's name.
    parser.add_argument("--engine", default="sby",
                        choices=("sby", "ebmc", "fake"))
    parser.add_argument("--solver", default=None,
                        help="the SMT solver, for methods that take one; "
                             "`--solver none' writes null explicitly")
    parser.add_argument("--method", default=None,
                        help="the engine path to run (sby: smtbmc, abc pdr; "
                             "ebmc: k-induction, bmc, aig, bdd)")
    parser.add_argument("--timeout", type=float, default=None, metavar="S",
                        help="the total limit for one attempt. Omitted means "
                             "NO total limit, and the Job records null; no "
                             "default is invented (spec 6.1)")
    memory = parser.add_mutually_exclusive_group()
    memory.add_argument("--memory", type=float, default=None)
    memory.add_argument("--no-memory-limit", action="store_true",
                        help="write engine.memory_gb=null; impose no memory limit")
    parser.add_argument("--ladder",
                        default='[["prove_d5","prove",5,null]]',
                        help='[[name, mode, depth, cap_s|null], ...]')
    parser.add_argument("--include", action="append", default=[])
    parser.add_argument("--define", action="append", default=[])
    parser.add_argument("--verilog", action="store_true")
    parser.add_argument("--binary", default=os.path.join("build", "veval"))
    parser.add_argument("--instance", help="only this instance")
    parser.add_argument("--whole-design-policy", default="drop-when-below",
                        choices=("drop-when-below", "keep"),
                        help="what to do with the whole-design instance's own "
                             "Jobs. `drop-when-below' is the historic rule: a "
                             "property that also lands below is not attempted "
                             "there. `keep' writes that Job, which is what an "
                             "independent root check and an ancestor replay "
                             "need (review R2).")
    parser.add_argument("--whole-design", metavar="INSTANCE",
                        help="the design under study, e.g. `sby_unit.u_dut'. "
                             "What happens to its own Jobs is decided by "
                             "--whole-design-policy")
    args = parser.parse_args()

    # `--solver none' is how a caller says "this method takes none" without
    # the shell's empty string being mistaken for "unset".
    args.solver_given = args.solver is not None
    if args.solver in ("none", "null"):
        args.solver = None
    args.defines = {}
    for define in args.define:
        name, _, value = define.partition("=")
        args.defines[name] = value

    args.effective_config = None
    if args.log:
        candidate = os.path.join(args.log, "effective_config.json")
        if os.path.exists(candidate):
            args.effective_config = candidate

    products = sorted(f for f in os.listdir(args.out) if f.endswith("_spec.sv"))
    if not products:
        raise SystemExit("no *_spec.sv under %s" % args.out)

    jobs_dir = args.jobs
    os.makedirs(jobs_dir, exist_ok=True)

    everything, skipped = [], []
    for name in products:
        found, missed = jobs_for_product(os.path.join(args.out, name), args)
        everything += found
        skipped += missed

    # THE WHOLE-DESIGN LANDING, under the tool's own rule rather than a new
    # one (src/prove/ProductProof.cpp:328-333). A property that landed at the
    # design under study AND somewhere below it is not attempted there:
    # proving the whole design monolithically is what this project is about
    # NOT doing, and a job for it would put the parity check (A5) out of step
    # with the path it is compared against. A property whose ONLY landing is
    # the whole design keeps its job -- the tool attempts that one, and a
    # silent exclusion would read like a result.
    if args.whole_design and args.whole_design_policy == "drop-when-below":
        elsewhere = {}
        for job in everything:
            if job["target"]["instance"] != args.whole_design:
                elsewhere[job["target"]["source_entry"]] = \
                    elsewhere.get(job["target"]["source_entry"], 0) + 1
        keep = []
        for job in everything:
            if (job["target"]["instance"] == args.whole_design and
                    elsewhere.get(job["target"]["source_entry"], 0) != 0):
                skipped.append({
                    "label": job["target"]["label"],
                    "source_entry": job["target"]["source_entry"],
                    "instance": job["target"]["instance"],
                    # WHY IT IS NOT HERE, in one word a consumer can branch
                    # on. `skipped-by-policy' says the landing is complete
                    # and this generator chose to leave it; a caller that
                    # needs the root check asks for `keep' and gets the Job
                    # (review R2). It is a different fact from a landing
                    # that was never complete.
                    "kind": "skipped-by-policy",
                    "policy": "drop-when-below",
                    "reason": "whole-design instance; monolithic proof is out "
                              "of scope, and this property lands below it "
                              "(ProductProof.cpp:328)"})
                continue
            keep.append(job)
        everything = keep

    if args.instance:
        skipped += [{"label": j["target"]["label"],
                     "source_entry": j["target"]["source_entry"],
                     "instance": j["target"]["instance"],
                     "kind": "not-requested",
                     "reason": "not the requested instance"}
                    for j in everything
                    if j["target"]["instance"] != args.instance]
        everything = [j for j in everything
                      if j["target"]["instance"] == args.instance]

    for job in everything:
        broken = validate(job)
        if broken:
            raise SystemExit("job %s does not satisfy %s:\n  %s"
                             % (job["job_id"], SCHEMA, "\n  ".join(broken)))
        contract.atomic_write_json(
            os.path.join(jobs_dir, job["job_id"] + ".json"), job)

    index = {
        "schema": contract.INDEX_SCHEMA,
        "products": [os.path.abspath(os.path.join(args.out, n)) for n in products],
        "jobs": [{"job_id": j["job_id"],
                  "job_id_short": contract.short_id(j["job_id"]),
                  "file": j["job_id"] + ".json",
                  "source_entry": j["target"]["source_entry"],
                  "instance": j["target"]["instance"],
                  "label": j["target"]["label"]} for j in everything],
        "skipped": skipped,
    }
    contract.atomic_write_json(os.path.join(jobs_dir, "index.json"), index)
    print("%d job(s), %d skipped -> %s" % (len(everything), len(skipped), jobs_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
