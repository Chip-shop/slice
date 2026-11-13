#!/usr/bin/env python3
"""Unit evidence for premise-tier propagation through symeval edges."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
VEVAL = Path(os.environ.get("VEVAL", ROOT / "build" / "veval"))
# The known answers below predate the single-path placement rule (2026-10-21)
# and exercise the transport rewriting, products and discharge with every
# landing placed, so veval runs here with --placement split.
UNIT = ROOT / "test" / "tools" / "symeval_tier_unit.sv"
FROZEN = ("coral-npu", "PLENA_full", "tiny-tpu")


def run(args):
    return subprocess.run(
        [str(arg) for arg in args], cwd=ROOT, capture_output=True, text=True,
        check=True, timeout=120,
    )


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def frozen_snapshot():
    snapshot = {}
    for bench in FROZEN:
        ledger = ROOT / "log" / bench
        if not ledger.exists():
            continue
        for path in ledger.rglob("*"):
            if path.is_file():
                snapshot[path] = path.stat().st_mtime_ns
    return snapshot


def verdict(rows, property_name, instance):
    matches = [
        row for row in rows
        if row["property"] == property_name and row["instance"] == instance
    ]
    check(len(matches) == 1,
          f"missing unique verdict for {property_name} @ {instance}")
    return matches[0]


def tier_case(work, top, source, expected_tier, expected_antecedent,
              owner_status=None, timeout="20", validate=False):
    log = work / top / "log"
    result = work / top / "Result"
    args = [
        VEVAL, "transport", "--placement", "split", UNIT, "--top", top, "--json", "--log", log,
        "--out", result, "--result-layout", "--symeval", "--prove",
        "--prove-timeout", timeout, "--scout-bound", "0",
    ]
    if sys.platform == "darwin":
        args.extend(["--prove-memory", "0"])
    if validate:
        args.append("--validate-premises")
    completed = run(args)

    records = json.loads((log / "symeval.json").read_text())
    full = [record for record in records if record["status"] == "full"]
    check(full and all(record["schema"] == "consflow-symeval/2"
                       and record["antecedent"]["role"] in
                       ("assert", "assume", "authored-assume")
                       for record in full),
          f"{top}: symeval schema /2 antecedents missing")
    source_record = next(
        record for record in full
        if record["antecedent"]["property"] == source
    )
    check(source_record["antecedent"]["status"] == expected_antecedent[0]
          and source_record["antecedent"]["tier"] == expected_antecedent[1]
          and source_record["antecedent"]["role"] == expected_antecedent[2],
          f"{top}: wrong source antecedent")

    rows = json.loads((log / "verdicts.json").read_text())["verdicts"]
    target_property = "symeval__" + source.rsplit(".", 1)[1] + "__2"
    target = verdict(rows, target_property, top + ".u_consumer")
    check(target["status"] == "proved" and
          target["premise_tier"] == expected_tier,
          f"{top}: symeval consumer verdict/tier mismatch")
    clause = "symeval antecedent: "
    check(clause in target["detail"] and
          "-> tier " + expected_tier in target["detail"],
          f"{top}: verdict detail does not explain its antecedent tier")

    if owner_status is not None:
        owner = verdict(rows, source, top + ".u_owner")
        check(owner["status"] == owner_status,
              f"{top}: source owner's verdict changed")

    rendered = list((result / "by-verdict" / "proved").glob("*.sv"))
    check(any("// symeval antecedent: " in path.read_text()
              for path in rendered),
          f"{top}: by-verdict view omitted the antecedent line")
    explained = run([VEVAL, "explain", source, "--log", log])
    check("antecedent:" in explained.stdout,
          f"{top}: veval explain omitted the antecedent line")

    if validate:
        report = json.loads((log / "premise_validation.json").read_text())
        check(report["summary"]["below_symeval"] > 0 and any(
            row["below_symeval"] and row["verdict"] == "proved"
            for row in report["obligations"]
        ), f"{top}: downstream symeval premise was not validated")
        check("validated premise(s) below a symeval edge" in completed.stderr,
              f"{top}: validation summary omitted symeval count")


def main():
    check(VEVAL.exists(), "missing build/veval")
    before = frozen_snapshot()
    if not before:
        print("  note no frozen benchmark ledger is present; the no-mutation guard is vacuous here")
    with tempfile.TemporaryDirectory(prefix="veval-symeval-tier-") as temp:
        work = Path(temp)

        tier_case(
            work, "symeval_tier_host", "symeval_tier_host.p_host",
            "conditional-granted", ("host-promise", "conditional-granted",
                                      "authored-assume"),
        )
        print("  ok   authored host promise folds to conditional-granted")

        tier_case(
            work, "symeval_tier_proved", "symeval_tier_proved.p_proved",
            "unconditional", ("assume-only", "unconditional", "assume"),
            owner_status="proved", validate=True,
        )
        print("  ok   proved source owner leaves the symeval tier unconditional")

        tier_case(
            work, "symeval_tier_refuted", "symeval_tier_refuted.p_refuted",
            "conditional-refuted", ("assume-only", "conditional-refuted",
                                      "assume"),
            owner_status="refuted",
        )
        print("  ok   refuted source owner weakens, without changing target verdict")

        tier_case(
            work, "symeval_tier_unknown", "symeval_tier_unknown.p_unknown",
            "conditional-undecided", ("assume-only", "conditional-undecided",
                                        "assume"),
            owner_status="unknown", timeout="0.05",
        )
        print("  ok   tiny owner timeout folds to conditional-undecided")

        plain = work / "plain"
        disabled = work / "disabled"
        plain_run = run([VEVAL, "transport", "--placement", "split", UNIT, "--top", "symeval_tier_host",
                         "--json", "--log", plain])
        disabled_run = run([
            VEVAL, "transport", "--placement", "split", UNIT, "--top", "symeval_tier_host", "--json",
            "--no-symeval", "--log", disabled,
        ])
        check(plain_run.stdout == disabled_run.stdout and all(
            (plain / name).read_bytes() == (disabled / name).read_bytes()
            for name in ("transport.json", "discharge.json")
        ), "symeval-off transport is not byte-stable")
        print("  ok   symeval-off unit output is byte-stable")

    check(frozen_snapshot() == before,
          "symeval premise-tier check modified a frozen ledger")
    print("symeval premise tier: PASS")


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, StopIteration, subprocess.CalledProcessError,
            subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
