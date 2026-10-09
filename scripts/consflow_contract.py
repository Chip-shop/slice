#!/usr/bin/env python3
"""The one contract: consflow-job/2, consflow-result/2, consflow-trace/2.

SPEC-engine-adapeter-wave2 D1 and D2.  The generator, the adapter entry and
the checks all import THIS module.  A repository where the generator validates
one thing and the runner believes another has no contract at all, only two
opinions -- so the field tables, the canonical form, the identity rule, the
attempt directory and the input snapshot live here and nowhere else.

There is no jsonschema in this environment (Python 3.9, S0(6)), so the field
tables below ARE the schema: a list of `(path, kind, nullable, options)' per
document, from which the validator derives both the required keys and the
permitted ones.  A key that is not in the table is an error, not a field
somebody may add quietly -- spec §2, "未知版本、错拼字段和不支持的配置不能被
静默忽略".

TWO IDENTITIES, TWO USES (spec §3.2, review R3).

    job_id      the full SHA256 of the canonical JSON of everything in the
                Job except job_id itself.  It answers "which problem is
                this?".  Change the solver, a premise, a design file's
                contents or the budget and it changes.  The output root does
                not change it.
    attempt_id  a fresh identifier for THIS execution, even when the Job is
                byte-identical.  It answers "which run was that?".  It is
                never part of job_id.

`work_dir' is gone.  The caller says where output goes (`run --job F --out
ROOT'), the adapter creates `ROOT/attempts/<attempt_id>/' exclusively, and a
re-run cannot land on an earlier run's evidence.

INPUTS ARE SNAPSHOTTED, NOT REFERENCED (spec §3.2 last paragraph).  Every
compile input is copied once into `ROOT/inputs/<sha256>/<basename>' and the
copied bytes are hashed again before publication.  Attempts share those
entries and the backends are pointed at an execution view built from them, so
that editing the source tree during a run cannot change what was checked.
The content-addressed basename is storage, NOT a logical path: the execution
view rebuilds the original relative layout so that includes resolve the way
`frontend.include_order' says they do.
"""

import errno
import hashlib
import json
import math
import os
import re
import time

JOB_SCHEMA = "consflow-job/2"
RESULT_SCHEMA = "consflow-result/2"
TRACE_SCHEMA = "consflow-trace/2"
INDEX_SCHEMA = "consflow-job-index/2"
LIFT_SCHEMA = "consflow-lift/1"

# The wave 1 names, kept only so that a caller handing us one gets told what
# it is holding rather than a KeyError six frames down.
LEGACY_SCHEMAS = ("consflow-job/1", "consflow-result/1", "consflow-trace/1")

OUTCOMES = ("completed", "unsupported", "error", "not-run")
VERDICTS = ("proved", "refuted", "bounded-clean", "unknown")
ENGINES = ("sby", "ebmc", "fake")
STAGE_MODES = ("prove", "bmc")
INPUT_ROLES = ("design", "harness", "product", "include")
# `lifted-guarantee' is a premise this tool PROVED somewhere else and carried
# up: a completed local proof of Q at a child, restated over the parent's own
# signals and inserted into a variant of the parent's product. It is a
# compatible extension -- the two older kinds keep their meaning exactly, and
# a consumer that does not know this one refuses it rather than guessing
# (SPEC-lift D3).
PREMISE_KINDS = ("derived", "transported-assume", "lifted-guarantee", "environment-relation", "design-binding")

# THE FOUR-WAY DISTINCTIONS spec §3.1 asks for. "Not provided" is not the
# same fact as "explicitly none", and neither is "this generator could not
# determine it". A missing field must never be filled in with a stronger
# assumption, so each of these states has its own word.
CLOCK_EDGES = ("posedge", "negedge", "not-provided", "undetermined")
CLOCK_MODELS = ("single-declared-clock", "multiple-declared-clocks",
                "not-provided", "undetermined")
RESET_KINDS = ("reset-contract", "none", "not-provided", "unsupported",
               "undetermined")
INITIAL_STATES = ("reset-asserted-at-0", "unconstrained", "undetermined")


class ContractError(Exception):
    """Raised only when the contract cannot be applied at all."""


# ---------------------------------------------------------------------------
# the field tables
# ---------------------------------------------------------------------------
#
# (path, kind, nullable, options)
#
#   path      dotted; intermediate segments are objects, required and not
#             nullable unless they carry a row of their own.
#   kind      str | int | number | bool | object | array
#   nullable  may the value be JSON null
#   options   enum, hex_len, nonempty, positive, min_len, item_kind, items
#             (a nested table for array-of-object), shape (a fixed-length
#             array), value_kind (for a free-form object's values), free
#             (an object whose keys are data, not schema)

def f(path, kind, nullable=False, **options):
    return (path, kind, nullable, options)


INPUT_FIELDS = [
    f("role", "str", enum=INPUT_ROLES),
    f("path", "str", nonempty=True),
    f("sha256", "str", hex_len=64),
    # Only an `include' input has one, and it names the entry of
    # frontend.include_order that the file was found under.
    f("include_dir_index", "int", True, minimum=0),
]

# WHERE A PREMISE APPLIES. `named-by-target' is one this target's own
# `// premises:' line transported here; `compiled-with-product' is one the
# backends compile alongside it anyway, because sby emits every assume block
# in the file and ebmc is given the whole product. Both are in force, and
# they are not the same environment claim (review B1-1).
PREMISE_SCOPES = ("named-by-target", "compiled-with-product",
                  "derived-from-design", "named-but-absent")

# What a lifted guarantee has to look like before anything compiles it. The
# scope is fixed because the variant inserts it alongside the product's own
# assumes; the status is fixed because a guarantee that was not proved is not
# a guarantee; and `evidence_ref' has to name the immutable record saying
# WHICH proof it stands on (SPEC-lift D3).
LIFTED_SCOPE = "compiled-with-product"
LIFTED_STATUS = "proved"
LIFTED_REF = re.compile(r"^lift:[0-9a-f]{64}$")

