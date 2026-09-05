#!/usr/bin/env python3
"""RQ3 -- Do local checks localise failures of I?

One row per refuted PROPERTY (source intent I), asserts only (counting law E5: a property
refuted at three instances is ONE refuted property; assume-only landings are never
outcomes and never in a denominator). For every refuted property: the FIRST refuting
landing = the shallowest refuted instance BELOW the top on the property's route (the
module level; depth from the instance path, top = 0), its module, how many instances
refute it, whether it is ALSO refuted at the top (coral: the sby ladder at
rvvcore_spec.u_dut with a premise audit -- a global replay already witnessed), its premise
tier at the first refuting landing (conditional-refuted rows are FLAGGED: their premises
are themselves refuted upstream, so the refutation does not license h |/= I), and the
ruled root cause + T1/T2 kind read from docs/coral-refuted.md, docs/plena-refuted.md and
docs/isolation-study.md. Rows deleted / set aside / moved to the isolation study are
reported on their own lines and never counted as findings. Where no assert landing exists
below the top, the top landing is the only refutation and the row says so.

Reads only frozen ledgers and the ruling documents; writes artifact/rq/rq3_tables.md
(and prints it). Every number is computed here from the raw files; none is hand-typed.
Sources (relative to the veval repo root):
  log/<bench>/verdicts.json, transport.json, discharge.json, sby/*/cell.json      frozen E4 ledger
  log/redemption-20260813/<arm>/verdicts.json + redemption.jsonl                   big-budget arms
  log/redemption-20260815-plena-wholechip/redemption.jsonl                         PLENA whole-chip arm
  log/premise-validation-<bench>/premise_validation.json                           premise-copy faithfulness
  Result/<spec>/by-verdict/refuted/*.sv                                            verbatim SVA per landing
  docs/coral-refuted.md, docs/plena-refuted.md, docs/isolation-study.md            rulings
"""
import json, re, collections
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "artifact" / "rq" / "rq3_tables.md"

BENCH = {  # bench -> top instance, Result spec dir, ruling doc, redemption arms, what the top is
    "coral-npu":  dict(top="rvvcore_spec.u_dut", spec="coral-npuSpec", doc="docs/coral-refuted.md",
                       arms=["redemption-20260813/coral-npu", "redemption-20260813/coral-npu-wholedesign"],
                       what="ONE RVV vector core (one compute unit, not a chip)"),
    "PLENA_full": dict(top="plena_spec.u_plena", spec="PLENA_fullSpec", doc="docs/plena-refuted.md",
                       arms=["redemption-20260813/PLENA_full", "redemption-20260815-plena-wholechip"],
                       what="a full accelerator"),
    "tiny-tpu":   dict(top="tpu_spec.u_dut", spec="tiny-tpuSpec", doc=None,
                       arms=["redemption-20260813/tiny-tpu"],
                       what="a small systolic unit"),
}
ISOLATION_DOC = "docs/isolation-study.md"
TIERS = ["unconditional", "conditional-granted", "conditional-undecided", "conditional-refuted"]
TIER_RANK = {t: i for i, t in enumerate(TIERS)}
DEPTH_BINS = ["top only (no refuting landing below the top)", "depth 1", "depth 2", "depth 3+"]
E4_REFUTED = {}   # bench -> {(property, instance)} refuted in the E4 ledger

# ----------------------------------------------------------------------------- helpers
def load_verdicts(p):
    return json.load(open(p))["verdicts"]

def depth_of(inst, top):
    return inst.count(".") - top.count(".")

def short(inst, top):
    return "top" if inst == top else inst[len(top) + 1:]

def label(prop):
    return prop.split(".", 1)[1]

def collapse(s):
    return re.sub(r"\s+", " ", s).strip()

def depth_bin(d):
    return DEPTH_BINS[min(d, 3)]

def md_escape(s):
    return s.replace("|", "\\|")

def group_key(g):
    m = re.match(r"P?G(\d+)", str(g))
    return int(m.group(1)) if m else 10**6

# ----------------------------------------------------------------------------- ruling docs
def parse_ruling_rows(path):
    """Every numbered table row of a ruling doc: row#, type, group id, group label, sva, class cell, section."""
    rows, section = [], "main"
    for line in open(path, encoding="utf-8"):
        if line.startswith("## "):
            section = line[3:].strip()
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if len(cells) < 6 or not cells[0].isdigit():
            continue
        group = cells[2]
        gid = re.match(r"(P?G\d+)", group)
        glabel = re.search(r"`([^`]+)`", group)
        cls = cells[-1]
        rows.append(dict(row=int(cells[0]), type=cells[1], group=gid.group(1) if gid else group,
                         group_label=glabel.group(1) if glabel else None,
                         sva=collapse(cells[3].strip("`").replace("\\|", "|")), cls=cls,
                         cause=cls.split(" (")[0].split(" —")[0].strip(),
                         ruled=("ruled" in cls.lower()), section=section, doc=Path(path).name))
    # a cause group is ruled when any of its rows carries the ruling (sibling rows say "same finding as #n")
    ruled_groups = {r["group"] for r in rows if r["ruled"]}
    for r in rows:
        r["ruled"] = r["group"] in ruled_groups
    return rows

