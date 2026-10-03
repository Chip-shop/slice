#!/usr/bin/env python3
"""Evidence-only serial measurement wrapper; default is validation, never execution."""
import argparse
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import resource
import shutil
import subprocess
from unittest.mock import patch
import sys
import time
from types import SimpleNamespace

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from engines import attempt as ap
from engines import config as engine_config
import consflow_contract as contract
import consflow_lift as lift
import engine_adapter

MEMORY_HELPER = HERE / 'evaluation_measurement.py'
PAIR_HELPER = HERE / 'evaluation_pair_audit.py'
import evaluation_measurement as memory_helper
import evaluation_pair_audit as pair_helper
RESERVE = 30 * 1024 ** 3


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def positive(value, name):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value <= 0:
        raise ValueError(name + " must be explicitly finite and positive")
    return value


def flag(argv, name):
    if argv.count(name) != 1 or argv.index(name) + 1 >= len(argv):
        raise ValueError("exactly one explicit " + name + " required")
    return argv[argv.index(name) + 1]


def checked_tool_refs(plan):
    """Resolve registered names on the same explicit wrapper/backend paths.

    Path spellings may use symlinks, but targets must resolve to the same absolute
    canonical file and bytes. Lookup is availability evidence, not execution.
    """
    if not isinstance(plan.get("OSS_CAD_BIN"), str) or not Path(plan["OSS_CAD_BIN"]).is_absolute():
        raise ValueError("explicit absolute OSS_CAD_BIN required")
    refs = plan.get("tool_refs")
    if not isinstance(refs, list) or not refs:
        raise ValueError("frozen named tool identities required")
    indexed = {}
    for ref in refs:
        name, path = ref.get("name"), ref.get("path")
        if not isinstance(name, str) or not name or name in indexed or not isinstance(path, str) or not Path(path).is_absolute():
            raise ValueError("unique named tool with absolute path required")
        scope = ref.get("resolution")
        if scope not in ("wrapper", "sby-backend"):
            raise ValueError("explicit tool resolution scope required")
        search = plan["PATH"] if scope == "wrapper" else plan["OSS_CAD_BIN"] + os.pathsep + plan["PATH"]
        found = shutil.which(name, path=search)
        if not found or Path(found).resolve() != Path(path).resolve() or sha(path) != ref.get("sha256"):
            raise ValueError("actual effective lookup/bytes differ for " + name)
        indexed[name] = ref
    return indexed


def attempt_tools(job, plan, refs):
    # Reuse the frozen adapter lookup exactly, including its OSS prefix. No
    # solver/preprocessor process is started. Main batch is SBY only.
    if job["engine"]["name"] != "sby":
        raise ValueError("this registered execution wrapper currently supports SBY attempts only")
    with patch.dict(os.environ, {"PATH": plan["PATH"], "OSS_CAD_BIN": plan["OSS_CAD_BIN"]}):
        found = engine_config.tool_lookup(job)
    for name, path in found.items():
        if name not in refs or not path or Path(path).resolve() != Path(refs[name]["path"]).resolve() or sha(path) != refs[name]["sha256"]:
            raise ValueError("actual adapter lookup/bytes differ for " + name)
    return found


def checked_result_tools(actual, expected, refs):
    if not isinstance(actual, dict) or set(actual) != set(expected):
        raise ValueError("actual Result tool names differ from registered backend lookup")
    for name, path in actual.items():
        if not isinstance(path, str) or not Path(path).is_absolute() or Path(path).resolve() != Path(expected[name]).resolve() or sha(path) != refs[name]["sha256"]:
            raise ValueError("actual Result tool path/bytes differ for " + name)
    return {"tool_paths": actual, "sha256": {name: refs[name]["sha256"] for name in actual},
            "scope": "registered availability/effective lookup; does not establish that every listed tool executed"}


