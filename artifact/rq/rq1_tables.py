#!/usr/bin/env python3
"""RQ1 -- Can ConsFlow automatically produce checkable local properties?

Reads only frozen ledgers; writes artifact/rq/rq1_tables.md and prints it. Every number
in the output is computed here from the raw files (no hand-typed figures).

Vocabulary (docs/PLAN-evaluation-RQ.md): I = a source intent, i.e. an authored top-level
ASSERT; an authored ASSUME is shown separately and is never an obligation; a LANDING is one
row of log/<bench>/verdicts.json, i.e. property I written out at one module instance; an
ASSERT LANDING is a landing whose status is not `assume-only'.

Rules applied:
  * asserts only -- `assume-only' landings are never outcomes and never in denominators;
  * counting law E5 -- one row per property; per-property tables never sum landings across
    nested views; pair-level tables say "pairs" and are never read as properties;
  * verdict values proved / refuted / bounded-clean / unknown / unsupported are never merged;
  * stop reasons are the ledgers' own strings (Tier-2 notes, transport.json signal notes,
    symeval.json `reason'), never codes invented here.

Sources (relative to the veval repo root):
  log/<bench>/verdicts.json                 frozen E4 production ledger (landings + verdicts)
  log/<bench>/transport.json                every (property x instance) transport record
  Result/<bench>Spec/Tier2/*_notes.md       one notice per instance below the top: what stopped
                                            each property that did not arrive whole
  log/n5b-20260823/<bench>/symeval.json     N5b symbolic-evaluator records (refusals by `reason')
"""
import json, re, statistics, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifact" / "rq" / "rq1_tables.md"

BENCH = {  # bench -> (top instance, Result spec dir, what the top instance is)
    "coral-npu":  ("rvvcore_spec.u_dut", "coral-npuSpec", "one RVV vector core: a compute unit, not a chip"),
    "PLENA_full": ("plena_spec.u_plena", "PLENA_fullSpec", "a full accelerator"),
    "tiny-tpu":   ("tpu_spec.u_dut",     "tiny-tpuSpec",   "a small systolic unit"),
}
# The transport and symeval ledgers also carry a tool-synthesised reset contract; it is not an
# authored intent, has no verdict landing, and is excluded from every table (reported once, by name).
SYNTHETIC_SUFFIX = ".reset_contract_power_on"

# Tier-2 refusal vocabulary. Left: the class string exactly as the notes print it. Right: the
# note transport.json attaches to the signal (blocked pairs) or the notes' own gloss.
STOP_NOTE = {
    "no port-binding relation": "`does not reach this instance': nothing the property observes is bound to a port of this instance (global reset aside) -- a fact about where the property is, NOT a tool failure and NOT a claim that the nets are unconnected",
    "part arrived":             "`some of what it observes IS a port here, and the rest is not' -- the property spans more than this instance; also not a tool failure",
    "DISABLE-IFF-INCOMPATIBLE": "`the admitted fragment does not certify this binding'",
    "NO-SAME-CYCLE-WITNESS":    "`no same-cycle bit-source for this observation'",
    "BLACKBOX-INTERFACE":       "`the property reads inside a module with no body'",
    "WIDTH-TYPE/read-outside":  "`reaches the child only through a slice, and the property reads outside it' (a `partial' transport carries the same signal note)",
}
# Refusal codes that the notes call the tool's capability boundary, in the precedence that
# reproduces every Tier-2 class count from transport.json (checked by assertion below).
TOOL_LIMIT = ["WIDTH-TYPE/read-outside", "DISABLE-IFF-INCOMPATIBLE", "BLACKBOX-INTERFACE", "NO-SAME-CYCLE-WITNESS"]
FACT_CLASSES = ["no port-binding relation", "part arrived"]
STATUSES = ["proved", "refuted", "bounded-clean", "unknown", "unsupported"]

CHECKS = []
def check(cond, msg):
    assert cond, msg
    CHECKS.append(msg)

def depth_of(inst, top):
    """Hierarchy depth below the top instance, counted in path segments (the ledgers' own
    `depth' convention; a generate scope counts as a segment)."""
    return inst.count(".") - top.count(".")

def inst_parent(inst, insts):
    """Nearest proper prefix of `inst' that is itself an instance (generate scopes are not)."""
    parts = inst.split(".")
    for k in range(len(parts) - 1, 0, -1):
        cand = ".".join(parts[:k])
        if cand in insts:
            return cand
    return None

def classify_pair(rec, global_reset):
    """Tier-2 class of one (property, instance) transport record, in the notes' vocabulary."""
    if rec["result"] != "blocked":
        return rec["result"]                     # 'full' or 'partial'
    unreached = [s for s in rec["signals"] if not s["reached"]]
    codes = {s.get("primary_reason_code") for s in unreached if s.get("primary_reason_code")}
    for c in TOOL_LIMIT:
        if c in codes:
            return c
    if any(s["reached"] and s["parent"] not in global_reset for s in rec["signals"]):
        return "part arrived"
    return "no port-binding relation"

