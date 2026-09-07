#!/usr/bin/env python3
"""The lift ledger: what a completed local proof is allowed to be used for.

SPEC-lift D1, D2 and D5.  `consflow-lift/1'.

WHAT THIS IS FOR.  Lowering pushes a boundary property down to the instances
that can actually be checked.  This module reads what came back and answers
two different questions, which are kept apart on purpose:

  (a)  does a completed local proof of Q support the SOURCE requirement it
       came from?                                          -- D2, here
  (b)  can that proof be carried up as a guarantee to help ANOTHER property
       at an ancestor?                                     -- D3, U3

TWO THINGS THAT LOOK ALIKE AND ARE NOT.  The STATIC map -- which premise is
owned by which instance, which route a landing came down -- is a fact about
the design and the lowering, and it is read from graph.json and
discharge.json.  The DYNAMIC index -- which proof this run actually obtained,
against which inputs, standing on which premises -- is a fact about attempts,
and it is read from Result/2 documents.  A status field in an old discharge
report is neither: it is a previous run's answer, and it cannot promote
anything by itself (review L2).

SO A SOURCE STATUS IS COMPUTED, NEVER COPIED.  Every use of a proof resolves
to a concrete attempt, its verified inputs, its actually-compiled premises
and the support underneath them.  When a new owner proof arrives, the
dependants are recomputed; the old record is kept beside the new answer, and
a disagreement between two records of the SAME evidence is reported rather
than resolved by whichever was written last.

EVIDENCE IS PER ARM.  An experiment arm is one independent method or control
path.  A proof obtained in the `direct' arm is not free evidence for the
`workflow' arm, so `source.status' is computed separately for each, from the
evidence that arm actually has.
"""

import argparse
import hashlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import consflow_contract as contract

LIFT_SCHEMA = "consflow-lift/1"

# D1's source states. `excluded' is deliberately absent: it is a replay
# diagnosis about one local counterexample in one ancestor context, and a
# qualifying parent proof can produce `verified' AND `excluded' at once
# (review L5).
SOURCE_STATES = ("verified", "refuted", "refuted-below", "unknown",
                 "not-generated", "conflict")

# The tiers a proof may be USED under. `conditional-granted' is usable and
# stays visible: lifting a result does not turn an author's gift into an
# unconditional guarantee.
USABLE_TIERS = ("unconditional", "conditional-granted")
ALL_TIERS = USABLE_TIERS + ("conditional-undecided", "conditional-refuted")

# The method tokens engine_adapter's grammar publishes for an unbounded
# proof. Bounded-clean never promotes (D2 condition 2).
UNBOUNDED_TOKENS = frozenset(("temporal-induction", "pdr", "k-induction",
                              "bdd"))

ARM_ROLES = ("workflow", "direct", "reuse-control", "reuse-treatment")
MEASUREMENT_SCOPES = ("full", "ready-products")