def member_candidate(step, cohort, placements, job):
    """Bind the actual helper cohort and E1 placements, without reselecting P."""
    identity = step.get("cohort_member") or {}
    fields = ("design", "source_entry", "rank_sha256")
    rows = [r for r in cohort.get("first_batch_named_candidates", [])
            if all(r.get(k) == identity.get(k) and identity.get(k) for k in fields)]
    if len(rows) != 1 or rows[0] not in cohort.get("members", []):
        raise ValueError("attempt is not the externally frozen first-batch cohort member")
    member = rows[0]
    matches = [r for r in placements if r.get("source", {}).get("entry") == member["source_entry"]]
    if len(matches) != 1 or matches[0]["source"].get("sha256") != member.get("source_statement_sha256"):
        raise ValueError("cohort source statement differs from frozen placement")
    row = matches[0]
    kind = step.get("arm_kind")
    if kind == "direct":
        candidates = [c for c in row["all_candidates"] if c["relative_depth"] == 0]
    elif kind in ("local", "empty"):
        chosen, registered = row.get("selected"), member.get("target")
        keys = ("source_entry", "printed_source_entry", "instance", "keyword", "label", "relative_depth", "product", "product_sha256", "clock", "clock_edge", "job_path")
        if not chosen or not registered or any(chosen.get(k) != registered.get(k) for k in keys):
            raise ValueError("cohort target differs from frozen selected placement")
        candidates = [chosen]
    else:
        raise ValueError("explicit direct/local/empty arm kind required")
    target = job["target"]
    candidates = [c for c in candidates if c.get("keyword") == "assert"
                  and c.get("original_source_entry") == member["source_entry"]
                  and c.get("printed_source_entry") == target["source_entry"]
                  and c.get("instance") == target["instance"] and c.get("label") == target["label"]
                  and c.get("body") == target["sentence"]
                  and c.get("clock") == job["setup"]["clock"] and c.get("clock_edge") == job["setup"]["clock_edge"]]
    if len(candidates) != 1:
        raise ValueError("actual Job differs from this member's root/selected printed target")
    candidate = candidates[0]
    evidence = candidate.get("route_evidence") or {}
    if not evidence.get("complete_source_restatement"):
        raise ValueError("frozen candidate lacks complete source restatement")
    classification = "validated-field" if evidence.get("validated_full_field") else "native-full"
    if kind != "direct" and member["target"].get("provenance", {}).get("type") != classification:
        raise ValueError("cohort classification differs from selected target evidence")
    if classification == "native-full" and (not evidence.get("native_full_routes") or target["source_entry"] != member["source_entry"]):
        raise ValueError("native target lacks exact original-source native evidence")
    return member, candidate, classification


def checked_cohort_job(step, plan, job):
    ref = plan["cohort"]
    if sha(ref["path"]) != ref["sha256"]:
        raise ValueError("frozen cohort changed")
    cohort = json.loads(Path(ref["path"]).read_text())
    identity = step.get("cohort_member") or {}
    rows = [r for r in cohort.get("first_batch_named_candidates", []) if all(r.get(k) == identity.get(k) and identity.get(k) for k in ("design", "source_entry", "rank_sha256"))]
    if len(rows) != 1:
        raise ValueError("attempt is not a frozen first-batch member")
    member = rows[0]
    if sha(member["placement_path"]) != member["placement_sha256"]:
        raise ValueError("externally frozen E1 placement bytes changed")
    placements = json.loads(Path(member["placement_path"]).read_text())
    member, candidate, classification = member_candidate(step, cohort, placements, job)
    actual, product, _ = pair_helper.checked_job(flag(step["argv"], "--job"))
    if actual != job:
        raise ValueError("checked Job changed")
    baseline = json.loads(Path(candidate["job_path"]).read_text())
    if contract.validate_job(baseline) or contract.job_id(baseline) != candidate["job"]["job_id"] or baseline["target"] != job["target"] or baseline["setup"] != job["setup"]:
        raise ValueError("registered candidate Job target/setup identity differs")
    stable_inputs = lambda j: [r for r in j["inputs"] if r["role"] != "product"]
    if stable_inputs(baseline) != stable_inputs(job) or baseline["frontend"] != job["frontend"] or baseline["provenance"]["veval_binary_sha256"] != job["provenance"]["veval_binary_sha256"]:
        raise ValueError("actual Job design/frontend/native differs from registered candidate")
    log = Path(job["provenance"]["effective_config"]["path"]).parent
    matching = []
    for record in lift.symeval_records(str(log)):
        if not (record.get("schema") == "consflow-symeval/3" and record.get("status") == "full"
                and record.get("source_property") == member["source_entry"] and record.get("instance") == job["target"]["instance"]
                and record.get("field", {}).get("derived_entry") == job["target"]["source_entry"]):
            continue
        validation = record.get("_field_validation") or {}
        emitted = validation.get("product") or {}
        if validation.get("checked") and emitted.get("label") == job["target"]["label"] and emitted.get("role") == "assert" and emitted.get("body") == job["target"]["sentence"] and emitted.get("clock") == job["setup"]["clock"] and emitted.get("edge") == job["setup"]["clock_edge"] and emitted.get("product_sha256") == product["sha256"] and Path(emitted.get("product_file", "")).resolve() == Path(product["path"]).resolve():
            matching.append(record)
    if (classification == "validated-field" and len(matching) != 1) or (classification == "native-full" and matching):
        raise ValueError("actual target's field/native certificate dependency differs from frozen placement")
    return {"cohort_member": identity, "arm_kind": step["arm_kind"], "placement_sha256": member["placement_sha256"],
            "classification": classification, "field_record_ids": [r["id"] for r in matching]}


