#!/usr/bin/env python3
"""The verdict grammar -- A6, closing review R8.

R8: wave 1 asked "is this method unbounded?" with `name in lowered' over free
text, so any description containing `induction' could be promoted to
`proved'.  Here each backend's output is parsed into a TOKEN and the
unbounded table is a set of tokens.

The positive half runs real engines on real unit corpora, because a table
that agrees with itself proves nothing about what sby and ebmc actually
print.  The negative half drives `verdict.decide' directly with constructed
backend output -- labelled below as protocol test data, since a backend that
says `bounded induction' is not something any corpus here produces on
purpose.

    python3 test/tools/adapter_map_check.py
"""

import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts"))

from adapter_common import (EBMC, Report, adapt, generate,        # noqa: E402
                            retune, transport, VEVAL)
from engines import verdict as verdicts        # noqa: E402
from engines.attempt import Budget, now as mono    # noqa: E402
from engines.raw import RawOutcome              # noqa: E402

report = Report()
check = report.check


def fake_sby(status, stages=(), detail="", audit=None, method=None):
    """A constructed backend answer.

    TEST DATA, NOT A HARDWARE CASE: these are shapes a backend COULD emit,
    written here to check that the grammar refuses them. No solver ran and
    nothing is claimed about any design.
    """
    return RawOutcome(status=status, detail=detail,
                      premise_audit=audit,
                      extra={"stage_records": list(stages), "method": method})


def stage(name="s", mode="prove", status="PASS", engines="smtbmc boolector",
          depth=5, **detail):
    record = {"mode": mode, "depth": depth, "engine": engines}
    record.update(detail)
    return {"stage": name, "mode": mode, "depth": depth, "status": status,
            "engines": engines, "engine_detail": record}


