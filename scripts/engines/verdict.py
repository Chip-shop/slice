"""Backend evidence -> (status token, method token, bound) -> one verdict.

SPEC-engine-adapeter-wave2 D6, closing review R8.

R8: wave 1 decided "is this method unbounded?" with `name in lowered' over a
free-text description.  Any string containing `induction' -- `bounded
induction', a new engine's prose, a log line that happens to mention it --
could therefore be promoted to `proved'.  Here each backend's output is
PARSED into a token first, and the unbounded table is a set of TOKENS.
`"bounded induction"', `"no induction"' and the bare word `"induction"' are
not in it and cannot get into it by containing something that is.

THE THREE POSITIVE VERDICTS AND WHAT EACH COSTS.

  proved          a real unbounded method finished on the exact target.
                  Asking for `mode prove', exiting 0, another stage passing
                  or the word `induction' appearing somewhere are each not
                  enough (spec 8).
  bounded-clean   a prefix was actually CHECKED with no counterexample, and
                  the bound says how far, in what unit, from which line.
                  Planning to run to depth k is not having checked to k --
                  so `last_checked_step', which yosys-smtbmc prints BEFORE
                  solving, is never a bound ("已定的事" 9).
  refuted         a real local violation of the exact target, past the
                  backend's premise audit.

Anything else is `unknown' with its reason, or an outcome with no verdict at
all.  Nothing is guessed from a word nobody parsed.
"""

import re
import os

# ---------------------------------------------------------------------------
# the audited unbounded methods, as TOKENS
# ---------------------------------------------------------------------------
#
# A token gets in here only when this adapter can point at the evidence that
# produced it. Adding one is an edit somebody reviews, not a substring that
# happens to match.
UNBOUNDED_TOKENS = frozenset((
    "temporal-induction",   # sby, mode prove through smtbmc, induction closed
    "pdr",                  # sby, [engines] abc pdr
    "k-induction",          # ebmc, proof_via `<k>-induction'
    "bdd",                  # ebmc, proof_via `BDD' (report 0.4 ran it)
))

# ebmc's proof_via strings this adapter recognises, matched WHOLE.
# `<k>-induction' is built in k_induction.cpp:356 as
# `std::to_string(no_timeframes - 1) + "-induction"', so the number is the k
# and the shape is exact (report 0.3).
EBMC_K_INDUCTION = re.compile(r"^(\d+)-induction$")
EBMC_BDD = re.compile(r"^BDD$")
EBMC_PROVED_BOUND = re.compile(r"^PROVED up to bound (\d+)$")
EBMC_REFUTED_BOUND = re.compile(r"^REFUTED up to bound (\d+)$")

# Everything else ebmc can put in proof_via. Kept verbatim in the Result and
# NOT mapped to a verdict: they are real methods this adapter has not audited
# (report 0.3).
EBMC_UNAUDITED = ("CT=", "tautology", "transition property",
                  "ranking function lemma")


class Decision(object):
    """One verdict and everything the Result needs to justify it."""

    def __init__(self, outcome, verdict=None, verdict_reason=None,
                 status_token=None, method_token=None, bound=None,
                 reason_code=None, reason_text=None):
        self.outcome = outcome
        self.verdict = verdict
        self.verdict_reason = verdict_reason
        self.status_token = status_token
        self.method_token = method_token
        self.bound = bound or {"value": None, "unit": None, "source": None}
        self.reason_code = reason_code
        self.reason_text = reason_text


def bound_of(value, unit, source):
    return {"value": value, "unit": unit, "source": source}


# ---------------------------------------------------------------------------
# sby
# ---------------------------------------------------------------------------

def _sby_stages(raw):
    return [s for s in ((raw.extra or {}).get("stage_records") or [])
            if s.get("status") != "NOT-STARTED"]