def parse_note(path):
    """One Tier-2 notice: ledger line, per-property entries written out, and the class counts."""
    d = {"entries": [], "classes": {}}
    section = None
    for ln in path.read_text().splitlines():
        m = re.match(r"^    instance: (\S+)$", ln)
        if m:
            d["instance"] = m.group(1); continue
        if ln.startswith("Ledger: "):
            d["stated"] = int(re.search(r"boundary states (\d+) properties", ln).group(1))
            m = re.search(r"(\d+) arrives? here", ln); d["arrived"] = int(m.group(1)) if m else 0
            m = re.search(r"(\d+) (?:is|are) written out below", ln); d["written_below"] = int(m.group(1)) if m else 0
            d["not_carried"] = int(re.search(r"(\d+) more did not carry", ln).group(1)); continue
        if ln.startswith("## Not written out:"):
            section = "classes"; continue
        m = re.match(r"^## (\S+) -- (.+)$", ln)
        if m:
            section = "entry"; d["entries"].append({"property": m.group(1), "kind": m.group(2), "items": []}); continue
        if section == "classes":
            m = re.match(r"^  - ([A-Za-z][A-Za-z/ -]*): (\d+)$", ln)
            if m:
                d["classes"][m.group(1)] = int(m.group(2))
        elif section == "entry" and ln.startswith("  - "):
            sig, _, rest = ln[4:].partition(" ")
            rest = rest.strip()
            if rest.startswith("refused: "):   kind = "refused: " + rest.split()[1]
            elif rest.startswith("arrived as "): kind = "arrived as <port>"
            elif rest == "":                    kind = "the uncarried part"
            else:                               kind = "UNRECOGNISED: " + rest
            d["entries"][-1]["items"].append((sig, kind))
    assert "instance" in d and "stated" in d, f"Tier-2 note not parsed: {path.name}"
    return d

