#!/usr/bin/env python3
"""Lower an SVA property and check a correct and incorrect design with Yosys/Z3."""
import pathlib
import shutil
import subprocess
import sys
import tempfile

veval, monitor, root = sys.argv[1:]
for dependency in ("yosys", "yosys-smtbmc", "z3", "ltl2tgba"):
    if not shutil.which(dependency):
        print("missing dependency: " + dependency)
        sys.exit(77)
sys.path.insert(0, str(pathlib.Path(root) / "scripts"))
from sby_engine import parse_product


def run(argv, expected=0):
    result = subprocess.run(argv, text=True, capture_output=True, timeout=60)
    if result.returncode != expected:
        raise RuntimeError("command returned %s, expected %s: %s\n%s\n%s" %
                           (result.returncode, expected, argv, result.stdout, result.stderr))
    return result.stdout + result.stderr


with tempfile.TemporaryDirectory(prefix="veval-yosys-") as tmp:
    tmp = pathlib.Path(tmp)
    good = tmp / "good.v"
    bad = tmp / "bad.v"
    core = "module sample_core(input clk, input a, output reg y);\n  always @(posedge clk) y <= %s;\nendmodule\n"
    good.write_text(core % "a")
    bad.write_text(core % "!a")
    spec = tmp / "spec.sv"
    spec.write_text("module sample_spec(input logic clk, input logic a, output logic y);\n"
                    " sample_core u_dut(.clk(clk), .a(a), .y(y));\n"
                    " p_capture: assert property (@(posedge clk) a |=> y);\nendmodule\n")
    products = tmp / "products"
    run([veval, "transport", str(spec), str(good), "--top", "sample_spec", "--placement", "split",
         "--out", str(products), "--log", str(tmp / "log")])
    product = parse_product(products / "sample_core_spec.sv")
    blocks = [b for b in product["blocks"] if b["kind"] == "assert" and b["label"] == "p_capture"]
    if len(blocks) != 1:
        raise RuntimeError("expected one transported assertion")
    prop = tmp / "property.sv"
    prop.write_text("module mon_input(input logic clk, input logic a, input logic y);\n"
                    " p_capture: assert property (" + blocks[0]["body"] + ");\nendmodule\n")
    directory = tmp / "monitor"
    directory.mkdir()
    run([monitor, str(prop), "--top", "mon_input", "--clock", "clk",
         "--prefix", "veval_sva_0", "--out", str(directory)])
    meta = dict(line.split("\t", 1) for line in (directory / "monitor.tsv").read_text().splitlines()
                if "\t" in line)
    expression = meta["expr"]
    if meta.get("mode") != "safety":
        raise RuntimeError("expected a safety monitor")
    wrapper = tmp / "check.v"
    wrapper.write_text("module check(input clk, input a);\n  wire y;\n"
                       "  sample_core dut(.clk(clk), .a(a), .y(y));\n" +
                       (directory / "monitor.v").read_text() +
                       "  always @(posedge clk) assert(" + expression + ");\nendmodule\n")
    for name, design in (("good", good), ("bad", bad)):
        smt = tmp / (name + ".smt2")
        script = (f'read_verilog -formal "{design}" "{wrapper}"; prep -top check -flatten; '
                  f'async2sync; dffunmap; chformal -lower; write_smt2 -wires "{smt}"')
        run(["yosys", "-Q", "-T", "-p", script])
        proof = run(["yosys-smtbmc", "-s", "z3", "-t", "8", str(smt)],
                    expected=0 if name == "good" else 1)
        if ("Status: PASSED" if name == "good" else "Status: FAILED") not in proof:
            raise RuntimeError("missing expected bounded-check result: " + proof)
        if name == "good":
            induction = run(["yosys-smtbmc", "-s", "z3", "-t", "8", "-i", str(smt)])
            if "Temporal induction successful" not in induction:
                raise RuntimeError("missing induction proof: " + induction)
print("Veval transport + monitor + Yosys/Z3: proof and negative control passed")