def _proving_rung(stages):
    """A prove rung that PASSED, with the evidence that it really closed.

    Four conditions, all read from the log rather than from the request:
    the rung was a prove rung, sby says PASS, `Temporal induction
    successful' appeared, and -- when the summary line arrived at all -- it
    says `pass'. A prove rung that passed on its basecase alone has not
    closed an induction.
    """
    for stage in stages:
        if stage.get("mode") != "prove" or stage.get("status") != "PASS":
            continue
        detail = stage.get("engine_detail") or {}
        engines = (stage.get("engines") or detail.get("engine") or "")
        if engines.startswith("abc pdr"):
            return stage, "pdr"
        if not engines.startswith("smtbmc"):
            continue
        if not detail.get("induction_closed"):
            continue
        if detail.get("induction") not in (None, "pass", "successful"):
            continue
        return stage, "temporal-induction"
    return None, None


def _sby_bound(stages):
    """The deepest COMPLETED prefix, with its unit and the line it came from.

    Two sources only ("已定的事" 9): a bmc rung sby marked PASS, and a prove
    rung whose basecase completed. Both mean steps 0..depth-1 were checked.
    `last_checked_step' is printed before solving and is never a bound.
    """
    best = None
    for stage in stages:
        detail = stage.get("engine_detail") or {}
        if stage.get("mode") == "bmc" and stage.get("status") == "PASS":
            candidate = bound_of(
                stage.get("depth"), "sby depth (steps 0..depth-1 checked)",
                "%s: sby status PASS on a bmc rung" % stage.get("stage"))
        elif detail.get("basecase_completed"):
            candidate = bound_of(
                stage.get("depth"), "sby depth (steps 0..depth-1 checked)",
                "%s: `returned pass for basecase' in the stage log"
                % stage.get("stage"))
        else:
            continue
        if best is None or (candidate["value"] or 0) > (best["value"] or 0):
            best = candidate
    return best


def _compiled_liveness(stage):
    reduction = stage.get("liveness_reduction")
    if not isinstance(reduction, dict):
        return False
    bits = reduction.get("state_bits")
    return (reduction.get("status") == "compiled" and
            reduction.get("schema") == "consflow-live2safety/1" and
            isinstance(bits, int) and not isinstance(bits, bool) and bits > 0 and
            isinstance(reduction.get("audit_ref"), dict) and
            bool(reduction["audit_ref"].get("path")))


def _checked_liveness_failure(stages, raw):
    failures = [stage for stage in stages if stage.get("status") == "FAIL"]
    if len(failures) != 1 or not _compiled_liveness(failures[0]):
        return False
    stage = failures[0]
    loop = stage.get("liveness_trace") or {}
    if not isinstance(loop, dict):
        return False
    start, end, bits = (loop.get(k) for k in ("loop_start", "loop_end", "state_bits"))
    if (loop.get("status") != "checked" or loop.get("kind") != "lasso" or
            any(isinstance(v, bool) or not isinstance(v, int) for v in (start, end, bits)) or
            not (0 <= start < end and bits > 0) or bits != stage["liveness_reduction"]["state_bits"]):
        return False
    audit = loop.get("audit_ref") or {}
    valid_audit = (isinstance(audit, dict) and bool(audit.get("path")) and
                   os.path.realpath(audit["path"]) ==
                   os.path.realpath(stage["liveness_reduction"]["audit_ref"]["path"]))
    if not valid_audit:
        return False
    trace = loop.get("trace")
    if isinstance(trace, dict):
        trace = trace.get("path")
    return bool(trace) and any(os.path.realpath(r.get("path") or "") == os.path.realpath(trace) for r in raw.trace_paths)


def decide_sby(raw, engine_name):
    stages = _sby_stages(raw)
    decision = _decide_sby(raw, engine_name)
    if not any("liveness_reduction" in stage for stage in stages):
        return decision
    if decision.outcome != "completed":
        return decision
    if decision.verdict == "proved":
        stage, token = _proving_rung(stages)
        if stage is not None and token in UNBOUNDED_TOKENS and _compiled_liveness(stage):
            return decision
    elif decision.verdict == "refuted" and _checked_liveness_failure(stages, raw):
        decision.bound = {"value": None, "unit": None, "source": None}
        return decision
    return Decision("completed", "unknown", status_token=raw.status,
                    verdict_reason="inconclusive", reason_text="liveness requires an audited unbounded reduction proof or checked full-state lasso; bounded recurrence prefix is not a source-property bound")


