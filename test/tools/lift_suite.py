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
SECOND_CORPUS = "test/tools/sby_unit.sv"
THIRD_CORPUS = "test/tools/handshake_valid_unit.sv"
THIRD_DESIGN = "test/tools/handshake_valid_unit_design.v"
SECOND_DESIGN = "test/tools/sby_unit_design.v"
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


def manifest_for(work, design, out=None, log=None, engine="sby",
                 sources=None, top="discharge_unit", design_files=None):
    document = {
        "schema": "consflow-lift-manifest/1",
        "run_id": "lift-accepted-%s" % engine,
        "inputs": {"sources": sources or [CORPUS],
                   "design": design_files or [design],
                   "top": top, "prove": True},
        "targets": None,
        "arms": [{"arm_id": "workflow", "role": "workflow",
                  "measurement_scope": "full"},
                 {"arm_id": "direct", "role": "direct",
                  "measurement_scope": "full"}],
        "engine": ({"name": "sby", "method": "smtbmc", "solver": "boolector",
                    "ladder": [["prove_d5", "prove", 5, None]]}
                   if engine == "sby"
                   else {"name": "ebmc", "method": "k-induction",
                         "solver": "builtin"}),
    }
    if out:
        document["inputs"]["out"] = out
        document["inputs"]["log"] = log
    path = os.path.join(work, "manifest-%s.json" % engine)
    with open(path, "w") as handle:
        json.dump(document, handle, indent=1)
    return path, document


