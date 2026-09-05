#!/usr/bin/env python3
"""Peak memory (and wall time) of a formal attempt by hierarchy depth, per benchmark.

Source: the redemption campaign's per-obligation records (`redemption.jsonl`), the only
ledgers that carry `peak_rss_kb` and `seconds` per landing. Depth 0 = the top instance.
Caveats printed with the table: (1) the redemption population is the production-budget
UNKNOWNS retried at the big budget, i.e. the hard tail, not a random sample; (2) a memcap
death's peak is censored at the cap; (3) counts per cell are shown so a mean over three
attempts is not read as a population figure.
"""
import json, statistics, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOP = {"coral-npu": "rvvcore_spec.u_dut", "PLENA_full": "plena_spec.u_plena", "tiny-tpu": "tpu_spec.u_dut"}
ARMS = {  # bench -> redemption.jsonl files
    "coral-npu":  ["redemption-20260813/coral-npu", "redemption-20260813/coral-npu-wholedesign"],
    "PLENA_full": ["redemption-20260813/PLENA_full", "redemption-20260815-plena-wholechip"],
    "tiny-tpu":   ["redemption-20260813/tiny-tpu"],
}

def depth(inst, top):
    return inst.count(".") - top.count(".")

def main():
    print("| bench | depth | attempts | mean peak RSS (GiB) | max peak RSS (GiB) | mean wall (s) | memcap deaths | decided |")
    print("|---|---:|---:|---:|---:|---:|---:|---:|")
    excluded = collections.Counter()
    for bench, arms in ARMS.items():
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
            gib = [r["peak_rss_kb"] / 2**20 for r in rows]
            secs = [r["seconds"] for r in rows]
            memcap = sum(1 for r in rows if "bad_alloc" in r["detail"] or "memory cap" in r["detail"] and r["status"] == "unknown")
            decided = sum(1 for r in rows if r["status"] in ("proved", "refuted"))
            print(f"| {bench} | {d} | {len(rows)} | {statistics.mean(gib):.1f} | {max(gib):.1f} | {statistics.mean(secs):.0f} | {memcap} | {decided} |")
    print("| coral-npu (motivation ladder, single property) | 0 | 1 | 77.5 | 77.5 | 319 | 0 | 1 |")
    print("| coral-npu (motivation ladder, single property) | 1 | 1 | 76.2 | 76.2 | 316 | 0 | 1 |")
    print("| coral-npu (motivation ladder, single property) | 2 | 1 | 4.1 | 4.1 | 32 | 0 | 1 |")
    print("| coral-npu (motivation ladder, single property) | 3 | 1 | 3.1 | 3.1 | 18 | 0 | 1 |")
    print("| coral-npu (motivation ladder, single property) | 4 | 1 | 2.3 | 2.3 | 9 | 0 | 1 |")
    print("\nExcluded as not actually run (wall-cap deferral, or peak < 1 GiB): " + ", ".join(f"{b} depth {d}: {n}" for (b, d), n in sorted(excluded.items())))
    print("Redemption never needed depth >= 2 on coral or depth >= 3 anywhere (production budget already decided those landings), so those cells come from the motivation ladder's single-property measurements (artifact/motivation/EXPECTED.md), labelled as such.")
    print("\nPopulation = production-budget unknowns retried at the redemption budget (600 s; cap min(200 GiB, MemAvailable-30 GiB); PLENA whole-chip arm 1800 s / 205 GB cap). Memcap deaths are censored at the cap. Depth 0 = top instance.")

if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1:
        main()
    else:
        sys.path.insert(0, str(ROOT))
        from artifact.oneclick.table_adapter import main as oneclick_main
        oneclick_main(["--kind", "mem_by_depth", *sys.argv[1:]])