def _decide_sby(raw, engine_name):
    stages = _sby_stages(raw)
    status = raw.status

    if status == "proved-by-induction":
        stage, token = _proving_rung(stages)
        if token in UNBOUNDED_TOKENS:
            return Decision("completed", "proved",
                            status_token=status, method_token=token,
                            bound=None)
        # sby said the words and the log does not carry the evidence for
        # them. Fail closed on the METHOD, and fall through to whatever
        # completed prefix there is.
        found = _sby_bound(stages)
        if found:
            return Decision("completed", "bounded-clean",
                            verdict_reason="no unbounded method was confirmed "
                                           "in the log",
                            status_token=status,
                            method_token=token or "unconfirmed", bound=found)
        return Decision("completed", "unknown",
                        verdict_reason="no unbounded method was confirmed and "
                                       "no completed prefix is in the log",
                        status_token=status, method_token=token)

    if status.startswith("bounded-clean-to-K="):
        found = _sby_bound(stages)
        if found is None:
            # The helper's summary says bounded-clean and no rung record
            # backs it. Report what is there, not the number in the word.
            return Decision("completed", "unknown",
                            verdict_reason="no completed prefix in the log",
                            status_token=status, method_token=None)
        return Decision("completed", "bounded-clean", status_token=status,
                        method_token=None, bound=found)

    if status == "refuted":
        return Decision("completed", "refuted", status_token=status,
                        method_token=None, bound=_sby_bound(stages))

    if status in ("refuted-unaudited", "DROPPED-PREMISE"):
        return Decision("completed", "unknown",
                        verdict_reason="inconclusive", status_token=status,
                        reason_text=raw.detail or None)

    if status in ("timeout", "adapter-timeout"):
        # A TIMEOUT WITH NO COMPLETED PREFIX IS UNKNOWN. Not bounded-clean to
        # the last step the log mentions: that step was attempted, not
        # finished (review R8's other half, "已定的事" 9).
        found = _sby_bound(stages)
        if found:
            return Decision("completed", "bounded-clean",
                            verdict_reason="the budget ran out after this "
                                           "prefix was checked",
                            status_token=status, bound=found)
        return Decision("completed", "unknown", verdict_reason="timeout",
                        status_token=status,
                        reason_text="no completed prefix in the log")

    if status == "unknown-after-escalation":
        found = _sby_bound(stages)
        if found:
            return Decision("completed", "bounded-clean",
                            verdict_reason="the ladder did not decide beyond "
                                           "this prefix",
                            status_token=status, bound=found)
        return Decision("completed", "unknown", verdict_reason="inconclusive",
                        status_token=status)

    return _shared_non_verdict(status, raw)


# ---------------------------------------------------------------------------
# ebmc
# ---------------------------------------------------------------------------

def decide_ebmc(raw, engine_name):
    status = raw.status
    via = (raw.extra or {}).get("method")
    rendered = raw.detail or ""

    if status == "PROVED":
        if not via:
            # CHANGED FROM WAVE 1, deliberately ("已定的事" 8). A proof with
            # no method named used to fall back to bounded-clean, which
            # asserts a checked prefix nobody reported. It is unknown.
            return Decision("completed", "unknown",
                            verdict_reason="no method reported",
                            status_token=status, method_token=None)
        match = EBMC_K_INDUCTION.match(via)
        if match:
            return Decision("completed", "proved", status_token=status,
                            method_token="k-induction",
                            reason_text="proof_via %r, k=%s" % (via,
                                                               match.group(1)))
        if EBMC_BDD.match(via):
            return Decision("completed", "proved", status_token=status,
                            method_token="bdd")
        if any(via.startswith(prefix) for prefix in EBMC_UNAUDITED):
            return Decision("completed", "unknown",
                            verdict_reason="method not in the audited table",
                            status_token=status, method_token=via)
        return Decision("completed", "unknown",
                        verdict_reason="method not in the audited table",
                        status_token=status, method_token=via)

    if status == "PROVED_WITH_BOUND":
        match = EBMC_PROVED_BOUND.match(rendered.strip())
        if match is None:
            # `PROVED up to bound' with no number is not a bound.
            return Decision("completed", "unknown",
                            verdict_reason="a bounded proof with no bound in "
                                           "it", status_token=status,
                            method_token=via)
        return Decision("completed", "bounded-clean", status_token=status,
                        method_token=via,
                        bound=bound_of(int(match.group(1)), "ebmc timeframes",
                                       "ebmc status %r" % rendered.strip()))

    if status in ("REFUTED", "REFUTED_WITH_BOUND"):
        found = None
        match = EBMC_REFUTED_BOUND.match(rendered.strip())
        if match:
            found = bound_of(int(match.group(1)), "ebmc timeframes",
                             "ebmc status %r" % rendered.strip())
        return Decision("completed", "refuted", status_token=status,
                        method_token=via, bound=found)

    if status in ("INCONCLUSIVE", "UNKNOWN", "DROPPED"):
        return Decision("completed", "unknown", verdict_reason="inconclusive",
                        status_token=status, method_token=via,
                        reason_text=rendered or None)

    if status == "adapter-timeout":
        return Decision("completed", "unknown", verdict_reason="timeout",
                        status_token=status, method_token=via,
                        reason_text="no completed prefix was reported")

    if status == "UNSUPPORTED":
        return Decision("unsupported", status_token=status,
                        reason_code="engine-unsupported", reason_text=rendered)

    if status == "ASSUMED":
        # The target came back as a premise of itself. That is an error, not
        # a proof and not an unknown.
        return Decision("error", status_token=status,
                        reason_code="target-assumed",
                        reason_text="the engine reports the target as an "
                                    "ASSUMPTION, not an obligation: %s"
                                    % rendered)

    if status == "DISABLED":
        return Decision("not-run", status_token=status,
                        reason_code="engine-disabled", reason_text=rendered)

    return _shared_non_verdict(status, raw)


