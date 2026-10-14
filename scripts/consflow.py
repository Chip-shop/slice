#!/usr/bin/env python3
"""consflow.py -- the end-to-end ConsFlow driver: (I, h) -> elaboration -> O-hat
-> S-hat -> module-level formal checks -> one aggregated report per source intent.

GLUE ONLY. Stages 1-4 are the existing `veval transport ... --prove
--result-layout' call (exactly what `make run BENCH=<b> PROVE=1' issues); this
script names a run directory for it, optionally runs the matched BASELINE (the
same I attempted directly at the top, in-process, same engine, same budget,
through the tool's existing `--redeem' mechanism), and then JOINS the ledgers
the tool already writes into a per-intent report. It computes no new verdict.

    consflow run      --bench <b> [--run-id ID] [--prove-timeout S] [--prove-memory G] [--cores N]
                                  [--escalate sby] [--validate-premises] [--symeval]
    consflow baseline --bench <b> --run-id ID [--prove-timeout S] [--prove-memory G] [--cores N]
    consflow report   --bench <b> (--run-id ID | --log DIR --products DIR)
                                  [--baseline-log DIR] [--out-dir DIR] [--json]
    consflow all      --bench <b> [...]           # run + baseline + report

Run directories: experiment/log/runs/<ID>/<bench>[-baseline] and
experiment/Result/runs/<ID>/<bench>[-baseline], relative to this checkout.
VEVAL_EVAL_ROOT overrides the shared output root. Historical checkout/evaluation-root log/
and Result/ ledgers outside their runs/ subdirectories remain frozen; a report
over a frozen ledger requires --out-dir.

Status rule per source intent I (asserts only; counting law E5, one row per
property, never per landing):
  REFUTED                if any assert landing of I is `refuted'
  COVERED_CHECKS_PASSED  if none is refuted and >= 1 is `proved'
  INCONCLUSIVE           otherwise (unknown / bounded-clean / unsupported only,
                         or no assert landing at all)
Authored assumes (assumed at the boundary) are listed separately and never
given a status. Claim boundary: a passed local check is a NECESSARY condition
of I, never a proof of I.
"""
import argparse
import collections
import datetime
import json
import os
import re
import shlex
import statistics
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVAL_ROOT = Path(os.environ.get("VEVAL_EVAL_ROOT", str(ROOT / "experiment"))).expanduser()
VEVAL = ROOT / "build" / "veval"
# Documented tool defaults. Each run records the selected values in command.txt.
DEFAULT_TIMEOUT_S = 60
DEFAULT_MEMORY_GIB = 32
DEFAULT_CORES = 1

REFUTED = "REFUTED"
COVERED = "COVERED_CHECKS_PASSED"
INCONCLUSIVE = "INCONCLUSIVE"
STATUSES = (REFUTED, COVERED, INCONCLUSIVE)
DECIDED = ("proved", "refuted")

CLAIM_BOUNDARY = (
    "Claim boundary: a passed local check (m |= s_m) is a NECESSARY condition of "
    "the source intent I, never a proof of I -- for all m, m |= s_m does NOT "
    "imply h |= I, so COVERED_CHECKS_PASSED never reads as \"I proved\". A local "
    "refutation (m |/= s_m) licenses h |/= I only under correct propagation and "
    "valid assumptions (premise-faithfulness); a refutation whose premises are "
    "themselves refuted upstream (premise tier conditional-refuted) does not "
    "license it and is flagged per row.")

BASELINE_CAPTION = (
    "Baseline = the same I attempted DIRECTLY at the top instance, in-process, "
    "same engine (k-induction + BMC scout), at the budget printed next to the "
    "column (`direct' rows, from a redemption.jsonl). Where no direct attempt "
    "exists for an I, the column falls back to the top landing of the "
    "transported run (`fallback' rows) -- in the frozen E4 ledgers that landing "
    "was NOT attempted in-process by policy for most I (`not attempted: "
    "whole-design instance'), and where a verdict stands there it came from the "
    "sby ladder (--escalate sby), so a fallback row is the policy / sby-ladder "
    "result, not a direct attempt. A run made with this driver's `run' "
    "subcommand inherits the same policy unless the tool is told otherwise; "
    "`consflow baseline' is the direct attempt at the matched budget.")

BENCH_CAPTIONS = {
    "coral-npu": "top = RvvCore: one RVV vector core = one compute unit, not a chip",
    "PLENA_full": "top = plena: a full accelerator (chip boundary)",
    "tiny-tpu": "top = tpu: a small systolic unit",
}


# ---------------------------------------------------------------------------
# paths and the frozen-ledger guard
# ---------------------------------------------------------------------------
def rel(p):
    """Repository-relative rendering of a path when it lies inside ROOT."""
    p = Path(p)
    try:
        return str(p.resolve().relative_to(ROOT))
    except ValueError:
        return str(p)


def is_frozen(path):
    """Protect historical log/ and Result/ ledgers in either data location.

    Only their runs/ subdirectories are writable by this driver. Explicit
    paths outside the checkout and evaluation root retain their old behavior.
    """
    for base in (ROOT, EVAL_ROOT):
        try:
            parts = Path(path).resolve().relative_to(base.resolve()).parts
        except ValueError:
            continue
        if parts and parts[0] in ("log", "Result"):
            return not (len(parts) >= 2 and parts[1] == "runs")
    return False


def refuse_if_frozen(path, what):
    if is_frozen(path):
        sys.exit(f"consflow: refusing to write {what} into frozen ledger {rel(path)} "
                 f"(choose an external evaluation path, or explicit log/runs/<ID>/... / Result/runs/<ID>/...)")


def check_run_id(run_id):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", run_id) or ".." in run_id:
        sys.exit(f"consflow: bad --run-id {run_id!r} (letters, digits, . _ - only)")
    return run_id


def run_dirs(bench, run_id, suffix=""):
    log = EVAL_ROOT / "log" / "runs" / run_id / (bench + suffix)
    out = EVAL_ROOT / "Result" / "runs" / run_id / (bench + suffix)
    refuse_if_frozen(log, "the log")
    refuse_if_frozen(out, "the product")
    return log, out


def default_run_id():
    return datetime.datetime.now().strftime("e2e-%Y%m%d-%H%M%S")


# ---------------------------------------------------------------------------
# config.mk -- the Makefile's own variables, read the way make reads them
# ---------------------------------------------------------------------------
def parse_config_mk(path):
    """SPEC / TOP / INCLUDES / PRELUDE (and helpers such as RTL) from
    benchmark/<b>/config.mk: `:=', `=', `?=', `+=' assignments, backslash
    continuations, `#' comments, `$(VAR)' references. Recipe lines (tab) and
    rule lines are skipped -- they belong to make, not to the driver."""
    text = path.read_text()
    text = re.sub(r"\\\n[ \t]*", " ", text)
    vars_ = {}
    for line in text.splitlines():
        if line.startswith("\t"):
            continue
        line = line.split("#", 1)[0].rstrip()
        m = re.match(r"^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(:=|\?=|\+=|=)\s*(.*)$", line)
        if not m:
            continue
        name, op, val = m.groups()
        if op == "?=" and name in vars_:
            continue
        if op == "+=":
            val = (vars_.get(name, "") + " " + val).strip()
        vars_[name] = val.strip()

    def expand(s, depth=0):
        if depth > 16:
            return s
        return re.sub(r"\$\((\w+)\)", lambda mm: expand(vars_.get(mm.group(1), ""), depth + 1), s)

    return {k: expand(v).strip() for k, v in vars_.items()}


def git(*args):
    try:
        return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True,
                              check=False).stdout.strip()
    except OSError:
        return ""