def lift(*args):
    done = subprocess.run([sys.executable,
                           os.path.join(ROOT, "scripts/consflow_lift.py")]
                          + list(args), capture_output=True, text=True,
                          cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("consflow_lift.py %s exited %d:\n%s"
                         % (args[0], done.returncode, done.stderr[-2500:]))
    return done.stdout.strip()


def extract(source, target, first, last):
    with open(source) as handle:
        lines = handle.read().splitlines(True)
    with open(target, "w") as handle:
        handle.write("// EXTRACTED, NOT AUTHORED: lines %d-%d of %s.\n"
                     % (first, last, os.path.relpath(source, ROOT)))
        handle.writelines(lines[first - 1:last])
    return target


def rebuild(evidence, found):
    """The accepted run itself, executed INTO the persistent evidence root.

    Not a smaller re-run beside it: these are the ledgers, guarantees,
    variants, replay chains, Results and Traces the report's numbers are
    read from, and they live where the index can reach them without a
    scratch directory (review R5).

    The design is EXTRACTED from the corpus and says so in its first line:
    sby reads design files with `read_verilog -sv' and no `-formal', so the
    SVA and the RTL have to arrive separately (report 0.9).
    """
    work = os.path.join(evidence, "reproduce")
    if os.path.isdir(work):
        shutil.rmtree(work)
    os.makedirs(work)
    design = extract(os.path.join(ROOT, CORPUS),
                     os.path.join(work, "discharge_design.v"),
                     DESIGN_LINES[0], DESIGN_LINES[1])

    made = {"arms": [], "pairs": [], "replays": []}
    sby_manifest, _ = manifest_for(work, design)
    for arm in ("workflow", "direct"):
        ledger = os.path.join(work, "lift-%s.json" % arm)
        lift("run", "--manifest", sby_manifest, "--arm", arm,
             "--work", os.path.join(work, arm), "--ledger", ledger)
        with open(ledger) as handle:
            document = json.load(handle)
        row = next(a for a in document["arms"] if a["arm_id"] == arm)
        made["arms"].append({
            "arm": arm, "ledger": ledger,
            "work_items": len([i for i in document["work_items"]
                               if i["arm_id"] == arm]),
            "guarantees": [g for g in row["guarantees"] if g["ready"]],
            "replay": [{"entry": c["entry"], "stop": c["stop_reason"],
                        "source": c["source_effect"]["source_status"]}
                       for c in ((row.get("replay") or {}).get("chains")
                                 or [])],
            "active_s": row["totals"]["active_s"]})
        with open(os.path.join(work, "tables-%s.txt" % arm), "w") as handle:
            handle.write(lift("tables", "--ledger", ledger) + "\n")

    # THE SECOND BACKEND, on the same guarantee. The workflow arm above ran
    # sby; this is ebmc consuming the same lifted guarantee, so A2's "both
    # backends" evidence is in the persistent root too.
    products = os.path.join(work, "workflow", "out")
    logs = os.path.join(work, "workflow", "log")
    ebmc_manifest, _ = manifest_for(work, design, products, logs, "ebmc")
    out = os.path.join(work, "pair-ebmc.json")
    lift("pair", "--manifest", ebmc_manifest,
         "--source-entry", "discharge_unit.p_gnt_needs_req",
         "--target-entry", "discharge_unit.p_tick_needs_req",
         "--target-instance", "discharge_unit.u_dut",
         "--work", os.path.join(work, "pair-ebmc"), "--out", out)
    with open(out) as handle:
        made["pairs"].append(json.load(handle))

    # THE SECOND CORPUS. sby_unit carries its own design file already.
    sby_out = os.path.join(work, "sby_unit", "out")
    sby_log = os.path.join(work, "sby_unit", "log")
    done = subprocess.run(
        [found["veval"], "transport", os.path.join(ROOT, SECOND_CORPUS),
         os.path.join(ROOT, SECOND_DESIGN), "--top", "sby_unit", "--prove",
         "--out", sby_out, "--log", sby_log],
        capture_output=True, text=True, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval transport on %s exited %d:\n%s"
                         % (SECOND_CORPUS, done.returncode,
                            done.stderr[-2000:]))
    second, _ = manifest_for(work, None, sby_out, sby_log, "sby",
                             [SECOND_CORPUS], "sby_unit",
                             [os.path.join(ROOT, SECOND_DESIGN)])
    os.rename(second, os.path.join(work, "manifest-sby_unit.json"))
    second = os.path.join(work, "manifest-sby_unit.json")
    arm_root = os.path.join(work, "sby_unit", "arm")
    index = json.loads(subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts/consflow_jobs.py"),
         "--out", sby_out, "--log", sby_log,
         "--design", os.path.join(ROOT, SECOND_DESIGN),
         "--jobs", os.path.join(work, "sby_unit", "jobs"), "--engine", "sby",
         "--whole-design", "sby_unit.u_dut"],
        capture_output=True, text=True, cwd=ROOT).stdout and
        open(os.path.join(work, "sby_unit", "jobs", "index.json")).read())
    row = next(r for r in index["jobs"]
               if r["source_entry"] == "sby_unit.p_stream_sets")
    done = subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts/engine_adapter.py"),
         "run", "--job", os.path.join(work, "sby_unit", "jobs", row["file"]),
         "--out", arm_root], capture_output=True, text=True, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("the adapter exited %d on sby_unit:\n%s"
                         % (done.returncode, done.stderr[-2000:]))
    replay_out = os.path.join(work, "replay-sby_unit.json")
    lift("replay", "--manifest", second, "--arm", "workflow",
         "--attempts", arm_root, "--work", os.path.join(work, "sby_unit",
                                                        "replay"),
         "--out", replay_out)
    with open(replay_out) as handle:
        made["replays"].append(json.load(handle))

    # THE THIRD CORPUS. A leaf refutation an independent parent proof
    # excludes: the real `excluded-at' A3 asks for.
    hout = os.path.join(work, "handshake", "out")
    hlog = os.path.join(work, "handshake", "log")
    done = subprocess.run(
        [found["veval"], "transport", os.path.join(ROOT, THIRD_CORPUS),
         "--top", "handshake_valid_unit", "--prove", "--out", hout,
         "--log", hlog], capture_output=True, text=True, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval transport on %s exited %d:\n%s"
                         % (THIRD_CORPUS, done.returncode,
                            done.stderr[-2000:]))
    hjobs = os.path.join(work, "handshake", "jobs")
    subprocess.run(
        [sys.executable, os.path.join(ROOT, "scripts/consflow_jobs.py"),
         "--out", hout, "--log", hlog,
         "--design", os.path.join(ROOT, THIRD_DESIGN), "--jobs", hjobs,
         "--engine", "sby", "--whole-design", "handshake_valid_unit.u_dut"],
        capture_output=True, text=True, cwd=ROOT, check=True)
    hindex = json.load(open(os.path.join(hjobs, "index.json")))
    harm = os.path.join(work, "handshake", "arm")
    for row in hindex["jobs"]:
        if not row["instance"].endswith("valid_reg"):
            continue
        done = subprocess.run(
            [sys.executable, os.path.join(ROOT, "scripts/engine_adapter.py"),
             "run", "--job", os.path.join(hjobs, row["file"]),
             "--out", harm], capture_output=True, text=True, cwd=ROOT)
        if done.returncode != 0:
            raise SystemExit("the adapter exited %d on the leaf:\n%s"
                             % (done.returncode, done.stderr[-2000:]))
    third, _ = manifest_for(work, None, hout, hlog, "sby", [THIRD_CORPUS],
                            "handshake_valid_unit",
                            [os.path.join(ROOT, THIRD_DESIGN)])
    os.rename(third, os.path.join(work, "manifest-handshake.json"))
    third = os.path.join(work, "manifest-handshake.json")
    excluded = os.path.join(work, "replay-handshake.json")
    lift("replay", "--manifest", third, "--arm", "workflow",
         "--attempts", harm, "--work", os.path.join(work, "handshake", "rp"),
         "--out", excluded)
    with open(excluded) as handle:
        made["replays"].append(json.load(handle))

    with open(os.path.join(work, "rebuilt.json"), "w") as handle:
        json.dump(made, handle, indent=1)
    return made


