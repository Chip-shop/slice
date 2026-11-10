#!/usr/bin/env python3
"""Every reference in the index and the report points at something real.

SPEC-engine-adapeter-wave2 A8.  The wave 1 review's second evidence finding
was that the report's "all evidence paths" table was mostly re-runnable
COMMANDS, with the actual output living in a scratch directory nobody could
read afterwards.  So this check walks the persisted evidence and refuses the
three ways such a table goes stale:

  1. the index or the report names a file under the evidence directory that
     is not there;
  2. a saved Result or Trace references a log, record, snapshot or raw trace
     that is gone, or whose bytes no longer hash to what it recorded;
  3. a saved Result claims a verdict its own contract forbids.

WHAT IS NOT REQUIRED TO BE COPIED IN.  A source path and a tool installation
path are provenance, not evidence: what was actually consumed is proved by
the input snapshot and by this round's tool identity, and re-reading a source
tree that has moved on since would prove the opposite of what it looks like.
The contract names which path fields are which, and this check follows it.

    python3 test/tools/evidence_index_check.py [--evidence DIR]
                                              [--report FILE]

`--evidence' and `--report' move it to another round's tree: the lift suite
runs it over `docs/report/evidence/lift' and `docs/archive/closed-20261103/report/REPORT-lift.md'
with the same three refusals.
"""

import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import consflow_contract as contract              # noqa: E402

DEFAULT = os.path.join(ROOT, "docs", "report", "evidence", "engine-wave2")
# THE CURRENT REPORT. The first-round report stays exactly as the reviewer
# read it, including the attempt paths it names: `consflow-result/2' gained a
# required field in the second round, so those attempts were re-produced and
# their directories -- which carry a UTC timestamp -- have new names. Editing
# the document under review to hide that would be the wrong repair.
REPORT = os.path.join(ROOT, "docs", "report", "wave2-v4.md")

# A path field that names where something CAME FROM or what was ASKED FOR,
# not where the evidence is. These are not required to exist now.
#
#   original_path   the source tree, which has moved on; the snapshot is the
#                   evidence, and re-reading the source would prove the
#                   opposite of what it looks like.
#   request.path    the Job file the caller passed; the attempt keeps its own
#                   verified copy beside its hash.
#   time_file       named before the process ran, so that a Result can say
#                   whether /usr/bin/time got as far as writing it.
#   command         an ARGUMENT LIST. `--vcd out.vcd' is what ebmc was told;
#                   the file it actually wrote is `out.vcd1.vcd', and a
#                   command line is a record of the request either way.
PROVENANCE_FIELDS = ("original_path", "request.path", "time_file",
                     "command", "commands")

BACKTICKED = re.compile(r"`([A-Za-z0-9_./-]+(?:/[A-Za-z0-9_./-]+)+)`")

passes = 0
failures = []


def check(ok, what):
    global passes
    if ok:
        passes += 1
    else:
        failures.append(what)
        print("  FAIL " + what)