PREMISE_FIELDS = [
    f("label", "str", True),
    f("text", "str", True),
    f("kind", "str", enum=PREMISE_KINDS),
    f("scope", "str", enum=PREMISE_SCOPES),
    f("source_entry", "str", True),
    f("route", "str", True),
    f("arrival", "str", True),
    # The premise's OWN sampling, which the target's setup does not
    # represent: an assume on the same clock may be written on the other
    # edge (review B1-2).
    f("clock", "str", True),
    f("clock_edge", "str", True),
    # COPIED from the run, never this module's judgment (see consflow_jobs).
    f("discharge_status", "str", True),
    f("evidence_ref", "str", True),
]

JOB_FIELDS = [
    f("schema", "str", enum=(JOB_SCHEMA,)),
    f("job_id", "str", hex_len=64),

    f("target.source_entry", "str", nonempty=True),
    f("target.instance", "str", nonempty=True),
    f("target.label", "str", nonempty=True),
    f("target.module", "str", nonempty=True),
    f("target.top", "str", nonempty=True),
    f("target.sentence", "str", nonempty=True),
    f("target.sentence_sha256", "str", hex_len=64),

    f("inputs", "array", items=INPUT_FIELDS, min_len=1),

    f("frontend.include_order", "array", item_kind="str"),
    f("frontend.defines", "object", value_kind="str", free=True),
    f("frontend.systemverilog", "bool"),

    f("premises", "array", items=PREMISE_FIELDS),

    f("setup.clock", "str", True),
    f("setup.clock_edge", "str", enum=CLOCK_EDGES),
    f("setup.clock_model", "str", enum=CLOCK_MODELS),
    f("setup.reset.kind", "str", enum=RESET_KINDS),
    f("setup.reset.source_entry", "str", True),
    f("setup.reset.initial_state", "str", enum=INITIAL_STATES),
    f("setup.reset.text", "str", True),

    f("engine.name", "str", enum=ENGINES),
    # Explicit, always: "已定的事" 10. A null method is not a request for the
    # default, it is a Job that does not say what to run.
    f("engine.method", "str", nonempty=True),
    # null means THIS METHOD TAKES NO SOLVER (abc pdr, aig), never "pick one".
    f("engine.solver", "str", True),
    f("engine.ladder", "array", min_len=1, shape=[
        ("name", "str", False, {"nonempty": True}),
        ("mode", "str", False, {"enum": STAGE_MODES}),
        ("depth", "int", False, {"positive": True}),
        # The stage cap is independent of the total budget (spec §6.1).
        ("cap_s", "number", True, {"positive": True}),
    ]),
    # PRESENT ALWAYS. null = no total limit; a finite positive number = the
    # one deadline. 0, negative, NaN, Infinity and the wrong type are all
    # invalid (spec §4).
    f("engine.timeout_s", "number", True, positive=True),
    f("engine.memory_gb", "number", True, positive=True),

    f("provenance.veval_binary_sha256", "str", True, hex_len=64),
    f("provenance.effective_config.path", "str", True),
    f("provenance.effective_config.sha256", "str", True, hex_len=64),
    f("provenance.generator", "str", nonempty=True),
    f("provenance.defaults_applied", "array", item_kind="str"),
]

VERIFIED_INPUT_FIELDS = [
    f("role", "str", enum=INPUT_ROLES),
    f("original_path", "str", nonempty=True),
    f("execution_path", "str", nonempty=True),
    f("snapshot_path", "str", nonempty=True),
    f("sha256", "str", hex_len=64),
]

RESULT_FIELDS = [
    f("schema", "str", enum=(RESULT_SCHEMA,)),

    # job_id is null exactly while no lawful content identity was established
    # (spec §4). attempt_id and the request reference are always there.
    f("identity.job_id", "str", True, hex_len=64),
    f("identity.job_id_short", "str", True),
    f("identity.attempt_id", "str", nonempty=True),
    f("request.path", "str", nonempty=True),
    f("request.sha256", "str", True, hex_len=64),
    f("verified_inputs", "array", True, items=VERIFIED_INPUT_FIELDS),

    f("target", "object", True, free=True),
    # WHAT THE COMPILED PRODUCT ITSELF SAYS, verified against the Job before
    # any backend started (review R9). null only when no product was ever
    # read -- a request refused before the snapshot, say.
    f("product", "object", True, free=True),
    f("premises", "array", True, free_items=True),
    f("config.requested", "object", True, free=True),
    f("config.effective", "object", True, free=True),
    f("config.defaults_applied", "array", True, item_kind="str"),

    f("toolchain.paths", "object", free=True),
    f("toolchain.versions", "object", free=True),
    f("toolchain.sha256", "object", free=True),
    f("toolchain.commands", "array", free_items=True),
    f("toolchain.path_prefix", "str", True),

    f("outcome", "str", enum=OUTCOMES),
    f("verdict", "str", True, enum=VERDICTS),
    f("verdict_reason", "str", True),
    f("reason.code", "str", True),
    f("reason.text", "str", True),

    f("evidence.status_token", "str", True),
    f("evidence.method_token", "str", True),
    f("evidence.raw_status", "str", True),
    f("evidence.raw_detail", "str", True),
    f("evidence.bound.value", "int", True),
    f("evidence.bound.unit", "str", True),
    f("evidence.bound.source", "str", True),
    # null = no total budget was configured, so the comparison does not apply
    # (spec §6.1). It is not the same as false.
    f("evidence.after_deadline", "bool", True),

    f("timing.started_utc", "str", nonempty=True),
    f("timing.finished_utc", "str", nonempty=True),
    f("timing.t0_monotonic", "number"),
    f("timing.budget_s", "number", True, positive=True),
    f("timing.elapsed_s", "number"),
    f("timing.phases", "object", free=True),
    f("timing.stages", "array", free_items=True),
    f("timing.cleanup.s", "number", True),
    f("timing.cleanup.status", "str", nonempty=True),
    f("timing.cleanup.reaped", "array", True, free_items=True),
    f("timing.overrun.seconds", "number", True),
    f("timing.overrun.reason", "str", True),

    f("limits.memory_bytes.requested", "int", True),
    f("limits.memory_bytes.applied", "str", nonempty=True),
    f("limits.memory_bytes.error", "str", True),
    f("limits.wall_s", "number", True),

    # A measurement that failed says so. It never writes 0 (spec §7).
    f("resources.peak_memory.value_kb", "int", True),
    f("resources.peak_memory.measure", "str", nonempty=True),
    f("resources.peak_memory.source", "str", True),
    f("resources.peak_memory.time_file", "str", True),
    f("resources.peak_memory.status", "str", nonempty=True),
    f("resources.tree_rss.status", "str", nonempty=True),

    f("raw.record", "str", True),
    f("raw.logs", "array", item_kind="str"),

    f("trace.raw", "array", free_items=True),
    f("trace.normalized", "str", True),
    f("trace.status", "str", nonempty=True),
    f("trace.liftable", "bool", True),
    f("trace.reason", "str", True),

    f("attempt_dir", "str", nonempty=True),
]