def sva_index(bench):
    """collapsed SVA sentence -> {property} from the by-verdict/refuted product files."""
    idx = collections.defaultdict(set)
    for f in (ROOT / "Result" / BENCH[bench]["spec"] / "by-verdict" / "refuted").glob("*.sv"):
        txt = f.read_text(encoding="utf-8")
        prop = re.search(r"^// property:\s+(\S+)", txt, re.M).group(1)
        body = "\n".join(l for l in txt.split("\n") if not l.startswith("//"))
        idx[re.sub(r"^\S+:\s*", "", collapse(body))].add(prop)
    return idx

def deleted_rulings(bench, text):
    """The doc's own words for rows deleted by ruling (they appear in no table)."""
    text = collapse(text)
    if bench == "coral-npu":
        m = re.search(r"#(\d+) was DELETED from this table by ruling: (spec error \([^)]*\))", text)
        return [dict(rows=(int(m.group(1)), int(m.group(1))), reason=m.group(2), group=None)]
    m = re.search(r"(PG\d+) ([\w-]+) = SPEC ERROR, rows #(\d+)-(\d+) DELETED \(([^)]*)\)", text)
    return [dict(rows=(int(m.group(3)), int(m.group(4))), group=m.group(1),
                 reason=f"{m.group(2)} = SPEC ERROR ({m.group(5)})")]

def prop_of_label(lab, props):
    hits = [p for p in props if label(p) == lab]
    return hits[0] if hits else None

# ----------------------------------------------------------------------------- ledgers
def transport_index(bench):
    t = json.load(open(ROOT / "log" / bench / "transport.json"))["transports"]
    return {(x["property"], x["instance"]): x for x in t}

def premise_copies(bench):
    """consumer instance -> Counter(verdict) over premise-faithfulness obligations."""
    p = ROOT / "log" / f"premise-validation-{bench}" / "premise_validation.json"
    out = collections.defaultdict(collections.Counter)
    if p.exists():
        for o in json.load(open(p))["obligations"]:
            out[o["consumer"]][o["verdict"]] += 1
    return out

def upstream_refuters(bench):
    """instance -> Counter(upstream instance that REFUTED a premise consumed at this instance)."""
    d = json.load(open(ROOT / "log" / bench / "discharge.json"))["discharge"]
    out = collections.defaultdict(collections.Counter)
    for x in d:
        for y in x["discharge"]:
            if y["status"] == "refuted":
                out[x["instance"]][y["instance"]] += 1
    return out

def cex_cycle(bench, row):
    m = re.search(r"counterexample at cycle (\d+)", row["detail"])
    if m:
        return int(m.group(1))
    cell = ROOT / "log" / bench / "sby" / row["instance"] / label(row["property"]) / "cell.json"
    if cell.exists():
        for st in json.load(open(cell)).get("stages", []):
            if st.get("status") == "FAIL":
                return st["engine_detail"].get("failed_step")
    return None

def premise_counts(detail, bench=None, row=None):
    """(environment constraints, derived premises) carried by a landing: from the in-process detail
    string, or for an sby-decided landing from its cell.json wrapper (assumes) and product (premise lines)."""
    m = re.search(r"assuming (\d+) environment constraint\(s\)(?: and (\d+) derived premise\(s\))?", detail)
    if m:
        return int(m.group(1)), int(m.group(2) or 0)
    if bench and row:
        cell = ROOT / "log" / bench / "sby" / row["instance"] / label(row["property"]) / "cell.json"
        if cell.exists():
            c = json.load(open(cell))
            return len(c["wrapper"]["assumes"]), len(c["product"]["premise_lines"])
    return None, None

def top_evidence(prop, top, e4_rows, arm_rows):
    """The ledger's own words on the top-level verdict for this property (E4 + big-budget arms)."""
    t = [r for r in e4_rows if r["property"] == prop and r["instance"] == top]
    if not t:
        return "no top landing", False, None
    r = t[0]; d = r["detail"]
    if r["status"] == "refuted":
        audit = re.search(r"premise audit: ([\w-]+)", d)
        return (f"**refuted at top** ({r.get('engine', 'in-process')}; premise audit: {audit.group(1) if audit else 'n/a'}; "
                f"tier {r['premise_tier']})"), True, r
    why = d
    if "sby escalation REFUSED" in d:
        why = "sby escalation REFUSED: " + re.search(r"REFUSED: ([^:]+)", d).group(1)
    elif d.startswith("sby-"):
        why = d.split("; escalated")[0]
    elif d.startswith("not attempted"):
        why = d.split(";")[0]
    s = f"top E4: {r['status']} ({why})"
    arms = []
    for arm, rows in arm_rows.items():
        a = [x for x in rows if x["property"] == prop and x["instance"] == top and "attempted in-process" in x.get("detail", "")]
        if a:
            ad = a[0]["detail"].split("attempted in-process at the redemption budget; ", 1)[-1]
            arms.append(f"big-budget arm ({arm.split('/')[-1]}) top: **{a[0]['status']}** ({ad.split(';')[0]})")
    if arms:
        s += "; " + "; ".join(arms)
    return s, False, r

