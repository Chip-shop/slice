#!/usr/bin/env python3
"""Parity evidence before oracle retirement, then native snapshot coverage."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
VEVAL = Path(os.environ.get("VEVAL", ROOT / "build" / "veval"))
ORACLE = ROOT / "lower" / "bin" / "consflow-lower"
ORACLE_MAIN = ROOT / "lower" / "main.py"
SELF_AUTHORED = ROOT / "test" / "corpora" / "symeval" / "self_authored.sv"
SNAPSHOT = ROOT / "test" / "corpora" / "symeval" / "parity_snapshot.json"


def run(args, cwd=ROOT):
    return subprocess.run(
        [str(arg) for arg in args], cwd=cwd, text=True,
        capture_output=True, check=True, timeout=120,
    )


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def no_space(text):
    return re.sub(r"\s+", "", text)


def forward(record):
    return [
        {key: entry[key] for key in ("kind", "src_bits", "tgt_bits")}
        for entry in record["mapping"] if entry["kind"] == "forward"
    ]


def native_records(work):
    demo = work / "native-demo.json"
    run([VEVAL, "symeval", "--out", demo])
    public = json.loads(demo.read_text())
    authored = []
    for index in range(1, 10):
        output = work / f"native-{index}.json"
        run([VEVAL, "symeval", "--top", f"symeval_parity_{index}",
             SELF_AUTHORED, "--out", output])
        authored.append(json.loads(output.read_text())[0])
    return public, authored


def check_record(record, expected, label):
    check(record["status"] == "full" and
          record["obligation"]["status"] == "proved",
          f"{label}: obligation verdict mismatch")
    check(no_space(record["source_text"]) == no_space(expected["source_text"]) and
          no_space(record["target_text"]) == no_space(expected["target_text"]),
          f"{label}: target text mismatch")
    check(expected["mapping"] in forward(record), f"{label}: mapping mismatch")


def check_snapshot(public, authored, snapshot):
    check(len(public) == len(snapshot["public"]) == 2,
          "public demo is not 2/2")
    for index, (record, expected) in enumerate(zip(public, snapshot["public"]), 1):
        check_record(record, expected, f"public demo case {index}")
    expected = snapshot["self_authored"]
    check(len(authored) == expected["count"], "self-authored set is not 9")
    for index, record in enumerate(authored, 1):
        check_record(record, expected, f"self-authored case {index}")


def check_python_public(work, snapshot):
    oracle_work = work / "oracle-demo"
    (oracle_work / "benchmark").mkdir(parents=True)
    shutil.copy(ROOT / "lower" / "Config.yaml", oracle_work / "Config.yaml")
    shutil.copytree(ROOT / "lower" / "benchmark" / "public",
                    oracle_work / "benchmark" / "public")
    subprocess.run(
        [sys.executable, ORACLE_MAIN, "demo", "--smt-check"], cwd=oracle_work,
        text=True, capture_output=True, check=True, timeout=120,
    )
    mapping_text = (oracle_work / "result" / "demo" / "mapping.txt").read_text()
    source_text = (oracle_work / "result" / "demo" / "isa_constraints.txt").read_text()
    target_text = (oracle_work / "result" / "demo" / "simd_constraints.txt").read_text()
    mappings = set(re.findall(
        r"(isa\[\d+:\d+\]) -> (instr_simd\[\d+:\d+\])", mapping_text))
    sources = re.findall(r"^\s*\d+\. \[unknown\] (.+)$",
                         source_text, re.MULTILINE)
    targets = re.findall(r"^\s*\d+\. \[unknown\] (.+)$",
                         target_text, re.MULTILINE)
    check(len(sources) == len(targets) == len(snapshot["public"]) == 2,
          "Python public demo is not 2/2")
    for index, expected in enumerate(snapshot["public"]):
        check(no_space(sources[index]) == no_space(expected["source_text"]) and
              no_space(targets[index]) == no_space(expected["target_text"]),
              f"Python public demo case {index + 1}: target text mismatch")
        source = expected["mapping"]["src_bits"]
        target = expected["mapping"]["tgt_bits"]
        check((f"isa[{source[0]}:{source[1]}]",
               f"instr_simd[{target[0]}:{target[1]}]") in mappings,
              f"Python public demo case {index + 1}: mapping mismatch")


def check_python_authored(work, native):
    request = []
    for index in range(1, 10):
        request.append({
            "id": f"parity:{index}",
            "source_property": f"parity:{index}",
            "module": f"symeval_parity_{index}",
            "instance": None,
            "x": ["raw"], "y": ["decoded"], "width": 1,
            "cone": str(SELF_AUTHORED), "source_text": "raw",
            "target_text": "decoded",
        })
    request_path = work / "oracle-requests.json"
    response_path = work / "oracle-self.json"
    request_path.write_text(json.dumps(request))
    run([ORACLE, "--batch", request_path, "--out", response_path])
    legacy = json.loads(response_path.read_text())
    check(len(legacy) == len(native) == 9, "Python self-authored set is not 9")
    for index, (left, right) in enumerate(zip(legacy, native), 1):
        check(left["status"] == right["status"] == "full" and
              left["obligation"]["status"] ==
              right["obligation"]["status"] == "proved",
              f"self-authored case {index}: obligation verdict mismatch")
        check(forward(left) == forward(right) and
              no_space(left["target_text"]) == no_space(right["target_text"]),
              f"self-authored case {index}: mapping or target mismatch")


def main():
    check(VEVAL.exists(), "missing build/veval")
    snapshot = json.loads(SNAPSHOT.read_text())
    with tempfile.TemporaryDirectory(prefix="veval-symeval-parity-") as temp:
        work = Path(temp)
        public, authored = native_records(work)
        check_snapshot(public, authored, snapshot)
        if ORACLE.exists() and ORACLE_MAIN.exists():
            check_python_public(work, snapshot)
            check_python_authored(work, authored)
            print("symeval parity: PASS (Python oracle 2+9; native snapshot retained)")
        else:
            print("symeval parity: PASS (Python oracle retired; N4 snapshot retained)")


if __name__ == "__main__":
    try:
        main()
    except (AssertionError, subprocess.CalledProcessError,
            subprocess.TimeoutExpired) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        sys.exit(1)