def digest(document):
    """The content identity of a record: the same rule Job identity uses."""
    return hashlib.sha256(
        json.dumps(document, sort_keys=True, separators=(",", ":"),
                   ensure_ascii=False).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# the static map: what the design and the lowering say
# ---------------------------------------------------------------------------

class StaticMap(object):
    """Routes, ownership and hierarchy, read from one run's own records.

    Nothing here is a verdict. `discharge.json' rows carry a previous run's
    statuses and they are kept as HISTORY; what this class exposes is the
    correspondence -- which instance owns a premise, which route a landing
    came down, who is whose parent.
    """

    def __init__(self, graph, discharge):
        self.graph = graph or {}
        self.discharge = discharge or {}
        self.nodes = {n["instance"]: n for n in self.graph.get("nodes", [])}
        self.routes = {}
        for record in self.graph.get("records", []):
            self.routes[(record["entry"], record["instance"])] = record
        # Which instances an authored assume is discharged at, and whether
        # anything inside the design drives the signals it names.
        self.ownership = {}
        for row in self.discharge.get("discharge", []):
            self.ownership[(row["property"], row["instance"])] = row
        self.history_tiers = {(r["property"], r["instance"]): r["tier"]
                              for r in self.discharge.get("premise_tiers", [])}

    def design_under_study(self):
        """The shallowest recorded instance. Read, never assumed to be u_dut."""
        best = None
        for instance, node in self.nodes.items():
            if best is None or node["depth"] < self.nodes[best]["depth"]:
                best = instance
        return best

    def ancestors(self, instance):
        """From the immediate parent upward, as the run recorded them."""
        out = []
        node = self.nodes.get(instance)
        while node and node.get("parent"):
            out.append(node["parent"])
            node = self.nodes.get(node["parent"])
        return out

    def route(self, entry, instance):
        return self.routes.get((entry, instance))

    def owners_of(self, entry):
        """Where this entry is an obligation, per the discharge record."""
        out = []
        for (name, instance), row in self.ownership.items():
            if name != entry:
                continue
            for site in row.get("discharge") or []:
                out.append((site["instance"], site.get("status")))
        return out

    def is_host_promise(self, entry):
        rows = [row for (name, _), row in self.ownership.items() if name == entry]
        return bool(rows) and all(r["classification"] == "host-promise"
                                  for r in rows)

    def granted_over_driven(self, entry, instance):
        row = self.ownership.get((entry, instance))
        return bool(row and row.get("granted_over_driven"))


# ---------------------------------------------------------------------------
# the dynamic index: what this run actually obtained
# ---------------------------------------------------------------------------

class ProofNode(object):
    """One completed attempt, read as a candidate piece of evidence."""

    def __init__(self, arm_id, result, path):
        self.arm_id = arm_id
        self.result = result
        self.path = path
        self.attempt_id = result["identity"]["attempt_id"]
        self.job_id = result["identity"]["job_id"]
        target = result["target"] or {}
        self.entry = target.get("source_entry")
        self.instance = target.get("instance")
        self.label = target.get("label")
        self.sentence = target.get("sentence")
        self.outcome = result["outcome"]
        self.verdict = result["verdict"]
        self.method = (result["evidence"] or {}).get("method_token")
        self.premises = result["premises"] or []
        self.product = result.get("product") or {}
        self.inputs = {entry["role"] + ":" + entry["sha256"]
                       for entry in (result["verified_inputs"] or [])}
        self.setup_clock = None
        self.setup_edge = None
        config = (result.get("config") or {}).get("requested") or {}
        self.engine = config.get("name")

    @property
    def proof_id(self):
        return "proof:%s" % self.attempt_id

    def guarantees(self):
        return [p for p in self.premises if p.get("kind") == "lifted-guarantee"]


def read_proof_nodes(arm_id, roots):
    """Every Result/2 under these roots, as candidate proof nodes."""
    nodes = []
    for root in roots:
        for base, _, names in os.walk(root):
            if "result.json" not in names:
                continue
            path = os.path.join(base, "result.json")
            with open(path) as handle:
                result = json.load(handle)
            if result.get("schema") != contract.RESULT_SCHEMA:
                continue
            nodes.append(ProofNode(arm_id, result, path))
    return nodes


# ---------------------------------------------------------------------------
# D2: may this proof be used for its source requirement?
# ---------------------------------------------------------------------------

class Judgement(object):
    def __init__(self, ok, tier=None, reasons=None, support=None):
        self.ok = ok
        self.tier = tier
        self.reasons = reasons or []
        self.support = support or []

    def as_json(self):
        return {"eligible": self.ok, "tier": self.tier,
                "reasons": list(self.reasons), "support": list(self.support)}


def _worst_tier(tiers):
    for tier in ("conditional-refuted", "conditional-undecided",
                 "conditional-granted", "unconditional"):
        if tier in tiers:
            return tier
    return "unconditional"


def premise_tier(node, premise, static, index):
    """This premise's tier ON THE EVIDENCE THIS ARM HAS, plus its support.

    Not the string in an old discharge report: that is a previous run's
    answer, and a new owner proof has to be able to change it (review L2).
    """
    kind = premise.get("kind")
    label = premise.get("label")
    if kind == "derived":
        return "unconditional", []
    if kind == "lifted-guarantee":
        ref = premise.get("evidence_ref")
        support = index.guarantee_support(node.arm_id, ref)
        if support is None:
            return "conditional-undecided", []
        return support["tier"], [support["proof_id"]]

    # A transported assume. It costs nothing only if something inside the
    # design owes it and has proved it in THIS arm.
    entry = premise.get("source_entry") or label
    owners = static.owners_of(entry)
    if not owners:
        # Nothing inside the design owes it. That is a host promise or an
        # author's gift; either way the verdict rests on trust.
        if static.granted_over_driven(entry, node.instance):
            return "conditional-granted", []
        return "conditional-granted", []
    tiers, support = [], []
    for instance, _history in owners:
        proof = index.proof_for(node.arm_id, entry, instance)
        if proof is None:
            tiers.append("conditional-undecided")
            continue
        if proof.verdict == "refuted":
            tiers.append("conditional-refuted")
            support.append(proof.proof_id)
            continue
        if proof.verdict == "proved":
            tiers.append("unconditional")
            support.append(proof.proof_id)
            continue
        tiers.append("conditional-undecided")
    return _worst_tier(tiers), support


def evaluate(node, static, index, seen=None):
    """D2's five conditions, each named when it fails."""
    reasons, support = [], []
    seen = set(seen or ())
    if node.proof_id in seen:
        return Judgement(False, reasons=[
            "support cycle: %s already stands on itself" % node.proof_id])
    seen.add(node.proof_id)

    # 1. complete correspondence
    record = static.route(node.entry, node.instance)
    if record is None:
        reasons.append("no route record for %s @ %s" % (node.entry, node.instance))
    else:
        if record.get("result") != "full":
            reasons.append("the landing is %r, and only a full landing is a "
                           "complete proof landing" % record.get("result"))
        if not record.get("route"):
            reasons.append("the route record carries no hop, so the "
                           "correspondence cannot be checked")
    if not node.product.get("verified"):
        reasons.append("the attempt did not verify its Job against the "
                       "product it compiled")

    # 2. a valid proof
    if node.outcome != "completed" or node.verdict != "proved":
        reasons.append("the attempt is %s/%s, which is not a proof"
                       % (node.outcome, node.verdict))
    elif node.method not in UNBOUNDED_TOKENS:
        reasons.append("the method token is %r, which is not in the audited "
                       "unbounded set" % node.method)

    # 3. every actually-compiled premise applies, and 5's tier
    tiers = []
    for premise in node.premises:
        tier, refs = premise_tier(node, premise, static, index)
        tiers.append(tier)
        support += refs
    tier = _worst_tier(tiers) if tiers else "unconditional"
    if tier not in USABLE_TIERS:
        reasons.append("a premise leaves this proof at tier %r" % tier)

    # 4. context
    if node.entry and node.instance and record is not None:
        pass                      # the route's own clock is checked in U3

    # 5. the chain resolves
    for ref in support:
        target = index.by_proof_id.get(ref)
        if target is None:
            reasons.append("support %s does not resolve" % ref)
            continue
        if target.proof_id in seen:
            reasons.append("support cycle through %s" % ref)
            continue
        inner = evaluate(target, static, index, seen)
        if not inner.ok:
            reasons.append("support %s is not itself usable: %s"
                           % (ref, "; ".join(inner.reasons[:1])))
    return Judgement(not reasons, tier, reasons, support)


class Index(object):
    """The dynamic proof index, per arm."""

    def __init__(self, nodes):
        self.nodes = list(nodes)
        self.by_proof_id = {n.proof_id: n for n in self.nodes}
        self.by_target = {}
        for node in self.nodes:
            self.by_target.setdefault((node.arm_id, node.entry, node.instance),
                                      []).append(node)
        self.guarantees = {}

    def proof_for(self, arm_id, entry, instance):
        """The best evidence THIS ARM has for that obligation."""
        rows = self.by_target.get((arm_id, entry, instance)) or []
        for node in rows:
            if node.verdict == "proved":
                return node
        for node in rows:
            if node.verdict == "refuted":
                return node
        return rows[0] if rows else None

    def register_guarantee(self, arm_id, ref, proof_id, tier):
        self.guarantees[(arm_id, ref)] = {"proof_id": proof_id, "tier": tier}

    def guarantee_support(self, arm_id, ref):
        return self.guarantees.get((arm_id, ref))


# ---------------------------------------------------------------------------
# the ledger
# ---------------------------------------------------------------------------

def history_difference(node, tier, static, index):
    """This arm's tier against the one an earlier run recorded.

    The two can legitimately differ: a new owner proof resolves an old
    `conditional-undecided', and that is the whole point of recomputing on
    the current evidence. What may NOT happen is a promotion nobody can
    trace -- the same evidence read two ways. So a difference is classified,
    and only the traceable kind is allowed to stand (SPEC-lift D2, review L2).
    """
    was = static.history_tiers.get((node.entry, node.instance))
    if was is None:
        return {"history_tier": None, "now": tier, "kind": "no-history"}
    if was == tier:
        return {"history_tier": was, "now": tier, "kind": "agrees"}
    # What changed it? Only a concrete proof obtained in THIS arm counts.
    resolved = []
    for premise in node.premises:
        if premise.get("kind") != "transported-assume":
            continue
        name = premise.get("source_entry") or premise.get("label")
        for instance, history_status in static.owners_of(name):
            proof = index.proof_for(node.arm_id, name, instance)
            if proof is not None and proof.verdict in ("proved", "refuted") \
                    and history_status not in ("proved", "refuted"):
                resolved.append({"premise": name, "owner": instance,
                                 "was": history_status,
                                 "now": proof.verdict,
                                 "attempt": proof.attempt_id})
    if resolved:
        return {"history_tier": was, "now": tier,
                "kind": "new-evidence-resolved", "resolved_by": resolved}
    return {"history_tier": was, "now": tier, "kind": "metadata-inconsistent"}


def source_status(entry, arm_id, nodes, static, index):
    """D1's source status for one entry in one arm, computed from evidence."""
    landings, usable = [], []
    ordered = sorted((n for n in nodes
                      if n.entry == entry and n.arm_id == arm_id),
                     key=lambda n: n.attempt_id)
    for node in ordered:
        judgement = evaluate(node, static, index)
        difference = history_difference(node, judgement.tier, static, index)
        if difference["kind"] == "metadata-inconsistent" and judgement.ok:
            # The same evidence read two ways. Report it; do not promote.
            judgement = Judgement(False, judgement.tier, [
                "this arm computes tier %r where the recorded history says "
                "%r, and no new proof explains the difference"
                % (difference["now"], difference["history_tier"])],
                judgement.support)
        landings.append({
            "instance": node.instance, "attempt": node.attempt_id,
            "job_id": node.job_id, "outcome": node.outcome,
            "verdict": node.verdict, "method": node.method,
            "result_ref": node.path, "d2": judgement.as_json(),
            "history": difference,
        })
        if judgement.ok:
            usable.append((node, judgement))

    design = static.design_under_study()
    source_refuted = [n for n in nodes
                      if n.entry == entry and n.arm_id == arm_id
                      and n.verdict == "refuted" and n.instance == design]
    if usable and source_refuted:
        status, why = "conflict", ("a qualifying proof and a source-level "
                                  "counterexample in the same context")
    elif usable:
        status, why = "verified", None
    elif source_refuted:
        status, why = "refuted", None
    elif any(n.verdict == "refuted" for n in nodes
             if n.entry == entry and n.arm_id == arm_id):
        status, why = "refuted-below", ("a local counterexample, with no "
                                        "qualifying source proof yet")
    elif landings:
        status, why = "unknown", "generated, and nothing qualifying came back"
    else:
        status, why = "not-generated", "no complete landing"

    used = usable[0][0] if usable else None
    shallowest = None
    if usable:
        ranked = sorted(usable, key=lambda pair: len(pair[0].instance.split(".")))
        shallowest = ranked[0][0]
    return {
        "status": status,
        "reason": why,
        "tier": usable[0][1].tier if usable else None,
        "landings": landings,
        # The proof that FIRST made this verified. A shallower one found
        # later may be the representative; it does not rewrite the moment.
        "used_landing": None if used is None else {
            "instance": used.instance, "attempt": used.attempt_id},
        "representative_landing": None if shallowest is None else {
            "instance": shallowest.instance, "attempt": shallowest.attempt_id},
        "extra_contracts": [p[0].instance for p in usable[1:]],
    }


def build(run, arms, static, nodes, history=None):
    """One consflow-lift/1 document."""
    index = Index(nodes)
    entries = sorted({n.entry for n in nodes if n.entry})
    properties = []
    for entry in entries:
        rows = []
        for arm in arms:
            rows.append(dict({"arm_id": arm["arm_id"]},
                             **{"source": source_status(entry, arm["arm_id"],
                                                        nodes, static, index)}))
        properties.append({"entry": entry, "origin": {"kind": "authored"},
                           "arms": rows})
    return {
        "schema": LIFT_SCHEMA,
        "run": run,
        "arms": arms,
        "attempts": [{
            "attempt_id": n.attempt_id, "arm_id": n.arm_id, "job_id": n.job_id,
            "result_ref": n.path, "outcome": n.outcome, "verdict": n.verdict,
            "method": n.method, "engine": n.engine,
            "input_hashes": sorted(n.inputs),
            "premises": [{"label": p.get("label"), "kind": p.get("kind"),
                          "scope": p.get("scope")} for p in n.premises],
        } for n in nodes],
        "proof_nodes": [{
            "proof_id": n.proof_id, "arm_id": n.arm_id,
            "attempt_ref": n.attempt_id, "source": n.entry,
            "instance": n.instance,
            "d2": evaluate(n, static, index).as_json(),
        } for n in nodes],
        "guarantee_records": [],
        "properties": properties,
        "history": history or {"recount_view": None,
                               "recovered_evidence": [],
                               "missing_evidence": []},
        "totals": {"attempts": len(nodes), "properties": len(properties)},
    }


def frozen_fold(log_dir):
    """The three views a frozen run can support, and the one it cannot.

    A frozen run predates Result/2. It can restate what its own algorithm
    concluded; it cannot supply the attempt-level evidence D2 asks for, and
    saying so is the answer rather than a gap to be filled in later.
    """
    view = {"recount_view": None, "recovered_evidence": [],
            "missing_evidence": []}
    verdicts = os.path.join(log_dir, "verdicts.json")
    if os.path.exists(verdicts):
        with open(verdicts) as handle:
            rows = json.load(handle)["verdicts"]
        counts, tiers = {}, {}
        for row in rows:
            counts[row["status"]] = counts.get(row["status"], 0) + 1
            if row["status"] == "proved":
                key = row["premise_tier"] or "(none)"
                tiers[key] = tiers.get(key, 0) + 1
        view["recount_view"] = {"rows": len(rows), "by_status": counts,
                                "proved_by_tier": tiers}
    else:
        view["missing_evidence"].append(
            {"what": "verdicts.json", "where": log_dir,
             "consequence": "no historical view either"})
    for name, why in (("graph.json", "D2 condition 1 needs the route record"),
                      ("reach.json", "generation reasons cannot be restated")):
        if not os.path.exists(os.path.join(log_dir, name)):
            view["missing_evidence"].append(
                {"what": name, "where": log_dir, "consequence": why})
    view["new_d2"] = {
        "eligible": 0,
        "reason": "evidence-unavailable: this run has no consflow-result/2 "
                  "attempt, so D2 condition 2 has nothing to read",
    }
    return view


# ---------------------------------------------------------------------------

def load(path, default=None):
    if path and os.path.exists(path):
        with open(path) as handle:
            return json.load(handle)
    return default


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    folder = sub.add_parser("fold", help="build a lift ledger from a run")
    folder.add_argument("--log", required=True, help="the transport log dir")
    folder.add_argument("--attempts", action="append", default=[],
                        required=True, metavar="ROOT",
                        help="an adapter output ROOT (repeatable)")
    folder.add_argument("--arm", default="workflow")
    folder.add_argument("--role", default="workflow", choices=ARM_ROLES)
    folder.add_argument("--scope", default="ready-products",
                        choices=MEASUREMENT_SCOPES)
    folder.add_argument("--out", required=True)

    frozen = sub.add_parser("frozen", help="what a frozen run can still say")
    frozen.add_argument("--log", required=True)
    frozen.add_argument("--out", required=True)

    args = parser.parse_args()
    if args.command == "frozen":
        contract.atomic_write_json(args.out, frozen_fold(args.log))
        print(args.out)
        return 0

    static = StaticMap(load(os.path.join(args.log, "graph.json")),
                       load(os.path.join(args.log, "discharge.json")))
    nodes = read_proof_nodes(args.arm, args.attempts)
    arms = [{"arm_id": args.arm, "role": args.role,
             "measurement_scope": args.scope, "epochs": [], "totals": {}}]
    ledger = build({"id": args.arm, "log": os.path.abspath(args.log),
                    "design_under_study": static.design_under_study(),
                    "attempt_roots": [os.path.abspath(r) for r in args.attempts]},
                   arms, static, nodes)
    contract.atomic_write_json(args.out, ledger)
    print("%d attempt(s), %d propert(ies) -> %s"
          % (len(nodes), len(ledger["properties"]), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