SIGNAL_FIELDS = [
    f("engine_name", "str", nonempty=True),
    f("engine_id", "str", True),
    f("local_name", "str", True),
    f("hierarchy", "array", True, item_kind="str"),
    f("width", "int", True, minimum=1),
    f("scalar", "bool"),
    # null with `scalar: true' is complete; null on a vector is a gap and is
    # listed in unrecovered. A width is never turned into `[width-1:0]'.
    f("declared_range", "object", True),
    f("declared_range.msb", "int"),
    f("declared_range.lsb", "int"),
    f("declared_range.source", "str", nonempty=True),
    f("original_type", "str", True),
    f("value_encoding", "str", nonempty=True),
    f("role", "str", nonempty=True),
    f("role_source", "str", True),
]

STEP_FIELDS = [
    f("step", "int", minimum=0),
    f("engine_time", "number", True),
    f("values", "object", free=True, value_kind="str"),
]

UNRECOVERED_FIELDS = [
    f("what", "str", nonempty=True),
    f("which", "str", True),
    f("step", "int", True),
    f("reason", "str", nonempty=True),
]

TRACE_FIELDS = [
    f("schema", "str", enum=(TRACE_SCHEMA,)),
    f("job_id", "str", hex_len=64),
    f("attempt_id", "str", nonempty=True),
    f("target", "object", free=True),

    f("source.format", "str", nonempty=True),
    f("source.path", "str", nonempty=True),
    f("source.sha256", "str", True, hex_len=64),

    f("signals", "array", items=SIGNAL_FIELDS),
    f("steps", "array", items=STEP_FIELDS),

    f("context.premises", "array", True, free_items=True),
    f("context.reset", "object", True, free=True),
    f("context.initial_state", "str", True),
    f("context.clock", "str", True),
    f("context.clock_edge", "str", True),
    f("context.clock_model", "str", True),

    # The plan writes this as `sampling{...} | "unknown"'. A union of an
    # object and a string cannot be validated field by field, so the state
    # lives in a field: status `unknown' with relation null carries exactly
    # the same fact and is checkable. Reported in §1 of the report.
    f("sampling.status", "str", enum=("established", "unknown")),
    f("sampling.relation", "str", True),
    f("sampling.rule", "str", True),
    f("sampling.tool_version", "str", True),
    f("sampling.evidence", "object", True, free=True),

    f("unrecovered", "array", items=UNRECOVERED_FIELDS),
    f("liftable", "bool"),
    f("liftable_conditions", "object", free=True),
]


# ---------------------------------------------------------------------------
# the validator
# ---------------------------------------------------------------------------

def _err(path, reason):
    return {"path": path, "reason": reason}


def _join(prefix, key):
    return "%s.%s" % (prefix, key) if prefix else str(key)


def _typename(value):
    if value is None:
        return "null"
    return {bool: "bool", int: "int", float: "number", str: "str",
            list: "array", dict: "object"}.get(type(value), type(value).__name__)


def _tree(table):
    root = {"spec": None, "children": {}}
    for path, kind, nullable, options in table:
        node = root
        for part in path.split("."):
            node = node["children"].setdefault(part,
                                               {"spec": None, "children": {}})
        node["spec"] = (kind, nullable, options)
    return root


def _check_scalar(kind, value, path, options, errors):
    if kind == "bool":
        if not isinstance(value, bool):
            errors.append(_err(path, "expected bool, found %s" % _typename(value)))
        return
    if kind == "int":
        if isinstance(value, bool) or not isinstance(value, int):
            errors.append(_err(path, "expected int, found %s" % _typename(value)))
            return
    elif kind == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            errors.append(_err(path, "expected a number, found %s"
                               % _typename(value)))
            return
        if isinstance(value, float) and not math.isfinite(value):
            errors.append(_err(path, "expected a finite number, found %r" % value))
            return
    elif kind == "str":
        if not isinstance(value, str):
            errors.append(_err(path, "expected str, found %s" % _typename(value)))
            return
    if options.get("positive") and value <= 0:
        errors.append(_err(path, "must be a positive number, found %r" % value))
    if "minimum" in options and value < options["minimum"]:
        errors.append(_err(path, "must be >= %r, found %r"
                           % (options["minimum"], value)))
    if options.get("nonempty") and not value.strip():
        errors.append(_err(path, "must not be empty"))
    if "enum" in options and value not in options["enum"]:
        errors.append(_err(path, "must be one of %s, found %r"
                           % (", ".join(map(repr, options["enum"])), value)))
    if "hex_len" in options:
        want = options["hex_len"]
        ok = (len(value) == want and
              all(c in "0123456789abcdef" for c in value))
        if not ok:
            errors.append(_err(path, "must be %d lowercase hex digits" % want))


