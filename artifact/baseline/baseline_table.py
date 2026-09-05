#!/usr/bin/env python3
"""Baseline (verify the intent I at the TOP) vs ConsFlow (I transported, decided below the top).

Reads only frozen ledgers; writes nothing but stdout. Counting law E5: one row per
PROPERTY (intent), never per landing -- a property refuted at three instances is one
refuted property. `assume-only` rows are authored assumptions, not obligations, and
are excluded from every denominator.

Sources (relative to the veval repo root):
  log/<bench>/verdicts.json                                 frozen E4 production ledger
  log/redemption-20260813/<arm>/verdicts.json               big-budget top arms (600 s, ~180-200 GiB cap)
"""
import json, re, statistics, sys, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BENCH = {  # bench -> (top instance, redemption arm dir holding in-process top attempts)
    "coral-npu":  ("rvvcore_spec.u_dut", "coral-npu-wholedesign"),
    "PLENA_full": ("plena_spec.u_plena", "PLENA_full"),
    "tiny-tpu":   ("tpu_spec.u_dut",     "tiny-tpu"),
}
DECIDED = ("proved", "refuted")
RANK = {"proved": 3, "refuted": 3, "bounded-clean": 2, "unknown": 1}

def load(path):
    return json.load(open(path))["verdicts"]

def top_provenance(row):
    """Name HOW a top landing got its status (from the ledger's own detail string)."""
    d = row.get("detail", "")
    if d.startswith("not attempted: whole-design"):   return "not attempted (policy)"
    if d.startswith("sby-"):                            return "sby ladder"
    if "attempted in-process" in d:                     return "in-process"
    if row["status"] == "unknown":
        if "memory" in d or "bad_alloc" in d:           return "in-process memcap"
        if "timeout" in d:                              return "in-process timeout"
    return "in-process"

def per_property(rows, top):
    """Return {property: dict(top_status, top_prov, below_best, below_statuses, split)}"""
    out = {}
    for prop in sorted({r["property"] for r in rows}):
        prs = [r for r in rows if r["property"] == prop]
        t = [r for r in prs if r["instance"] == top]
        b = [r for r in prs if r["instance"] != top and r["status"] != "assume-only"]  # asserts only
        top_status = t[0]["status"] if t else "no-top-landing"
        below = collections.Counter(r["status"] for r in b)
        best = max(below, key=lambda s: RANK.get(s, 0)) if below else "no-landing-below"
        split = ("proved" in below) and ("refuted" in below)
        out[prop] = dict(top_status=top_status,
                         top_prov=top_provenance(t[0]) if t else "-",
                         below_best=best, below=dict(below), split=split,
                         top_time=t[0].get("wall_s") if t else None,
                         top_mem=t[0].get("peak_mem_gib") if t else None)
    return out

def summarize(bench, top, arm):
    e4 = per_property(load(ROOT / "log" / bench / "verdicts.json"), top)
    obligations = {p: v for p, v in e4.items() if v["top_status"] != "assume-only" and v["below_best"] != "assume-only"}
    n = len(obligations)
    top_dec = sum(1 for v in obligations.values() if v["top_status"] in DECIDED)
    top_prov = collections.Counter(v["top_prov"] for v in obligations.values() if v["top_status"] not in DECIDED)
    below_dec = sum(1 for v in obligations.values() if v["below_best"] in DECIDED)
    gain = sum(1 for v in obligations.values() if v["top_status"] not in DECIDED and v["below_best"] in DECIDED)
    top_only = [p for p, v in obligations.items() if v["top_status"] in DECIDED and v["below_best"] not in DECIDED]
    no_below = sum(1 for v in obligations.values() if v["below_best"] == "no-landing-below")
    splits = [p for p, v in obligations.items() if v["split"]]
    ref_top = sum(1 for v in obligations.values() if v["top_status"] == "refuted")
    ref_below = sum(1 for v in obligations.values() if v["below_best"] == "refuted")
    # big-budget top arm (redemption): in-process attempts at the top
    arm_path = ROOT / "log/redemption-20260813" / arm / "verdicts.json"
    big = {}
    if arm_path.exists():
        rows = [r for r in load(arm_path) if r["instance"] == top and r["status"] != "assume-only"
                and "attempted in-process" in r.get("detail", "")]
        big = dict(attempted=len(rows),
                   proved=sum(r["status"] == "proved" for r in rows),
                   refuted=sum(r["status"] == "refuted" for r in rows),
                   unknown=sum(r["status"] == "unknown" for r in rows))
    return dict(bench=bench, top=top, n=n, top_dec=top_dec, top_undecided_by=dict(top_prov),
                below_dec=below_dec, gain=gain, top_only=top_only, no_below=no_below,
                splits=splits, ref_top=ref_top, ref_below=ref_below, big=big)

