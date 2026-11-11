#!/usr/bin/env python3
"""Known answers for PART ARRIVED -- SPEC-broadcast D6, acceptance D7(b).

Before D6 the tool had one word, `blocked', for two different facts: a
property that missed a child by one signal, and a property with nothing
whatever to do with that child.  The second is the largest bucket in every
ledger -- 424,376 of coral's 426,735 records -- so the first was invisible.
D6 gives part-arrival its own answer.  This suite is the outside view of
what that must and must not change.

The corpus is test/tools/partial_reach_unit.sv, whose header hand-computes
every answer below from the bindings, before the tool was run.  Two leaves
under one wrapper and one 8-bit word split between them:

    word[3:0] --> u_lane.field_i      the low half, by a slice binding
    go        --> u_sink.go_i         and nothing else crosses

FIVE SECTIONS.

  A  the four classifications, and the two lists they are a function of.
     `arrived' + `dropped' partition the signals; `full' is dropped-empty,
     `blocked' is arrived-empty-of-anything-but-clock-and-reset, `partial'
     is the rest.

  B  the reason vocabulary, ruled at checkpoint 1: `toString(ReasonCode)'
     plus `no-port-binding' for a signal sigma has no entry for at all.
     `part-arrived' is deliberately NOT in it -- it is a result, not a
     reason.

  C  THE SOUNDNESS HALF, which is the whole point of grading separately
     from classifying.  Widening what the ledger REPORTS must not widen
     what the tool GRANTS.  A partial that lost bits of a slice is a sound
     constraint and is still granted; a partial that lost a signal with no
     binding is refused, and refused is what it was before D6 as well.

  D  the product.  A part-arrived assertion is a Tier-2 note naming the
     signal that did not carry, and never a Tier-1 property.  And the note
     does not describe checks that never ran: a landing with no certified
     monitor is not reported as one whose round trip failed.

  E  the frozen ledgers' own partials have the shape section C calls sound:
     PLENA_full 72 and tiny-tpu 6, every one of them round-tripping.  Read
     only; this suite runs no benchmark.

USAGE
-----
    python3 test/tools/partial_reach_check.py
    VEVAL=/path/to/veval python3 test/tools/partial_reach_check.py
"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
CORPUS = os.path.join(ROOT, "test", "tools", "partial_reach_unit.sv")
TOP = "partial_reach_unit"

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


class Run:
    def __init__(self, work):
        self.out = os.path.join(work, "out")
        self.log = os.path.join(work, "log")
        done = subprocess.run(
            [VEVAL, "transport", "--tier2-notes", CORPUS, "--top", TOP,
             "--out", self.out, "--log", self.log],
            capture_output=True, text=True, timeout=600, cwd=ROOT)
        if done.returncode != 0:
            raise SystemExit("veval exited %d:\n%s"
                             % (done.returncode, done.stderr[-4000:]))
        with open(os.path.join(self.log, "transport.json")) as handle:
            self.ledger = json.load(handle)
        self.rows = {(short(r["property"]), short(r["instance"])): r
                     for r in self.ledger["transports"]}

    def row(self, entry, instance):
        return self.rows[(entry, instance)]

    def product(self, name):
        path = os.path.join(self.out, name)
        if not os.path.exists(path):
            return None
        with open(path) as handle:
            return handle.read()


# ---------------------------------------------------------------------------
# A. the four classifications
# ---------------------------------------------------------------------------

# entry, instance, result, arrived, dropped
ANSWERS = [
    ("p_word_and_go", "u_lane", "partial", ["ack", "rst", "word"], ["go"]),
    ("p_word_and_go", "u_sink", "partial", ["go", "rst"], ["ack", "word"]),
    ("a_word_and_go", "u_lane", "partial", ["rst", "word"], ["go"]),
    ("a_word_and_go", "u_sink", "partial", ["go", "rst"], ["word"]),
    ("a_high_bits", "u_lane", "partial", ["rst"], ["word"]),
    ("a_high_bits", "u_sink", "blocked", ["rst"], ["word"]),
    ("p_go_only", "u_sink", "full", ["done", "go", "rst"], []),
    ("p_go_only", "u_lane", "blocked", ["rst"], ["done", "go"]),
]


def classifications(run):
    print("\n== A. the four classifications, and the lists they come from")

    check(len(run.ledger["transports"]) == 8,
          "four entries over two edges: 8 records")

    for entry, instance, result, arrived, dropped in ANSWERS:
        row = run.row(entry, instance)
        got = (row["result"],
               sorted(short(s) for s in row["arrived"]),
               sorted(short(d["signal"]) for d in row["dropped"]))
        check(got == (result, sorted(arrived), sorted(dropped)),
              "%s @ %s: %s, arrived %s, dropped %s"
              % (entry, instance, got[0], got[1], got[2]))

    # The classification is a FUNCTION of the two lists, and the ledger says
    # so on every record rather than being taken on trust.
    for row in run.ledger["transports"]:
        name = "%s @ %s" % (short(row["property"]), short(row["instance"]))
        if row["result"] == "full":
            check(not row["dropped"] and row["arrived"],
                  "%s: `full' means nothing dropped" % name)
        elif row["result"] == "partial":
            check(row["dropped"] and row["arrived"],
                  "%s: `partial' means both lists non-empty" % name)

    # A RESET IS NOT AN ARRIVAL. `p_go_only @ u_lane' names two signals that
    # are both u_sink's, so the only thing that gets to u_lane is the reset --
    # which gets everywhere. Counting it would make `partial' mean "this
    # property mentions a reset".
    blocked = run.row("p_go_only", "u_lane")
    check(blocked["result"] == "blocked" and
          [short(s) for s in blocked["arrived"]] == ["rst"],
          "a record whose only arrival is the reset stays `blocked', and the "
          "ledger still shows the reset arriving")


# ---------------------------------------------------------------------------
# B. the reason vocabulary
# ---------------------------------------------------------------------------

# The eleven ReasonCode values plus the one name for `no binding at all'.
VOCABULARY = {
    "BLACKBOX-INTERFACE", "DISABLE-IFF-INCOMPATIBLE", "CONSTANT",
    "NO-SAME-CYCLE-WITNESS", "REGISTERED", "CROSS-CLOCK", "DYNAMIC-SELECT",
    "MULTI-SIGNAL-AGGREGATE", "WIDTH-TYPE", "WIDTH-TYPE/read-outside",
    "COMPUTED-COMB", "no-port-binding",
}


def vocabulary(run):
    print("\n== B. every dropped signal carries a reason from the fixed table")

    seen = set()
    for row in run.ledger["transports"]:
        for entry in row["dropped"]:
            seen.add(entry["reason"])
            check(entry["reason"] in VOCABULARY,
                  "%s @ %s: `%s' dropped as %s"
                  % (short(row["property"]), short(row["instance"]),
                     short(entry["signal"]), entry["reason"]))
            # `reasons[]' is the full list behind the primary one, in
            # precedence order, and the primary must be in it when it is a
            # code at all.
            if entry["reason"] != "no-port-binding":
                check(entry["reason"] in entry["reasons"],
                      "  and its `reasons' list carries it: %s"
                      % entry["reasons"])
            else:
                check(entry["reasons"] == [],
                      "  and `no-port-binding' carries no code list: %s"
                      % entry["reasons"])

    check("part-arrived" not in seen,
          "`part-arrived' is not a reason -- it is the result (checkpoint 1)")

    outside = run.row("a_high_bits", "u_lane")["dropped"][0]
    check(outside["reason"] == "WIDTH-TYPE/read-outside",
          "reading outside a slice the binding carries is "
          "WIDTH-TYPE/read-outside, not `no-port-binding'")


# ---------------------------------------------------------------------------
# C. reporting more must not grant more
# ---------------------------------------------------------------------------


def soundness(run):
    print("\n== C. the premise grade: what may be assumed did not widen")

    sound = run.row("a_high_bits", "u_lane")
    check(sound["assume_grade"] == "sound-as-constraint",
          "an assume that lost BITS OF A SLICE grades sound-as-constraint: "
          "the binding carries specific bits and the monitor is certified "
          "over exactly those")
    check(sound["certified"] and sound["round_trip"],
          "  it has a certified monitor and it round-trips")

    for entry, instance in (("a_word_and_go", "u_lane"),
                            ("a_word_and_go", "u_sink")):
        row = run.row(entry, instance)
        check(row["assume_grade"] == "refused",
              "%s @ %s: an assume that lost a signal with NO BINDING is "
              "refused -- dropping that atom changes the subject, it does "
              "not weaken the sentence" % (entry, instance))
        check(not row["certified"] and not row["round_trip"],
              "  and no monitor was certified for it")

    check(run.row("a_high_bits", "u_sink")["assume_grade"] == "refused",
          "a blocked assume is refused, as it was before D6")

    # An ASSERTION has no grade: it is Tier-1 or it is a note, and printing a
    # grade there would invite a reader to treat `sound-as-constraint' as a
    # claim about the assertion.
    for entry in ("p_word_and_go", "p_go_only"):
        for instance in ("u_lane", "u_sink"):
            check("assume_grade" not in run.row(entry, instance),
                  "%s @ %s carries no grade: it is an assertion"
                  % (entry, instance))


# ---------------------------------------------------------------------------
# D. the product
# ---------------------------------------------------------------------------


def product(run):
    print("\n== D. a part-arrived assertion is a note, never a property")

    lane = run.product("lane_spec.sv")
    check(lane is None,
          "no lane_spec.sv at all: nothing arrived at u_lane whole, and a "
          "part-arrived landing is not a Tier-1 property")

    notes = run.product(os.path.join("Tier2", "lane_notes.md"))
    check(notes is not None and "p_word_and_go" in notes,
          "the part-arrived assertion is in Tier2/lane_notes.md")
    check(notes is not None and "partial_reach_unit.go" in notes,
          "and the note names the signal that did not carry")

    # THE SENTENCE THAT MUST NOT BE THERE. `round_trip' is false on these
    # records because no monitor was built, not because a substitution failed
    # -- and a note saying the substitution did not recover the property
    # sends the reader to look for a rebasing error that is not there.
    section = notes.split("## a_word_and_go")[1].split("\n## ")[0]
    check("substituting sigma back" not in section,
          "the note does NOT report a failed round trip for a landing that "
          "never had one attempted")
    check("kept no printable form" not in section,
          "nor blame the printer for a monitor that was never built")
    check("did not carry" in section,
          "it reports the missing binding, which is what stopped it")

    sink = run.product("sink_spec.sv")
    check(sink is not None and "p_go_only" in sink,
          "and the landing that arrived WHOLE is still a Tier-1 property of "
          "sink_spec.sv")
    check(sink is not None and "p_word_and_go" not in sink,
          "while the part-arrived one is not in it")


# ---------------------------------------------------------------------------
# E. the frozen ledgers agree
# ---------------------------------------------------------------------------

FROZEN = {"PLENA_full": 72, "tiny-tpu": 6, "coral-npu": 0}


def frozen():
    print("\n== E. the partials already in the frozen ledgers have this shape")

    for bench, expected in sorted(FROZEN.items()):
        path = os.path.join(ROOT, "log", bench, "transport.json")
        if not os.path.exists(path):
            check(False, "%s: no frozen ledger at %s" % (bench, path))
            continue
        with open(path) as handle:
            rows = json.load(handle)["transports"]
        partial = [r for r in rows if r["result"] == "partial"]
        check(len(partial) == expected,
              "%s: %d partial records" % (bench, len(partial)))
        check(all(r["round_trip"] for r in partial),
              "  every one of them round-trips, so every one grades "
              "sound-as-constraint")
        codes = {s.get("primary_reason_code")
                 for r in partial for s in r["signals"] if not s["reached"]}
        check(codes <= {"WIDTH-TYPE/read-outside"},
              "  and every dropped signal in them is "
              "WIDTH-TYPE/read-outside: %s" % (sorted(c for c in codes if c),))


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        run = Run(work)
        classifications(run)
        vocabulary(run)
        soundness(run)
        product(run)
    if "--frozen" in sys.argv:
        frozen()
    else:
        print("\n== E. skipped: the frozen-ledger section reads benchmark results and"
              " runs under `make frozen-check' (pass --frozen)")

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
