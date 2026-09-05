#!/usr/bin/env python3
"""RQ4 -- When checking I directly is too expensive, is checking S-hat feasible?

Matched table, one row per SOURCE INTENT I (asserts only): the system-level check
h |= I at the top instance versus the local check m |= s_m at the best module-level
landing, with verdict, provenance, time and peak memory wherever a per-obligation
record exists, and "not recorded" (n.r.) wherever it does not. Aggregates come first.

Reads only frozen ledgers; writes ONLY artifact/rq/rq4_tables.md (and prints it).
Counting law E5: one row per property, never per landing; `assume-only` landings are
authored assumptions, not obligations, and are excluded from every denominator.
Verdict values (proved / refuted / bounded-clean / unknown / unsupported) are never
merged; a property proved at one instance and refuted at another is reported as
`split`, not as either. Reasons are named with the ledgers' own strings.

Sources (relative to the veval repo root):
  log/<bench>/verdicts.json                       frozen E4 production ledger (60 s / 32 GiB per landing)
  log/<bench>/transport.json                      (property x instance) transport results
  log/<bench>/sby/**/cell.json                    sby-ladder records named in E4 `detail` (wall_total_s, per-stage peak_rss_kb)
  log/console/<bench>-e4-*.out                    E4 console: one `prove ... <seconds>s` line per in-process attempt
                                                  (coral, PLENA; the tiny-tpu E4 console is not in the frozen set)
  log/redemption-20260813/<arm>/redemption.jsonl  big-budget retries: per-obligation `seconds` + `peak_rss_kb`
  log/redemption-20260815-plena-wholechip/redemption.jsonl   PLENA top at 1800 s / 205 GB cap
  log/console/assume-ab-20260812.out              the only `real` wall-clock lines for a whole `veval transport` invocation
Every number below is computed here from those files, except the motivation-ladder
rows, which are single-property measurements hand-typed from artifact/motivation/EXPECTED.md
and labelled as such.
"""
import json, re, statistics, collections, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifact/rq/rq4_tables.md"

BENCH = {
    "coral-npu": dict(top="rvvcore_spec.u_dut", what="one RVV vector core (one compute unit, not a chip)",
                      arms_top=["redemption-20260813/coral-npu-wholedesign"],
                      arms_below=["redemption-20260813/coral-npu"],
                      console="console/coral-npu-e4-20260811.out"),
    "PLENA_full": dict(top="plena_spec.u_plena", what="a full accelerator",
                       arms_top=["redemption-20260813/PLENA_full", "redemption-20260815-plena-wholechip"],
                       arms_below=["redemption-20260813/PLENA_full"],
                       console="console/PLENA_full-e4-20260810.out"),
    "tiny-tpu": dict(top="tpu_spec.u_dut", what="a small systolic unit",
                     arms_top=["redemption-20260813/tiny-tpu"],
                     arms_below=["redemption-20260813/tiny-tpu"],
                     console=None),
}
# mem_by_depth.py's arm list, copied verbatim
MBD_ARMS = {  # bench -> redemption.jsonl files
    "coral-npu":  ["redemption-20260813/coral-npu", "redemption-20260813/coral-npu-wholedesign"],
    "PLENA_full": ["redemption-20260813/PLENA_full", "redemption-20260815-plena-wholechip"],
    "tiny-tpu":   ["redemption-20260813/tiny-tpu"],
}
RANK = {"proved": 3, "refuted": 3, "bounded-clean": 2, "unknown": 1, "unsupported": 0}
DECIDED = ("proved", "refuted")
LOCAL_COLS = ["proved", "refuted", "split", "bounded-clean", "unknown", "unsupported", "no-landing-below"]
TOP_COLS_E4 = ["proved", "refuted", "bounded-clean", "unknown"]
TOP_COLS_ALL = ["proved", "refuted", "bounded-clean", "unknown, attempted", "unknown, never attempted in-process"]

# ----------------------------------------------------------------------------- helpers
def load_verdicts(p): return json.load(open(p))["verdicts"]
def load_jsonl(p): return [json.loads(l) for l in open(p)]
def depth(inst, top): return inst.count(".") - top.count(".")
def gib(kb): return kb / 2**20
def fmt_s(x): return "n.r." if x is None else (f"{x:.0f} s" if x >= 100 else f"{x:.1f} s")
def fmt_gib(kb): return "n.r." if kb is None else f"{gib(kb):.1f} GiB"
def short(prop): return prop.split(".")[-1]
def med(xs): return statistics.median(xs) if xs else None
def check_sum(parts, total, label):
    assert sum(parts) == total, f"{label}: breakdown {parts} sums to {sum(parts)}, total is {total}"

PROVE = re.compile(r"^prove (\S+) -> (\S+) : (\S+)\s+(.*)$")
SECS = re.compile(r"\s([0-9.]+)s$")
VERD = re.compile(r"\b(proved|refuted|unknown|bounded-clean|unsupported)\s*\(")

def parse_console(rel):
    """E4 console: one `prove <prop> -> <inst> : <module>  <outcome>  <seconds>s` line per
    in-process attempt. Seconds = wall of the attempt (k-induction, then the BMC scout).
    Memory is not printed. A line with no trailing seconds is kept with seconds=None."""
    out = {}
    if rel is None: return out
    p = ROOT / "log" / rel
    if not p.exists(): return out
    for line in open(p, errors="replace"):
        if not line.startswith("prove "): continue
        m = PROVE.match(line.rstrip("\n"))
        if not m: continue
        prop, inst, _mod, rest = m.groups()
        s = SECS.search(rest)
        v = VERD.search(rest)
        verdict = v.group(1) if v else ("unknown" if "out of memory" in rest else None)
        key = (prop, inst)
        assert key not in out, f"duplicate console line for {key}"
        out[key] = dict(seconds=float(s.group(1)) if s else None, verdict=verdict,
                        memcap="out of memory" in rest, rest=rest)
    return out