def write_index(evidence, environment_row, rows, index_line, rebuilt):
    """The index, written from the tree it describes.

    A list kept by hand goes stale the moment a directory appears or a file
    is renamed, and the report then says every reference was checked. This
    walks what is actually there (review R5).
    """
    lines = ["# SPEC-lift 证据索引", "",
             "本文件由 `test/tools/lift_suite.py` 写出，内容取自这棵树本身。",
             "重跑入口：",
             "",
             "    python3 test/tools/lift_suite.py --evidence docs/report/evidence/lift",
             "",
             "它先探测 veval、sby、yosys、boolector、ebmc，缺一个就非零退出并且不打印总数。",
             "", "## 环境（`env.json`）", "", "| 项 | 值 |", "| --- | --- |",
             "| commit | `%s` |" % environment_row["git_head"],
             "| python | %s |" % environment_row["python"]]
    for name in ("sby", "yosys", "boolector", "ebmc"):
        lines.append("| %s | %s |" % (name,
                                      environment_row["versions"].get(name)
                                      or "—"))
    lines += ["| veval sha256 | `%s` |" % (environment_row["sha256"]["veval"]
                                           or "—"),
              "| ebmc sha256 | `%s` |" % (environment_row["sha256"]["ebmc"]
                                          or "—"),
              "", "## 检查", "", "| 检查 | 断言数 | 秒 |", "| --- | --- | --- |"]
    total = 0
    for name, code, count, seconds in rows:
        lines.append("| `%s.py` | %s | %.1f |"
                     % (name, count if count is not None else "?", seconds))
        total += count or 0
    lines += ["", "合计 **%d** 条断言；`evidence_index_check.py` 另核 **%s**。"
              % (total, index_line), ""]

    lines += ["## 被验收的运行（`reproduce/`）", "",
              "这不是旁边另跑的小样本：报告里的账本、保证、变体、replay 链、",
              "Result/2 与 Trace/2 就是这里的文件。", "",
              "| arm | work items | active | 保证 | replay |",
              "| --- | --- | --- | --- | --- |"]
    for arm in rebuilt["arms"]:
        lines.append("| `%s` | %d | %.3fs | %s | %s |"
                     % (arm["arm"], arm["work_items"], arm["active_s"],
                        ", ".join("%s→%s %s" % (g["source"].split(".")[-1],
                                                g["target"].split(".")[-1],
                                                g["verdict"])
                                  for g in arm["guarantees"]) or "—",
                        ", ".join("%s %s → 源 %s" % (c["entry"].split(".")[-1],
                                                    c["stop"], c["source"])
                                  for c in arm["replay"]) or "—"))
    for pair in rebuilt["pairs"]:
        engine = pair["engine"].get("name")
        lines += ["",
                  "第二个后端 `%s` 消费同一条保证：`used_by = %s`，"
                  % (engine, pair["treatment"]["used_by"]["labels"]),
                  "control %s / %.3fs，treatment %s / %.3fs（墙钟 %.3fs）。"
                  % (pair["control"]["verdict"], pair["control"]["elapsed_s"],
                     pair["treatment"]["verdict"],
                     pair["comparison"]["treatment_attempts_s"],
                     pair["comparison"]["treatment_wall_s"])]
    for replay in rebuilt["replays"]:
        for chain in replay["chains"]:
            lines += ["",
                      "第二份语料 `%s`：%s，停在 `%s`，源 `%s`。"
                      % (chain["entry"].split(".")[0], chain["entry"],
                         chain["stop_reason"],
                         chain["source_effect"]["source_status"])]
    lines.append("")

    for name in sorted(os.listdir(evidence)):
        full = os.path.join(evidence, name)
        if not os.path.isdir(full) or name == "reproduce":
            continue
        lines += ["## %s" % name, ""]
        for entry in sorted(os.listdir(full)):
            lines.append("- `%s/%s`" % (name, entry))
        lines.append("")
    lines += ["## reproduce/", "",
              "顶层清单在 `reproduce/rebuilt.json`。目录：", ""]
    for entry in sorted(os.listdir(os.path.join(evidence, "reproduce"))):
        lines.append("- `reproduce/%s`" % entry)
    lines += ["", "## 报告", "",
              "`docs/archive/closed-20261103/report/REPORT-lift.md`。报告里每个数字都从这些文件读出；",
              "`evidence_index_check.py` 核报告引用的每条路径都真的存在。", ""]
    with open(os.path.join(evidence, "INDEX.md"), "w") as handle:
        handle.write("\n".join(lines))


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
        print("rebuilt: %d arm(s), %d pair(s), %d replay(s) kept under "
              "%s/reproduce"
              % (len(rebuilt["arms"]), len(rebuilt["pairs"]),
                 len(rebuilt["replays"]), os.path.basename(evidence)))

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
        write_index(evidence, adapter_suite.environment(found), rows,
                    "见 evidence_index_check.stdout", rebuilt or
                    {"arms": [], "pairs": [], "replays": []})
        done = subprocess.run(
            [sys.executable, os.path.join(HERE, "evidence_index_check.py"),
             "--evidence", evidence, "--report",
             os.path.join(ROOT, "docs/archive/closed-20261103/report/REPORT-lift.md")],
            capture_output=True, text=True, cwd=ROOT)
        index_exit = done.returncode
        with open(os.path.join(evidence, "evidence_index_check.stdout"),
                  "w") as handle:
            handle.write(done.stdout)
        last = done.stdout.strip().splitlines()[-1] if done.stdout else ""
        print("%-24s exit %d  %s"
              % ("evidence_index_check", done.returncode, last))
        if done.returncode != 0:
            failed.append("evidence_index_check")
        # THE REAL COUNT, put back into the index. The index has to be
        # written before the check can walk it, so the number the check
        # produced is substituted afterwards. Only that line changes, and
        # it names no file, so what the check verified still holds.
        index_path = os.path.join(evidence, "INDEX.md")
        with open(index_path) as handle:
            text = handle.read()
        with open(index_path, "w") as handle:
            handle.write(text.replace("见 evidence_index_check.stdout",
                                      last.split(" reference")[0] + " 条"))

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