# ---------------------------------------------------------------------------
# the tool invocation shared by `run' and `baseline'
# ---------------------------------------------------------------------------
def benchmark_inputs(args):
    """(spec, top, includes, prelude, netlist) for --bench, from config.mk;
    builds the tool, the netlist and the prelude when missing, through the
    repository's own recipes."""
    bench = args.bench
    bdir = ROOT / "benchmark" / bench
    cfg_path = bdir / "config.mk"
    if not cfg_path.is_file():
        sys.exit(f"consflow: no benchmark/{bench}/config.mk")
    cfg = parse_config_mk(cfg_path)
    spec = getattr(args, "spec", None) or cfg.get("SPEC", "")
    top = getattr(args, "top", None) or cfg.get("TOP", "")
    includes = shlex.split(cfg.get("INCLUDES", ""))
    defines = shlex.split(cfg.get("DEFINES", ""))
    prelude = cfg.get("PRELUDE", "")
    if not spec or not top:
        sys.exit(f"consflow: benchmark/{bench}/config.mk does not set SPEC and TOP")
    if not VEVAL.is_file():
        print("consflow: build/veval missing; running `make build'", flush=True)
        subprocess.run(["make", "build"], cwd=ROOT, check=True)
    netlist = bdir / "netlist" / "design.v"
    if not netlist.is_file():
        print(f"consflow: {rel(netlist)} missing; running benchmark/{bench}/rtl/netlist.sh", flush=True)
        subprocess.run([str(bdir / "rtl" / "netlist.sh")], cwd=ROOT, check=True)
        if not netlist.is_file():
            sys.exit(f"consflow: netlist.sh did not produce {rel(netlist)}")
    if prelude and not (ROOT / prelude).is_file():
        # The prelude is made by the benchmark's own rule in config.mk (PLENA
        # copies tl_pkg.svh beside the netlist); let make apply that rule.
        print(f"consflow: {prelude} missing; running `make BENCH={bench} {prelude}'", flush=True)
        subprocess.run(["make", f"BENCH={bench}", prelude], cwd=ROOT, check=True)
    return spec, top, includes, defines, prelude, netlist


def budgets_of(args):
    timeout_s = DEFAULT_TIMEOUT_S if args.prove_timeout is None else args.prove_timeout
    memory_gib = DEFAULT_MEMORY_GIB if args.prove_memory is None else args.prove_memory
    cores = DEFAULT_CORES if args.cores is None else args.cores
    if timeout_s < 1:
        sys.exit("consflow: --prove-timeout must be at least 1 second")
    if memory_gib < 1:
        sys.exit("consflow: --prove-memory must be at least 1 GiB")
    if cores < 1:
        sys.exit("consflow: --cores must be at least 1")
    return timeout_s, memory_gib, cores


def invoke_tool(args, stage, cmd, log_dir, out_dir, extra_record):
    """Write command.txt (command, revision, budgets), run the
    tool with its console saved beside the ledger, append the outcome."""
    timeout_s, memory_gib, cores = budgets_of(args)
    log_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)
    started = datetime.datetime.now().isoformat(timespec="seconds")
    record = [
        f"# consflow {stage} -- written before the tool started ({started})",
        f"stage: {stage}",
        f"bench: {args.bench}",
        f"run_id: {args.run_id}",
        f"cwd: {ROOT}",
        f"command: {shlex.join(cmd)}",
        f"git_head: {git('rev-parse', 'HEAD')}",
        f"git_dirty: {'yes' if git('status', '--porcelain').strip() else 'no'}",
        f"prove_timeout_s: {timeout_s}",
        f"prove_memory_gib: {memory_gib}",
        f"cores: {cores}",
        f"budget_enforcement: {os.environ.get('CONSFLOW_BUDGET_ENFORCEMENT', 'tool-cap-only')}",
        "scheduler: serial (requested cores are recorded but not exploited)",
        f"escalate: {'sby' if '--escalate' in cmd else 'none'}",
        f"validate_premises: {'yes' if '--validate-premises' in cmd else 'no'}",
        f"symeval: {'yes' if '--symeval' in cmd else 'no'}",
        *extra_record,
        f"started: {started}",
    ]
    (log_dir / "command.txt").write_text("\n".join(record) + "\n")
    print(f"consflow {stage}: log -> {rel(log_dir)}\nconsflow {stage}: out -> {rel(out_dir)}\n"
          f"consflow {stage}: {shlex.join(cmd)}", flush=True)
    if args.dry_run:
        return 0
    t0 = time.time()
    console = log_dir / "console.txt"
    with open(console, "w") as con:
        proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        for line in proc.stdout:
            con.write(line)
            if not args.quiet:
                sys.stdout.write(line)
        proc.wait()
    wall = time.time() - t0
    with open(log_dir / "command.txt", "a") as f:
        f.write(f"finished: {datetime.datetime.now().isoformat(timespec='seconds')}\n"
                f"exit_code: {proc.returncode}\nwall_s: {wall:.1f}\nconsole: {rel(console)}\n")
    print(f"consflow {stage}: tool exit {proc.returncode} after {wall:.0f} s", flush=True)
    return proc.returncode


# ---------------------------------------------------------------------------
# run -- stages 1-4 through the existing tool, into a named run directory
# ---------------------------------------------------------------------------
def cmd_run(args):
    spec, top, includes, defines, prelude, netlist = benchmark_inputs(args)
    args.run_id = check_run_id(args.run_id or default_run_id())
    log_dir, out_dir = run_dirs(args.bench, args.run_id)
    timeout_s, memory_gib, _ = budgets_of(args)
    cmd = [str(VEVAL), "transport"]
    if prelude:
        cmd.append(prelude)
    cmd += [spec, rel(netlist), "--top", top, "--verilog", *includes, *defines,
            "--out", rel(out_dir), "--result-layout", "--log", rel(log_dir),
            "--prove", "--prove-timeout", str(timeout_s), "--prove-memory", str(memory_gib)]
    if args.escalate:
        cmd += ["--escalate", args.escalate]
    if args.escalate_timeout is not None:
        cmd += ["--escalate-timeout", str(args.escalate_timeout)]
    if args.validate_premises:
        cmd.append("--validate-premises")
    if args.symeval:
        cmd.append("--symeval")
    return invoke_tool(args, "run", cmd, log_dir, out_dir,
                       [f"spec: {spec}", f"top: {top}", f"netlist: {rel(netlist)}"])


# ---------------------------------------------------------------------------
# baseline -- the same I attempted directly at the top, matched budget
# ---------------------------------------------------------------------------
def load_json(path, what):
    if not path.is_file():
        sys.exit(f"consflow: {what} missing: {rel(path)}")
    with open(path) as f:
        return json.load(f)


def top_instance(verdict_rows):
    """The shallowest instance in the ledger (unique), and its segment count."""
    instances = sorted({r["instance"] for r in verdict_rows}, key=lambda s: (s.count("."), s))
    if not instances:
        sys.exit("consflow: verdicts.json has no rows")
    top = instances[0]
    seg = top.count(".")
    ambiguous = sum(1 for i in instances if i.count(".") == seg) != 1
    return top, seg, ambiguous


def asserted_properties(verdict_rows):
    """Properties with >= 1 assert landing (a row whose status is not
    assume-only); the authored assumes are everything else."""
    by_prop = collections.defaultdict(list)
    for r in verdict_rows:
        by_prop[r["property"]].append(r)
    return sorted(p for p, rows in by_prop.items() if any(r["status"] != "assume-only" for r in rows))


