#!/usr/bin/env python3
"""Known answers for THE STOP REASONS -- SPEC-broadcast D7(c).

Every entry that does not arrive stops for a reason, and the reason is a
value from a fixed table (checkpoint 1: the eleven `ReasonCode' values plus
`no-port-binding').  A vocabulary that is only asserted in a comment is a
vocabulary that drifts, so this suite reads it back out of the three places
the tool states it -- reach.json, graph.json and the Tier-2 notes -- and
requires them to agree.

The corpus is test/tools/bottom_reach_unit.sv, whose header hand-computes
every answer below from the design, before the tool was run.  Two of the four
capability bottoms the paper reports appear in it, at both levels:

  DISABLE-IFF-INCOMPATIBLE   an unavailable abort with other missing body
                             observations. An assertion whose body arrives
                             completely now lowers as an abort-free obligation.

  NO-SAME-CYCLE-WITNESS      the signal reaches this instance only through a
                             register, a cycle later. `REGISTERED' stands
                             ALONGSIDE it in `reasons[]' rather than
                             replacing it -- the observation still has no
                             same-cycle witness, and that is what forbids the
                             transport.

FOUR SECTIONS.  A the record-level reasons; B the signal-level ones, on
entries that partly arrived; C `untouched' is not a stop at all; D the notes
say the same thing the ledger does.

USAGE
-----
    python3 test/tools/bottom_reach_check.py
    VEVAL=/path/to/veval python3 test/tools/bottom_reach_check.py
"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
CORPUS = os.path.join(ROOT, "test", "tools", "bottom_reach_unit.sv")
TOP = "bottom_reach_unit"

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


def short(name):
    return name.rsplit(".", 1)[-1]


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        out = os.path.join(work, "out")
        log = os.path.join(work, "log")
        done = subprocess.run(
            [VEVAL, "transport", "--tier2-notes", CORPUS, "--top", TOP, "--out", out,
             "--log", log],
            capture_output=True, text=True, timeout=900, cwd=ROOT)
        if done.returncode != 0:
            raise SystemExit("veval exited %d:\n%s"
                             % (done.returncode, done.stderr[-4000:]))
        with open(os.path.join(log, "reach.json")) as handle:
            reach = json.load(handle)
        with open(os.path.join(log, "graph.json")) as handle:
            graph = json.load(handle)
        entries = {short(row["entry"]): row for row in reach["entries"]}

        print("== A. the record-level reason: the highest code, by PRECEDENCE")
        blocked = {short(b["instance"]): (b["reason"], b["reasons"])
                   for b in entries["p_abort"]["blocked"]}
        check(blocked.get("u_aux", ("", []))[0] == "DISABLE-IFF-INCOMPATIBLE",
              "p_abort @ u_aux is blocked as DISABLE-IFF-INCOMPATIBLE: "
              "nothing arrives, and the guard the child cannot see is the "
              "highest code standing for the record (%s)"
              % (blocked.get("u_aux"),))

        blocked = {short(b["instance"]): (b["reason"], b["reasons"])
                   for b in entries["p_req_only"]["blocked"]}
        reason, reasons = blocked.get("u_sink", ("", []))
        check(reason == "NO-SAME-CYCLE-WITNESS",
              "p_req_only @ u_sink is blocked as NO-SAME-CYCLE-WITNESS: "
              "`req' gets there only through u_hold's register")
        check(reasons == ["NO-SAME-CYCLE-WITNESS", "REGISTERED"],
              "and `reasons' carries REGISTERED ALONGSIDE it, in PRECEDENCE "
              "order -- the upgrade stands beside the base code rather than "
              "replacing it: %s" % reasons)

        print("\n== B. the signal-level reason, on entries that partly arrived")
        partial = {short(p["instance"]):
                   {short(d["signal"]): d["reason"] for d in p["dropped"]}
                   for p in entries["p_abort"]["partial"]}
        strengthened = [r for r in graph["records"]
                        if short(r["entry"]) == "p_abort" and short(r["instance"]) == "u_hold"]
        check("u_hold" not in partial and len(strengthened) == 1 and
              any(h["kind"] == "abort-dropped" for h in strengthened[0]["route"]),
              "p_abort @ u_hold carries the complete stronger body with an abort-dropped route")
        check(partial.get("u_sink") == {"flush": "DISABLE-IFF-INCOMPATIBLE",
                                        "req": "NO-SAME-CYCLE-WITNESS"},
              "and at u_sink both codes appear at once, one per signal: %s"
              % partial.get("u_sink"))
        check(all("part-arrived" not in json.dumps(row)
                  for row in reach["entries"]),
              "`part-arrived' appears nowhere as a reason: it is the result")

        print("\n== C. `untouched' is not a stop")
        check(entries["p_req_only"]["untouched"] == 1,
              "p_req_only has one untouched instance -- u_aux, which `req' "
              "has no binding at")
        named = {short(b["instance"]) for b in entries["p_req_only"]["blocked"]}
        check("u_aux" not in named,
              "and u_aux is NOT in `blocked': there is nothing it stopped "
              "for (%s)" % sorted(named))
        check(entries["p_abort"]["untouched"] == 0,
              "p_abort has none: its `flush' atom fires a code at every "
              "instance, so every record is a stop rather than a silence")

        print("\n== D. graph.json and the notes say the same thing")
        byKey = {(short(r["entry"]), short(r["instance"])): r
                 for r in graph["records"]}
        for key, expected in ((("p_abort", "u_aux"),
                               "DISABLE-IFF-INCOMPATIBLE"),
                              (("p_req_only", "u_sink"),
                               "NO-SAME-CYCLE-WITNESS")):
            record = byKey.get(key)
            check(record is not None and record["stop_reason"] == expected,
                  "graph.json %s @ %s: stop_reason %s"
                  % (key[0], key[1],
                     record["stop_reason"] if record else None))
        check(("p_req_only", "u_aux") not in byKey,
              "and the untouched record is not in graph.json's records[] at "
              "all, only in its count")
        check(graph["untouched_records"] == 1,
              "which is 1: %d" % graph["untouched_records"])

        notes = os.path.join(out, "Tier2", "aux_notes.md")
        check(os.path.exists(notes), "Tier2/aux_notes.md exists")
        text = open(notes).read() if os.path.exists(notes) else ""
        check("DISABLE-IFF-INCOMPATIBLE" in text,
              "and it names DISABLE-IFF-INCOMPATIBLE, the same code the "
              "ledger gave")

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
