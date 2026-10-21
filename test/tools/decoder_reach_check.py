#!/usr/bin/env python3
"""Known answers for A CONSTRAINT THAT ONLY REACHES THE CHILD THROUGH DECODE
-- SPEC-broadcast D7(a).

This is the shape the project is about.  An architect states an ISA
constraint at the chip's boundary, in the ISA's own terms; the unit that has
to rely on it never sees the instruction, because the decode stage sees the
instruction and hands the unit its own control signal.  The unit's port is
not the boundary's signal under another name -- it is a DIFFERENT signal,
computed from it -- so binding-only transport reports the entry blocked
there, truthfully and uselessly.

The corpus is test/tools/decoder_reach_unit.sv, whose header hand-computes
every answer below from the design, before the tool was run.

FOUR SECTIONS.

  A  with `--no-symeval': the entry is BLOCKED at the unit.  This is the
     control, and it is the half that must not change: the binding-only
     answer is what every frozen ledger in the repository was produced with.

  B  with `--symeval': the entry lands at the unit, and reach.json says
     `via: symeval' -- not `binding'.  The column exists for exactly this.

  C  the PRODUCT carries the constraint as a sentence about the DECODED
     signal, which is the only thing that module has.  A local specification
     naming a signal the module does not have would be worthless whatever
     the ledger said.

  D  graph.json agrees: the record's route has a symeval hop with the id of a
     symeval.json record, and the landing hop after it.

  E  the SHIPPED PRODUCTION SETTINGS get section B's answer without anyone
     naming a flag (D2), and the run writes its symbolic-evaluation counts
     whether or not it found anything -- a run that found no edge writes an
     empty table, and an empty table is indistinguishable from a run that
     never looked.

USAGE
-----
    python3 test/tools/decoder_reach_check.py
    VEVAL=/path/to/veval python3 test/tools/decoder_reach_check.py
"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
# The known answers below predate the single-path placement rule (2026-10-21)
# and exercise the transport rewriting, products and discharge with every
# landing placed, so veval runs here with --placement split.
CORPUS = os.path.join(ROOT, "test", "tools", "decoder_reach_unit.sv")
TOP = "decoder_reach_unit"
ENTRY = TOP + ".a_mode_legal"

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


def run(work, name, extra):
    out = os.path.join(work, name + "-out")
    log = os.path.join(work, name + "-log")
    done = subprocess.run(
        [VEVAL, "transport", "--placement", "split", CORPUS, "--top", TOP, "--out", out,
         "--log", log] + extra,
        capture_output=True, text=True, timeout=900, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d (%s):\n%s"
                         % (done.returncode, name, done.stderr[-4000:]))
    def load(what):
        with open(os.path.join(log, what)) as handle:
            return json.load(handle)
    return load("reach.json"), load("graph.json"), out, log


def entry(reach):
    for row in reach["entries"]:
        if row["entry"] == ENTRY:
            return row
    raise SystemExit("no reach.json row for " + ENTRY)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        print("== A. binding only: the constraint stops at the unit")
        reach, graph, out, _ = run(work, "off", ["--no-symeval"])
        row = entry(reach)
        landed = {l["instance"].rsplit(".", 1)[-1] for l in row["full"]}
        check(landed == {"u_decode"},
              "with --no-symeval the entry arrives whole only at u_decode, "
              "whose own input it names: %s" % sorted(landed))
        stopped = {b["instance"].rsplit(".", 1)[-1]: b["reason"]
                   for b in row["blocked"]}
        check(stopped == {"u_issue": "NO-SAME-CYCLE-WITNESS"},
              "u_issue is blocked, and what the attribution can say is that "
              "`mode' gets there a cycle later with no same-cycle "
              "bit-source: %s" % stopped)
        check(row["untouched"] == 1,
              "u_spare is untouched -- sigma has no entry for `mode' there "
              "at all, which is not a refusal of anything (untouched %d)"
              % row["untouched"])
        check(not os.path.exists(os.path.join(out, "issue_spec.sv")),
              "no issue_spec.sv: nothing arrived at the unit to state")

        print("\n== B. with symeval: it lands, and the report says how")
        reach, graph, out, log = run(work, "on", ["--symeval"])
        row = entry(reach)
        landed = {l["instance"].rsplit(".", 1)[-1]: l["via"]
                  for l in row["full"]}
        check(landed.get("u_issue") == "symeval",
              "the entry now arrives whole at u_issue, via symeval: %s"
              % landed)
        check(landed.get("u_decode") == "binding",
              "and the landing that never needed it still reads `binding'")
        check(row["untouched"] == 1,
              "u_spare is still untouched -- symeval did not invent a route "
              "to an instance the entry has nothing to do with (untouched %d)"
              % row["untouched"])
        counted = (len(row["full"]) + len(row["partial"]) +
                   len(row["blocked"]) + row["untouched"])
        check(counted == row["design_instances"],
              "and the identity still holds with a symeval landing in it: "
              "%d == %d" % (counted, row["design_instances"]))

        print("\n== C. the product states it over the DECODED signal")
        spec = os.path.join(out, "issue_spec.sv")
        check(os.path.exists(spec), "issue_spec.sv exists")
        text = open(spec).read() if os.path.exists(spec) else ""
        check("unit_en_i" in text,
              "the local sentence names `unit_en_i', the unit's own decoded "
              "input")
        # The SVA body only. The label keeps the origin's name on purpose --
        # that is the provenance a reader follows back to the boundary --
        # and the sentence is what has to be a sentence about this module.
        body = [line.strip() for line in text.split("\n")
                if line.strip().startswith("always ")]
        check(body and not any("mode" in line for line in body),
              "and the sentence itself does NOT name `mode', which this "
              "module does not have: %s" % body)
        check("assume property" in text,
              "and it is planted as an assumption, not asked as an obligation")

        print("\n== D. graph.json carries the route it came down")
        records = [r for r in graph["records"]
                   if r["entry"] == ENTRY
                   and r["instance"].endswith("u_issue")]
        check(records, "graph.json has a record for the unit")
        # Two records exist for this pair with symeval on -- the binding
        # attempt that stopped and the re-expressed one that landed -- and
        # they are not competing claims: the second exists BECAUSE the first
        # stopped. The route is on the one that arrived.
        arrived = [r for r in records if r["result"] == "full"]
        check(len(records) == 2 and len(arrived) == 1,
              "two records for the pair, one blocked and one full: the "
              "binding attempt and the re-expression it forced (%s)"
              % [r["result"] for r in records])
        hops = arrived[0]["route"] if arrived else []
        kinds = [h["kind"] for h in hops]
        check(kinds[:1] == ["symeval"] and kinds[-1:] == ["binding"],
              "its route is a symeval hop then the landing binding hop: %s"
              % kinds)
        with open(os.path.join(log, "symeval.json")) as handle:
            symeval = handle.read()
        check(hops and ('"id": "%s"' % hops[0]["relation"]) in symeval,
              "and the symeval hop's relation is a symeval.json record id: %s"
              % (hops[0]["relation"] if hops else None))
        # The record the graph names is about THIS entry, not about the
        # derived monitor's synthetic name.
        check(all(r["entry"] == ENTRY for r in records),
              "the derived monitor is not an entry of its own: the landing "
              "is attributed to the authored constraint")

        print("\n== E. the shipped production settings, and the counts")
        production = os.path.join(ROOT, "config", "production.toml")
        reach, graph, out, log = run(work, "prod", ["--config", production])
        row = entry(reach)
        landed = {l["instance"].rsplit(".", 1)[-1]: l["via"]
                  for l in row["full"]}
        check(landed.get("u_issue") == "symeval",
              "config/production.toml alone gets the landing at the unit: "
              "nobody has to know the flag %s" % landed)

        with open(os.path.join(log, "symeval_summary.json")) as handle:
            summary = json.load(handle)
        check(summary["enabled"] is True and summary["candidate_edges"] >= 1
              and summary["landings_recovered"] >= 1,
              "and the run's counts are written down: %d candidate edge(s), "
              "%d obligation(s) proved, %d landing(s) recovered"
              % (summary["candidate_edges"], summary["obligations_proved"],
                 summary["landings_recovered"]))

        # ZERO IS A MEASUREMENT. A design with nothing to re-express writes
        # the empty table AND the counts, so a reader can tell "looked, found
        # none" from "never looked".
        nothing = os.path.join(work, "nothing-log")
        done = subprocess.run(
            [VEVAL, "transport", "--placement", "split",
             os.path.join(ROOT, "test", "tools", "discharge_unit.sv"),
             "--top", "discharge_unit",
             "--out", os.path.join(work, "nothing-out"), "--log", nothing,
             "--config", production],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        check(done.returncode == 0, "a design with nothing to re-express runs")
        with open(os.path.join(nothing, "symeval.json")) as handle:
            table = json.load(handle)
        with open(os.path.join(nothing, "symeval_summary.json")) as handle:
            counts = json.load(handle)
        # T17 also inspects partial field observations. These exact pairs
        # lack other read atoms, so they must remain diagnostic failures.
        expected = {
            ("p_gnt_needs_req", "u_snk"),
            ("p_gnt_holds", "u_snk"),
            ("p_tick_needs_req", "u_drv"),
            ("p_tick_needs_req", "u_rcv"),
            ("p_done_needs_gnt", "u_drv"),
        }
        observed = {(r["source_property"].rsplit(".", 1)[-1],
                     r["instance"].rsplit(".", 1)[-1]) for r in table}
        check(observed == expected and len(table) == 5 and
              all(r["schema"] == "consflow-symeval/3" and
                  r["status"] == "failed" and
                  r["reason"] == "field: incomplete readset or unsupported relation"
                  for r in table) and counts["enabled"] is True,
              "only the five named incomplete-readset pairs are inspected "
              "and refused: %s" % counts)
        check(counts["candidate_edges"] == 5 and counts["failed"] == 5 and
              counts["obligations_proved"] == 0 and
              counts["landings_recovered"] == 0,
              "new diagnostic attempts do not manufacture any recovered landing")
        control_out = os.path.join(work, "nothing-control-out")
        control = subprocess.run(
            [VEVAL, "transport", "--placement", "split",
             os.path.join(ROOT, "test", "tools", "discharge_unit.sv"),
             "--top", "discharge_unit", "--out", control_out,
             "--log", os.path.join(work, "nothing-control-log"), "--no-symeval"],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        def products(directory):
            return {name: open(os.path.join(directory, name)).read()
                    for name in os.listdir(directory) if name.endswith("_spec.sv")}
        check(control.returncode == 0 and
              products(control_out) == products(os.path.join(work, "nothing-out")),
              "failed field diagnostics add no products or local sentences")

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
