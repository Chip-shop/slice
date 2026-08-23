#!/usr/bin/env python3
"""Check the native result writer against the retained Python oracle.

The test reads the frozen ledgers and products but writes only below build/.
It deliberately imports the oracle's rendering functions instead of running
the oracle's command, whose normal command mode would create by-verdict
directories inside the frozen product roots.
"""

import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import types


ROOT = Path(__file__).resolve().parents[2]
WRITER = ROOT / "build" / "test_result_writer"
BENCHES = ("coral-npu", "tiny-tpu", "PLENA_full")
EXPECTED_COUNTS = {
    "coral-npu": {
        "proved": 654,
        "refuted": 56,
        "bounded-clean": 35,
        "unknown": 432,
        "assume-only": 97,
    },
    "tiny-tpu": {"proved": 15, "unknown": 28, "assume-only": 36},
    "PLENA_full": {
        "proved": 17,
        "refuted": 116,
        "bounded-clean": 1,
        "unknown": 265,
        "assume-only": 207,
        "unsupported": 2,
    },
}
REFERENCE_ORACLE = "3d6d5ce:scripts/by_verdict_view.py"


def load_oracle():
    source = subprocess.run(
        ["git", "show", REFERENCE_ORACLE], cwd=ROOT, check=True,
        capture_output=True, text=True,
    )
    module = types.ModuleType("by_verdict_oracle")
    module.__file__ = str(ROOT / "scripts" / "by_verdict_view.py")
    exec(compile(source.stdout, module.__file__, "exec"), module.__dict__)
    return module


def digest_files(paths):
    result = {}
    for item in sorted(paths):
        result[item.as_posix()] = (
            item.stat().st_mtime_ns,
            hashlib.sha256(item.read_bytes()).hexdigest(),
        )
    return result


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def expected_view(oracle, bench, output):
    entries = json.loads((ROOT / "log" / bench / "verdicts.json").read_text())[
        "verdicts"
    ]
    products = ROOT / "Result" / f"{bench}Spec"
    inst_module, blocks = oracle.index_products(products)
    counts = {}
    rows = []
    expected = {}
    for entry in entries:
        status = entry["status"]
        if status not in oracle.VERDICT_BUCKETS:
            continue
        counts[status] = counts.get(status, 0) + 1
        prop = entry["property"]
        instance = entry["instance"]
        product_path, module = inst_module.get(instance, (None, ""))
        block = blocks.get((instance, prop))
        if block is None:
            block_path, block_text = None, None
        else:
            block_path, block_text = block
        name = f"{oracle.sanitize(prop)}__{oracle.sanitize(instance)}.sv"
        path = output / "by-verdict" / status / name
        expected[path] = oracle.build_entry_file(
            entry, module, block_path, block_text
        )
        extra = ""
        if status == "refuted":
            extra = entry.get("trace", "")
        elif status == "unknown":
            in_process, escalation = oracle.split_unknown_cause(entry["detail"])
            extra = f"in-process: {in_process} | escalation: {escalation}"
        rows.append(
            (
                status,
                prop,
                instance,
                path.relative_to(ROOT),
                extra,
            )
        )
    expected[output / "by-verdict" / "INDEX.md"] = oracle.build_index(
        bench, counts, rows
    )
    return expected


def materialize_reference(oracle, expected, output, reference):
    shutil.rmtree(reference, ignore_errors=True)
    actual_view = output / "by-verdict"
    for verdict in oracle.VERDICT_BUCKETS:
        (reference / "by-verdict" / verdict).mkdir(parents=True, exist_ok=True)
    for actual, text in expected.items():
        target = reference / "by-verdict" / actual.relative_to(actual_view)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)


def main():
    check(WRITER.exists(), f"missing {WRITER}; run make build first")
    oracle = load_oracle()
    passed = 0
    for bench in BENCHES:
        product = ROOT / "Result" / f"{bench}Spec"
        ledger = ROOT / "log" / bench
        check(product.is_dir(), f"missing frozen products for {bench}")
        check(ledger.is_dir(), f"missing frozen ledger for {bench}")
        # The native writer consumes every product and verdicts.json. Watch
        # those byte-for-byte, while recording mtimes for the other top-level
        # ledger JSON files without walking multi-gigabyte evidence trees.
        watched = [item for item in product.rglob("*") if item.is_file()]
        watched.append(ledger / "verdicts.json")
        before = digest_files(watched)
        ledger_mtimes = {
            item.as_posix(): item.stat().st_mtime_ns
            for item in ledger.glob("*.json")
        }
        output = ROOT / "build" / "native-result-check" / bench
        subprocess.run([str(WRITER), bench, str(output)], check=True)
        entries = json.loads((ledger / "verdicts.json").read_text())["verdicts"]
        ledger_counts = {}
        for entry in entries:
            status = entry["status"]
            ledger_counts[status] = ledger_counts.get(status, 0) + 1
        check(ledger_counts == EXPECTED_COUNTS[bench],
              f"{bench}: frozen tally changed: {ledger_counts}")
        expected = expected_view(oracle, bench, output)
        actual_files = {
            item
            for item in (output / "by-verdict").rglob("*")
            if item.is_file()
        }
        check(actual_files == set(expected), f"{bench}: file set differs")
        for status in oracle.VERDICT_BUCKETS:
            actual_count = len(list((output / "by-verdict" / status).glob("*.sv")))
            check(actual_count == ledger_counts.get(status, 0),
                  f"{bench}: {status} directory does not match verdict ledger")
        for path, text in expected.items():
            check(path.read_text() == text, f"{bench}: oracle mismatch in {path.name}")
        reference = output.parent / "reference" / bench
        materialize_reference(oracle, expected, output, reference)
        subprocess.run(
            ["diff", "-r", str(reference / "by-verdict"),
             str(output / "by-verdict")],
            check=True,
        )
        after = digest_files(watched)
        check(before == after, f"{bench}: frozen input changed")
        check(ledger_mtimes == {
            item.as_posix(): item.stat().st_mtime_ns
            for item in ledger.glob("*.json")
        }, f"{bench}: frozen ledger changed")
        passed += 1
        print(f"  ok   {bench}: native view byte-identical to oracle")
    print(f"native result writer: {passed}/{len(BENCHES)} frozen ledgers")


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, subprocess.CalledProcessError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
