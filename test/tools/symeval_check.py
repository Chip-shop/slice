#!/usr/bin/env python3
"""Unit checks for the native C++ symbolic-evaluation path."""

import json
import os
from pathlib import Path
import subprocess
import shutil
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
VEVAL = Path(os.environ.get("VEVAL", ROOT / "build" / "veval"))
# The known answers below predate the single-path placement rule (2026-10-21)
# and exercise the transport rewriting, products and discharge with every
# landing placed, so veval runs here with --placement split.
UNIT = ROOT / "test" / "tools" / "symeval_unit.sv"
FROZEN = ("coral-npu", "PLENA_full", "tiny-tpu")


def run(args, cwd=ROOT, env=None):
    if sys.platform == "darwin" and "--prove" in args:
        args = [*args, "--prove-memory", "0"]
    return subprocess.run(
        [str(arg) for arg in args],
        cwd=cwd,
        capture_output=True,
        text=True,
        check=True,
        timeout=120,
        env=env,
    )


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def startswith_records(records, source):
    return [record for record in records if record["source_property"] == source]


def frozen_snapshot():
    snapshot = {}
    for bench in FROZEN:
        root = ROOT / "log" / bench
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            snapshot[path] = path.stat().st_mtime_ns
    return snapshot


def main():
    check(VEVAL.exists(), "missing build/veval")
    before = frozen_snapshot()
    if not before:
        print("  note no frozen benchmark ledger is present; the no-mutation guard is vacuous here")

    with tempfile.TemporaryDirectory(prefix="veval-symeval-check-") as temp:
        work = Path(temp)

        standalone_path = work / "standalone.json"
        run([VEVAL, "symeval", "--top", "symeval_decode", UNIT,
             "--out", standalone_path, "--symeval-crosscheck"])
        standalone = json.loads(standalone_path.read_text())
        check(len(standalone) == 1 and standalone[0]["instance"] is None
              and standalone[0]["status"] == "full"
              and standalone[0]["obligation"]["status"] == "proved"
              and all(entry["invertible"] for entry in standalone[0]["mapping"]),
              "standalone native decoder symbolic evaluation did not prove its mapping")
        print("  ok   standalone native decoder cone emits a proved null-instance record")

        demo_a = work / "demo-a.json"
        demo_b = work / "demo-b.json"
        run([VEVAL, "symeval", "--out", demo_a])
        run([VEVAL, "symeval", "--out", demo_b])
        check(demo_a.read_bytes() == demo_b.read_bytes(),
              "standalone public-demo records are not byte-stable")
        demo = json.loads(demo_a.read_text())
        check(len(demo) == 2 and all(
            record["status"] == "full"
            and record["obligation"]["status"] == "proved"
            for record in demo
        ), "public demo is not 2/2 full and 2/2 proved")
        check({tuple(record["mapping"][0]["src_bits"]) for record in demo}
              == {(3, 0), (7, 4)},
              "public demo did not retain precise source bit mappings")
        print("  ok   standalone public demo: 2/2 full and 2/2 proved")

        plain_log = work / "plain-log"
        no_symeval_log = work / "no-symeval-log"
        plain = run([VEVAL, "transport", "--placement", "split", UNIT, "--top", "symeval_unit",
                     "--json", "--log", plain_log])
        no_symeval = run([VEVAL, "transport", "--placement", "split", UNIT, "--top", "symeval_unit",
                          "--json", "--no-symeval", "--log", no_symeval_log])
        check(plain.stdout == no_symeval.stdout,
              "default transport differs from --no-symeval")
        for name in ("transport.json", "discharge.json"):
            check((plain_log / name).read_bytes() ==
                  (no_symeval_log / name).read_bytes(),
                  f"default transport differs from --no-symeval in {name}")
        print("  ok   default transport is byte-stable with --no-symeval")

        unattempted_result = work / "Result" / "unattempted"
        run([VEVAL, "transport", "--placement", "split", UNIT, "--top", "symeval_unit",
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

        result = work / "Result" / "symeval-unit"
        log = work / "log"
        fused = run([VEVAL, "transport", "--placement", "split", UNIT, "--top", "symeval_unit",
                     "--out", result, "--result-layout", "--log", log, "--symeval",
                     "--symeval-cone-cap", "1", "--symeval-crosscheck", "--prove",
                     "--prove-timeout", "20", "--scout-bound", "0"])
        check("top reasons:" in fused.stderr
              and "symeval: sequential cone" in fused.stderr
              and "symeval: cone over cap" in fused.stderr,
              "symeval summary omitted its top failed reasons")
        symeval = json.loads((log / "symeval.json").read_text())
        symevaluated = startswith_records(symeval, "symeval_unit.p_symeval")
        check(any(record["status"] == "full" and
                  record["obligation"]["status"] == "proved"
                  for record in symevaluated),
              "decoder symbolic evaluation was not formally proved")
        sequential = startswith_records(symeval, "symeval_unit.p_sequential")
        check(any(record["reason"] == "symeval: sequential cone"
                  for record in sequential),
              "sequential cone was not kept blocked")
        cap = startswith_records(symeval, "symeval_unit.p_cap")
        check(any(record["reason"] == "symeval: cone over cap" for record in cap),
              "over-cap cone was not kept blocked")

        transport = json.loads((log / "transport.json").read_text())["transports"]
        blocked = [
            row for row in transport
            if row["property"] == "symeval_unit.p_symeval"
            and row["instance"] == "symeval_unit.u_consumer"
        ]
        check(blocked and blocked[0]["result"] == "blocked",
              "the original binding route was not recorded as blocked")
        symevaled = [
            row for row in transport
            if row["property"].startswith("symeval__p_symeval__")
            and row["instance"] == "symeval_unit.u_consumer"
            and row.get("edges")
        ]
        check(symevaled and any(
            edge.get("kind") == "symeval" for edge in symevaled[-1]["edges"]
        ), "symeval edge is absent from transport.json")
        check(all(row["property"] != "symeval_unit.p_symeval" for row in symevaled),
              "symeval labels escaped their reserved namespace")

        verdicts = json.loads((log / "verdicts.json").read_text())["verdicts"]
        consumer = [
            row for row in verdicts
            if row["property"].startswith("symeval__p_symeval")
            and row["instance"] == "symeval_unit.u_consumer"
            and row["status"] == "proved"
        ]
        check(consumer, "symeval consumer landing was not proved")
        check(all(row.get("evidence_origin") == "symeval_unit.p_symeval"
                  for row in consumer),
              "proved symeval landing lost its evidence origin")
        rendered = list((result / "by-verdict" / "proved").glob("*p_symeval*.sv"))
        check(rendered, "no proved by-verdict file for the symeval property")
        rendered_text = "\n".join(path.read_text() for path in rendered)
        check("// route:" in rendered_text and "cvc5 proved " in rendered_text
              and " s)" in rendered_text and "// symeval:        yes" in rendered_text,
              "by-verdict symeval provenance is missing")
        explain = run([VEVAL, "explain", "symeval_unit.p_symeval", "--log", log])
        check(all(token in explain.stdout for token in (
            "symeval(low:", "role:", "premises:", "verdict:", "trace:"
        )), "veval explain did not print the complete symeval chain")
        print("  ok   fused decoder/consumer symbolic evaluation with provenance")

        false_constraints = work / "false.constraints"
        false_constraints.write_text("raw -> false\n")
        false_output = work / "false.json"
        run([VEVAL, "symeval", "--top", "symeval_decode", UNIT,
             "--constraints", false_constraints, "--out", false_output])
        false_record = json.loads(false_output.read_text())[0]
        check(false_record["status"] == "failed" and
              false_record["obligation"]["status"] == "refuted",
              "refuted false target was accepted")
        print("  ok   refuted injected target stays blocked")

        no_cvc_log = work / "no-cvc-log"
        no_cvc_env = dict(os.environ)
        no_cvc_bin = work / "no-cvc-bin"
        no_cvc_bin.mkdir()
        spot = shutil.which("ltl2tgba")
        check(spot is not None, "ltl2tgba must be available for the cvc5 absence case")
        (no_cvc_bin / "ltl2tgba").symlink_to(Path(spot).resolve())
        # Keep the regular utility paths on systems that do not install cvc5
        # there. Spot remains reachable even when installed by Homebrew.
        utility_paths = [path for path in ("/usr/bin", "/bin")
                         if shutil.which("cvc5", path=path) is None]
        no_cvc_env["PATH"] = os.pathsep.join([str(no_cvc_bin), *utility_paths])
        run([VEVAL, "transport", "--placement", "split", UNIT, "--top", "symeval_unit", "--json",
             "--log", no_cvc_log, "--symeval", "--symeval-cone-cap", "1"],
            env=no_cvc_env)
        no_cvc_records = json.loads((no_cvc_log / "symeval.json").read_text())
        check(any(record["obligation"]["status"] == "unchecked"
                  and record["reason"] == "symeval: cvc5 unavailable"
                  for record in no_cvc_records),
              "cvc5 absence did not fail closed")
        no_cvc_transport = json.loads(
            (no_cvc_log / "transport.json").read_text())["transports"]
        check(not any(row["property"].startswith("symeval__")
                      for row in no_cvc_transport),
              "cvc5-unchecked symeval created an edge")
        print("  ok   cvc5 absence leaves every symeval edge refused")

        manifest = json.loads((result / "manifest.json").read_text())
        check(manifest["schema"] == "consflow-result/1",
              "manifest schema is missing")
        for key in ("binary_revision", "timestamp", "inputs", "budgets",
                    "flags", "counts"):
            check(key in manifest, f"manifest missing {key}")
        legacy = result.parent / "symeval-unitSpec"
        check(legacy.is_symlink() and legacy.resolve() == (result / "products").resolve(),
              "legacy product compatibility symlink is wrong")
        print("  ok   unified result manifest and compatibility symlink")

    check(frozen_snapshot() == before,
          "native symeval test modified a frozen benchmark ledger")
    print("symeval check: PASS")


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