def _check_array(node, value, path, options, errors):
    if not isinstance(value, list):
        errors.append(_err(path, "expected an array, found %s" % _typename(value)))
        return
    if len(value) < options.get("min_len", 0):
        errors.append(_err(path, "must have at least %d entr%s, found %d"
                           % (options["min_len"],
                              "y" if options["min_len"] == 1 else "ies",
                              len(value))))
    if options.get("free_items"):
        return
    shape = options.get("shape")
    items = options.get("items")
    item_kind = options.get("item_kind")
    for index, element in enumerate(value):
        here = "%s[%d]" % (path, index)
        if shape is not None:
            if not isinstance(element, list):
                errors.append(_err(here, "expected an array of %d, found %s"
                                   % (len(shape), _typename(element))))
                continue
            if len(element) != len(shape):
                errors.append(_err(here, "expected %d entries (%s), found %d"
                                   % (len(shape),
                                      ", ".join(n for n, _, _, _ in shape),
                                      len(element))))
                continue
            for slot, (name, kind, nullable, opts) in enumerate(shape):
                slot_path = "%s.%s" % (here, name)
                if element[slot] is None:
                    if not nullable:
                        errors.append(_err(slot_path, "must not be null"))
                    continue
                _check_scalar(kind, element[slot], slot_path, opts, errors)
        elif items is not None:
            _check(_tree(items), element, here, errors)
        elif item_kind is not None:
            if element is None:
                errors.append(_err(here, "must not be null"))
                continue
            _check_scalar(item_kind, element, here, {}, errors)


def _check_object(node, value, path, options, errors):
    if not isinstance(value, dict):
        errors.append(_err(path, "expected an object, found %s" % _typename(value)))
        return
    if options.get("free"):
        kind = options.get("value_kind")
        if kind:
            for key in sorted(value):
                if value[key] is None:
                    continue
                _check_scalar(kind, value[key], _join(path, key), {}, errors)
        return
    for key in sorted(value):
        if key not in node["children"]:
            errors.append(_err(_join(path, key), "field is not in the schema"))
    for key in sorted(node["children"]):
        here = _join(path, key)
        if key not in value:
            errors.append(_err(here, "required field is missing"))
            continue
        _check(node["children"][key], value[key], here, errors)


def _check(node, value, path, errors):
    if node["spec"] is None:
        _check_object(node, value, path, {}, errors)
        return
    kind, nullable, options = node["spec"]
    if value is None:
        if not nullable:
            errors.append(_err(path, "must not be null"))
        return
    if kind == "object":
        _check_object(node, value, path, options, errors)
    elif kind == "array":
        _check_array(node, value, path, options, errors)
    else:
        _check_scalar(kind, value, path, options, errors)


JOB_TREE = _tree(JOB_FIELDS)
RESULT_TREE = _tree(RESULT_FIELDS)
TRACE_TREE = _tree(TRACE_FIELDS)


# ---------------------------------------------------------------------------
# consflow-lift/1: the experiment ledger
# ---------------------------------------------------------------------------
#
# The ledger is the thing a reader, a resume and a `tables' view all consume,
# so it gets the same treatment as a Job: a checkable field table and one
# entry point, shared by whoever writes it and whoever reads it (review R3).

LIFT_SOURCE_STATES = ("verified", "refuted", "refuted-below", "unknown",
                      "not-generated", "conflict")
LIFT_ARM_ROLES = ("workflow", "direct", "reuse-control", "reuse-treatment")
LIFT_SCOPES = ("full", "ready-products")
LIFT_EVENTS = ("t_first_local", "t_first_proof_lift", "t_first_guarantee",
               "t_first_replay", "t_source", "t_direct")
LIFT_WORK_STATES = ("pending", "running", "done", "reconnected", "skipped",
                    "interrupted", "failed")

LIFT_ARM_FIELDS = [
    f("arm_id", "str", nonempty=True),
    f("role", "str", enum=LIFT_ARM_ROLES),
    f("measurement_scope", "str", enum=LIFT_SCOPES),
    f("input_ready", "object", True, free=True),
    f("epochs", "array", True, free_items=True),
    f("policy", "object", True, free=True),
    f("totals", "object", True, free=True),
    f("events", "object", free=True),
    f("input_ready_monotonic", "number", True),
    f("stages", "object", True, free=True),
    # What this arm prepared and what it replayed. Both are lists of records
    # whose own shape is checked where they are written; here the ledger
    # only says the arm is allowed to carry them.
    f("guarantees", "array", True, free_items=True),
    f("replay", "object", True, free=True),
]

LIFT_WORK_FIELDS = [
    f("work_id", "str", nonempty=True),
    f("arm_id", "str", nonempty=True),
    f("job_id", "str", hex_len=64),
    f("obligation", "object", free=True),
    f("purposes", "array", item_kind="str", min_len=1),
    f("job_path", "str", True),
    f("state", "str", enum=LIFT_WORK_STATES),
    f("attempts", "array", item_kind="str"),
    f("note", "str", True),
]

LIFT_ATTEMPT_FIELDS = [
    f("attempt_id", "str", nonempty=True),
    f("arm_id", "str", nonempty=True),
    f("job_id", "str", hex_len=64),
    f("result_ref", "str", nonempty=True),
    f("outcome", "str", enum=OUTCOMES),
    f("verdict", "str", True, enum=VERDICTS),
    f("work_id", "str", True),
    f("elapsed_s", "number", True),
    f("wall_s", "number", True),
    f("epoch", "int", True),
    # A folded ledger keeps what the attempt was and what it stood on; a
    # runner's ledger keeps the work item and the clock. Both are the same
    # row and neither field set is required of the other.
    f("method", "str", True),
    f("engine", "str", True),
    f("input_hashes", "array", True, item_kind="str"),
    f("premises", "array", True, free_items=True),
]

LIFT_FIELDS = [
    f("schema", "str", enum=(LIFT_SCHEMA,)),
    f("run.id", "str", nonempty=True),
    f("run.manifest", "str", True),
    f("run.log", "str", True),
    f("run.attempt_roots", "array", True, item_kind="str"),
    f("run.design_under_study", "str", True),
    f("run.output_root", "str", True),
    f("run.versions", "object", True, free=True),
    f("arms", "array", items=LIFT_ARM_FIELDS),
    f("work_items", "array", items=LIFT_WORK_FIELDS),
    f("attempts", "array", free_items=True),
    f("proof_nodes", "array", free_items=True),
    f("guarantee_records", "array", free_items=True),
    f("properties", "array", free_items=True),
    f("events", "object", free=True),
    f("history", "object", True, free=True),
    f("totals", "object", True, free=True),
]

LIFT_TREE = _tree(LIFT_FIELDS)


def _schema_of(document):
    return document.get("schema") if isinstance(document, dict) else None