def validate_plan(plan, controlled=False):
    if plan.get("status") != ("controlled-no-hardware" if controlled else "planner-frozen-authorized-small-batch"):
        raise ValueError("membership/budgets are not frozen for execution")
    positive(plan.get("batch_outer_cap_s"), "batch_outer_cap_s")
    if plan.get("reserve_gib") != 30:
        raise ValueError("reserve must be explicitly 30GiB")
    if not plan.get("PATH") or not plan.get("steps"):
        raise ValueError("explicit PATH and nonempty command steps required")
    if not controlled:
        for key in ("cohort", "runtime_manifest", "memory_helper", "wrapper", "pair_helper"):
            ref = plan[key]
            if sha(ref["path"]) != ref["sha256"]:
                raise ValueError(key + " frozen bytes changed")
        fresh_ref = plan["fresh_generation_manifest"]
        if sha(fresh_ref["path"]) != fresh_ref["sha256"]:
            raise ValueError("fresh generation receipt changed")
        fresh = json.loads(Path(fresh_ref["path"]).read_text())
        if not fresh.get("all_nine_complete") or len(fresh.get("completed", [])) != 9 or fresh["runtime_manifest"] != plan["runtime_manifest"]:
            raise ValueError("startup requires all nine fresh tagged generations at the same runtime")
        head = subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()
        dirty = subprocess.check_output(["git", "-C", str(ROOT), "status", "--porcelain", "--untracked-files=no"], text=True).strip()
        if dirty or head != fresh["checkout"]["commit"]:
            raise ValueError("startup checkout differs from clean generation checkout")
        for row in fresh["completed"]:
            for name in ("generation_command", "inventory", "placements"):
                if sha(row[name]["path"]) != row[name]["sha256"]:
                    raise ValueError("fresh generation artifact changed")
            if row["native_sha256"] != sha(ROOT / "build/veval"):
                raise ValueError("generation native differs from startup native")
        if Path(plan["pair_helper"]["path"]).resolve() != PAIR_HELPER.resolve():
            raise ValueError("cohort checker uses a different pair helper")
        registered_tools = checked_tool_refs(plan)
        if "/usr/bin/time" not in registered_tools or registered_tools["/usr/bin/time"]["resolution"] != "wrapper":
            raise ValueError("measurement executable must be explicitly registered")
        if Path(plan["wrapper"]["path"]).resolve() != Path(__file__).resolve() or Path(plan["memory_helper"]["path"]).resolve() != MEMORY_HELPER.resolve():
            raise ValueError("executing wrapper/helper differs from frozen plan")
        runtime = json.loads(Path(plan["runtime_manifest"]["path"]).read_text())
        for row in runtime["files"]:
            if sha(ROOT / row["path"]) != row["sha256"]:
                raise ValueError("runtime changed: " + row["path"])
    ids = set()
    folds = set()
    attempt_libraries = {}
    fold_outputs = set()
    for step in plan["steps"]:
        if step["id"] in ids:
            raise ValueError("duplicate command identity")
        ids.add(step["id"])
        positive(step.get("outer_cap_s"), "step outer_cap_s")
        positive(step.get("memory_gib"), "memory_gib")
        if step["outer_cap_s"] <= 2:
            raise ValueError("outer cap must reserve the accepted 2s cleanup window")
        argv = step.get("argv")
        if not isinstance(argv, list) or not argv or not all(isinstance(x, str) and x for x in argv):
            raise ValueError("concrete argv required; missing/refused member is a separate preparation row")
        for ref in step.get("input_refs", []):
            if sha(ref["path"]) != ref["sha256"]:
                raise ValueError("step input changed: " + ref["path"])
        if controlled:
            continue
        executable = shutil.which(argv[0], path=plan["PATH"])
        if not executable or not any(ref["resolution"] == "wrapper" and Path(ref["path"]).resolve() == Path(executable).resolve() for ref in registered_tools.values()):
            raise ValueError("command interpreter is not a registered actual wrapper tool")
        scripts = {"attempt": "engine_adapter.py", "jobs": "consflow_jobs.py", "pair": PAIR_HELPER.name, "fold": "consflow_lift.py"}
        if step["phase"] not in scripts or len(argv) < 2 or Path(argv[1]).name != scripts[step["phase"]]:
            raise ValueError("unexpected public command/phase")
        if step["phase"] != "pair" and Path(argv[1]).resolve() != (ROOT / "scripts" / scripts[step["phase"]]).resolve():
            raise ValueError("actual public script differs from frozen runtime")
        if step["phase"] == "pair" and not any(Path(ref["path"]).resolve() == Path(argv[1]).resolve() for ref in step.get("input_refs", [])):
            raise ValueError("actual evidence pair script must have a frozen byte reference")
        if step["phase"] == "pair" and Path(argv[1]).resolve() != PAIR_HELPER.resolve():
            raise ValueError("pair checker must be the executing tracked helper")
        if step["phase"] == "attempt":
            path = flag(argv, "--job")
            if sha(path) != step["job_sha256"]:
                raise ValueError("selected exact Job changed")
            job = json.loads(Path(path).read_text())
            if job["provenance"]["veval_binary_sha256"] != sha(ROOT / "build/veval"):
                raise ValueError("old native Job cannot be reused in the tagged startup")
            side = "isolation" if step["arm_kind"] == "empty" else "full"
            roots = [Path(r["products"]).resolve() for r in fresh["completed"]
                     if r["design"] == step["cohort_member"]["design"] and r["side"] == side]
            products = [Path(r["path"]).resolve() for r in job["inputs"] if r["role"] == "product"]
            if len(roots) != 1 or len(products) != 1 or not products[0].is_relative_to(roots[0]):
                raise ValueError("old product/arm cannot be borrowed into tagged startup")
            if contract.validate_job(job) or contract.job_id(job) != job["job_id"]:
                raise ValueError("selected Job schema/identity refused")
            if job["engine"]["timeout_s"] != step["attempt_cap_s"] or job["engine"]["memory_gb"] != step["memory_gib"]:
                raise ValueError("registered attempt/memory differs from actual Job")
            positive(step["attempt_cap_s"], "attempt_cap_s")
            if step["outer_cap_s"] < step["attempt_cap_s"] + 2:
                raise ValueError("external wrapper would shorten registered attempt plus cleanup")
            if Path(flag(argv, "--out")).resolve() != Path(step["result_root"]).resolve():
                raise ValueError("actual adapter result root differs from plan")
            attempt_tools(job, plan, registered_tools)
            checked_cohort_job(step, plan, job)
            arm = step["arm_id"]
            root = str(Path(step["result_root"]).resolve())
            if root in attempt_libraries and attempt_libraries[root] != arm:
                raise ValueError("different arms cannot share an attempt/proof library")
            attempt_libraries[root] = arm
        if step["phase"] == "fold":
            positive(float(flag(argv, "--qualification-budget-s")), "qualification total")
            positive(float(flag(argv, "--qualification-read-cap-s")), "qualification read cap")
            flag(argv, "--qualification-audit")
            arm = flag(argv, "--arm")
            if arm in folds:
                raise ValueError("one continuous public fold per arm; cannot reset its qualification allowance")
            folds.add(arm)
            for name in ("--out", "--qualification-audit"):
                path = str(Path(flag(argv, name)).resolve())
                if path in fold_outputs:
                    raise ValueError("different folds cannot share ledger/audit outputs")
                fold_outputs.add(path)
            roots = [str(Path(argv[i+1]).resolve()) for i, value in enumerate(argv[:-1]) if value == "--attempts"]
            if not roots or any(root not in attempt_libraries or attempt_libraries[root] != arm for root in roots):
                raise ValueError("fold must read only the same arm's registered attempt library")
    return {"status": "validated-command-plan-only", "step_count": len(plan["steps"])}