def arm_ancestor_refutations(bench, prop, first_inst, top, arm_rows, arm_jsonl):
    """Refuting instances in a redemption arm that are strict ANCESTORS of the first refuting
    landing and are NOT refuted in E4 -- an independent counterexample at the big budget, not a
    replay of the module-level one."""
    out = []
    for arm, rows in arm_rows.items():
        for x in rows:
            if x["property"] == prop and x["status"] == "refuted" and x["instance"] != first_inst \
               and first_inst.startswith(x["instance"] + ".") and (prop, x["instance"]) not in E4_REFUTED[bench]:
                j = arm_jsonl.get(arm, {}).get((prop, x["instance"]), {})
                cost = f"; {j['seconds']:.0f} s, {j['peak_rss_kb'] / 2**20:.1f} GiB" if j.get("peak_rss_kb") else ""
                env, der = premise_counts(x["detail"])
                out.append(dict(arm=arm, instance=x["instance"], depth=depth_of(x["instance"], top), tier=x["premise_tier"],
                                text=f"`{short(x['instance'], top)}` (depth {depth_of(x['instance'], top)}, {x['premise_tier']}, {env} env constraints{cost})"))
    return out

def budget_words(bench, rows, arm_jsonl):
    """Budget as the ledgers state it (E4 detail strings; the sby cell request; redemption jsonl fields)."""
    caps = sorted({m.group(1) for r in rows for m in [re.search(r"memory cap (\S+?) --", r["detail"])] if m})
    tos = sorted({m.group(1) for r in rows for m in [re.search(r"timeout (\d+s)", r["detail"])] if m})
    words = [f"production E4: per-obligation wall {'/'.join(tos) or 'not stated'}, memory cap "
             + ('/'.join(caps) if caps else "not stated in this ledger's detail strings (no memcap death recorded)")]
    cells = list((ROOT / "log" / bench / "sby").glob("*/*/cell.json"))
    if cells:
        c = json.load(open(cells[0]))["request"]
        words.append(f"sby ladder (top): wall {c['wall_limit_s']} s, address space {c['address_space_bytes'] / 2**30:.0f} GiB, stages "
                     + "/".join(f"{s[1]} d{s[2]}" for s in c["stages"]))
    for arm, js in arm_jsonl.items():
        vals = sorted({(int(j["timeout_s"]), round(j["cap_gb"])) for j in js.values() if j.get("timeout_s") and j.get("cap_gb")})
        words.append(f"{arm.split('/')[-1]} arm: " + "; ".join(f"{t} s / {c} GB cap" for t, c in vals))
    return "; ".join(words)