def _version_error(document, want):
    """An unknown or legacy version is one clear error, not a field storm."""
    found = _schema_of(document)
    if found == want:
        return None
    if not isinstance(document, dict):
        return [_err("", "expected an object, found %s" % _typename(document))]
    if found in LEGACY_SCHEMAS:
        return [_err("schema", "%r is a wave 1 contract; this adapter runs %r. "
                               "Regenerate the request, a /1 document is not a "
                               "/2 document with a new name." % (found, want))]
    return [_err("schema", "unknown contract version %r, expected %r"
                 % (found, want))]


def validate_job(job):
    """[] when the Job satisfies consflow-job/2, else a list of errors.

    Shape first, then the cross-field invariants that no per-field rule can
    express. This does NOT check job_id against the content: identity is a
    separate step so that the caller can report "the file is malformed" and
    "the file was edited after it was fingerprinted" as different facts.
    """
    bad = _version_error(job, JOB_SCHEMA)
    if bad:
        return bad
    errors = []
    _check(JOB_TREE, job, "", errors)
    if errors:
        return errors
    return _job_invariants(job)


def _job_invariants(job):
    errors = []
    setup = job["setup"]
    if setup["clock"] is None and setup["clock_edge"] in ("posedge", "negedge"):
        errors.append(_err("setup.clock",
                           "must name a clock when clock_edge is %r"
                           % setup["clock_edge"]))
    if setup["clock"] is not None and setup["clock_edge"] == "not-provided":
        errors.append(_err("setup.clock_edge",
                           "says not-provided while setup.clock names %r"
                           % setup["clock"]))
    if setup["reset"]["kind"] == "reset-contract" and not setup["reset"]["text"]:
        errors.append(_err("setup.reset.text",
                           "a reset-contract must carry the stated text"))

    # THE INCLUDE SEARCH ORDER IS PART OF THE QUESTION (review R11). A
    # relative or `..' directory means whatever the adapter's working
    # directory happened to be, so the same Job would compile a different
    # set of headers depending on where it was run from. It is refused
    # here, before canonicalization, rather than quietly rewritten later.
    order = job["frontend"]["include_order"]
    for index, directory in enumerate(order):
        here = "frontend.include_order[%d]" % index
        if not os.path.isabs(directory):
            errors.append(_err(here, "must be an absolute path; %r depends "
                                     "on the caller's working directory"
                               % directory))
        elif os.path.normpath(directory) != directory:
            errors.append(_err(here,
                               "must be normalized (no `.', `..' or doubled "
                               "separators): %r" % directory))
    if len(set(order)) != len(order):
        errors.append(_err("frontend.include_order",
                           "the search order must not repeat a directory: %s"
                           % ", ".join(order)))

    roles = {}
    for index, entry in enumerate(job["inputs"]):
        roles[entry["role"]] = roles.get(entry["role"], 0) + 1
        here = "inputs[%d]" % index
        if not os.path.isabs(entry["path"]):
            errors.append(_err(here + ".path", "must be an absolute path"))
        elif os.path.normpath(entry["path"]) != entry["path"]:
            errors.append(_err(here + ".path",
                               "must be normalized (no `.', `..' or doubled "
                               "separators): %r" % entry["path"]))
        index_of = entry["include_dir_index"]
        if index_of is not None:
            if entry["role"] != "include":
                errors.append(_err(here + ".include_dir_index",
                                   "only an `include' input has one"))
            elif index_of >= len(order):
                errors.append(_err(here + ".include_dir_index",
                                   "%d is past frontend.include_order (%d "
                                   "entries)" % (index_of, len(order))))
            elif os.path.isabs(entry["path"]):
                # AND THE FILE HAS TO BE WHERE IT SAYS IT IS. An index that
                # merely points at an existing row proves nothing about
                # which directory the header resolves under.
                directory = order[index_of]
                if not entry["path"].startswith(directory.rstrip(os.sep)
                                                + os.sep):
                    errors.append(_err(
                        here + ".include_dir_index",
                        "names %r, and %r is not under it"
                        % (directory, entry["path"])))
    if roles.get("product", 0) != 1:
        errors.append(_err("inputs",
                           "exactly one input has role `product', found %d"
                           % roles.get("product", 0)))

    for index, entry in enumerate(job["premises"]):
        if entry["kind"] != "lifted-guarantee":
            continue
        here = "premises[%d]" % index
        if entry["scope"] != LIFTED_SCOPE:
            errors.append(_err(here + ".scope",
                               "a lifted guarantee is compiled alongside the "
                               "product, so its scope is %r, found %r"
                               % (LIFTED_SCOPE, entry["scope"])))
        if entry["discharge_status"] != LIFTED_STATUS:
            errors.append(_err(here + ".discharge_status",
                               "a guarantee that was not proved is not a "
                               "guarantee; found %r"
                               % entry["discharge_status"]))
        if not entry["evidence_ref"] or \
                not LIFTED_REF.match(entry["evidence_ref"]):
            errors.append(_err(here + ".evidence_ref",
                               "must name the guarantee record it stands on, "
                               "as `lift:<64 hex>'; found %r"
                               % entry["evidence_ref"]))
        if not entry["source_entry"]:
            errors.append(_err(here + ".source_entry",
                               "a lifted guarantee keeps the source entry its "
                               "proof came from"))
        if not entry["text"]:
            errors.append(_err(here + ".text",
                               "a lifted guarantee has to state what it "
                               "guarantees"))

    for index, entry in enumerate(job["premises"]):
        if entry["kind"] != "environment-relation":
            continue
        here = "premises[%d]" % index
        if entry["scope"] != "compiled-with-product" or not entry["text"]:
            errors.append(_err(here, "environment relation needs a compiled sentence and scope"))
        if not re.fullmatch(r"env:[0-9a-f]{64}", entry.get("evidence_ref") or ""):
            errors.append(_err(here + ".evidence_ref", "must name env:<64 hex> relation evidence"))
        if entry["discharge_status"] not in ("checked-conditional", "assumed-conditional"):
            errors.append(_err(here + ".discharge_status", "environment context must be checked-conditional or explicitly assumed-conditional"))

    names = [rung[0] for rung in job["engine"]["ladder"]]
    if len(set(names)) != len(names):
        errors.append(_err("engine.ladder", "rung names must be distinct: %s"
                           % ", ".join(names)))
    return errors