def cmd_baseline(args):
    if not args.run_id:
        sys.exit("consflow baseline: --run-id ID is required (the run whose intents are the targets)")
    args.run_id = check_run_id(args.run_id)
    spec, top_mod, includes, defines, prelude, netlist = benchmark_inputs(args)
    log_dir, out_dir = run_dirs(args.bench, args.run_id, "-baseline")
    # Targets: every ASSERTED source intent, at the top instance. Taken from
    # the paired run's own ledger when it exists, else (read-only) from the
    # frozen E4 ledger of the benchmark, else from --targets-from.
    src = Path(args.targets_from) if args.targets_from else None
    if src is None:
        paired = run_dirs(args.bench, args.run_id)[0] / "verdicts.json"
        frozen = EVAL_ROOT / "log" / args.bench / "verdicts.json"
        src = paired if paired.is_file() else frozen
    rows = load_json(src if src.name == "verdicts.json" else src / "verdicts.json", "verdicts.json (targets source)")["verdicts"]
    top, _, ambiguous = top_instance(rows)
    if ambiguous:
        sys.exit(f"consflow baseline: top instance ambiguous in {rel(src)}")
    if not top.startswith(top_mod + "."):
        sys.exit(f"consflow baseline: top instance {top} is not below --top {top_mod}")
    props = asserted_properties(rows)
    log_dir.mkdir(parents=True, exist_ok=True)
    targets = log_dir / "targets.tsv"
    targets.write_text("# instance\tproperty\tclass\n" + "".join(f"{top}\t{p}\tbaseline\n" for p in props))
    timeout_s, memory_gib, _ = budgets_of(args)
    cmd = [str(VEVAL), "transport"]
    if prelude:
        cmd.append(prelude)
    # Same shape as scripts/run_redemption_chain.sh phase C. `--redeem' decides
    # ONLY the targets and attempts the whole-design instance in-process; the
    # redemption's memory valve is --redeem-shared-memory (RLIMIT_AS on the
    # context group and every attempt), so it is set to the same G as
    # --prove-memory to keep the budget matched.
    cmd += [spec, rel(netlist), "--top", top_mod, "--verilog", *includes, *defines,
            "--out", rel(out_dir), "--log", rel(log_dir),
            "--prove", "--prove-timeout", str(timeout_s), "--prove-memory", str(memory_gib),
            "--redeem", rel(targets), "--redeem-shared-memory", str(memory_gib)]
    return invoke_tool(args, "baseline", cmd, log_dir, out_dir,
                       [f"spec: {spec}", f"top: {top_mod}", f"netlist: {rel(netlist)}",
                        f"top_instance: {top}", f"targets: {rel(targets)}", f"targets_source: {rel(src)}",
                        f"target_count: {len(props)}", f"redeem_shared_memory_gib: {memory_gib}"])


# ---------------------------------------------------------------------------
# report -- the join
# ---------------------------------------------------------------------------
def read_command_txt(log_dir):
    p = log_dir / "command.txt"
    if not p.is_file():
        return {}
    out = {}
    for line in p.read_text().splitlines():
        if ":" in line and not line.startswith("#"):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip()
    return out


def index_products(products_dir):
    """instance -> product file, from each product's own `// instance:' header.
    Supports both layouts: `<dir>/products/*_spec.sv' (unified --result-layout)
    and the flat `<dir>/*_spec.sv' of the frozen Result/<bench>Spec dirs."""
    unified = products_dir / "products"
    pdir = unified if unified.is_dir() else products_dir
    layout = "unified (products/)" if unified.is_dir() else "flat (Result/<bench>Spec)"
    index = {}
    for f in sorted(pdir.glob("*_spec.sv")):
        with open(f) as fh:
            for _ in range(12):
                m = re.match(r"^//\s*instance:\s*(\S+)", fh.readline())
                if m:
                    index[m.group(1)] = f
                    break
    return index, layout


_label_cache = {}
LABEL_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_$]*)\s*:\s*(assert|assume)\s+property")


def find_label(spec_file, prop):
    """The property's short label as it appears in the product file:
    the `<label>: assert|assume property' line that follows `// from: <prop>',
    else the first line whose label equals the short name. Returns
    (label, line_number, kind) or (None, None, None)."""
    if spec_file not in _label_cache:
        _label_cache[spec_file] = spec_file.read_text().splitlines()
    lines = _label_cache[spec_file]
    short_name = prop.split(".", 1)[1] if "." in prop else prop
    for i, line in enumerate(lines):
        if line.strip() == f"// from: {prop}":
            for j in range(i + 1, min(i + 8, len(lines))):
                m = LABEL_RE.match(lines[j])
                if m:
                    return m.group(1), j + 1, m.group(2)
    for i, line in enumerate(lines):
        m = LABEL_RE.match(line)
        if m and m.group(1) == short_name:
            return m.group(1), i + 1, m.group(2)
    return None, None, None


def top_provenance(row):
    """How a top landing got its status, from the ledger's own detail string
    (same rule as artifact/baseline/baseline_table.py::top_provenance)."""
    d = row.get("detail", "")
    if d.startswith("not attempted: whole-design"):
        return "not attempted (policy)"
    if d.startswith("sby-"):
        return "sby ladder"
    if "attempted in-process" in d:
        return "in-process"
    if row["status"] == "unknown":
        if "memory" in d or "bad_alloc" in d:
            return "in-process memcap"
        if "timeout" in d:
            return "in-process timeout"
    return "in-process"


def reason_class(status, detail):
    """A short class for an undecided landing, from the ledger's own words."""
    d = detail or ""
    if status == "bounded-clean":
        m = re.search(r"k=(\d+)", d)
        return f"bounded-clean k={m.group(1)}" if m else "bounded-clean"
    if status == "unsupported":
        return "unsupported liveness" if "liveness" in d else "unsupported"
    if d.startswith("not attempted: whole-design"):
        return "not attempted: whole-design"
    if "not attempted in redemption: wall cap" in d:
        return "not attempted: wall cap"
    if "memory cap" in d or "bad_alloc" in d:
        m = re.search(r"memory cap (\d+)G", d)
        return f"memory cap {m.group(1)}G" if m else "memory cap"
    m = re.search(r"timeout (\d+)s", d)
    if m:
        return f"timeout {m.group(1)}s"
    if "unencodable" in d:
        return "unencodable"
    if d.startswith("not attempted"):
        return "not attempted: other"
    return f"{status}: other"


def ownership_path(rec):
    """The transport record rendered as the landing's ownership path. The
    record names signals as parent/child_port; the report's name/bound_to are
    derived from those (no C++ change)."""
    if rec is None:
        return None
    sigs = []
    for s in rec.get("signals", []):
        e = {"name": s.get("parent", ""), "bound_to": s.get("child_port") or None,
             "reached": s.get("reached"), "note": s.get("note", ""), "path": s.get("path", [])}
        if s.get("primary_reason_code"):
            e["reason_code"] = s["primary_reason_code"]
        if s.get("witness"):
            e["witness"] = s["witness"]
        sigs.append(e)
    return {"result": rec.get("result"), "route_depth": rec.get("route_depth"),
            "round_trip": rec.get("round_trip"), "assume_here": rec.get("assume_here"),
            "signals": sigs}


def trace_path(row):
    t = row.get("trace") or ""
    if not t:
        return None, False
    p = Path(t)
    if not p.is_absolute():
        p = ROOT / p
    return rel(p), p.exists()


def numeric_or_none(value):
    if isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def load_baseline_log(baseline_log, top, module_command):
    """Direct top attempts from <dir>/redemption.jsonl: property -> row, plus
    the budget(s) those rows record."""
    if baseline_log is None:
        return {}, None
    p = Path(baseline_log) / "redemption.jsonl"
    if not p.is_file():
        sys.exit(f"consflow: --baseline-log {rel(baseline_log)} has no redemption.jsonl")
    last = {}
    baseline = {}
    with p.open(newline="") as stream:
        receipt = stream.read()
    if receipt and not receipt.endswith("\n"):
        sys.exit(f"consflow: uncommitted streaming JSONL tail in {rel(p)}")
    for line in receipt.split("\n"):
        if not line.strip():
            continue
        r = json.loads(line)
        prop = r.get("property")
        if r.get("instance") != top or not prop:
            continue
        last[prop] = r
        if r.get("class") == "baseline":
            baseline[prop] = r
    direct = {prop: baseline.get(prop, row) for prop, row in last.items()}
    if not direct:
        return {}, {"log": rel(baseline_log),
                    "note": f"redemption.jsonl holds no attempt at the top instance {top}",
                    "class_used": [], "matches_module_budget": False}
    tos = [numeric_or_none(r.get("timeout_s")) for r in direct.values()]
    caps = [numeric_or_none(r.get("cap_gb")) for r in direct.values()]
    recorded = all(value is not None for value in tos + caps)
    timeout_values = sorted(set(tos)) if recorded else []
    cap_values = sorted(set(caps)) if recorded else []
    module_timeout = numeric_or_none(module_command.get("prove_timeout_s"))
    module_memory = numeric_or_none(module_command.get("prove_memory_gib"))
    matches = (recorded and len(timeout_values) == 1 and len(cap_values) == 1
               and module_timeout is not None and module_memory is not None
               and timeout_values[0] == module_timeout and cap_values[0] == module_memory)
    return direct, {
        "log": rel(baseline_log), "attempts": len(direct), "recorded": recorded,
        "timeout_s": (timeout_values[0] if len(timeout_values) == 1 else timeout_values) if recorded else None,
        "cap_gb": (cap_values[0] if len(cap_values) == 1 else cap_values) if recorded else None,
        "class_used": sorted({r.get("class") or "not recorded" for r in direct.values()}),
        "selection": "class=baseline preferred; otherwise last matching row",
        "matches_module_budget": matches,
        "module_budget": {"timeout_s": module_timeout, "cap_gb": module_memory},
        "command_txt": read_command_txt(Path(baseline_log)).get("command"),
    }


