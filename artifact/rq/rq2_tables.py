#!/usr/bin/env python3
"""RQ2 -- Which assumptions does a local proof actually need?

Reads only frozen ledgers; writes exactly one file, artifact/rq/rq2_tables.md, and prints
it. Every number in the tables is computed here from the raw files; the only hand-measured
figures are the motivation ladder's single-property rows, which are read from
artifact/motivation/EXPECTED.md and labelled as such.

Counting rules (docs/PLAN-evaluation-RQ.md):
  * ASSERTS ONLY -- `assume-only' landings are never outcomes and never in a denominator.
    Assumptions appear here only as what a proof STOOD ON (premise records), and the
    table that inventories them says so.
  * E5 -- one row per property when a property is counted; landings are counted as
    landings and the distinct-property column is printed beside them.
  * Verdict values (proved / refuted / bounded-clean / unknown / unsupported) are never
    merged; reasons are the ledger's own strings.

Sources (relative to the veval repo root):
  log/<bench>/verdicts.json              frozen E4 production ledger (per-landing verdict,
                                         detail string, premise_tier)
  log/<bench>/discharge.json             premise records (what an attempt is fed) and
                                         premise_tiers (per decided landing)
  log/<bench>/sby/<inst>/<label>/cell.json  sby escalation records: wrapper.assumes,
                                         product.premise_lines, budget of the ladder
  log/premise-validation-<bench>/premise_validation.json   premise-faithfulness ledgers
  log/console/assume-ab-20260812.out     the 2026-08-12 assume A/B case study console log
  artifact/motivation/EXPECTED.md        motivation ladder single-property measurements
"""
import collections
import json
import re
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifact" / "rq" / "rq2_tables.md"

BENCH = {  # bench -> (top instance, what the top is)
    "coral-npu":  ("rvvcore_spec.u_dut", "one RVV vector core (one compute unit, not a chip)"),
    "PLENA_full": ("plena_spec.u_plena", "a full accelerator"),
    "tiny-tpu":   ("tpu_spec.u_dut",     "a small systolic unit"),
}
PREMISE_LEDGER = {b: ROOT / "log" / f"premise-validation-{b}" / "premise_validation.json" for b in BENCH}
# Other copies of the same ledger that must agree with the one above (asserted below).
PREMISE_LEDGER_COPIES = {
    "tiny-tpu": [ROOT / "log/premise-validation-tiny-tpu-batched/premise_validation.json",
                 ROOT / "log/tiny-tpu/premise_validation.json"],
}
AB_LOG = ROOT / "log" / "console" / "assume-ab-20260812.out"
MOTIVATION = ROOT / "artifact" / "motivation" / "EXPECTED.md"

ASSUMING = re.compile(r"assuming (\d+) environment constraint\(s\)(?: and (\d+) derived premise\(s\))?")
RECORD = re.compile(r"record: (\S+)")
TIERS = ("unconditional", "conditional-granted", "conditional-undecided", "conditional-refuted")
VERDICTS = ("proved", "refuted", "bounded-clean", "unknown", "unsupported")
# Premise-record classes, named after the ledger's own fields. The tool's tier rule
# (src/lowering/AssumptionDependencies.h) takes the WORST class among the records fed to an attempt:
# refuted > undecided > granted-over-driven > everything else (= unconditional).
CLASSES = ("host-promise, no internal driver", "host-promise, driven elsewhere inside",
           "host-promise, granted over a net this instance drives", "proved upstream",
           "undecided upstream", "refuted upstream")
TIER_OF_WORST = {"refuted upstream": "conditional-refuted", "undecided upstream": "conditional-undecided",
                 "host-promise, granted over a net this instance drives": "conditional-granted"}
CLASS_RANK = {c: i for i, c in enumerate(CLASSES)}


def load_json(path):
    return json.load(open(path))


def record_class(rec):
    c = rec["classification"]
    if c == "refuted":
        return "refuted upstream"
    if c == "undecided":
        return "undecided upstream"
    if c == "proved":
        return "proved upstream"
    assert c == "host-promise", c
    if rec["granted_over_driven"]:
        return "host-promise, granted over a net this instance drives"
    if rec["internally_driven"]:
        return "host-promise, driven elsewhere inside"
    return "host-promise, no internal driver"


def records_by_instance(discharge):
    by = collections.defaultdict(list)
    for rec in discharge["discharge"]:
        by[rec["instance"]].append(rec)
    return by


def tier_from_records(recs):
    worst = max((record_class(r) for r in recs), key=lambda c: CLASS_RANK[c], default=CLASSES[0])
    return TIER_OF_WORST.get(worst, "unconditional")