# ---------------------------------------------------------------------------

def _shared_non_verdict(status, raw):
    """The words that are never a judgment, whichever backend said them."""
    table = {
        "refused-by-translator": ("unsupported", "translator-refused"),
        "unsupported-solver": ("unsupported", "solver-unsupported"),
        "blocked": ("error", "engine-blocked"),
        "not-run": ("not-run", "engine-not-run"),
        "adapter-error": ("error", "engine-failed"),
        "no-verdict": ("error", "no-verdict-emitted"),
        "FAILURE": ("error", "engine-failure"),
    }
    row = table.get(status)
    if row is None:
        # An unrecognised word is kept verbatim and decides nothing.
        return Decision("error", status_token=status,
                        reason_code="unrecognised-status",
                        reason_text="the backend reported %r, which is not in "
                                    "this adapter's table" % status)
    # The ENGINE'S OWN PROSE first: `adapter_status' is the driver's note on
    # how the call went, and on a refusal it often just says `ok' -- which
    # tells a reader nothing about what was refused or why.
    return Decision(row[0], status_token=status, reason_code=row[1],
                    reason_text=raw.detail or raw.adapter_status or None)


DECIDERS = {"sby": decide_sby, "ebmc": decide_ebmc, "fake": decide_sby}


def decide(engine_name, raw):
    return DECIDERS[engine_name](raw, engine_name)


def apply_audit(decision, raw):
    """A refutation stands on its premise audit, or it is not published.

    The engine's own words stay in `evidence'; what is withheld is the
    published verdict. "Nobody checked" and "the check failed" are the same
    evidence here, and absence is the untrusted case by construction.
    """
    if decision.verdict != "refuted":
        return decision, None
    audit = raw.premise_audit or {"checked": False, "outcome": None}
    if audit.get("checked") and audit.get("outcome") == "all-premises-hold":
        return decision, None
    decision.verdict = "unknown"
    decision.verdict_reason = "inconclusive"
    return decision, ("counterexample not published: premise audit %s"
                      % (audit.get("outcome") or "absent"))


def apply_deadline(decision, budget, raw):
    """Evidence that arrived after the configured limit is not budget-internal.

    Only meaningful when a total limit was configured. With none, the
    comparison does not apply and the field is null -- there is no default
    "a result after 60 seconds does not count" (spec 6.1).
    """
    if budget.deadline is None:
        return decision, None
    late = budget.expired()
    if not late or decision.verdict is None:
        return decision, late if budget.deadline is not None else None
    if decision.verdict in ("proved", "refuted", "bounded-clean"):
        decision.verdict = "unknown"
        decision.verdict_reason = "result arrived after the budget"
    return decision, True