def per_landing_cost(rows):
    """Median seconds / max peak GiB when the ledger rows carry them; the E4
    production rows do not."""
    secs = []
    for row in rows:
        value = row.get("seconds")
        if not isinstance(value, (int, float)):
            value = row.get("wall_s")
        if isinstance(value, (int, float)):
            secs.append(value)
    mems = [r["peak_rss_kb"] / 1048576 for r in rows
            if isinstance(r.get("peak_rss_kb"), (int, float))]
    if not mems:
        mems = [r["peak_mem_gib"] for r in rows
                if isinstance(r.get("peak_mem_gib"), (int, float))]
    if not secs and not mems:
        return "not recorded"
    return {"attempts_with_cost": max(len(secs), len(mems)),
            "median_seconds": round(statistics.median(secs), 2) if secs else None,
            "max_peak_rss_gib": round(max(mems), 2) if mems else None}


def recorded_seconds(rows, key="seconds"):
    return sum(value for value in (numeric_or_none(row.get(key)) for row in rows)
               if value is not None)


def sby_seconds_by_side(log_dir, top):
    """Read the ladder's own per-cell wall records, split at the top."""
    result = {"top": 0.0, "below_top": 0.0, "cells": 0}
    for path in sorted((Path(log_dir) / "sby").glob("**/cell.json")):
        try:
            cell = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            continue
        instance = cell.get("request", {}).get("instance")
        seconds = numeric_or_none(cell.get("wall_total_s"))
        if seconds is None:
            seconds = recorded_seconds(cell.get("stages", []), "wall_s")
        if seconds is None or not instance:
            continue
        result["top" if instance == top else "below_top"] += seconds
        result["cells"] += 1
    return result


def premise_seconds_by_side(log_dir, top):
    """The validation ledger names the checked consumer instance."""
    path = Path(log_dir) / "premise_validation.json"
    result = {"top": 0.0, "below_top": 0.0, "obligations": 0}
    if not path.is_file():
        return result
    try:
        obligations = json.loads(path.read_text()).get("obligations", [])
    except (OSError, json.JSONDecodeError):
        return result
    for row in obligations:
        seconds = numeric_or_none(row.get("seconds"))
        instance = row.get("consumer")
        if seconds is None or not instance:
            continue
        result["top" if instance == top else "below_top"] += seconds
        result["obligations"] += 1
    return result


def time_accounting(log_dir, cmdrec, verdict_rows, top, direct):
    """Split serial wall time by the rule in SPEC-artifact-oneclick §9.

    The main command's wall time contains elaboration, transport and all of
    its proof work.  Removing its top-instance records leaves the ConsFlow
    side (including the unitemised elaboration/transport remainder).  Direct
    redemption records are a separate baseline command, so only their actual
    top attempts are charged to the baseline here.
    """
    run_verdicts = {"top": 0.0, "below_top": 0.0, "attempts": 0}
    for row in verdict_rows:
        seconds = numeric_or_none(row.get("seconds"))
        if seconds is None:
            seconds = numeric_or_none(row.get("wall_s"))
        if seconds is None:
            continue
        run_verdicts["top" if row.get("instance") == top else "below_top"] += seconds
        run_verdicts["attempts"] += 1
    sby = sby_seconds_by_side(log_dir, top)
    premise = premise_seconds_by_side(log_dir, top)
    run_wall = numeric_or_none(cmdrec.get("wall_s"))
    top_in_main = run_verdicts["top"] + sby["top"] + premise["top"]
    consflow = run_wall - top_in_main if run_wall is not None else None
    direct_seconds = recorded_seconds(direct.values())
    return {
        "consflow_seconds": round(consflow, 2) if consflow is not None else None,
        "baseline_seconds": round(top_in_main + direct_seconds, 2),
        "run_wall_seconds": run_wall,
        "components": {
            "run_verdicts_below_top_seconds": round(run_verdicts["below_top"], 2),
            "run_verdicts_top_seconds": round(run_verdicts["top"], 2),
            "sby_below_top_seconds": round(sby["below_top"], 2),
            "sby_top_seconds": round(sby["top"], 2),
            "premise_validation_below_top_seconds": round(premise["below_top"], 2),
            "premise_validation_top_seconds": round(premise["top"], 2),
            "baseline_direct_top_seconds": round(direct_seconds, 2),
            "sby_cells": sby["cells"],
            "premise_obligations": premise["obligations"],
        },
        "method": ("ConsFlow = main command wall minus every recorded top-instance "
                   "attempt; baseline = recorded top-instance attempts, including "
                   "direct redemption rows and sby cells"),
    }


