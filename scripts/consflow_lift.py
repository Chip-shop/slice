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

import os
import sys

# Completed-result qualification is native. Dispatch before importing the
# legacy run/pair/replay machinery; Python only forwards the command line.
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "fold":
    executable = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                              "build", "consflow_qualify")
    if not os.path.isfile(executable):
        raise SystemExit("Build the native checker: cmake --build build --target consflow_qualify")
    os.execv(executable, [executable, *sys.argv[2:]])

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import symeval_fields

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import consflow_contract as contract

# The ledger contract lives with the other contracts; this name is the
# same object, imported so a reader of this file sees where it comes
# from (review R3).
LIFT_SCHEMA = contract.LIFT_SCHEMA

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADAPTER = os.path.join(REPO, "scripts", "engine_adapter.py")
GENERATOR = os.path.join(REPO, "scripts", "consflow_jobs.py")
VEVAL = os.path.join(REPO, "build", "veval")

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

    def __init__(self, graph, discharge, transport=None):
        self.graph = graph or {}
        self.discharge = discharge or {}
        # What the lowering said it carried, and over which signals. Read
        # only; nothing here is a verdict.
        self.transport = transport or {}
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

    def arrived(self, entry, instance):
        """The source signals a transported entry arrived over, here.

        `transport.json' is where the lowering says which signals of the
        boundary reached this landing. A reset contract is about a signal,
        and that is where the signal is written down (review lift-v3).
        """
        for row in (self.transport or {}).get("transports", []):
            if row.get("property") == entry and row.get("instance") == instance:
                return list(row.get("arrived") or ())
        return []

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
        config = (result.get("config") or {}).get("requested") or {}
        self.engine = config.get("name")
        # THE JOB THE ATTEMPT VERIFIED, beside its Result. The adapter keeps
        # it at `request.json' in the attempt directory, and it is the only
        # place the clock model, the reset contract and the initial state
        # this proof was obtained under are written down (review R1).
        self.job = None
        directory = result.get("attempt_dir")
        if directory:
            kept = os.path.join(directory, "request.json")
            if os.path.exists(kept):
                with open(kept) as handle:
                    self.job = json.load(handle)
        setup = (self.job or {}).get("setup") or {}
        self.setup_clock = setup.get("clock")
        self.setup_edge = setup.get("clock_edge")
        self.setup_model = setup.get("clock_model")
        self.setup_reset = setup.get("reset") or {}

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
    def __init__(self, ok, tier=None, reasons=None, support=None, support_qualification=None):
        self.ok = ok
        self.tier = tier
        self.reasons = reasons or []
        self.support = support or []
        self.support_qualification = support_qualification or []

    def as_json(self):
        return {"eligible": self.ok, "tier": self.tier,
                "reasons": list(self.reasons), "support": list(self.support),
                "support_qualification": list(self.support_qualification)}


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
    if kind == "design-binding":
        # Usability still requires the actual sentence/original input
        # equality check in environment_context, plus the product audit.
        return "unconditional", []
    if kind == "lifted-guarantee":
        ref = premise.get("evidence_ref")
        support = index.guarantee_support(node.arm_id, ref)
        if support is None:
            return "conditional-undecided", []
        return support["tier"], [support["proof_id"]]

    if kind != "transported-assume":
        return "conditional-undecided", []

    # A transported assume. It costs nothing only if something inside the
    # design owes it and has proved it in THIS arm.
    entry = premise.get("source_entry") or label
    field_records = [r for r in index.symeval
                     if r.get("schema") == "consflow-symeval/3"
                     and r.get("instance") == node.instance
                     and r.get("field", {}).get("derived_entry") == entry]
    if field_records:
        if len(field_records) != 1 or not field_records[0].get("_field_validation", {}).get("checked"):
            return "conditional-undecided", []
        field_record = field_records[0]
        source = field_record["source_property"]
        antecedent = field_record.get("antecedent") or {}
        if field_record["field"]["source_role"] == "assume" and antecedent.get("role") == "authored-root-assume":
            return ("conditional-granted" if static.is_host_promise(entry)
                    else "conditional-undecided"), []
        owners = static.owners_of(entry)
        entry = source  # owner Results concern the original source sentence
        if not owners:
            return "conditional-undecided", []
    else:
        owners = static.owners_of(entry)
    if not owners:
        # Nothing inside the design owes it. That is a host promise or an
        # author's gift; either way the verdict rests on trust.
        if static.granted_over_driven(entry, node.instance):
            return "conditional-granted", []
        return "conditional-granted", []
    tiers, support = [], []
    for instance, _history in owners:
        _qualification_check()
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


def verified_product(node):
    """The product file the attempt actually compiled, as a manifest.

    The snapshot the adapter kept is the evidence: it is the bytes that
    were compiled, beside their hash. Falling back to the path the Result
    names reads a file that may have moved on, so that is a second choice
    and it is reported as one.
    """
    import consflow_product as product_reader
    for entry in node.result.get("verified_inputs") or ():
        if entry.get("role") == "product" and entry.get("snapshot_path"):
            if os.path.exists(entry["snapshot_path"]):
                return (product_reader.manifest(entry["snapshot_path"]),
                        "the snapshot the attempt kept")
    path = (node.result.get("product") or {}).get("path")
    if path and os.path.exists(path):
        return product_reader.manifest(path), "the product path the Result names"
    return None, None


def reset_report(node, static):
    """Is the reset the attempt ran under the one this landing HAS?

    A name that merely appears somewhere in the lowering is not a reset
    contract: review lift-v3 pointed out that the old set held every entry,
    plain asserts included, so an obligation's name could be written into a
    Job's reset and pass. The product the attempt compiled is what states
    the contract at this landing, so that is what it is compared against,
    and the entry it names has to be an assumption that arrived here whole
    -- never one of this product's own obligations.
    """
    reasons = []
    stated = dict(node.setup_reset or {})
    manifest, origin = verified_product(node)
    report = {"attempt": stated, "product": None, "product_read_from": origin,
              "arrived_over": [], "recognised": False}
    if node.job is None:
        return dict(report, reasons=["the attempt kept no verified Job, so "
                                     "the reset it ran under cannot be read"])
    if manifest is None:
        return dict(report, reasons=["the product this attempt compiled is "
                                     "not readable, so the reset contract at "
                                     "this landing cannot be established"])
    carried = dict(manifest.get("reset") or {})
    report["product"] = carried
    for field in ("kind", "source_entry", "initial_state", "text"):
        if stated.get(field) != carried.get(field):
            reasons.append("the Job says reset %s=%r and the product it "
                           "compiled says %r"
                           % (field, stated.get(field), carried.get(field)))
    if stated.get("initial_state") not in contract.INITIAL_STATES:
        reasons.append("the initial state %r is not one the contract names"
                       % stated.get("initial_state"))
    if carried.get("kind") != "reset-contract":
        if stated.get("initial_state") not in (None, "unconstrained"):
            reasons.append("the attempt starts from %r and this landing has "
                           "no reset contract behind it"
                           % stated.get("initial_state"))
        report["recognised"] = not reasons
        return dict(report, reasons=reasons)

    named = carried.get("source_entry")
    if not named:
        reasons.append("the product states a reset contract with no source "
                       "entry")
    if named and named not in (carried.get("text") or ""):
        reasons.append("the product's reset text does not name %r, so which "
                       "authored statement it renders is unclear" % named)
    # AN OBLIGATION IS NOT A CONTRACT. A property this very product is asked
    # to prove cannot also be the environment it is proved under.
    obligations = {row.get("source_entry")
                   for row in (manifest.get("targets") or {}).values()}
    if named in obligations:
        reasons.append("%r is an obligation of this product, and an "
                       "obligation is not a reset contract" % named)
    # AND IT HAS TO HAVE ARRIVED HERE, whole, over signals the lowering
    # recorded -- that is the landing and the signal the contract is about.
    route = static.route(named, node.instance)
    if route is None:
        reasons.append("the lowering records no landing of %r at %s"
                       % (named, node.instance))
    elif route.get("result") != "full":
        reasons.append("the lowering records %r arriving %r at %s"
                       % (named, route.get("result"), node.instance))
    arrived = static.arrived(named, node.instance)
    report["arrived_over"] = arrived
    if not arrived:
        reasons.append("the lowering records no signal that %r arrived over "
                       "at %s, so which reset it constrains is unknown"
                       % (named, node.instance))
    report["recognised"] = not reasons
    return dict(report, reasons=reasons)


def compiled_premise_audit(node):
    """Re-read every actually compiled premise instead of trusting metadata."""
    import consflow_product as reader
    manifest, _ = verified_product(node)
    if manifest is None:
        return ["actually compiled product premise set is unavailable"]
    actual = reader.verified_premises(manifest, node.label)
    claimed = compiled_premises(node)
    fields = ("kind", "label", "text", "scope", "source_entry", "clock", "clock_edge", "evidence_ref")
    canonical = lambda rows: sorted([tuple(str(p.get(f)) for f in fields) for p in rows])
    if canonical(actual) != canonical(claimed):
        return ["actually compiled product premise set differs from the attempt's verified-premise metadata"]
    return []


def environment_context(node, static, records=None, require_source_environment=False):
    """Do source executions establish the actual proof premises?

    A known empty list and safe omission are valid weaker environments. Each
    actually compiled premise still needs its source identity/applicability;
    a partial clause requires checked source-to-constraint implication.
    Refutation additionally requires the original source premise set, since
    omission may admit a trace forbidden at the source. Reset/initial state,
    actual compiled-product audit and symeval conditions apply in both cases.
    """
    reasons, rows = compiled_premise_audit(node), []
    sigma_snapshot, sigma_audit, sigma_reads = None, None, []
    landing = static.nodes.get(node.instance)
    stated = (landing or {}).get("premises")
    if landing is None or "premises" not in landing or not isinstance(stated, list):
        reasons.append("the lowering records no environment for %s, so what "
                       "this proof stands on at the source is unknown" % node.instance)
        stated = []
    by_name = {p.get("assume"): p for p in stated}
    compiled_rows = compiled_premises(node)
    compiled = {p.get("source_entry") for p in compiled_rows}
    # Proof may use a weaker environment: omission adds legal behaviors.
    # Refutation needs the original source environment as well.
    if require_source_environment:
        for premise in stated:
            name = premise.get("assume")
            if premise.get("arrival") != "full":
                reasons.append("the source premise %s is not full at the root" % name)
            if name not in compiled:
                reasons.append("the source premise %s was not compiled by this attempt" % name)
    for actual in compiled_rows:
        kind = actual.get("kind")
        name = actual.get("source_entry")
        row = {"premise": name, "kind": kind, "compiled_by_the_attempt": True}
        if kind == "transported-assume":
            premise = by_name.get(name)
            row["arrival"] = (premise or {}).get("arrival")
            if premise is None:
                reasons.append("actually compiled premise %s has no source environment record" % name)
            relation = (static.route(name, node.instance) or {}).get("correspondence")
            correspondence_ok = bool(relation and relation.get("target_sentence") == actual.get("text")
                                     and relation.get("target_clock") == actual.get("clock")
                                     and relation.get("target_edge") == actual.get("clock_edge"))
            if premise is not None and premise.get("arrival") != "full":
                # This implication is direction-specific; a grade alone is
                # never evidence for the actual consumed weakened sentence.
                if not (correspondence_ok and relation.get("status") == "checked-weakening"
                        and relation.get("direction") == "source-assumption-implies-consumed-constraint"):
                    reasons.append("actually compiled premise %s lacks checked weakening evidence (arrival %r)" % (name, premise.get("arrival")))
            if static.graph.get("correspondence_workflow"):
                if not correspondence_ok or relation.get("status") not in ("checked", "checked-weakening"):
                    reasons.append("actually compiled premise %s lacks applicable checked correspondence" % name)
        elif kind == "design-binding":
            import consflow_product as reader
            manifest, _ = verified_product(node)
            stated_fact = ((manifest or {}).get("assumes") or {}).get(actual.get("label"), {})
            valid, reason = reader.check_design_binding(stated_fact, landing or {})
            if valid:
                import source_sigma
                # One verified snapshot belongs only to this environment call.
                # Failed reads are also retained; later facts cannot hide them.
                stage = source_sigma._ACTIVE_STAGE.get()
                reused = sigma_audit is not None
                try:
                    if stage is not None:
                        stage.check()
                    if not reused:
                        sigma_snapshot, sigma_audit = source_sigma.from_job(node.job, require_identity=True)
                        sigma_reads.append(sigma_audit)
                    if stage is not None:
                        stage.check()
                except ValueError as exc:
                    valid, reason = False, str(exc)
                row["source_sigma"] = {"snapshot_read_index": 0 if sigma_reads else None,
                                       "reused_within_environment": sigma_audit is not None and reused,
                                       "job_id": (node.job or {}).get("job_id")}
                sigma, audit = (sigma_snapshot if valid else None), (sigma_audit or {})
                binding = stated_fact["design_binding"]
                edge = next((e for e in (sigma or {}).get("edges", [])
                             if e["instance"] == node.instance and e["module"] == binding["module"]), None)
                bindings = [b for b in (edge or {}).get("bindings", [])
                            if b.get("port") == node.instance + "." + binding["port"]
                            and b.get("direction") == "in" and b.get("kind") == "constant"]
                if not valid:
                    pass
                elif len(bindings) != 1:
                    valid, reason = False, "original input re-read has no unique constant binding: " + str(audit.get("reason"))
                else:
                    actual_fact = dict(stated_fact, text=binding["port"] + " == " + bindings[0]["parent_expr"])
                    valid, reason = reader.check_design_binding(actual_fact, landing or {})
                if stage is not None:
                    try:
                        stage.check()
                    except ValueError as exc:
                        valid, reason = False, str(exc)
            row["design_binding_checked"] = valid
            if not valid:
                reasons.append("actually compiled fixed premise %s: %s" % (actual.get("label"), reason))
        elif kind not in ("derived", "lifted-guarantee"):
            reasons.append("actually compiled premise kind %r has no source applicability rule" % kind)
        field_records = [r for r in (records or [])
                         # A failed field attempt has no derived entry. It
                         # cannot identify an unrelated anonymous reset or
                         # design premise: absent identities are not equal
                         # scoped property identities. Actual field routes
                         # still require their certificate below.
                         if isinstance(name, str) and bool(name.strip())
                         and r.get("schema") == "consflow-symeval/3"
                         and r.get("instance") == node.instance
                         and r.get("field", {}).get("derived_entry") == name]
        field_hops = [h for h in (static.route(name, node.instance) or {}).get("route", [])
                      if h.get("kind") == "symeval" and str(h.get("relation", "")).startswith("field:")]
        if field_hops and not field_records:
            reasons.append("actually compiled field premise %s has no /3 record" % name)
        if field_records:
            if len(field_records) != 1 or not field_records[0].get("_field_validation", {}).get("checked"):
                reasons.append("actually compiled field premise %s has no validated /3 certificate" % name)
            else:
                field_record = field_records[0]
                product = field_record["_field_validation"]["product"]
                if (actual.get("text") != product["body"] or
                        actual.get("clock") != product["clock"] or
                        actual.get("clock_edge") != product["edge"]):
                    reasons.append("actually compiled field premise %s differs from /3 checked target" % name)
                row["original_source_entry"] = field_record["source_property"]
                row["field_correspondence_checked"] = True
        rows.append(row)

    # THE RESET CONTRACT AND THE INITIAL STATE, checked against the product
    # this attempt compiled and the landing the lowering recorded.
    reset = reset_report(node, static)
    reasons += reset["reasons"]

    # EVERY SYMEVAL HOP ON THE ROUTE. A landing that came down a relation
    # stands on that relation, and its antecedent is a condition too.
    route = static.route(node.entry, node.instance) or {}
    by_id = {row.get("id"): row for row in (records or [])}
    hops = []
    for hop in route.get("route") or []:
        if hop.get("kind") != "symeval":
            continue
        found = by_id.get(hop.get("relation"))
        row = {"relation": hop.get("relation"), "detail": hop.get("detail"),
               "record": found is not None}
        if found is None:
            reasons.append("the route crosses symeval relation %s and this "
                           "run kept no record of it" % hop.get("relation"))
        else:
            obligation = (found.get("obligation") or {}).get("status")
            antecedent = found.get("antecedent") or {}
            row["obligation"] = obligation
            row["antecedent_tier"] = antecedent.get("tier")
            if obligation != "proved":
                reasons.append("symeval relation %s has obligation %r"
                               % (hop.get("relation"), obligation))
            if antecedent and antecedent.get("tier") not in USABLE_TIERS:
                reasons.append("symeval relation %s stands on %s at tier %r"
                               % (hop.get("relation"),
                                  antecedent.get("property"),
                                  antecedent.get("tier")))
        hops.append(row)

    return {"instance": node.instance, "premises": rows, "reset": reset,
            "source_sigma_reads": sigma_reads, "symeval_hops": hops,
            "clock": {"clock": node.setup_clock, "clock_edge": node.setup_edge,
                      "clock_model": node.setup_model},
            "confirmed": not reasons, "reasons": reasons}


