#!/usr/bin/env python3
"""Known answers for THE REACH REPORT -- SPEC-broadcast D3, acceptance A2.

`transport.json' answers one (entry x instance) pair at a time, which is the
right shape for a machine and the wrong one for the question a reader has.
`reach.json' answers it per AUTHORED ENTRY: this property reached four
modules whole, nearly reached two more and lost one signal at each, and has
nothing whatever to do with the other three thousand.

The one thing such a report must never do is fail to add up, because the
failure is silent -- the number simply gets quoted.  So the identity

    |full| + |partial| + |blocked| + untouched == design_instances

is checked THREE times: by ReachReport.cpp as it writes the file, by
scripts/reach_table.py as it reads it, and here, on every entry of every
corpus in this suite.  A2 is that identity.

FIVE SECTIONS.

  A  the identity, on every entry of EVERY corpus in test/tools that
     transports as its own top -- thirty-six of them, which is acceptance
     A2. Checking it on the eight somebody remembered would be checking it
     on eight corpora.

  B  the partition is the SAME partition transport.json states.  Every
     record of the ledger appears in exactly one bucket of the reach report,
     and the bucket agrees with that record's `result'.  A report derived
     from a ledger that disagrees with it is worse than no report.

  C  `untouched' means what it says: every signal of the entry has no
     binding at this instance at all.  It is the fourth bucket and the
     largest, and telling it from `blocked' is the point of having four.

  D  the per-landing detail: `via', `grade', and the reason vocabulary.

  E  scripts/reach_table.py's table is a function of reach.json and agrees
     with it, column by column.

  F  a symeval run.  A checked symbolic-evaluation edge transports a DERIVED
     monitor under a synthetic name, along one edge rather than over the
     whole design.  Those are not entries anybody authored and they are not
     rows: they are attributed to the entry they came from, as a landing
     with `via: symeval'.  Reporting them as entries would put a row in the
     file for something nobody stated, with a denominator that is not the
     design's -- and the identity would fail, which is how this was found.

USAGE
-----
    python3 test/tools/reach_check.py
    VEVAL=/path/to/veval python3 test/tools/reach_check.py
"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
TOOLS = os.path.join(ROOT, "test", "tools")

# (file, top). Chosen for shape, not for count: the first three are the
# SPEC-broadcast corpora, and the rest are older ones whose bindings stop for
# every other reason the tool has a code for.
# EVERY CORPUS THAT TRANSPORTS AS ITS OWN TOP (acceptance A2 is `the
# identity holds for every entry', and a suite that checks it on the eight
# corpora somebody remembered is a suite that checks it on eight corpora).
# The names are listed rather than globbed: a file that stops transporting
# should fail this suite, not vanish from it.
CORPORA = [(name + ".sv", name) for name in (
    "abort_assume_unit", "abort_unit", "abort_window_unit", "assume_unit",
    "blackbox_unit", "bottom_reach_unit", "class_access", "class_handshake",
    "class_payload", "class_r7_inertness", "class_transaction",
    "computed_unit", "concat_cmd_unit", "concat_refused_unit",
    "constant_contract_unit", "crossclock_unit", "decoder_reach_unit",
    "derived_premise_netlist_unit", "derived_premise_unit", "discharge_unit",
    "dropped_assumption_unit", "liveness_unit", "ownership_path_unit",
    "partial_reach_unit", "partial_unit", "premise_validation_unit",
    "prove_verdicts_unit", "reason_unit", "register_shapes", "relabel_unit",
    "reset_contract_unit", "select_print_unit", "select_shapes",
    "symeval_unit", "unary_print_unit", "whole_design_sole_unit")]

# The corpora the deeper sections quote by name, so a rename is a failure
# rather than a silent skip.
NAMED = ("partial_reach_unit", "discharge_unit")

VOCABULARY = {
    "BLACKBOX-INTERFACE", "DISABLE-IFF-INCOMPATIBLE", "CONSTANT",
    "NO-SAME-CYCLE-WITNESS", "REGISTERED", "CROSS-CLOCK", "DYNAMIC-SELECT",
    "MULTI-SIGNAL-AGGREGATE", "WIDTH-TYPE", "WIDTH-TYPE/read-outside",
    "COMPUTED-COMB",
}
GRADES = {"claimed-syntactic", "sound-as-constraint", "refused"}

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


def transport(work, corpus, top):
    out = os.path.join(work, top + "-out")
    log = os.path.join(work, top + "-log")
    done = subprocess.run(
        [VEVAL, "transport", os.path.join(TOOLS, corpus), "--top", top,
         "--out", out, "--log", log],
        capture_output=True, text=True, timeout=900, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d on %s:\n%s"
                         % (done.returncode, corpus, done.stderr[-4000:]))
    with open(os.path.join(log, "reach.json")) as handle:
        reach = json.load(handle)
    with open(os.path.join(log, "transport.json")) as handle:
        ledger = json.load(handle)
    return reach, ledger, log


def untouched_record(record):
    """Every signal of this record has no binding at this instance at all."""
    return bool(record["signals"]) and all(
        (not signal["reached"]) and "primary_reason_code" not in signal
        for signal in record["signals"])


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    print("== A. the identity holds on every entry of every corpus (A2)")
    runs = {}
    with tempfile.TemporaryDirectory() as work:
        for corpus, top in CORPORA:
            reach, ledger, log = transport(work, corpus, top)
            runs[top] = (reach, ledger, log)
            broken = []
            for entry in reach["entries"]:
                counted = (len(entry["full"]) + len(entry["partial"]) +
                           len(entry["blocked"]) + entry["untouched"])
                if counted != entry["design_instances"]:
                    broken.append("%s: %d != %d" % (entry["entry"], counted,
                                                    entry["design_instances"]))
            check(not broken,
                  "%s: %d entries, %d instances each -- all four buckets add "
                  "up%s" % (top, len(reach["entries"]),
                            reach["entries"][0]["design_instances"]
                            if reach["entries"] else 0,
                            "" if not broken else ": " + "; ".join(broken)))

        print("\n== B. the same partition transport.json states")
        for top, (reach, ledger, _) in sorted(runs.items()):
            # Every ledger record lands in exactly one bucket, and the bucket
            # agrees with that record's own `result'.
            bucket = {}
            twice = []
            for entry in reach["entries"]:
                for landing in entry["full"]:
                    key = (entry["entry"], landing["instance"])
                    if key in bucket:
                        twice.append(key)
                    bucket[key] = "full"
                for landing in entry["partial"]:
                    key = (entry["entry"], landing["instance"])
                    if key in bucket:
                        twice.append(key)
                    bucket[key] = "partial"
                for landing in entry["blocked"]:
                    key = (entry["entry"], landing["instance"])
                    if key in bucket:
                        twice.append(key)
                    bucket[key] = "blocked"

            wrong = []
            untouched_seen = {}
            for record in ledger["transports"]:
                key = (record["property"], record["instance"])
                said = bucket.get(key)
                if said is None:
                    untouched_seen[record["property"]] = \
                        untouched_seen.get(record["property"], 0) + 1
                    if not untouched_record(record):
                        wrong.append("%s @ %s: absent from the report but "
                                     "not untouched" % key)
                    continue
                if said == "blocked" and record["result"] == "blocked":
                    continue
                if said != record["result"]:
                    wrong.append("%s @ %s: report %s, ledger %s"
                                 % (key + (said, record["result"])))

            check(not twice, "%s: no (entry, instance) pair in two buckets"
                             % top)
            check(not wrong,
                  "%s: every ledger record's bucket agrees with its result%s"
                  % (top, "" if not wrong else ": " + "; ".join(wrong[:3])))
            counts = {e["entry"]: e["untouched"] for e in reach["entries"]}
            check(counts == {k: v for k, v in untouched_seen.items()
                             if v} or all(
                      counts.get(k, 0) == v for k, v in untouched_seen.items()),
                  "%s: `untouched' counts exactly the records the report "
                  "names nowhere" % top)

        print("\n== C. `untouched' is not `blocked'")
        reach, ledger, _ = runs["partial_reach_unit"]
        entries = {e["entry"].rsplit(".", 1)[-1]: e for e in reach["entries"]}
        blocked = entries["p_go_only"]["blocked"]
        check(entries["p_go_only"]["untouched"] == 0 and len(blocked) == 1,
              "p_go_only stops at u_lane with a reason, so it is `blocked', "
              "not `untouched': the reset DID arrive there")
        check(blocked[0]["reason"] == "no-port-binding",
              "  and its record-level reason is no-port-binding: %s"
              % blocked[0])

        # A corpus where a whole entry really has nothing to do with an
        # instance. discharge_unit has three leaves and entries about one
        # each, so every entry has untouched instances.
        reach, _, _ = runs["discharge_unit"]
        total = sum(e["untouched"] for e in reach["entries"])
        check(total > 0,
              "discharge_unit: %d (entry, instance) pairs are untouched -- "
              "the entry names nothing with a binding there" % total)

        print("\n== D. the per-landing detail")
        for top, (reach, _, _) in sorted(runs.items()):
            bad = []
            for entry in reach["entries"]:
                check_kind = entry["kind"] in ("assume", "property")
                if not check_kind:
                    bad.append("kind %r" % entry["kind"])
                for landing in entry["full"]:
                    if landing["via"] not in ("binding", "symeval"):
                        bad.append("via %r" % landing["via"])
                for landing in entry["partial"]:
                    if entry["kind"] == "assume":
                        if landing.get("grade") not in GRADES:
                            bad.append("grade %r" % landing.get("grade"))
                    elif "grade" in landing:
                        bad.append("a property carries a grade")
                    for dropped in landing["dropped"]:
                        if dropped["reason"] not in (
                                VOCABULARY | {"no-port-binding"}):
                            bad.append("reason %r" % dropped["reason"])
                        if set(dropped["reasons"]) - VOCABULARY:
                            bad.append("reasons %r" % dropped["reasons"])
                for landing in entry["blocked"]:
                    if landing["reason"] not in (
                            VOCABULARY | {"no-port-binding"}):
                        bad.append("reason %r" % landing["reason"])
                    if set(landing["reasons"]) - VOCABULARY:
                        bad.append("reasons %r" % landing["reasons"])
            check(not bad,
                  "%s: every kind, via, grade and reason is from its fixed "
                  "table%s" % (top, "" if not bad else ": " + str(bad[:3])))

        # `no-port-binding' is the name for the ABSENCE of a code, so it is
        # never in `reasons[]' -- at either level. The two forms of the same
        # fact have to agree or a reader cannot join them.
        empty = []
        for top, (reach, _, _) in sorted(runs.items()):
            for entry in reach["entries"]:
                for landing in entry["blocked"]:
                    if (landing["reason"] == "no-port-binding" and
                            landing["reasons"]):
                        empty.append((top, landing))
        check(not empty,
              "`no-port-binding' never appears in `reasons[]': it names the "
              "absence of a code, not a code")

        print("\n== E. scripts/reach_table.py agrees with the file")
        for top, (reach, _, log) in sorted(runs.items()):
            done = subprocess.run(
                [sys.executable, os.path.join(ROOT, "scripts",
                                              "reach_table.py"),
                 "--tsv", os.path.join(log, "reach.json")],
                capture_output=True, text=True, timeout=300, cwd=ROOT)
            check(done.returncode == 0,
                  "%s: reach_table.py --tsv exits 0" % top)
            lines = [l for l in done.stdout.strip().split("\n") if l]
            header = lines[0].split("\t")
            table = [dict(zip(header, l.split("\t"))) for l in lines[1:]]
            byEntry = {row["entry"]: row for row in table}
            wrong = []
            for entry in reach["entries"]:
                row = byEntry.get(entry["entry"])
                if row is None:
                    wrong.append("%s missing from the table" % entry["entry"])
                    continue
                for column, value in (("full", len(entry["full"])),
                                      ("partial", len(entry["partial"])),
                                      ("blocked", len(entry["blocked"])),
                                      ("untouched", entry["untouched"]),
                                      ("design_instances",
                                       entry["design_instances"])):
                    if int(row[column]) != value:
                        wrong.append("%s.%s: %s != %d"
                                     % (entry["entry"], column, row[column],
                                        value))
            check(not wrong,
                  "%s: %d rows, every count equal to reach.json%s"
                  % (top, len(table), "" if not wrong
                     else ": " + "; ".join(wrong[:3])))

        print("\n== F. a symeval run: derived monitors are landings, not rows")
        out = os.path.join(work, "symeval-out")
        log = os.path.join(work, "symeval-log")
        done = subprocess.run(
            [VEVAL, "transport", os.path.join(TOOLS, "symeval_unit.sv"),
             "--top", "symeval_unit", "--out", out, "--result-layout",
             "--log", log, "--symeval", "--symeval-cone-cap", "1"],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        check(done.returncode == 0,
              "the symeval run exits 0 -- the identity is checked as the "
              "file is written, so a bad row fails here%s"
              % ("" if done.returncode == 0
                 else ": " + done.stderr.strip()[-200:]))
        if done.returncode == 0:
            with open(os.path.join(log, "reach.json")) as handle:
                reach = json.load(handle)
            names = [e["entry"] for e in reach["entries"]]
            check(not [n for n in names if "symeval__" in n],
                  "no synthetic `symeval__*' entry is a row: %s" % names)
            broken = [e["entry"] for e in reach["entries"]
                      if (len(e["full"]) + len(e["partial"]) +
                          len(e["blocked"]) + e["untouched"]) !=
                      e["design_instances"]]
            check(not broken, "the identity holds on every row%s"
                              % ("" if not broken else ": %s" % broken))
            viaSymeval = [(e["entry"], l["instance"]) for e in reach["entries"]
                          for l in e["full"] if l["via"] == "symeval"]
            check(viaSymeval,
                  "and the symeval landings are attributed to the authored "
                  "entry, with via=symeval: %s"
                  % [(e.rsplit(".", 1)[-1], i.rsplit(".", 1)[-1])
                     for e, i in viaSymeval])

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