def decide(engine, raw):
    decision = verdicts.decide(engine, raw)
    decision, withheld = verdicts.apply_audit(decision, raw)
    return decision, withheld


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    if not os.path.exists(EBMC):
        raise SystemExit("no ebmc at %s" % EBMC)

    with tempfile.TemporaryDirectory() as work:
        out, log = transport(work, "sby", ["test/tools/sby_unit.sv",
                                           "test/tools/sby_unit_design.v"],
                             "sby_unit")
        jobs, _ = generate(work, "sby", out, log,
                           ["test/tools/sby_unit_design.v"],
                           ("--engine", "sby", "--timeout", "120",
                            "--whole-design", "sby_unit.u_dut"))
        root = os.path.join(work, "root")

        print("== A. sby, the real answers")
        _, proved = adapt(retune(jobs["p_clear_zeroes"], work, "m-proved",
                                 ladder=[["prove_d5", "prove", 5, None]]), root)
        check(proved["verdict"] == "proved" and
              proved["evidence"]["method_token"] == "temporal-induction",
              "a real induction proof is `proved' with the TOKEN "
              "temporal-induction, not a sentence")
        check(proved["evidence"]["bound"]["value"] is None,
              "an unbounded proof carries no bound")

        _, pdr = adapt(retune(jobs["p_clear_zeroes"], work, "m-pdr",
                              method="abc pdr", solver=None,
                              ladder=[["prove_d5", "prove", 5, None]]), root)
        check(pdr["verdict"] == "proved" and
              pdr["evidence"]["method_token"] == "pdr",
              "a real PDR proof is `proved' with the token pdr, not with "
              "temporal-induction")

        _, refuted = adapt(retune(jobs["p_stream_sets"], work, "m-refuted",
                                  ladder=[["prove_d5", "prove", 5, None]]),
                           root)
        check(refuted["verdict"] == "refuted",
              "the real counterexample is `refuted'")
        check(refuted["premises"] is not None,
              "with the premises it stands on recorded")

        _, bounded = adapt(retune(jobs["p_clear_zeroes"], work, "m-bmc",
                                  ladder=[["bmc_d5", "bmc", 5, None]]), root)
        found = bounded["evidence"]["bound"]
        check(bounded["verdict"] == "bounded-clean" and found["value"] == 5,
              "a real bmc PASS is bounded-clean to its depth")
        check(found["unit"] == "sby depth (steps 0..depth-1 checked)" and
              "PASS" in (found["source"] or ""),
              "with the unit and the line it came from: %s" % found["source"])

        _, basecase = adapt(retune(jobs["p_stream_sets"], work, "m-basecase",
                                   ladder=[["prove_d1", "prove", 1, None]]),
                            root)
        found = basecase["evidence"]["bound"]
        check(basecase["verdict"] == "bounded-clean" and found["value"] == 1,
              "a prove rung whose basecase completed and whose induction did "
              "not is bounded-clean to that depth")
        check("basecase" in (found["source"] or ""),
              "and the source is the basecase line: %s" % found["source"])

        print("== B. ebmc, the real answers")
        dout, dlog = transport(work, "dis", ["test/tools/discharge_unit.sv"],
                               "discharge_unit")
        djobs, _ = generate(work, "dis", dout, dlog,
                            ["test/tools/discharge_unit.sv"],
                            ("--engine", "ebmc", "--timeout", "120",
                             "--whole-design", "discharge_unit.u_dut"))
        droot = os.path.join(work, "droot")
        _, kind = adapt(retune(djobs["p_gnt_needs_req"], work, "m-kind",
                               method="k-induction", solver="builtin",
                               ladder=[["kind_d5", "prove", 5, None]]), droot)
        check(kind["verdict"] == "proved" and
              kind["evidence"]["method_token"] == "k-induction",
              "ebmc's `<k>-induction' parses to the k-induction token")
        check(kind["evidence"]["raw_detail"] and
              "PROVED" in kind["evidence"]["raw_detail"],
              "with the engine's own words kept beside it")

        _, ebound = adapt(retune(djobs["p_gnt_needs_req"], work, "m-ebmc-bmc",
                                 method="bmc", solver="builtin",
                                 ladder=[["bmc_d5", "bmc", 5, None]]), droot)
        found = ebound["evidence"]["bound"]
        check(ebound["verdict"] == "bounded-clean" and found["value"] == 5 and
              found["unit"] == "ebmc timeframes",
              "`PROVED up to bound 5' is bounded-clean to 5 ebmc timeframes")

        _, erefuted = adapt(retune(djobs["p_gnt_holds"], work, "m-ebmc-ref",
                                   method="bmc", solver="builtin",
                                   ladder=[["bmc_d5", "bmc", 5, None]]), droot)
        check(erefuted["verdict"] == "refuted",
              "ebmc's real counterexample is `refuted'")
        check(erefuted["trace"]["status"] == "normalized",
              "and its trace normalized")

        print("== C. what the grammar refuses (constructed backend output)")
        negatives = [
            ("`bounded induction' in the detail",
             "sby", fake_sby("proved-by-induction",
                             [stage(engines="bounded induction")])),
            ("`no induction' in the detail",
             "sby", fake_sby("proved-by-induction",
                             [stage(engines="no induction")])),
            ("a prove PASS whose induction never closed",
             "sby", fake_sby("proved-by-induction",
                             [stage(induction_closed=False,
                                    basecase_completed=False)])),
            ("a prove PASS where the summary says induction FAIL",
             "sby", fake_sby("proved-by-induction",
                             [stage(induction_closed=True, induction="FAIL")])),
            ("a TIMEOUT with only an attempted step in the log",
             "sby", fake_sby("timeout",
                             [stage(name="prove_d10", status="TIMEOUT",
                                    depth=10, last_checked_step=7,
                                    induction_closed=False,
                                    basecase_completed=False)])),
            ("ebmc PROVED with no proof_via",
             "ebmc", RawOutcome(status="PROVED", detail="PROVED",
                                extra={"method": None})),
            ("ebmc PROVED via a method nobody audited",
             "ebmc", RawOutcome(status="PROVED", detail="PROVED",
                                extra={"method": "ranking function lemma"})),
            ("`PROVED up to bound' with no number",
             "ebmc", RawOutcome(status="PROVED_WITH_BOUND",
                                detail="PROVED up to bound",
                                extra={"method": "bmc"})),
            ("ebmc reporting the target as an ASSUMPTION",
             "ebmc", RawOutcome(status="ASSUMED", detail="ASSUMED",
                                extra={"method": None})),
        ]
        for what, engine, raw in negatives:
            decision, _ = decide(engine, raw)
            check(decision.verdict not in ("proved", "refuted"),
                  "%s: not proved and not refuted (got %r)"
                  % (what, decision.verdict))
            check(decision.verdict != "bounded-clean" or
                  decision.bound["value"] is not None,
                  "%s: never bounded-clean without a bound" % what)
            check(decision.outcome in ("completed", "error", "unsupported",
                                       "not-run"),
                  "%s: a legal outcome (%s)" % (what, decision.outcome))

        timeout, _ = decide("sby", negatives[4][2])
        check(timeout.verdict == "unknown" and timeout.bound["value"] is None,
              "the depth-10 TIMEOUT is unknown with NO bound: step 7 was "
              "attempted, not checked")
        assumed, _ = decide("ebmc", negatives[8][2])
        check(assumed.outcome == "error" and assumed.verdict is None,
              "a target reported as ASSUMED is an error, not a proof")
        no_via, _ = decide("ebmc", negatives[5][2])
        check(no_via.verdict == "unknown" and
              no_via.verdict_reason == "no method reported",
              "PROVED with no method is unknown, no longer downgraded to "
              "bounded-clean")
        unaudited, _ = decide("ebmc", negatives[6][2])
        check(unaudited.method_token == "ranking function lemma",
              "an unaudited method is kept verbatim for review")

        print("== D. a refutation whose audit did not pass is not published")
        for audit, label in ((None, "no audit at all"),
                             ({"checked": False, "outcome": None},
                              "an audit nobody ran"),
                             ({"checked": True,
                               "outcome": "premise-false-on-trace"},
                              "an audit that failed")):
            decision, withheld = decide(
                "sby", fake_sby("refuted", [stage(status="FAIL")],
                                audit=audit))
            check(decision.verdict == "unknown" and withheld,
                  "%s: the refutation is withheld, not published" % label)
            check("premise audit" in (withheld or ""),
                  "%s: and the reason says why" % label)
        decision, withheld = decide(
            "sby", fake_sby("refuted", [stage(status="FAIL")],
                            audit={"checked": True,
                                   "outcome": "all-premises-hold"}))
        check(decision.verdict == "refuted" and withheld is None,
              "an audit that passed publishes the refutation")

        print("== E. a budget that ran out does not turn into evidence")
        budget = Budget(mono() - 100.0, 1.0)
        decision = verdicts.decide("sby", fake_sby(
            "proved-by-induction", [stage(induction_closed=True,
                                          induction="pass")]))
        check(decision.verdict == "proved", "the raw answer is a proof")
        decision, after = verdicts.apply_deadline(decision, budget, None)
        check(after is True and decision.verdict == "unknown" and
              decision.verdict_reason == "result arrived after the budget",
              "and it is not published as one when it arrived after the limit")
        decision = verdicts.decide("sby", fake_sby(
            "proved-by-induction", [stage(induction_closed=True,
                                          induction="pass")]))
        decision, after = verdicts.apply_deadline(
            decision, Budget(mono(), None), None)
        check(after is None and decision.verdict == "proved",
              "with no limit configured the comparison is null and the proof "
              "stands")

        print("== F. a trace that will not normalize keeps the verdict")
        check(refuted["verdict"] == "refuted" and refuted["trace"]["raw"],
              "the real refutation still says refuted with its raw file")
        broken = retune(jobs["p_stream_sets"], work, "m-trace-broken",
                        ladder=[["prove_d5", "prove", 5, None]])
        _, again = adapt(broken, root)
        check(again["verdict"] == "refuted",
              "and re-running it says refuted again, whatever the trace does")

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