def source_context(node):
    """D2's condition 4, checked here from the saved documents.

    `product.verified' is the adapter's own statement that a Job and the
    file it compiled agree. Using a proof to settle a SOURCE entry is this
    module's decision, so this module reads the evidence again: the clock
    and edge the attempt ran on, the clock model, and whether the premise
    set the Result reports is the set the product states, by content
    (review R1).
    """
    reasons = compiled_premise_audit(node)
    product = node.result.get("product") or {}
    report = {"clock": {"job": node.setup_clock, "product": product.get("clock"),
                        "job_edge": node.setup_edge,
                        "product_edge": product.get("clock_edge"),
                        "model": product.get("clock_model")},
              "premises": [], "job_ref": (node.result.get("request")
                                          or {}).get("path")}
    if node.job is None:
        reasons.append("the attempt kept no verified Job, so the conditions "
                       "it ran under cannot be read back")
        return False, reasons, report
    if not product.get("clock") or not product.get("clock_edge"):
        reasons.append("the product states no clock or no edge")
    if node.setup_clock != product.get("clock") or \
            node.setup_edge != product.get("clock_edge"):
        reasons.append("the Job asked for %s/%s and the product states %s/%s"
                       % (node.setup_clock, node.setup_edge,
                          product.get("clock"), product.get("clock_edge")))
    model = product.get("clock_model")
    if model not in SUPPORTED_CLOCK_MODELS:
        reasons.append("the clock model is %r, which this round does not "
                       "reason about" % model)

    # KEYED BY LABEL, and a row without one keeps its own place: a derived
    # premise the product states with no label still has to agree, and
    # collapsing them all onto `None' would hide the disagreement.
    def key(row, index):
        return row.get("label") or ("unlabelled#%d" % index)

    stated = {key(row, i): row
              for i, row in enumerate(compiled_premises(node))}
    reported = {key(row, i): row
                for i, row in enumerate(node.premises or [])}
    for label in sorted(set(stated) | set(reported)):
        left, right = stated.get(label), reported.get(label)
        row = {"label": label, "in_product": left is not None,
               "in_result": right is not None, "agrees": None}
        if left is None or right is None:
            row["agrees"] = False
            reasons.append("premise %s is in %s only" %
                           (label, "the product" if right is None
                            else "the Result"))
        else:
            row["agrees"] = all(left.get(field) == right.get(field)
                                for field in ("text", "clock", "clock_edge",
                                              "kind"))
            if not row["agrees"]:
                reasons.append("premise %s differs between the product and "
                               "the Result: %r against %r"
                               % (label, left.get("text"), right.get("text")))
        report["premises"].append(row)
    return not reasons, reasons, report


def correspondence_context(node, static, require_original=False, audit_out=None):
    """Bind correspondence to the actual compiled target, not its label."""
    reasons = []
    manifest, _ = verified_product(node)
    target = ((manifest or {}).get("targets") or {}).get(node.label)
    if target is None or manifest.get("instance") != node.instance or target.get("source_entry") != node.entry or target.get("sentence") != node.sentence:
        reasons.append("actual compiled target differs from the Result/source entry")
        return reasons
    requested = (node.job or {}).get("target") or {}
    if requested.get("sentence") != node.sentence or requested.get("source_entry") != node.entry or requested.get("instance") != node.instance:
        reasons.append("actual Job target differs from the Result/source entry")
    record = static.route(node.entry, node.instance) or {}
    relation = record.get("correspondence")
    if static.graph.get("correspondence_workflow") or relation:
        if not relation or relation.get("status") != "checked":
            reasons.append("source correspondence was not independently checked")
        elif (relation.get("source_entry") != node.entry or
              relation.get("instance") != node.instance or
              relation.get("target_sentence") != node.sentence or
              relation.get("target_clock") != node.setup_clock or
              relation.get("target_edge") != node.setup_edge):
            reasons.append("checked correspondence does not cover actual target/sampling")
    elif require_original:
        import consflow_product as reader
        import local_contracts
        head, entries = reader.parse_product(manifest["path"])
        source = head.get("boundary_spec")
        if not source or not os.path.isfile(source):
            reasons.append("original source sentence is unavailable")
        else:
            row = next((e for e in entries if e["label"] == node.label and e["keyword"] == "assert"), None)
            design = [v.get("snapshot_path") or v.get("path") for v in node.result.get("verified_inputs") or [] if v.get("role") == "design"]
            import source_sigma
            sigma, audit = source_sigma.from_job(node.job, require_identity=True)
            if audit_out is not None:
                audit_out.update(audit)
            if sigma is None:
                ok, why = False, audit.get("reason", "original source sigma could not be read")
            else:
                hierarchical_audit = {}
                ok, why = local_contracts.legacy_root_target(source, head["boundary"], node.instance, row, design, sigma,
                                                            job=node.job, audit_out=hierarchical_audit)
                if audit_out is not None and hierarchical_audit:
                    audit_out["hierarchical_correspondence"] = hierarchical_audit
            if not ok:
                reasons.append(why)
    return reasons


class QualificationStopped(Exception):
    """A checked deadline, caught at qualification boundaries, never a proof."""


def _qualification_check():
    import source_sigma
    stage = source_sigma._ACTIVE_STAGE.get()
    if stage is not None:
        try:
            stage.check()
        except ValueError as exc:
            stage.reason = str(exc)
            raise QualificationStopped(str(exc)) from exc


def evaluate(node, static, index, seen=None):
    try:
        return _evaluate(node, static, index, seen)
    except QualificationStopped as exc:
        return Judgement(False, reasons=[str(exc), "qualification incomplete"])


def _evaluate(node, static, index, seen=None):
    """D2's five conditions, each named when it fails."""
    _qualification_check()
    reasons, support, dispositions = [], [], []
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

    reasons += correspondence_context(node, static)

    # 2. a valid proof
    if node.outcome != "completed" or node.verdict != "proved":
        reasons.append("the attempt is %s/%s, which is not a proof"
                       % (node.outcome, node.verdict))
    elif node.method not in UNBOUNDED_TOKENS:
        reasons.append("the method token is %r, which is not in the audited "
                       "unbounded set" % node.method)

    # 3. every actually-compiled premise applies, and 5's tier
    tiers = []
    for ordinal, premise in enumerate(node.premises):
        _qualification_check()
        tier, refs = premise_tier(node, premise, static, index)
        tiers.append(tier)
        support += refs
        dispositions.extend({"proof_id": ref, "premise_ordinal": ordinal,
                             "premise": premise.get("label"),
                             "scope": premise.get("scope"),
                             "source_entry": premise.get("source_entry"),
                             "route": premise.get("route"),
                             "arrival": premise.get("arrival"),
                             "from_instance": node.instance,
                             "owner_instance": (index.by_proof_id[ref].instance
                                                if ref in index.by_proof_id else None),
                             "status": "not-evaluated"} for ref in refs)
    tier = _worst_tier(tiers) if tiers else "unconditional"
    if tier not in USABLE_TIERS:
        reasons.append("a premise leaves this proof at tier %r" % tier)

    # 4. context, in two parts. First: is this attempt internally
    # consistent with the product it compiled, read back from its own kept
    # Job (review R1). Second: do the conditions it ran under HOLD at the
    # source (review lift-v2 R1) -- the source's own premises, the reset
    # contract and initial state, and every symeval relation on the route.
    _qualification_check()
    ok, why, _ = source_context(node)
    if not ok:
        reasons += ["the source context is not established: %s" % one
                    for one in why]
    _qualification_check()
    environment = environment_context(node, static, index.symeval)
    if not environment["confirmed"]:
        reasons += ["the source environment does not establish this proof's "
                    "conditions: %s" % one for one in environment["reasons"]]

    _qualification_check()
    # A counterexample/unknown is never a D2 proof. Its local audits and
    # direct support origins above still matter; consuming the tree does not.
    if node.outcome != "completed" or node.verdict != "proved":
        for disposition in dispositions:
            disposition["reason"] = "current-attempt-not-proof"
        return Judgement(False, tier, reasons, support, dispositions)

    # 5. the chain resolves. Proved parents still audit the selected owner.
    for ref, disposition in zip(support, dispositions):
        _qualification_check()
        target = index.by_proof_id.get(ref)
        if target is None:
            disposition.update(status="refused", reason="unresolved")
            reasons.append("support %s does not resolve" % ref)
            continue
        if target.proof_id in seen:
            disposition.update(status="refused", reason="cycle")
            reasons.append("support cycle through %s" % ref)
            continue
        inner = _evaluate(target, static, index, seen)
        disposition.update(status="eligible" if inner.ok else "refused",
                           reason=None if inner.ok else "owner-not-usable")
        if not inner.ok:
            reasons.append("support %s is not itself usable: %s"
                           % (ref, "; ".join(inner.reasons[:1])))
    _qualification_check()
    return Judgement(not reasons, tier, reasons, support, dispositions)


class Index(object):
    """The dynamic proof index, per arm."""

    def __init__(self, nodes, symeval=None):
        self.nodes = list(nodes)
        # The run's own symeval records, so D2.4 can read the conditions a
        # relation on the route stands on (review lift-v2 R1).
        self.symeval = list(symeval or ())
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


def source_status(entry, arm_id, nodes, static, index, progress=None):
    """D1's source status for one entry in one arm, computed from evidence."""
    landings, usable = [], []
    ordered = sorted((n for n in nodes
                      if n.entry == entry and n.arm_id == arm_id),
                     key=lambda n: n.attempt_id)
    for ordinal, node in enumerate(ordered):
        _qualification_check()
        judgement = evaluate(node, static, index)
        _qualification_check()
        difference = history_difference(node, judgement.tier, static, index)
        if difference["kind"] == "metadata-inconsistent" and judgement.ok:
            # The same evidence read two ways. Report it; do not promote.
            judgement = Judgement(False, judgement.tier, [
                "this arm computes tier %r where the recorded history says "
                "%r, and no new proof explains the difference"
                % (difference["now"], difference["history_tier"])],
                judgement.support, judgement.support_qualification)
        refutation = root_context(node, static, index.symeval) if node.verdict == "refuted" and node.instance == static.design_under_study() else None
        landings.append({
            "instance": node.instance, "attempt": node.attempt_id,
            "job_id": node.job_id, "outcome": node.outcome,
            "verdict": node.verdict, "method": node.method,
            "result_ref": node.path, "d2": judgement.as_json(),
            "history": difference, "root_context": refutation,
        })
        if progress is not None:
            progress["landings"][ordinal].update(landings[-1])
        _qualification_check()
        if judgement.ok:
            usable.append((node, judgement))

    design = static.design_under_study()
    source_refuted = [n for n in nodes
                      if n.entry == entry and n.arm_id == arm_id
                      and n.verdict == "refuted" and n.instance == design
                      and root_context(n, static, index.symeval)["confirmed"]]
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


ARM_DEFAULTS = {"input_ready": None, "input_ready_monotonic": None,
                "epochs": [], "policy": {}, "totals": {}, "stages": {},
                "guarantees": [], "replay": None}
ATTEMPT_DEFAULTS = {"work_id": None, "elapsed_s": None, "wall_s": None,
                    "epoch": None, "method": None, "engine": None,
                    "input_hashes": [], "premises": []}


def _with_defaults(row, defaults):
    """Every field the contract names, present, whoever wrote the row.

    A fold and a run write the same rows from different sides. The absent
    half is null or empty, and it is never left out: a consumer that has to
    ask `is this key here' is reading an unchecked document (review R3).
    """
    out = dict(defaults)
    out.update(row)
    if defaults is ARM_DEFAULTS:
        # An arm always carries all six feedback rows, each either the
        # moment it happened or the reason it did not.
        present = out.get("events") or {}
        out["events"] = {name: present.get(name) for name in EVENTS}
    return out


def qualification_budget(value=None):
    import source_sigma
    return value if isinstance(value, source_sigma.QualificationBudget) else source_sigma.QualificationBudget(value)


def _budget_refusal(judgement, reason):
    return Judgement(False, judgement.tier, list(judgement.reasons) + [reason], judgement.support, judgement.support_qualification)


def build(run, arms, static, nodes, history=None, events=None,
          symeval=None, qualification=None):
    """A fold is one continuous qualification stage; no solver is inside it."""
    budget = qualification_budget(qualification)
    # Complete raw membership is prepared once, without qualification calls.
    nodes = list(nodes)
    with budget.stage("fold.build") as stage:
        ledger = _build(run, arms, static, nodes, history, events, symeval)
        try:
            index = Index(nodes, symeval)
            grouped = {}
            for node in nodes:
                grouped.setdefault((node.entry, node.arm_id), []).append(node)
            for prop in ledger["properties"]:
                for arm in prop["arms"]:
                    _qualification_check()
                    key = (prop["entry"], arm["arm_id"])
                    source = source_status(*key, grouped.get(key, []), static,
                                           index, progress=arm["source"])
                    _qualification_check()
                    arm["source"].update(source)
            for node, row in zip(nodes, ledger["proof_nodes"]):
                _qualification_check()
                row["d2"] = evaluate(node, static, index).as_json()
                _qualification_check()
        except QualificationStopped:
            # The existing skeleton is the fallback: no second evaluation.
            pass
    if stage.reason:
        # Preserve raw Result rows; unfinished qualification cannot promote.
        for node in ledger["proof_nodes"]:
            node["d2"]["eligible"] = False
            node["d2"]["reasons"].append(stage.reason)
        for prop in ledger["properties"]:
            for arm in prop["arms"]:
                source = arm["source"]
                source.update(status="unknown" if source["landings"] else "not-generated",
                    reason=stage.reason, tier=None,
                    used_landing=None, representative_landing=None, extra_contracts=[])
                for landing in source["landings"]:
                    landing["d2"]["eligible"] = False
                    landing["d2"]["reasons"].append(stage.reason)
                    if landing.get("root_context"):
                        landing["root_context"]["confirmed"] = False
                        landing["root_context"]["reasons"].append(stage.reason)
    return ledger


def qualified_root_context(node, static, records, budget):
    with budget.stage("replay.root_context") as stage:
        report = root_context(node, static, records)
    if stage.reason:
        report["confirmed"] = False
        report["reasons"].append(stage.reason)
    return report


def _incomplete_judgement():
    return Judgement(False, reasons=["qualification incomplete"]).as_json()


def _raw_source(nodes):
    return {"status": "unknown" if nodes else "not-generated",
            "reason": "qualification incomplete", "tier": None,
            "used_landing": None, "representative_landing": None,
            "extra_contracts": [], "landings": [{
                "instance": n.instance, "attempt": n.attempt_id,
                "job_id": n.job_id, "outcome": n.outcome,
                "verdict": n.verdict, "method": n.method,
                "result_ref": n.path, "d2": _incomplete_judgement(),
                "history": {"kind": "not-evaluated"}, "root_context": None}
                for n in sorted(nodes, key=lambda n: n.attempt_id)]}


