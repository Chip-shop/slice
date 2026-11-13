#!/usr/bin/env python3
"""Exercise the macOS frontend, transport, and memory-limited proof boundary."""
import hashlib
import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

veval, root = sys.argv[1:]
if not shutil.which("ltl2tgba"):
    print("Spot ltl2tgba is required for this test")
    sys.exit(77)
source = str(pathlib.Path(root) / "test/tools/computed_unit.sv")

def run(*args):
    return subprocess.run([veval, *args], text=True, capture_output=True)

sigma = run("sigma", "--top", "computed_unit", source)
assert sigma.returncode == 0, sigma.stderr
assert "computed_unit.u_whole.p  <-  computed_unit.a" in sigma.stdout
with tempfile.TemporaryDirectory(prefix="veval-macos-") as tmp:
    out, log = pathlib.Path(tmp) / "products", pathlib.Path(tmp) / "log"
    transported = run("transport", source, "--top", "computed_unit", "--placement", "split",
                      "--out", str(out), "--log", str(log))
    assert transported.returncode == 0, transported.stderr
    assert "1 full, 0 partial, 1 blocked; 1 of 1 round-trip" in transported.stdout
    assert list(out.glob("*_spec.sv")), "missing transported specification"
    assert (log / "consflow.sqlite").is_file(), "missing lowering database"
    identities = json.loads((log / "effective_config.json").read_text())["frontend"]["input_identities"]
    digest = hashlib.sha256(pathlib.Path(source).read_bytes()).hexdigest()
    assert any(row["sha256"] == digest for row in identities), identities
    blocked = run("transport", source, "--top", "computed_unit", "--prove",
                  "--out", str(pathlib.Path(tmp) / "must-not-exist"))
    assert blocked.returncode != 0 and "memory-limited proofs are not yet supported on macOS" in blocked.stderr
    assert not (pathlib.Path(tmp) / "must-not-exist").exists()
    corpus = str(pathlib.Path(root) / "test/tools/prove_verdicts_unit.sv")
    proven = run("transport", corpus, "--top", "prove_verdicts_unit", "--placement", "split",
                 "--prove", "--prove-memory", "0", "--out", str(pathlib.Path(tmp) / "proofs"),
                 "--log", str(pathlib.Path(tmp) / "proof-log"))
    assert proven.returncode == 0, proven.stderr
    proof_output = proven.stdout + proven.stderr
    assert "p_clear_zeroes -> prove_verdicts_unit.u_dut.u_pe : acc_pe  proved" in proof_output
    assert "p_stream_sets -> prove_verdicts_unit.u_dut.u_pe : acc_pe  refuted" in proof_output
    assert list((pathlib.Path(tmp) / "proof-log" / "cex").glob("*.txt"))
print("macOS native frontend, transport, proof, and memory-limit checks passed")
