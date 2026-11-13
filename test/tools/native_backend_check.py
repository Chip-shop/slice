#!/usr/bin/env python3
"""Small end-to-end checks of the native observation/SVA/recurrence boundary.

Design provenance: test/tools/sby_unit_design.v (Tiny TPU accumulator) and
test/corpora/array-observation (PLENA address_mapper). Modified properties and
stimulus assumptions here are explicit known-answer test controls, not paper
measurements. No benchmark run or frozen product is changed.
"""
import copy
import json
import os
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import sby_engine as sby

OUT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else ROOT / "build/test-output/native-backend"
OUT.mkdir(parents=True, exist_ok=True)
OSS = Path(os.environ.get("OSS_CAD_BIN", str(Path.home() / ".local/oss-cad-suite/bin")))
cases = []

# The frontend drops event controls, so the public wrapper boundary must
# reject a different edge, a different domain, and a nested event.
for event in ("@(negedge clk) a |-> ##1 b", "@(posedge other) a |-> ##1 b",
              "@(posedge clk) a |-> @(posedge other) b"):
    sample = dict(ports={"clk": 1, "a": 1, "b": 1, "other": 1}, signed_ports=set(),
                  prelude="module test(input clk, a, b, other);", premises=[],
                  blocks=[dict(label="p", kind="assert", body=event)])
    wrapper = sby.build_wrapper(sample, ["p"], native_dir=OUT / "clock-guard")
    assert not wrapper["asserts"] and "sampling event" in wrapper["dropped_asserts"][0]["reason"]


def run(name, product, label, design, expected, mode="prove"):
    directory = OUT / name
    directory.mkdir(exist_ok=True)
    product_path = directory / "product.sv"
    product_path.write_text(product)
    request = dict(product=str(product_path), label=label, work_dir=str(directory / "cell"),
                   design_files=[str(p) for p in design], include_paths=[], defines=[],
                   systemverilog=True, wall_limit_s=20, address_space_bytes=0 if sys.platform == "darwin" else 2 * 1024**3,
                   oss_cad_bin=str(OSS), stages=[[mode, mode, 10]])
    # Native cell requests use the actual design module for observation routing;
    # the wrapper module is a different object. Jobs normally supply this field.
    request['module'] = re.search(r'^// module:\s*(\S+)', product, re.M)[1]
    request_path = directory / "request.json"
    request_path.write_text(json.dumps(request))
    build = Path(os.environ.get('CONSFLOW_BUILD_DIR', str(ROOT / 'build')))
    proc = subprocess.run([str(build / 'consflow_sby'), "cell",
                           "--request", str(request_path)], capture_output=True, text=True, timeout=40)
    (directory / "stdout").write_text(proc.stdout + proc.stderr)
    assert proc.returncode == 0, (name, proc.stderr)
    result = json.loads((directory / "cell/cell.json").read_text())
    assert result["sby_verdict"] == expected, (name, result["sby_verdict"], result.get("sby_detail"))
    cases.append(dict(name=name, verdict=expected, record=str(directory / "cell/cell.json")))
    print(name, expected, flush=True)
    return result


# The same one-bit accumulator used by the existing SBY integration corpus.
ports = ["clk", "rst", "clear_accumulator", "system_top_valid", "system_left_valid", "elem", "acc_out"]
prelude = ("// module: sby_acc_pe\n// instance: unit.u_pe\nmodule native_test(\n" +
           ",\n".join(("output" if n == "acc_out" else "input") + " " + n for n in ports) +
           ");\n  sby_acc_pe u_dut(" + ",".join("." + n + "(" + n + ")" for n in ports) + ");\n")
live = "disable iff(rst) (system_top_valid && system_left_valid |-> s_eventually acc_out)"
def product(body, assume):
    return (prelude + "  p: assert property (@(posedge clk) " + body + ");\n" +
            "  env: assume property (@(posedge clk) " + assume + ");\nendmodule\n")

