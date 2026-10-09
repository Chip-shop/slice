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
assert len(lines) == 37, len(lines)
for line in lines:
    record = json.loads(line)
    expected = bytes.fromhex(record["input_hex"]).decode("utf-8")
    assert record["text"] == expected
    assert record["quoted"] == expected
    # No literal JSON-forbidden C0 byte may leak out of the C++ writer.
    assert all(byte >= 32 for byte in line)
    # Non-ASCII UTF-8 must retain the exact source bytes.
    if any(byte >= 128 for byte in expected.encode()):
        assert expected.encode() in line
print(json.dumps({"scope": "pure C++ string encoder plus independent Python JSON reader",
                  "cases": len(lines), "roundtrip_checks": len(lines) * 2,
                  "control_characters_exhaustive": 32,
                  "ordinary_ascii_byte_checks_in_cpp": 96,
                  "utf8_bytes_preserved": True, "native_solver_or_veval": False}))