def analyse(bench, top, specdir):
    V = json.load(open(ROOT / "log" / bench / "verdicts.json"))["verdicts"]
    D = json.load(open(ROOT / "log" / bench / "transport.json"))
    synthetic = sorted({r["property"] for r in D["transports"] if r["property"].endswith(SYNTHETIC_SUFFIX)})
    T = [r for r in D["transports"] if not r["property"].endswith(SYNTHETIC_SUFFIX)]
    props = sorted({r["property"] for r in V})
    check(set(props) == {r["property"] for r in T}, f"{bench}: verdict properties == transport properties minus the synthetic reset contract")
    check(D["excluded"] == [], f"{bench}: transport.json `excluded' list is empty")
    assert_props = {r["property"] for r in V if r["status"] != "assume-only"}
    assume_props = set(props) - assert_props      # every landing assume-only -> an authored assumption
    role = {p: ("asserted" if p in assert_props else "authored assume") for p in props}
    spec = top.split(".")[0]
    global_reset = {spec + ".rst", spec + ".rstn"}
    insts = sorted({r["instance"] for r in T})
    check(top in insts, f"{bench}: top instance {top} is in the transport hierarchy")
    check(all(r["route_depth"] == 0 for r in D["transports"]), f"{bench}: route_depth is 0 in every transport record (field carries no information here)")
    check(all(r["round_trip"] == (r["result"] in ("full", "partial")) for r in D["transports"]), f"{bench}: round_trip is true exactly on full/partial pairs")
    check(all(r["depth"] == r["instance"].count(".") for r in D["transports"]), f"{bench}: transport `depth' == path-segment count")
    top_depth = top.count(".")   # the ledger counts segments from the spec root, so the top is NOT depth 0 there
    check({r["depth"] for r in D["transports"] if r["instance"] == top} == {top_depth},
          f"{bench}: the ledger's `depth' field is {top_depth} at the top instance (table depth = ledger depth - {top_depth})")
    check(all("depth" not in r for r in V), f"{bench}: verdicts.json rows carry no `depth' field (depth comes from transport.json)")
    res = {(r["property"], r["instance"]): r for r in T}
    check(len(res) == len(props) * len(insts), f"{bench}: transport.json holds exactly one record per (property x instance) pair")
    cls = {k: classify_pair(r, global_reset) for k, r in res.items()}
    check(all(any(s.get("primary_reason_code") == "WIDTH-TYPE/read-outside" for s in r["signals"] if not s["reached"])
              for r in T if r["result"] == "partial"), f"{bench}: every partial transport names WIDTH-TYPE/read-outside on its uncarried signal")

    # --- landings (verdicts.json) -------------------------------------------------------
    A = [r for r in V if r["status"] != "assume-only"]
    AO = [r for r in V if r["status"] == "assume-only"]
    check(all(r["status"] in STATUSES for r in A), f"{bench}: every assert-landing status is one of {STATUSES}")
    check({(r["property"], r["instance"]) for r in V} == {k for k, r in res.items() if r["result"] == "full"},
          f"{bench}: landing set == set of pairs transported `full' (partial transports never land)")
    per_prop = collections.Counter(r["property"] for r in A)
    check(set(per_prop) == assert_props, f"{bench}: assert-landing properties == asserted I")
    by_depth_land = collections.Counter(depth_of(r["instance"], top) for r in A)
    check(sum(by_depth_land.values()) == len(A), f"{bench}: assert landings by depth sum to the total")
    status = collections.Counter(r["status"] for r in A)
    check(sum(status.values()) == len(A), f"{bench}: assert landings by verdict value sum to the total")
    ao_split = collections.Counter(role[r["property"]] for r in AO)
    check(sum(ao_split.values()) == len(AO), f"{bench}: assume landings split by property role sums to the total")
    aod = D["authored_assume_over_driven"]
    aod_props = {e["property"] for e in aod}
    check(not (aod_props & assert_props), f"{bench}: every authored-assume-over-driven-net entry names an authored assume, not an I")
    # Budget: the ledger has no budget or cost field; a budget value appears only inside the `detail'
    # string of the rows that report it, and which strings occur differs by bench -- stated per bench.
    check(not any(k in ("budget", "timeout", "memory", "seconds", "peak_rss_kb") for r in V for k in r),
          f"{bench}: verdicts.json rows carry no budget or cost field (budget values appear only in `detail' strings)")
    budget_timeouts = collections.Counter(m for r in A for m in sorted(set(re.findall(r"timeout (\d+s)", r["detail"]))))
    budget_mem = collections.Counter(m for r in A for m in sorted(set(re.findall(r"memory cap (\S+?) --", r["detail"]))))
    check(sum(budget_timeouts.values()) == sum(1 for r in A if re.search(r"timeout \d+s", r["detail"])),
          f"{bench}: assert landings per timeout string sum to the assert landings whose detail names a timeout")
    check(sum(budget_mem.values()) == sum(1 for r in A if re.search(r"memory cap \S+? --", r["detail"])),
          f"{bench}: assert landings per memory-cap string sum to the assert landings whose detail names a memory cap")
    check(not any(re.search(r"timeout \d+s|memory cap", r["detail"]) for r in AO),
          f"{bench}: no assume-only row names a budget (budget strings occur on assert landings only)")

    # --- hierarchy reached --------------------------------------------------------------
    inst_depth = {i: depth_of(i, top) for i in insts}
    hier_by_depth = collections.Counter(inst_depth.values())
    reached_any = sorted({i for (p, i), r in res.items() if r["result"] == "full"})
    reached_assert = sorted({r["instance"] for r in A})
    module_of = {r["instance"]: r["module"].split("$")[0] for r in T}
    modules_assert = sorted({module_of[i] for i in reached_assert})
    reached_any_by_depth = collections.Counter(inst_depth[i] for i in reached_any)
    reached_assert_by_depth = collections.Counter(inst_depth[i] for i in reached_assert)
    check(sum(reached_assert_by_depth.values()) == len(reached_assert), f"{bench}: instances with an assert landing, by depth, sum to the total")

    # --- transport outcome, pair level ----------------------------------------------------
    pairs = {rl: collections.Counter() for rl in ("asserted", "authored assume")}
    for (p, i), c in cls.items():
        pairs[role[p]][c] += 1
    for rl, n in (("asserted", len(assert_props)), ("authored assume", len(assume_props))):
        check(sum(pairs[rl].values()) == n * len(insts), f"{bench}: {rl} pair classes sum to I x instances")

    # --- transport outcome, per property ------------------------------------------------
    pp = {}
    for p in props:
        classes = collections.Counter(cls[(p, i)] for i in insts)
        fulls = [i for i in insts if cls[(p, i)] == "full"]
        pp[p] = dict(full=len(fulls), partial=classes["partial"], classes=classes,
                     deepest=max(inst_depth[i] for i in fulls))
    ap = [pp[p] for p in props if role[p] == "asserted"]
    full_counts = [x["full"] for x in ap]
    deepest = collections.Counter(x["deepest"] for x in ap)
    check(sum(deepest.values()) == len(assert_props), f"{bench}: deepest-whole-arrival histogram sums to I")
    meets = collections.Counter(c for x in ap for c in x["classes"] if x["classes"][c] and c not in ("full",))

    # --- ownership paths: the frontier below every whole arrival --------------------------
    children = collections.defaultdict(list)
    for i in insts:
        if i != top:
            par = inst_parent(i, set(insts))
            assert par is not None, f"{bench}: instance without an instance parent: {i}"
            children[par].append(i)
    check(True, f"{bench}: every instance below the top has an instance parent")
    check(all(res[(p, inst_parent(i, set(insts)))]["result"] == "full" for (p, i), r in res.items()
              if i != top and r["result"] != "blocked"),
          f"{bench}: whole/partial arrival is monotone along the hierarchy (the parent pair is always `full')")
    own = {rl: collections.Counter() for rl in ("asserted", "authored assume")}
    own_nonex = {rl: collections.Counter() for rl in ("asserted", "authored assume")}
    for p in props:
        frontier = collections.Counter()
        for i in insts:
            if cls[(p, i)] == "full":
                for c in children[i]:
                    frontier[cls[(p, c)]] += 1
        reasons = [c for c in TOOL_LIMIT if frontier[c] or (c == "WIDTH-TYPE/read-outside" and frontier["partial"])]
        for c in reasons:
            own_nonex[role[p]][c] += 1
        if not reasons:
            own[role[p]]["complete"] += 1
        elif len(reasons) == 1:
            own[role[p]]["stopped: " + reasons[0]] += 1
        else:
            own[role[p]]["stopped by more than one reason"] += 1
    check(sum(own["asserted"].values()) == len(assert_props), f"{bench}: ownership-path partition (asserted) sums to I")
    check(sum(own["authored assume"].values()) == len(assume_props), f"{bench}: ownership-path partition (authored assumes) sums to their count")

    # --- Tier-2 notes ----------------------------------------------------------------------
    notes = [parse_note(p) for p in sorted((ROOT / "Result" / specdir / "Tier2").glob("*_notes.md"))]
    note_of = {n["instance"]: n for n in notes}
    check(len(notes) == len(insts) - 1 and top not in note_of and set(note_of) == set(insts) - {top},
          f"{bench}: one Tier-2 note per instance below the top, none for the top")
    check(all(n["stated"] == len(props) for n in notes), f"{bench}: every note states the boundary's {len(props)} properties")
    check(all(n["arrived"] + n["written_below"] + n["not_carried"] == n["stated"] for n in notes),
          f"{bench}: per note, arrived + written out below + not carried == stated")
    check(all(sum(n["classes"].values()) == n["not_carried"] for n in notes), f"{bench}: per note, class counts sum to `not carried'")
    check(all(len(n["entries"]) == n["written_below"] for n in notes), f"{bench}: per note, entries written out == `written out below'")
    check(not any(it[1].startswith("UNRECOGNISED") for n in notes for e in n["entries"] for it in e["items"]),
          f"{bench}: every `Stopped by' item line in the notes is recognised")
    for n in notes:
        derived = collections.Counter()
        entries_did_not_arrive = 0; entries_partial = 0
        for p in props:
            c = cls[(p, n["instance"])]
            if c == "full": continue
            if c == "partial": entries_partial += 1
            elif c == "WIDTH-TYPE/read-outside": entries_did_not_arrive += 1
            else: derived[c] += 1
        kinds = collections.Counter(e["kind"] for e in n["entries"])
        assert (dict(derived) == n["classes"] and n["arrived"] == sum(cls[(p, n["instance"])] == "full" for p in props)
                and kinds["did not arrive"] == entries_did_not_arrive
                and kinds["arrived, but not as a property of this module"] == entries_partial), \
            f"{bench}: Tier-2 note NOT reproduced from transport.json at {n['instance']}"
    check(True, f"{bench}: every Tier-2 note ({len(notes)}) reproduced from transport.json")
    t2 = dict(notes=len(notes), arrived=sum(n["arrived"] for n in notes),
              entries=collections.Counter(e["kind"] for n in notes for e in n["entries"]),
              items=collections.Counter((e["kind"], it[1]) for n in notes for e in n["entries"] for it in e["items"]),
              classes=sum((collections.Counter(n["classes"]) for n in notes), collections.Counter()),
              not_carried=sum(n["not_carried"] for n in notes))
    check(sum(t2["classes"].values()) == t2["not_carried"], f"{bench}: Tier-2 class totals sum to the notes' `not carried' total")
    check(t2["arrived"] + sum(t2["entries"].values()) + t2["not_carried"] == len(notes) * len(props),
          f"{bench}: Tier-2 totals sum to notes x properties")
    check(set(t2["classes"]) <= set(STOP_NOTE), f"{bench}: every Tier-2 class string is in the documented vocabulary")

    # --- symbolic evaluator (N5b) -------------------------------------------------------
    S = json.load(open(ROOT / "log" / "n5b-20260823" / bench / "symeval.json"))
    sym = collections.Counter((e["reason"], e["status"], e["obligation"]["status"], e["antecedent"]["role"],
                               e["source_property"], "authored I" if e["source_property"] in assert_props else
                               ("authored assume" if e["source_property"] in assume_props else "synthesised (not an I)")) for e in S)
    sym_by_reason = collections.Counter(e["reason"] for e in S)
    check(sum(sym_by_reason.values()) == len(S), f"{bench}: symeval entries by reason sum to the total")

    return dict(bench=bench, top=top, what=BENCH[bench][2], synthetic=synthetic, props=props,
                n_I=len(assert_props), n_assume=len(assume_props), aod_props=len(aod_props), aod_entries=len(aod),
                A=len(A), A_top=sum(r["instance"] == top for r in A), per_prop=per_prop,
                by_depth_land=by_depth_land, status=status, AO=len(AO), ao_split=ao_split,
                budget_timeouts=budget_timeouts, budget_mem=budget_mem, top_depth=top_depth,
                n_insts=len(insts), hier_by_depth=hier_by_depth, max_depth=max(hier_by_depth),
                reached_any=len(reached_any), reached_any_by_depth=reached_any_by_depth,
                reached_assert=len(reached_assert), modules_assert=modules_assert,
                reached_assert_by_depth=reached_assert_by_depth,
                pairs=pairs, full_counts=full_counts, deepest=deepest, meets=meets,
                partial_props=sum(1 for x in ap if x["partial"]), own=own, own_nonex=own_nonex,
                t2=t2, sym=sym, sym_by_reason=sym_by_reason, n_sym=len(S))

