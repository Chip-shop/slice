#!/usr/bin/env python3
"""Decode the pure C++ encoder's test output with an independent JSON parser."""
import argparse
import json
from pathlib import Path
import subprocess

parser = argparse.ArgumentParser()
parser.add_argument("binary")
args = parser.parse_args()
run = subprocess.run([str(Path(args.binary).resolve())], check=True,
                     capture_output=True, timeout=5)
lines = run.stdout.splitlines()


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


require(len(lines) == 37, f"expected 37 encoder cases, got {len(lines)}")
for index, line in enumerate(lines):
    record = json.loads(line)
    expected = bytes.fromhex(record["input_hex"]).decode("utf-8")
    require(record["text"] == expected, f"case {index}: decoded text differs")
    require(record["quoted"] == expected, f"case {index}: decoded quoted text differs")
    # No literal JSON-forbidden C0 byte may leak out of the C++ writer.
    require(all(byte >= 32 for byte in line), f"case {index}: literal C0 byte leaked")
    # Non-ASCII UTF-8 must retain the exact source bytes.
    if any(byte >= 128 for byte in expected.encode()):
        require(expected.encode() in line, f"case {index}: UTF-8 bytes changed")
print(json.dumps({"scope": "pure C++ string encoder plus independent Python JSON reader",
                  "cases": len(lines), "roundtrip_checks": len(lines) * 2,
                  "control_characters_exhaustive": 32,
                  "ordinary_ascii_byte_checks_in_cpp": 96,
                  "utf8_bytes_preserved": True, "native_solver_or_veval": False}))
