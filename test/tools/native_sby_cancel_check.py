#!/usr/bin/env python3
"""Cancellation is retryable; an ordinary backend failure remains an error.

Use the existing Tiny TPU unit corpus. The fake SBY only controls process
lifetime: it never supplies a proof, counterexample or solver status.
"""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]
parser = argparse.ArgumentParser()
parser.add_argument("--build", type=Path, required=True)
args = parser.parse_args()
build = args.build.resolve()

with tempfile.TemporaryDirectory(prefix="veval-native-cancel-") as temporary:
    out = Path(temporary)
    tools = out / "bin"
    tools.mkdir()
    backend = tools / "sby"
    backend.write_text("#!/usr/bin/env python3\n"
                       "import os, pathlib, sys, time\n"
                       "pathlib.Path(os.environ['VEVAL_CANCEL_READY']).touch()\n"
                       "if os.environ['VEVAL_CANCEL_MODE'] == 'error': sys.exit(1)\n"
                       "while True: time.sleep(.05)\n")
    backend.chmod(0o700)
    product = out / "product.sv"
    product.write_text("// module: sby_acc_pe\n// instance: unit.u_pe\n"
                       "module cancel_test(\ninput clk,\ninput rst,\ninput clear_accumulator,\n"
                       "input system_top_valid,\ninput system_left_valid,\ninput elem,\noutput acc_out\n);\n"
                       "sby_acc_pe u_dut(.*);\n"
                       "p: assert property (@(posedge clk) clear_accumulator |=> !acc_out);\n"
                       "endmodule\n")
    for mode in ("error", "cancel"):
        ready = out / (mode + ".ready")
        work = out / mode
        request = dict(product=str(product), label="p", module="sby_acc_pe",
                       work_dir=str(work), design_files=[str(ROOT / "test/tools/sby_unit_design.v")],
                       include_paths=[], defines=[], systemverilog=True, wall_limit_s=20,
                       address_space_bytes=0, oss_cad_bin=str(tools),
                       stages=[["prove", "prove", 5]])
        path = out / (mode + ".json")
        path.write_text(json.dumps(request))
        env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build),
                   VEVAL_CANCEL_READY=str(ready), VEVAL_CANCEL_MODE=mode)
        process = subprocess.Popen([str(build / "consflow_sby"), "cell", "--request", str(path)],
                                   env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            end = time.monotonic() + 10
            while not ready.exists():
                assert process.poll() is None, process.communicate()[0]
                assert time.monotonic() < end, "backend did not reach the cancellation checkpoint"
                time.sleep(.01)
            if mode == "cancel":
                process.send_signal(signal.SIGTERM)
            output, _ = process.communicate(timeout=10)
            assert process.returncode == 0, output
            record = json.loads((work / "cell.json").read_text())
            assert all(stage["reaped"]["complete"] for stage in record["stages"]), record
            if mode == "error":
                assert record["sby_verdict"] == "blocked", record
            else:
                assert record["sby_verdict"] == "unknown-after-escalation", record
                assert record["sby_detail"] == "cancelled", record
        finally:
            if process.poll() is None:
                process.send_signal(signal.SIGTERM)
                process.wait(timeout=10)
print("Native SBY: ordinary backend error retained; explicit cancellation is retryable")