def observe_owned(root, tracked, supervisor):
    """Accepted E1 ancestry/birth-token tracking; cleanup uses T24 Supervisor."""
    table = {}
    for item in Path("/proc").iterdir():
        if not item.name.isdigit():
            continue
        row = ap.process_identity(int(item.name))
        if row is not None:
            table[row["pid"]] = row
    root_identity = supervisor.identities.get(root.pid)
    if root_identity:
        tracked.setdefault(root.pid, root_identity)
    changed = True
    while changed:
        changed = False
        for pid, row in table.items():
            parent = row["ppid"]
            if pid not in tracked and parent in tracked and parent in table and table[parent]["starttime_ticks"] == tracked[parent]["starttime_ticks"]:
                tracked[pid] = row
                changed = True
    # Register only observed, ancestry-bound session leaders. Do not create a
    # kill policy: T24 rechecks birth/session and uses its absolute window.
    for pid, row in tracked.items():
        if row["sid"] == pid and pid not in supervisor.sessions:
            supervisor.sessions.append(pid)
            supervisor.identities[pid] = row
    rss_table = memory_helper.process_table()
    rss = sum(rss_table[pid][2] for pid, row in tracked.items() if pid in rss_table and rss_table[pid][1] == row["starttime_ticks"])
    return rss


