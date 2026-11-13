#!/usr/bin/env python3
"""Known answers for the PREMISE-VALIDATION pass (--validate-premises).

Ruled (Leiqi, 2026-08-12): only formal-method proofs count as correctness
evidence, so every assumption the tool plants -- transported assume copies,
derived tie-off/clamp premises, reset-contract copies -- owes a FORMAL proof
obligation, asserted in the context that justifies it under that context's own
full premise set.  This suite pins the pass from outside, on
test/tools/premise_validation_unit.sv:

  A  A HEALTHY assume->assume CHAIN PROVES.  `pv_in_small' is wired whole
     down three levels; its copy at u_dut is justified at the top boundary,
     its copy at u_mid at the whole-design instance (both in the run's own
     elaboration), and its copy at u_inner in pv_mid's STANDALONE harness.
     All three obligations come back `proved'.

  B  A DERIVED CLAMP PREMISE PROVES.  pv_mid drives u_leaf.a through
     `m_in > 9 ? 9 : m_in'; the derived `a <= 9' is asserted in pv_mid's own
     model -- the model the recognizer read it from.  This is the net that
     would have caught the W2b clamp misread.

  C  A HOST PROMISE AT THE TOP IS DISCLOSED TRUST, NOT AN OBLIGATION.  The
     authored `pv_in_small' and `pv_live' appear under `trust' as
     host-promise entries; the reset contract as reset-contract-top.  No
     obligation row exists for the authored entries themselves.

  D  A LIVENESS-SHAPED ASSUMPTION IS UNCONSTRUCTIBLE, NEVER SILENTLY
     SKIPPED.  `pv_live' (s_eventually) lands as a premise; its obligations
     are recorded `unconstructible' with the liveness refusal sentence --
     never handed to an engine, never `proved', never dropped from the
     ledger.

  E  THE PASS IS ADDITIVE.  verdicts.json is not created by a run without
     --prove, and transport.json/discharge.json are byte-identical with and
     without --validate-premises: the pass writes premise_validation.json
     (and premise_cex/) and nothing else.

  F  THE SUMMARY LINE carries the split, so a reader of the tail of a long
     log sees the counts (and any refutation is repeated there -- pinned by
     src/prove/test_premise_validation.cpp, whose hand-broken fixture is the
     only way to make one exist).

The REFUTATION case itself lives in the C++ test, not here: the transport
machinery refuses to create a copy whose claim does not follow (the binding
would be Blocked), so the broken fixture must be built at the validation
layer's input format -- the transports vector -- which no CLI run can reach.

USAGE
-----
    python3 test/tools/premise_validation_check.py
    VEVAL=/path/to/veval python3 test/tools/premise_validation_check.py

Needs Spot's ltl2tgba (as every monitor does); stops rather than skips when it
is missing, because a suite that silently skipped every section would report
success for a pass nobody exercised.
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
CORPUS = os.path.join(ROOT, "test", "tools", "premise_validation_unit.sv")
TOP = "premise_validation_unit"

LIVENESS = "liveness: no finite-trace violation; safety fragment only"

failures = 0


def check(ok, what):
    global failures
    print(("ok  " if ok else "FAIL ") + what)
    if not ok:
        failures += 1


def run(logdir, validate):
    cmd = [VEVAL, "transport", CORPUS, "--top", TOP, "--log", logdir]
    if validate:
        cmd.append("--validate-premises")
        if sys.platform == "darwin":
            cmd.extend(["--prove-memory", "0"])
    done = subprocess.run(cmd, capture_output=True, text=True)
    if done.returncode != 0:
        print(done.stdout)
        print(done.stderr)
        sys.exit("veval transport failed")
    return done


def rows(report, kind):
    return [o for o in report["obligations"] if o["kind"] == kind]


def main():
    if shutil.which("ltl2tgba") is None:
        sys.exit("ltl2tgba (Spot) not found; this suite cannot run without it")
    if not os.path.exists(VEVAL):
        sys.exit(VEVAL + " not found; run `make build' first")

    work = tempfile.mkdtemp(prefix="veval_premise_validation_")
    plain_dir = os.path.join(work, "plain")
    valid_dir = os.path.join(work, "validated")

    run(plain_dir, validate=False)
    done = run(valid_dir, validate=True)

    record_path = os.path.join(valid_dir, "premise_validation.json")
    check(os.path.exists(record_path), "premise_validation.json is written")
    with open(record_path) as handle:
        report = json.load(handle)

    # --- A: the healthy chain ------------------------------------------------
    copies = {o["consumer"]: o for o in rows(report, "assume-copy")
              if "pv_in_small" in o["property"]}
    chain = [
        (TOP + ".u_dut", TOP, "run-elaboration"),
        (TOP + ".u_dut.u_mid", TOP + ".u_dut", "run-elaboration"),
        (TOP + ".u_dut.u_mid.u_inner", TOP + ".u_dut.u_mid",
         "standalone-harness"),
    ]
    check(len(copies) == 3, "pv_in_small: three assume copies enumerated")
    for consumer, context, model in chain:
        row = copies.get(consumer)
        ok = (row is not None and row["verdict"] == "proved"
              and row["context"] == context and row["context_model"] == model)
        check(ok, "pv_in_small @ %s: proved in %s (%s)"
              % (consumer, context, model))

    # --- B: the derived premises --------------------------------------------
    clamps = rows(report, "derived-clamp")
    check(len(clamps) == 1 and clamps[0]["verdict"] == "proved"
          and clamps[0]["context"] == TOP + ".u_dut.u_mid",
          "the derived clamp premise proves in the model it was read from")
    ties = rows(report, "derived-tie-off")
    check(len(ties) == 1 and ties[0]["verdict"] == "proved"
          and ties[0]["context"] == TOP + ".u_dut.u_mid",
          "the derived tie-off premise proves in the model it was read from")

    # --- the reset-contract copies ------------------------------------------
    resets = rows(report, "reset-contract-copy")
    check(len(resets) == 2 and all(o["verdict"] == "proved" for o in resets),
          "both reset-contract copies prove (always ancestor -> copy)")

    # --- C: disclosed trust --------------------------------------------------
    trust = {(t["kind"], t["property"].split(".")[-1]) for t in report["trust"]}
    check(("host-promise", "pv_in_small") in trust,
          "pv_in_small itself is a host promise -- disclosed trust")
    check(("host-promise", "pv_live") in trust,
          "pv_live itself is a host promise -- disclosed trust")
    check(("reset-contract-top", "reset_contract_power_on") in trust,
          "the authored reset contract is disclosed trust")
    authored_rows = [o for o in report["obligations"]
                     if o["consumer"] == TOP]
    check(not authored_rows,
          "no obligation row exists for the authored entries themselves")

    # --- D: liveness is unconstructible, on the record -----------------------
    live = [o for o in rows(report, "assume-copy") if "pv_live" in o["property"]]
    check(len(live) == 2 and all(o["verdict"] == "unconstructible"
                                 and LIVENESS in o["detail"] for o in live),
          "pv_live's copies are unconstructible with the liveness sentence")

    # --- the totals ----------------------------------------------------------
    summary = report["summary"]
    check(summary["obligations"] == 9 and summary["proved"] == 7
          and summary["refuted"] == 0 and summary["unknown"] == 0
          and summary["unconstructible"] == 2 and summary["trust"] == 3,
          "summary: 9 obligations -- 7 proved, 2 unconstructible, 3 trust")

    # --- E: additive ---------------------------------------------------------
    for name in ("transport.json", "discharge.json"):
        with open(os.path.join(plain_dir, name), "rb") as a, \
             open(os.path.join(valid_dir, name), "rb") as b:
            check(a.read() == b.read(),
                  name + " is byte-identical with and without the pass")
    check(not os.path.exists(os.path.join(valid_dir, "verdicts.json")),
          "no verdicts.json appears: the pass decides obligations, not "
          "landings")

    # --- F: the summary line -------------------------------------------------
    check("premise validation: 9 obligation(s) -- 7 proved, 0 refuted, "
          "0 unknown, 2 unconstructible" in done.stderr,
          "the console summary carries the split")

    shutil.rmtree(work, ignore_errors=True)
    print("all ok" if failures == 0 else "FAILURES")
    sys.exit(0 if failures == 0 else 1)


if __name__ == "__main__":
    main()
