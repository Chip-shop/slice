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
import hashlib
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import consflow_contract as contract

SCHEMA = contract.JOB_SCHEMA
GENERATOR = "scripts/consflow_jobs.py"

# The default the generator fills in when the caller names no method or
# solver, per backend. `null' as a solver means THIS METHOD TAKES NONE.
DEFAULT_METHOD = {"sby": "smtbmc", "ebmc": "k-induction", "fake": "smtbmc"}
DEFAULT_SOLVER = {"sby": "boolector", "ebmc": "builtin", "fake": "boolector"}
# Methods that drive their own engine and accept no separate solver.
SOLVERLESS = ("abc pdr", "aig", "bdd")

# The product's own header and entry lines. These are the shapes broadcast D5
# writes; a change there has to change here, which is why the check reads a
# real product rather than a fixture.
HEADER = {
    "module": re.compile(r"^// module:\s+(\S+)", re.M),
    "instance": re.compile(r"^// instance:\s+(\S+)", re.M),
    "boundary": re.compile(r"^// boundary:\s+(\S+)(?:\s+\((.*)\))?\s*$", re.M),
    "depth": re.compile(r"^// depth:\s+(\d+)", re.M),
    "binary": re.compile(r"^// binary:\s+([0-9a-f]{64})", re.M),
}
WRAPPER = re.compile(r"^module\s+(\w+)\s*\(", re.M)
# The entry's first line. The body is read by scanning to the closing `);',
# not by a regex: a property is pretty-printed over as many lines as it needs
# and the last one carries the `);' with it, which no single pattern reads
# without also swallowing the next entry.
ENTRY_HEAD = re.compile(
    r"^  (?P<label>\w+):\s+(?P<keyword>assert|assume)\s+property\s+"
    r"\(@\((?P<edge>posedge|negedge)\s+(?P<clock>\w+)\)\s*$")
DERIVED = re.compile(r"^  // premise:\s+(.*)$", re.M)


def sha256(path):
    if not path or not os.path.exists(path):
        return None
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def comment_field(comments, name):
    match = re.search(r"^  // %s:\s*(.*)$" % re.escape(name), comments, re.M)
    return match.group(1).strip() if match else None


def route_pairs(comments):
    """The `//   a -> b' lines under a `route:' line, in order."""
    return re.findall(r"^  //   (\S+ -> \S+)$", comments, re.M)


def parse_product(path):
    text = open(path).read()
    head = {}
    for name, pattern in HEADER.items():
        match = pattern.search(text)
        head[name] = match.group(1) if match else None
    boundary = HEADER["boundary"].search(text)
    head["boundary_spec"] = boundary.group(2) if boundary and boundary.group(2) else None
    wrapper = WRAPPER.search(text)
    head["wrapper"] = wrapper.group(1) if wrapper else None
    head["derived_premises"] = DERIVED.findall(text)

    entries = []
    lines = text.splitlines()
    comments = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if line.lstrip().startswith("//"):
            comments.append(line)
            index += 1
            continue
        match = ENTRY_HEAD.match(line)
        if match is None:
            if not line.strip():
                pass          # a blank line does not end the comment block
            else:
                comments = []  # any other code line does
            index += 1
            continue
        body = []
        index += 1
        while index < len(lines):
            body.append(lines[index])
            if lines[index].rstrip().endswith(");"):
                index += 1
                break
            index += 1
        block = "\n".join(comments)
        text_of = " ".join(" ".join(body).split())
        entries.append({
            "label": match.group("label"),
            "keyword": match.group("keyword"),
            "clock": match.group("clock"),
            "clock_edge": match.group("edge"),
            # The sentence as the file states it, minus the closing `);'.
            "body": text_of[:-2].strip() if text_of.endswith(");") else text_of,
            "source_entry": comment_field(block, "from"),
            "route": comment_field(block, "route"),
            "route_pairs": route_pairs(block),
            "arrival": comment_field(block, "arrival"),
            "premises": (comment_field(block, "premises") or "").split(),
            "proof": comment_field(block, "proof"),
        })
        comments = []
    return head, entries


def reset_of(head, entries):
    """The reset the product states, from the derived-premise line.

    Read, not guessed: the line is written by prove::environment() and names
    the boundary entry it came from. When there is none the field says so
    rather than naming a signal nobody stated.
    """
    for line in head["derived_premises"]:
        match = re.search(r"reset asserted at the initial instant, from `(\S+)'", line)
        if match:
            return {"kind": "reset-contract", "source_entry": match.group(1),
                    "initial_state": "reset-asserted-at-0", "text": line}
    # NOT `none'. The product states a reset contract or it states nothing;
    # it never states that there is no reset. `not-provided' is the fact,
    # and the model that follows from it is an unconstrained initial state.
    return {"kind": "not-provided", "source_entry": None,
            "initial_state": "unconstrained", "text": None}