def final_owned(tracked):
    rows = []
    for pid, before in tracked.items():
        after = ap.process_identity(pid)
        state = "gone" if after is None else "reused" if before["starttime_ticks"] != after["starttime_ticks"] else "zombie" if after["state"] == "Z" else "live"
        rows.append({"before": before, "after": after, "state": state})
    return rows


def time_peak(path):
    for line in Path(path).read_text().splitlines() if Path(path).exists() else []:
        if "Maximum resident set size (kbytes):" in line:
            return int(line.rsplit(":", 1)[1])
    return None


def expected_result_premises(job_path):
    # The Result reports compiled Product facts with adapter audit fields,
    # not the caller's raw Job premise dictionary. Verify the actual Product
    # first, then reuse the frozen adapter's own normalization, without an
    # independent field-ignore policy.
    job, actual, _ = pair_helper.checked_job(job_path)
    verified = pair_helper.product.summary(actual, job["target"]["label"])
    verified["verified"] = True
    return engine_adapter.Attempt._premises(SimpleNamespace(job=job, product=verified))


def result_record(step, before, expected_tools, registered_tools):
    if step["phase"] != "attempt":
        return None
    new = set(Path(step["result_root"]).glob("attempts/*/result.json")) - before
    if len(new) != 1:
        raise ValueError("expected one actual adapter Result, found " + str(len(new)))
    path = new.pop()
    result = json.loads(path.read_text())
    errors = contract.validate_result(result)
    if errors:
        raise ValueError("actual Result schema refused: " + json.dumps(errors))
    job = json.loads(Path(flag(step["argv"], "--job")).read_text())
    if result["identity"]["job_id"] != job["job_id"] or result["request"]["sha256"] != step["job_sha256"] or result["target"] != job["target"] or result["premises"] != expected_result_premises(flag(step["argv"], "--job")):
        raise ValueError("actual Result differs from this exact selected Job")
    tool_binding = checked_result_tools(result["config"]["effective"].get("tool_paths"), expected_tools, registered_tools)
    return {"tool_binding": tool_binding, "path": str(path), "sha256": sha(path), "identity": result["identity"], "outcome": result["outcome"],
            "verdict": result["verdict"], "verdict_reason": result.get("verdict_reason"), "evidence": result["evidence"],
            "requested": result["config"]["requested"], "effective": result["config"]["effective"],
            "timing": result["timing"], "limits": result["limits"], "resources": result["resources"]}