def build_report(bench, log_dir, products_dir, baseline_log=None):
    verdict_doc = load_json(log_dir / "verdicts.json", "verdicts.json")
    if not isinstance(verdict_doc, dict) or "verdicts" not in verdict_doc:
        sys.exit(f"consflow: verdicts.json has no 'verdicts' key: {rel(log_dir / 'verdicts.json')}")
    verdict_rows = verdict_doc["verdicts"]
    transport = load_json(log_dir / "transport.json", "transport.json")
    have_discharge = (log_dir / "discharge.json").is_file()
    discharge = load_json(log_dir / "discharge.json", "discharge.json") if have_discharge \
        else {"discharge": [], "premise_tiers": [], "summary": {}}
    gaps = []
    if not have_discharge:
        gaps.append("discharge.json missing: premise tiers come from verdicts.json only")

    prod_index, layout = index_products(products_dir)
    if not prod_index:
        gaps.append(f"no product files found under {rel(products_dir)}")
    trans = {(r["property"], r["instance"]): r for r in transport.get("transports", [])}
    tiers = {(p["property"], p["instance"]): p.get("tier", "") for p in discharge.get("premise_tiers", [])}
    disch = {(d["property"], d["instance"]): d for d in discharge.get("discharge", [])}
    over_driven = collections.defaultdict(list)
    for e in transport.get("authored_assume_over_driven", []):
        over_driven[e["property"]].append({"instance": e["instance"], "signal": e.get("signal", "")})

    cmdrec = read_command_txt(log_dir)
    top, top_seg, ambiguous = top_instance(verdict_rows)
    if ambiguous:
        gaps.append("top instance ambiguous (several instances at the shallowest depth); using " + top)
    depth_of = lambda inst: inst.count(".") - top_seg
    direct, direct_budget = load_baseline_log(baseline_log, top, cmdrec)

    by_prop = collections.defaultdict(list)
    for r in verdict_rows:
        by_prop[r["property"]].append(r)
    # authored assume <=> the boundary product restates it as `assume property'
    # (fallback: every landing is assume-only)
    top_file = prod_index.get(top)

    def is_authored_assume(prop, rows):
        if top_file is not None:
            _, _, kind = find_label(top_file, prop)
            if kind is not None:
                return kind == "assume"
        return all(r["status"] == "assume-only" for r in rows)

    def landing(r):
        key = (r["property"], r["instance"])
        rec = trans.get(key)
        sf = prod_index.get(r["instance"])
        label = line = kind = None
        if sf is not None:
            label, line, kind = find_label(sf, r["property"])
        cex, cex_exists = trace_path(r)
        tier = r.get("premise_tier") or tiers.get(key, "") or None
        d = disch.get(key)
        L = {"instance": r["instance"], "module": rec.get("module") if rec else None,
             "depth": depth_of(r["instance"]), "verdict": r["status"], "detail": r.get("detail", ""),
             "engine": r.get("engine"), "escalated_from": r.get("escalated_from"),
             "premise_tier": tier,
             "premises_from": [{"instance": x["instance"], "status": x["status"]} for x in d["discharge"]] if d else [],
             "granted_over_driven": d.get("granted_over_driven") if d else None,
             "ownership_path": ownership_path(rec),
             "spec_file": rel(sf) if sf else None, "spec_label": label, "spec_line": line,
             "spec_kind": kind, "counterexample": cex, "counterexample_exists": cex_exists}
        if r["status"] not in DECIDED and r["status"] != "assume-only":
            L["reason"] = reason_class(r["status"], r.get("detail", ""))
        if isinstance(r.get("seconds"), (int, float)):
            L["seconds"] = r["seconds"]
        elif isinstance(r.get("wall_s"), (int, float)):
            L["seconds"] = r["wall_s"]
        if isinstance(r.get("peak_rss_kb"), (int, float)):
            L["peak_rss_gib"] = round(r["peak_rss_kb"] / 1048576, 2)
        elif isinstance(r.get("peak_mem_gib"), (int, float)):
            L["peak_rss_gib"] = r["peak_mem_gib"]
        return L

    def baseline_of(prop, assert_rows, lands):
        """The direct top attempt when the baseline log has one, else the top
        landing of the transported run (labelled as such), else none."""
        if prop in direct:
            r = direct[prop]
            b = {"source": "direct", "verdict": r["status"],
                 "provenance": "direct in-process attempt at the top",
                 "detail": r.get("detail", ""), "seconds": r.get("seconds"),
                 "peak_rss_gib": round(r["peak_rss_kb"] / 1048576, 2) if r.get("peak_rss_kb") else None,
                 "budget": {"timeout_s": r.get("timeout_s"), "cap_gb": r.get("cap_gb")},
                 "class": r.get("class")}
        else:
            top_rows = [r for r in assert_rows if r["instance"] == top]
            if top_rows:
                t = top_rows[0]
                b = {"source": "fallback", "verdict": t["status"],
                     "provenance": top_provenance(t),
                     "note": "top landing of the transported run, not a direct attempt",
                     "detail": t.get("detail", ""), "seconds": t.get("seconds", t.get("wall_s")),
                     "peak_rss_gib": (round(t["peak_rss_kb"] / 1048576, 2)
                                      if isinstance(t.get("peak_rss_kb"), (int, float)) else t.get("peak_mem_gib")),
                     "budget": None, "class": None}
            else:
                b = {"source": "none", "verdict": "no top landing", "provenance": "-", "detail": "",
                     "seconds": None, "peak_rss_gib": None, "budget": None, "class": None}
        if b["verdict"] not in DECIDED and b["verdict"] != "no top landing":
            b["reason"] = reason_class(b["verdict"], b["detail"])
        decided_below = [L["depth"] for L in lands if L["verdict"] in DECIDED and L["depth"] > 0]
        b["decided_at_top"] = b["verdict"] in DECIDED
        b["consflow_decides_below_top"] = bool(decided_below)
        b["decided_at_top_only"] = b["decided_at_top"] and not decided_below
        return b

    intents, assumes = [], []
    for prop in sorted(by_prop):
        rows = by_prop[prop]
        rows_sorted = sorted(rows, key=lambda r: (depth_of(r["instance"]), r["instance"]))
        if is_authored_assume(prop, rows):
            assumes.append({"property": prop,
                            "landings": [{"instance": r["instance"], "depth": depth_of(r["instance"]),
                                          "verdict": r["status"]} for r in rows_sorted],
                            "over_driven_at": over_driven.get(prop, [])})
            continue
        assert_rows = [r for r in rows_sorted if r["status"] != "assume-only"]
        lands = [landing(r) for r in assert_rows]
        counts = collections.Counter(L["verdict"] for L in lands)
        reasons = collections.Counter(L["reason"] for L in lands if "reason" in L)
        flags = []
        refuting = [L for L in lands if L["verdict"] == "refuted"]
        proved = [L for L in lands if L["verdict"] == "proved"]
        if refuting:
            status = REFUTED
            if proved:
                flags.append("split")
            if any((L["premise_tier"] or "") == "conditional-refuted" for L in refuting):
                flags.append("conditional-refuted-premises")
            if any(not L["counterexample_exists"] for L in refuting):
                flags.append("cex-missing")
        elif proved:
            status = COVERED
        else:
            status = INCONCLUSIVE
            if not lands:
                flags.append("no-assert-landing")
        relevant = refuting if status == REFUTED else proved if status == COVERED else lands
        if any((L["premise_tier"] or "").startswith("conditional-") for L in relevant):
            flags.append("conditional")
        if any(L["ownership_path"] is None for L in lands):
            flags.append("no-transport-record")
        if any(L["spec_label"] is None for L in lands):
            flags.append("spec-label-missing")
        baseline = baseline_of(prop, assert_rows, lands)
        # A decided baseline that contradicts the module-level status is a
        # finding to examine (isolation artefact, premise set, or bug), never
        # something the join resolves; it is flagged, not adjudicated.
        if baseline["verdict"] == "proved" and status == REFUTED:
            flags.append("baseline-proved-at-top-refuted-below")
        if baseline["verdict"] == "refuted" and status == COVERED:
            flags.append("baseline-refuted-at-top-covered-below")
        intents.append({
            "property": prop, "status": status, "flags": flags,
            "baseline": baseline,
            "landings": lands,
            "first_refuting": refuting[0] if refuting else None,
            "refuting_instances": [L["instance"] for L in refuting],
            "covered_instances": [L["instance"] for L in proved],
            "uncovered_instances": [{"instance": L["instance"], "verdict": L["verdict"], "reason": L.get("reason")}
                                    for L in lands if L["verdict"] not in DECIDED],
            "reasons": {"verdicts": dict(counts), "undecided": dict(reasons),
                        **({"no_assert_landing": "no assert landing (boundary-only sentence or every copy assumed)"} if not lands else {})},
        })
    for e in transport.get("excluded", []) or []:
        prop = e.get("property", str(e)) if isinstance(e, dict) else str(e)
        if prop in by_prop:
            continue
        intents.append({"property": prop, "status": INCONCLUSIVE, "flags": ["no-assert-landing", "excluded"],
                        "baseline": baseline_of(prop, [], []),
                        "landings": [], "first_refuting": None, "refuting_instances": [], "covered_instances": [],
                        "uncovered_instances": [], "reasons": {"verdicts": {}, "undecided": {},
                                                               "no_assert_landing": "excluded by transport: " + json.dumps(e)}})

    status_counts = collections.Counter(i["status"] for i in intents)
    bl = [i["baseline"] for i in intents]
    direct_rows = [b for b in bl if b["source"] == "direct"]
    baseline_block = {
        "source_counts": dict(collections.Counter(b["source"] for b in bl)),
        "direct_budget": direct_budget,
        "fallback_note": ("fallback rows are the top landing of the transported run (policy / sby ladder), not a direct attempt"
                          if any(b["source"] == "fallback" for b in bl) else None),
        "verdict_counts": dict(collections.Counter(b["verdict"] for b in bl)),
        "undecided_by_reason": {v: dict(collections.Counter(b.get("reason", "-") for b in bl if b["verdict"] == v))
                                for v in sorted({b["verdict"] for b in bl if not b["decided_at_top"]})},
        "fallback_provenance": dict(collections.Counter(b["provenance"] for b in bl if b["source"] == "fallback")),
        "decided_at_top": sum(1 for b in bl if b["decided_at_top"]),
        "undecided_at_top": sum(1 for b in bl if not b["decided_at_top"]),
        "undecided_to": {s: sum(1 for i in intents if not i["baseline"]["decided_at_top"] and i["status"] == s) for s in STATUSES},
        "decided_at_top_only": sum(1 for b in bl if b["decided_at_top_only"]),
        "decided_at_top_and_below": sum(1 for b in bl if b["decided_at_top"] and b["consflow_decides_below_top"]),
        "matched": dict(collections.Counter(f"baseline {i['baseline']['verdict']} -> {i['status']}" for i in intents)),
        "cost": {
            "baseline_direct": ({"attempts": len(direct_rows),
                                 "median_seconds": round(statistics.median([b["seconds"] for b in direct_rows if b["seconds"] is not None]), 2)
                                 if any(b["seconds"] is not None for b in direct_rows) else None,
                                 "max_peak_rss_gib": max((b["peak_rss_gib"] for b in direct_rows if b["peak_rss_gib"] is not None), default=None)}
                                if direct_rows else "not recorded (no direct attempt)"),
            "module_level": per_landing_cost([r for r in verdict_rows if r["status"] != "assume-only" and r["instance"] != top]),
        },
    }
    accounting = time_accounting(log_dir, cmdrec, verdict_rows, top, direct)

    budgets = {"prove_timeout_s": cmdrec.get("prove_timeout_s"), "prove_memory_gib": cmdrec.get("prove_memory_gib"),
               "cores": cmdrec.get("cores"), "enforced_by": cmdrec.get("budget_enforcement"),
               "scheduler": cmdrec.get("scheduler"), "escalate": cmdrec.get("escalate"),
               "recorded_in": rel(log_dir / "command.txt") if cmdrec else None}
    if not cmdrec:
        budgets["note"] = "no command.txt in this ledger; budget not recorded"
    landing_counts = collections.Counter(r["status"] for r in verdict_rows)
    summary = {
        "benchmark": bench, "top_instance": top,
        "caption": BENCH_CAPTIONS.get(bench, f"top = {top}"),
        "claim_boundary": CLAIM_BOUNDARY, "baseline_caption": BASELINE_CAPTION,
        "source_intents_asserted": len(intents), "authored_assumes": len(assumes),
        "status_counts": {s: status_counts.get(s, 0) for s in STATUSES},
        "flag_counts": dict(collections.Counter(f for i in intents for f in i["flags"])),
        "baseline": baseline_block,
        "time_accounting": accounting,
        "landings": {"total_rows": len(verdict_rows), "assert_landings": sum(v for k, v in landing_counts.items() if k != "assume-only"),
                     "assume_only_rows": landing_counts.get("assume-only", 0), "by_verdict": dict(landing_counts)},
        "budgets": budgets,
        "binary": {"git_head": cmdrec.get("git_head"), "git_dirty": cmdrec.get("git_dirty"),
                   "report_time_git_head": git("rev-parse", "HEAD")},
        "sources": {"verdicts": rel(log_dir / "verdicts.json"), "transport": rel(log_dir / "transport.json"),
                    "discharge": rel(log_dir / "discharge.json"), "products": rel(products_dir), "product_layout": layout,
                    "cex_dir": rel(log_dir / "cex"), "baseline_log": rel(baseline_log) if baseline_log else None},
        "discharge_summary": discharge.get("summary", {}),
        "gaps": gaps + ["transport record names signals parent/child_port; name/bound_to in ownership_path are derived from them"]
                + (["module-level rows carry no per-landing seconds / peak RSS (E4 verdicts.json schema); cost row says not recorded"]
                   if baseline_block["cost"]["module_level"] == "not recorded" else []),
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    return {"summary": summary, "intents": intents, "authored_assumes": assumes}


# ---------------------------------------------------------------------------
# report.md
# ---------------------------------------------------------------------------
def short(prop):
    return prop.split(".", 1)[1] if "." in prop else prop


def md_escape(s):
    return str(s).replace("|", "\\|").replace("\n", " ")


def fmt_budget(b):
    if not b or "attempts" not in b or not b.get("recorded"):
        return "budget not recorded"
    return f"timeout {b['timeout_s']} s / memory cap {b['cap_gb']} GiB"


def report_budget_text(b):
    timeout_s = b.get("prove_timeout_s")
    memory_gib = b.get("prove_memory_gib")
    cores = b.get("cores")
    if timeout_s in (None, "") or memory_gib in (None, "") or cores in (None, ""):
        return "budget not recorded"
    text = f"{timeout_s} s / {memory_gib} GiB / {cores} cores"
    enforced_by = b.get("enforced_by")
    if enforced_by:
        text += f"; enforced by {enforced_by}"
    if str(cores) != "1":
        text += "; driver attempts remain serial"
    return text


def add_table_budget(out, budget):
    out.append(f"> budget: {report_budget_text(budget)}")
    out.append("")


def label_or_dash(label):
    return label if label is not None else "-"


def render_md(rep):
    S = rep["summary"]
    B = S["baseline"]
    o = []
    o.append(f"# ConsFlow end-to-end report -- {S['benchmark']}")
    o.append("")
    o.append(f"Generated {S['generated']} by scripts/consflow.py (a JOIN of the ledgers below; no new verdict).")
    o.append("")
    o.append(f"- benchmark: **{S['benchmark']}** -- {S['caption']}; top instance `{S['top_instance']}` (depth 0)")
    o.append(f"- sources: `{S['sources']['verdicts']}`, `{S['sources']['transport']}`, `{S['sources']['discharge']}`, "
             f"products `{S['sources']['products']}` ({S['sources']['product_layout']}), cex `{S['sources']['cex_dir']}`"
             + (f", baseline `{S['sources']['baseline_log']}`" if S["sources"]["baseline_log"] else ", baseline: no direct-attempt log given"))
    b = S["budgets"]
    o.append(f"- module-level budget: {report_budget_text(b)}, escalate {b.get('escalate') or 'not recorded'}"
             + (f" ({b['note']})" if b.get("note") else f" (from `{b['recorded_in']}`)"))
    db = B["direct_budget"]
    if db and "attempts" in db:
        classes = ", ".join(db.get("class_used", [])) or "not recorded"
        o.append(f"- baseline (direct top attempts) budget: **{fmt_budget(db)}**, {db['attempts']} attempts from `{db['log']}`; selected class {classes}")
    elif db:
        o.append(f"- baseline log `{db['log']}`: {db['note']}")
    if db and db.get("matches_module_budget") is False:
        o.append("- baseline budget differs from the module-level budget — not a matched comparison")
    bi = S["binary"]
    o.append(f"- binary: git HEAD {bi.get('git_head') or 'not recorded'}"
             + (f" (dirty: {bi['git_dirty']})" if bi.get("git_dirty") else "")
             + f"; repository HEAD at report time {bi.get('report_time_git_head')}")
    o.append("")
    o.append(f"> {S['claim_boundary']}")
    o.append("")
    o.append("## Summary (one row per source intent I; asserts only; counting law E5)")
    o.append("")
    add_table_budget(o, b)
    o.append("| status | count |")
    o.append("|---|---:|")
    for s in STATUSES:
        o.append(f"| {s} | {S['status_counts'][s]} |")
    o.append(f"| **asserted source intents** | **{S['source_intents_asserted']}** |")
    o.append(f"| authored assumes (trusted environment, no status) | {S['authored_assumes']} |")
    L = S["landings"]
    o.append(f"| landings (rows in verdicts.json) | {L['total_rows']} = {L['assert_landings']} assert + {L['assume_only_rows']} assume-only |")
    o.append("")
    if S["flag_counts"]:
        o.append("flags: " + ", ".join(f"{k} {v}" for k, v in sorted(S["flag_counts"].items())))
        o.append("")
    o.append("## Baseline (I attempted directly at the top) vs ConsFlow status")
    o.append("")
    o.append(f"> {S['baseline_caption']}")
    o.append("")
    src = B["source_counts"]
    o.append(f"Baseline column sources: direct {src.get('direct', 0)}"
             + (f" (**{fmt_budget(db)}**, `{db['log']}`)" if db and "attempts" in db else "")
             + f", fallback {src.get('fallback', 0)}"
             + (f" ({', '.join(f'{k} {v}' for k, v in sorted(B['fallback_provenance'].items()))})" if B["fallback_provenance"] else "")
             + f", none {src.get('none', 0)}.")
    o.append("")
    add_table_budget(o, b)
    o.append("| baseline verdict at top | count | by reason |")
    o.append("|---|---:|---|")
    for v, n in sorted(B["verdict_counts"].items()):
        reasons = ", ".join(f"{k} {c}" for k, c in sorted(B["undecided_by_reason"].get(v, {}).items())) or "-"
        o.append(f"| {v} | {n} | {reasons} |")
    o.append("")
    add_table_budget(o, b)
    o.append("| measure | count |")
    o.append("|---|---:|")
    o.append(f"| baseline decided at top (proved/refuted) | {B['decided_at_top']} |")
    o.append(f"| baseline undecided at top | {B['undecided_at_top']} |")
    for s in STATUSES:
        o.append(f"| baseline undecided -> {s} | {B['undecided_to'][s]} |")
    o.append(f"| baseline decided at top only (no decided landing below) | {B['decided_at_top_only']} |")
    o.append(f"| baseline decided at top and ConsFlow also decides below | {B['decided_at_top_and_below']} |")
    o.append("")
    add_table_budget(o, b)
    o.append("| baseline verdict -> ConsFlow status | count |")
    o.append("|---|---:|")
    for k, v in sorted(B["matched"].items()):
        o.append(f"| {k} | {v} |")
    o.append("")
    c = B["cost"]
    add_table_budget(o, b)
    o.append("| cost | attempts | median seconds | max peak RSS (GiB) |")
    o.append("|---|---:|---:|---:|")
    cb = c["baseline_direct"]
    if isinstance(cb, dict):
        o.append(f"| baseline direct top attempts ({fmt_budget(db)}) | {cb['attempts']} | {cb['median_seconds']} | {cb['max_peak_rss_gib']} |")
    else:
        o.append(f"| baseline direct top attempts | {cb} | | |")
    cm = c["module_level"]
    if isinstance(cm, dict):
        o.append(f"| module-level landings below the top | {cm['attempts_with_cost']} | {cm['median_seconds']} | {cm['max_peak_rss_gib']} |")
    else:
        o.append(f"| module-level landings below the top | {cm} | not recorded | not recorded |")
    o.append("")

    T = S["time_accounting"]
    TC = T["components"]
    o.append("## Time accounting")
    o.append("")
    o.append("Top-instance work is baseline time and is not charged to ConsFlow. "
             "The ConsFlow figure is the main command wall time after removing "
             "recorded top-instance work; it therefore retains elaboration and transport.")
    o.append("")
    o.append("| side | seconds | includes |")
    o.append("|---|---:|---|")
    o.append(f"| ConsFlow | {T['consflow_seconds'] if T['consflow_seconds'] is not None else 'not recorded'} | "
             "elaboration + transport + below-top checks, premise validation and sby stages |")
    o.append(f"| Baseline | {T['baseline_seconds']} | top in-process checks, top premise validation, top sby stages, direct baseline attempts |")
    o.append("")
    o.append("| measured component | seconds |")
    o.append("|---|---:|")
    o.append(f"| main command wall | {T['run_wall_seconds'] if T['run_wall_seconds'] is not None else 'not recorded'} |")
    for name in ("run_verdicts_below_top_seconds", "run_verdicts_top_seconds",
                 "premise_validation_below_top_seconds", "premise_validation_top_seconds",
                 "sby_below_top_seconds", "sby_top_seconds",
                 "baseline_direct_top_seconds"):
        o.append(f"| {name.replace('_', ' ')} | {TC[name]} |")
    o.append("")

    def landing_cell(Lx):
        op = Lx["ownership_path"]
        own = f"{op['result']}/rd{op['route_depth']}/{'rt' if op['round_trip'] else 'no-rt'}" if op else "no record"
        spec = f"`{Lx['spec_file']}:{Lx['spec_line']}`" if Lx["spec_file"] and Lx["spec_line"] else (f"`{Lx['spec_file']}` (label not found)" if Lx["spec_file"] else "no product")
        return own, spec

    def base_cell(i):
        x = i["baseline"]
        if x["source"] == "direct":
            attempted = x.get("seconds") is not None and not (x.get("reason") or "").startswith("not attempted")
            cost = f", {x['seconds']} s / {x['peak_rss_gib']} GiB" if attempted else ""
            return f"{x['verdict']} (direct{cost})" + (f" [{x['reason']}]" if x.get("reason") else "")
        if x["source"] == "fallback":
            return f"{x['verdict']} (fallback: {x['provenance']})"
        return "no top landing"

    for s in STATUSES:
        rows = [i for i in rep["intents"] if i["status"] == s]
        o.append(f"## {s} ({len(rows)})")
        o.append("")
        if s == REFUTED:
            o.append("Each row: the first (shallowest) refuting landing; all refuting instances follow. "
                     "`split` = also proved at another instance (listed, never hidden). "
                     "`conditional-refuted-premises` = the premises of that refutation are themselves refuted upstream -- does not license h |/= I.")
            o.append("")
            add_table_budget(o, b)
            o.append("| I | baseline (top) | landings (verdicts) | first refuting: instance (depth) | tier | ownership | spec file:line (label) | counterexample | flags |")
            o.append("|---|---|---|---|---|---|---|---|---|")
            for i in rows:
                f = i["first_refuting"]
                own, spec = landing_cell(f)
                cex = f"`{f['counterexample']}`" + ("" if f["counterexample_exists"] else " (MISSING)") if f["counterexample"] else "none recorded"
                vc = ", ".join(f"{k} {v}" for k, v in sorted(i["reasons"]["verdicts"].items()))
                o.append(f"| {short(i['property'])} | {base_cell(i)} | {vc} | `{f['instance']}` ({f['depth']}) | {f['premise_tier'] or '-'} | {own} | {spec} ({label_or_dash(f['spec_label'])}) | {cex} | {', '.join(i['flags']) or '-'} |")
            o.append("")
            o.append("Refuting instances per I:")
            o.append("")
            for i in rows:
                for Lx in i["landings"]:
                    if Lx["verdict"] != "refuted":
                        continue
                    pf = "; ".join(f"{p['instance']}={p['status']}" for p in Lx["premises_from"]) or "-"
                    o.append(f"- {short(i['property'])} @ `{Lx['instance']}` (depth {Lx['depth']}, {Lx['module'] or '?'}): tier {Lx['premise_tier'] or '-'}"
                             f"; premises discharged at: {pf}; cex `{Lx['counterexample'] or 'none'}`"
                             + ("" if Lx["counterexample_exists"] or not Lx["counterexample"] else " (MISSING)")
                             + f"; detail: {md_escape(Lx['detail'])}")
                if i["covered_instances"]:
                    o.append(f"  - split: also proved at {', '.join('`' + c + '`' for c in i['covered_instances'])}")
            o.append("")
        elif s == COVERED:
            o.append("No landing refuted and >= 1 landing proved. The proved local checks are necessary conditions of I; "
                     "they do not prove I. `conditional` = a covering proof rests on premises that are conditional-* "
                     "(the discharging instance and its status are named per landing in report.json).")
            o.append("")
            add_table_budget(o, b)
            o.append("| I | baseline (top) | covered (proved) instances (depth) | tier(s) | uncovered instances: reason | shallowest proved: ownership | spec file:line (label) | flags |")
            o.append("|---|---|---|---|---|---|---|---|")
            for i in rows:
                pr = [Lx for Lx in i["landings"] if Lx["verdict"] == "proved"]
                own, spec = landing_cell(pr[0])
                cov = ", ".join(f"`{Lx['instance']}` ({Lx['depth']})" for Lx in pr)
                tiers = ", ".join(sorted({Lx["premise_tier"] or "-" for Lx in pr}))
                unc = "; ".join(f"`{u['instance']}`: {u['reason']}" for u in i["uncovered_instances"]) or "-"
                o.append(f"| {short(i['property'])} | {base_cell(i)} | {cov} | {tiers} | {unc} | {own} | {spec} ({label_or_dash(pr[0]['spec_label'])}) | {', '.join(i['flags']) or '-'} |")
            o.append("")
        else:
            o.append("No refutation and no proof. Reasons are the ledger's own words per landing.")
            o.append("")
            add_table_budget(o, b)
            o.append("| I | baseline (top) | landings: instance (depth) = reason | ownership (shallowest) | spec file:line (label) | flags |")
            o.append("|---|---|---|---|---|---|")
            for i in rows:
                if not i["landings"]:
                    o.append(f"| {short(i['property'])} | {base_cell(i)} | {i['reasons'].get('no_assert_landing')} | - | - | {', '.join(i['flags']) or '-'} |")
                    continue
                own, spec = landing_cell(i["landings"][0])
                rs = "; ".join(f"`{Lx['instance']}` ({Lx['depth']}) = {Lx.get('reason')}" for Lx in i["landings"])
                o.append(f"| {short(i['property'])} | {base_cell(i)} | {rs} | {own} | {spec} ({label_or_dash(i['landings'][0]['spec_label'])}) | {', '.join(i['flags']) or '-'} |")
            o.append("")
    o.append(f"## Authored assumes ({len(rep['authored_assumes'])}) -- trusted environment, no status")
    o.append("")
    add_table_budget(o, b)
    o.append("| assume | copies (instance = row status) | over-driven at |")
    o.append("|---|---|---|")
    for a in rep["authored_assumes"]:
        copies = ", ".join(f"`{c['instance']}`={c['verdict']}" for c in a["landings"])
        od = ", ".join(f"`{x['instance']}` ({x['signal']})" for x in a["over_driven_at"]) or "-"
        o.append(f"| {short(a['property'])} | {copies} | {od} |")
    o.append("")
    o.append("## Gaps named by the join")
    o.append("")
    for g in S["gaps"]:
        o.append(f"- {g}")
    o.append("")
    o.append(f"> {S['claim_boundary']}")
    o.append("")
    return "\n".join(o)


def cmd_report(args):
    bench = args.bench
    baseline_log = Path(args.baseline_log) if getattr(args, "baseline_log", None) else None
    if args.run_id:
        log_dir, products_dir = run_dirs(bench, check_run_id(args.run_id))
        if baseline_log is None:
            cand = run_dirs(bench, args.run_id, "-baseline")[0]
            if (cand / "redemption.jsonl").is_file():
                baseline_log = cand
    elif args.log and args.products:
        log_dir, products_dir = Path(args.log), Path(args.products)
    else:
        sys.exit("consflow report: give --run-id ID, or --log DIR and --products DIR")
    if not log_dir.is_dir():
        sys.exit(f"consflow: no ledger at {rel(log_dir)}")
    if not products_dir.is_dir():
        sys.exit(f"consflow: no products at {rel(products_dir)}")
    out_dir = Path(args.out_dir) if args.out_dir else log_dir
    if is_frozen(out_dir):
        sys.exit(f"consflow: {rel(out_dir)} is a frozen ledger; pass --out-dir DIR for the report "
                 "(a report over a frozen ledger never writes into it)")
    rep = build_report(bench, log_dir, products_dir, baseline_log)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.json").write_text(json.dumps(rep, indent=1) + "\n")
    md = render_md(rep)
    (out_dir / "report.md").write_text(md)
    if args.json:
        print(json.dumps(rep["summary"], indent=1))
    else:
        print(md.split("\n## " + REFUTED)[0])   # the summary block of report.md
        print(f"consflow: wrote {rel(out_dir / 'report.json')} and {rel(out_dir / 'report.md')}")
    return 0


# ---------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(prog="consflow", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def add_common(p):
        p.add_argument("--bench", required=True, help="folder under benchmark/")
        p.add_argument("--run-id", help="run directory id (default e2e-<YYYYMMDD-HHMMSS>)")
        p.add_argument("--prove-timeout", type=int, help=f"seconds per attempt (default {DEFAULT_TIMEOUT_S})")
        p.add_argument("--prove-memory", type=int, help=f"GiB per attempt (default {DEFAULT_MEMORY_GIB})")
        p.add_argument("--cores", type=int, help=f"CPU budget to record (attempts remain serial; default {DEFAULT_CORES})")
        p.add_argument("--spec", help="override SPEC from config.mk (nested boundaries)")
        p.add_argument("--top", help="override TOP from config.mk")
        p.add_argument("--dry-run", action="store_true", help="write command.txt, do not run the tool")
        p.add_argument("--quiet", action="store_true", help="do not echo the tool's console (it is always saved)")

    def add_run_opts(p):
        p.add_argument("--escalate", choices=["sby"], help="hand unknown landings to the sby ladder")
        p.add_argument("--escalate-timeout", type=int, help="seconds per sby ladder stage (default: the tool's documented value)")
        p.add_argument("--validate-premises", action="store_true")
        p.add_argument("--symeval", action="store_true")

    pr = sub.add_parser("run", help="stages 1-4 into experiment/log/runs/<ID>/<bench> (VEVAL_EVAL_ROOT overrides)")
    add_common(pr)
    add_run_opts(pr)
    pb = sub.add_parser("baseline", help="the same I attempted directly at the top (--redeem), matched budget")
    add_common(pb)
    pb.add_argument("--targets-from", help="ledger dir or verdicts.json naming the asserted intents (default: the paired run, else experiment/log/<bench>)")
    pp = sub.add_parser("report", help="join the ledgers into report.json / report.md")
    pp.add_argument("--bench", required=True)
    pp.add_argument("--run-id")
    pp.add_argument("--log", help="ledger directory (verdicts/transport/discharge.json)")
    pp.add_argument("--products", help="product directory (unified products/ or flat *_spec.sv)")
    pp.add_argument("--baseline-log", help="directory holding redemption.jsonl of direct top attempts (default: experiment/log/runs/<ID>/<bench>-baseline)")
    pp.add_argument("--out-dir", help="where report.json/report.md go (default: the log dir; required for a frozen ledger)")
    pp.add_argument("--json", action="store_true", help="print the summary block as JSON")
    pa = sub.add_parser("all", help="run, then baseline, then report")
    add_common(pa)
    add_run_opts(pa)
    pa.add_argument("--skip-baseline", action="store_true")
    pa.add_argument("--json", action="store_true")

    args = ap.parse_args(argv)
    if args.cmd in ("run", "baseline", "all"):
        budgets_of(args)
        if getattr(args, "escalate_timeout", None) is not None and args.escalate_timeout < 1:
            sys.exit("consflow: --escalate-timeout must be at least 1 second")
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "baseline":
        return cmd_baseline(args)
    if args.cmd == "report":
        return cmd_report(args)
    if args.cmd == "all":
        args.run_id = check_run_id(args.run_id or default_run_id())
        rc = cmd_run(args)
        if rc != 0:
            print(f"consflow: run exited {rc}; continuing with what the ledger holds", flush=True)
        log_dir, _ = run_dirs(args.bench, args.run_id)
        if not (log_dir / "verdicts.json").is_file():
            sys.exit(f"consflow: no verdicts.json in {rel(log_dir)}; nothing to report (exit {rc})")
        rc_b = 0
        if not args.skip_baseline:
            args.targets_from = None
            rc_b = cmd_baseline(args)
            if rc_b != 0:
                print(f"consflow: baseline exited {rc_b}; reporting what its ledger holds", flush=True)
        args.log = args.products = args.out_dir = args.baseline_log = None
        rc_r = cmd_report(args)
        return rc or rc_b or rc_r
    return 2


if __name__ == "__main__":
    sys.exit(main())