def validate_result(result):
    bad = _version_error(result, RESULT_SCHEMA)
    if bad:
        return bad
    errors = []
    _check(RESULT_TREE, result, "", errors)
    if errors:
        return errors
    # D6: there is no schema-legal but semantically illegal combination.
    outcome, verdict = result["outcome"], result["verdict"]
    if outcome == "completed" and verdict is None:
        errors.append(_err("verdict",
                           "`completed' means a reportable logical state was "
                           "produced; it must name one"))
    if outcome != "completed" and verdict is not None:
        errors.append(_err("verdict",
                           "outcome %r carries no verdict; %r must not be "
                           "counted as a judgment" % (outcome, verdict)))
    if verdict == "bounded-clean" and result["evidence"]["bound"]["value"] is None:
        errors.append(_err("evidence.bound.value",
                           "`bounded-clean' has to say what was checked"))
    if result["identity"]["job_id"] is None and \
            result["identity"]["job_id_short"] is not None:
        errors.append(_err("identity.job_id_short",
                           "no content identity was established, so there is "
                           "no short form of one"))

    # A COMPLETED ATTEMPT MUST HAVE CHECKED WHAT IT COMPILED (review B1). An
    # outcome that reports a logical state about a product nobody verified is
    # a statement about a file this Result cannot vouch for.
    # UNCONDITIONAL (review B1-2). The first cut guarded every clause -- only
    # when a product existed, only when it had a sha, only when a snapshot
    # was recorded -- so a `completed' Result carrying nothing but
    # {"verified": true}, or no product input at all, passed the invariant
    # it was supposed to fail.
    product = result.get("product")
    snapshots = [entry["sha256"] for entry in (result["verified_inputs"] or [])
                 if entry["role"] == "product"]
    if outcome == "completed":
        if not product or product.get("verified") is not True:
            errors.append(_err("product.verified",
                               "`completed' requires a product that was "
                               "verified against the Job before the engine "
                               "started"))
        elif not product.get("sha256"):
            errors.append(_err("product.sha256",
                               "a verified product has to say WHICH product "
                               "it was"))
        if len(snapshots) != 1:
            errors.append(_err("verified_inputs",
                               "`completed' requires exactly one snapshotted "
                               "product input, found %d" % len(snapshots)))
    if product and product.get("sha256") and snapshots:
        if product["sha256"] not in snapshots:
            errors.append(_err("product.sha256",
                               "%s is not the product this attempt verified "
                               "and compiled (%s)"
                               % (product["sha256"], ", ".join(snapshots))))
    return errors


def validate_trace(document):
    bad = _version_error(document, TRACE_SCHEMA)
    if bad:
        return bad
    errors = []
    _check(TRACE_TREE, document, "", errors)
    if errors:
        return errors
    if document["sampling"]["status"] == "established" and \
            not document["sampling"]["relation"]:
        errors.append(_err("sampling.relation",
                           "an established sampling relation has to state it"))
    if document["sampling"]["status"] == "unknown" and document["liftable"]:
        errors.append(_err("liftable",
                           "no sampling relation was established, so the "
                           "trace is not consumable"))
    # Optional extension within the existing free sampling.evidence object.
    # No new required Trace/2 field is imposed on historical safety traces.
    liveness = (document["sampling"].get("evidence") or {}).get("liveness")
    if liveness is not None:
        if not isinstance(liveness, dict):
            errors.append(_err("sampling.evidence.liveness", "expected a lasso evidence object"))
        else:
            start, end, bits = (liveness.get(k) for k in ("loop_start", "loop_end", "state_bits"))
            numbers = {step["step"] for step in document["steps"]}
            typed_bounds = all(isinstance(v, int) and not isinstance(v, bool)
                               for v in (start, end, bits))
            valid_bounds = typed_bounds and 0 <= start < end and bits > 0
            checked_lasso = liveness.get("status") == "checked" and liveness.get("kind") == "lasso"
            if not checked_lasso or not valid_bounds or start not in numbers or end not in numbers:
                errors.append(_err("sampling.evidence.liveness", "invalid checked nonempty lasso bounds/state width"))
            audit = liveness.get("audit_ref")
            valid_audit = (isinstance(audit, dict) and bool(audit.get("path")) and
                           isinstance(audit.get("sha256"), str) and
                           re.fullmatch(r"[0-9a-f]{64}", audit["sha256"]) is not None)
            valid_provenance = (liveness.get("reduction_schema") == "consflow-live2safety/1" and
                                bool(liveness.get("trace")) and valid_audit)
            if not valid_provenance:
                errors.append(_err("sampling.evidence.liveness", "missing reduction/trace/audit provenance"))
        refusal = document["liftable_conditions"].get("lasso_replay_supported") or {}
        if document["liftable"] or refusal.get("ok") is not False:
            errors.append(_err("liftable", "lasso replay is unsupported; trace cannot be consumed as a finite prefix"))
    return errors