design = [ROOT / "test/tools/sby_unit_design.v"]
run("delay-good", product("clear_accumulator |=> ##1 !acc_out", "!rst && clear_accumulator"), "p", design, "proved-by-induction")
run("delay-bad", product("clear_accumulator |=> ##1 acc_out", "!rst && clear_accumulator"), "p", design, "refuted")
run("live-good", product(live, "!clear_accumulator && elem && system_top_valid && system_left_valid"), "p", design, "proved-by-induction")
bad = run("live-bad", product(live, "!rst && !elem"), "p", design, "refuted")
assert bad["premise_audit"]["outcome"] == "all-premises-hold"
stage = bad["stages"][-1]
partial = sby.audit_premises(stage, [{"index": 0, "label": "env"},
                                   {"index": 1, "label": "missing-witness-control"}])
assert partial["outcome"] == "witnesses-absent-from-trace"
assert sby.map_verdict([stage], partial, 20)[0] == "refuted-unaudited"
assert sby.map_verdict([stage], {"checked": False, "outcome": None}, 20)[0] == "refuted-unaudited"
assert stage["liveness_trace"]["loop_end"] > stage["liveness_trace"]["loop_start"]
assert stage["liveness_reduction"]["state_bits"] >= 3  # accumulator, pending, initial phase
assert "veval_live_phase" in stage["liveness_reduction"]["generated"]
run("live-bounded", product(live, "!clear_accumulator && elem && system_top_valid && system_left_valid"), "p", design, "unknown-after-escalation", mode="bmc")
# A monitor which has a satisfying response always prevents a bad recurrence,
# even when the launch repeats forever. BMC success remains unknown above.

# A valid finite prefix alone is insufficient. Tamper only the saved loop
# witness, and remove the reduction audit; neither may publish a refutation.
missing = copy.deepcopy(stage)
missing.pop("liveness_trace")
assert sby.map_verdict([missing], bad["premise_audit"], 20)[0] == "refuted-unaudited"
trace = Path(stage["liveness_trace"]["trace"])
vcd = trace.read_text()
loop_id = next(line.split()[3] for line in vcd.splitlines()
               if line.startswith("$var") and line.split()[4] == "veval_live_loop")
broken = OUT / "no-loop.vcd"
broken.write_text(vcd.replace("b1 " + loop_id + "\n", "b0 " + loop_id + "\n"))
proc = subprocess.run([str(ROOT / "build/consflow_live_trace"), str(broken), "native_test",
                       stage["liveness_reduction"]["audit_ref"]["path"]], capture_output=True, text=True, timeout=5)
assert proc.returncode != 0 and "no recurrence" in proc.stderr, proc.stderr

corpus = ROOT / "test/corpora/array-observation"
generated = OUT / "array-products"
proc = subprocess.run([str(ROOT / "build/veval"), "transport", str(corpus / "array-spec.sv"),
                       str(corpus / "array-design.sv"), "--top", "array_spec", "--config",
                       str(corpus / "unit.toml"), "--out", str(generated), "--log", str(OUT / "array-log")],
                      capture_output=True, text=True, timeout=20)
assert proc.returncode == 0, proc.stderr
(OUT / "array-transport.stdout").write_text(proc.stdout + proc.stderr)
for module in ("array_desc", "array_asc", "array_desc_offset", "array_asc_offset"):
    parsed = sby.parse_product(generated / (module + "_spec.sv"))
    index = 8 if module.endswith("offset") else 0
    term = "u_dut.hbm_addr[%d][127:64]" % index
    for value, expect in ((0, "proved-by-induction"), (1, "refuted")):
        text = parsed["prelude"] + "\n  p: assert property (@(posedge clk) rst |=> (" + term + " == %d));\nendmodule\n" % value
        result = run(module + "-" + str(value), text, "p", [corpus / "array-design.sv"], expect)
        # Since 2026-10-14 (9104858) observations are routed natively in Yosys and
        # the binding lives in cell.json under `observations.mapping'.
        binding = result["observations"]
        assert binding["schema"] == "consflow-observation-binding/1", binding.get("schema")
        assert len(binding["mapping"]) == 1, binding["mapping"]
        assert binding["mapping"][0]["array"]["declared_index"] == index, binding["mapping"][0]