REC = re.compile(r"record: ([^;\s]+)")
def sby_record(row):
    """The sby-ladder cell named by an E4 row's own `record:` path. Returns None when no
    record is named; ran=False when the translator refused (no stage ran)."""
    m = REC.search(row.get("detail", ""))
    if not m: return None
    s = m.group(1)
    p = Path(s)
    if not p.exists():
        i = s.find("/log/")
        p = ROOT / s[i + 1:] if i >= 0 else p
    if not p.exists(): return None
    d = json.load(open(p))
    st = d.get("stages") or []
    if not st:
        return dict(ran=False, verdict=d.get("sby_verdict"), detail=d.get("sby_detail", ""))
    return dict(ran=True, wall_s=d.get("wall_total_s"), verdict=d.get("sby_verdict"),
                peak_kb=max(x.get("peak_rss_kb") or 0 for x in st), stages=len(st))

REFUSED = re.compile(r"sby escalation REFUSED: ([^:;]+)")
def refusal(detail):
    m = REFUSED.search(detail)
    if not m: return None
    r = m.group(1).strip()
    for cut in (" (", " --"):
        if cut in r: r = r[:r.index(cut)]
    return r

def top_provenance(row):
    """How the E4 top landing got its status, from the ledger's own detail string."""
    d, st = row["detail"], row["status"]
    ref = refusal(d)
    sole = "only landing, so it was attempted" in d
    if d.startswith("sby-"):
        return ("in-process 60 s attempt (timeout) -> sby ladder" if sole else "policy skip -> sby ladder")
    if sole:
        return "in-process 60 s attempt (timeout)" + (f"; sby refused: {ref}" if ref else "")
    if d.startswith("not attempted: whole-design"):
        return "policy skip (not attempted)" + (f"; sby refused: {ref}" if ref else "")
    return "in-process"

def arm_cause(rec):
    d = rec["detail"]
    if "not attempted in redemption" in d: return "deferred (wall cap reached before this obligation ran)"
    if "bad_alloc" in d or "memory cap" in d: return "memcap (std::bad_alloc)"
    if "timeout" in d: return f"timeout {rec['timeout_s']:.0f} s"
    return ""

def arm_str(rec):
    if rec is None: return "-"
    cause = arm_cause(rec)
    if cause.startswith("deferred"): return cause
    s = f"{rec['status']}" + (f", {cause}" if cause else "")
    return f"{s}; {fmt_s(rec['seconds'])} / {fmt_gib(rec['peak_rss_kb'])} (cap {rec['cap_gb']:.0f} GB)"

# ----------------------------------------------------------------------------- per benchmark
def build(bench, cfg):
    top = cfg["top"]
    e4 = load_verdicts(ROOT / "log" / bench / "verdicts.json")
    console = parse_console(cfg["console"])
    arm_top = collections.defaultdict(list)     # property -> top records across the top arms
    arm_below = collections.defaultdict(list)   # property -> below-top records across the below arms
    for a in cfg["arms_top"]:
        for r in load_jsonl(ROOT / "log" / a / "redemption.jsonl"):
            if r["instance"] == top: arm_top[r["property"]].append(r)
    for a in cfg["arms_below"]:
        for r in load_jsonl(ROOT / "log" / a / "redemption.jsonl"):
            if r["instance"] != top: arm_below[r["property"]].append(r)
    # transport results below the top, per property
    tr = json.load(open(ROOT / "log" / bench / "transport.json"))["transports"]
    tr_below = collections.defaultdict(collections.Counter)
    tdepth = {}
    for t in tr:
        if t["instance"] != top: tr_below[t["property"]][t["result"]] += 1
        tdepth.setdefault(t["instance"], t["depth"])
    for recs in list(arm_top.values()) + list(arm_below.values()):
        for r in recs:
            assert tdepth[r["instance"]] - tdepth[top] == depth(r["instance"], top), f"{bench}: depth convention differs at {r['instance']}"
    for r in e4:
        assert tdepth[r["instance"]] - tdepth[top] == depth(r["instance"], top), f"{bench}: depth convention differs at {r['instance']}"

    rows = []
    for prop in sorted({r["property"] for r in e4}):
        prs = [r for r in e4 if r["property"] == prop]
        t = [r for r in prs if r["instance"] == top]
        assert len(t) == 1, f"{bench}: {prop} has {len(t)} top landings"
        t = t[0]
        if t["status"] == "assume-only":
            continue                                   # authored assumption: never an obligation
        below = [r for r in prs if r["instance"] != top and r["status"] != "assume-only"]   # asserts only
        # ---- system-level check (E4)
        ctop = console.get((prop, top))
        stop = sby_record(t)
        top_cost = []
        sole = "only landing, so it was attempted" in t["detail"]
        if ctop and ctop["seconds"] is not None: top_cost.append(f"in-proc {fmt_s(ctop['seconds'])} / mem n.r.")
        elif sole: top_cost.append("in-proc t n.r. / mem n.r.")
        if stop and stop["ran"]: top_cost.append(f"sby {fmt_s(stop['wall_s'])} / {fmt_gib(stop['peak_kb'])}")
        top_attempted_e4 = sole or bool(ctop) or bool(stop and stop["ran"])
        # ---- system-level check, big-budget arm(s)
        ran = [r for r in arm_top.get(prop, []) if "not attempted in redemption" not in r["detail"]]
        deferred = [r for r in arm_top.get(prop, []) if "not attempted in redemption" in r["detail"]]
        big = max(ran, key=lambda r: r["cap_gb"]) if ran else (deferred[0] if deferred else None)
        top_all = max([t["status"]] + [r["status"] for r in ran], key=lambda s: RANK.get(s, 0))
        top_attempted_any = top_attempted_e4 or bool(ran)
        # ---- local check (E4)
        by = collections.defaultdict(list)
        for r in below: by[r["status"]].append(r)
        if not below:
            loc_cat, loc_best, loc_depth = "no-landing-below", None, None
        else:
            split = "proved" in by and "refuted" in by
            best = max(by, key=lambda s: RANK.get(s, 0))
            loc_cat = "split" if split else best
            loc_best = min(by[best], key=lambda r: depth(r["instance"], top))
            loc_depth = depth(loc_best["instance"], top)
        loc_cost = []
        loc_tier = ""
        if loc_best is not None:
            c = console.get((prop, loc_best["instance"]))
            if c and c["seconds"] is not None: loc_cost.append(f"in-proc {fmt_s(c['seconds'])} / mem n.r.")
            elif c and c["memcap"]: loc_cost.append("in-proc memcap 32G (SAT checker ran out of memory) / t n.r.")
            sl = sby_record(loc_best) if loc_best["detail"].startswith("sby-") else None
            if sl and sl["ran"]: loc_cost.append(f"sby {fmt_s(sl['wall_s'])} / {fmt_gib(sl['peak_kb'])}")
            loc_tier = loc_best.get("premise_tier", "")
        # ---- local check, big-budget below-top retries
        bran = [r for r in arm_below.get(prop, []) if "not attempted in redemption" not in r["detail"]]
        bdef = [r for r in arm_below.get(prop, []) if "not attempted in redemption" in r["detail"]]
        if bran:
            bb = max(bran, key=lambda r: (RANK.get(r["status"], 0), -depth(r["instance"], top)))
            big_local = f"{bb['status']} d{depth(bb['instance'], top)}; {fmt_s(bb['seconds'])} / {fmt_gib(bb['peak_rss_kb'])}"
        elif bdef:
            bb = None; big_local = "deferred (wall cap reached before this obligation ran)"
        else:
            bb = None; big_local = "-"
        # local best across budgets (E4 rows plus every retried landing)
        allb = collections.defaultdict(list)
        for r in below: allb[r["status"]].append(r)
        for r in bran: allb[r["status"]].append(r)
        if not allb: loc_all = "no-landing-below"
        elif "proved" in allb and "refuted" in allb: loc_all = "split"
        else: loc_all = max(allb, key=lambda s: RANK.get(s, 0))
        notes = []
        if loc_cat == "split":
            notes.append("split: proved d%d / refuted d%d" % (min(depth(r["instance"], top) for r in by["proved"]),
                                                             min(depth(r["instance"], top) for r in by["refuted"])))
        if loc_cat == "no-landing-below":
            notes.append("no assert landing below the top (ConsFlow cannot help): %s" %
                         ", ".join(f"{k} {v}" for k, v in sorted(tr_below[prop].items())) + " (property x instance) pairs below the top")
        if loc_cat == "refuted" and loc_tier == "conditional-refuted":
            notes.append("premises refuted upstream (conditional-refuted): does not license h |/= I")
        if loc_cat == "unsupported":
            notes.append("unsupported below: " + by["unsupported"][0]["detail"].split(";")[0])
        rows.append(dict(
            prop=prop, top_status=t["status"], top_prov=top_provenance(t), top_cost=" + ".join(top_cost) or
            ("not attempted" if not top_attempted_e4 else "n.r."), top_attempted_e4=top_attempted_e4,
            top_big=big, top_big_str=arm_str(big), top_all=top_all, top_attempted_any=top_attempted_any,
            loc_cat=loc_cat, loc_best=loc_best, loc_depth=loc_depth, loc_tier=loc_tier,
            loc_cost=" + ".join(loc_cost) or ("-" if loc_best is None else "n.r."),
            loc_console=console.get((prop, loc_best["instance"])) if loc_best is not None else None,
            big_local=big_local, big_local_rec=bb, loc_all=loc_all, notes="; ".join(notes)))
    return dict(bench=bench, top=top, what=cfg["what"], rows=rows, console=console, e4=e4,
                arm_top=arm_top, arm_below=arm_below)