def validate_lift(document):
    """[] when the ledger satisfies consflow-lift/1, else a list of errors.

    Shape first, then the invariants no per-field rule can see: an arm
    referenced by a work item has to exist, a work item's identity is its
    arm and its Job, an attempt has to belong to a work item's Job, and a
    source status has to be one of the six D1 states.
    """
    bad = _version_error(document, LIFT_SCHEMA)
    if bad:
        return bad
    errors = []
    _check(LIFT_TREE, document, "", errors)
    if errors:
        return errors

    arms = {row["arm_id"] for row in document["arms"]}
    for row in document["arms"]:
        for name in row["events"]:
            if name not in LIFT_EVENTS:
                errors.append(_err("arms.events.%s" % name,
                                   "%r is not one of the six feedback events"
                                   % name))
        for name in LIFT_EVENTS:
            if name not in row["events"]:
                errors.append(_err("arms.events.%s" % name,
                                   "the event is absent; an event that did "
                                   "not happen is a row with its reason"))

    seen = set()
    jobs = {}
    for index, item in enumerate(document["work_items"]):
        where = "work_items[%d]" % index
        if item["arm_id"] not in arms:
            errors.append(_err(where + ".arm_id",
                               "no arm %r in this ledger" % item["arm_id"]))
        identity = (item["arm_id"], item["job_id"])
        if identity in seen:
            errors.append(_err(where,
                               "a second work item for the same arm and the "
                               "same Job; the purpose is a reference, and it "
                               "does not make a new item"))
        seen.add(identity)
        jobs[item["job_id"]] = item
        if item["state"] in ("done", "reconnected") and not item["attempts"]:
            errors.append(_err(where + ".attempts",
                               "state %r with no attempt recorded"
                               % item["state"]))

    for index, row in enumerate(document["attempts"]):
        where = "attempts[%d]" % index
        broken = []
        _check(_tree(LIFT_ATTEMPT_FIELDS), row, where, broken)
        errors += broken
        if broken:
            continue
        if row["arm_id"] not in arms:
            errors.append(_err(where + ".arm_id",
                               "no arm %r in this ledger" % row["arm_id"]))
        # A RUN CLAIMS ITS WORK; A FOLD HAS NONE. With work items present,
        # every attempt has to belong to one of them: an attempt nobody
        # asked for is the thing this rule exists to catch. A fold reads
        # Results off disk and declares no work, and it is not that case.
        if jobs and row["job_id"] not in jobs:
            errors.append(_err(where + ".job_id",
                               "this attempt answers a Job no work item "
                               "claims"))

    for index, prop in enumerate(document["properties"]):
        where = "properties[%d]" % index
        for arm in prop.get("arms") or []:
            status = (arm.get("source") or {}).get("status")
            if status not in LIFT_SOURCE_STATES:
                errors.append(_err(where + ".arms.source.status",
                                   "%r is not one of the six source states"
                                   % status))
    return errors


def describe(errors, limit=12):
    """Errors as lines, for a message a human reads once and understands."""
    lines = ["  %s: %s" % (e["path"] or "<document>", e["reason"])
             for e in errors[:limit]]
    if len(errors) > limit:
        lines.append("  ... and %d more" % (len(errors) - limit))
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# identity
# ---------------------------------------------------------------------------

def canonical(job):
    """The bytes job_id is taken over: everything except job_id itself.

    Object keys sorted, array order KEPT (a ladder is a sequence and an
    include order is a search order), no whitespace, UTF-8 as written.
    """
    body = {key: value for key, value in job.items() if key != "job_id"}
    return json.dumps(body, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False).encode("utf-8")


def job_id(job):
    return hashlib.sha256(canonical(job)).hexdigest()


def short_id(identity):
    """Twelve digits, FOR DISPLAY. Comparisons use the full digest."""
    return identity[:12] if identity else None


def sha256_bytes(data):
    return hashlib.sha256(data).hexdigest()


# How much a bounded loop does between deadline checks. The worst overshoot
# is one block, which is the "有明确上界的分块" the spec allows in place of a
# cancellable worker (review B2.1).
READ_BLOCK = 1 << 20
# How many written blocks between flushes, so no single fsync covers more
# than this much dirty data.
FSYNC_BLOCKS = 8


def sha256_file(path, checkpoint=None, phase="read"):
    """The file's hash, in bounded blocks, with the deadline checked between.

    Hashing a large file is a long operation like any other: without a check
    between blocks it runs to the end whatever the budget says.
    """
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            if checkpoint is not None:
                checkpoint(phase)
            block = handle.read(READ_BLOCK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# the attempt directory
# ---------------------------------------------------------------------------

def new_attempt_id():
    return "%s-%d-%s" % (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime()),
                         os.getpid(), os.urandom(3).hex())


def new_attempt_dir(root):
    """(attempt_id, path), created exclusively. Never an existing directory.

    os.mkdir is the whole mechanism: it fails if the name is taken, so two
    concurrent adapters cannot land in one directory even if the clock, the
    pid and part of the random tail agree.
    """
    parent = os.path.join(root, "attempts")
    os.makedirs(parent, exist_ok=True)
    for _ in range(64):
        attempt_id = new_attempt_id()
        path = os.path.join(parent, attempt_id)
        try:
            os.mkdir(path)
        except FileExistsError:
            continue
        return attempt_id, path
    raise ContractError("could not create an unused attempt directory under %s"
                        % parent)


def atomic_write_bytes(path, data):
    """Publish by rename, after the bytes are on the disk.

    A half-written Result is worse than no Result: a reader cannot tell the
    two apart. Write to a neighbour, fsync it, rename, then fsync the
    directory so the rename itself survives.
    """
    directory = os.path.dirname(os.path.abspath(path))
    os.makedirs(directory, exist_ok=True)
    temporary = os.path.join(directory, ".%s.%d.part"
                             % (os.path.basename(path), os.getpid()))
    with open(temporary, "wb") as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)
    fd = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(fd)
    except OSError:
        pass                      # some filesystems refuse; the rename stands
    finally:
        os.close(fd)
    return path


def atomic_write_json(path, document):
    return atomic_write_bytes(
        path, (json.dumps(document, indent=1, ensure_ascii=False) + "\n")
        .encode("utf-8"))


# ---------------------------------------------------------------------------
# input snapshots and the execution view
# ---------------------------------------------------------------------------

class SnapshotError(Exception):
    """One input could not be bound to verified content."""

    def __init__(self, code, text):
        Exception.__init__(self, text)
        self.code = code
        self.text = text


def _copy_and_hash(source, target, checkpoint):
    """Copy in blocks, hashing as it goes, checking the deadline as it goes.

    One read rather than two, and -- the point for review R10 -- a long copy
    stops at the work deadline where it is instead of discovering afterwards
    that it spent the whole budget.
    """
    hasher = hashlib.sha256()
    written = 0
    with open(source, "rb") as reading, open(target, "wb") as writing:
        while True:
            if checkpoint is not None:
                checkpoint("snapshot")
            block = reading.read(READ_BLOCK)
            if not block:
                break
            hasher.update(block)
            writing.write(block)
            written += 1
            # FLUSHED IN BOUNDED STEPS. A single fsync at the end of a
            # half-gigabyte copy is one unbounded operation: on a machine
            # whose reads come from the page cache it was the LONGEST part
            # of the snapshot, and no checkpoint could interrupt it (review
            # B2.1). Syncing every FSYNC_BLOCKS keeps each flush bounded by
            # what those blocks wrote.
            if written % FSYNC_BLOCKS == 0:
                writing.flush()
                os.fsync(writing.fileno())
        writing.flush()
        os.fsync(writing.fileno())
    return hasher.hexdigest()