# ----------------------------------------------------------------------------- per benchmark
def analyse(bench):
    cfg = BENCH[bench]; top = cfg["top"]
    rows = load_verdicts(ROOT / "log" / bench / "verdicts.json")
    asserts = [r for r in rows if r["status"] != "assume-only"]           # ASSERTS ONLY
    refuted = [r for r in asserts if r["status"] == "refuted"]
    E4_REFUTED[bench] = {(r["property"], r["instance"]) for r in refuted}
    props = sorted({r["property"] for r in refuted})
    tidx = transport_index(bench)
    copies = premise_copies(bench)
    upstream = upstream_refuters(bench)
    arm_rows, arm_jsonl = {}, {}
    for arm in cfg["arms"]:
        vp = ROOT / "log" / arm / "verdicts.json"
        if vp.exists():
            arm_rows[arm] = load_verdicts(vp)
        jp = ROOT / "log" / arm / "redemption.jsonl"
        if jp.exists():
            arm_jsonl[arm] = {(j["property"], j["instance"]): j for j in map(json.loads, open(jp))}

    # ---- rulings: map every ruling row to exactly one refuted property
    rulings = {}
    if cfg["doc"]:
        doc_text = (ROOT / cfg["doc"]).read_text(encoding="utf-8")
        doc_rows = parse_ruling_rows(ROOT / cfg["doc"])
        iso_rows = parse_ruling_rows(ROOT / ISOLATION_DOC)
        svai = sva_index(bench)
        for rr in doc_rows + iso_rows:
            prop = prop_of_label(rr["group_label"], props) if rr["group_label"] else None
            if prop is None and rr["sva"] in svai:
                cands = svai[rr["sva"]]
                assert len(cands) == 1, f"{bench}: SVA of ruling row #{rr['row']} matches {cands}"
                prop = next(iter(cands))
            if prop is None:
                continue   # a row of the other benchmark (isolation-study.md holds both)
            assert prop in props, f"{bench}: ruling row #{rr['row']} names {prop}, not a refuted property"
            assert prop not in rulings, f"{bench}: {prop} matched twice (rows #{rulings[prop]['row']}, #{rr['row']})"
            if rr["doc"] == Path(ISOLATION_DOC).name:
                rr["disposition"] = "isolation-study (not a finding)"
            elif rr["type"] == "set-aside" or rr["section"].lower().startswith("set aside"):
                rr["disposition"] = "set aside (not for the paper)"
            else:
                assert rr["type"] in ("T1", "T2"), f"{bench}: row #{rr['row']} type {rr['type']}"
                rr["disposition"] = "finding"
            rulings[prop] = rr
        for dl in deleted_rulings(bench, doc_text):
            lo, hi = dl["rows"]
            missing = [p for p in props if p not in rulings]
            assert len(missing) == hi - lo + 1, f"{bench}: {len(missing)} refuted properties are in no ruling table, but rows #{lo}-{hi} were deleted"
            for p in missing:
                rulings[p] = dict(row=f"{lo}-{hi}" if lo != hi else lo, type="deleted", group=dl["group"] or "-",
                                  cause="-", cls=dl["reason"], ruled=True, disposition="deleted by ruling: " + dl["reason"])
    else:
        for p in props:
            rulings[p] = dict(row="-", type="-", group="-", cause="-", cls="-", ruled=False, disposition="no ruling doc")

    # ---- per property
    table = []
    for prop in props:
        prs = sorted([r for r in refuted if r["property"] == prop],
                     key=lambda r: (depth_of(r["instance"], top), TIER_RANK[r["premise_tier"]], r["instance"]))
        below = [r for r in prs if depth_of(r["instance"], top) >= 1]
        first = below[0] if below else prs[0]                 # shallowest BELOW the top; else the top itself
        fd = depth_of(first["instance"], top)
        pool = below if below else prs
        ties = [r["instance"] for r in pool[1:] if depth_of(r["instance"], top) == fd]
        env, der = premise_counts(first["detail"], bench, first)
        sby_landing = "assuming" not in first["detail"]
        tr = tidx[(prop, first["instance"])]
        module = tr["module"].split("$")[0]
        step = collections.Counter(tuple(s["path"]) if "path" in s else (s.get("edge", "?"),) for s in tr["signals"])
        step_txt = ", ".join(f"{'/'.join(k)}×{n}" for k, n in sorted(step.items())) + \
                   f"; round_trip={tr['round_trip']}, reached={all(s['reached'] for s in tr['signals'])}, route_depth={tr['route_depth']}"
        cp = copies.get(first["instance"], collections.Counter())
        cp_txt = (f"{cp.get('proved', 0)} proved / {cp.get('unknown', 0)} unknown"
                  + (f" / {cp['unconstructible']} unconstructible" if cp.get("unconstructible") else "")) if cp else "none recorded"
        tier = first["premise_tier"]
        flag = ""
        if tier == "conditional-refuted":
            ups = upstream.get(first["instance"], {})
            flag = (" **FLAG: premises refuted upstream at " + ", ".join(f"`{short(i, top)}` ({n})" for i, n in sorted(ups.items()))
                    + " -- does not license h⊭I**")
        others = collections.Counter(r["status"] for r in asserts if r["property"] == prop and r["status"] != "refuted")
        others_txt = ", ".join(f"{s} {n}" for s, n in sorted(others.items())) if others else "none"
        no_below = not any(r["instance"] != top for r in asserts if r["property"] == prop)
        if no_below:
            below_full = sum(1 for (p, i), x in tidx.items() if p == prop and i != top and x["result"] == "full")
            others_txt += "; no assert landing below the top" + (" (transport blocked at every instance below)" if below_full == 0 else "")
        ev, at_top, top_row = top_evidence(prop, top, rows, arm_rows)
        anc = arm_ancestor_refutations(bench, prop, first["instance"], top, arm_rows, arm_jsonl)
        if anc:
            ev += "; enclosing ancestor refuted in " + "; ".join(a["text"] for a in anc) + " -- independent counterexample, not a replay"
        ru = rulings[prop]
        table.append(dict(prop=prop, row=ru["row"], first=first["instance"], depth=fd, top_only=not below, ties=ties, module=module,
                          cycle=cex_cycle(bench, first), tier=tier, flag=flag, env=env, der=der, sby=sby_landing, copies=cp_txt,
                          n_refuting=len(prs), depths=[depth_of(r["instance"], top) for r in prs], no_below=no_below,
                          others=others_txt, step=step_txt, evidence=ev, at_top=at_top, ancestor=anc,
                          cause=ru["cause"], kind=ru["type"], group=ru["group"], ruled=ru["ruled"],
                          disposition=ru["disposition"], cls=ru["cls"]))

    # ---- statistics
    n = len(props)
    st = dict(bench=bench, top=top, what=cfg["what"], n_props=n, n_landings=len(refuted),
              n_asserts_props=len({r["property"] for r in asserts}), table=table,
              budget=budget_words(bench, rows, arm_jsonl))
    st["depth_hist"] = collections.Counter(depth_bin(t["depth"]) for t in table)
    st["tier_hist"] = collections.Counter(t["tier"] for t in table)
    st["disp_hist"] = collections.Counter(t["disposition"].split(":")[0].split(" (")[0] for t in table)
    st["localised"] = sum(1 for t in table if not t["top_only"])
    st["top_only"] = sum(1 for t in table if t["top_only"])
    st["both"] = sum(1 for t in table if not t["top_only"] and t["at_top"])
    st["below_only"] = sum(1 for t in table if not t["top_only"] and not t["at_top"])
    st["replayed_top"] = sum(1 for t in table if t["at_top"])
    st["pending"] = [t for t in table if not t["at_top"]]
    st["pending_findings"] = [t for t in st["pending"] if t["disposition"] == "finding"]
    st["ancestor_arm"] = [t for t in table if t["ancestor"]]
    findings = [t for t in table if t["disposition"] == "finding"]
    causes = collections.OrderedDict()
    for t in sorted(findings, key=lambda t: (t["kind"], group_key(t["group"]))):
        c = causes.setdefault((t["cause"], t["kind"], t["group"]),
                              dict(props=[], first=set(), tiers=collections.Counter(), top=0, localised=0, ruled=True))
        c["props"].append(t); c["first"].add(short(t["first"], top) + (" (top only)" if t["top_only"] else ""))
        c["tiers"][t["tier"]] += 1; c["top"] += t["at_top"]; c["localised"] += (not t["top_only"]); c["ruled"] &= t["ruled"]
    st["causes"] = causes
    st["n_findings"] = len(causes)
    st["kind_hist"] = collections.Counter(k for (_, k, _) in causes)
    st["n_finding_rows"] = len(findings)
    st["wholechip"] = None
    for arm in cfg["arms"]:
        if "wholechip" in arm and arm in arm_jsonl:
            js = list(arm_jsonl[arm].values())
            st["wholechip"] = dict(n=len(js), by=collections.Counter(j["status"] for j in js),
                                   props=[label(j["property"]) for j in js],
                                   refuted_props=sum(1 for j in js if j["property"] in props))
    # ---- counting-law assertions: every breakdown sums to its total
    assert len(table) == n and len({t["prop"] for t in table}) == n
    assert sum(st["depth_hist"].values()) == n, bench
    assert st["depth_hist"][DEPTH_BINS[0]] == st["top_only"], bench
    assert sum(st["tier_hist"].values()) == n, bench
    assert sum(st["disp_hist"].values()) == n, bench
    assert st["localised"] + st["top_only"] == n, bench
    assert st["both"] + st["below_only"] == st["localised"], bench
    assert st["replayed_top"] == st["both"] + st["top_only"], bench
    assert st["replayed_top"] + len(st["pending"]) == n, bench
    assert sum(len(c["props"]) for c in causes.values()) == st["n_finding_rows"] == st["disp_hist"]["finding"], bench
    assert sum(st["kind_hist"].values()) == st["n_findings"], bench
    assert sum(len(t["depths"]) for t in table) == len(refuted), bench   # landings, never summed into findings
    for t in table:
        assert t["n_refuting"] == len(t["depths"]) and (t["depth"] == min(d for d in t["depths"] if d >= 1) if not t["top_only"] else t["depth"] == 0)
        assert not t["top_only"] or t["at_top"], f"{bench}: {t['prop']} has no refuting landing anywhere?"
    return st

