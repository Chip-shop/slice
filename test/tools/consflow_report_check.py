#!/usr/bin/env python3
"""Known answers for the end-to-end driver's `report' stage (scripts/consflow.py).

Runs `consflow report' over the FROZEN tiny-tpu ledger (log/tiny-tpu +
Result/tiny-tpuSpec, read-only) into a temporary directory and pins:

  - the three statuses partition the asserted properties: every property with
    >= 1 assert landing has exactly one status, and the status counts sum to
    that count (E5: one row per property, never per landing);
  - assume-only is never counted: no landing in any status row is assume-only,
    every authored assume is outside the status sections, and the report's
    asserted + assumed counts equal the ledger's property count;
  - every REFUTED row's counterexample path exists (vacuous on tiny-tpu, which
    has no refutation -- the rule is exercised on a synthetic ledger below);
  - every landing's spec_file exists and holds its label at the recorded line;
  - a direct-attempt baseline (redemption.jsonl) is joined per I with its own
    budget, and an I without one falls back to the top landing, labelled;
  - the frozen ledger and product directories are byte-for-byte untouched, and
    `report' REFUSES to write into them without --out-dir.

The status rule itself is pinned on a small synthetic ledger (every status,
split verdicts, a conditional-refuted refutation, a missing cex) so the
refutation branches are exercised even though tiny-tpu never refutes.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DRIVER = ROOT / "scripts" / "consflow.py"
LOG = ROOT / "log" / "tiny-tpu"
PRODUCTS = ROOT / "Result" / "tiny-tpuSpec"
EXPECTED = {"REFUTED": 0, "COVERED_CHECKS_PASSED": 10, "INCONCLUSIVE": 11}
EXPECTED_ASSERTED, EXPECTED_ASSUMES = 21, 12

def scratch_dir():
    base = os.environ.get("CONSFLOW_CHECK_TMP")
    if base:
        return Path(tempfile.mkdtemp(prefix="consflow-check-", dir=base))
    return Path(tempfile.mkdtemp(prefix="consflow-check-"))


def snapshot(d):
    out = {}
    for p in sorted(d.rglob("*")):
        if p.is_file():
            st = p.stat()
            out[str(p)] = (st.st_size, st.st_mtime_ns)
    return out


def run(args, expect_rc=0):
    r = subprocess.run([sys.executable, str(DRIVER), *args], cwd=ROOT, capture_output=True, text=True)
    if r.returncode != expect_rc:
        sys.exit(f"consflow {' '.join(args)}: exit {r.returncode}, expected {expect_rc}\n{r.stdout}\n{r.stderr}")
    return r


def check(cond, msg):
    if not cond:
        sys.exit("FAIL: " + msg)


def check_frozen_inputs():
    check(LOG.is_dir() and PRODUCTS.is_dir(), "missing frozen tiny-tpu ledger/products")


def check_frozen_report(tmp):
    before_log, before_prod = snapshot(LOG), snapshot(PRODUCTS)
    out = tmp / "tiny-tpu-report"
    # Refusal: a report over a frozen ledger without --out-dir must not run.
    r = run(["report", "--bench", "tiny-tpu", "--log", str(LOG), "--products", str(PRODUCTS)], expect_rc=1)
    check("frozen" in (r.stderr + r.stdout), "refusal message names the frozen ledger")
    run(["report", "--bench", "tiny-tpu", "--log", str(LOG), "--products", str(PRODUCTS), "--out-dir", str(out)])
    check(snapshot(LOG) == before_log and snapshot(PRODUCTS) == before_prod, "frozen ledger untouched")
    check(not (LOG / "report.json").exists() and not (LOG / "report.md").exists(), "nothing written into log/tiny-tpu")
    rep = json.load(open(out / "report.json"))
    md = (out / "report.md").read_text()
    S = rep["summary"]

    verdicts = json.load(open(LOG / "verdicts.json"))["verdicts"]
    props = {}
    for row in verdicts:
        props.setdefault(row["property"], []).append(row["status"])
    asserted = {p for p, sts in props.items() if any(s != "assume-only" for s in sts)}
    assumed = set(props) - asserted

    statuses = {i["property"]: i["status"] for i in rep["intents"]}
    check(set(statuses) == asserted, "status rows are exactly the asserted properties")
    check(len(rep["intents"]) == len(statuses), "one row per property")
    check(S["status_counts"] == EXPECTED, f"tiny-tpu status counts {S['status_counts']} != {EXPECTED}")
    check(sum(S["status_counts"].values()) == S["source_intents_asserted"] == EXPECTED_ASSERTED, "counts sum to the I count")
    check({a["property"] for a in rep["authored_assumes"]} == assumed, "authored assumes are the all-assume-only properties")
    check(S["authored_assumes"] == EXPECTED_ASSUMES and len(props) == EXPECTED_ASSERTED + EXPECTED_ASSUMES, "asserted + assumed = ledger properties")
    for i in rep["intents"]:
        check(all(L["verdict"] != "assume-only" for L in i["landings"]), f"{i['property']}: assume-only landing counted")
        check(i["status"] in EXPECTED, f"{i['property']}: unknown status")
        if i["status"] == "REFUTED":
            for L in i["landings"]:
                if L["verdict"] == "refuted":
                    check(L["counterexample"] and L["counterexample_exists"], f"{i['property']}: cex missing")
        for L in i["landings"]:
            sf = ROOT / L["spec_file"]
            check(sf.is_file(), f"{i['property']}@{L['instance']}: spec_file {L['spec_file']} missing")
            check(L["spec_label"] and L["spec_line"], f"{i['property']}@{L['instance']}: label not located")
            line = sf.read_text().splitlines()[L["spec_line"] - 1]
            check(line.lstrip().startswith(L["spec_label"] + ":"), f"{i['property']}@{L['instance']}: label not at line {L['spec_line']}")
            check(L["spec_kind"] == "assert", f"{i['property']}@{L['instance']}: landing restated as {L['spec_kind']}")
            check(L["ownership_path"] is not None, f"{i['property']}@{L['instance']}: no transport record")
        # baseline fallback: tiny-tpu's E4 top landings were never attempted
        # directly, so every row must be a labelled fallback
        check(i["baseline"]["source"] == "fallback" and not i["baseline"]["decided_at_top"], f"{i['property']}: baseline fallback")
    check(S["baseline"]["undecided_to"] == EXPECTED, "baseline undecided -> status counts")
    check("Claim boundary" in md and "NECESSARY condition" in md, "claim-boundary caption present")
    check("small systolic unit" in md, "benchmark caption present")
    check("not a direct attempt" in md, "fallback rows labelled")
    check(md.count("## REFUTED (0)") == 1 and "## COVERED_CHECKS_PASSED (10)" in md and "## INCONCLUSIVE (11)" in md, "md sections")
    return rep


def synthetic_ledger(tmp):
    """A hand-made ledger exercising every branch of the status rule."""
    d = tmp / "synth-log"
    (d / "cex").mkdir(parents=True)
    (d / "cex" / "p_ref.txt").write_text("trace\n")
    P = tmp / "synth-products" / "products"
    P.mkdir(parents=True)
    top = "t_spec.u_dut"

    def product(fname, module, instance, labels):
        body = [f"// {fname} -- GENERATED", "//", f"// module:   {module}", f"// instance: {instance}", "", "module x;"]
        for prop, kind in labels:
            body += [f"  // from: t_spec.{prop}", f"  {prop}: {kind} property (@(posedge clk) 1);"]
        body.append("endmodule")
        (P / fname).write_text("\n".join(body) + "\n")

    props = ["p_ref", "p_split", "p_condref", "p_cov", "p_cond", "p_inc", "p_nocex"]
    product("top_spec.sv", "top", top, [(p, "assert") for p in props] + [("a_env", "assume")])
    product("a_t_a_spec.sv", "a$t.a", top + ".a", [(p, "assert") for p in props] + [("a_env", "assume")])
    rows = []

    def row(prop, inst, status, detail="", tier="", trace=""):
        rows.append({"instance": inst, "property": "t_spec." + prop, "status": status, "detail": detail,
                     "content": "", "environment": "", "trace": trace, "premise_tier": tier})

    row("p_ref", top, "unknown", "not attempted: whole-design instance; monolithic proof is out of scope")
    row("p_ref", top + ".a", "refuted", "counterexample at cycle 1", "unconditional", str(d / "cex" / "p_ref.txt"))
    row("p_split", top, "proved", "sby-smtbmc-boolector: proved", "unconditional")
    row("p_split", top + ".a", "refuted", "counterexample", "unconditional", str(d / "cex" / "p_ref.txt"))
    row("p_condref", top, "unknown", "timeout 60s; BMC scout also failed: timeout")
    row("p_condref", top + ".a", "refuted", "counterexample", "conditional-refuted", str(d / "cex" / "p_ref.txt"))
    row("p_cov", top, "unknown", "memory cap 32G -- the attempt failed; std::bad_alloc")
    row("p_cov", top + ".a", "proved", "k-induction, k=10", "unconditional")
    row("p_cond", top, "bounded-clean", "sby-smtbmc-boolector: k=25; bmc exhausted the bound")
    row("p_cond", top + ".a", "proved", "k-induction, k=10", "conditional-granted")
    row("p_inc", top, "unknown", "not attempted: whole-design instance; monolithic proof is out of scope")
    row("p_inc", top + ".a", "unsupported", "liveness: no finite-trace violation")
    row("p_nocex", top + ".a", "refuted", "counterexample", "unconditional", str(d / "cex" / "absent.txt"))
    row("a_env", top, "assume-only")
    row("a_env", top + ".a", "assume-only")
    (d / "verdicts.json").write_text(json.dumps({"verdicts": rows}))
    transports = [{"property": r["property"], "instance": r["instance"], "module": "m", "result": "full",
                   "round_trip": True, "depth": 1, "route_depth": 0, "assume_here": False,
                   "signals": [{"parent": "t_spec.x", "reached": True, "child_port": r["instance"] + ".x", "note": "", "path": ["whole"]}]}
                  for r in rows]
    (d / "transport.json").write_text(json.dumps({"excluded": [], "authored_assume_over_driven": [], "transports": transports}))
    (d / "discharge.json").write_text(json.dumps({"discharge": [], "premise_tiers": [], "summary": {}}))
    (d / "command.txt").write_text("prove_timeout_s: 45\nprove_memory_gib: 24\ncores: 1\nwall_s: 120\n")
    # a direct baseline attempt for two of the intents
    B = tmp / "synth-baseline"
    B.mkdir()
    (B / "redemption.jsonl").write_text(
        json.dumps({"instance": top, "property": "t_spec.p_ref", "class": "other", "status": "refuted",
                    "detail": "counterexample", "seconds": 1.0, "peak_rss_kb": 1048576,
                    "cap_gb": 32.0, "timeout_s": 60.0}) + "\n" +
        json.dumps({"instance": top, "property": "t_spec.p_ref", "class": "baseline", "status": "unknown",
                    "detail": "timeout 60s; BMC scout also failed: timeout", "seconds": 61.5, "peak_rss_kb": 2097152,
                    "cap_gb": 32.0, "timeout_s": 60.0}) + "\n" +
        json.dumps({"instance": top, "property": "t_spec.p_cov", "class": "baseline", "status": "proved",
                    "detail": "k-induction, k=10", "seconds": 3.2, "peak_rss_kb": 1048576,
                    "cap_gb": 32.0, "timeout_s": 60.0}) + "\n" +
        json.dumps({"instance": top, "property": "t_spec.p_cond", "class": "other", "status": "unknown",
                    "detail": "timeout 60s", "seconds": 60.0, "peak_rss_kb": 1048576,
                    "cap_gb": 32.0, "timeout_s": 60.0}) + "\n" +
        json.dumps({"instance": top, "property": "t_spec.p_cond", "class": "other", "status": "proved",
                    "detail": "k-induction, k=10", "seconds": 4.0, "peak_rss_kb": 1048576,
                    "cap_gb": 32.0, "timeout_s": 60.0}) + "\n")
    return d, tmp / "synth-products", B


def check_synthetic(tmp):
    d, P, B = synthetic_ledger(tmp)
    out = tmp / "synth-report"
    run(["report", "--bench", "synthetic", "--log", str(d), "--products", str(P), "--baseline-log", str(B), "--out-dir", str(out)])
    rep = json.load(open(out / "report.json"))
    by = {i["property"].split(".", 1)[1]: i for i in rep["intents"]}
    S = rep["summary"]
    check(S["status_counts"] == {"REFUTED": 4, "COVERED_CHECKS_PASSED": 2, "INCONCLUSIVE": 1}, f"synthetic counts {S['status_counts']}")
    check(S["authored_assumes"] == 1 and rep["authored_assumes"][0]["property"] == "t_spec.a_env", "assume listed separately")
    check(by["p_ref"]["status"] == "REFUTED" and by["p_ref"]["first_refuting"]["instance"].endswith(".a"), "p_ref refuted below")
    check("split" in by["p_split"]["flags"] and by["p_split"]["covered_instances"] == ["t_spec.u_dut"], "split flagged and listed")
    check("conditional-refuted-premises" in by["p_condref"]["flags"], "conditional-refuted flagged")
    check("cex-missing" in by["p_nocex"]["flags"] and not by["p_nocex"]["first_refuting"]["counterexample_exists"], "missing cex flagged")
    check(by["p_cov"]["status"] == "COVERED_CHECKS_PASSED" and by["p_cov"]["uncovered_instances"][0]["reason"] == "memory cap 32G", "memcap reason")
    check("conditional" in by["p_cond"]["flags"], "conditional pass flagged")
    check(by["p_inc"]["status"] == "INCONCLUSIVE" and by["p_inc"]["reasons"]["undecided"] == {"not attempted: whole-design": 1, "unsupported liveness": 1}, "inconclusive reasons")
    check(by["p_nocex"]["baseline"]["source"] == "none", "no top landing -> baseline none")
    # direct baseline join
    b = by["p_cov"]["baseline"]
    check(b["source"] == "direct" and b["verdict"] == "proved" and b["budget"] == {"timeout_s": 60.0, "cap_gb": 32.0}
          and b["decided_at_top"] and b["decided_at_top_only"] is False, "direct baseline joined with budget")
    check(by["p_ref"]["baseline"]["reason"] == "timeout 60s", "direct baseline unknown reason")
    check(by["p_ref"]["baseline"]["class"] == "baseline", "baseline class preferred over another direct row")
    check(by["p_cond"]["baseline"]["verdict"] == "proved", "last non-baseline direct row selected")
    check(by["p_split"]["baseline"]["source"] == "fallback" and by["p_split"]["baseline"]["provenance"] == "sby ladder"
          and by["p_split"]["baseline"]["decided_at_top"], "fallback provenance")
    check(S["baseline"]["direct_budget"]["timeout_s"] == 60.0 and S["baseline"]["direct_budget"]["cap_gb"] == 32.0, "summary budget")
    check(S["baseline"]["direct_budget"]["class_used"] == ["baseline", "other"], "selected baseline classes recorded")
    check(not S["baseline"]["direct_budget"]["matches_module_budget"], "mismatched module and baseline budgets recorded")
    check(S["baseline"]["cost"]["baseline_direct"]["attempts"] == 3, "baseline cost row")
    timing = S["time_accounting"]
    check(timing["consflow_seconds"] == 120.0 and timing["baseline_seconds"] == 68.7,
          "time accounting keeps direct top attempts out of ConsFlow time")
    md = (out / "report.md").read_text()
    check("timeout 60.0 s / memory cap 32.0 GiB" in md, "budget printed next to the baseline column")
    check("budget: 45 s / 24 GiB / 1 cores" in md, "module budget captions include cores")
    check("baseline budget differs from the module-level budget — not a matched comparison" in md, "mismatched budget warning")
    check("## Time accounting" in md and "| Baseline | 68.7 |" in md, "time accounting rendered")
    check("(MISSING)" in md and "split: also proved at" in md, "md flags missing cex and split")


def check_review_fixes(tmp):
    d, products, _ = synthetic_ledger(tmp / "review")

    bad = tmp / "bad-verdicts"
    bad.mkdir()
    (bad / "verdicts.json").write_text("{}\n")
    r = run(["report", "--bench", "synthetic", "--log", str(bad), "--products", str(products),
             "--out-dir", str(tmp / "bad-report")], expect_rc=1)
    check("verdicts.json has no 'verdicts' key" in (r.stdout + r.stderr), "missing verdicts key is a named failure")

    missing_budget = tmp / "missing-budget-baseline"
    missing_budget.mkdir()
    missing_budget.joinpath("redemption.jsonl").write_text(
        json.dumps({"instance": "t_spec.u_dut", "property": "t_spec.p_ref", "class": "baseline",
                    "status": "unknown", "detail": "timeout", "seconds": 1.0, "peak_rss_kb": 1024}) + "\n")
    out = tmp / "missing-budget-report"
    run(["report", "--bench", "synthetic", "--log", str(d), "--products", str(products),
         "--baseline-log", str(missing_budget), "--out-dir", str(out)])
    rep = json.load(open(out / "report.json"))
    budget = rep["summary"]["baseline"]["direct_budget"]
    check(not budget["recorded"] and budget["timeout_s"] is None and budget["cap_gb"] is None,
          "missing direct budget stays unrecorded")
    md = (out / "report.md").read_text()
    check("budget not recorded" in md and "timeout 0.0" not in md and "memory cap 0.0" not in md,
          "missing direct budget never renders as zero")

    missing_labels = tmp / "missing-label-products"
    shutil.copytree(products, missing_labels)
    for product in (missing_labels / "products").glob("*_spec.sv"):
        product.write_text(product.read_text().replace("p_inc", "renamed_inc"))
    out = tmp / "missing-label-report"
    run(["report", "--bench", "synthetic", "--log", str(d), "--products", str(missing_labels),
         "--out-dir", str(out)])
    md = (out / "report.md").read_text()
    check("(None)" not in md and "(-)" in md, "missing spec label renders as a dash")

    run_id = f"cores-recorded-{os.getpid()}"
    try:
        run(["run", "--bench", "tiny-tpu", "--run-id", run_id, "--cores", "2", "--dry-run"])
        command_txt = (ROOT / "log" / "runs" / run_id / "tiny-tpu" / "command.txt").read_text()
        check("cores: 2" in command_txt and
              "scheduler: serial (requested cores are recorded but not exploited)" in command_txt,
              "parallel core budget is recorded while the driver remains serial")
    finally:
        shutil.rmtree(ROOT / "log" / "runs" / run_id, ignore_errors=True)
        shutil.rmtree(ROOT / "Result" / "runs" / run_id, ignore_errors=True)
    r = subprocess.run(["make", "-n", "e2e", "BENCH=tiny-tpu", "RUN_ID=budget-check",
                        "PROVE_TIMEOUT=45", "PROVE_MEMORY=24", "CORES=1", "ESCALATE=sby"],
                       cwd=ROOT, capture_output=True, text=True)
    check(r.returncode == 0, f"make -n e2e failed: {r.stdout}{r.stderr}")
    command = r.stdout + r.stderr
    check("--prove-timeout 45" in command and "--prove-memory 24" in command
          and "--cores 1" in command and "--escalate sby" in command,
          "Makefile forwards the e2e budget and ladder arguments")


def main():
    check_frozen_inputs()
    tmp = scratch_dir()
    try:
        check_frozen_report(tmp)
        check_synthetic(tmp)
        check_review_fixes(tmp)
    except BaseException:
        print(f"consflow_report_check: FAIL; temporary outputs retained in {tmp}", file=sys.stderr)
        raise
    shutil.rmtree(tmp)
    print(f"consflow_report_check: OK (tiny-tpu frozen ledger: {EXPECTED}; synthetic rule corpus; temporary outputs cleaned)")


if __name__ == "__main__":
    main()
