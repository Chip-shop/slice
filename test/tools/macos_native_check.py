#!/usr/bin/env python3
"""Exercise the macOS frontend, lowering, and retired solver command boundary."""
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
    assert blocked.returncode != 0 and "removed" in blocked.stderr
    assert not (pathlib.Path(tmp) / "must-not-exist").exists()
print("macOS native frontend, lowering, and retired-command checks passed")
