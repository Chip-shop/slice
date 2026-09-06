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

USAGE
-----
    python3 scripts/consflow_jobs.py --out RESULT_DIR --log LOG_DIR \
        --design FILE [--design FILE ...] --work WORK_DIR \
        [--engine sby|ebmc] [--jobs JOBS_DIR] [--whole-design INSTANCE]

Writes `<jobs>/<job_id>.json` per target and `<jobs>/index.json` listing the
jobs and the skipped entries.
"""

import argparse
import hashlib
import json
import os
import re
import sys

SCHEMA = "consflow-job/1"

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


def fingerprint(*parts):
    return hashlib.sha256("\0".join(p or "" for p in parts).encode()).hexdigest()[:16]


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
    return {"kind": "none", "source_entry": None,
            "initial_state": "unconstrained", "text": None}


def premises_for(entry, assumes, head):
    """Copied from the product, never judged. See the module docstring."""
    out = []
    for line in head["derived_premises"]:
        out.append({"label": None, "text": line, "kind": "derived",
                    "source_entry": None, "route": None, "arrival": None,
                    "discharge_status": "derived-from-design"})
    for label in entry["premises"]:
        assume = assumes.get(label)
        if assume is None:
            out.append({"label": label, "text": None, "kind": "transported-assume",
                        "source_entry": None, "route": None, "arrival": None,
                        "discharge_status": "named-but-absent"})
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
        })
    return out


def jobs_for_product(path, args):
    head, entries = parse_product(path)
    assumes = {e["label"]: e for e in entries if e["keyword"] == "assume"}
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

        identity = fingerprint(entry["source_entry"], head["instance"],
                               entry["label"], entry["body"],
                               head["binary"], args.engine)
        job = {
            "schema": SCHEMA,
            "job_id": identity,
            "target": {
                "source_entry": entry["source_entry"],
                "instance": head["instance"],
                "label": entry["label"],
                "module": head["module"],
                "content": fingerprint(entry["body"]),
                "sentence": entry["body"],
            },
            "design": {
                "files": [{"path": os.path.abspath(f), "sha256": sha256(f)}
                          for f in args.design],
                "product": {"path": os.path.abspath(path), "sha256": sha256(path),
                            "top": head["wrapper"]},
                "include_paths": args.include, "defines": args.define,
                "systemverilog": not args.verilog,
                "veval_binary": {"path": args.binary,
                                 "sha256": head["binary"]},
                "effective_config": (os.path.abspath(args.effective_config)
                                     if args.effective_config else None),
                "boundary": {"top": head["boundary"],
                             "spec": head["boundary_spec"]},
                "depth": int(head["depth"]) if head["depth"] else None,
            },
            "premises": premises_for(entry, assumes, head),
            "setup": {
                "clock": entry["clock"], "clock_edge": entry["clock_edge"],
                "reset": reset_of(head, entries),
            },
            "engine": {
                "name": args.engine,
                "solver": args.solver,
                "method": args.method,
                "timeout_s": args.timeout,
                "memory_gb": args.memory,
                "ladder": [list(s) for s in json.loads(args.ladder)],
            },
            "work_dir": os.path.abspath(os.path.join(args.work, identity)),
        }
        jobs.append(job)
    return jobs, skipped


REQUIRED = [
    ("schema",), ("job_id",), ("target", "source_entry"), ("target", "instance"),
    ("target", "label"), ("target", "module"), ("target", "content"),
    ("target", "sentence"), ("design", "files"), ("design", "product"),
    ("design", "systemverilog"), ("premises",), ("setup", "clock"),
    ("setup", "reset"), ("engine", "name"), ("engine", "timeout_s"),
    ("engine", "memory_gb"), ("work_dir",),
]


def validate(job):
    """Every field a backend needs, present and not None. Missing is an error."""
    missing = []
    for path in REQUIRED:
        node = job
        for key in path:
            if not isinstance(node, dict) or key not in node:
                node = None
                break
            node = node[key]
        if node is None:
            missing.append(".".join(path))
    if job.get("schema") != SCHEMA:
        missing.append("schema != " + SCHEMA)
    return missing


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, help="the product directory")
    parser.add_argument("--log", help="the run's log directory")
    parser.add_argument("--design", action="append", default=[], required=True)
    parser.add_argument("--work", required=True)
    parser.add_argument("--jobs", help="where the job files go (default <work>/jobs)")
    # `fake' is the controlled test backend of S5 (scripts/engines/fake.py).
    # It is offered here so that a Job aimed at it carries `fake' in its
    # identity rather than borrowing another backend's name.
    parser.add_argument("--engine", default="sby",
                        choices=("sby", "ebmc", "fake"))
    parser.add_argument("--solver", default=None,
                        help="backend-specific; the backend validates it")
    parser.add_argument("--method", default=None)
    parser.add_argument("--timeout", type=float, default=60.0)
    parser.add_argument("--memory", type=float, default=32.0)
    parser.add_argument("--ladder", default='[["prove_d5","prove",5]]')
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

    args.effective_config = None
    if args.log:
        candidate = os.path.join(args.log, "effective_config.json")
        if os.path.exists(candidate):
            args.effective_config = candidate

    products = sorted(f for f in os.listdir(args.out) if f.endswith("_spec.sv"))
    if not products:
        raise SystemExit("no *_spec.sv under %s" % args.out)

    jobs_dir = args.jobs or os.path.join(args.work, "jobs")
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
            raise SystemExit("job %s is missing %s"
                             % (job["job_id"], ", ".join(broken)))
        with open(os.path.join(jobs_dir, job["job_id"] + ".json"), "w") as handle:
            json.dump(job, handle, indent=1)

    index = {
        "schema": "consflow-job-index/1",
        "products": [os.path.abspath(os.path.join(args.out, n)) for n in products],
        "jobs": [{"job_id": j["job_id"], "file": j["job_id"] + ".json",
                  "source_entry": j["target"]["source_entry"],
                  "instance": j["target"]["instance"],
                  "label": j["target"]["label"]} for j in everything],
        "skipped": skipped,
    }
    with open(os.path.join(jobs_dir, "index.json"), "w") as handle:
        json.dump(index, handle, indent=1)
    print("%d job(s), %d skipped -> %s" % (len(everything), len(skipped), jobs_dir))
    return 0


if __name__ == "__main__":
    sys.exit(main())
