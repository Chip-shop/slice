#!/usr/bin/env python3
"""Unit checks for native results and fused ConsFlow lowering."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
VEVAL = ROOT / "build" / "veval"
DRIVER = ROOT / "lower" / "bin" / "consflow-lower"
UNIT = ROOT / "test" / "tools" / "lowering_unit.sv"


def run(args, cwd=ROOT):
    return subprocess.run(
        [str(arg) for arg in args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
    )


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def startswith_records(records, source):
    return [record for record in records if record["source_property"] == source]


def main():
    check(VEVAL.exists(), "missing build/veval")
    check(DRIVER.exists(), "missing lower/bin/consflow-lower")

    # The vendored upstream suite intentionally lacks its example fixtures.
    # Keep the known failure visible and pinned instead of treating it as a
    # result from the veval seam.
    upstream = subprocess.run(
        [sys.executable, "-m", "pytest", "lower/test", "-q",
         "--ignore=lower/test/failure", "--ignore=lower/test/old"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    upstream_summary = upstream.stdout + upstream.stderr
    check(upstream.returncode != 0,
          "vendored upstream suite unexpectedly hid its missing-fixture baseline")
    check(re.search(r"20 failed, 75 passed, 18 skipped, 58 errors", upstream_summary),
          "vendored upstream missing-fixture baseline changed")
    print("  ok   vendored upstream baseline: 20 failed, 75 passed, 18 skipped, 58 errors")

    with tempfile.TemporaryDirectory(prefix="veval-lowering-check-") as temp:
        work = Path(temp)

        # The standalone entry point accepts a decoder cone without a veval
        # hierarchy and keeps the instance null in the shared record schema.
        standalone_path = work / "standalone.json"
        run([VEVAL, "lower", "--top", "lowering_decode", UNIT,
             "--out", standalone_path])
        standalone = json.loads(standalone_path.read_text())
        check(len(standalone) == 1 and standalone[0]["instance"] is None
              and standalone[0]["status"] == "full"
              and standalone[0]["obligation"]["status"] == "proved"
              and standalone[0].get("evaluator") == "consflow-symbolic",
              "standalone decoder lowering did not produce a proved null-instance record")
        print("  ok   standalone decoder cone emits a proved null-instance record")

        # B2: the vendored public demo is fully translated and fully proved,
        # and the normalized seam records do not contain run-time noise.
        demo_a = work / "demo-a.json"
        demo_b = work / "demo-b.json"
        run([VEVAL, "lower", "--out", demo_a])
        run([VEVAL, "lower", "--out", demo_b])
        check(demo_a.read_bytes() == demo_b.read_bytes(),
              "standalone public-demo records are not byte-stable")
        demo = json.loads(demo_a.read_text())
        check(len(demo) == 2 and all(
            record["status"] == "full"
            and record["obligation"]["status"] == "proved"
            for record in demo
        ), "public demo is not 2/2 full and 2/2 proved")
        print("  ok   standalone public demo: 2/2 full and 2/2 proved")

        # Default and explicit --no-lower must not change ordinary transport.
        plain_log = work / "plain-log"
        no_lower_log = work / "no-lower-log"
        plain = run([VEVAL, "transport", UNIT, "--top", "lowering_unit",
                     "--json", "--log", plain_log])
        no_lower = run([VEVAL, "transport", UNIT, "--top", "lowering_unit",
                        "--json", "--no-lower", "--log", no_lower_log])
        check(plain.stdout == no_lower.stdout,
              "default transport differs from --no-lower")
        for name in ("transport.json", "discharge.json"):
            check((plain_log / name).read_bytes() ==
                  (no_lower_log / name).read_bytes(),
                  f"default transport differs from --no-lower in {name}")
        print("  ok   default transport is byte-stable with --no-lower")

        unattempted_result = work / "Result" / "unattempted"
        run([VEVAL, "transport", UNIT, "--top", "lowering_unit",
             "--out", unattempted_result, "--result-layout"])
        unattempted_manifest = json.loads(
            (unattempted_result / "manifest.json").read_text()
        )
        check(any((unattempted_result / "by-verdict" / "unattempted").glob("*.sv")),
              "a no-prove result has no unattempted landing files")
        check(unattempted_manifest["counts"].get("unattempted", 0) > 0
              and unattempted_manifest["counts"].get("unknown", 0) == 0,
              "unattempted landings were folded into unknown")
        print("  ok   no-prove result uses the unattempted bucket")

        # B1: one checked lowering crosses the decoder, a second crosses the
        # consumer, and normal proof/ownership chooses the final obligation.
        result = work / "Result" / "lowering-unit"
        log = work / "log"
        fused = run([VEVAL, "transport", UNIT, "--top", "lowering_unit",
                     "--out", result, "--result-layout", "--log", log, "--lower",
                     "--lower-cone-cap", "1", "--prove", "--prove-timeout", "20",
                     "--scout-bound", "0"])
        check("top reasons:" in fused.stderr
              and "lowering: sequential cone" in fused.stderr
              and "lowering: cone over cap" in fused.stderr,
              "lowering summary omitted its top failed reasons")
        lowering = json.loads((log / "lowering.json").read_text())
        lower = startswith_records(lowering, "lowering_unit.p_lower")
        check(any(record["status"] == "full" and
                  record["obligation"]["status"] == "proved"
                  and record.get("evaluator") == "consflow-symbolic"
                  for record in lower),
              "decoder lowering was not formally proved")
        sequential = startswith_records(lowering, "lowering_unit.p_sequential")
        check(any(record["reason"] == "lowering: sequential cone"
                  for record in sequential),
              "sequential cone was not kept blocked")
        cap = startswith_records(lowering, "lowering_unit.p_cap")
        check(any(record["reason"] == "lowering: cone over cap" for record in cap),
              "over-cap cone was not kept blocked")

        transport = json.loads((log / "transport.json").read_text())["transports"]
        blocked = [
            row for row in transport
            if row["property"] == "lowering_unit.p_lower"
            and row["instance"] == "lowering_unit.u_consumer"
        ]
        check(blocked and blocked[0]["result"] == "blocked",
              "the original binding route was not recorded as blocked")
        lowered = [
            row for row in transport
            if row["property"].startswith("lowered__p_lower__")
            and row["instance"] == "lowering_unit.u_consumer"
            and row.get("edges")
        ]
        check(lowered and any(
            edge.get("kind") == "lowered" for edge in lowered[-1]["edges"]
        ), "lowered edge is absent from transport.json")
        check(all(row["property"] != "lowering_unit.p_lower" for row in lowered),
              "lowered labels escaped their reserved namespace")

        verdicts = json.loads((log / "verdicts.json").read_text())["verdicts"]
        consumer = [
            row for row in verdicts
            if row["property"].startswith("lowered__p_lower")
            and row["instance"] == "lowering_unit.u_consumer"
            and row["status"] == "proved"
        ]
        check(consumer, "lowered consumer landing was not proved")
        check(all(row.get("evidence_origin") == "lowering_unit.p_lower"
                  for row in consumer),
              "proved lowered landing lost its evidence origin")
        rendered = list((result / "by-verdict" / "proved").glob("*p_lower*.sv"))
        check(rendered, "no proved by-verdict file for the lowered property")
        rendered_text = "\n".join(path.read_text() for path in rendered)
        check("// route:" in rendered_text and "cvc5 proved " in rendered_text
              and " s)" in rendered_text and "// lowered:        yes" in rendered_text,
              "by-verdict lowering provenance is missing")
        explain = run([VEVAL, "explain", "lowering_unit.p_lower", "--log", log])
        check(all(token in explain.stdout for token in (
            "lowered(low:", "role:", "premises:", "verdict:", "trace:"
        )), "veval explain did not print the complete lowering chain")
        print("  ok   fused decoder/consumer lowering with provenance")

        # A false source S makes S and y=D(x) implies T vacuously true, so it
        # cannot exercise the refuted-obligation guard. Injecting a false
        # emitted target instead gives cvc5 a real counterexample.
        false_request = work / "false-request.json"
        false_output = work / "false-output.json"
        false_request.write_text(json.dumps([{
            "id": "false:1",
            "source_property": "injected_false",
            "module": "lowering_decode",
            "instance": "unit.u_decode",
            "x": ["raw"],
            "y": ["decoded"],
            "cone": str(UNIT),
            "source_text": "raw",
            "target_text": "false",
            "false_target": True,
        }]))
        run([DRIVER, "--batch", false_request, "--out", false_output])
        false_record = json.loads(false_output.read_text())[0]
        check(false_record["status"] == "failed" and
              false_record["obligation"]["status"] == "refuted",
              "refuted lowering obligation was accepted")
        print("  ok   refuted injected target stays blocked")

        # A1/A5 on a small corpus: the layout is complete and schema-shaped.
        manifest_text = (result / "manifest.json").read_text()
        manifest = json.loads(manifest_text)
        check(manifest["schema"] == "consflow-result/1",
              "manifest schema is missing")
        for key in ("binary_revision", "timestamp", "inputs", "budgets",
                    "flags", "counts"):
            check(key in manifest, f"manifest missing {key}")
        for verdict in ("proved", "refuted", "bounded-clean", "unknown",
                        "assume-only", "unsupported"):
            check(verdict in manifest["counts"],
                  f"manifest missing the {verdict} count")
        check(list(manifest) == ["schema", "binary_revision", "timestamp",
                                 "inputs", "budgets", "flags", "counts"]
              and list(manifest["counts"]) == sorted(manifest["counts"]),
              "manifest key ordering is not deterministic")
        legacy = result.parent / "lowering-unitSpec"
        check(legacy.is_symlink() and legacy.resolve() == (result / "products").resolve(),
              "legacy product compatibility symlink is wrong")
        print("  ok   unified result manifest and compatibility symlink")

    print("lowering check: PASS")


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
