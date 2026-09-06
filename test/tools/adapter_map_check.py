#!/usr/bin/env python3
"""Known answers for THE RESULT MAPPING -- SPEC-engine-adapter S3, spec A3.

One table turns each backend's own word into the tool's vocabulary, and it
lives in the driver because the thing being driven does not get to decide
what its own answer is worth.  This suite drives that table directly: every
row of it, both backends, plus the three rules that are not rows because they
depend on the METHOD rather than on the word.

It runs no engine.  That is the point -- a mapping checked only through real
runs is a mapping checked on the words those runs happened to produce, and
the words that matter most here are the ones a healthy run never emits.

SIX SECTIONS.

  A  every raw word of both backends maps to something, and the four
     non-verdict outcomes carry no verdict.
  B  RULE 1, the one an eager mapping gets wrong: `proved' requires an
     UNBOUNDED method.  ebmc renders a bounded result as the string
     "PROVED up to bound 5", and a `startswith("PROVED")' mapping would
     publish it as a proof.
  C  RULE 3: a refutation stands on its premise audit, and the engine's own
     word survives whatever the adapter publishes.
  D  the shape of the outcome/verdict pair, as an invariant over the whole
     table rather than row by row.
  E  a word no table row covers is an ERROR, not a quiet unknown.
  F  the vocabularies are closed: nothing outside the four outcomes and the
     four verdicts can come out.

USAGE
-----
    python3 test/tools/adapter_map_check.py
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import engine_adapter                                    # noqa: E402
from engines.raw import RawOutcome                       # noqa: E402

OUTCOMES = ("decided", "unsupported", "error", "not-run")
VERDICTS = ("proved", "refuted", "bounded-clean", "unknown")
REASONS = ("timeout", "memory", "inconclusive")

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


def classify(engine, status, detail="", method=None, bound=None, audit=None):
    raw = RawOutcome(status=status, detail=detail, premise_audit=audit,
                     extra={"method": method, "bound": bound})
    outcome, verdict, reason, bound, method = engine_adapter.classify(engine, raw)
    outcome, verdict, reason, withheld = engine_adapter.apply_audit(
        engine, outcome, verdict, reason, raw)
    return {"outcome": outcome, "verdict": verdict, "reason": reason,
            "bound": bound, "method": method, "withheld": withheld}


PASSING_AUDIT = {"checked": True, "outcome": "all-premises-hold"}


def main():
    print("== A. every raw word maps, and a non-verdict carries no verdict")
    for engine, table in (("sby", engine_adapter.SBY_WORDS),
                          ("ebmc", engine_adapter.EBMC_WORDS)):
        for word, (expectOutcome, expectVerdict, expectReason) in table.items():
            got = classify(engine, word, audit=PASSING_AUDIT)
            check((got["outcome"], got["verdict"], got["reason"]) ==
                  (expectOutcome, expectVerdict, expectReason),
                  "%s/%s -> %s/%s%s" % (engine, word, got["outcome"],
                                        got["verdict"],
                                        "/" + got["reason"] if got["reason"]
                                        else ""))
            if expectOutcome != "decided":
                check(got["verdict"] is None,
                      "  and `%s' is a non-verdict outcome: no verdict at all"
                      % expectOutcome)

    print("\n== B. RULE 1: `proved' requires an unbounded method")
    # sby says one word for every passing `mode prove' stage and names the
    # method in the detail.
    got = classify("sby", "proved-by-induction",
                   detail="temporal induction at depth 5, k=4")
    check(got["verdict"] == "proved" and got["bound"] is None,
          "sby, temporal induction -> proved, no bound")
    got = classify("sby", "proved-by-induction",
                   detail="abc pdr, unbounded, at depth 5")
    check(got["verdict"] == "proved",
          "sby, abc pdr -> proved: PDR is unbounded too")
    got = classify("sby", "proved-by-induction", detail="something new",
                   bound=5)
    check(got["verdict"] == "bounded-clean" and got["bound"] == 5,
          "sby, a method not in the table -> bounded-clean, NOT proved: a "
          "method nobody has reviewed is not evidence of an unbounded proof")
    got = classify("sby", "bounded-clean-to-K=20", detail="bmc exhausted")
    check(got["verdict"] == "bounded-clean" and got["bound"] == 20,
          "sby, bmc to K=20 -> bounded-clean with its bound")

    # ebmc is the trap. It renders PROVED_WITH_BOUND as a STRING beginning
    # "PROVED", and `--aig' or a plain BMC run produces it for a property
    # k-induction would have proved.
    got = classify("ebmc", "PROVED", method="5-induction")
    check(got["verdict"] == "proved" and got["method"] == "5-induction",
          "ebmc, PROVED with proof_via 5-induction -> proved")
    got = classify("ebmc", "PROVED_WITH_BOUND", bound=5)
    check(got["verdict"] == "bounded-clean" and got["bound"] == 5,
          "ebmc, PROVED_WITH_BOUND -> bounded-clean with its bound -- the "
          "word begins `PROVED' and is not a proof")
    got = classify("ebmc", "PROVED", method=None)
    check(got["verdict"] == "bounded-clean",
          "ebmc, PROVED with NO method named -> bounded-clean: fail-closed, "
          "because a proof with no method is not evidence of one")
    got = classify("ebmc", "PROVED", method="bounded model checking")
    check(got["verdict"] == "bounded-clean",
          "and a method that is not in the unbounded table -> bounded-clean")

    print("\n== C. RULE 3: a refutation stands on its audit")
    got = classify("sby", "refuted", audit=PASSING_AUDIT)
    check(got["verdict"] == "refuted" and got["withheld"] is None,
          "an audit that passed publishes the refutation")
    for audit in (None,
                  {"checked": False, "outcome": None},
                  {"checked": True, "outcome": "premise-false-on-trace"},
                  {"checked": True, "outcome": "no-trace"},
                  {"checked": True, "outcome": "witnesses-absent-from-trace"}):
        got = classify("sby", "refuted", audit=audit)
        check(got["verdict"] == "unknown" and got["reason"] == "inconclusive"
              and got["withheld"],
              "audit %r -> unknown/inconclusive, and the reason says why: %s"
              % (audit, got["withheld"]))
    got = classify("ebmc", "REFUTED", audit=None)
    check(got["verdict"] == "unknown",
          "the same rule holds for ebmc: a refutation with no audit is not "
          "published either")

    print("\n== D. the shape of the pair, over the whole table")
    for engine, table in (("sby", engine_adapter.SBY_WORDS),
                          ("ebmc", engine_adapter.EBMC_WORDS)):
        for word in table:
            got = classify(engine, word, audit=PASSING_AUDIT)
            check(got["outcome"] in OUTCOMES,
                  "%s/%s: outcome is from the fixed set" % (engine, word))
            check(got["verdict"] is None or got["verdict"] in VERDICTS,
                  "%s/%s: verdict is null or from the fixed set"
                  % (engine, word))
            check((got["verdict"] == "unknown") == (got["reason"] in REASONS),
                  "%s/%s: a reason accompanies `unknown' and nothing else"
                  % (engine, word))
            check(not (got["outcome"] != "decided" and got["verdict"]),
                  "%s/%s: no verdict outside a decided outcome"
                  % (engine, word))

    print("\n== E. an uncovered word is an error, not a quiet unknown")
    for engine in ("sby", "ebmc"):
        got = classify(engine, "something-nobody-wrote-a-row-for")
        check(got["outcome"] == "error" and got["verdict"] is None,
              "%s: a word no row covers -> error with no verdict" % engine)
    # The case the plan names: the process exited cleanly and said nothing.
    got = classify("sby", "no-verdict")
    check(got["outcome"] == "error" and got["verdict"] is None,
          "a backend that exited normally and emitted no verdict is an "
          "adapter-level error, never a property result")

    print("\n== F. nothing can produce a proved or refuted by accident")
    dangerous = []
    for engine, table in (("sby", engine_adapter.SBY_WORDS),
                          ("ebmc", engine_adapter.EBMC_WORDS)):
        for word in list(table) + ["PROVED", "PROVED_WITH_BOUND",
                                   "proved-by-induction", "unheard-of"]:
            # No method, no audit: the least evidence a backend can give.
            got = classify(engine, word)
            if got["verdict"] in ("proved", "refuted"):
                dangerous.append("%s/%s -> %s" % (engine, word, got["verdict"]))
    check(not dangerous,
          "with no method named and no audit, NO raw word of either backend "
          "produces a proved or a refuted%s"
          % ("" if not dangerous else ": " + "; ".join(dangerous)))

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