# Nested integration uses the same sourced leaf, adding only a test envelope.
parsed = sby.parse_product(generated / "array_desc_spec.sv")
parent = OUT / "array_parent.sv"
parent.write_text("module array_parent(input clk,rst,we,input [2:0] write_operand,read_operand,\n"
                  "input [127:0] data,output [127:0] out);\n"
                  "array_desc leaf(.*);\nendmodule\n")
text = parsed["prelude"].replace("array_desc", "array_parent").replace("array_spec.d", "array_parent_spec.d")
# This is a deliberate adapter input: attach exact nested metadata to the
# original leaf records, with no change to the leaf RTL or element semantics.
lines = []
for line in text.splitlines():
    if line.startswith("// observation:"):
        obs = json.loads(line.split(":", 1)[1])
        for key in ("base_relative", "relative"):
            obs[key] = "leaf." + obs[key]
        obs["reference"] = "u_dut." + obs["relative"]
        obs["symbol"] = "Verilog::$root." + obs["instance"] + "." + obs["base_relative"]
        line = "// observation: " + json.dumps(obs)
    lines.append(line)
text = "\n".join(lines) + "\n  p: assert property (@(posedge clk) rst |=> (u_dut.leaf.hbm_addr[0][127:64] == 0));\nendmodule\n"
run("array-nested", text, "p", [corpus / "array-design.sv", parent], "proved-by-induction")

# A read-only initialized decoder must stay constant in the inductive step.
# Mapping it must neither make unspecified bits zero nor detach multiple reads
# of the same unspecified word. Writable RAM behavior remains unchanged.
rom_design = [ROOT / 'test/corpora/rom-model/rom_model.sv']
rom_header = '''// module: rom_model
// instance: rom_test.u_dut
module rom_test(
input clk,
input [2:0] addr,
input [2:0] other_addr,
input write_en,
input [7:0] data,
output [15:0] decoded,
output [7:0] unknown_a,
output [7:0] unknown_b,
output [7:0] writable_out
);
rom_model u_dut(.*);
'''
for name, body, expected in [
    ('rom-constant', "addr == 3'd2 |-> decoded == 16'h0456", 'proved-by-induction'),
    ('rom-wrong-constant', "addr == 3'd2 |-> decoded == 16'h0457", 'refuted'),
    ('rom-unspecified-shared', 'addr == other_addr |-> unknown_a == unknown_b', 'proved-by-induction'),
    ('rom-unspecified-not-zero', "unknown_a == 8'h00", 'refuted'),
    ('rom-writable', 'write_en ##1 $stable(addr) |-> writable_out == $past(data)', 'proved-by-induction'),
]:
    result = run(name, rom_header + '  p: assert property (@(posedge clk) ' + body + ');\nendmodule\n',
                 'p', rom_design, expected)
    assert result['readonly_memory_policy'] == 'map ROMs; keep shared unspecified bits; leave writable memories unchanged'

# The real PLENA zero-extension shape. Wrong-width control must expose the
# overflow; the correctly sized property must survive native monitor printing.
address_header = '''// module: plena_address
// instance: unit.u_address
module native_address(
input clk,
input [31:0] operand_a,
input [21:0] imm,
input [3:0] operation,
output [31:0] computed_address
);
  plena_address u_dut(.*);
'''
for name, padding, expected in [
    ('sized-address', "10'h000", 'proved-by-induction'),
    ('wrong-width-address', "32'd0", 'refuted'),
]:
    run(name, address_header + "p: assert property (@(posedge clk) operation == 4'ha |-> "
        "computed_address == operand_a + {" + padding + ", imm});\nendmodule\n",
        'p', [ROOT / 'test/corpora/typed-constants/plena-address.v'], expected)

(OUT / "summary.json").write_text(json.dumps(cases, indent=2) + "\n")
print("native backend: %d real solver cells and negative audit controls passed" % len(cases))