def _build(run, arms, static, nodes, history=None, events=None,
           symeval=None):
    """One consflow-lift/1 document."""
    grouped = {}
    for node in nodes:
        grouped.setdefault((node.entry, node.arm_id), []).append(node)
    events = events or {}
    entries = sorted({n.entry for n in nodes if n.entry})
    properties = []
    for entry in entries:
        rows = []
        for arm in arms:
            # THIS PROPERTY'S OWN ARRIVALS, beside its source conclusion. A
            # feedback curve is drawn per property, and the arm-level firsts
            # cannot be taken apart again (review R3).
            per = (events.get(entry) or {}).get(arm["arm_id"]) or {}
            rows.append({"arm_id": arm["arm_id"],
                         "source": _raw_source(grouped.get((entry, arm["arm_id"]), [])),
                         "events": {name: per.get(name) for name in EVENTS}})
        properties.append({"entry": entry, "origin": {"kind": "authored"},
                           "arms": rows})
    return {
        "schema": LIFT_SCHEMA,
        "run": dict({"manifest": None, "design_under_study": None,
                     "output_root": None, "versions": {}}, **run),
        "arms": [_with_defaults(arm, ARM_DEFAULTS) for arm in arms],
        "attempts": [_with_defaults({
            "attempt_id": n.attempt_id, "arm_id": n.arm_id, "job_id": n.job_id,
            "result_ref": n.path, "outcome": n.outcome, "verdict": n.verdict,
            "method": n.method, "engine": n.engine,
            "input_hashes": sorted(n.inputs),
            "premises": [{"label": p.get("label"), "kind": p.get("kind"),
                          "scope": p.get("scope")} for p in n.premises],
        }, ATTEMPT_DEFAULTS) for n in nodes],
        "proof_nodes": [{
            "proof_id": n.proof_id, "arm_id": n.arm_id,
            "attempt_ref": n.attempt_id, "source": n.entry,
            "instance": n.instance,
            "d2": _incomplete_judgement(),
        } for n in nodes],
        "guarantee_records": [],
        # A FOLD IS THE SAME DOCUMENT AS A RUN. It has no work items of its
        # own and no clock, so those are empty; leaving them out would make
        # a folded ledger a different shape a consumer has to branch on
        # (review R3).
        "work_items": [],
        "events": events,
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
    saying so is the answer, and it is a complete one.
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

def static_map(log_dir):
    """One StaticMap from a run's log directory, with every record it has."""
    return StaticMap(load(os.path.join(log_dir, "graph.json")),
                     load(os.path.join(log_dir, "discharge.json")),
                     load(os.path.join(log_dir, "transport.json")))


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

    runner = sub.add_parser("run", help="run one arm of an experiment")
    runner.add_argument("--manifest", required=True)
    runner.add_argument("--arm", required=True)
    runner.add_argument("--work", required=True, help="this arm's work dir")
    runner.add_argument("--ledger", required=True)

    pairs = sub.add_parser("pair", help="reuse-control and reuse-treatment")
    pairs.add_argument("--manifest", required=True)
    pairs.add_argument("--source-entry", required=True,
                       help="the entry whose proof becomes the guarantee")
    pairs.add_argument("--target-entry", required=True,
                       help="the entry that may consume it")
    pairs.add_argument("--target-instance", required=True)
    pairs.add_argument("--work", required=True)
    pairs.add_argument("--out", required=True)

    replay = sub.add_parser("replay", help="independent ancestor replay")
    replay.add_argument("--manifest", required=True)
    replay.add_argument("--arm", default="workflow")
    replay.add_argument("--attempts", action="append", default=[],
                        required=True, metavar="ROOT")
    replay.add_argument("--work", required=True)
    replay.add_argument("--out", required=True)
    replay.add_argument("--level-cap", type=int, default=None,
                        help="explicit level cap; off unless given")
    replay.add_argument("--force-root-context",
                        choices=("confirmed", "unconfirmed"), default=None,
                        help="state the root context; the default is to check it. "
                             "Left out, replay reads the run's own records "
                             "and decides (review R1).")

    for qualifying in (folder, replay, runner):
        qualifying.add_argument("--qualification-budget-s", type=float, default=None,
            help="finite total qualification wall budget; omitted: legacy per-read20s with no new total cap. Solver budget is separate")
        qualifying.add_argument("--qualification-read-cap-s", type=float, default=None,
            help="finite per-read cap, bounded by the same stage deadline")
        qualifying.add_argument("--qualification-audit", default=None,
            help="audit sidecar path; default OUT.qualification.json")

    tables = sub.add_parser("tables", help="read-only views of a ledger")
    tables.add_argument("--ledger", required=True)

    args = parser.parse_args()
    if args.command == "run":
        manifest = load(args.manifest)
        manifest["path"] = os.path.abspath(args.manifest)
        arm = next(a for a in manifest["arms"] if a["arm_id"] == args.arm)
        os.makedirs(args.work, exist_ok=True)
        import source_sigma
        budget = source_sigma.QualificationBudget(args.qualification_budget_s, args.qualification_read_cap_s)
        audit_path = args.qualification_audit or args.ledger + ".qualification.json"
        budget.resume(audit_path, required=os.path.exists(args.ledger))
        done = run_arm(manifest, arm, args.ledger, args.work,
                       manifest.get("targets"), qualification=budget)
        print("arm %s: %d work item(s) -> %s"
              % (args.arm, len(done.items), args.ledger))
        return 0
    if args.command == "pair":
        manifest = load(args.manifest)
        manifest["path"] = os.path.abspath(args.manifest)
        record = pair_experiment(manifest, args.source_entry,
                                 args.target_entry, args.target_instance,
                                 args.work)
        contract.atomic_write_json(args.out, record)
        print("guarantee_ready=%s control=%s/%.3fs treatment=%s/%.3fs -> %s"
              % (record["guarantee_ready"],
                 record["control"].get("verdict"),
                 record["control"].get("elapsed_s") or 0.0,
                 record["treatment"].get("verdict"),
                 (record.get("comparison") or {}).get("treatment_total_s")
                 or 0.0, args.out))
        return 0
    if args.command == "replay":
        manifest = load(args.manifest)
        manifest["path"] = os.path.abspath(args.manifest)
        cap = {"levels": args.level_cap} if args.level_cap is not None else {}
        forced = (None if args.force_root_context is None
                  else args.force_root_context == "confirmed")
        import source_sigma
        budget = source_sigma.QualificationBudget(args.qualification_budget_s, args.qualification_read_cap_s)
        record = replay_run(manifest, args.arm,
                            [os.path.abspath(r) for r in args.attempts],
                            args.work, cap, forced, budget)
        contract.atomic_write_json(args.qualification_audit or args.out + ".qualification.json", budget.as_json())
        contract.atomic_write_json(args.out, record)
        print("%d candidate(s), %d refused, %d executed, %d reused -> %s"
              % (record["candidates"], len(record["not_candidates"]),
                 len(record["executed_jobs"]), len(record["reused_jobs"]),
                 args.out))
        return 0
    if args.command == "tables":
        ledger = load(args.ledger)
        broken = contract.validate_lift(ledger)
        if broken:
            raise SystemExit("%s is not a valid %s:\n  %s"
                             % (args.ledger, LIFT_SCHEMA,
                                contract.describe(broken, 8)))
        for name, rows in render_tables(ledger).items():
            print("== %s" % name)
            for row in rows:
                print("   " + row)
            print()
        return 0
    if args.command == "frozen":
        contract.atomic_write_json(args.out, frozen_fold(args.log))
        print(args.out)
        return 0

    static = static_map(args.log)
    nodes = read_proof_nodes(args.arm, args.attempts)
    arms = [{"arm_id": args.arm, "role": args.role,
             "measurement_scope": args.scope, "epochs": [], "totals": {}}]
    import source_sigma
    budget = source_sigma.QualificationBudget(args.qualification_budget_s, args.qualification_read_cap_s)
    ledger = build({"id": args.arm, "log": os.path.abspath(args.log),
                    "design_under_study": static.design_under_study(),
                    "attempt_roots": [os.path.abspath(r) for r in args.attempts]},
                   arms, static, nodes, symeval=symeval_records(args.log), qualification=budget)
    contract.atomic_write_json(args.qualification_audit or args.out + ".qualification.json", budget.as_json())
    broken = contract.validate_lift(ledger)
    if broken:
        raise SystemExit("the folded ledger is not a valid %s:\n  %s"
                         % (LIFT_SCHEMA, contract.describe(broken, 8)))
    contract.atomic_write_json(args.out, ledger)
    print("%d attempt(s), %d propert(ies) -> %s"
          % (len(nodes), len(ledger["properties"]), args.out))
    return 0




# ---------------------------------------------------------------------------
# D5: the serial runner, its arms, its clock and its ledger on disk
# ---------------------------------------------------------------------------

MANIFEST_SCHEMA = "consflow-lift-manifest/1"

# The six feedback events. Each one is a moment somebody could act on, and
# each carries the work, attempt and epoch it happened in. They are NOT
# required to form one monotone chain: only the real causal order is checked
# (SPEC-lift D5).
EVENTS = ("t_first_local", "t_first_proof_lift", "t_first_guarantee",
          "t_first_replay", "t_source", "t_direct")


def now_monotonic():
    import time
    return time.clock_gettime(time.CLOCK_MONOTONIC)


def utcnow():
    import time
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


class Epochs(object):
    """Accumulated active time across restarts, with the gaps named.

    A resumed run must not rewrite the events of the run before it, and it
    must not pretend the machine was working while it was stopped. So each
    stretch of running is an epoch with its own start, and the gap between
    two epochs is recorded as exactly that: an interval nobody measured
    (SPEC-lift D5, review L7).
    """

    def __init__(self, rows=None):
        self.rows = list(rows or [])

    def open(self, note=None):
        self.rows.append({"epoch": len(self.rows), "started_utc": utcnow(),
                          "started_monotonic": now_monotonic(),
                          "active_s": None, "note": note,
                          "gap_before_s": None,
                          "gap_quality": "timing-incomplete" if self.rows
                                         else None})
        return self.rows[-1]

    def close(self):
        if not self.rows:
            return
        row = self.rows[-1]
        if row["active_s"] is None:
            row["active_s"] = round(now_monotonic() - row["started_monotonic"], 6)

    @property
    def current(self):
        return self.rows[-1] if self.rows else None

    def active_total(self):
        """Only what was measured. A gap is never counted as zero."""
        measured = [r["active_s"] for r in self.rows if r["active_s"] is not None]
        return round(sum(measured), 6) if measured else None

    def quality(self):
        if len(self.rows) <= 1:
            return "continuous"
        return "resumed: %d epoch(s), the gaps between them are not measured" \
               % len(self.rows)


class WorkItem(object):
    """One unit of work in one arm, persisted BEFORE it is started.

    An obligation is not a work item and a Job is not a work item: the same
    obligation has an original Job and, later, a Job carrying a guarantee,
    and a resume that treated `this obligation already finished' as `nothing
    left to do' would skip the second one (review L7).
    """

    def __init__(self, work_id, arm_id, job_id, obligation, purposes,
                 job_path, state="pending", attempts=None, note=None):
        self.work_id = work_id
        self.arm_id = arm_id
        self.job_id = job_id
        self.obligation = obligation
        self.purposes = list(purposes)
        self.job_path = job_path
        self.state = state
        self.attempts = list(attempts or [])
        self.note = note

    def as_json(self):
        return {"work_id": self.work_id, "arm_id": self.arm_id,
                "job_id": self.job_id, "obligation": self.obligation,
                "purposes": self.purposes, "job_path": self.job_path,
                "state": self.state, "attempts": self.attempts,
                "note": self.note}

    @classmethod
    def from_json(cls, row):
        return cls(row["work_id"], row["arm_id"], row["job_id"],
                   row["obligation"], row["purposes"], row["job_path"],
                   row["state"], row["attempts"], row.get("note"))


def queue_order(obligations, static):
    """Deepest first, then the recorded bits_bound, instance, source entry.

    Every key is read from the run's own records. When one is missing the
    fallback is explicit and it is written down, so a reader can tell an
    ordering decision from an accident.
    """
    def key(row):
        instance = row["instance"]
        node = static.nodes.get(instance)
        depth = node["depth"] if node else 0
        bits = None
        for edge in static.graph.get("edges", []):
            if edge["child"] == instance:
                bits = edge.get("bits_bound")
                break
        fallbacks = []
        if node is None:
            fallbacks.append("depth: no node record, used 0")
        if bits is None:
            fallbacks.append("bits_bound: no edge record, used 0")
        row["order_fallbacks"] = fallbacks
        return (-depth, -(bits or 0), instance, row["entry"])
    return sorted(obligations, key=key)


class Runner(object):
    """One arm, run serially, with its own clock and its own evidence.

    The ledger on disk is the state. A work item is written before it is
    started and updated after its Result lands, so a crash leaves either
    `running' with no Result, or a Result with the item still `running' --
    and `resume' can tell those two apart (SPEC-lift D5).
    """

    def __init__(self, manifest, arm, output_root, ledger_path, qualification=None):
        self.manifest = manifest
        self.arm = arm
        self.root = output_root
        self.ledger_path = ledger_path
        self.qualification = qualification_budget(qualification)
        if self.qualification.audit_path is None:
            self.qualification.resume(ledger_path + ".qualification.json",
                                      required=os.path.exists(ledger_path))
        self.state = load(ledger_path, None)
        if self.state is None:
            self.state = {
                "schema": LIFT_SCHEMA,
                "run": {"id": manifest["run_id"],
                        "manifest": manifest.get("path"),
                        # An arm runner has per-arm logs/attempt directories;
                        # it has no single aggregate fold input directory.
                        "log": None,
                        "attempt_roots": [],
                        "design_under_study": None,
                        "output_root": os.path.abspath(output_root),
                        "versions": manifest.get("versions", {})},
                "arms": [], "work_items": [], "attempts": [],
                "proof_nodes": [], "guarantee_records": [],
                "properties": [], "events": {}, "history": {}, "totals": {},
            }
        self.arm_row = self._arm_row()
        self.epochs = Epochs(self.arm_row.get("epochs"))
        self.items = [WorkItem.from_json(r) for r in self.state["work_items"]
                      if r["arm_id"] == arm["arm_id"]]

    def _arm_row(self):
        for row in self.state["arms"]:
            if row["arm_id"] == self.arm["arm_id"]:
                return row
        row = _with_defaults(
            {"arm_id": self.arm["arm_id"], "role": self.arm["role"],
             "measurement_scope": self.arm.get("measurement_scope",
                                               "ready-products")},
            ARM_DEFAULTS)
        self.state["arms"].append(row)
        return row

    # -- the ledger on disk --------------------------------------------------

    def save(self):
        self.arm_row["epochs"] = self.epochs.rows
        self.arm_row["totals"] = {
            "work_items": len(self.items),
            "attempts": len([a for a in self.state["attempts"]
                             if a["arm_id"] == self.arm["arm_id"]]),
            "active_s": self.epochs.active_total(),
            "timing_quality": self.epochs.quality(),
        }
        others = [r for r in self.state["work_items"]
                  if r["arm_id"] != self.arm["arm_id"]]
        self.state["work_items"] = others + [i.as_json() for i in self.items]
        contract.atomic_write_json(self.ledger_path, self.state)
        self.qualification.persist()

    def event(self, name, **fields):
        """First occurrence only, with its work, attempt and epoch.

        A row already written as `did not happen' is replaced: the moment it
        DID happen is the fact, and a miss recorded earlier in the same run
        was a statement about what had been seen so far.
        """
        recorded = self.arm_row["events"].get(name)
        if recorded and recorded.get("occurred") is not False:
            return
        row = dict(fields)
        row["utc"] = utcnow()
        row["monotonic"] = now_monotonic()
        row["epoch"] = self.epochs.current["epoch"] if self.epochs.current else None
        row["since_input_ready_s"] = (
            None if self.arm_row.get("input_ready_monotonic") is None
            else round(row["monotonic"] - self.arm_row["input_ready_monotonic"], 6))
        self.arm_row["events"][name] = row

    def miss(self, name, reason):
        if not self.arm_row["events"].get(name):
            self.arm_row["events"][name] = {"occurred": False, "reason": reason}

    # -- work ----------------------------------------------------------------

    def find(self, job_id):
        for item in self.items:
            if item.job_id == job_id:
                return item
        return None

    def enqueue(self, job_id, obligation, purpose, job_path):
        """Same arm, same Job is ONE work item, whatever it is wanted for.

        The purpose is what the arm wanted the answer FOR, and it is kept as
        a reference on the item. It is not part of the identity: a second
        purpose on the same Job would otherwise be a way to ask a solver the
        same question twice and bill the arm twice (review R3). A Job
        carrying a different premise set is a different Job by identity, so
        a guarantee-carrying obligation still gets its own item and a resume
        still executes it (review L7).
        """
        existing = self.find(job_id)
        if existing is not None:
            if purpose not in existing.purposes:
                existing.purposes.append(purpose)
                self.save()
            return existing
        item = WorkItem("work:%s:%s" % (self.arm["arm_id"], job_id[:12]),
                        self.arm["arm_id"], job_id, obligation, [purpose],
                        job_path)
        self.items.append(item)
        self.save()
        return item

    def property_event(self, entry, name, **fields):
        """The same event, recorded for ONE source property.

        The arm-level row is the first of its kind anywhere in the arm. This
        is the per-property arrival a feedback curve is drawn from, and it
        is what the ledger was missing (review R3).
        """
        rows = self.state["events"].setdefault(entry, {})
        arm = rows.setdefault(self.arm["arm_id"], {})
        recorded = arm.get(name)
        if recorded and recorded.get("occurred") is not False:
            return
        row = dict(fields)
        row["utc"] = utcnow()
        row["monotonic"] = now_monotonic()
        row["epoch"] = (self.epochs.current["epoch"]
                        if self.epochs.current else None)
        row["since_input_ready_s"] = (
            None if self.arm_row.get("input_ready_monotonic") is None
            else round(row["monotonic"]
                       - self.arm_row["input_ready_monotonic"], 6))
        arm[name] = row

    def property_miss(self, entry, name, reason):
        rows = self.state["events"].setdefault(entry, {})
        arm = rows.setdefault(self.arm["arm_id"], {})
        if not arm.get(name):
            arm[name] = {"occurred": False, "reason": reason}

    def fire(self, name, entry=None, **fields):
        """Both books at once: the arm's first, and this property's own."""
        self.event(name, entry=entry, **fields)
        if entry:
            self.property_event(entry, name, **fields)

    def landed_result(self, item):
        """A Result this item's attempt already wrote, that nobody folded in.

        This is the recovery window the review asked for: the Result is on
        disk and the ledger still says `running'.
        """
        attempts = os.path.join(self.root, "attempts")
        if not os.path.isdir(attempts):
            return None
        for name in sorted(os.listdir(attempts)):
            path = os.path.join(attempts, name, "result.json")
            if not os.path.exists(path) or name in item.attempts:
                continue
            with open(path) as handle:
                result = json.load(handle)
            if (result.get("identity") or {}).get("job_id") == item.job_id:
                return name, path, result
        return None

    def run_item(self, item, adapter=None):
        """Start it, or reconnect the Result it already produced.

        Never both. An item whose Result is already on disk is reconnected
        without asking a solver to answer the same Job twice.
        """
        # A recorded incomplete cleanup cannot silently start another heavy
        # task, including on resume. The raw Result remains on disk.
        for previous in self.state["attempts"]:
            if previous.get("arm_id") != self.arm["arm_id"]:
                continue
            ref = previous.get("result_ref")
            if ref and os.path.isfile(ref):
                with open(ref) as handle:
                    prior = json.load(handle)
                require_finished_cleanup(prior)
        landed = self.landed_result(item)
        if landed is not None:
            attempt_id, path, result = landed
            item.attempts.append(attempt_id)
            item.state = "reconnected"
            item.note = "the Result was on disk before this run looked"
            self.record_attempt(item, attempt_id, path, result)
            self.save()
            return result
        if item.state in ("done", "reconnected"):
            return None
        if item.state == "running":
            # Something started this and did not finish. Whether it is still
            # alive is not knowable from here, so it is not restarted.
            item.state = "interrupted"
            item.note = ("a previous execution of this work item did not "
                         "record a Result; its state and ownership are "
                         "unknown, so it was not started again")
            self.save()
            return None

        item.state = "running"
        self.save()
        started = now_monotonic()
        done = subprocess.run(
            [sys.executable, adapter or ADAPTER, "run",
             "--job", item.job_path, "--out", self.root],
            capture_output=True, text=True, cwd=REPO)
        wall = round(now_monotonic() - started, 6)
        if done.returncode != 0 or not done.stdout.strip():
            item.state = "failed"
            item.note = "the adapter exited %d: %s" % (done.returncode,
                                                       done.stderr[-200:])
            self.save()
            return None
        path = done.stdout.strip().split("\t")[-1]
        with open(path) as handle:
            result = json.load(handle)
        attempt_id = result["identity"]["attempt_id"]
        item.attempts.append(attempt_id)
        item.state = "done"
        # THE WALL CLOCK THIS ARM SPENT ON IT, beside what the solver
        # reported. The two are different numbers and neither substitutes
        # for the other (review lift-v2 R5).
        self.record_attempt(item, attempt_id, path, result, wall)
        self.save()
        return result

    def record_attempt(self, item, attempt_id, path, result, wall_s=None):
        self.state["attempts"] = [a for a in self.state["attempts"]
                                  if a["attempt_id"] != attempt_id]
        self.state["attempts"].append(_with_defaults({
            "attempt_id": attempt_id, "arm_id": self.arm["arm_id"],
            "work_id": item.work_id, "job_id": item.job_id,
            "result_ref": path, "outcome": result["outcome"],
            "verdict": result["verdict"],
            "method": (result.get("evidence") or {}).get("method_token"),
            "engine": ((result.get("config") or {}).get("requested")
                       or {}).get("name"),
            "elapsed_s": result["timing"]["elapsed_s"],
            "wall_s": wall_s,
            "epoch": self.epochs.current["epoch"] if self.epochs.current else None,
        }, ATTEMPT_DEFAULTS))
        # The first local answer of any kind is a feedback event.
        if result["outcome"] == "completed":
            self.event("t_first_local", work=item.work_id,
                       attempt=attempt_id, verdict=result["verdict"],
                       instance=(result["target"] or {}).get("instance"))


def prepare_inputs(manifest, arm, work_dir):
    """Get this arm to `input ready', and say honestly what that cost.

    An arm whose scope is `full' runs transport itself and measures it. An
    arm handed existing products measures nothing of the preparation, says
    `ready-products', and leaves the transport cost null with its reason --
    it does not call itself an end-to-end result (SPEC-lift D5, report 0.7).
    """
    scope = arm.get("measurement_scope", "ready-products")
    started = now_monotonic()
    record = {"measurement_scope": scope, "transport_s": None,
              "transport_reason": None, "out": None, "log": None}
    if scope == "full":
        out = os.path.join(work_dir, "out")
        log = os.path.join(work_dir, "log")
        command = [VEVAL, "transport"] + manifest["inputs"]["sources"] + \
                  ["--top", manifest["inputs"]["top"], "--out", out,
                   "--log", log]
        if manifest["inputs"].get("prove"):
            raise ValueError("embedded EBMC pre-proof was removed; use the external engine adapter")
        inputs = manifest["inputs"]
        if inputs.get("config"):
            command += ["--config", inputs["config"]]
        frontend = manifest.get("frontend") or {}
        for path in frontend.get("include_order", []):
            command += ["-I", path]
        for name, value in sorted(frontend.get("defines", {}).items()):
            command += ["-D", "%s=%s" % (name, value) if value else name]
        if frontend.get("systemverilog") is False:
            command.append("--verilog")
        done = subprocess.run(command, capture_output=True, text=True, cwd=REPO)
        if done.returncode != 0:
            raise SystemExit("transport exited %d:\n%s"
                             % (done.returncode, done.stderr[-2000:]))
        record.update(out=out, log=log,
                      transport_s=round(now_monotonic() - started, 6))
    else:
        record.update(out=manifest["inputs"]["products"],
                      log=manifest["inputs"]["log"],
                      transport_reason="the arm was handed existing products; "
                                       "no transport ran here and its cost is "
                                       "not recoverable from them (report 0.7)")
    record["ready_monotonic"] = now_monotonic()
    record["ready_utc"] = utcnow()
    return record


# Which arms need the design under study's own Jobs written. An independent
# root check and an ancestor replay are ABOUT that instance; a workflow arm
# keeps the historic rule, where a property that also lands below is left to
# the deeper landing (review R2).
ROOT_JOB_POLICY = {"workflow": "drop-when-below", "direct": "keep",
                   "reuse-control": "drop-when-below",
                   "reuse-treatment": "drop-when-below"}


def generate_jobs(manifest, products, log, jobs_dir, whole_design,
                  policy="drop-when-below"):
    """The Jobs for one arm. The root instance is READ, never hardcoded."""
    command = [sys.executable, GENERATOR, "--out", products, "--log", log,
               "--jobs", jobs_dir]
    for design in manifest["inputs"]["design"]:
        command += ["--design", design]
    engine = manifest.get("engine") or {}
    command += ["--engine", engine.get("name", "sby")]
    if engine.get("method"):
        command += ["--method", engine["method"]]
    if engine.get("solver") is not None:
        command += ["--solver", engine["solver"]]
    if engine.get("timeout_s") is not None:
        command += ["--timeout", str(engine["timeout_s"])]
    if engine.get("memory_gb") is not None:
        command += ["--memory", str(engine["memory_gb"])]
    frontend = manifest.get("frontend") or {}
    for path in frontend.get("include_order", []):
        command += ["--include", path]
    for name, value in sorted(frontend.get("defines", {}).items()):
        command += ["--define", "%s=%s" % (name, value) if value else name]
    if frontend.get("systemverilog") is False:
        command.append("--verilog")
    for path in manifest["inputs"].get("include_files", []):
        command += ["--include-file", path]
    if engine.get("ladder"):
        command += ["--ladder", json.dumps(engine["ladder"])]
    if whole_design:
        command += ["--whole-design", whole_design,
                    "--whole-design-policy", policy]
    done = subprocess.run(command, capture_output=True, text=True, cwd=REPO)
    if done.returncode != 0:
        raise SystemExit("the generator exited %d:\n%s"
                         % (done.returncode, done.stderr[-2000:]))
    index = json.load(open(os.path.join(jobs_dir, "index.json")))
    index["whole_design_policy"] = policy
    return index


def run_arm(manifest, arm, ledger_path, work_dir, targets=None, qualification=None):
    """One arm, start to finish, serially."""
    output_root = os.path.join(work_dir, "root")
    runner = Runner(manifest, arm, output_root, ledger_path, qualification)
    runner.epochs.open("run_arm")
    ready = prepare_inputs(manifest, arm, work_dir)
    runner.arm_row["input_ready"] = {k: ready[k] for k in
                                     ("measurement_scope", "transport_s",
                                      "transport_reason", "ready_utc")}
    runner.arm_row["input_ready_monotonic"] = ready["ready_monotonic"]

    static = static_map(ready["log"])
    design = static.design_under_study()
    runner.state["run"]["design_under_study"] = design
    policy = ROOT_JOB_POLICY.get(arm["role"], "drop-when-below")
    index = generate_jobs(manifest, ready["out"], ready["log"],
                          os.path.join(work_dir, "jobs"), design, policy)

    rows = [row for row in index["jobs"]
            if targets is None or row["source_entry"] in targets]
    if arm["role"] == "direct":
        # THE DIRECT CONTROL IS THE ROOT CHECK. It answers each requested
        # source property AT the design under study, with no local proof
        # folded in. A queue of deeper obligations under a separate
        # directory is the workflow path with a different name (review R2).
        rows = [row for row in rows if row["instance"] == design]
    obligations = [{"entry": row["source_entry"], "instance": row["instance"],
                    "label": row["label"], "job_id": row["job_id"],
                    "file": os.path.join(work_dir, "jobs", row["file"])}
                   for row in rows]
    ordered = queue_order(obligations, static)
    runner.arm_row["policy"] = {
        "order": "deepest-first, then bits_bound, instance, source_entry",
        "root_jobs": policy,
        "selection": ("the design under study only" if arm["role"] == "direct"
                      else "every obligation this arm was given"),
        "queue": [{"entry": o["entry"], "instance": o["instance"],
                   "fallbacks": o.get("order_fallbacks") or []}
                  for o in ordered],
        # What the generator left out, split by WHY. A landing the policy
        # skipped is a different fact from a landing that was never
        # complete, and a reader can branch on `kind' (review R2).
        "skipped": [{"entry": s["source_entry"], "instance": s["instance"],
                     "kind": s.get("kind"), "reason": s["reason"]}
                    for s in index.get("skipped") or []
                    if targets is None or s["source_entry"] in targets],
    }

    settled = set()
    for row in ordered:
        if row["entry"] in settled:
            # The source is decided; work that only served it stops. Work
            # another target still depends on, and every independent arm,
            # are untouched.
            item = runner.enqueue(row["job_id"], row, "obligation", row["file"])
            item.state = "skipped"
            item.note = "the source was already settled in this arm"
            runner.save()
            continue
        item = runner.enqueue(row["job_id"], row, "obligation", row["file"])
        result = runner.run_item(item)
        if result is not None and result["outcome"] == "completed":
            runner.property_event(row["entry"], "t_first_local",
                                  work=item.work_id,
                                  attempt=result["identity"]["attempt_id"],
                                  verdict=result["verdict"],
                                  instance=row["instance"])
            if arm["role"] == "direct" and row["instance"] == design:
                # THE DIRECT CONTROL'S OWN ARRIVAL, per property. The arm
                # finishing is one moment; each source requirement being
                # answered independently is what a feedback comparison
                # needs (review lift-v2 R3).
                runner.property_event(
                    row["entry"], "t_direct", work=item.work_id,
                    attempt=result["identity"]["attempt_id"],
                    verdict=result["verdict"], instance=row["instance"],
                    note="the independent check of this requirement at the "
                         "design under study finished")
        nodes = read_proof_nodes(arm["arm_id"], [output_root])
        ledger = build(runner.state["run"], [runner.arm_row], static, nodes,
                       events=runner.state["events"], qualification=runner.qualification)
        runner.state["properties"] = ledger["properties"]
        runner.state["proof_nodes"] = ledger["proof_nodes"]
        for prop in ledger["properties"]:
            source = prop["arms"][0]["source"]
            if source["status"] == "verified":
                runner.fire("t_first_proof_lift", entry=prop["entry"],
                            attempt=(source["used_landing"] or {}).get("attempt"))
                runner.fire("t_source", entry=prop["entry"], status="verified")
                settled.add(prop["entry"])
            elif source["status"] == "refuted":
                runner.fire("t_source", entry=prop["entry"], status="refuted")
                settled.add(prop["entry"])
        runner.save()

    stages = manifest.get("stages") or {}
    wants = {"guarantees": stages.get("guarantees", arm["role"] == "workflow"),
             "replay": stages.get("replay", arm["role"] == "workflow")}
    runner.arm_row["stages"] = dict(wants)
    if wants["guarantees"]:
        run_guarantee_stage(runner, manifest, ready, static, index, work_dir,
                            output_root)
    else:
        runner.miss("t_first_guarantee",
                    "the guarantee stage is off for this arm")
    if wants["replay"]:
        run_replay_stage(runner, manifest, ready, static, work_dir,
                         output_root)
    else:
        runner.miss("t_first_replay", "the replay stage is off for this arm")

    if arm["role"] == "direct":
        runner.event("t_direct", note="the independent check of the design "
                                      "under study finished")
    else:
        runner.miss("t_direct", "this arm is not the direct control")

    # THE LAST REBUILD, after every stage. The per-property rows carry the
    # arrivals from all three stages, and a replay conclusion is merged with
    # what the landings said, inside the document (review R3).
    nodes = read_proof_nodes(arm["arm_id"], [output_root])
    final = build(runner.state["run"], [runner.arm_row], static, nodes,
                  events=runner.state["events"],
                  symeval=symeval_records(ready["log"]), qualification=runner.qualification)
    runner.state["properties"] = apply_replay(
        final["properties"], arm["arm_id"],
        ((runner.arm_row.get("replay") or {}).get("chains") or []))
    runner.state["proof_nodes"] = final["proof_nodes"]
    # MERGE, NEVER REPLACE. The fold's row carries what the attempt proved
    # and what it stood on; the runner's row carries the work item, the
    # epoch and the clock. Overwriting one with the other loses the half it
    # did not have, and it did (review lift-v2 R3).
    kept = {row["attempt_id"]: row for row in runner.state["attempts"]
            if row["arm_id"] == arm["arm_id"]}
    merged = []
    for row in final["attempts"]:
        if row["arm_id"] != arm["arm_id"]:
            continue
        before = kept.pop(row["attempt_id"], None)
        if before is None:
            row["work_id_missing_reason"] = (
                "this Result was read off disk and no work item in this "
                "ledger claims its attempt; the run fields are not "
                "recoverable")
            merged.append(row)
            continue
        for field in ("work_id", "epoch", "elapsed_s", "wall_s"):
            if before.get(field) is not None:
                row[field] = before[field]
        merged.append(row)
    runner.state["attempts"] = [
        row for row in runner.state["attempts"]
        if row["arm_id"] != arm["arm_id"]] + merged + list(kept.values())
    for prop in runner.state.get("properties") or []:
        misses = [("t_first_guarantee",
                   "no guarantee was prepared for this property in this arm"),
                  ("t_first_replay",
                   "no ancestor replay ran for this property in this arm")]
        misses.append(("t_direct",
                       "this arm is not the direct control"
                       if arm["role"] != "direct" else
                       "this arm is the direct control, and this "
                       "requirement had no root check that completed"))
        for name, why in misses:
            runner.property_miss(prop["entry"], name, why)
    runner.epochs.close()
    runner.save()
    return runner


def apply_replay(properties, arm_id, chains):
    """One source conclusion out of both kinds of evidence (review L5, R3).

    The landings say what the local proofs establish. A replay chain says
    what an independent ancestor check establishes. Both are kept, and when
    they disagree the row is `conflict' -- the later write does not win.
    """
    by_entry = {}
    for chain in chains:
        by_entry.setdefault(chain["entry"], []).append(chain)
    for prop in properties:
        for row in prop["arms"]:
            if row["arm_id"] != arm_id:
                continue
            source = row["source"]
            source["from_landings"] = source["status"]
            claims = by_entry.get(prop["entry"]) or []
            source["replay_claims"] = [
                {"stopped_at": c["stopped_at"], "reason": c["stop_reason"],
                 "status": c["source_effect"]["source_status"],
                 "diagnosis": c["source_effect"].get("diagnosis"),
                 "basis": c["source_effect"]["basis"]} for c in claims]
            if not claims:
                continue
            merged = merge_source_states(
                [(prop["entry"], {"source_status": source["status"]})] +
                [(prop["entry"], c["source_effect"]) for c in claims])
            row_state = merged[prop["entry"]]
            source["status"] = row_state["status"]
            source["merge"] = row_state["why"]
    return properties


def run_guarantee_stage(runner, manifest, ready, static, index, work_dir,
                        output_root):
    """Every usable local proof, offered to the obligation above it.

    This is U3 inside the arm the proof was obtained in. A guarantee that
    is ready produces a variant product and a NEW Job; the arm runs it as
    another work item, and both the arm-level and the per-property arrival
    are recorded (review R3).
    """
    import consflow_variant
    arm_id = runner.arm["arm_id"]
    nodes = read_proof_nodes(arm_id, [output_root])
    records = symeval_records(ready["log"])
    by_instance = {}
    for row in index["jobs"]:
        by_instance.setdefault(row["instance"], []).append(row)
    prepared = 0
    for node in nodes:
        with runner.qualification.stage("run.guarantee.evaluate") as stage:
            judgement = evaluate(node, static, Index(nodes, records))
        if stage.reason:
            judgement = _budget_refusal(judgement, stage.reason)
        if not judgement.ok:
            continue
        parent = (static.nodes.get(node.instance) or {}).get("parent")
        if not parent:
            continue
        for row in by_instance.get(parent, []):
            if row["source_entry"] == node.entry:
                continue          # the same requirement, not another one
            target_job = os.path.join(work_dir, "jobs", row["file"])
            with open(target_job) as handle:
                product = next(e["path"] for e in json.load(handle)["inputs"]
                               if e["role"] == "product")
            started = now_monotonic()
            # B2 FIRST, THEN C. The whole-port binding is the cheap and
            # complete case; when the sentence crosses a binding the design
            # computes, B2 refuses it and the run asks whether a symeval
            # record licenses that pair (review lift-v2 R4.3). Both attempts
            # and their reasons are kept.
            with runner.qualification.stage("run.guarantee.mapping") as stage:
                record, why = build_guarantee(node, judgement, parent, static,
                                              manifest["inputs"]["design"], arm_id,
                                              product, target_job)
                tried = [{"path": "binding-b2", "built": record is not None,
                          "reasons": why}]
                if record is None and records:
                    record, why_c = build_guarantee(
                        node, judgement, parent, static,
                        manifest["inputs"]["design"], arm_id, product, target_job,
                        records, "symeval-c")
                    tried.append({"path": "symeval-c",
                                  "built": record is not None,
                                  "reasons": why_c})
                    if record is not None:
                        why = why_c
            if stage.reason:
                record = None
                why = list(why) + [stage.reason]
            # THE COSTS OUTSIDE THE ATTEMPT, measured. Reading the design's
            # port map, checking the use conditions, writing the variant and
            # generating the guarded Job are work this path pays for, and a
            # comparison that counts only solver time is not a comparison of
            # the two paths (review R5).
            mapping_s = round(now_monotonic() - started, 6)
            # THE Q STAGE'S OWN WALL CLOCK, from this arm's books. When the
            # Q Result was read off disk and this arm never ran it, there is
            # no wall figure to have; the total says so, and a solver
            # number never fills the gap (review lift-v2 R5).
            source_wall = None
            for attempt_row in runner.state["attempts"]:
                if attempt_row["attempt_id"] == node.attempt_id:
                    source_wall = attempt_row.get("wall_s")
            entry = {"source": node.entry, "target": row["source_entry"],
                     "instance": parent, "ready": record is not None,
                     "reasons": why, "used_by": None,
                     "record": record and record["id"],
                     "paths_tried": tried,
                     "path": record and record["mapping"]["kind"],
                     "cost": {"mapping_and_context_s": mapping_s,
                              "prepare_s": None, "attempt_s": None,
                              "source_proof_s":
                                  node.result["timing"]["elapsed_s"],
                              "source_proof_wall_s": source_wall}}
            runner.state["guarantee_records"].append(
                {"record": record, "why": why, "target": row["source_entry"]})
            if record is None:
                runner.property_miss(row["source_entry"], "t_first_guarantee",
                                     "no guarantee was ready: %s"
                                     % (why[:1] or ["unstated"])[0])
                continue
            prepare_started = now_monotonic()
            label = "g_%s" % node.label
            variants = os.path.join(work_dir, "variants",
                                    contract.short_id(record["id"][5:]))
            if os.path.isdir(variants):
                shutil.rmtree(variants)
            shutil.copytree(ready["out"], variants)
            written = consflow_variant.write(
                product, record, label,
                os.path.join(variants, os.path.basename(product)))
            entry["variant"] = written
            runner.fire("t_first_guarantee", entry=row["source_entry"],
                        guarantee=record["id"], source=node.entry,
                        instance=parent)
            guarded = generate_jobs(manifest, variants, ready["log"],
                                    os.path.join(variants, "jobs"),
                                    static.design_under_study(),
                                    ROOT_JOB_POLICY.get(runner.arm["role"],
                                                        "drop-when-below"))
            new_row = next(r for r in guarded["jobs"]
                           if r["source_entry"] == row["source_entry"])
            obligation = {"entry": new_row["source_entry"],
                          "instance": new_row["instance"],
                          "label": new_row["label"],
                          "job_id": new_row["job_id"],
                          "guarantee": record["id"]}
            entry["cost"]["prepare_s"] = round(now_monotonic()
                                               - prepare_started, 6)
            item = runner.enqueue(new_row["job_id"], obligation,
                                  "with-guarantee",
                                  os.path.join(variants, "jobs",
                                               new_row["file"]))
            attempt_started = now_monotonic()
            result = runner.run_item(item)
            entry["cost"]["attempt_wall_s"] = round(now_monotonic()
                                                    - attempt_started, 6)
            if result is not None:
                entry["used_by"] = used_by(result)
                entry["outcome"] = result["outcome"]
                entry["verdict"] = result["verdict"]
                entry["elapsed_s"] = result["timing"]["elapsed_s"]
                entry["cost"]["attempt_s"] = result["timing"]["elapsed_s"]
            # ONE UNIT ALL THE WAY THROUGH: wall clock. A stage whose wall
            # figure is not available leaves the total undefined and names
            # the gap; it does not get filled with the solver's number.
            stages = [source_wall, mapping_s, entry["cost"]["prepare_s"],
                      entry["cost"]["attempt_wall_s"]]
            if all(value is not None for value in stages):
                entry["cost"]["path_total_wall_s"] = round(sum(stages), 6)
                entry["cost"]["path_total_basis"] = (
                    "wall clock of every stage: the Q proof, the mapping and "
                    "context check, the variant and Job preparation, and the "
                    "guarded attempt")
            else:
                entry["cost"]["path_total_wall_s"] = None
                entry["cost"]["path_total_basis"] = (
                    "undefined: the Q proof has no wall figure in this arm "
                    "(its Result was read off disk), so the stages cannot be "
                    "added in one unit")
            entry["cost"]["recorded_stages_sum_s"] = round(
                sum(value for value in stages if value is not None), 6)
            runner.arm_row.setdefault("guarantees", []).append(entry)
            prepared += 1
            runner.save()
    if not prepared:
        runner.miss("t_first_guarantee",
                    "no usable local proof had an obligation above it to "
                    "offer itself to")
    runner.save()


def run_replay_stage(runner, manifest, ready, static, work_dir, output_root):
    """Every audited refutation in this arm, replayed up its own chain.

    The ancestor Jobs are generated with the root kept; a Job the ordinary
    queue already answered in THIS arm is reused by identity, so the two
    meeting costs no second solve (review R2, R3).
    """
    arm_id = runner.arm["arm_id"]
    budget = qualification_budget(getattr(runner, "qualification", None))
    nodes = read_proof_nodes(arm_id, [output_root])
    jobs_dir = os.path.join(work_dir, "replay-jobs")
    index = generate_jobs(manifest, ready["out"], ready["log"], jobs_dir,
                          static.design_under_study(), "keep")
    source = AncestorSource(arm_id, index, jobs_dir, [output_root],
                            os.path.join(work_dir, "replay"))
    source.root = output_root          # the arm's own evidence set, no other
    source.symeval = symeval_records(ready["log"])
    chains = []
    for node in nodes:
        ok, _ = audited_refutation(node)
        if not ok:
            continue
        chain = replay_chain(node, static, source, nodes, qualification=budget)
        top = node if node.instance == static.design_under_study() else None
        for rung in chain["ladder"]:
            if (rung["instance"] == chain["highest_refuted"] and
                    rung.get("verdict") == "refuted" and rung.get("result_ref")):
                with open(rung["result_ref"]) as handle:
                    top = ProofNode(arm_id, json.load(handle),
                                    rung["result_ref"])
        if chain["stop_reason"] == "root-reached" and top is not None:
            chain["root_context"] = qualified_root_context(top, static, source.symeval, budget)
        chain["source_effect"] = source_effect(
            chain, bool((chain.get("root_context") or {}).get("confirmed")))
        chains.append(chain)
        for rung in chain["ladder"]:
            if rung.get("job_id"):
                obligation = {"entry": node.entry,
                              "instance": rung["instance"],
                              "label": node.label,
                              "job_id": rung["job_id"]}
                item = runner.enqueue(rung["job_id"], obligation, "replay",
                                      rung.get("job_file"))
                if rung.get("attempt_id") and rung.get("result_ref"):
                    if rung["attempt_id"] not in item.attempts:
                        item.attempts.append(rung["attempt_id"])
                    item.state = ("done" if rung["source"] == "executed"
                                  else "reconnected")
                    # THE REPLAY'S OWN ATTEMPT GOES IN THE ARM'S BOOKS, with
                    # its work item, epoch and cost, the same as any other
                    # (review lift-v2 R3).
                    with open(rung["result_ref"]) as handle:
                        runner.record_attempt(item, rung["attempt_id"],
                                              rung["result_ref"],
                                              json.load(handle),
                                              rung.get("wall_s"))
        runner.fire("t_first_replay", entry=node.entry,
                    instance=node.instance,
                    stopped_at=chain["stopped_at"],
                    stop_reason=chain["stop_reason"])
        runner.property_event(node.entry, "t_source",
                              status=chain["source_effect"]["source_status"],
                              basis=chain["source_effect"]["basis"])
        runner.save()
    runner.arm_row["replay"] = {
        "chains": chains,
        "reused_jobs": sorted(set(source.reused)),
        "executed_jobs": sorted(set(source.executed)),
    }
    if not chains:
        runner.miss("t_first_replay",
                    "this arm produced no audited refutation to replay")
    runner.save()


def render_tables(ledger):
    """Read-only views. The tables compute nothing the ledger does not say."""
    out = {}

    rows = []
    for arm in ledger["arms"]:
        ready = arm.get("input_ready") or {}
        rows.append("%-18s role=%-16s scope=%-15s transport=%s"
                    % (arm["arm_id"], arm["role"],
                       ready.get("measurement_scope"),
                       ("%.3fs" % ready["transport_s"])
                       if ready.get("transport_s") is not None
                       else "null (%s)" % (ready.get("transport_reason") or
                                           "not measured")))
        totals = arm.get("totals") or {}
        rows.append("%-18s active=%-10s quality=%s"
                    % ("", totals.get("active_s"),
                       totals.get("timing_quality")))
    out["arms, and what their clocks cover"] = rows

    rows = []
    for arm in ledger["arms"]:
        for name in EVENTS:
            event = (arm.get("events") or {}).get(name)
            if event is None:
                rows.append("%-18s %-20s (not recorded)" % (arm["arm_id"], name))
            elif event.get("occurred") is False:
                rows.append("%-18s %-20s null -- %s"
                            % (arm["arm_id"], name, event["reason"]))
            else:
                rows.append("%-18s %-20s +%-9s epoch=%s %s"
                            % (arm["arm_id"], name,
                               ("%.3fs" % event["since_input_ready_s"])
                               if event.get("since_input_ready_s") is not None
                               else "?",
                               event.get("epoch"),
                               event.get("entry") or event.get("note") or ""))
    out["feedback events, per arm"] = rows

    rows = []
    for prop in ledger.get("properties", []):
        for arm in prop["arms"]:
            source = arm["source"]
            rows.append("%-26s %-18s %-14s tier=%s"
                        % (prop["entry"].split(".")[-1], arm["arm_id"],
                           source["status"], source["tier"]))
    out["source status, per arm"] = rows

    rows = []
    for prop in ledger.get("properties", []):
        for arm in prop["arms"]:
            line = ["%-26s %-12s" % (prop["entry"].split(".")[-1],
                                     arm["arm_id"])]
            for name in EVENTS:
                event = (arm.get("events") or {}).get(name)
                if event is None:
                    line.append("%s=-" % name[2:])
                elif event.get("occurred") is False:
                    line.append("%s=null" % name[2:])
                else:
                    line.append("%s=+%.3f" % (name[2:],
                                              event.get("since_input_ready_s")
                                              or 0.0))
            rows.append(" ".join(line))
    out["feedback events, per property"] = rows

    rows = []
    for arm in ledger["arms"]:
        for record in arm.get("guarantees") or []:
            rows.append("%-12s %-24s -> %-24s ready=%-5s used_by=%s %s"
                        % (arm["arm_id"], record["source"].split(".")[-1],
                           record["target"].split(".")[-1],
                           record["ready"],
                           ((record.get("used_by") or {}).get("labels")
                            or "-"),
                           record.get("verdict") or ""))
        for chain in ((arm.get("replay") or {}).get("chains") or []):
            rows.append("%-12s %-24s replay -> %-16s at %s, source %s"
                        % (arm["arm_id"], chain["entry"].split(".")[-1],
                           chain["stop_reason"], chain["stopped_at"],
                           chain["source_effect"]["source_status"]))
    out["what each arm prepared and replayed"] = rows

    rows = []
    for item in ledger.get("work_items", []):
        rows.append("%-30s %-13s purposes=%-28s attempts=%d %s"
                    % (item["work_id"], item["state"],
                       ",".join(item["purposes"]), len(item["attempts"]),
                       item.get("note") or ""))
    out["work items"] = rows
    return out


# ---------------------------------------------------------------------------
# D3: carrying a proved Q up as a guarantee
# ---------------------------------------------------------------------------

def sigma_map(design_sources, module, instance_leaf):
    """The real port pairs of one edge, from the design itself.

    Path A returns the route's real start, and on this corpus that start is
    the source wrapper: the recorded hop is composite and carries no
    correspondence for the intermediate edge (report 0.3). B1 re-lowering
    reproduces the same span. So the pairs come from `veval sigma', which
    reads the design's own connection map -- checkpoint 1's B2 (report 0.4).
    """
    command = [VEVAL, "sigma", "--top", module, "--json"] + list(design_sources)
    done = subprocess.run(command, capture_output=True, text=True, cwd=REPO)
    if done.returncode != 0:
        raise SystemExit("sigma exited %d:\n%s" % (done.returncode,
                                                   done.stderr[-2000:]))
    sigma = json.loads(done.stdout)
    for edge in sigma.get("edges", []):
        if edge["instance"].split(".")[-1] != instance_leaf:
            continue
        return edge
    return None


def symeval_records(log_dir):
    """The run's own symeval records, as a list."""
    document = load(os.path.join(log_dir, "symeval.json"), [])
    if isinstance(document, dict):
        document = [document]
    return symeval_fields.validate_run(list(document or []),
                                       os.path.join(log_dir, "symeval.json"))


def normalise_sentence(text, scopes=None, names=None):
    """One form for two writers, WITHOUT losing which signal is which.

    `symeval' writes `sva_always(a.b.sig)'; a product writes
    `always (sig)'. Comparing them needs the wrapper spelled the same way
    and the spacing collapsed. It also needs the hierarchy handled, and
    review lift-v3 is right that dropping every prefix is the wrong way:
    `top.u_a.ready' and `top.u_b.ready' both become `ready' and then
    compare equal, though they are two signals.

    So only a prefix in `scopes' is removed, and only a bare name in
    `names' is allowed to survive. A dotted reference under any other scope
    returns None, and so does a name outside the set. The caller refuses on
    None -- a comparison nobody can make is not a match.

    With neither argument the function only reshapes the wrapper and the
    spacing, and any dotted reference makes it refuse: a sentence whose
    scopes were never established cannot be compared.
    """
    if not text:
        return None
    out = text.strip()
    out = re.sub(r"\bsva_always\s*\(", "always (", out)
    if not out.startswith("always"):
        return None
    allowed = sorted(scopes or (), key=len, reverse=True)
    permitted = set(names) if names is not None else None
    refused = []

    def one(match):
        reference = match.group(0)
        for scope in allowed:
            if reference.startswith(scope + "."):
                bare = reference[len(scope) + 1:]
                if "." in bare:
                    refused.append(reference)
                    return reference
                if permitted is not None and bare not in permitted:
                    refused.append(reference)
                    return reference
                return bare
        refused.append(reference)
        return reference

    out = re.sub(r"\b[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)+\b", one, out)
    if refused:
        return None
    out = re.sub(r"\s+", " ", out)
    out = re.sub(r"\(\s+", "(", out)
    out = re.sub(r"\s+\)", ")", out)
    out = out.strip()
    if permitted is not None:
        for word in re.findall(r"\b[A-Za-z_]\w*\b", out):
            if word in SENTENCE_KEYWORDS or word.isdigit():
                continue
            if word not in permitted:
                return None
    return out


# The words a sentence may carry that are not signals. Anything else has to
# be a signal the relation names, or the sentence is about something the
# record does not cover (review lift-v3).
SENTENCE_KEYWORDS = frozenset((
    "always", "implies", "and", "or", "not", "s_eventually", "until",
    "eventually", "next", "nexttime", "if", "else", "iff", "throughout",
))


def scopes_of(references):
    """The instance prefixes a set of dotted references actually uses."""
    out = set()
    for reference in references or ():
        if "." in reference:
            out.add(reference.rsplit(".", 1)[0])
    return out


def names_of(references):
    """Their bare names, which is what a comparable sentence may mention."""
    return {reference.rsplit(".", 1)[-1] for reference in references or ()}


def symeval_relation(records, instance, sentence, requested_schema="consflow-symeval/2"):
    """A relation this round may carry ONE stated pair of sentences over.

    SPEC-lift D3 with review L1's direction: holding a proof of Q over the
    child's signals, the parent may assume Q' only when `R AND Q => Q''.
    Claiming a full re-expression needs `R => (Q <-> Q')'. The record says
    which it is: a mapping carrying BOTH a forward and a reverse entry,
    each `invertible', with the obligation discharged, is the two-way case.

    WHAT THE RECORD LICENSES IS THE PAIR IT NAMES, and nothing wider. A
    record for `R: rst_ni = !rst' that was checked on one pair of sentences
    does NOT license renaming the signal inside another sentence: under
    that R, `rst_ni == 0' is `rst == 1', and a rename would write
    `rst == 0' (review lift-v2 R4.2). So the proved sentence has to BE the
    record's own target side, and the guarantee is the record's own source
    side, verbatim.
    """
    # Reverse path C has a /2 contract. Select that independent evidence
    # before validation, so an unrelated /3 record cannot shadow it by order.
    # This never manufactures a /2 mapping from checked /3 AP correspondence.
    scoped = [r for r in records if r.get("instance") == instance]
    if requested_schema not in ("consflow-symeval/2", "consflow-symeval/3"):
        return None, ["unsupported requested symeval version"]
    selected = [r for r in scoped
                if r.get("schema", "consflow-symeval/2") == requested_schema]
    if not selected and requested_schema == "consflow-symeval/2":
        field = [r for r in scoped if r.get("schema") == "consflow-symeval/3"]
        if field:
            return field[0], ["/3 field reverse lift is explicitly unsupported; no independent /2 reverse record"]
    records = selected
    reasons = []
    for record in records:
        if record.get("instance") != instance:
            continue
        if record.get("schema") == "consflow-symeval/3":
            # Exact AP correspondence is usable for the checked local task;
            # it does not supply the source execution lifting relation.
            validation = record.get("_field_validation") or {}
            if not validation.get("checked"):
                return record, ["/3 field correspondence is unverified or incomplete"]
            if sentence != record.get("target_text"):
                reasons = ["/3 exact printed target sentence mismatch"]
                continue
            return record, ["/3 field reverse lift is explicitly unsupported; no fallback to /2 rename"]
        if record.get("schema", "consflow-symeval/2") != "consflow-symeval/2":
            return record, ["unsupported symeval version"]
        # EACH SIDE UNDER ITS OWN SCOPE. The target side lives under the
        # instances the record's `y' names, the source side under `x'; a
        # reference outside those refuses (review lift-v3).
        child_scopes = scopes_of(record.get("y"))
        parent_scopes = scopes_of(record.get("x"))
        target = normalise_sentence(record.get("target_text"), child_scopes,
                                    names_of(record.get("y")))
        source = normalise_sentence(record.get("source_text"), parent_scopes,
                                    names_of(record.get("x")))
        if target is None or source is None:
            reasons = ["the record's sentences do not resolve inside the "
                       "scopes it names: %r under %s, and %r under %s"
                       % (record.get("source_text"), sorted(parent_scopes),
                          record.get("target_text"), sorted(child_scopes))]
            continue
        # The proved sentence may be written bare, or under the instance it
        # was proved at. Nothing else.
        wanted = normalise_sentence(sentence, child_scopes | {instance},
                                    names_of(record.get("y")))
        if wanted is None:
            reasons = ["the proved sentence %r does not resolve inside the "
                       "scopes this record names (%s) over the signals it "
                       "names (%s)"
                       % (sentence, sorted(child_scopes | {instance}),
                          sorted(names_of(record.get("y"))))]
            continue
        if wanted != target:
            reasons = ["this record was checked on %r, and the proved "
                       "sentence is %r; a record licenses the pair it names "
                       "and no other" % (target, wanted)]
            continue
        broken = []
        if record.get("status") != "full":
            broken.append("the symeval landing is %r; a partial one carries "
                          "no re-expression" % record.get("status"))
        obligation = record.get("obligation") or {}
        if obligation.get("status") != "proved":
            broken.append("the re-expression obligation is %r, so the "
                          "relation itself is not established"
                          % obligation.get("status"))
        kinds = {row.get("kind"): row for row in record.get("mapping") or ()}
        for direction in ("forward", "reverse"):
            row = kinds.get(direction)
            if row is None:
                broken.append("the record states no %s mapping, so only one "
                              "direction is available and a parent "
                              "assumption would be stronger than what was "
                              "proved" % direction)
            elif not row.get("invertible"):
                broken.append("the %s mapping is not invertible, so "
                              "`R => (Q <-> Q')' does not follow" % direction)
        cone = record.get("cone") or {}
        if cone.get("kind") != "combinational":
            broken.append("the cone is %r; this round carries a property "
                          "over a same-cycle relation only"
                          % cone.get("kind"))
        antecedent = record.get("antecedent") or {}
        if antecedent and antecedent.get("tier") not in USABLE_TIERS:
            broken.append("the relation's antecedent %s stands at tier %r"
                          % (antecedent.get("property"),
                             antecedent.get("tier")))
        return record, broken
    return None, reasons or ["no symeval record at %s states the sentence %r"
                             % (instance, wanted)]


def symeval_sentence(record):
    """Q', taken from the record. Never computed by renaming a signal."""
    return normalise_sentence(record.get("source_text"),
                              scopes_of(record.get("x")),
                              names_of(record.get("x")))


def symeval_signals(record):
    """The two signal sets the relation names, for the record only."""
    return {"child": [name.split(".")[-1] for name in record.get("y") or ()],
            "parent": [name.split(".")[-1] for name in record.get("x") or ()]}


def rename(sentence, pairs):
    """Q over the child's ports, restated over the parent's.

    Only whole-port pairs are used. A partial or computed binding is a
    relation this function cannot express as a rename, and it is
    reported as such.
    """
    out = sentence
    for child, parent in sorted(pairs.items(), key=lambda kv: -len(kv[0])):
        out = re.sub(r"\b%s\b" % re.escape(child), parent, out)
    return out


# ---------------------------------------------------------------------------
# R1: the conditions a proof was OBTAINED under, and whether they hold where
# it is about to be used
# ---------------------------------------------------------------------------

# The clock arrangements this round can reason about. Anything else is an
# arrangement nobody here checked, and it stops the guarantee by name.
SUPPORTED_CLOCK_MODELS = ("single-declared-clock",)


def compiled_premises(node):
    """EVERY premise the backend compiled, read from the product it verified.

    The Result's own `premises' list is what the Job asked for. The
    product's `verified_premises' is what the attempt confirmed against the
    file it compiled, and that is the set a use of this proof stands on
    (review R1: no premise kind is skipped here).
    """
    product = node.result.get("product") or {}
    rows = product.get("verified_premises")
    if rows is None:
        rows = node.premises or []
    return list(rows)


def _clock_report(node, pairs, parent_clock, parent_edge, parent_model):
    """Both sides' clock and edge, mapped, with the reason when they differ."""
    product = node.result.get("product") or {}
    child_clock = product.get("clock") or node.setup_clock
    child_edge = product.get("clock_edge") or node.setup_edge
    child_model = product.get("clock_model") or node.setup_model
    report = {
        "child": {"clock": child_clock, "clock_edge": child_edge,
                  "clock_model": child_model,
                  "source": "the product this attempt verified, and the Job "
                            "it was obtained from"},
        "parent": {"clock": parent_clock, "clock_edge": parent_edge,
                   "clock_model": parent_model,
                   "source": "the target product's own header"},
        "mapped_child_clock": pairs.get(child_clock) if child_clock else None,
        "ok": None, "reasons": []}
    reasons = report["reasons"]
    if not child_clock or not child_edge:
        reasons.append("the child attempt states no clock or no edge")
    if not parent_clock or not parent_edge:
        reasons.append("the target product states no clock or no edge")
    for side, model in (("child", child_model), ("target", parent_model)):
        if model is None:
            reasons.append("the %s states no clock model" % side)
        elif model not in SUPPORTED_CLOCK_MODELS:
            reasons.append("the %s clock model is %r, which this round does "
                           "not reason about" % (side, model))
    if child_clock and child_clock not in pairs:
        reasons.append("the child's clock %r has no whole-port pair at the "
                       "target, so which parent signal it is is unknown"
                       % child_clock)
    elif child_clock and parent_clock and pairs.get(child_clock) != parent_clock:
        reasons.append("the child's clock %r maps to %r, and the target runs "
                       "on %r" % (child_clock, pairs.get(child_clock),
                                  parent_clock))
    if child_edge and parent_edge and child_edge != parent_edge:
        reasons.append("the child was proved on %s and the target compiles "
                       "on %s" % (child_edge, parent_edge))
    report["ok"] = not reasons
    return report


def _reset_report(node, target_setup):
    """The reset contract and the initial state, on both sides."""
    child = node.setup_reset or {}
    parent = (target_setup or {}).get("reset") or {}
    report = {"child": {"kind": child.get("kind"),
                        "text": child.get("text"),
                        "initial_state": child.get("initial_state"),
                        "source_entry": child.get("source_entry")},
              "parent": {"kind": parent.get("kind"),
                         "text": parent.get("text"),
                         "initial_state": parent.get("initial_state"),
                         "source_entry": parent.get("source_entry")},
              "ok": None, "reasons": []}
    reasons = report["reasons"]
    if not child:
        reasons.append("the child attempt records no reset setup, so the "
                       "conditions it was proved under are not known")
        report["ok"] = False
        return report
    if target_setup is None:
        reasons.append("no Job for the target was available, so its reset "
                       "and initial state could not be read")
        report["ok"] = False
        return report
    if child.get("kind") != parent.get("kind"):
        reasons.append("the child was proved under reset %r and the target "
                       "compiles under %r" % (child.get("kind"),
                                              parent.get("kind")))
    elif (child.get("kind") or "not-provided") != "not-provided" and \
            child.get("text") != parent.get("text"):
        reasons.append("both sides state a reset contract and their texts "
                       "differ: %r against %r"
                       % (child.get("text"), parent.get("text")))
    if child.get("initial_state") != parent.get("initial_state"):
        reasons.append("the child was proved from initial state %r and the "
                       "target starts from %r"
                       % (child.get("initial_state"),
                          parent.get("initial_state")))
    report["ok"] = not reasons
    return report


def _premise_report(node, pairs, target_manifest, records=None,
                    instance=None):
    """Every compiled premise of the child, matched at the target by CONTENT.

    A name is not a match. A premise the target carries under the same label
    with a different sentence, clock or edge is a MISMATCH and it is named
    (review R1).
    """
    available = dict(target_manifest.get("assumes") or {})
    rows, reasons = [], []
    for premise in compiled_premises(node):
        label = premise.get("label")
        licensed = None
        if records:
            # PATH C. A premise crosses the same relation the property does,
            # and the same rule applies: the record licenses the pair it was
            # checked on. Nothing is renamed (review lift-v2 R4.2).
            found, broken = symeval_relation(records, instance,
                                             premise.get("text") or "")
            if found is not None and not broken:
                licensed = symeval_sentence(found)
        wanted = {"text": licensed if licensed
                  else rename(premise.get("text") or "", pairs),
                  "clock": pairs.get(premise.get("clock"),
                                     premise.get("clock")),
                  "clock_edge": premise.get("clock_edge")}
        row = {"premise": premise.get("source_entry"), "label": label,
               "kind": premise.get("kind"), "child_text": premise.get("text"),
               "expected_at_target": wanted["text"],
               "licensed_by": licensed and "a symeval record",
               "matched_label": None, "available_at_target": False,
               "why": None}
        # By content first, over every assume the target carries. The label
        # is reported when it agrees, and it is never what decides.
        for other_label, other in available.items():
            if (other.get("text") == wanted["text"] and
                    other.get("clock") == wanted["clock"] and
                    other.get("clock_edge") == wanted["clock_edge"]):
                row["matched_label"] = other_label
                row["available_at_target"] = True
                row["why"] = "same sentence, same clock, same edge"
                break
        if not row["available_at_target"]:
            same_name = available.get(label)
            if same_name is not None:
                row["why"] = ("the target carries %r, and its content differs:"
                              " %r on %s %s against the expected %r on %s %s"
                              % (label, same_name.get("text"),
                                 same_name.get("clock"),
                                 same_name.get("clock_edge"), wanted["text"],
                                 wanted["clock"], wanted["clock_edge"]))
            else:
                row["why"] = ("the target carries nothing with this content, "
                              "and nothing under this label either")
            reasons.append("the child's premise %s is not available at the "
                           "target: %s" % (label, row["why"]))
        rows.append(row)
    return {"premises": rows, "ok": not reasons, "reasons": reasons}


def context_report(node, pairs, target_manifest, target_setup,
                   records=None, instance=None):
    """One report: clock, reset, initial state and every compiled premise.

    `ok' is true only when all three parts are true. Nothing here is
    defaulted: a condition that could not be READ is a reason, the same as
    one that was read and failed.
    """
    if target_setup:
        # THE TARGET'S OWN JOB IS AUTHORITATIVE. A field it leaves empty is
        # a field nobody stated; filling it from elsewhere would hide the
        # thing this check exists to find (review R1).
        parent_clock = target_setup.get("clock")
        parent_edge = target_setup.get("clock_edge")
        parent_model = target_setup.get("clock_model")
    else:
        parent_clock = parent_edge = parent_model = None
        for row in list((target_manifest.get("targets") or {}).values()) + \
                list((target_manifest.get("assumes") or {}).values()):
            parent_clock = parent_clock or row.get("clock")
            parent_edge = parent_edge or row.get("clock_edge")
    clock = _clock_report(node, pairs, parent_clock, parent_edge, parent_model)
    reset = _reset_report(node, target_setup)
    premises = _premise_report(node, pairs, target_manifest, records,
                               instance)
    return {"clock": clock, "reset": reset,
            "premises": premises["premises"],
            "ok": clock["ok"] and reset["ok"] and premises["ok"],
            "reasons": clock["reasons"] + reset["reasons"] + premises["reasons"]}


def build_guarantee(node, judgement, target_instance, static, design_sources,
                    arm_id, target_product=None, target_job=None,
                    symeval=None, path="binding-b2"):
    """One guarantee record, or the reason there is none.

    Everything it stands on is named: the proof, the mapping and where the
    mapping came from, and the context conditions that were checked. A
    condition that could not be established stops the guarantee -- this
    round does not synthesise a conditional lemma to paper over it.
    """
    reasons = []
    if not judgement.ok:
        return None, ["the proof is not usable: %s" % judgement.reasons[:1]]

    target = static.nodes.get(target_instance)
    if target is None:
        return None, ["no node record for the target %r" % target_instance]
    if static.nodes.get(node.instance, {}).get("parent") != target_instance:
        return None, ["%s is not the recorded parent of %s"
                      % (target_instance, node.instance)]

    sentence = node.sentence or ""
    names = set(re.findall(r"[A-Za-z_]\w*", sentence))
    lifted_sentence = None
    if path == "symeval-c":
        # PATH C. The correspondence is a relation the design establishes
        # and cvc5 discharged, in BOTH directions (review L1, R4). The
        # record licenses the PAIR OF SENTENCES it was checked on, so Q'
        # comes out of the record; no signal is renamed inside a sentence.
        record, why = symeval_relation(symeval or [], node.instance, sentence,
                                       requested_schema="consflow-symeval/2")
        if record is None or why:
            return None, why or ["no symeval relation for %s" % node.instance]
        lifted_sentence = symeval_sentence(record)
        if not lifted_sentence:
            return None, ["the record states no usable source sentence"]
        pairs, unusable = {}, []
        mapping = {"kind": "symeval-c",
                   "source": "consflow-symeval/2 record %s" % record["id"],
                   "pairs": {}, "unusable": [],
                   "signals": symeval_signals(record),
                   "relation": {"id": record["id"],
                                "schema": record.get("schema", "consflow-symeval/2"),
                                "source_text": record.get("source_text"),
                                "target_text": record.get("target_text"),
                                "cone": record.get("cone"),
                                "antecedent": record.get("antecedent"),
                                "obligation": record.get("obligation"),
                                "mapping": record.get("mapping")},
                   "licensed_pair": {"child": normalise_sentence(sentence),
                                     "parent": lifted_sentence},
                   "direction": ("R => (Q <-> Q'), from a forward and a "
                                 "reverse invertible mapping with the "
                                 "obligation discharged by %s, checked on "
                                 "THIS pair of sentences"
                                 % (record.get("obligation") or {}).get(
                                     "engine"))}
    else:
        edge = sigma_map(design_sources, target["module"],
                         node.instance.split(".")[-1])
        if edge is None:
            return None, ["sigma states no edge for %s under module %s"
                          % (node.instance, target["module"])]

        pairs, unusable = {}, []
        for binding in edge["bindings"]:
            port = binding["port"].split(".")[-1]
            if binding["kind"] != "whole":
                unusable.append((port, binding["kind"]))
                continue
            parent = binding["parent_expr"].split(".")[-1]
            pairs[port] = parent
        mapping = {"kind": "binding-b2",
                   "source": "veval sigma --top %s --json" % target["module"],
                   "pairs": pairs, "unusable": unusable,
                   "direction": ("a whole-port binding: the child's port IS "
                                 "the parent's signal, so the rename is an "
                                 "equality the design states")}

    missing = [n for n in names
               if n in {p for p, _ in unusable} and n not in pairs]
    if missing:
        return None, ["the sentence names %s, whose binding is %s, so this "
                      "is not a rename" % (missing, dict(unusable))]

    import consflow_product as product_reader
    if target_product is None:
        return None, ["no product was given for the target %r" % target_instance]
    target_manifest = product_reader.manifest(target_product)
    top = target_manifest["top"]
    if target_manifest["instance"] != target_instance:
        return None, ["the product %s states instance %r, not %r"
                      % (target_product, target_manifest["instance"],
                         target_instance)]
    # THE CONDITIONS THIS PROOF WAS OBTAINED UNDER, checked where it is about
    # to be used: both sides' clock and edge, the reset contract, the initial
    # state, and EVERY premise the backend compiled -- matched by content
    # through the same port pairs, never by name (review R1). A condition
    # that could not be read stops the guarantee the same as one that failed;
    # this round does not synthesise a conditional lemma to cover a gap
    # (SPEC-lift D3).
    setup = None
    if target_job:
        with open(target_job) as handle:
            setup = json.load(handle).get("setup")
    context = context_report(node, pairs, target_manifest, setup,
                             symeval if path == "symeval-c" else None,
                             node.instance)
    context["target_job"] = target_job
    context["path"] = path
    if not context["ok"]:
        return None, context["reasons"]

    record = {
        "arm_id": arm_id,
        "from": {"entry": node.entry, "instance": node.instance,
                 "label": node.label, "sentence": sentence},
        "to": {"instance": target_instance, "module": target["module"],
               # The wrapper the engine compiles as top. The guarantee goes
               # inside THIS module.
               "top": top,
               # READ from the target, and equal to the child's mapped clock
               # and edge -- the check above refuses the guarantee otherwise.
               "clock": context["clock"]["parent"]["clock"],
               "clock_edge": context["clock"]["parent"]["clock_edge"],
               # B2 renames over whole-port pairs the design states. Path C
               # takes the sentence the record was checked on, verbatim.
               "sentence": (lifted_sentence if lifted_sentence
                            else rename(sentence, pairs))},
        "mapping": mapping,
        "support": [{"proof_id": node.proof_id, "attempt": node.attempt_id,
                     "method": node.method, "tier": judgement.tier,
                     "result_ref": node.path,
                     "job_ref": (node.result.get("request") or {}).get("path")}],
        "context_checks": context,
    }
    import consflow_variant
    record["id"] = consflow_variant.guarantee_id(record)
    return record, []


# ---------------------------------------------------------------------------
# D3/U3d: the paired experiment, control and treatment, both sides run
# ---------------------------------------------------------------------------


def attempt(job_path, root):
    """One adapter attempt. The Result path and the Result."""
    done = subprocess.run(
        [sys.executable, ADAPTER, "run", "--job", job_path, "--out", root],
        capture_output=True, text=True, cwd=REPO)
    if done.returncode != 0 or not done.stdout.strip():
        raise SystemExit("the adapter exited %d:\n%s"
                         % (done.returncode, done.stderr[-2000:]))
    path = done.stdout.strip().split("\t")[-1]
    with open(path) as handle:
        result = json.load(handle)
    require_finished_cleanup(result)
    return path, result


def require_finished_cleanup(result):
    """Do not overlap a new task with a recorded unfinished owned session."""
    cleanup = (result.get("timing") or {}).get("cleanup") or {}
    from engines.attempt import cleanup_confirmed
    if (str(cleanup.get("status", "")).startswith("incomplete") or
            any(not cleanup_confirmed(r)
                for r in cleanup.get("reaped") or [])):
        raise RuntimeError("previous attempt cleanup incomplete; refusing subsequent task; Result: " +
                           str(result.get("attempt_dir")))


def used_by(result):
    """What the engine itself says it took, per backend.

    The claim is read out of the backend's own artefacts: the harness sby
    compiled, and the property list ebmc emitted. A guarantee nobody can
    show in those is reported as not shown.
    """
    engine_dir = os.path.join(result["attempt_dir"], "engine")
    seen = {"backend": result["config"]["effective"]["name"], "labels": [],
            "evidence": None}
    lifted = [p["label"] for p in result.get("premises") or []
              if p.get("kind") == "lifted-guarantee"]
    if not os.path.isdir(engine_dir):
        return seen
    harness = os.path.join(engine_dir, "top.v")
    if os.path.exists(harness):
        text = open(harness).read()
        seen["labels"] = [l for l in lifted if "%s (assume)" % l in text]
        seen["evidence"] = os.path.relpath(harness, REPO)
        return seen
    for name in sorted(os.listdir(engine_dir)):
        if not name.endswith(".json"):
            continue
        try:
            emitted = json.load(open(os.path.join(engine_dir, name)))
        except ValueError:
            continue
        states = {row["identifier"].split(".")[-1]: row["status"]
                  for row in emitted.get("properties") or []}
        seen["labels"] = [l for l in lifted if states.get(l) == "ASSUMED"]
        seen["property_states"] = states
        seen["evidence"] = os.path.relpath(os.path.join(engine_dir, name),
                                           REPO)
        break
    return seen


def pair_experiment(manifest, source_entry, target_entry, target_instance,
                    work_dir):
    """One case: reuse-control and reuse-treatment, both executed.

    Control is P alone. Treatment is the Q proof, the guarantee built from
    it, the variant product, and P with that guarantee compiled in. Every
    attempt is kept. A case with no solving benefit is reported with its
    numbers, the same as one with a benefit (SPEC-lift D3).
    """
    import consflow_variant
    os.makedirs(work_dir, exist_ok=True)
    out = manifest["inputs"]["out"]
    log = manifest["inputs"]["log"]
    designs = manifest["inputs"]["design"]
    static = static_map(log)
    design_under_study = static.design_under_study()
    index = generate_jobs(manifest, out, log, os.path.join(work_dir, "jobs"),
                          design_under_study)
    by_entry = {row["source_entry"]: row for row in index["jobs"]}
    for name in (source_entry, target_entry):
        if name not in by_entry:
            raise SystemExit("no Job for %r; the run has %s"
                             % (name, sorted(by_entry)))

    def job_path(entry):
        return os.path.join(work_dir, "jobs", by_entry[entry]["file"])

    record = {"schema": "consflow-lift-pair/1",
              "case": {"source_entry": source_entry,
                       "target_entry": target_entry,
                       "target_instance": target_instance,
                       "design_under_study": design_under_study},
              "engine": manifest.get("engine") or {},
              "control": {}, "treatment": {}, "guarantee": None,
              "guarantee_ready": False, "guarantee_reasons": []}

    pair_started = now_monotonic()
    control_path, control = attempt(job_path(target_entry),
                                    os.path.join(work_dir, "control"))
    record["control"] = {"arm": "reuse-control", "result_ref": control_path,
                         "outcome": control["outcome"],
                         "verdict": control["verdict"],
                         "elapsed_s": control["timing"]["elapsed_s"],
                         "premise_kinds": sorted({p["kind"] for p in
                                                  control["premises"]})}

    control_wall = round(now_monotonic() - pair_started, 6)
    record["control"]["wall_s"] = control_wall

    treatment_started = now_monotonic()
    source_path, source = attempt(job_path(source_entry),
                                  os.path.join(work_dir, "source"))
    nodes = read_proof_nodes("reuse-treatment", [os.path.join(work_dir,
                                                              "source")])
    node = next(n for n in nodes if n.entry == source_entry)
    judgement = evaluate(node, static, Index(nodes, symeval_records(log)))
    # The product is READ out of the Job the generator wrote, never guessed
    # from the instance name.
    with open(job_path(target_entry)) as handle:
        target_job = json.load(handle)
    target_product = next(e["path"] for e in target_job["inputs"]
                          if e["role"] == "product")
    symeval = symeval_records(log)
    built, reasons = build_guarantee(node, judgement, target_instance, static,
                                     designs, "reuse-treatment",
                                     target_product, job_path(target_entry))
    record["paths_tried"] = [{"path": "binding-b2", "built": built is not None,
                              "reasons": reasons}]
    if built is None and symeval:
        built, other = build_guarantee(
            node, judgement, target_instance, static, designs,
            "reuse-treatment", target_product, job_path(target_entry),
            symeval, "symeval-c")
        record["paths_tried"].append({"path": "symeval-c",
                                      "built": built is not None,
                                      "reasons": other})
        if built is not None:
            reasons = other
    record["path"] = built and built["mapping"]["kind"]
    record["guarantee_reasons"] = reasons
    record["treatment"] = {"arm": "reuse-treatment",
                           "source_result_ref": source_path,
                           "source_outcome": source["outcome"],
                           "source_verdict": source["verdict"],
                           "source_elapsed_s": source["timing"]["elapsed_s"]}
    if built is None:
        record["treatment"]["stopped_at"] = "guarantee"
        return record

    record["guarantee_ready"] = True
    record["guarantee"] = built
    label = "g_%s" % node.label
    variant_dir = os.path.join(work_dir, "variant")
    if os.path.isdir(variant_dir):
        shutil.rmtree(variant_dir)
    shutil.copytree(out, variant_dir)
    product_name = os.path.basename(target_product)
    written = consflow_variant.write(target_product, built, label,
                                     os.path.join(variant_dir, product_name))
    record["treatment"]["variant"] = written

    vindex = generate_jobs(manifest, variant_dir, log,
                           os.path.join(work_dir, "jobs-variant"),
                           design_under_study)
    vrow = next(r for r in vindex["jobs"] if r["source_entry"] == target_entry)
    treated_path, treated = attempt(
        os.path.join(work_dir, "jobs-variant", vrow["file"]),
        os.path.join(work_dir, "treatment"))
    record["treatment"].update({
        "result_ref": treated_path, "outcome": treated["outcome"],
        "verdict": treated["verdict"],
        "elapsed_s": treated["timing"]["elapsed_s"],
        "premise_kinds": sorted({p["kind"] for p in treated["premises"]}),
        "used_by": used_by(treated)})
    record["treatment"]["guarantee_compiled"] = (
        label in (record["treatment"]["used_by"].get("labels") or []))
    treatment_wall = round(now_monotonic() - treatment_started, 6)
    record["comparison"] = {
        # ATTEMPT TIME AND WALL CLOCK, kept apart. The attempt figures are
        # what the solvers spent; the wall figures are what each path cost,
        # including the mapping, the context check, the variant and the Job
        # generation (review R5).
        "control_s": control["timing"]["elapsed_s"],
        "control_wall_s": control_wall,
        "treatment_attempts_s": round(source["timing"]["elapsed_s"]
                                      + treated["timing"]["elapsed_s"], 6),
        "treatment_total_s": (source["timing"]["elapsed_s"]
                              + treated["timing"]["elapsed_s"]),
        "treatment_wall_s": treatment_wall,
        "treatment_target_only_s": treated["timing"]["elapsed_s"],
        "outside_the_attempts_s": round(
            treatment_wall - source["timing"]["elapsed_s"]
            - treated["timing"]["elapsed_s"], 6),
        "control_verdict": control["verdict"],
        "treatment_verdict": treated["verdict"],
    }
    record["comparison"]["delta_wall_s"] = round(
        treatment_wall - control_wall, 6)
    # EVERY FIELD'S UNIT, said once, so a consumer never has to guess which
    # of the two clocks a number came off (review lift-v2 R5).
    record["comparison"]["units"] = {
        "control_s": "solver time the control attempt reported",
        "control_wall_s": "wall clock of the control path",
        "treatment_attempts_s": "solver time of the two treatment attempts",
        "treatment_total_s": "the same sum, kept under its old name",
        "treatment_target_only_s": "solver time of the guarded attempt",
        "treatment_wall_s": "wall clock of the treatment path, mapping and "
                            "context check and variant included",
        "outside_the_attempts_s": "treatment_wall_s minus the two attempts",
        "delta_s": "solver-time difference",
        "delta_wall_s": "wall-clock difference; this is the path comparison",
    }
    delta = (record["comparison"]["treatment_total_s"]
             - record["comparison"]["control_s"])
    record["comparison"]["delta_s"] = delta
    if control["verdict"] == treated["verdict"]:
        record["comparison"]["benefit"] = (
            "none: the control already reached %s. In solver time the "
            "treatment cost %+.3fs; in wall clock, which is what the path "
            "actually costs, %+.3fs"
            % (control["verdict"], delta,
               record["comparison"]["delta_wall_s"]))
    else:
        record["comparison"]["benefit"] = (
            "the control reached %s and the treatment reached %s"
            % (control["verdict"], treated["verdict"]))
    return record



# ---------------------------------------------------------------------------
# D4: independent ancestor replay
# ---------------------------------------------------------------------------

# The six ways a chain stops, plus the one way it keeps going. Every one of
# them names WHERE it happened, so a reader can go and look.
STOP_REASONS = ("excluded-at", "conditional-proof-at", "undecided-at",
                "not-decided-at", "cap-at", "no-landing-at",
                "root-reached")

# A published refutation already passed the backend's premise audit: the
# adapter withholds the verdict otherwise (engines/verdict.py apply_audit).
# This token is what an unaudited one carries, and it never becomes a
# candidate even when a document claims `refuted' beside it.
UNAUDITED_TOKEN = "refuted-unaudited"


def audited_refutation(node):
    """Is this attempt a candidate for replay, and why or why not."""
    if node.outcome != "completed":
        return False, "outcome is %s" % node.outcome
    if node.verdict != "refuted":
        return False, "verdict is %s" % node.verdict
    token = (node.result.get("evidence") or {}).get("status_token")
    if token == UNAUDITED_TOKEN:
        return False, ("the backend's premise audit did not pass: "
                       "status_token %s" % token)
    trace = node.result.get("trace") or {}
    if not trace.get("normalized") and trace.get("status") != "audited-not-retained":
        return False, "the refutation carries neither a normalized trace nor a retained audit marker"
    return True, "completed/refuted with an audited counterexample"


def classify_ancestor(node, judgement):
    """What one ancestor's own answer does to the chain (SPEC-lift D4)."""
    if node.outcome != "completed":
        return "not-decided-at", ("the ancestor attempt is %s, so nothing "
                                  "about the source is decided here"
                                  % node.outcome)
    if node.verdict == "refuted":
        ok, why = audited_refutation(node)
        if ok:
            return None, "the ancestor refutes it too; the chain continues"
        return "not-decided-at", ("the ancestor refutation is not usable: %s"
                                  % why)
    if node.verdict == "proved":
        if judgement.ok:
            return "excluded-at", ("the ancestor proves it under a qualifying "
                                   "D2 proof, so the child counterexample is "
                                   "outside this ancestor's legal context")
        return "conditional-proof-at", ("the ancestor proves it, and the "
                                        "proof does not qualify: %s"
                                        % judgement.reasons)
    if node.verdict in ("unknown", "bounded-clean"):
        return "undecided-at", ("the ancestor answered %s, which decides "
                                "nothing about the source" % node.verdict)
    return "not-decided-at", "the ancestor verdict is %r" % node.verdict


class AncestorSource(object):
    """Where an ancestor's answer comes from, and what it cost.

    A Job the ordinary queue already answered in THIS arm is reused, with
    the reference to the attempt that answered it. Another arm's answer is
    never borrowed: the arms are the experiment's control and treatment.
    """

    def __init__(self, arm_id, index, jobs_dir, roots, work_dir):
        self.arm_id = arm_id
        self.jobs = {(r["source_entry"], r["instance"]): r
                     for r in index["jobs"]}
        self.skipped = {(r["source_entry"], r["instance"]): r
                        for r in index["skipped"]}
        self.jobs_dir = jobs_dir
        self.work_dir = work_dir
        # THIS RUN'S OWN OUTPUT ROOT IS SEARCHED TOO. A replay resumed into
        # the same work directory finds the ancestor Result it already
        # wrote and reconnects it; asking a solver the same Job twice would
        # bill the arm twice for one answer (review R3).
        self.root = os.path.join(work_dir, "replay-root")
        self.roots = list(roots) + [self.root]
        self.symeval = []
        self.executed = []
        self.reused = []

    def landed(self, job_id):
        for root in self.roots:
            attempts = os.path.join(root, "attempts")
            if not os.path.isdir(attempts):
                continue
            for name in sorted(os.listdir(attempts)):
                path = os.path.join(attempts, name, "result.json")
                if not os.path.exists(path):
                    continue
                with open(path) as handle:
                    result = json.load(handle)
                if (result.get("identity") or {}).get("job_id") == job_id:
                    return path, result
        return None

    def answer(self, entry, instance):
        """(kind, payload). `kind' is one of no-job / reused / executed."""
        key = (entry, instance)
        row = self.jobs.get(key)
        if row is None:
            skipped = self.skipped.get(key)
            reason = (skipped or {}).get("reason") or (
                "the generator wrote no Job for %s at %s and gave no reason"
                % (entry, instance))
            return "no-job", {"reason": reason,
                              "from_generator": skipped is not None}
        found = self.landed(row["job_id"])
        if found is not None:
            path, result = found
            self.reused.append(row["job_id"])
            return "reused", {"job_id": row["job_id"], "result_ref": path,
                              "result": result,
                              "job_file": os.path.join(self.jobs_dir,
                                                       row["file"]),
                              "note": "the ordinary queue of this arm had "
                                      "already answered this Job"}
        started = now_monotonic()
        path, result = attempt(os.path.join(self.jobs_dir, row["file"]),
                               self.root)
        wall = round(now_monotonic() - started, 6)
        self.executed.append(row["job_id"])
        return "executed", {"job_id": row["job_id"], "result_ref": path,
                            "result": result, "wall_s": wall,
                            "job_file": os.path.join(self.jobs_dir,
                                                     row["file"]),
                            "note": "no Result for this Job existed in this "
                                    "arm, so replay executed it"}


def replay_chain(node, static, source, index_nodes, cap=None, qualification=None):
    """One candidate's own chain, its own ladder, its own stop.

    Each rung is an INDEPENDENT property check at that ancestor. Nothing
    here claims the child's counterexample values were carried up, and
    `lifted_trace' stays null for that reason.
    """
    record = {
        "entry": node.entry,
        "instance": node.instance,
        "candidate": {"attempt_id": node.attempt_id, "job_id": node.job_id,
                      "result_ref": node.path,
                      "trace_ref": (node.result.get("trace") or {}).get(
                          "normalized")},
        "ladder": [],
        "highest_refuted": node.instance,
        "stopped_at": None,
        "stop_reason": None,
        "stop_note": None,
        "lifted_trace": None,
        "cap": dict(cap or {}),
        "cost_s": 0.0,
    }
    budget = qualification_budget(qualification)
    ancestors = static.ancestors(node.instance)
    for depth, ancestor in enumerate(ancestors, start=1):
        if cap and cap.get("levels") is not None and depth > cap["levels"]:
            record["stopped_at"] = ancestor
            record["stop_reason"] = "cap-at"
            record["stop_note"] = ("the configured level cap is %d and this "
                                   "would be level %d"
                                   % (cap["levels"], depth))
            return record
        kind, payload = source.answer(node.entry, ancestor)
        rung = {"level": depth, "instance": ancestor, "source": kind}
        if kind == "no-job":
            rung.update({"outcome": None, "verdict": None,
                         "reason": payload["reason"],
                         "from_generator": payload["from_generator"]})
            record["ladder"].append(rung)
            # No complete landing to replay here. The spec says record it and
            # carry on up; on this corpus the next step is the end of the
            # chain, and that is reported as it happens.
            record["stopped_at"] = ancestor
            record["stop_reason"] = "no-landing-at"
            record["stop_note"] = payload["reason"]
            continue
        result = payload["result"]
        ancestor_node = ProofNode(source.arm_id, result, payload["result_ref"])
        # source.answer (including its solver) has already returned. Only
        # the consecutive qualification computation consumes this stage.
        with budget.stage("replay.rung.%d" % depth) as stage:
            judgement = evaluate(ancestor_node, static,
                                 Index(index_nodes + [ancestor_node],
                                       getattr(source, "symeval", None)))
            stop, note = classify_ancestor(ancestor_node, judgement)
        if stage.reason:
            judgement = _budget_refusal(judgement, stage.reason)
            stop, note = "not-decided-at", stage.reason
        rung.update({"outcome": ancestor_node.outcome,
                     "verdict": ancestor_node.verdict,
                     "tier": judgement.tier,
                     "attempt_id": ancestor_node.attempt_id,
                     "job_id": payload["job_id"],
                     "result_ref": payload["result_ref"],
                     "job_file": payload.get("job_file"),
                     "wall_s": payload.get("wall_s"),
                     "note": payload["note"],
                     "elapsed_s": result["timing"]["elapsed_s"]})
        record["ladder"].append(rung)
        if kind == "executed":
            record["cost_s"] += result["timing"]["elapsed_s"]
        if stop is None:
            record["highest_refuted"] = ancestor
            record["stopped_at"] = None
            record["stop_reason"] = None
            record["stop_note"] = None
            continue
        record["stopped_at"] = ancestor
        record["stop_reason"] = stop
        record["stop_note"] = note
        return record

    if record["stop_reason"] is None:
        record["stopped_at"] = static.design_under_study()
        record["stop_reason"] = "root-reached"
        record["stop_note"] = ("the chain reached the design under study "
                               "still refuting")
    return record


def root_context(node, static, records=None):
    try:
        _qualification_check()
        report = _root_context(node, static, records)
        _qualification_check()
        return report
    except QualificationStopped as exc:
        return {"confirmed": False, "reasons": [str(exc), "qualification incomplete"]}


def _root_context(node, static, records=None):
    """Is the counterexample at the root one about the ORIGINAL source?

    D4 promotes a source to `refuted' only when the chain reached the root
    AND the environment the source states is the environment that attempt
    ran under. That is the same question D2.4 asks, so it is the same
    check, plus this attempt's own internal consistency.
    """
    report = environment_context(node, static, records, require_source_environment=True)
    _qualification_check()
    candidate, candidate_reason = audited_refutation(node)
    if not candidate:
        report["reasons"].append(candidate_reason)
    if node.instance != static.design_under_study():
        report["reasons"].append("attempt is not at the source root")
    _qualification_check()
    report["original_source_sigma"] = {}
    report["reasons"] += correspondence_context(node, static, require_original=True,
                                                 audit_out=report["original_source_sigma"])
    report["confirmed"] = not report["reasons"]
    _qualification_check()
    ok, why, _ = source_context(node)
    if not ok:
        report["reasons"] = list(report["reasons"]) + why
        report["confirmed"] = False
    return report


def source_effect(record, root_context_confirmed):
    """What one chain does to the source's own state (SPEC-lift D4).

    A refutation that did not finish its way up supports `refuted-below'
    and nothing stronger. Promoting it to `refuted' needs the root, AND the
    original source context confirmed there.
    """
    reason = record["stop_reason"]
    if reason == "excluded-at":
        return {"source_status": "verified",
                "diagnosis": "excluded",
                "excluded_at": record["stopped_at"],
                "basis": ("the ancestor's own legal context; no single "
                          "premise is blamed without an analysis that "
                          "names it"),
                "attributed_premise": None}
    if reason == "root-reached":
        if root_context_confirmed:
            return {"source_status": "refuted", "diagnosis": None,
                    "basis": "the chain reached the root and the original "
                             "source context was confirmed there"}
        return {"source_status": "refuted-below", "diagnosis": None,
                "basis": "the chain reached the root and the original source "
                         "context was NOT confirmed, so the source is not "
                         "promoted"}
    return {"source_status": "refuted-below", "diagnosis": None,
            "basis": "the chain stopped at %s (%s), so the local refutation "
                     "supports refuted-below and nothing stronger"
                     % (record["stopped_at"], reason)}


def merge_source_states(effects, existing=None):
    """One source, several chains, and the conflict rule.

    A `verified' and a valid source-level `refuted' about the same entry is
    a `conflict'. The last row written does not win.
    """
    states = {}
    for entry, effect in effects:
        row = states.setdefault(entry, {"claims": [], "status": None})
        row["claims"].append(effect)
    for entry, row in states.items():
        claimed = {c["source_status"] for c in row["claims"]}
        if "verified" in claimed and "refuted" in claimed:
            row["status"] = "conflict"
            row["why"] = ("a qualifying ancestor proof and a valid source "
                          "counterexample are both claimed")
            continue
        for candidate in ("refuted", "verified", "refuted-below"):
            if candidate in claimed:
                row["status"] = candidate
                row["why"] = "the strongest claim on this entry"
                break
    if existing:
        for entry, prior in existing.items():
            row = states.setdefault(entry, {"claims": [], "status": prior})
            if row["status"] is None:
                row["status"] = prior
    return states


def replay_run(manifest, arm_id, roots, work_dir, cap=None,
               force_root_context=None, qualification=None):
    """Every audited refutation in this arm, replayed up its own chain."""
    budget = qualification_budget(qualification)
    out = manifest["inputs"]["out"]
    log = manifest["inputs"]["log"]
    static = static_map(log)
    jobs_dir = os.path.join(work_dir, "jobs")
    # Replay ASKS THE ANCESTOR. The design under study is an ancestor like
    # any other, so its Jobs are written (review R2); a chain that stops
    # there now stops on the ancestor's own answer.
    index = generate_jobs(manifest, out, log, jobs_dir,
                          static.design_under_study(), "keep")
    nodes = read_proof_nodes(arm_id, roots)
    source = AncestorSource(arm_id, index, jobs_dir, roots, work_dir)
    source.symeval = symeval_records(log)

    chains, refused, effects = [], [], []
    for node in nodes:
        ok, why = audited_refutation(node)
        if not ok:
            refused.append({"entry": node.entry, "instance": node.instance,
                            "attempt_id": node.attempt_id,
                            "verdict": node.verdict, "reason": why})
            continue
        chain = replay_chain(node, static, source, nodes, cap, budget)
        # THE ROOT CONTEXT IS CHECKED, never asserted. A chain that reached
        # the root promotes its source only when the attempt there ran under
        # the source's own environment (review R1).
        # The rung that refuted highest, found by REREADING its Result. The
        # record stays a document all the way through; nothing in it is a
        # live object a later json.dump would choke on.
        top_node = node if node.instance == static.design_under_study() else None
        for rung in chain["ladder"]:
            if (rung["instance"] == chain["highest_refuted"] and
                    rung.get("verdict") == "refuted" and rung.get("result_ref")):
                with open(rung["result_ref"]) as handle:
                    top_node = ProofNode(arm_id, json.load(handle),
                                         rung["result_ref"])
        if chain["stop_reason"] == "root-reached" and top_node is not None:
            chain["root_context"] = qualified_root_context(top_node, static,
                                                           source.symeval, budget)
        elif force_root_context is not None:
            chain["root_context"] = {"confirmed": force_root_context,
                                     "reasons": ["stated by the caller"],
                                     "premises": []}
        chain["source_effect"] = source_effect(
            chain, bool((chain.get("root_context") or {}).get("confirmed")))
        chains.append(chain)
        effects.append((node.entry, chain["source_effect"]))

    return {"schema": "consflow-lift-replay/1",
            "arm_id": arm_id,
            "design_under_study": static.design_under_study(),
            "cap": dict(cap or {}),
            "root_context_source": ("checked from the run's own records"
                                    if force_root_context is None
                                    else "stated by the caller"),
            "candidates": len(chains),
            "not_candidates": refused,
            "chains": chains,
            "source_states": merge_source_states(effects),
            "reused_jobs": sorted(set(source.reused)),
            "executed_jobs": sorted(set(source.executed))}


if __name__ == "__main__":
    sys.exit(main())