def run_step(step, dest, env, batch_deadline, sampler=memory_helper.memory, tool_plan=None):
    dest.mkdir(parents=True, exist_ok=False)
    record = {"id": step["id"], "phase": step["phase"], "argv": step["argv"], "cwd": str(ROOT), "PATH": env["PATH"],
              "pid_namespace": os.readlink("/proc/self/ns/pid"), "requested_outer_cap_s": step["outer_cap_s"],
              "requested_attempt_cap_s": step.get("attempt_cap_s"), "memory_gib_per_process": step["memory_gib"],
              "memory_scope": "inherited RLIMIT_AS per process; not a hard process-tree cap", "sampling_period_s": 0.1,
              "raw_result": None, "returncode": None, "stop_reason": None}
    started = time.monotonic()
    proc = None
    tracked = {}
    sup = ap.Supervisor(ap.Budget(started, step["outer_cap_s"] - 2, 2))
    cleanup_deadline = min(started + step["outer_cap_s"], batch_deadline)
    peak = 0
    sample_count = 0
    scan_error = None
    before_results = set(Path(step.get("result_root", dest)).glob("attempts/*/result.json"))
    try:
        expected_tools, registered_tools = {}, {}
        if tool_plan is not None:
            registered_tools = checked_tool_refs(tool_plan)
            record["OSS_CAD_BIN"] = env["OSS_CAD_BIN"]
            if step["phase"] == "attempt":
                job = json.loads(Path(flag(step["argv"], "--job")).read_text())
                expected_tools = attempt_tools(job, tool_plan, registered_tools)
                record["cohort_binding"] = checked_cohort_job(step, tool_plan, job)
                record["registered_backend_lookup"] = expected_tools
        memory = sampler()
        record["memory_before"] = memory
        if "controller_gap" in memory or memory["effective_available_bytes"] < step["memory_gib"] * 1024**3 + RESERVE:
            record["stop_reason"] = "prelaunch-resource-reserve-gap"
            return record
        if batch_deadline - started < step["outer_cap_s"]:
            record["stop_reason"] = "batch-budget-insufficient-for-registered-command"
            return record
        def limit():
            size = int(step["memory_gib"] * 1024**3)
            resource.setrlimit(resource.RLIMIT_AS, (size, size))
        with (dest/"stdout").open("w") as out, (dest/"stderr").open("w") as err, (dest/"memory.jsonl").open("w") as samples:
            proc = sup.spawn(["/usr/bin/time", "-v", "-o", str(dest/"time.txt")] + step["argv"], cwd=ROOT, env=env,
                             stdout=out, stderr=err, preexec_fn=limit)
            while True:
                try:
                    rss = observe_owned(proc, tracked, sup)
                except (OSError, ValueError) as exc:
                    scan_error = str(exc)
                    record["stop_reason"] = "ownership-scan-unverified"
                    break
                peak = max(peak, rss)
                memory = sampler()
                sample_count += 1
                try:
                    applied_limit_text = Path('/proc/%d/limits' % proc.pid).read_text()
                except FileNotFoundError:
                    applied_limit_text = None
                samples.write(json.dumps({"monotonic_s": time.monotonic(), "elapsed_s": time.monotonic()-started,
                                          "resource": memory, "sampled_descendant_rss_sum_bytes": rss,
                                          "root_process_limits_text": applied_limit_text,
                                          "owned_pid_starttimes": [[p, r["starttime_ticks"]] for p, r in tracked.items()]}) + "\n")
                samples.flush()
                if proc.poll() is not None:
                    break
                if "controller_gap" in memory or memory["effective_available_bytes"] < RESERVE:
                    record["stop_reason"] = "resource-reserve-stop"
                    break
                if time.monotonic() >= min(sup.budget.deadline, batch_deadline-2):
                    record["stop_reason"] = "external-command-cap"
                    break
                time.sleep(0.1)
    except BaseException as exc:
        record["exception"] = {"type": type(exc).__name__, "reason": str(exc)}
        record["stop_reason"] = record["stop_reason"] or "wrapper-exception"
    finally:
        if proc is not None:
            # Exactly one bounded absolute cleanup interval, never restarted.
            end = min(time.monotonic()+2, cleanup_deadline)
            cleanup_error = None
            try:
                if proc.poll() is None:
                    sup.cancel(proc, end)
                sup.reap_all(end)
            except (OSError, ValueError, RuntimeError) as exc:
                cleanup_error = str(exc)
                record["cleanup_error"] = cleanup_error
            record["returncode"] = proc.poll()
            record["cleanup"] = sup.summary()
            try:
                record["same_namespace_final"] = final_owned(tracked)
                safe = not any(r["state"] == "live" for r in record["same_namespace_final"])
            except (OSError, ValueError) as exc:
                safe = False
                record["final_scan_error"] = str(exc)
            record["cleanup_confirmed"] = safe and scan_error is None and cleanup_error is None and all(ap.cleanup_confirmed(r) for r in sup.reaped)
            if not record["cleanup_confirmed"]:
                record["stop_reason"] = record["stop_reason"] or "cleanup-incomplete"
        else:
            record["cleanup_confirmed"] = True
            record["cleanup"] = {"status": "not-started", "reaped": []}
        record.update(wall_s=time.monotonic()-started, sampled_descendant_rss_sum_peak_bytes=peak if sample_count else None,
                      sample_count=sample_count,
                      peak_single_process_rss_kb=time_peak(dest/"time.txt"), ownership_scan_error=scan_error,
                      rss_scope="sampled descendant sum; shared pages may double-count and short-lived processes may be missed")
        if proc is not None and step["phase"] == "attempt":
            try:
                record["raw_result"] = result_record(step, before_results, expected_tools, registered_tools)
                lift.require_finished_cleanup(record["raw_result"])
                if record["raw_result"]["outcome"] != "completed":
                    record["stop_reason"] = record["stop_reason"] or "actual-adapter-outcome-gap"
            except (ValueError, RuntimeError, OSError) as exc:
                record["result_gap"] = str(exc)
                record["stop_reason"] = record["stop_reason"] or "actual-result-or-cleanup-gap"
        record["wall_s"] = time.monotonic()-started
        record["wall_scope"] = "prelaunch/resource check through child exit, ownership cleanup and Result verification; final command JSON write belongs to batch wall"
        write(dest/"command.json", record)
    return record