# ----------------------------------------------------------------------------- aggregates
def top_all_cat(r):
    if r["top_all"] in ("proved", "refuted", "bounded-clean"): return r["top_all"]
    return "unknown, attempted" if r["top_attempted_any"] else "unknown, never attempted in-process"

def crosstab(rows, rowkey, rowcols, colkey, colcols, label):
    tab = collections.Counter((rowkey(r), colkey(r)) for r in rows)
    extra = {k for k in tab if k[0] not in rowcols or k[1] not in colcols}
    assert not extra, f"{label}: value not covered by a column: {extra}"
    check_sum(list(tab.values()), len(rows), label)
    return tab

def mem_by_depth_lines():
    """mem_by_depth.py's table, its filters and its caveats, copied verbatim (the motivation
    ladder rows are hand-typed single-property measurements from artifact/motivation/EXPECTED.md)."""
    L = []
    L.append("| bench | depth | attempts | mean peak RSS (GiB) | max peak RSS (GiB) | mean wall (s) | memcap deaths | decided |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    excluded = collections.Counter()
    TOP = {b: c["top"] for b, c in BENCH.items()}
    for bench, arms in MBD_ARMS.items():
        by = collections.defaultdict(list)
        for arm in arms:
            p = ROOT / "log" / arm / "redemption.jsonl"
            if not p.exists():
                continue
            for line in open(p):
                r = json.loads(line)
                if r.get("peak_rss_kb") is None:
                    continue
                d = depth(r["instance"], TOP[bench])
                # keep only attempts that actually ran: exclude wall-cap deferrals and records
                # whose peak never reached 1 GiB (an attempt that did not get to build a model)
                if "not attempted" in r["detail"] or r["peak_rss_kb"] < 2**20:
                    excluded[(bench, d)] += 1
                    continue
                by[d].append(r)
        for d in sorted(by):
            rows = by[d]
            g = [r["peak_rss_kb"] / 2**20 for r in rows]
            secs = [r["seconds"] for r in rows]
            memcap = sum(1 for r in rows if "bad_alloc" in r["detail"] or "memory cap" in r["detail"] and r["status"] == "unknown")
            decided = sum(1 for r in rows if r["status"] in ("proved", "refuted"))
            L.append(f"| {bench} | {d} | {len(rows)} | {statistics.mean(g):.1f} | {max(g):.1f} | {statistics.mean(secs):.0f} | {memcap} | {decided} |")
    L.append("| coral-npu (motivation ladder, single property; hand-typed from artifact/motivation/EXPECTED.md) | 0 | 1 | 77.5 | 77.5 | 319 | 0 | 1 |")
    L.append("| coral-npu (motivation ladder, single property; hand-typed from artifact/motivation/EXPECTED.md) | 1 | 1 | 76.2 | 76.2 | 316 | 0 | 1 |")
    L.append("| coral-npu (motivation ladder, single property; hand-typed from artifact/motivation/EXPECTED.md) | 2 | 1 | 4.1 | 4.1 | 32 | 0 | 1 |")
    L.append("| coral-npu (motivation ladder, single property; hand-typed from artifact/motivation/EXPECTED.md) | 3 | 1 | 3.1 | 3.1 | 18 | 0 | 1 |")
    L.append("| coral-npu (motivation ladder, single property; hand-typed from artifact/motivation/EXPECTED.md) | 4 | 1 | 2.3 | 2.3 | 9 | 0 | 1 |")
    L.append("")
    L.append("Excluded as not actually run (wall-cap deferral, or peak < 1 GiB): " + ", ".join(f"{b} depth {d}: {n}" for (b, d), n in sorted(excluded.items())))
    L.append("Redemption never needed depth >= 2 on coral or depth >= 3 anywhere (production budget already decided those landings), so those cells come from the motivation ladder's single-property measurements (artifact/motivation/EXPECTED.md), labelled as such.")
    L.append("")
    L.append("Population = production-budget unknowns retried at the redemption budget (600 s; cap min(200 GiB, MemAvailable-30 GiB); PLENA whole-chip arm 1800 s / 205 GB cap). Memcap deaths are censored at the cap. Depth 0 = top instance.")
    L.append("Caveats (mem_by_depth.py, verbatim): (1) the redemption population is the production-budget UNKNOWNS retried at the big budget, i.e. the hard tail, not a random sample; (2) a memcap death's peak is censored at the cap; (3) counts per cell are shown so a mean over three attempts is not read as a population figure. The motivation-ladder rows are single-property measurements (rvvcore_decode_map_vadd), not population figures.")
    return L

def transport_overhead_lines():
    """The only wall-clock lines for a whole `veval transport` invocation in the frozen console
    set: `real` lines of the 2026-08-12 assume A/B arms (coral). A PROXY, not a measurement of
    ownership reconstruction + property generation alone."""
    p = ROOT / "log/console/assume-ab-20260812.out"
    L = ["| arm (assume A/B, 2026-08-12, coral) | `real` wall of the whole invocation | transports (full / partial / blocked) | assertions / assumptions landed | in-process proofs inside the invocation |", "|---|---:|---|---|---|"]
    if not p.exists():
        return L + ["| (console log not present) | | | | |"]
    arm = None; info = collections.OrderedDict()
    for line in open(p, errors="replace"):
        m = re.match(r"^==== (ARM [^:]+):", line)
        if m: arm = m.group(1); info[arm] = dict(real=None, tr="", land="", proves=[]); continue
        if arm is None: continue
        if line.startswith("real\t"):
            mm = re.match(r"real\t(\d+)m([0-9.]+)s", line); info[arm]["real"] = int(mm.group(1)) * 60 + float(mm.group(2))
        elif re.match(r"^\d+ full, \d+ partial, \d+ blocked", line): info[arm]["tr"] = line.split(";")[0].strip()
        elif re.match(r"^\d+ assertion\(s\) and", line): info[arm]["land"] = line.split("(")[0].strip() + line.split(")")[1].split("(")[0].rstrip()
        elif line.startswith("prove "):
            s = SECS.search(line.rstrip("\n")); info[arm]["proves"].append(float(s.group(1)) if s else 0.0)
    for arm, d in info.items():
        L.append(f"| {arm} | {fmt_s(d['real'])} | {d['tr']} | {d['land']} | {len(d['proves'])} proof(s), {fmt_s(sum(d['proves']))} in total |")
    return L

# ----------------------------------------------------------------------------- report
def main():
    B = {b: build(b, c) for b, c in BENCH.items()}
    L = []
    P = L.append
    P("# RQ4 -- when checking I directly is too expensive, is checking S-hat feasible?")
    P("")
    P("Generated by `artifact/rq/rq4_tables.py` from the frozen ledgers only (see the docstring for the file list). "
      "One row per source intent I (E5), asserts only; `assume-only` landings are excluded from every denominator. "
      "h |= I = the check at the top instance; m |= s_m = the check at the best module-level landing. "
      "Verdict values are never merged; `split` = proved at one instance and refuted at another; `n.r.` = not recorded in any frozen ledger. "
      "Tops: coral-npu `rvvcore_spec.u_dut` is ONE RVV vector core (one compute unit, not a chip); PLENA `plena_spec.u_plena` is a full accelerator; "
      "tiny-tpu `tpu_spec.u_dut` is a small systolic unit. "
      "Claim boundary (docs/PLAN-evaluation-RQ.md): m |/= s_m => h |/= I only under correct propagation and valid assumptions -- a refutation whose premises are "
      "themselves refuted (`conditional-refuted`) is flagged per row and does not license it; a set of local proofs never proves I (S-hat is a set of necessary conditions).")
    P("")
    P("Budgets. **Production (E4)**: 60 s k-induction + BMC scout, 32 GiB, per landing, in-process; the top was skipped by policy (`not attempted: whole-design instance; "
      "monolithic proof is out of scope`) unless it was the property's only landing, then escalated to the stock sby ladder (prove:5, prove:10, bmc:25; 600 s / 32 GiB per stage). "
      "**Big budget (redemption, 2026-08-13)**: production-budget unknowns retried in-process at 600 s per obligation, cap min(200 GiB, MemAvailable-30 GiB); "
      "PLENA whole-chip arm (2026-08-15): 1800 s / 205 GB cap. The production-budget in-process attempt at the top (campaign N6) has NOT been run.")
    P("")

    # ---------------- 1. headline
    P("## 1. Headline: the two sides of the matched table, per benchmark")
    P("")
    P("| bench | top instance is | obligations I (asserts) | h |= I decided at the production budget (sby ladder) | decided only at the big budget (in-process 600 s / ~200 GiB) | attempted and undecided at every budget tried | never attempted in-process at any budget | m |= s_m decided at the production budget (60 s / 32 GiB) | decided only after the big-budget retry | split (proved at one landing, refuted at another; E4 or after the retry) | undecided below the top | no assert landing below the top |")
    P("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for b, X in B.items():
        rows = X["rows"]; n = len(rows)
        t_e4 = sum(1 for r in rows if r["top_status"] in DECIDED)
        t_big = sum(1 for r in rows if r["top_status"] not in DECIDED and r["top_all"] in DECIDED)
        t_und = sum(1 for r in rows if r["top_all"] not in DECIDED and r["top_attempted_any"])
        t_never = sum(1 for r in rows if r["top_all"] not in DECIDED and not r["top_attempted_any"])
        check_sum([t_e4, t_big, t_und, t_never], n, f"{b} top partition")
        l_e4 = sum(1 for r in rows if r["loc_cat"] in DECIDED and r["loc_all"] in DECIDED)
        l_big = sum(1 for r in rows if r["loc_cat"] not in DECIDED and r["loc_all"] in DECIDED)
        l_split = sum(1 for r in rows if r["loc_all"] == "split")
        l_und = sum(1 for r in rows if r["loc_all"] in ("bounded-clean", "unknown", "unsupported"))
        l_none = sum(1 for r in rows if r["loc_cat"] == "no-landing-below")
        check_sum([l_e4, l_big, l_split, l_und, l_none], n, f"{b} local partition")
        P(f"| {b} | {X['what']} | {n} | {t_e4} | {t_big} | {t_und} | {t_never} | {l_e4} | {l_big} | {l_split} | {l_und} | {l_none} |")
    P("")
    P("Caption. Population: every authored assert of the boundary spec (coral 277, PLENA 203, tiny-tpu 21 obligations; assume-only landings excluded). "
      "`decided` = proved or refuted; `split` is its own column (listed by name in section 2, including splits the big-budget retry created by proving a landing of a property that E4 had refuted elsewhere). The top columns partition the obligations by the best "
      "system-level outcome over E4 (sby ladder, 600 s / 32 GiB per stage) and the redemption in-process arm (600 s / ~180-200 GiB; PLENA whole-chip 1800 s / 205 GB); "
      "`never attempted in-process` = E4 policy skip, sby escalation refused by the translator, and wall-cap deferral in the redemption arm -- a refusal or a deferral is not an attempt. "
      "The local columns partition the same obligations by the best module-level assert landing. What it does NOT show: a top attempted in-process at the production budget "
      "(N6, not run), so the two `production budget` columns are NOT the same budget on both sides (sby ladder at the top vs in-process 60 s / 32 GiB below).")
    P("")

    # ---------------- 2. cross-tabs
    P("## 2. Matched outcomes: h |= I versus m |= s_m (properties)")
    P("")
    for b, X in B.items():
        rows = X["rows"]; n = len(rows)
        P(f"### {b} -- production budget only (E4 ledger)")
        P("")
        tab = crosstab(rows, lambda r: r["top_status"], TOP_COLS_E4, lambda r: r["loc_cat"], LOCAL_COLS, f"{b} E4 crosstab")
        P("| h |= I at the top (E4) \\ m |= s_m below (E4 best) | " + " | ".join(LOCAL_COLS) + " | total |")
        P("|---|" + "---:|" * (len(LOCAL_COLS) + 1))
        for tc in TOP_COLS_E4:
            vals = [tab.get((tc, lc), 0) for lc in LOCAL_COLS]
            if sum(vals) == 0: continue
            P(f"| {tc} | " + " | ".join(str(v) for v in vals) + f" | {sum(vals)} |")
        P("| total | " + " | ".join(str(sum(tab.get((tc, lc), 0) for tc in TOP_COLS_E4)) for lc in LOCAL_COLS) + f" | {n} |")
        P("")
        P(f"### {b} -- best over every budget tried (E4 + redemption arms)")
        P("")
        tab2 = crosstab(rows, top_all_cat, TOP_COLS_ALL, lambda r: r["loc_all"], LOCAL_COLS, f"{b} all-budget crosstab")
        P("| h |= I, best over budgets \\ m |= s_m, best over budgets | " + " | ".join(LOCAL_COLS) + " | total |")
        P("|---|" + "---:|" * (len(LOCAL_COLS) + 1))
        for tc in TOP_COLS_ALL:
            vals = [tab2.get((tc, lc), 0) for lc in LOCAL_COLS]
            if sum(vals) == 0: continue
            P(f"| {tc} | " + " | ".join(str(v) for v in vals) + f" | {sum(vals)} |")
        P("| total | " + " | ".join(str(sum(tab2.get((tc, lc), 0) for tc in TOP_COLS_ALL)) for lc in LOCAL_COLS) + f" | {n} |")
        P("")
        splits = [short(r["prop"]) for r in rows if r["loc_cat"] == "split"]
        if splits: P(f"split verdicts (E4) in {b}: " + ", ".join(splits) + " -- listed, never folded into proved or refuted.")
        new_splits = [r for r in rows if r["loc_cat"] != "split" and r["loc_all"] == "split"]
        if new_splits:
            P(f"split only after the big-budget retry in {b} ({len(new_splits)}): " + "; ".join(
                f"{short(r['prop'])} (E4 {r['loc_cat']} d{r['loc_depth']}; retry {r['big_local']})" for r in new_splits) +
              " -- a landing the production budget left unknown was proved at 600 s / ~200 GiB while another landing of the same property is refuted; reported as split, never folded.")
        nolb = [short(r["prop"]) for r in rows if r["loc_cat"] == "no-landing-below"]
        if nolb: P(f"no assert landing below the top in {b} ({len(nolb)}): " + ", ".join(nolb) + ".")
        P("")
    P("Caption. Population as in section 1. Rows = the verdict of the property's single top landing; columns = the best module-level assert landing "
      "(rank proved = refuted > bounded-clean > unknown > unsupported; a property with both a proved and a refuted landing is `split`). "
      "`unknown, attempted` = at least one in-process attempt (E4 60 s sole-landing attempt, an sby stage that ran, or a redemption run) ended in timeout / memcap / bounded; "
      "`unknown, never attempted in-process` = policy skip + translator refusal + wall-cap deferral only. What it does NOT show: whether a local refutation is reachable "
      "from the real environment (RQ3 N8) -- the per-I table flags `conditional-refuted` premises; the isolation-study rulings for the PLENA split set are in docs/isolation-study.md.")
    P("")

    # ---------------- 3. conversions
    P("## 3. Conversions: what the local check adds to an undecided top")
    P("")
    P("| bench | top verdict (E4) | -> local proved | -> local refuted | -> local split | -> local bounded-clean | -> local unknown | -> local unsupported | -> no landing below | rows |")
    P("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for b, X in B.items():
        rows = X["rows"]
        for tc in ("unknown", "bounded-clean"):
            sub = [r for r in rows if r["top_status"] == tc]
            if not sub: continue
            c = collections.Counter(r["loc_cat"] for r in sub)
            check_sum([c.get(lc, 0) for lc in LOCAL_COLS], len(sub), f"{b} conversions {tc}")
            P(f"| {b} | {tc} | " + " | ".join(str(c.get(lc, 0)) for lc in LOCAL_COLS) + f" | {len(sub)} |")
    P("")
    P("| bench | top verdict, best over budgets | -> local proved | -> local refuted | -> local split | -> local bounded-clean | -> local unknown | -> local unsupported | -> no landing below | rows |")
    P("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for b, X in B.items():
        rows = X["rows"]
        for tc in ("unknown, attempted", "unknown, never attempted in-process", "bounded-clean"):
            sub = [r for r in rows if top_all_cat(r) == tc]
            if not sub: continue
            c = collections.Counter(r["loc_all"] for r in sub)
            check_sum([c.get(lc, 0) for lc in LOCAL_COLS], len(sub), f"{b} all-budget conversions {tc}")
            P(f"| {b} | {tc} | " + " | ".join(str(c.get(lc, 0)) for lc in LOCAL_COLS) + f" | {len(sub)} |")
    P("")
    P("Caption. Population: obligations whose top landing is undecided (first table: E4 only; second: after every budget tried). "
      "`unknown -> proved` and `unknown -> refuted` are the conversions the advisor asked for; `bounded-clean` at the top is an sby BMC bound, not a decision, and is kept apart. "
      "What it does NOT show: that a local proof proves I (it does not), or that a local refutation is environment-reachable (RQ3).")
    P("")

    # ---------------- 4. budget contrast
    P("## 4. Budget contrast: properties the top decided only at the big budget, which the local check decided at the production budget")
    P("")
    P("| bench | properties | top: median wall (redemption arm) | top: median peak RSS | top: max peak RSS | local (E4, 60 s / 32 GiB): median attempt wall of the deciding landing (console) | local: peak memory | local: deciding landings at depth 1 / 2 / 3+ |")
    P("|---|---:|---:|---:|---:|---:|---|---|")
    for b, X in B.items():
        rows = [r for r in X["rows"] if r["top_status"] not in DECIDED and r["top_all"] in DECIDED and r["loc_cat"] in DECIDED]
        if not rows:
            P(f"| {b} | 0 | - | - | - | - | - | - |"); continue
        ts = [r["top_big"]["seconds"] for r in rows]; tm = [r["top_big"]["peak_rss_kb"] for r in rows]
        ls = [r["loc_console"]["seconds"] for r in rows if r["loc_console"] and r["loc_console"]["seconds"] is not None]
        dh = collections.Counter(min(3, r["loc_depth"]) for r in rows)
        check_sum([dh[1], dh[2], dh[3]], len(rows), f"{b} budget-contrast depth")
        P(f"| {b} | {len(rows)} | {fmt_s(med(ts))} | {fmt_gib(med(tm))} | {fmt_gib(max(tm))} | {fmt_s(med(ls))} ({len(ls)} of {len(rows)} landings have a console line) | n.r. (E4 never recorded per-landing memory; the 32 GiB cap held) | {dh[1]} / {dh[2]} / {dh[3]} |")
    P("")
    P("Caption. Population: obligations undecided at the top in E4, proved or refuted at the top only by the redemption in-process arm, AND proved or refuted below the top "
      "at the production budget. Top cost = the redemption record of the top landing (seconds, peak_rss_kb). Local cost = the E4 console's per-attempt wall for the deciding landing "
      "(coral, PLENA; tiny-tpu's E4 console is not in the frozen set) -- memory was never recorded per landing in E4; the only statement is that the attempt stayed under the 32 GiB cap. "
      "What it does NOT show: the same property attempted at the top under 60 s / 32 GiB (N6).")
    P("")

    P("### 4b. Cost where BOTH sides decided at the production budget (top = sby ladder cells; local = E4 in-process)")
    P("")
    P("| bench | properties | top: median ladder wall | top: max ladder wall | top: median peak RSS | top: max peak RSS | local: median attempt wall (console) | local: max | local: peak memory | same verdict on both sides | verdict pairs (top / local) |")
    P("|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---|")
    for b, X in B.items():
        e4top = {r["property"]: r for r in X["e4"] if r["instance"] == X["top"]}
        rows = [r for r in X["rows"] if r["top_status"] in DECIDED and r["loc_cat"] in DECIDED]
        if not rows:
            P(f"| {b} | 0 | - | - | - | - | - | - | - | - | - |"); continue
        recs = [sby_record(e4top[r["prop"]]) for r in rows]
        assert all(rc and rc["ran"] for rc in recs), f"{b}: a top decision without an sby cell that ran"
        w = [rc["wall_s"] for rc in recs]; pk = [rc["peak_kb"] for rc in recs]
        ls = [r["loc_console"]["seconds"] for r in rows if r["loc_console"] and r["loc_console"]["seconds"] is not None]
        pairs = collections.Counter(f"{r['top_status']} / {r['loc_cat']}" for r in rows)
        same = sum(1 for r in rows if r["top_status"] == r["loc_cat"])
        check_sum(list(pairs.values()), len(rows), f"{b} 4b pairs")
        P(f"| {b} | {len(rows)} | {fmt_s(med(w))} | {fmt_s(max(w))} | {fmt_gib(med(pk))} | {fmt_gib(max(pk))} | {fmt_s(med(ls))} ({len(ls)} of {len(rows)} with a console line) | {fmt_s(max(ls)) if ls else '-'} | n.r. (32 GiB cap held) | {same} | " + ", ".join(f"{k} {v}" for k, v in sorted(pairs.items())) + " |")
    P("")
    P("Caption. Population: obligations proved or refuted at the top by the sby ladder in E4 AND proved or refuted below the top in E4. Top cost is the whole ladder cell "
      "(`wall_total_s`, max stage `peak_rss_kb`; the ladder is the stock external boolector flow, not the in-process engine); local cost is the E4 console wall of the "
      "deciding landing. `same verdict` counts agreement of the verdict word only -- a top refutation is h |/= I witnessed at the top, a local refutation is m |/= s_m, and the "
      "claim boundary still applies. What it does NOT show: the top under the in-process engine at any production budget (N6).")
    P("")

    # ---------------- 5. mem by depth
    P("## 5. Peak memory and wall time by hierarchy depth (redemption records; mem_by_depth.py logic verbatim)")
    P("")
    L.extend(mem_by_depth_lines())
    P("")
    P("Depth convention. Every ledger-derived depth in this file is the ledger's own: hierarchical-path steps below the top (`transport.json` `depth`, identical to the dot count), "
      "in which a generate-block scope such as `DECODE_UNIT[0]` counts as a level. The motivation ladder numbers module instances only, so its depth-3 (`u_decode_unit`) and "
      "depth-4 (`u_ari_decode`) rows correspond to ledger depths 4 and 5 in section 6 and in the per-property tables; the redemption rows (section 5) contain no generate scope, so the two conventions coincide there (asserted by the script).")
    P("")

    # ---------------- 6. E4 console wall by depth
    P("## 6. Production-budget attempt wall by depth (E4 console `prove` lines; memory not recorded)")
    P("")
    P("| bench | depth | in-process attempts with a wall figure | proved | refuted | bounded-clean (BMC scout) | unknown: timeout 60 s | unknown: memory cap 32G (std::bad_alloc) | median wall | mean wall | max wall | attempts with no wall figure, by the ledger's cause |")
    P("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for b, X in B.items():
        con = X["console"]; top = X["top"]
        if not con:
            P(f"| {b} | - | 0 | - | - | - | - | - | - | - | - | no E4 console log in the frozen set |"); continue
        e4 = {(r["property"], r["instance"]): r for r in X["e4"]}
        by = collections.defaultdict(list)
        for k, c in con.items():
            assert k in e4, f"{b}: console line for a pair not in the ledger: {k}"
            by[depth(k[1], top)].append((c, e4[k]))
        for d in sorted(by):
            cs = by[d]; w = [c["seconds"] for c, _ in cs if c["seconds"] is not None]
            vc = collections.Counter()
            for c, _ in cs:
                if c["seconds"] is None: continue
                v = c["verdict"]
                if v == "unknown": v = "memcap" if ("memory cap" in c["rest"] or "bad_alloc" in c["rest"]) else "timeout"
                vc[v] += 1
            check_sum([vc["proved"], vc["refuted"], vc["bounded-clean"], vc["timeout"], vc["memcap"]], len(w), f"{b} console depth {d}")
            nos = collections.Counter()
            for c, r in cs:
                if c["seconds"] is not None: continue
                dd = r["detail"]
                nos["memory cap 32G (std::bad_alloc)" if ("memory cap" in dd or "bad_alloc" in dd) else dd.split(";")[0]] += 1
            P(f"| {b} | {d} | {len(w)} | {vc['proved']} | {vc['refuted']} | {vc['bounded-clean']} | {vc['timeout']} | {vc['memcap']} | {fmt_s(med(w))} | {fmt_s(statistics.mean(w))} | {fmt_s(max(w))} | " + ("; ".join(f"{k}: {v}" for k, v in sorted(nos.items())) if nos else "0") + " |")
    P("")
    P("Caption. Population: every in-process attempt the E4 run printed a `prove` line for (coral 2026-08-11 console, PLENA 2026-08-10 console; the pair set was checked "
      "against the ledger). Wall = k-induction (60 s cap) plus the BMC scout (a timeout row reads ~90 s). Depth 0 rows are the sole-landing top attempts. "
      "The verdict is the in-process one -- a landing the sby ladder later decided is counted here as it left the in-process engine. A memcap death that still printed a wall "
      "figure is counted under `memory cap 32G`; the few whose console line was cut short (`SAT checker ran out of memory`, no wall) and the two liveness landings refused "
      "before any engine ran are listed in the last column by the ledger's own cause. What it does NOT show: memory (never printed per landing; the cap was 32 GiB), and "
      "tiny-tpu (its E4 console is not among the frozen logs; n5a/n5b consoles are a different binary and campaign).")
    P("")

    # ---------------- 7. sby ladder cells
    P("## 7. sby ladder cells that ran (600 s / 32 GiB per stage; cell.json `wall_total_s`, max stage `peak_rss_kb`)")
    P("")
    P("| bench | depth | cells that ran | proved | refuted | bounded-clean | unknown | median wall | max wall | median peak RSS | max peak RSS | cells refused by the translator (no stage ran) |")
    P("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for b, X in B.items():
        top = X["top"]
        by = collections.defaultdict(list); refused = collections.Counter()
        for r in X["e4"]:
            if r["status"] == "assume-only": continue
            rec = sby_record(r)
            if rec is None: continue
            d = depth(r["instance"], top)
            if rec["ran"]: by[d].append((r, rec))
            else: refused[d] += 1
        for d in sorted(set(by) | set(refused)):
            cs = by.get(d, [])
            if not cs:
                P(f"| {b} | {d} | 0 | 0 | 0 | 0 | 0 | - | - | - | - | {refused[d]} |"); continue
            vc = collections.Counter(r["status"] for r, _ in cs)
            check_sum([vc["proved"], vc["refuted"], vc["bounded-clean"], vc["unknown"]], len(cs), f"{b} sby depth {d}")
            w = [rec["wall_s"] for _, rec in cs]; pk = [rec["peak_kb"] for _, rec in cs]
            P(f"| {b} | {d} | {len(cs)} | {vc['proved']} | {vc['refuted']} | {vc['bounded-clean']} | {vc['unknown']} | {fmt_s(med(w))} | {fmt_s(max(w))} | {fmt_gib(med(pk))} | {fmt_gib(max(pk))} | {refused[d]} |")
    P("")
    P("Caption. Population: E4 landings whose ledger `detail` names an sby cell record; a cell `ran` when at least one ladder stage executed (wall and peak are the whole ladder: "
      "up to prove:5 + prove:10 + bmc:25). Verdict = the ledger's final status for that landing. `refused by the translator` = the adapter declined to encode the product "
      "(`unencodable`, or a liveness part) -- nothing ran and no cost exists. What it does NOT show: an in-process attempt (the ladder is the stock external flow, boolector), "
      "and it is the ONLY per-obligation memory figure at the production budget.")
    P("")

    # ---------------- 8. context elaboration
    P("## 8. Context elaboration (model build) cost by depth, from the redemption records")
    P("")
    P("| bench | depth | records that ran | mean `context_elaboration_seconds` | max | mean `context_elaboration_rss_kb` | max |")
    P("|---|---:|---:|---:|---:|---:|---:|")
    for b, X in B.items():
        top = X["top"]; by = collections.defaultdict(list)
        for a in set(BENCH[b]["arms_top"] + BENCH[b]["arms_below"]):
            for r in load_jsonl(ROOT / "log" / a / "redemption.jsonl"):
                if "not attempted in redemption" in r["detail"] or r["peak_rss_kb"] < 2**20: continue
                by[depth(r["instance"], top)].append(r)
        for d in sorted(by):
            es = [r["context_elaboration_seconds"] for r in by[d]]; er = [r["context_elaboration_rss_kb"] for r in by[d]]
            P(f"| {b} | {d} | {len(by[d])} | {fmt_s(statistics.mean(es))} | {fmt_s(max(es))} | {fmt_gib(statistics.mean(er))} | {fmt_gib(max(er))} |")
    P("")
    P("Caption. Population: the redemption records that actually ran (same filter as section 5). `context_elaboration_*` is the cost of elaborating the product for the "
      "obligation's context before the engine starts -- the closest existing figure to the overhead of building a local check. What it does NOT show: the cost of ownership "
      "reconstruction and property generation (`veval transport` is not timed in any ledger; see section 10), nor the production-budget elaboration cost (E4 does not record it).")
    P("")

    # ---------------- 9. no landing below
    P("## 9. Properties with no assert landing below the top (ConsFlow cannot help them)")
    P("")
    P("| bench | properties | transport results at every (property x non-top instance) pair | of which top decided (E4 sby ladder) | top decided at the big budget only | top undecided at every budget | properties |")
    P("|---|---:|---|---:|---:|---:|---|")
    for b, X in B.items():
        rows = [r for r in X["rows"] if r["loc_cat"] == "no-landing-below"]
        tr = json.load(open(ROOT / "log" / b / "transport.json"))["transports"]
        names = {r["prop"] for r in rows}
        c = collections.Counter(t["result"] for t in tr if t["property"] in names and t["instance"] != X["top"])
        d_e4 = sum(1 for r in rows if r["top_status"] in DECIDED)
        d_big = sum(1 for r in rows if r["top_status"] not in DECIDED and r["top_all"] in DECIDED)
        d_no = sum(1 for r in rows if r["top_all"] not in DECIDED)
        check_sum([d_e4, d_big, d_no], len(rows), f"{b} no-landing-below")
        P(f"| {b} | {len(rows)} | " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())) + f" | {d_e4} | {d_big} | {d_no} | " + ", ".join(short(r["prop"]) for r in rows) + " |")
    P("")
    P("Caption. Population: obligations whose only assert landing is the top itself (every transport to a non-top instance is `blocked` -- no observable signal of the "
      "property is bound to a port there; PLENA's two `full` pairs are assume-only landings, which are not obligations). For these the local check does not exist: "
      "ConsFlow cannot help, and the only verdict is the system-level one. What it does NOT show: why each transport was blocked per instance (RQ1, Tier-2 notes).")
    P("")

    # ---------------- 10. transport overhead proxy
    P("## 10. Overhead of ownership reconstruction + property generation: NOT measured; the only proxy in the frozen logs")
    P("")
    L.extend(transport_overhead_lines())
    P("")
    P("Caption. These are the `real` lines of the 2026-08-12 assume A/B arms (coral, binary 12f9a07), each a whole `veval transport` invocation that ALSO elaborated the "
      "design, wrote products and ran the in-process proofs listed, on a filtered property set (arm A landed 46 assertions, E4 landed 277). They bound the transport cost "
      "from above on coral only; they are not a measurement of it. What it does NOT show: PLENA or tiny-tpu, three-run medians, or transport time separated from proving (campaign N6/N7 must time `veval transport` alone).")
    P("")

    # ---------------- per-I tables
    P("## 11. Per-property matched table (one section per benchmark)")
    P("")
    P("Columns. **h |= I (E4)**: the top landing's E4 verdict; **provenance**: the ledger's own route (policy skip / in-process 60 s sole-landing attempt / sby ladder / translator refusal); "
      "**E4 cost**: `in-proc` = E4 console wall of the in-process attempt (memory n.r.), `sby` = ladder wall / max stage peak from the cell record, `not attempted` = no in-process attempt and no stage ran; "
      "**big-budget top**: the redemption in-process record (status, cause, seconds / peak, cap; PLENA's three whole-chip re-attempts shown at their 205 GB cap); "
      "**m |= s_m (E4)**: best module-level assert landing, its depth (d1 = child of the top) and premise tier; **E4 cost**: as for the top; "
      "**big-budget below-top retry**: the redemption record of the best retried landing below the top, or `-` when the production budget already decided every landing; "
      "**notes**: split, conditional-refuted premises, no landing below, unsupported.")
    P("")
    for b, X in B.items():
        P(f"### {b} -- top `{X['top']}` ({X['what']}); {len(X['rows'])} obligations")
        P("")
        P("| I | h |= I (E4) | provenance | E4 cost (t / peak) | big-budget top (600 s / ~200 GiB) | m |= s_m (E4) | E4 cost (t / peak) | big-budget below-top retry | notes |")
        P("|---|---|---|---|---|---|---|---|---|")
        for r in X["rows"]:
            if r["loc_cat"] == "no-landing-below": loc = "no landing below"
            elif r["loc_cat"] == "split": loc = "split"
            else: loc = f"{r['loc_cat']} d{r['loc_depth']}" + (f" [{r['loc_tier']}]" if r["loc_tier"] else "")
            P(f"| {short(r['prop'])} | {r['top_status']} | {r['top_prov']} | {r['top_cost']} | {r['top_big_str']} | {loc} | {r['loc_cost']} | {r['big_local']} | {r['notes']} |")
        P("")
    P("Caption (all three per-I tables). Population: every assert of the boundary spec, one row each (E5). Budgets as in the preamble. A `proved` at the top in the big-budget "
      "column is an in-process k-induction proof at ~76 GiB (coral); a `refuted` below with `[conditional-refuted]` carries premises refuted upstream and does not license "
      "h |/= I. What the table does NOT show: the top at 60 s / 32 GiB in-process (N6 not run), per-landing memory at the production budget (never recorded), and whether a "
      "local counterexample is reproducible in the enclosing instance (RQ3 N8).")
    P("")

    text = "\n".join(L) + "\n"
    OUT.write_text(text)
    sys.stdout.write(text)

if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1:
        main()
    else:
        sys.path.insert(0, str(ROOT))
        from artifact.oneclick.table_adapter import main as oneclick_main
        oneclick_main(["--kind", "rq4_tables", *sys.argv[1:]])