def dhist(counter):
    return ", ".join(f"d{d}:{counter[d]}" for d in sorted(counter))

def render(R):
    L = []
    w = L.append
    w("# RQ1 -- Can ConsFlow automatically produce checkable local properties?")
    w("")
    w("Generated by `artifact/rq/rq1_tables.py` from the frozen ledgers (`log/<bench>/verdicts.json`, "
      "`log/<bench>/transport.json`, `Result/<bench>Spec/Tier2/*_notes.md`, `log/n5b-20260823/<bench>/symeval.json`). "
      "Re-run the script to regenerate; nothing below is hand-typed.")
    w("")
    w("Vocabulary: **I** = a source intent, an authored top-level assert. An authored **assume** is shown separately and is "
      "never an obligation. A **landing** = one row of `verdicts.json` = property written out at one module instance; an "
      "**assert landing** = a landing whose status is not `assume-only`. Depth 0 = the top instance; depth counts path "
      "segments below it, and a generate scope counts as a segment (the ledgers' own segment convention). Mind the "
      "offset: `transport.json`'s `depth` field counts segments from the spec root, so it is "
      + "/".join(sorted({str(r["top_depth"]) for r in R})) + " at every top instance (checked) and table depth = "
      "ledger `depth` - " + "/".join(sorted({str(r["top_depth"]) for r in R})) + "; `verdicts.json` has no depth field. "
      "The top instances are: " + "; ".join(f"{r['bench']} `{r['top']}` = {r['what']}" for r in R) + ".")
    w("")
    w("Excluded everywhere: the tool-synthesised reset contract " + ", ".join(f"`{s}`" for r in R for s in r["synthetic"]) +
      " (present in `transport.json` and `symeval.json`, never an authored intent, never a landing). Rules: asserts only; "
      "E5 (one row per property, pair-level tables are labelled as pairs); verdict values never merged; reasons are the "
      "ledgers' own strings.")
    w("")

    # ---- Table 1
    w("## Table 1 -- Source intents and generated landings")
    w("")
    w("| bench | top instance | I (asserted) | authored assumes (of which stated over a DUT-driven net) | assert landings: total / at top / below top | assert landings per I: min / mean / max | assume landings (rows): total / carrying an I / carrying an authored assume | generated-vs-authored: below-top landings / I | all assert landings / I |")
    w("|---|---|---:|---:|---|---|---|---:|---:|")
    for r in R:
        c = r["per_prop"].values()
        w(f"| {r['bench']} | `{r['top']}` ({r['what']}) | {r['n_I']} | {r['n_assume']} ({r['aod_props']}) | "
          f"{r['A']} / {r['A_top']} / {r['A'] - r['A_top']} | {min(c)} / {statistics.mean(c):.2f} / {max(c)} | "
          f"{r['AO']} / {r['ao_split']['asserted']} / {r['ao_split']['authored assume']} | "
          f"{(r['A'] - r['A_top']) / r['n_I']:.2f} | {r['A'] / r['n_I']:.2f} |")
    w("")
    w("Population: every property of the benchmark's boundary spec as recorded in the frozen E4 ledger `verdicts.json` "
      "(I = properties with at least one assert landing; authored assumes = properties all of whose landings are "
      "`assume-only`; the `over a DUT-driven net` count is the distinct properties named in `transport.json`'s "
      "`authored_assume_over_driven` manifest). Budget: the ledger has no budget or cost field (checked); a budget value "
      "appears only inside the `detail` string of the assert landings that report it, and the strings differ by bench -- "
      + "; ".join(f"{r['bench']}: " + ", ".join(
            [f"`timeout {t}` in {n} assert landings" for t, n in sorted(r["budget_timeouts"].items())] +
            ([f"`memory cap {m}` in {n} assert landings" for m, n in sorted(r["budget_mem"].items())] or ["no memory-cap string in any row"]))
        for r in R)
      + " (a memory-cap string therefore occurs in " + (", ".join(r["bench"] for r in R if r["budget_mem"]) or "no bench")
      + " only, and the E4 policy is not restated here). The ratio "
      "columns count landings written out, not landings decided. An assume landing carrying an I is that I assumed at an instance where it is "
      "discharged elsewhere (`not attempted: assumed here, discharged where it is asserted`); it is not an outcome. "
      "The table does NOT show verdicts, whether a landing is a decomposition of I (it is a necessary condition only), "
      "or how many landings a human would have written.")
    w("")

    # ---- Table 2
    w("## Table 2 -- Module instances and hierarchy depths reached")
    w("")
    w("| bench | hierarchy instances (max depth) | instances by depth | instances reached whole (any role) | by depth | instances with >= 1 assert landing (distinct modules) | by depth | assert landings by depth |")
    w("|---|---:|---|---:|---|---:|---|---|")
    for r in R:
        w(f"| {r['bench']} | {r['n_insts']} (d{r['max_depth']}) | {dhist(r['hier_by_depth'])} | {r['reached_any']} | {dhist(r['reached_any_by_depth'])} | "
          f"{r['reached_assert']} ({len(r['modules_assert'])}) | {dhist(r['reached_assert_by_depth'])} | {dhist(r['by_depth_land'])} |")
    w("")
    w("Population: the module-instance hierarchy enumerated by `veval transport` (`transport.json`, one record per property "
      "x instance) and the landings of `verdicts.json`. `Reached whole (any role)` counts instances where at least one "
      "authored property transported `full` (as an assert or as an assume); `>= 1 assert landing` counts only instances "
      "that received an obligation; `distinct modules` is the module name before `$` in the ledger's `module` field. "
      "Budget: none (transport is static). The table does NOT show that deeper instances were unreachable in principle: "
      "an instance is absent because no property observes a port of it or because a transport refusal stopped the path "
      "(Tables 3-6), and it does NOT show verdicts.")
    w("")

    # ---- Table 3
    CLASSES = ["full", "partial"] + FACT_CLASSES + [c for c in ["DISABLE-IFF-INCOMPATIBLE", "NO-SAME-CYCLE-WITNESS", "BLACKBOX-INTERFACE", "WIDTH-TYPE/read-outside"]]
    w("## Table 3 -- Transport outcome per (property x instance) pair, from `transport.json`")
    w("")
    w("| bench | role | pairs (properties x instances) | full | partial | blocked: no port-binding relation | blocked: part arrived | blocked: DISABLE-IFF-INCOMPATIBLE | blocked: NO-SAME-CYCLE-WITNESS | blocked: BLACKBOX-INTERFACE | blocked: WIDTH-TYPE/read-outside |")
    w("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    for r in R:
        for rl in ("asserted", "authored assume"):
            pc = r["pairs"][rl]
            assert set(pc) <= set(CLASSES), f"{r['bench']}: pair class not covered by a column: {set(pc) - set(CLASSES)}"
            w(f"| {r['bench']} | {rl} | {sum(pc.values())} | " + " | ".join(str(pc[c]) for c in CLASSES) + " |")
    w("")
    w("Population: every (property x instance) pair `veval transport` recorded, split by the record's `result` field "
      "(`full` = every signal the property observes is `reached` at this instance and `round_trip` is true; `partial` = "
      "arrived, but not as a property of this module -- the notes' phrase -- with one signal carried only through a slice; "
      "`blocked` = at least one observed signal is not `reached`). Blocked "
      "pairs are classified by the Tier-2 notes' own vocabulary, derived from each record's per-signal `note` / "
      "`primary_reason_code` (precedence WIDTH-TYPE/read-outside > DISABLE-IFF-INCOMPATIBLE > BLACKBOX-INTERFACE > "
      "NO-SAME-CYCLE-WITNESS, then `part arrived` if any non-reset signal reached, else `no port-binding relation`); this "
      "derivation reproduces every note's class counts exactly (Table 6). What `blocked` means: " +
      "; ".join(f"**{k}** = {v}" for k, v in STOP_NOTE.items()) + ". The first two classes are facts about where the "
      "property lives, not failures; the four coded classes are what the notes call the tool's capability boundary. "
      "`route_depth` is 0 in every record and `round_trip` is true exactly on full/partial pairs (both checked), so neither "
      "adds information here. Budget: none (transport is static). This is a PAIR count -- it is never a property count (a "
      "property blocked at 1,000 leaf instances is one property) -- and it does NOT show verdicts.")
    w("")

    # ---- Table 4
    dmax = max(max(r["deepest"]) for r in R)
    w("## Table 4 -- Transport outcome per property (asserted I only)")
    w("")
    w("| bench | I | whole arrivals per I: min / mean / max | deepest whole arrival, I by depth | I with >= 1 partial arrival | I blocked somewhere by: no port-binding relation | part arrived | DISABLE-IFF-INCOMPATIBLE | NO-SAME-CYCLE-WITNESS | BLACKBOX-INTERFACE | WIDTH-TYPE/read-outside |")
    w("|---|---:|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in R:
        fc = r["full_counts"]; m = r["meets"]
        w(f"| {r['bench']} | {r['n_I']} | {min(fc)} / {statistics.mean(fc):.2f} / {max(fc)} | {dhist(r['deepest'])} | {r['partial_props']} | "
          + " | ".join(str(m[c]) for c in FACT_CLASSES + ["DISABLE-IFF-INCOMPATIBLE", "NO-SAME-CYCLE-WITNESS", "BLACKBOX-INTERFACE", "WIDTH-TYPE/read-outside"]) + " |")
    w("")
    w("Population: the asserted I of Table 1, one row per property (E5). `Whole arrivals` counts the instances (the top "
      "included) where the property transported `full`, whether it landed there as an assert or as an assume (Table 1's "
      "assume landings carrying an I are such arrivals, which is why this mean exceeds Table 1's assert-landings mean); "
      "every I arrives whole at the top, so the minimum is 1. The "
      "`deepest whole arrival` histogram partitions I and sums to the I column (asserted). The `blocked somewhere by` "
      "columns are NON-exclusive (an I meets several classes at different instances) and do not sum to I; they say a "
      "class occurred at >= 1 instance anywhere in the hierarchy, not at the property's frontier (Table 5 does that). "
      "Budget: none. The table does NOT show which instance owns the property's signals, nor verdicts.")
    w("")

    # ---- Table 5
    OWN = ["complete"] + ["stopped: " + c for c in ["DISABLE-IFF-INCOMPATIBLE", "NO-SAME-CYCLE-WITNESS", "BLACKBOX-INTERFACE", "WIDTH-TYPE/read-outside"]] + ["stopped by more than one reason"]
    w("## Table 5 -- Ownership paths: complete vs stopped at the frontier below the deepest whole arrivals")
    w("")
    w("| bench | role | properties | complete | stopped by exactly one reason: DISABLE-IFF-INCOMPATIBLE | NO-SAME-CYCLE-WITNESS | BLACKBOX-INTERFACE | WIDTH-TYPE/read-outside (incl. partial arrivals) | stopped by more than one reason | non-exclusive: stopped at >= 1 frontier child by DISABLE-IFF-INCOMPATIBLE / NO-SAME-CYCLE-WITNESS / BLACKBOX-INTERFACE / WIDTH-TYPE/read-outside |")
    w("|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in R:
        for rl, n in (("asserted", r["n_I"]), ("authored assume", r["n_assume"])):
            o = r["own"][rl]; ne = r["own_nonex"][rl]
            assert set(o) <= set(OWN), f"{r['bench']}: ownership class not covered by a column: {set(o) - set(OWN)}"
            w(f"| {r['bench']} | {rl} | {n} | " + " | ".join(str(o[c]) for c in OWN) + " | " +
              " / ".join(str(ne[c]) for c in ["DISABLE-IFF-INCOMPATIBLE", "NO-SAME-CYCLE-WITNESS", "BLACKBOX-INTERFACE", "WIDTH-TYPE/read-outside"]) + " |")
    w("")
    w("Population: every authored property, one row per property (E5), asserted I and authored assumes on separate "
      "lines. Whole arrival is monotone along the hierarchy (checked: the parent of every full/partial pair is full), so "
      "each property's ownership path is the set of instances where it arrived whole, and its FRONTIER is the set of "
      "instance children of those instances (generate scopes are skipped) where it did not arrive whole. A path is "
      "**complete** when every frontier child is `no port-binding relation` or `part arrived` -- the notes' fact classes: "
      "the child binds none, or only part, of what the property observes, so the deepest whole arrivals are the lowest "
      "instances that hold the whole property. A path is **stopped** when some frontier child refused the property with "
      "one of the four coded classes (the tool's capability boundary; a `partial` frontier child is counted under "
      "WIDTH-TYPE/read-outside, the code its uncarried signal carries); the exclusive columns partition the row by the "
      "SET of reasons met, the last column counts each reason once per property. Budget: none. The table does NOT show "
      "whether a refusing child actually owned the property's signals (a stopped path may or may not have had a landing "
      "below), and it does NOT show verdicts.")
    w("")

    # ---- Table 6
    T2C = FACT_CLASSES + ["DISABLE-IFF-INCOMPATIBLE", "NO-SAME-CYCLE-WITNESS", "BLACKBOX-INTERFACE"]
    w("## Table 6 -- Tier-2 notices (`Result/<bench>Spec/Tier2/*_notes.md`): what stopped a property, in the notes' own words")
    w("")
    w("| bench | notes (instances below the top) | (property, instance) pairs stated | arrived whole | written out as an entry: `arrived, but not as a property of this module` | `did not arrive` | counted by class: no port-binding relation | part arrived | DISABLE-IFF-INCOMPATIBLE | NO-SAME-CYCLE-WITNESS | BLACKBOX-INTERFACE | reproduced from transport.json |")
    w("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in R:
        t = r["t2"]
        w(f"| {r['bench']} | {t['notes']} | {t['notes'] * len(r['props'])} | {t['arrived']} | "
          f"{t['entries']['arrived, but not as a property of this module']} | {t['entries']['did not arrive']} | "
          + " | ".join(str(t["classes"][c]) for c in T2C) + f" | {t['notes']} / {t['notes']} notes |")
    w("")
    w("Reason vocabulary found in the notes (every string that occurs, with the notes' or the transport records' own gloss): "
      + "; ".join(f"**{k}** = {v}" for k, v in STOP_NOTE.items()) + ". Entry item lines found: "
      + "; ".join(f"{r['bench']}: `{k[0]}` -> `{k[1]}` x{v}" for r in R for k, v in sorted(r["t2"]["items"].items())) + ".")
    w("")
    w("Population: one notice per module instance below the top (the top has none), each stating the boundary's "
      "property count and, per property that did not arrive whole, either an entry of its own (a shape the tool could not "
      "carry: a read outside the runs a port carries, i.e. WIDTH-TYPE/read-outside and partial arrivals) or a count under "
      "a class. Cells are (property x instance) PAIR counts summed over notes, never property counts. `Reproduced` means "
      "the script re-derived every note's arrived count, entry kinds and class counts from `transport.json` and they "
      "agree at every instance. Budget: none. The table does NOT show which properties fall in a class at a given "
      "instance (the notes do not list them; `transport.json` does, and Tables 4-5 use it), and it does NOT show verdicts.")
    w("")

    # ---- Table 7
    w("## Table 7 -- Symbolic-evaluator refusals (N5b, `log/n5b-20260823/<bench>/symeval.json`), by the ledger's `reason`")
    w("")
    w("| bench | entries | reason | symeval status | obligation status | source property (role) | what it is | authored I affected |")
    w("|---|---:|---|---|---|---|---|---:|")
    for r in R:
        if not r["sym"]:
            w(f"| {r['bench']} | 0 | (no entries) | - | - | - | - | 0 |")
        for (reason, st, ob, rl, sp, what), n in sorted(r["sym"].items()):
            w(f"| {r['bench']} | {n} | `{reason}` | {st} | {ob} | `{sp}` ({rl}) | {what} | {sum(v for k, v in r['sym'].items() if k[5] == 'authored I')} |")
    w("")
    w("Population: every record of the N5b symbolic-evaluator ledger (the `reason` field names the refusal; `status` is "
      "the evaluator's, `obligation status` the cvc5 obligation's). Budget: N5b's (not restated here). Every record concerns "
      "the tool-synthesised reset contract, so the table does NOT show any refusal of an authored I, and it does NOT show "
      "how the synthesised contract would fare with a combinational output relation.")
    w("")

    # ---- Table 8
    w("## Table 8 -- Assert landings by verdict value (context only; values never merged)")
    w("")
    w("| bench | assert landings | " + " | ".join(STATUSES) + " |")
    w("|---|---:|" + "---:|" * len(STATUSES))
    for r in R:
        w(f"| {r['bench']} | {r['A']} | " + " | ".join(str(r["status"][s]) for s in STATUSES) + " |")
    w("")
    w("Population: the assert landings of Table 1 (LANDING counts, not properties: a property proved at three instances "
      "is three rows here and one property under E5 -- the per-property view is `artifact/baseline/baseline_table.py`). "
      "Budget: the E4 ledger's own (see Table 1 caption); `unknown` includes the top landings that E4 did not attempt by "
      "policy. The table does NOT show cost, does NOT show which unknowns were later decided (redemption arms), and does "
      "NOT license reading a proved landing as a proof of I.")
    w("")

    w("## TODO -- human / Amazon comparison")
    w("")
    w("TODO: the Trainium case study (Amazon side) -- what an engineer did by hand and which steps ConsFlow replaced. No "
      "numbers exist on the public side; none are invented here.")
    w("")
    w(f"Consistency checks passed: {len(CHECKS)} assertions (every breakdown sums to its total; landing set == `full` "
      "transport set; every Tier-2 note reproduced from `transport.json`).")
    return "\n".join(L) + "\n"

def main():
    R = [analyse(b, t, s) for b, (t, s, _) in BENCH.items()]
    md = render(R)
    OUT.write_text(md)
    print(md, end="")

if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1:
        main()
    else:
        sys.path.insert(0, str(ROOT))
        from artifact.oneclick.table_adapter import main as oneclick_main
        oneclick_main(["--kind", "rq1_tables", *sys.argv[1:]])