# ----------------------------------------------------------------------------- rendering
def render(stats):
    L = []; P = L.append
    P("# RQ3 -- Do local checks localise failures of I?")
    P("")
    P("Generated by `artifact/rq/rq3_tables.py` from the frozen ledgers; nothing here is hand-typed. "
      "Population = ASSERT properties with at least one `refuted` landing in the E4 production ledger "
      "(`log/<bench>/verdicts.json`); assume-only landings are never outcomes and never in a denominator. "
      "One row per property (counting law E5); the four verdict values are never merged; reasons are the ledgers' own strings. "
      "Tops: " + "; ".join(f"{b} `{s['top']}` = {s['what']}" for b, s in stats.items()) + ".")
    P("")
    P("Claim boundary applied per row: m ⊭ ŝ_m ⇒ h ⊭ I holds only under correct propagation and valid assumptions. "
      "A row is a *global replay already witnessed* only where the TOP instance itself is refuted with a premise audit; "
      "a row whose premise tier is `conditional-refuted` stands on premises refuted upstream and does NOT license h ⊭ I; "
      "everything else is *replay pending (N8)*.")
    P("")

    for b, s in stats.items():
        P(f"## {b}: per refuted property (asserts) -- first refuting landing, tier, top evidence, ruling")
        P("")
        P(f"Caption. Population: the {s['n_props']} assert properties of {b} with a refuted landing "
          f"({s['n_landings']} refuted landings over all instances -- a landing count, never a finding count; "
          f"{s['n_asserts_props']} assert properties carry a landing at all). Budget: {s['budget']}. "
          "*First refuting landing* = the shallowest refuted instance BELOW the top on the property's route (the module level; "
          "depth from the instance path, top = 0); ties at equal depth are broken by premise tier (unconditional first) and named in the row; "
          "where no assert landing exists below the top the top landing is the only refutation and the row says `top` (top only). "
          "*Module* is `transport.json`'s module for that landing. *Premise copies validated* counts the premise-faithfulness "
          "obligations (`premise_validation.json`) at that instance (they are per instance, not per landing). *Transport step* is the "
          "ownership-path record `transport.json` keeps for that landing (`signals[].path` / `edge`, `round_trip`, `route_depth`). "
          "*Top / enclosing evidence* is the top instance's own verdict in E4 and in the big-budget arms, plus any big-budget refutation "
          "at a strict ancestor that E4 lacked. This table does NOT show: whether the counterexample is producible by the real "
          "environment (that is the N8 replay), the per-signal ownership step through intermediate modules (not recorded -- see "
          "not-derivable), or any bug count (findings are counted per named cause below).")
        P("")
        if not s["table"]:
            P(f"No assert property of {b} is refuted in the E4 ledger (0 refuted landings); there is nothing to localise. "
              "The redemption arm for this benchmark also records 0 refuted landings.")
            P("")
            continue
        P("| # | property | first refuting landing (depth; cex cycle) | module | premise tier at first landing | env constraints carried; premise copies validated at instance | refuting instances (depths) | other assert landings of I | transport step at first landing | top / enclosing evidence | ruled cause (kind, group) | disposition |")
        P("|---|---|---|---|---|---|---|---|---|---|---|---|")
        for t in sorted(s["table"], key=lambda t: (t["disposition"] != "finding", str(t["kind"]), group_key(t["group"]), t["prop"])):
            first = f"`{short(t['first'], s['top'])}`" + (" (top only)" if t["top_only"] else f" (depth {t['depth']})") + \
                    f"; cycle {t['cycle'] if t['cycle'] is not None else '?'}"
            if t["ties"]:
                first += " -- tie at this depth with " + ", ".join(f"`{short(i, s['top'])}`" for i in t["ties"])
            env = (f"{t['env']} env + {t['der']} derived" + (" (sby wrapper assumes + premise lines)" if t["sby"] else "")
                   if t["env"] is not None else "not recorded") + f"; copies {t['copies']}"
            if t["disposition"] == "finding":
                cause = f"{t['cause']} ({t['kind']}, {t['group']}{'' if t['ruled'] else ', PROPOSED'})"
            else:
                cause = f"{t['cause']} ({t['kind']}, {t['group']})" if t["cause"] != "-" else "-"
            P(f"| {t['row']} | `{label(t['prop'])}` | {first} | `{t['module']}` | {t['tier']}{t['flag']} | {env} | "
              f"{t['n_refuting']} ({', '.join('d%d' % d for d in t['depths'])}) | {t['others']} | {t['step']} | {t['evidence']} | "
              f"{cause} | {md_escape(t['disposition'].split(':')[0])} |")
        P("")
        nf = [t for t in s["table"] if t["disposition"] != "finding"]
        P(f"### {b}: rows that are NOT findings ({len(nf)} of {s['n_props']} refuted properties)")
        P("")
        P("Caption. Same population; each line is a refuted property the ruling removed from the findings count, with the ruling's "
          "own words. These rows stay in every denominator of the per-property table above but in no cause group below.")
        P("")
        P("| # | property | disposition (ruling's words) | first refuting landing | tier | refuted at top? |")
        P("|---|---|---|---|---|---|")
        for t in sorted(nf, key=lambda t: str(t["row"])):
            words = md_escape(t["disposition"]) + (f"; class: {t['cause']}" if t["cause"] != "-" else "")
            P(f"| {t['row']} | `{label(t['prop'])}` | {words} | `{short(t['first'], s['top'])}` ({'top only' if t['top_only'] else 'depth %d' % t['depth']}) | {t['tier']} | {'yes' if t['at_top'] else 'no'} |")
        P("")

    P("## Findings by named cause (T1 = hardware/software mismatch, T2 = internal RTL bug)")
    P("")
    P("Caption. Population: the finding rows of the per-property tables (refuted properties whose ruling row is typed T1 or T2 in "
      "`docs/coral-refuted.md` / `docs/plena-refuted.md`); one finding = one cause group, however many properties or instances witness it. "
      "*Localised below top* counts the group's properties with a refuting landing below the top; *replayed at top* counts those refuted "
      "at the top instance itself (coral sby ladder, premise audit). This table does NOT show severity, nor whether a T1 mismatch is a "
      "hardware or a software obligation (the arch-spec's decision), nor tiny-tpu (0 refuted properties).")
    P("")
    P("| bench | cause (ruling's name) | kind | group | properties | first refuting instance(s) | tier(s) at first landing | localised below top | replayed at top (sby) | ruling status |")
    P("|---|---|---|---|---:|---|---|---:|---:|---|")
    for b, s in stats.items():
        for (cause, kind, group), c in s["causes"].items():
            tiers = ", ".join(f"{t} {n}" for t, n in sorted(c["tiers"].items()))
            P(f"| {b} | {cause} | {kind} | {group} | {len(c['props'])} | {', '.join('`%s`' % i for i in sorted(c['first']))} | {tiers} | "
              f"{c['localised']} | {c['top']} | {'ruled' if c['ruled'] else 'proposed'} |")
    P("")

    P("## Consolidated statistics per benchmark")
    P("")
    P("Caption. Population: refuted assert properties per benchmark (E4). Every row is computed from the per-property tables above and each "
      "breakdown is asserted to sum to its total. *Localised below the top* = some refuting landing sits at depth ≥ 1. "
      "*Globally replayed at top* = the top instance is refuted by the sby ladder with a premise audit (coral only; PLENA's top was never "
      "attempted). *Enclosing ancestor refuted (redemption arm)* = an independent big-budget counterexample at a strict ancestor of the "
      "first refuting landing that E4 did not have -- NOT a replay of the module-level counterexample; its tier is reported. "
      "This table does NOT show the N8 attribution (replayed-at-top / replayed-at-ancestor / not-producible / could-not-fit) of any "
      "pending row, and never sums landings into properties or properties into findings.")
    P("")
    keys = list(stats)
    P("| statistic | " + " | ".join(keys) + " |")
    P("|---|" + "---:|" * len(keys))
    def row(name, f):
        P(f"| {name} | " + " | ".join(str(f(stats[k])) for k in keys) + " |")
    row("refuted properties (asserts)", lambda s: s["n_props"])
    row("refuted landings (for reference; never a finding count)", lambda s: s["n_landings"])
    row("localised below the top (a refuting landing at depth ≥ 1)", lambda s: s["localised"])
    row("  of which ALSO refuted at the top (module refutation + global replay)", lambda s: s["both"])
    row("  of which refuted below the top only (top verdict not refuted)", lambda s: s["below_only"])
    row("refuted at the top only (no refuting landing below)", lambda s: s["top_only"])
    row("  of which with no assert landing below the top at all (transport blocked)", lambda s: sum(1 for t in s["table"] if t["top_only"] and t["no_below"]))
    for db in DEPTH_BINS[1:]:
        row(f"first refuting landing at {db}", lambda s, db=db: s["depth_hist"].get(db, 0))
    row(f"first refuting landing: {DEPTH_BINS[0]}", lambda s: s["depth_hist"].get(DEPTH_BINS[0], 0))
    for tr in TIERS:
        row(f"tier at first refuting landing: {tr}" + (" (FLAGGED: does not license h⊭I)" if tr == "conditional-refuted" else ""),
            lambda s, tr=tr: s["tier_hist"].get(tr, 0))
    row("rows: finding", lambda s: s["disp_hist"].get("finding", 0))
    row("rows: deleted by ruling (spec error)", lambda s: s["disp_hist"].get("deleted by ruling", 0))
    row("rows: set aside (not for the paper)", lambda s: s["disp_hist"].get("set aside", 0))
    row("rows: isolation-study (not a finding)", lambda s: s["disp_hist"].get("isolation-study", 0))
    row("findings (distinct named causes)", lambda s: s["n_findings"])
    row("findings: T1 (hardware/software mismatch)", lambda s: s["kind_hist"].get("T1", 0))
    row("findings: T2 (internal RTL bug)", lambda s: s["kind_hist"].get("T2", 0))
    row("globally replayed at top (sby ladder, premise audit) -- properties", lambda s: s["replayed_top"])
    row("  of which in finding rows", lambda s: sum(1 for t in s["table"] if t["at_top"] and t["disposition"] == "finding"))
    row("replay pending (N8) -- properties", lambda s: len(s["pending"]))
    row("  of which in finding rows", lambda s: len(s["pending_findings"]))
    row("  of which deleted / set aside / isolation-study", lambda s: len(s["pending"]) - len(s["pending_findings"]))
    row("enclosing ancestor refuted in redemption arm (independent cex, not a replay) -- properties", lambda s: len(s["ancestor_arm"]))
    row("  of which conditional-refuted at that ancestor", lambda s: sum(1 for t in s["ancestor_arm"] if all(a["tier"] == "conditional-refuted" for a in t["ancestor"])))
    row("pending rows whose top was PROVED in a big-budget arm (split verdict, N8 must resolve)", lambda s: sum(1 for t in s["pending"] if "top: **proved**" in t["evidence"]))
    P("")
    for b, s in stats.items():
        if s["pending_findings"]:
            byc = collections.OrderedDict()
            for t in s["pending_findings"]:
                byc.setdefault(f"{t['cause']} ({t['kind']}, {t['group']})", []).append(t)
            P(f"{b} replay pending, finding rows ({len(s['pending_findings'])}): " +
              "; ".join(f"{c}: " + ", ".join(f"`{label(t['prop'])}` (#{t['row']})" for t in ts) for c, ts in byc.items()) + ".")
        if s["wholechip"]:
            w = s["wholechip"]
            P(f"{b} whole-chip arm (`redemption-20260815-plena-wholechip`): {w['n']} top attempts, statuses "
              + ", ".join(f"{k} {v}" for k, v in w["by"].items())
              + f"; {w['refuted_props']} of them are refuted properties ({', '.join('`%s`' % p for p in w['props'])}); "
              "no top-level verdict for any PLENA refuted property exists.")
    P("")

    P("## Case-study walk data (RQ3 plan: written after N8; the data on hand)")
    P("")
    P("Caption. Population: the two plan candidates, `eew-computed-wrong` (coral) and the PLENA `fetch_is_read` row (the plan's "
      "\"fetch-emitted-as-write\"). Every cell is read from the ledgers; the *replay* cell is what exists today, not the N8 result. "
      "This does NOT show the root-cause mechanism beyond the ruling's class name.")
    P("")
    P("| bench | property (#) | all assert landings of I (instance: verdict, tier) | first refutation | ownership step recorded | replay evidence today | ruled cause |")
    P("|---|---|---|---|---|---|---|")
    for b, want in (("coral-npu", lambda t: t["cause"] == "eew-computed-wrong"), ("PLENA_full", lambda t: label(t["prop"]) == "fetch_is_read")):
        s = stats[b]
        rows = load_verdicts(ROOT / "log" / b / "verdicts.json")
        for t in s["table"]:
            if not want(t):
                continue
            land = "; ".join(f"`{short(r['instance'], s['top'])}`: {r['status']}" + (f", {r['premise_tier']}" if r["premise_tier"] else "")
                             for r in rows if r["property"] == t["prop"] and r["status"] != "assume-only")
            P(f"| {b} | `{label(t['prop'])}` (#{t['row']}) | {land} | `{short(t['first'], s['top'])}` depth {t['depth']}, cycle {t['cycle']}, "
              f"{t['tier']}, {t['env']} env constraints | {t['step']} | {t['evidence']} | {t['cause']} ({t['kind']}) |")
    P("")

    P("## Not derivable from the frozen data")
    P("")
    for x in [
        "Global replay for PLENA: no top-level verdict exists for any of its refuted properties (E4 top = `not attempted: whole-design instance`; the redemption arm's top attempts are all `unknown`; the whole-chip arm's top attempts all died at the memory cap). N8 at depth 1 is the only route.",
        "The N8 attribution (replayed-at-top / replayed-at-ancestor / not-producible / could-not-fit) for every *replay pending* row; the redemption arm's ancestor refutations at `hbm_interface_init` are independent counterexamples (and conditional-refuted), not replays of the module-level trace.",
        "Ownership-path localisation beyond instance depth: `transport.json` records only `path: [\"whole\"]` or `edge: already-local` per signal and `route_depth = 0` for every refuted landing -- no per-signal step through intermediate modules is stored, so 'the ownership-path step' of the plan collapses to the instance itself.",
        "Which of a conditional-granted landing's premises the counterexample actually exercises: the trace lists the premises fed, not which ones bind on the failing path.",
        "Premise-copy faithfulness at the first refuting landings: the obligations at those instances are overwhelmingly `unknown` (timeout 60s) in the premise-validation ledger, so faithfulness of the carried environment at the refuting instance is not established for any coral row and for most PLENA rows.",
        "Whether the two coral properties PROVED at the top in the big-budget arm but refuted at the decode chain (`decode_map_vcpop_mvv`, `decode_map_vfirst_mvv`, ruled eew-computed-wrong) are chip-reachable: the split verdict is recorded, its resolution is not.",
        "For the 10 coral properties refuted at the top only: no module-level landing exists (transport blocked below the top), so nothing can be said about localisation for them in either direction.",
        "Row numbers for the five deleted PLENA rows individually (#81-85): the ruling doc names the range and the group; only the range is reported per property.",
        "Severity, and for T1 rows which side (hardware duty or software obligation) the arch-spec will assign.",
        "tiny-tpu: nothing to localise (0 refuted properties); no evidence about localisation, positive or negative, can be drawn from it.",
    ]:
        P(f"- {x}")
    P("")
    return "\n".join(L)

def main():
    stats = collections.OrderedDict((b, analyse(b)) for b in BENCH)
    md = render(stats)
    OUT.write_text(md, encoding="utf-8")
    print(md)

if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1:
        main()
    else:
        sys.path.insert(0, str(ROOT))
        from artifact.oneclick.table_adapter import main as oneclick_main
        oneclick_main(["--kind", "rq3_tables", *sys.argv[1:]])