def execute(plan, out, controlled=False, sampler=memory_helper.memory):
    validate_plan(plan, controlled)
    out.mkdir(parents=True, exist_ok=False)
    write(out/"frozen-plan.json", plan)
    started = time.monotonic()
    deadline = started + plan["batch_outer_cap_s"]
    records = []
    stopped = None
    try:
        for step in plan["steps"]:
            if stopped:
                records.append({"id": step["id"], "status": "not-started", "reason": stopped})
            else:
                env = dict(os.environ, PATH=plan["PATH"])
                if not controlled:
                    env["OSS_CAD_BIN"] = plan["OSS_CAD_BIN"]
                row = run_step(step, out/step["id"], env, deadline, sampler, None if controlled else plan)
                records.append(row)
                if row.get("stop_reason") or row.get("returncode") != 0 or not row.get("cleanup_confirmed"):
                    stopped = row.get("stop_reason") or "nonzero-return-or-unconfirmed-cleanup"
            write(out/"checkpoint.json", {"records": records, "wall_s": time.monotonic()-started,
                                          "remaining_outer_s": max(0,deadline-time.monotonic()), "stop_reason": stopped})
    except BaseException as exc:
        stopped = "wrapper-exception: " + type(exc).__name__ + ": " + str(exc)
        raise
    finally:
        write(out/"summary.json", {"records": records, "wall_s": time.monotonic()-started,
                                  "outer_cap_s": plan["batch_outer_cap_s"], "stop_reason": stopped,
                                  "scope": "controlled processes only" if controlled else "actual frozen selected commands; raw Result truth remains unchanged"})
    return records


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--runtime-root", required=True)
    p.add_argument("--evidence-bundle", required=True)
    p.add_argument("--plan", required=True)
    p.add_argument("--plan-sha256", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--execute", action="store_true")
    a = p.parse_args()
    if Path(a.runtime_root).resolve() != ROOT:
        p.error("runtime-root must be this executing checkout; no live-tree code mixing")
    memory_helper.configure(a.runtime_root, a.evidence_bundle)
    if sha(a.plan) != a.plan_sha256:
        p.error("frozen command plan bytes changed")
    plan = json.loads(Path(a.plan).read_text())
    validation = validate_plan(plan)
    if not a.execute:
        print(json.dumps(validation))
        return
    execute(plan, Path(a.out))


if __name__ == "__main__":
    main()