def clock_model_of(entry, assumes):
    """What the product DECLARES about clocks at this target.

    The target sentence names one clock; each premise the target carries
    names its own. When they agree the Job says so and gives U3 the single
    clock it needs for a sampling relation. When they disagree the Job says
    that instead. Nothing here is inferred from a waveform.
    """
    clocks = {entry["clock"]}
    for label in entry["premises"]:
        assume = assumes.get(label)
        if assume:
            clocks.add(assume["clock"])
    clocks.discard(None)
    if not clocks:
        return "not-provided"
    return "single-declared-clock" if len(clocks) == 1 \
        else "multiple-declared-clocks"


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
    if memory is None:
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


def premises_for(entry, assumes, head):
    """Copied from the product, never judged. See the module docstring."""
    out = []
    for line in head["derived_premises"]:
        out.append({"label": None, "text": line, "kind": "derived",
                    "source_entry": None, "route": None, "arrival": None,
                    "discharge_status": "derived-from-design",
                    "evidence_ref": None})
    for label in entry["premises"]:
        assume = assumes.get(label)
        if assume is None:
            out.append({"label": label, "text": None,
                        "kind": "transported-assume", "source_entry": None,
                        "route": None, "arrival": None,
                        "discharge_status": "named-but-absent",
                        "evidence_ref": None})
            continue
        out.append({
            "label": label,
            "text": assume["body"],
            "kind": "transported-assume",
            "source_entry": assume["source_entry"],
            "route": assume["route"],
            "arrival": assume["arrival"],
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
    entries = []
    for design in args.design:
        entries.append({"role": "design", "path": os.path.abspath(design),
                        "sha256": sha256(design), "include_dir_index": None})
    for harness in args.harness:
        entries.append({"role": "harness", "path": os.path.abspath(harness),
                        "sha256": sha256(harness), "include_dir_index": None})
    directories = [os.path.abspath(d) for d in args.include]
    for header in args.include_file:
        full = os.path.abspath(header)
        owner = None
        for index, directory in enumerate(directories):
            if full.startswith(directory + os.sep):
                owner = index
                break
        entries.append({"role": "include", "path": full,
                        "sha256": sha256(header), "include_dir_index": owner})
    entries.append({"role": "product", "path": os.path.abspath(product),
                    "sha256": sha256(product), "include_dir_index": None})
    return entries


def jobs_for_product(path, args):
    head, entries = parse_product(path)
    assumes = {e["label"]: e for e in entries if e["keyword"] == "assume"}
    engine, applied = engine_config(args)
    jobs, skipped = [], []

    for entry in entries:
        if entry["keyword"] == "assume":
            skipped.append({"label": entry["label"],
                            "source_entry": entry["source_entry"],
                            "instance": head["instance"],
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
                "sentence_sha256": contract.sha256_text(entry["body"]),
            },
            "inputs": inputs_for(path, args),
            "frontend": {
                "include_order": [os.path.abspath(d) for d in args.include],
                "defines": args.defines,
                "systemverilog": not args.verilog,
            },
            "premises": premises_for(entry, assumes, head),
            "setup": {
                "clock": entry["clock"],
                "clock_edge": entry["clock_edge"],
                "clock_model": clock_model_of(entry, assumes),
                "reset": reset_of(head, entries),
            },
            "engine": engine,
            "provenance": {
                "veval_binary_sha256": head["binary"],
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
    parser.add_argument("--memory", type=float, default=None)
    parser.add_argument("--ladder",
                        default='[["prove_d5","prove",5,null]]',
                        help='[[name, mode, depth, cap_s|null], ...]')
    parser.add_argument("--include", action="append", default=[])
    parser.add_argument("--define", action="append", default=[])
    parser.add_argument("--verilog", action="store_true")
    parser.add_argument("--binary", default=os.path.join("build", "veval"))
    parser.add_argument("--instance", help="only this instance")
    parser.add_argument("--whole-design", metavar="INSTANCE",
                        help="the design under study, e.g. `sby_unit.u_dut'. "
                             "A property landing there AND below it gets no "
                             "job, under the tool's own rule")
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
    if args.whole_design:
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
