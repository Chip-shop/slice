#!/usr/bin/env python3
"""Public entry rejects unsupported packages and requires an existing top module.

Uses the sourced sby_unit and PLENA TileLink package fixtures unchanged;
only the SBY configuration varies. No solver is run.
"""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

veval, root, work = (Path(p).resolve() for p in sys.argv[1:])
work.mkdir(parents=True, exist_ok=True)
work = Path(tempfile.mkdtemp(prefix="source-input-", dir=work))
env = dict(os.environ, PATH=f"{Path.home()}/.local/bin:{Path.home()}/.local/oss-cad-suite/bin:" + os.environ["PATH"])
modules = {"spec.sv": root / "test/tools/sby_unit.sv",
           "design.v": root / "test/tools/sby_unit_design.v"}
package = {"pkg.sv": root / "test/tools/package_ref_pkg.sv"}
package_error = "SystemVerilog packages are not supported by veval lower/check: tl_ref_pkg"
cases = [
    ("package-only", package, "prep -top tl_ref_pkg", package_error),
    ("package-with-module", {**modules, **package}, "prep -top sby_unit", package_error),
    ("missing-top", modules, "", "a top module is required"),
    ("empty-top", modules, 'prep -top ""', "a top module is required"),
    ("auto-top", modules, "prep -auto-top", "a top module is required"),
    ("unknown-top", modules, "prep -top absent", "top module 'absent' was not found"),
    ("valid-module", modules, "prep -top sby_unit", None),
]
for name, files, prep, error in cases:
    case = work / name
    case.mkdir()
    task = case / "test.sby"
    task.write_text("[options]\nmode prove\ndepth 5\n[engines]\nsmtbmc boolector\n"
                    "[script]\nread_verilog -formal -sv " + " ".join(files) + "\n" + prep + "\n"
                    "[files]\n" + "".join(f"{name} {path}\n" for name, path in files.items()))
    commands = ["lower", "check"] if name == "package-only" else ["lower"]
    for command in commands:
        options = ["-j16"] if name == "valid-module" else []
        result = subprocess.run([str(veval), command, str(task), "--out", str(case / command), *options],
                                env=env, cwd=case, capture_output=True, text=True, timeout=60)
        (case / f"{command}.stdout").write_text(result.stdout)
        (case / f"{command}.stderr").write_text(result.stderr)
        if error:
            assert result.returncode != 0, (name, command, result.stdout)
            assert error in result.stderr, (name, command, result.stderr)
            assert not list(case.rglob("lowering.sqlite")), name
            assert not list(case.rglob("result.json")), name
            stages = {json.loads(p.read_text())["stage"] for p in case.rglob("command.json")}
            assert not stages.intersection({"transport", "jobs", "attempt"}), (name, stages)
        else:
            assert result.returncode == 0, result.stdout + result.stderr
            assert (case / command / "lowering.sqlite").is_file()
            manifest = json.loads((case / command / "manifest.json").read_text())
            assert manifest["generation_threads"] == 16
            transport = next(row for row in manifest["stages"] if row["stage"] == "transport")
            args = transport["argv"]
            assert args[args.index("-j") + 1] == "16", args
        print(f"PASS {command}: {name}")
case = work / "valid-module"
for options in (["-j", "2"], ["--generation-threads", "4"]):
    result = subprocess.run([str(veval), "lower", str(case / "test.sby"),
                             "--out", str(case / "lower"), *options],
                            env=env, cwd=case, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0 and "reuse" in result.stdout, result.stdout + result.stderr
    assert json.loads((case / "lower/manifest.json").read_text()) == manifest
for options in (["-j"], ["-j0"], ["-j-1"], ["-j2.5"], ["-j3x"], ["-j9999999999999999999999"]):
    result = subprocess.run([str(veval), "lower", str(case / "test.sby"),
                             "--out", str(case / "invalid"), *options],
                            env=env, cwd=case, capture_output=True, text=True, timeout=10)
    assert result.returncode != 0 and "-j" in result.stderr, result.stdout + result.stderr
    assert not (case / "invalid").exists()
print("PASS lower: worker options reach transport; reuse and invalid counts checked")
print(f"Evidence: {work}")