def _publish_snapshot(source, digest, store, checkpoint=None):
    """`store/<sha256>/<basename>', content verified AFTER the copy.

    Hashing the source and then trusting the copy checks the wrong bytes: the
    file can change between the two reads. So the copy is hashed, and it is
    the copy that is published.
    """
    directory = os.path.join(store, digest)
    final = os.path.join(directory, os.path.basename(source))
    if os.path.exists(final):
        # Shared across attempts. Re-hash rather than trust the name: a
        # content-addressed store whose content is not checked is a cache.
        again = sha256_file(final, checkpoint, "snapshot")
        if again != digest:
            raise SnapshotError(
                "snapshot-corrupted",
                "snapshot %s holds %s, not the %s its name claims"
                % (final, again, digest))
        return final
    os.makedirs(directory, exist_ok=True)
    temporary = os.path.join(directory, ".%s.%d.part"
                             % (os.path.basename(source), os.getpid()))
    try:
        copied = _copy_and_hash(source, temporary, checkpoint)
    except BaseException:
        # Including a deadline: a half-written entry must not be left where
        # the next attempt would find it and trust the name.
        if os.path.exists(temporary):
            os.unlink(temporary)
        raise
    if copied != digest:
        os.unlink(temporary)
        raise SnapshotError(
            "input-changed",
            "%s hashed %s while it was being copied, not the %s the Job "
            "records" % (source, copied, digest))
    # Read-only, so that the execution view -- which may be a hard link to
    # this very inode -- cannot be written through by anything downstream.
    # A store whose contents can change is not a snapshot.
    os.chmod(temporary, 0o444)
    os.replace(temporary, final)
    return final


def _link_or_copy(snapshot, target, checkpoint=None):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    if os.path.exists(target):
        return
    try:
        os.link(snapshot, target)
    except OSError as failure:
        if failure.errno not in (errno.EXDEV, errno.EPERM, errno.EMLINK):
            raise
        # The cross-filesystem fallback is a real copy, so it is bounded and
        # checked like every other one (review B2.1).
        _copy_and_hash(snapshot, target, checkpoint)


def sweep_partials(root):
    """Delete half-written store entries left by a worker that was killed.

    The worker writes to disk, so its side effects outlive it. A `.part'
    nobody removes is a file the next attempt would find in a
    content-addressed directory.
    """
    store = os.path.join(root, "inputs")
    removed = []
    for base, _, names in os.walk(store):
        for name in names:
            if name.endswith(".part"):
                try:
                    os.unlink(os.path.join(base, name))
                    removed.append(os.path.join(base, name))
                except OSError:
                    pass
    return removed


def snapshot_inputs(job, root, attempt_dir, checkpoint=None):
    """Bind every compile input to verified content, and lay out a run tree.

    Returns (verified_inputs, view). `view' is what the backends compile:

        view["root"]           the execution tree's root
        view["by_role"]        role -> [execution paths], in Job order
        view["product"]        the one product's execution path
        view["include_order"]  frontend.include_order, remapped in order
        view["original_root"]  the common source directory the tree mirrors

    The execution tree mirrors the original relative layout under a single
    root, because an include is resolved by SEARCHING include_order for a
    relative name: flattening the files into content-addressed basenames
    would resolve a different set of files, or none.

    `checkpoint(phase)' is called as the copy runs, so that a long snapshot
    stops at the attempt's work deadline rather than after it (review R10).

    Raises SnapshotError for content that cannot be bound, ContractError for
    a reference this adapter does not support, and whatever `checkpoint'
    raises when the deadline has gone.
    """
    paths = [entry["path"] for entry in job["inputs"]]
    # TAKEN AS WRITTEN, not canonicalized (review R11). `abspath' here would
    # make the `isabs' check below vacuous and would resolve a relative
    # directory against whatever cwd this process happens to have. The
    # contract already refuses anything that is not absolute and normalized,
    # so by this point there is nothing left to fix up.
    include_order = list(job["frontend"]["include_order"])
    for directory in include_order:
        if not os.path.isabs(directory) or \
                os.path.normpath(directory) != directory:
            raise ContractError(
                "include directory %r is not an absolute normalized path; "
                "this adapter does not resolve it against its own working "
                "directory" % directory)
    for path in paths:
        if not os.path.isabs(path) or os.path.normpath(path) != path:
            raise ContractError(
                "input %r is not an absolute normalized path; this adapter "
                "does not follow relative or `..' references out of the "
                "execution tree" % path)

    everything = paths + include_order
    common = os.path.commonpath(everything) if everything else os.sep
    if os.path.isfile(common):
        common = os.path.dirname(common)

    store = os.path.join(root, "inputs")
    exec_root = os.path.join(attempt_dir, "exec")
    verified, by_role = [], {}
    for entry in job["inputs"]:
        source = entry["path"]
        if not os.path.exists(source):
            raise SnapshotError("input-missing",
                                "%s does not exist" % source)
        snapshot = _publish_snapshot(source, entry["sha256"], store,
                                     checkpoint)
        execution = os.path.join(exec_root, os.path.relpath(source, common))
        _link_or_copy(snapshot, execution, checkpoint)
        verified.append({"role": entry["role"], "original_path": source,
                         "execution_path": execution,
                         "snapshot_path": snapshot,
                         "sha256": entry["sha256"]})
        by_role.setdefault(entry["role"], []).append(execution)

    products = by_role.get("product", [])
    view = {
        "root": exec_root,
        "original_root": common,
        "by_role": by_role,
        "product": products[0] if products else None,
        "include_order": [os.path.join(exec_root, os.path.relpath(d, common))
                          for d in include_order],
    }
    for directory in view["include_order"]:
        os.makedirs(directory, exist_ok=True)
    return verified, view