def big_top_unknown_vs_below(bench, top, arm):
    """For properties still UNKNOWN at the top under the big budget: what does the
    module level say? Below-top best = best over the E4 ledger and every redemption
    arm of this benchmark (below-top landings retried at the big budget)."""
    arm_path = ROOT / "log/redemption-20260813" / arm / "verdicts.json"
    if not arm_path.exists():
        return None
    top_unknown = {r["property"] for r in load(arm_path) if r["instance"] == top
                   and r["status"] == "unknown" and "attempted in-process" in r.get("detail", "")}
    rows = load(ROOT / "log" / bench / "verdicts.json")
    for d in (ROOT / "log/redemption-20260813").iterdir():
        if d.is_dir() and d.name.startswith(bench) and (d / "verdicts.json").exists():
            rows += load(d / "verdicts.json")
    out = collections.Counter()
    names = collections.defaultdict(list)
    for prop in sorted(top_unknown):
        below = collections.Counter(r["status"] for r in rows if r["property"] == prop
                                    and r["instance"] != top and r["status"] != "assume-only")  # asserts only
        best = max(below, key=lambda st: RANK.get(st, 0)) if below else "no-landing-below"
        out[best] += 1
        names[best].append(prop.split(".")[-1])
    return dict(n=len(top_unknown), by_below=dict(out), names=names)

def main():
    res = [summarize(b, t, a) for b, (t, a) in BENCH.items()]
    print("| bench | obligations (assume-only excluded) | baseline: decided at top (E4) | how the undecided top rows died | ConsFlow: decided below top | top-undecided -> decided below | decided at top only | no assert landing below | refuted (top / below) | split verdicts | big-budget top arm: attempted / proved / unknown |")
    print("|---|---:|---:|---|---:|---:|---:|---:|---|---:|---|")
    for r in res:
        died = ", ".join(f"{k} {v}" for k, v in sorted(r["top_undecided_by"].items(), key=lambda kv: -kv[1]))
        big = f'{r["big"]["attempted"]} / {r["big"]["proved"]} / {r["big"]["unknown"]}' if r["big"] else "no arm"
        print(f'| {r["bench"]} | {r["n"]} | {r["top_dec"]} | {died} | {r["below_dec"]} | {r["gain"]} | {len(r["top_only"])} | {r["no_below"]} | {r["ref_top"]} / {r["ref_below"]} | {len(r["splits"])} | {big} |')
    for r in res:
        if r["splits"]:
            print(f'\nsplit verdicts ({r["bench"]}): ' + ", ".join(p.split(".")[-1] for p in r["splits"]))
        if r["top_only"]:
            print(f'decided at top only ({r["bench"]}): ' + ", ".join(p.split(".")[-1] for p in r["top_only"]))

    print("\n## Big-budget top arm: properties still unknown at the top -> best verdict below the top (E4 + redemption below-top arms)")
    COLS = ["proved", "refuted", "bounded-clean", "unknown", "unsupported", "no-landing-below"]
    print("| bench | unknown at top (big budget) | proved below | refuted below | bounded-clean below | unknown below | unsupported below (liveness) | no assert landing below |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    for b, (t, a) in BENCH.items():
        x = big_top_unknown_vs_below(b, t, a)
        if not x: continue
        g = x["by_below"].get
        extra = set(x["by_below"]) - set(COLS)
        assert not extra, f"{b}: below-status not covered by a column: {extra}"
        assert sum(x["by_below"].values()) == x["n"], f"{b}: columns do not sum to the total"
        print(f'| {b} | {x["n"]} | ' + " | ".join(str(g(c, 0)) for c in COLS) + " |")
    for b, (t, a) in BENCH.items():
        x = big_top_unknown_vs_below(b, t, a)
        if not x: continue
        for c in ("unsupported",):
            if x["names"].get(c):
                print(f'\n{b} {c} below: ' + ", ".join(x["names"][c]))
    for b, (t, a) in BENCH.items():
        x = big_top_unknown_vs_below(b, t, a)
        if x and x["names"].get("no-landing-below") and b == "coral-npu":
            print(f'\ncoral unknown-at-top with no landing below: ' + ", ".join(x["names"]["no-landing-below"]))

    print("\n## Depth at which ConsFlow decides a property (shallowest decided assert landing; depth 0 = top)")
    print("Cost by depth is the motivation ladder (coral, artifact/motivation): depth 0 RvvCore 620,319 lines 319 s / 77.7 GB; depth 1 rvv_backend 615,235 lines 316 s / 76.5 GB; depth 2 rvv_backend_decode 88,682 lines 32 s / 4.1 GB; depth 3 decode_unit 44,330 lines 18 s / 3.1 GB; depth 4 decode_unit_ari 14,346 lines 9 s / 2.3 GB.")
    print("| bench | decided properties | depth 1 | depth 2 | depth 3 | depth 4+ | (decided at top only) |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for b, (t, a) in BENCH.items():
        rows = load(ROOT / "log" / b / "verdicts.json")
        depth_of = lambda inst: inst.count(".") - t.count(".")
        hist = collections.Counter(); top_only = 0; decided = 0
        for prop in sorted({r["property"] for r in rows}):
            cand = [r for r in rows if r["property"] == prop and r["status"] in DECIDED]
            if not cand: continue
            decided += 1
            d = min(depth_of(r["instance"]) for r in cand)
            if d == 0 and all(depth_of(r["instance"]) == 0 for r in cand): top_only += 1; continue
            below = [depth_of(r["instance"]) for r in cand if depth_of(r["instance"]) > 0]
            hist[min(4, min(below))] += 1
        print(f'| {b} | {decided} | {hist[1]} | {hist[2]} | {hist[3]} | {hist[4]} | {top_only} |')

if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1:
        main()
    else:
        sys.path.insert(0, str(ROOT))
        from artifact.oneclick.table_adapter import main as oneclick_main
        oneclick_main(["--kind", "baseline_table", *sys.argv[1:]])
