"""SBY adapter for the experimental single-property fast-refute loop."""

import getopt
import json
from pathlib import Path
import shlex
import sys

from sby_core import SbyProc


def run(task, engine_idx, engine):
    opts, solvers = getopt.getopt(engine[1:], "", ["seed=", "strategy=", "query-timeout=",
                                                   "projection=", "encoding=", "dumpsmt2"])
    if len(solvers) != 1 or solvers[0] not in ("z3", "cvc5"):
        task.error("fast_refute requires z3 or cvc5")
    if task.opt_multiclock or task.opt_append or task.opt_fst or task.opt_vcd_sim:
        task.error("fast_refute currently supports single-clock BMC without append/FST/simulation")
    driver = Path(__file__).with_name("sby_fast_refute.py")
    output = f"engine_{engine_idx}/result.json"
    command = [sys.executable, "-B", str(driver), "model/design_smt2.smt2",
               "--depth", str(task.opt_depth), "--solver", solvers[0], "--output", output]
    if task.opt_vcd:
        command += ["--vcd", f"engine_{engine_idx}/trace.vcd"]
    for option, value in opts:
        if option == "--dumpsmt2":
            command += ["--dump-smt2", f"engine_{engine_idx}/queries.smt2"]
        else:
            command += [option, value]
    proc = SbyProc(task, f"engine_{engine_idx}", task.model("smt2"),
                   "cd " + shlex.quote(task.workdir) + "; " + shlex.join(command),
                   logfile=open(f"{task.workdir}/engine_{engine_idx}/logfile.txt", "w"))

    def exit_callback(retcode):
        path = Path(task.workdir) / output
        if retcode or not path.exists():
            task.error(f"engine_{engine_idx}: fast_refute did not complete; inspect its log")
        result = json.loads(path.read_text())
        status = {"refuted": "FAIL", "bounded-clean": "PASS", "unknown": "UNKNOWN"}.get(result["verdict"])
        if status is None:
            task.error(f"engine_{engine_idx}: {result.get('reason', 'invalid result')}")
        task.log(f"engine_{engine_idx}: {result['verdict']}; {result['refinements']} refinements")
        if result["verdict"] == "refuted" and task.opt_vcd:
            task.summary.add_event(engine_idx=engine_idx, trace="trace",
                                   path=f"engine_{engine_idx}/trace.vcd", type="$assert",
                                   step=result["last_frame"])
        task.summary.set_engine_status(engine_idx, status.lower() if status == "PASS" else status)
        task.update_status(status)
        task.terminate()

    proc.register_exit_callback(exit_callback)