def referenced_paths(document, prefix=""):
    """Every string in a Result or Trace that looks like a path we keep."""
    out = []
    if isinstance(document, dict):
        for key, value in document.items():
            here = "%s.%s" % (prefix, key) if prefix else key
            if key in PROVENANCE_FIELDS:
                continue
            out += referenced_paths(value, here)
    elif isinstance(document, list):
        for index, value in enumerate(document):
            out += referenced_paths(value, "%s[%d]" % (prefix, index))
    elif isinstance(document, str) and document.startswith("/") and \
            "/" in document[1:]:
        out.append((prefix, document))
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", default=DEFAULT)
    parser.add_argument("--report", default=REPORT,
                        help="the document whose backticked evidence paths "
                             "must resolve inside --evidence")
    args = parser.parse_args()
    evidence = os.path.abspath(args.evidence)
    if not os.path.isdir(evidence):
        raise SystemExit("no evidence directory at %s" % evidence)

    print("== A. the index names files that are there")
    index = os.path.join(evidence, "INDEX.md")
    check(os.path.exists(index), "INDEX.md exists")
    text = open(index).read()
    # EVERY TOP-LEVEL DIRECTORY THE EVIDENCE TREE HAS, not a list written
    # once and left behind. A hard-coded `S0/, U1/..U4/' silently stopped
    # checking the whole of `V2/' the moment that directory appeared, while
    # the report went on saying every reference had been checked (review M2).
    units = tuple(name + "/" for name in sorted(os.listdir(evidence))
                  if os.path.isdir(os.path.join(evidence, name)))
    check(units, "the evidence tree has directories to check: %s"
          % ", ".join(units))
    named = sorted({m for m in BACKTICKED.findall(text)
                    if m.startswith(units)})
    check(named, "the index names evidence files at all: %d" % len(named))
    for name in named:
        check(os.path.exists(os.path.join(evidence, name)),
              "INDEX.md names %s, which is not there" % name)

    print("== B. the report names files that are there")
    # The prefix the report writes its evidence paths with, derived from the
    # evidence directory itself. A round that keeps its files somewhere else
    # is checked against ITS directory, never against wave 2's.
    leaf = os.path.basename(evidence)
    prefixes = ("evidence/%s/" % leaf, "docs/report/evidence/%s/" % leaf)
    if os.path.exists(args.report):
        report_text = open(args.report).read()
        in_report = sorted({m for m in BACKTICKED.findall(report_text)
                            if m.startswith(prefixes)})
        for name in in_report:
            relative = name.split("evidence/%s/" % leaf, 1)[-1]
            check(os.path.exists(os.path.join(evidence, relative)),
                  "the report names %s, which is not there" % name)

    print("== C. every saved Result is valid and its evidence is present")
    results = []
    for base, _, names in os.walk(evidence):
        for name in names:
            if name == "result.json":
                results.append(os.path.join(base, name))
    # A ROUND THAT PRODUCES NO ATTEMPTS HAS NO RESULTS, and that is a fact
    # about the round, not an empty check. It has to be SAID in the index,
    # so an evidence tree cannot lose its Results and pass quietly.
    if results:
        check(True, "there are saved Results to check: %d" % len(results))
    else:
        check("no saved Result/2 in this tree" in text,
              "no Result/2 here, and INDEX.md says so in those words")
    for path in sorted(results):
        short = os.path.relpath(path, evidence)
        with open(path) as handle:
            result = json.load(handle)
        broken = contract.validate_result(result)
        check(broken == [],
              "%s is not a valid %s: %s"
              % (short, contract.RESULT_SCHEMA, contract.describe(broken, 3)))
        for field, referenced in referenced_paths(result):
            if not referenced.startswith(evidence):
                continue          # outside the kept tree: provenance
            check(os.path.exists(referenced),
                  "%s: %s points at %s, which is gone"
                  % (short, field, referenced))
        # The artefacts by name, so that a future rename cannot quietly drop
        # one out of the walk above.
        for field, value in (("raw.record", result["raw"]["record"]),
                             ("trace.normalized",
                              result["trace"]["normalized"])):
            if value and value.startswith(evidence):
                check(os.path.exists(value),
                      "%s: %s is gone" % (short, field))
        for log in result["raw"]["logs"]:
            if log.startswith(evidence):
                check(os.path.exists(log),
                      "%s: the log %s is gone" % (short, log))
        for entry in result["trace"]["raw"]:
            if entry.get("path", "").startswith(evidence):
                check(os.path.exists(entry["path"]),
                      "%s: the raw trace %s is gone" % (short, entry["path"]))
        for entry in result["verified_inputs"] or []:
            if not entry["snapshot_path"].startswith(evidence):
                continue
            check(os.path.exists(entry["snapshot_path"]),
                  "%s: the snapshot %s is gone" % (short,
                                                   entry["snapshot_path"]))
            check(contract.sha256_file(entry["snapshot_path"]) ==
                  entry["sha256"],
                  "%s: the snapshot %s no longer hashes to what the Result "
                  "recorded" % (short, entry["snapshot_path"]))

    print("== D. every saved Trace is valid and matches its raw file")
    traces = []
    for base, _, names in os.walk(evidence):
        for name in names:
            if name == "trace.json":
                traces.append(os.path.join(base, name))
    for path in sorted(traces):
        short = os.path.relpath(path, evidence)
        with open(path) as handle:
            document = json.load(handle)
        broken = contract.validate_trace(document)
        check(broken == [],
              "%s is not a valid %s: %s"
              % (short, contract.TRACE_SCHEMA, contract.describe(broken, 3)))
        source = document["source"]
        if source["path"].startswith(evidence):
            check(os.path.exists(source["path"]),
                  "%s: the raw trace %s is gone" % (short, source["path"]))
            check(contract.sha256_file(source["path"]) == source["sha256"],
                  "%s: the raw trace no longer hashes to what the Trace "
                  "recorded" % short)

    print("== E. the Jobs the evidence was made from are still valid")
    jobs = []
    for base, _, names in os.walk(evidence):
        if os.path.basename(base).startswith("jobs"):
            jobs += [os.path.join(base, n) for n in names
                     if n.endswith(".json") and n != "index.json"]
    if jobs:
        check(True, "there are saved Jobs to check: %d" % len(jobs))
    else:
        check("no saved Job/2 in this tree" in text,
              "no Job/2 here, and INDEX.md says so in those words")
    for path in sorted(jobs):
        with open(path) as handle:
            job = json.load(handle)
        broken = contract.validate_job(job)
        check(broken == [], "%s is not a valid %s"
              % (os.path.relpath(path, evidence), contract.JOB_SCHEMA))
        check(contract.job_id(job) == job["job_id"],
              "%s no longer hashes to its own job_id"
              % os.path.relpath(path, evidence))

    print("\n%d reference(s) checked, %d failed" % (passes, len(failures)))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
