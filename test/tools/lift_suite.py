#!/usr/bin/env python3
"""Run every lift check, save what each one said, and rebuild the evidence.

SPEC-lift A6.  The single entry point for D1-D5.  It PROBES FIRST: veval,
sby, yosys, boolector and ebmc all have to be here, because the lift checks
drive both real backends.  A suite that skips one and then prints a total
has printed a number about a run nobody made, so it exits non-zero and
prints no total instead.

    python3 test/tools/lift_suite.py [--evidence DIR]

With `--evidence' it writes each check's stdout, stderr and exit code, an
`env.json' naming the tools, their versions, their hashes and the commit,
and -- under `reproduce/' -- one real transport, its Jobs and one attempt
per backend, so that `evidence_index_check.py' has saved Results, Traces
and Jobs to walk and the report's numbers can be re-read from disk.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, HERE)

from engines import config as engine_config      # noqa: E402
from engines import ebmc as ebmc_backend         # noqa: E402
import adapter_suite                             # noqa: E402

# In dependency order: the ledger before the runner that writes one, the
# runner before the guarantees and the replay that use it.
CHECKS = ("lift_fold_check", "lift_run_check", "lift_guarantee_check",
          "lift_replay_check")

CORPUS = "test/tools/discharge_unit.sv"
DESIGN_LINES = (127, 177)


def probe():
    oss = engine_config.default_oss_bin()
    found = {name: engine_config.look_up(name, oss)
             for name in ("sby", "yosys", "yosys-smtbmc", "boolector")}
    found["ebmc"] = (ebmc_backend.BINARY
                     if os.path.exists(ebmc_backend.BINARY) else None)
    found["veval"] = (os.path.join(ROOT, "build", "veval")
                      if os.path.exists(os.path.join(ROOT, "build", "veval"))
                      else None)
    return found, sorted(name for name, path in found.items() if path is None)


def rebuild(evidence, found):
    """One real run, kept where a reader can walk it.

    The design is EXTRACTED from the corpus, and says so in its first line:
    sby reads design files without `-formal', so the SVA and the RTL have to
    arrive separately (report 0.9).
    """
    work = os.path.join(evidence, "reproduce")
    if os.path.isdir(work):
        shutil.rmtree(work)
    os.makedirs(work)
    out, log = os.path.join(work, "out"), os.path.join(work, "log")
    subprocess.run([found["veval"], "transport", os.path.join(ROOT, CORPUS),
                    "--top", "discharge_unit", "--prove", "--out", out,
                    "--log", log], capture_output=True, text=True, cwd=ROOT,
                   check=True)
    with open(os.path.join(ROOT, CORPUS)) as handle:
        lines = handle.read().splitlines(True)
    design = os.path.join(work, "discharge_design.v")
    with open(design, "w") as handle:
        handle.write("// EXTRACTED, NOT AUTHORED: lines %d-%d of %s.\n"
                     % (DESIGN_LINES[0], DESIGN_LINES[1], CORPUS))
        handle.writelines(lines[DESIGN_LINES[0] - 1:DESIGN_LINES[1]])

    made = {"transport": {"out": out, "log": log, "design": design},
            "attempts": []}
    for tag, extra in (("sby", ["--engine", "sby"]),
                       ("ebmc", ["--engine", "ebmc", "--method",
                                 "k-induction", "--solver", "builtin"])):
        jobs = os.path.join(work, "jobs-" + tag)
        subprocess.run([sys.executable,
                        os.path.join(ROOT, "scripts/consflow_jobs.py"),
                        "--out", out, "--log", log, "--design", design,
                        "--jobs", jobs, "--whole-design",
                        "discharge_unit.u_dut"] + extra,
                       capture_output=True, text=True, cwd=ROOT, check=True)
        index = json.load(open(os.path.join(jobs, "index.json")))
        # One proof and one refutation, so the kept tree carries a Trace/2
        # as well as a Result/2.
        wanted = ("discharge_unit.p_gnt_needs_req", "discharge_unit.p_gnt_holds")
        for row in index["jobs"]:
            if row["source_entry"] not in wanted:
                continue
            done = subprocess.run(
                [sys.executable, os.path.join(ROOT, "scripts/engine_adapter.py"),
                 "run", "--job", os.path.join(jobs, row["file"]),
                 "--out", os.path.join(work, "attempts-" + tag)],
                capture_output=True, text=True, cwd=ROOT)
            if done.returncode != 0 or not done.stdout.strip():
                raise SystemExit("the adapter exited %d on %s/%s:\n%s"
                                 % (done.returncode, tag, row["source_entry"],
                                    done.stderr[-2000:]))
            path = done.stdout.strip().split("\t")[-1]
            result = json.load(open(path))
            made["attempts"].append(
                {"backend": tag, "entry": row["source_entry"],
                 "instance": row["instance"], "result_ref": path,
                 "outcome": result["outcome"], "verdict": result["verdict"],
                 "elapsed_s": result["timing"]["elapsed_s"]})
    with open(os.path.join(work, "rebuilt.json"), "w") as handle:
        json.dump(made, handle, indent=1)
    return made


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", metavar="DIR",
                        help="where each check's output, env.json and the "
                             "rebuilt run go")
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--no-rebuild", action="store_true",
                        help="run the checks, leave the kept run alone")
    args = parser.parse_args()

    found, missing = probe()
    if missing:
        sys.stderr.write(
            "MISSING: %s\n"
            "The lift checks drive both real backends. This suite will not "
            "print a total for a run that skipped one of them.\n"
            % ", ".join(missing))
        return 2

    evidence = os.path.abspath(args.evidence) if args.evidence else None
    if evidence:
        os.makedirs(evidence, exist_ok=True)
        with open(os.path.join(evidence, "env.json"), "w") as handle:
            json.dump(adapter_suite.environment(found), handle, indent=1)

    rebuilt = None
    if evidence and not args.no_rebuild:
        rebuilt = rebuild(evidence, found)
        print("rebuilt: %d attempt(s) kept under %s/reproduce"
              % (len(rebuilt["attempts"]), os.path.basename(evidence)))

    wanted = args.only or list(CHECKS)
    rows, failed = [], []
    for name in wanted:
        started = time.monotonic()
        done = subprocess.run([sys.executable,
                               os.path.join(HERE, name + ".py")],
                              capture_output=True, text=True, cwd=ROOT)
        elapsed = round(time.monotonic() - started, 1)
        number = adapter_suite.counted(done.stdout)
        rows.append((name, done.returncode, number, elapsed))
        if evidence:
            for suffix, text in (("stdout", done.stdout),
                                 ("stderr", done.stderr)):
                with open(os.path.join(evidence, "%s.%s" % (name, suffix)),
                          "w") as handle:
                    handle.write(text)
        if done.returncode != 0:
            failed.append(name)
        print("%-24s exit %d  %s checks  %6.1fs"
              % (name, done.returncode,
                 "%4d" % number if number is not None else "   ?", elapsed))

    index_exit = None
    if evidence and not args.only:
        done = subprocess.run(
            [sys.executable, os.path.join(HERE, "evidence_index_check.py"),
             "--evidence", evidence, "--report",
             os.path.join(ROOT, "docs/report/REPORT-lift.md")],
            capture_output=True, text=True, cwd=ROOT)
        index_exit = done.returncode
        with open(os.path.join(evidence, "evidence_index_check.stdout"),
                  "w") as handle:
            handle.write(done.stdout)
        print("%-24s exit %d  %s"
              % ("evidence_index_check", done.returncode,
                 done.stdout.strip().splitlines()[-1] if done.stdout else ""))
        if done.returncode != 0:
            failed.append("evidence_index_check")

    if failed:
        print("FAILED: %s" % ", ".join(failed))
        return 1

    total = sum(number for _, _, number, _ in rows if number)
    print("\n%d check(s) run, %d total assertions" % (len(rows), total))
    if evidence:
        with open(os.path.join(evidence, "suite.json"), "w") as handle:
            json.dump({"checks": [{"name": n, "exit": e, "checks": c,
                                   "seconds": s} for n, e, c, s in rows],
                       "evidence_index_check_exit": index_exit,
                       "rebuilt": rebuilt, "total": total}, handle, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