def carried(row, recs):
    """(k environment assumptions, m derived premises, engine, sby budget or None).

    In-process rows print `assuming k environment constraint(s) and m derived premise(s)'
    in their detail string. sby-escalated rows do not; their cell.json lists the wrapper's
    assumes, of which `sigma_tie_*' are the exporter's derived tie-offs, and
    product.premise_lines the derived reset premise. For those rows
      k = wrapper.assumes minus the sigma_tie_* entries,
      m = len(product.premise_lines) + number of sigma_tie_* entries,
    and the record's wrapper.derived_premises field is NOT the source (it is empty in every
    escalation record -- asserted). The sby reading of m is asserted equal to the
    independent reading wrapper.premise_witnesses minus the authored assumes, and the
    witnesses that are not authored assumes are asserted to be exactly the tie-offs plus
    one label per premise line. Both k readings are checked against the premise records at
    the instance (the premise set used by the historical embedded checker)."""
    labels = {r["property"].split(".")[-1] for r in recs}
    m = ASSUMING.search(row["detail"])
    if m:
        k, derived = int(m.group(1)), int(m.group(2) or 0)
        assert k == len(recs), (row["instance"], row["property"], k, len(recs))
        return k, derived, row["detail"].split(";")[0], None
    record = RECORD.search(row["detail"]).group(1)
    path = Path(record)
    if not path.is_absolute():
        path = ROOT / path
    if not path.exists() and "/log/" in record:
        path = ROOT / record[record.index("/log/") + 1:]
    cell = load_json(path)
    env = [a for a in cell["wrapper"]["assumes"] if not a.startswith("sigma_tie_")]
    ties = [a for a in cell["wrapper"]["assumes"] if a.startswith("sigma_tie_")]
    assert set(env) == labels, (row["instance"], row["property"], set(env) ^ labels)
    assert cell["wrapper"]["assume_count"] == len(env) + len(ties), (row["instance"], row["property"])
    assert cell["wrapper"]["derived_premises"] == [], (row["instance"], row["property"], cell["wrapper"]["derived_premises"])
    lines = cell["product"]["premise_lines"]
    assert cell["wrapper"]["product_premise_lines"] == lines, (row["instance"], row["property"])
    witnesses = [x["label"] for x in cell["wrapper"]["premise_witnesses"]]
    others = [l for l in witnesses if l not in env and l not in ties]
    assert len(witnesses) == len(env) + len(ties) + len(others), (row["instance"], row["property"])
    assert len(others) == len(lines) and all(any(o in line for line in lines) for o in others), \
        (row["instance"], row["property"], others, lines)
    derived = len(lines) + len(ties)
    assert derived == len(witnesses) - len(env), (row["instance"], row["property"], derived, len(witnesses), len(env))
    budget = (cell["request"]["wall_limit_s"], cell["request"]["address_space_bytes"] // 2**30)
    return len(env), derived, row["engine"], (budget, len(lines), len(ties))


def budget_strings(rows):
    """The per-attempt budget as the ledger itself names it."""
    t = collections.Counter(x for r in rows for x in re.findall(r"timeout (\d+s)", r["detail"]))
    m = collections.Counter(x for r in rows for x in re.findall(r"memory cap (\S+?)\b", r["detail"]))
    return dict(t), dict(m)


def analyse(bench):
    top, _ = BENCH[bench]
    rows = load_json(ROOT / "log" / bench / "verdicts.json")["verdicts"]
    discharge = load_json(ROOT / "log" / bench / "discharge.json")
    recs = records_by_instance(discharge)
    asserts = [r for r in rows if r["status"] != "assume-only"]
    proved = [r for r in asserts if r["status"] == "proved"]

    # --- premise tiers: verdicts.premise_tier vs discharge.json premise_tiers vs the rule
    tiers_ledger = {(x["instance"], x["property"]): x["tier"] for x in discharge["premise_tiers"]}
    decided = [r for r in asserts if r["premise_tier"]]
    assert {(r["instance"], r["property"]) for r in decided} == set(tiers_ledger), bench
    for r in decided:
        assert tiers_ledger[(r["instance"], r["property"])] == r["premise_tier"], (bench, r["property"])
        assert tier_from_records(recs[r["instance"]]) == r["premise_tier"], (bench, r["instance"], r["property"])
    assert all(r["premise_tier"] == "" for r in asserts if r["status"] not in ("proved", "refuted", "bounded-clean", "unsupported")), bench
    tier_by_verdict = {v: collections.Counter(r["premise_tier"] for r in asserts if r["status"] == v and r["premise_tier"])
                       for v in VERDICTS}

    # --- assumptions carried by each proved landing
    per = []
    sby_budgets = set()
    sby_m = collections.Counter()  # (instance, premise lines, tie-offs) -> sby-escalated proved landings
    for r in proved:
        k, m, engine, sby = carried(r, recs[r["instance"]])
        if sby:
            budget, n_lines, n_ties = sby
            sby_budgets.add(budget)
            sby_m[(r["instance"], n_lines, n_ties)] += 1
        classes = collections.Counter(record_class(x) for x in recs[r["instance"]])
        per.append(dict(property=r["property"], instance=r["instance"], k=k, derived=m, engine=engine, sby=bool(sby),
                        tier=r["premise_tier"], classes=classes, depth=r["instance"].count(".") - top.count(".")))
    # the sby-escalated proved landings are exactly the proved rows whose detail lacks the `assuming ...' string
    assert sum(sby_m.values()) == sum(1 for p in per if p["sby"]) == sum(1 for r in proved if not ASSUMING.search(r["detail"])), bench
    k_hist = collections.Counter(p["k"] for p in per)
    m_hist = collections.Counter(p["derived"] for p in per)
    with_k = [p for p in per if p["k"] >= 1]
    assert k_hist[0] + len(with_k) == len(proved), bench
    assert sum(k_hist.values()) == len(proved) and sum(m_hist.values()) == len(proved), bench
    tier_proved = collections.Counter(p["tier"] for p in per)
    assert sum(tier_proved.values()) == len(proved), bench
    # a proof carrying a granted-over-driven premise can never be unconditional (fix-B rule)
    for p in per:
        assert (p["classes"]["host-promise, granted over a net this instance drives"] > 0) == (p["tier"] == "conditional-granted") \
            or p["tier"] in ("conditional-undecided", "conditional-refuted"), p

    # --- premise-record inventory (NOT outcomes)
    records = discharge["discharge"]
    inv = collections.Counter(record_class(x) for x in records)
    assert sum(inv.values()) == len(records), bench
    s = discharge["summary"]
    assert s["host_promise"] == sum(v for c, v in inv.items() if c.startswith("host-promise")), bench
    assert s["proved"] == inv["proved upstream"] and s["refuted"] == inv["refuted upstream"] \
        and s["undecided"] == inv["undecided upstream"], bench
    assert s["granted_over_driven"] == inv["host-promise, granted over a net this instance drives"], bench
    assert s["driven_elsewhere"] == sum(1 for x in records if x["internally_driven"]), bench
    assume_only = [r for r in rows if r["status"] == "assume-only"]
    assert {(r["instance"], r["property"]) for r in assume_only} <= {(x["instance"], x["property"]) for x in records}, bench
    hosting = {p["instance"] for p in with_k}
    inv_hosting = collections.Counter(record_class(x) for i in hosting for x in recs[i])

    timeouts, memcaps = budget_strings(rows)
    return dict(bench=bench, top=top, rows=len(rows), asserts=len(asserts), assume_only=len(assume_only),
                proved=len(proved), per=per, with_k=with_k, k_hist=k_hist, m_hist=m_hist,
                tier_proved=tier_proved, tier_by_verdict=tier_by_verdict, decided=len(decided),
                inventory=inv, records=len(records), distinct_assumes=len({x["property"] for x in records}),
                inv_hosting=inv_hosting, hosting=hosting, recs=recs,
                timeouts=timeouts, memcaps=memcaps, sby_budgets=sby_budgets, sby_m=sby_m)


def premise_validation(bench):
    path = PREMISE_LEDGER[bench]
    d = load_json(path)
    obl = d["obligations"]
    s = d["summary"]
    verdicts = collections.Counter(o["verdict"] for o in obl)
    kinds = collections.Counter(o["kind"] for o in obl)
    kind_verdict = collections.Counter((o["kind"], o["verdict"]) for o in obl)
    assert s["obligations"] == len(obl) == sum(verdicts.values()) == sum(kinds.values()), bench
    for v in ("proved", "refuted", "unknown", "unconstructible"):
        assert s[v] == verdicts.get(v, 0), (bench, v)
    assert set(verdicts) <= {"proved", "refuted", "unknown", "unconstructible"}, (bench, set(verdicts))
    assert s["trust"] == len(d["trust"]), bench
    trust_kinds = collections.Counter(t["kind"] for t in d["trust"])
    # reasons for the non-proved obligations, in the ledger's own words
    reasons = collections.Counter((o["verdict"], o["detail"]) for o in obl if o["verdict"] != "proved")
    assert sum(reasons.values()) == s["refuted"] + s["unknown"] + s["unconstructible"], bench
    copies = []
    for copy in PREMISE_LEDGER_COPIES.get(bench, []):
        c = load_json(copy)
        assert set(c) == set(d), (bench, copy)
        for key in d:
            if key != "obligations":
                assert c[key] == d[key], (bench, copy, key)
        assert len(c["obligations"]) == len(obl), (bench, copy)
        seconds_differ = 0
        for x, y in zip(obl, c["obligations"]):
            assert set(x) == set(y), (bench, copy)
            for f in x:
                if f == "seconds":
                    seconds_differ += x[f] != y[f]
                else:
                    assert x[f] == y[f], (bench, copy, f, x["obligation"])
        byte_identical = copy.read_bytes() == path.read_bytes()
        assert byte_identical == (seconds_differ == 0), (bench, copy)
        copies.append(dict(path=copy.relative_to(ROOT), byte_identical=byte_identical, seconds_differ=seconds_differ))
    return dict(bench=bench, path=path.relative_to(ROOT), summary=s, verdicts=verdicts, kinds=kinds,
                kind_verdict=kind_verdict, trust_kinds=trust_kinds, reasons=reasons, copies=copies)


ARM_HEADER = re.compile(r"^==== ARM ([^:]+): (.*) ====$")
ARM_EXIT = re.compile(r"^ARM-([A-Z0-9]+)-EXIT=(\d+)$")
PROVE_LINE = re.compile(r"^prove (\S+) -> (\S+) : (\S+)\s+(\S+) \((.*)\)(?:\s+([\d.]+)s)?\s*$")
SUMMARY_LINES = (re.compile(r"^\d+ full, \d+ partial, \d+ blocked;"),
                 re.compile(r"^\d+ assertion\(s\) and \d+ assumption\(s\)"),
                 re.compile(r"^assume-only: \d+ landing\(s\)"),
                 re.compile(r"^wrote \d+ verdict\(s\) to "),
                 re.compile(r"^discharge: "),
                 re.compile(r"^premise tiers: "),
                 re.compile(r"^note: "),
                 re.compile(r"^real\t"))


def assume_ab():
    """Per-arm facts of the 2026-08-12 assume A/B, parsed from the console log's own lines."""
    arms, cur = [], None
    with open(AB_LOG, errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            h = ARM_HEADER.match(line)
            if h:
                cur = dict(arm=h.group(1), header=line, summary=[], proves=[], exit=None)
                arms.append(cur)
                continue
            if cur is None:
                continue
            e = ARM_EXIT.match(line)
            if e:
                cur["exit"] = int(e.group(2))
                cur = None
                continue
            p = PROVE_LINE.match(line)
            if p:
                m = ASSUMING.search(p.group(5))
                cur["proves"].append(dict(property=p.group(1), instance=p.group(2), module=p.group(3),
                                          status=p.group(4), detail=p.group(5), seconds=p.group(6),
                                          k=int(m.group(1)) if m else None, derived=int(m.group(2) or 0) if m else None))
                continue
            if any(s.match(line) for s in SUMMARY_LINES):
                cur["summary"].append(line)
    assert arms, AB_LOG
    for a in arms:
        assert a["exit"] == 0, (a["arm"], a["exit"])
        a["counts"] = collections.Counter(p["status"] for p in a["proves"])
        assert set(a["counts"]) <= set(VERDICTS), a["counts"]
        decided = [l for l in a["summary"] if l.startswith("premise tiers: ")]
        assert len(decided) == 1, a["arm"]
        n = int(re.match(r"premise tiers: (\d+) decided verdict", decided[0]).group(1))
        assert n == sum(v for s, v in a["counts"].items() if s in ("proved", "refuted", "bounded-clean", "unsupported")), (a["arm"], n, a["counts"])
    return arms


def motivation_pair():
    """The motivation ladder's depth-0 with/without-assume rows, quoted from EXPECTED.md."""
    rows = {}
    for line in open(MOTIVATION):
        if line.startswith("| 0 (with assumes) |") or line.startswith("| 0 (no assumes) |"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            rows[cells[0]] = cells
    assert set(rows) == {"0 (with assumes)", "0 (no assumes)"}, set(rows)
    return rows


def fmt_hist(hist, var):
    return ", ".join(f"{var}={k}: {n}" for k, n in sorted(hist.items()))


def fmt_budget(a):
    """The per-attempt budget strings of one bench, as `string` (n detail strings)."""
    parts = [f"`timeout {t}` ({n})" for t, n in sorted(a["timeouts"].items())]
    parts += [f"`memory cap {m}` ({n})" for m, n in sorted(a["memcaps"].items())]
    return ", ".join(parts)


def fmt_sby_m(a):
    """How m was read for the sby-escalated proved landings of one bench."""
    return "; ".join(f"{n} at `{inst}`: m = {n_lines} reset-initial premise line(s) + {n_ties} `sigma_tie_*` tie-off(s) = {n_lines + n_ties}"
                     for (inst, n_lines, n_ties), n in sorted(a["sby_m"].items()))


def main():
    A = {b: analyse(b) for b in BENCH}
    PV = {b: premise_validation(b) for b in BENCH}
    arms = assume_ab()
    ladder = motivation_pair()
    L = []
    w = L.append

    w("# RQ2 -- Which assumptions does a local proof actually need?")
    w("")
    w(f"Generated by `artifact/rq/rq2_tables.py` from the frozen ledgers under `log/`; every number below is computed "
      f"by that script except the motivation-ladder rows of Table 5b, which are single-property measurements quoted "
      f"from `{MOTIVATION.relative_to(ROOT)}` and labelled as such. Asserts only: `assume-only` landings are never "
      f"outcomes and never in a denominator. Tops: " + "; ".join(f"{b} `{t}` = {what}" for b, (t, what) in BENCH.items()) + ".")
    w("")
    w("Vocabulary. A *landing* is one generated local property at one instance (a verdict row). A landing *carries* "
      "k environment assumptions = the premise records at its instance, which is exactly the set the engine is fed "
      "(`discharge.json` `discharge` list, one record per assumed landing usable as a premise); the in-process ledger "
      "prints the same k in its detail string (`assuming k environment constraint(s) and m derived premise(s)`), and "
      "for sby-escalated rows k is read from the sby record's `wrapper.assumes` minus the exporter's derived `sigma_tie_*` "
      "tie-offs. Both readings were checked against the premise records for every proved landing (assertion in the "
      "script). *Derived premises* (m) are the tool's own reset-initial / queue-clamp / tie-off premises, not authored "
      "assumptions; for in-process rows m is the detail string's `m derived premise(s)`, for sby-escalated rows it is "
      "the sby record's `product.premise_lines` (the reset-initial premise) plus its `sigma_tie_*` tie-offs, asserted "
      "equal to `wrapper.premise_witnesses` minus the authored assumes (the record's `wrapper.derived_premises` field "
      "is empty in every escalation record and is not used). The *premise tier* of a decided landing is the tool's rule (src/lowering/AssumptionDependencies.h): the worst "
      "class among the premises it stood on -- refuted upstream > undecided upstream > host-promise granted over a "
      "net the instance itself drives > everything else (`unconditional`: every premise is proved upstream or is a "
      "disclosed host promise).")
    w("")

    # ------------------------------------------------------------------ Table 1
    w("## Table 1. Proved assert landings by number of environment assumptions carried (k)")
    w("")
    w("| bench | assert landings (rows minus assume-only) | proved landings | k = 0 | k >= 1 | distinct properties among k >= 1 | k >= 1 at top / below top | k distribution (k: landings) | mean k over k >= 1 | derived premises m (m: landings) |")
    w("|---|---:|---:|---:|---:|---:|---|---|---:|---|")
    for b, a in A.items():
        wk = a["with_k"]
        at_top = sum(1 for p in wk if p["depth"] == 0)
        mean_k = f"{statistics.mean(p['k'] for p in wk):.1f}" if wk else "-"
        w(f"| {b} | {a['asserts']} | {a['proved']} | {a['k_hist'][0]} | {len(wk)} | {len({p['property'] for p in wk})} | "
          f"{at_top} / {len(wk) - at_top} | {fmt_hist(a['k_hist'], 'k')} | {mean_k} | {fmt_hist(a['m_hist'], 'm')} |")
    w("")
    w("Population: every `proved` assert landing in the frozen E4 ledger `log/<bench>/verdicts.json` (coral "
      f"{A['coral-npu']['rows']} rows of which {A['coral-npu']['assume_only']} assume-only; PLENA {A['PLENA_full']['rows']} / "
      f"{A['PLENA_full']['assume_only']}; tiny-tpu {A['tiny-tpu']['rows']} / {A['tiny-tpu']['assume_only']}). Budget: the "
      "production per-attempt budget as the ledgers name it -- the budget strings in the detail column, with the "
      "number of detail strings carrying each: "
      + "; ".join(f"{b}: {fmt_budget(a)}" for b, a in A.items())
      + "; sby-escalated proofs ran the escalation ladder with wall limit / address space = "
      + "; ".join(f"{b}: " + ", ".join(f"{w} s / {g} GiB" for w, g in sorted(a['sby_budgets'])) for b, a in A.items() if a['sby_budgets'])
      + " (read from their cell.json). `k = 0` means the proof was fed no authored assumption at all (it may still "
      "carry derived premises, column m). The last column is the distribution of m, NOT of k: `m=3: 6` reads six "
      "proved landings carried three derived premises each. m is read from the in-process detail string "
      "(`... and m derived premise(s)`), and for the sby-escalated proved landings, whose detail has no such string, "
      "from the sby record as `product.premise_lines` + the `sigma_tie_*` tie-offs among `wrapper.assumes` -- "
      + "; ".join(f"{b}: {fmt_sby_m(a)}" for b, a in A.items() if a["sby_m"])
      + " (the record's `wrapper.derived_premises` field is empty in every escalation record and is not the source; "
      "the reading is asserted equal to `wrapper.premise_witnesses` minus the authored assumes for every such row). "
      "Counting: landings, with the distinct-property column beside them (E5); a "
      "property proved at several instances appears once per instance in the landing columns and once in the property "
      "column. What this table does NOT show: whether a carried assumption was NECESSARY -- the ledger records what "
      "the engine was fed, not what the proof used (that is campaign N7); nor whether the proved implication is "
      "vacuous under its assumptions (a witness pass); refuted, bounded-clean, unknown and unsupported landings are "
      "not in this table.")
    w("")

    # ------------------------------------------------------------------ Table 2
    w("## Table 2. Premise tier of proved assert landings")
    w("")
    w("| bench | proved landings | unconditional | conditional-granted | conditional-undecided | conditional-refuted |")
    w("|---|---:|---:|---:|---:|---:|")
    for b, a in A.items():
        t = a["tier_proved"]
        assert sum(t[x] for x in TIERS) == a["proved"], b
        w(f"| {b} | {a['proved']} | " + " | ".join(str(t[x]) for x in TIERS) + " |")
    w("")
    w("### Table 2b. Premise tier by verdict value (every decided assert landing; verdict values never merged)")
    w("")
    w("| bench | verdict | landings | unconditional | conditional-granted | conditional-undecided | conditional-refuted |")
    w("|---|---|---:|---:|---:|---:|---:|")
    for b, a in A.items():
        total = 0
        for v in VERDICTS:
            t = a["tier_by_verdict"][v]
            if not t:
                continue
            n = sum(t.values())
            assert n == sum(t[x] for x in TIERS), (b, v)
            total += n
            w(f"| {b} | {v} | {n} | " + " | ".join(str(t[x]) for x in TIERS) + " |")
        assert total == a["decided"], b
    w("")
    w("Source: the `premise_tier` field of `log/<bench>/verdicts.json`. The script asserts that it agrees row for row "
      "with `log/<bench>/discharge.json` `premise_tiers` (" + ", ".join(f"{b} {a['decided']} decided landings" for b, a in A.items())
      + "; no disagreement) AND with a recomputation of the tool's tier rule from the premise records at each "
      "instance, so the three sources are one source. Population: all decided assert landings (proved / refuted / "
      "bounded-clean / unsupported carry a tier; `unknown` and assume-only carry none). Budget as in Table 1. A "
      "`conditional-granted` proof stood on an authored assumption over a net the checked instance itself drives -- "
      "ruled trust, so the verdict stands, but the tier says it is not unconditional. What this does NOT show: which "
      "of the carried premises the proof actually needed (N7), and for `conditional-refuted` rows (PLENA refutations "
      "only) whether the refuting input is producible by the real environment (N8).")
    w("")

    # ------------------------------------------------------------------ Table 3
    w("## Table 3. Premise-record inventory: what the attempts were fed (assumptions are NOT outcomes)")
    w("")
    w("| bench | premise records | distinct authored assume properties | " + " | ".join(CLASSES) + " | records at instances hosting a proved k >= 1 landing |")
    w("|---|---:|---:|" + "---:|" * len(CLASSES) + "---:|")
    for b, a in A.items():
        inv = a["inventory"]
        w(f"| {b} | {a['records']} | {a['distinct_assumes']} | " + " | ".join(str(inv[c]) for c in CLASSES)
          + f" | {sum(a['inv_hosting'].values())} ({', '.join(f'{c}: {n}' for c, n in sorted(a['inv_hosting'].items(), key=lambda kv: CLASS_RANK[kv[0]]))}) |")
    w("")
    w("Population: the `discharge` list of `log/<bench>/discharge.json` -- one record per landing usable as a premise "
      "(every `assume-only` landing plus assumptions whose asserted copy is owned at another instance). These are "
      "premises, not obligations: they are not in any verdict denominator anywhere in this document. Class names are "
      "the ledger's own fields: `classification` (host-promise / proved / refuted / undecided = the fate of the "
      "assumption's asserted copy elsewhere), `internally_driven` (some instance inside the design drives what the "
      "assumption names but was never asked, because the author wrote `assume`), `granted_over_driven` (granted at a "
      "driver of what it names -- the fix-B tier trigger). Budget as in Table 1. What this does NOT show: whether any "
      "host promise is TRUE of the real environment (they are disclosed trust, validated only for faithfulness of "
      "their transported copies in Table 4).")
    w("")

    # ------------------------------------------------------------------ Table 4
    w("## Table 4. Premise-faithfulness validation (`--validate-premises` ledgers)")
    w("")
    w("| bench | ledger | obligations | proved | refuted | unknown | unconstructible | trust entries (kind: n) | obligation kinds (kind: proved / refuted / unknown / unconstructible) | reasons for non-proved obligations (ledger's own detail string: n) |")
    w("|---|---|---:|---:|---:|---:|---:|---|---|---|")
    tot = collections.Counter()
    for b, p in PV.items():
        s = p["summary"]
        for v in ("obligations", "proved", "refuted", "unknown", "unconstructible"):
            tot[v] += s[v]
        kinds = "; ".join(f"{k}: " + " / ".join(str(p["kind_verdict"][(k, v)]) for v in ("proved", "refuted", "unknown", "unconstructible"))
                          for k, _ in sorted(p["kinds"].items(), key=lambda kv: -kv[1]))
        trust = ", ".join(f"{k}: {n}" for k, n in sorted(p["trust_kinds"].items()))
        reasons = "; ".join(f"{v}: `{d}`: {n}" for (v, d), n in sorted(p["reasons"].items(), key=lambda kv: (kv[0][0], -kv[1])))
        w(f"| {b} | `{p['path']}` | {s['obligations']} | {s['proved']} | {s['refuted']} | {s['unknown']} | {s['unconstructible']} | {trust} | {kinds} | {reasons} |")
    assert tot["obligations"] == tot["proved"] + tot["refuted"] + tot["unknown"] + tot["unconstructible"]
    w(f"| all three | | {tot['obligations']} | {tot['proved']} | {tot['refuted']} | {tot['unknown']} | {tot['unconstructible']} | | | |")
    w("")
    copies = "; ".join(f"{b}: " + ", ".join(
        f"`{c['path']}` " + ("byte-identical" if c["byte_identical"] else
                             f"identical in every field of every obligation except `seconds`, which differs on {c['seconds_differ']} of {p['summary']['obligations']} obligations (verdicts, details, kinds, summary and trust identical)")
        for c in p["copies"]) for b, p in PV.items() if p["copies"])
    w("Population: every premise-faithfulness obligation in the ledgers named in the table (one obligation per "
      "transported copy of an authored assumption (`assume-copy`), of the reset contract (`reset-contract-copy`), or "
      "of a derived premise (`derived-tie-off`, `derived-clamp`), each asked as an ASSERT in its ancestor context). "
      "`refuted` = a transported premise was shown NOT to follow from its ancestor's premise set (a transport "
      "unfaithfulness) -- zero in every ledger. `unknown` and `unconstructible` obligations are broken down by the "
      "ledger's own detail strings in the last column (the budget they hit, or why no justifying context could be "
      "built). `trust` "
      "entries are the top-boundary facts nobody inside owes (host promises and the reset contract at the top), "
      "disclosed and not counted as obligations. Budget: the obligation attempts' own per-attempt budget as recorded "
      "in their detail strings. Copies of the same ledger elsewhere are identical to the one cited up to per-obligation "
      "timing (asserted field by field: " + copies +
      "). What this does NOT show: that a host promise holds of the real environment, or that an `unknown` "
      "obligation would prove with more budget.")
    w("")

    # ------------------------------------------------------------------ Table 5
    w("## Table 5. Assume A/B case study (2026-08-12 console log): per-arm verdicts as the log printed them")
    w("")
    w("| arm (log header, verbatim) | prove lines: proved / refuted / unknown / bounded-clean / unsupported | landing (property @ instance) | verdict | k carried | derived premises | seconds |")
    w("|---|---|---|---|---:|---:|---:|")
    for a in arms:
        c = a["counts"]
        counts = " / ".join(str(c[v]) for v in VERDICTS)
        if not a["proves"]:
            w(f"| `{a['header']}` | {counts} | - | - | - | - | - |")
        for p in a["proves"]:
            w(f"| `{a['header']}` | {counts} | {p['property']} @ {p['instance']} | {p['status']} | {p['k']} | {p['derived']} | {p['seconds'] or '-'} |")
    w("")
    w(f"Source: `{AB_LOG.relative_to(ROOT)}`, parsed by arm (`==== ARM ...` header to `ARM-...-EXIT=`; all exits 0). "
      "The log's own per-arm summary lines, verbatim:")
    w("")
    for a in arms:
        w(f"- `{a['header']}`")
        for s in a["summary"]:
            w(f"    - `{s}`")
    w("")
    w("Population: this is ONE property (`rvvcore_supported_vtype_no_vill` at the coral frontend; the frozen E4 row "
      "carries 48 assumptions and 2 derived premises) plus the two pre-registered backup properties, at the production "
      "budget stated in the pre-registration (60 s / 32 GiB, k-induction, no escalation). Arm A is the production path "
      "with the full transported environment; B1 the production path with the 48 authored assumes filtered out "
      "(reset contract and derived premises kept -- the log's `note:` line says why); B2 a stand-alone wrapper harness "
      "with the reset contract only. Every arm PROVED the landing. What this does NOT show: a population-level "
      "ablation -- it is a single-property (plus two backups) case study and cannot be read as \"assumptions change no "
      "verdict\" for the other proved landings; it also says nothing about time or memory (the log's pre-registration "
      "declares the machine was shared for the whole window).")
    w("")
    w("### Table 5b. Motivation ladder, depth 0 with vs without authored assumes (single property, hand-measured)")
    w("")
    w("| row (as in EXPECTED.md) | instance | verdict | attempt wall | peak RSS |")
    w("|---|---|---|---|---|")
    for name in ("0 (with assumes)", "0 (no assumes)"):
        c = ladder[name]
        w("| " + " | ".join(c) + " |")
    w("")
    w(f"Source: `{MOTIVATION.relative_to(ROOT)}`, quoted verbatim -- these are the motivation ladder's single-property "
      "measurements (`rvvcore_decode_map_vadd` at coral's top, 1200 s prove timeout, 200 GB cap), NOT computed by this "
      "script and NOT a population figure. EXPECTED.md marks the no-assumes row provisional (the recording run was "
      "launched twice in parallel). What it does NOT show: anything about the assumption-carrying landings of Table 6, "
      "whose property is assume-free at depth 0.")
    w("")

    # ------------------------------------------------------------------ Table 6
    w("## Table 6. Every proved landing that carries k >= 1 environment assumptions (the N7 population)")
    w("")
    w("| bench | property | instance | engine | k carried | derived premises | premise tier | carried assumptions by class |")
    w("|---|---|---|---|---:|---:|---|---|")
    n7 = collections.Counter()
    for b, a in A.items():
        for p in sorted(a["with_k"], key=lambda p: (p["instance"], p["property"])):
            classes = "; ".join(f"{c}: {n}" for c, n in sorted(p["classes"].items(), key=lambda kv: CLASS_RANK[kv[0]]))
            assert sum(p["classes"].values()) == p["k"], p
            w(f"| {b} | {p['property'].split('.')[-1]} | {p['instance']} | {p['engine']} | {p['k']} | {p['derived']} | {p['tier']} | {classes} |")
            n7[(b, "landings")] += 1
            n7[(b, "sum k")] += p["k"]
            n7[(b, "properties")] = len({q["property"] for q in a["with_k"]})
    w("")
    w("N7 sizing computed from this table (upper bound on module-level re-proofs for a greedy add-back = landings + sum of k): "
      + "; ".join(f"{b}: {n7[(b, 'landings')]} landings ({n7[(b, 'properties')]} properties), sum k = {n7[(b, 'sum k')]}, "
                  f"bound {n7[(b, 'landings')] + n7[(b, 'sum k')]}" for b in BENCH)
      + f"; total bound {sum(n7[(b, 'landings')] + n7[(b, 'sum k')] for b in BENCH)}.")
    w("")
    w("Population: the k >= 1 column of Table 1, one row per landing (property x instance), with the distinct-property "
      "count in the sizing line (E5). `engine` is the ledger's own string (in-process `k-induction, k=10`, or the sby "
      "escalation engine). `derived premises` is m as defined under Table 1: the in-process detail string's count, or "
      "for the sby rows (" + ", ".join(f"{b} {sum(1 for p in a['with_k'] if p['sby'])}" for b, a in A.items() if any(p['sby'] for p in a['with_k']))
      + ") `product.premise_lines` + `sigma_tie_*` tie-offs of the sby record, never its empty `wrapper.derived_premises` "
      "field. Budget as in Table 1. The class column partitions the k carried assumptions by the "
      "Table 3 classes. What this does NOT show: which of the k were necessary (N7), whether the proof is vacuous "
      "under them (witness pass), and -- for the coral top rows -- that they are proofs of the whole compute unit "
      "under its full authored boundary, not module-local proofs.")
    w("")
    w("### Assumption sets by instance (labels of the premise records fed to the k >= 1 proofs above)")
    w("")
    for b, a in A.items():
        for inst in sorted(a["hosting"]):
            recs = sorted(a["recs"][inst], key=lambda x: (CLASS_RANK[record_class(x)], x["property"]))
            w(f"- {b} `{inst}` ({len(recs)}): " + ", ".join(f"{x['property'].split('.')[-1]} [{record_class(x)}]" for x in recs))
    w("")

    # ------------------------------------------------------------------ not derivable
    w("## Not derivable from the frozen data")
    w("")
    for item in (
        "Minimal necessary assumption set per landing (carried k vs necessary k', and which ones): the ledgers record what "
        "the engine was FED, never what the proof USED; needs the N7 re-proof campaign (bound above).",
        "For each necessary assumption, whether it is discharged upstream / a host promise / refuted upstream AS USED by "
        "the proof: the class mix in Table 6 is of the fed set, not of the necessary subset (N7 output).",
        "Vacuity of proved implications under their premises (is the antecedent reachable?): no witness pass exists in any "
        "ledger; needs a bounded-witness campaign.",
        "A population-level assume ablation (re-proving every proved landing with the environment stripped): the "
        "2026-08-12 A/B is one property plus two backups; the motivation ladder pair is one assume-free property at depth 0.",
        "Time and memory cost of carrying assumptions per landing: E4 verdicts.json records neither seconds nor "
        "peak_rss_kb; the A/B log's seconds are declared indicative (shared machine); the redemption ledgers that do "
        "record them retried the UNKNOWN tail, not the proved-with-assumptions landings.",
        "Truth of the host promises in the real environment: premise validation (Table 4) checks faithfulness of the "
        "transported copies against the ancestor's premise set, not the top-boundary facts themselves (they are `trust`).",
        "Whether an `unknown` premise-validation obligation would prove with more budget (Table 4 unknown column).",
        "For PLENA's conditional-refuted refutations, whether the refuting input is environment-producible (campaign N8, "
        "not RQ2 but the same claim boundary).",
    ):
        w(f"- {item}")
    w("")

    text = "\n".join(L)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(text)
    print(text, end="")


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1:
        main()
    else:
        sys.path.insert(0, str(ROOT))
        from artifact.oneclick.table_adapter import main as oneclick_main
        oneclick_main(["--kind", "rq2_tables", *sys.argv[1:]])
