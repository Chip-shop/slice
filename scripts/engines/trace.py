"""Normalize an engine's counterexample -- SPEC-engine-adapter S4, spec §3.

WHAT THIS IS FOR.  Proof lifting reads a counterexample at the child and asks
what it means at the parent.  It cannot do that from a VCD full of wrapper
names, nor from a state list with no time in it.  So the adapter writes a
second file beside the raw one: the same trace, with each signal tied to the
local RTL signal it is, each step tied to a sampling relation where one can be
established, and -- the part that makes it usable -- an explicit list of what
could NOT be recovered, with a reason for each.

THREE RULES THAT DECIDE THE SHAPE.

  THE RAW FILE IS NEVER REPLACED.  Its path and its sha256 are in the output.
  Normalization is a derived view; if the two ever disagree the raw file is
  right, and A4 is the check that they do not.

  UNKNOWN AND HIGH-IMPEDANCE BITS SURVIVE.  A solver that left a bit free
  wrote `x', and `x' is the value.  Padding it to 0 invents a counterexample
  the engine did not produce -- which is the one way a trace can lie.

  WHAT WAS NOT RECOVERED IS LISTED, NOT DROPPED.  `liftable' is false with a
  reason whenever anything the next stage needs is missing, and it means only
  that this LOCAL trace is consumable -- never that it has been lifted
  (Astra R4).

TWO READERS, ONE NORMALIZER.  sby produces a Yosys-SMTBMC VCD; ebmc produces
a JSON state list under `--json-result'.  They carry different things and the
normalizer says which, rather than flattening both into whichever is poorer.
"""

import hashlib
import json
import os
import re

SCHEMA = "consflow-trace/1"

# The translator's own gadgets in the sby wrapper (scripts/sby_engine.py's
# build_wrapper). They are encoding artefacts, not signals of the design, and
# a lifting stage that mistook `veval_d1' for RTL would be looking for a
# register that does not exist.
GADGET = re.compile(r"^veval_(d\d+|started|prem_\d+)$")
PREMISE_WITNESS = re.compile(r"^veval_prem_(\d+)$")


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


# ---------------------------------------------------------------------------
# reader: Yosys-SMTBMC VCD (the sby backend)
# ---------------------------------------------------------------------------


def read_vcd(path):
    """(signals, frames) -- every declared signal, and every value change.

    `frames` is [(time, {identifier: value})], one entry per `#t' section, in
    file order. Values are kept as the file wrote them, `x' and `z' included.
    """
    signals = {}
    frames = []
    scope = []
    time = None
    current = None
    with open(path, errors="replace") as handle:
        for line in handle:
            line = line.strip()
            if not line:
                continue
            if line.startswith("$scope"):
                parts = line.split()
                if len(parts) >= 3:
                    scope.append(parts[2])
                continue
            if line.startswith("$upscope"):
                if scope:
                    scope.pop()
                continue
            if line.startswith("$var"):
                parts = line.split()
                # $var <kind> <width> <id> <name> [range] $end
                kind, width, identifier = parts[1], int(parts[2]), parts[3]
                name = parts[4]
                signals[identifier] = {
                    "identifier": identifier, "kind": kind, "width": width,
                    "name": name, "scope": list(scope),
                }
                continue
            if line.startswith("$"):
                continue
            if line.startswith("#"):
                time = int(line[1:])
                current = {}
                frames.append((time, current))
                continue
            if current is None:
                continue
            if line[0] in "bBrR":
                parts = line.split()
                if len(parts) == 2:
                    current[parts[1]] = parts[0][1:]
                continue
            # scalar: <value><identifier>
            current[line[1:]] = line[0]
    return signals, frames


def vcd_steps(signals, frames):
    """Engine steps, from the `smt_step' counter Yosys-SMTBMC writes.

    Every VCD timestamp is NOT a step: the file toggles the clock between
    them. The step counter is the engine's own numbering and is what a
    lifting stage has to line up against, so it is what this follows.
    """
    counter = next((i for i, s in signals.items()
                    if s["name"] == "smt_step"), None)
    if counter is None:
        return None, "the VCD has no `smt_step' counter; engine steps cannot " \
                     "be told from clock edges"
    state = {}
    steps = []
    for time, changes in frames:
        state.update(changes)
        if counter in changes:
            steps.append({"step": int(state[counter], 2),
                          "engine_time": "#%d" % time,
                          "values": dict(state)})
    return steps, None


def sampling_of(signals, steps, clock):
    """The clock's relation to the steps, or `unknown' with a reason.

    Established, not assumed: the clock has to be present AND high at every
    step the file records. Anything else is reported as unknown rather than
    guessed, because a lifting stage that lines the parent up against the
    wrong edge produces a trace about a cycle that did not happen.
    """
    if not clock:
        return "unknown", "the Job names no clock"
    ids = [i for i, s in signals.items() if s["name"] == clock]
    if not ids:
        return "unknown", "`%s' is not a signal of the trace" % clock
    values = {step["step"]: step["values"].get(ids[0]) for step in steps}
    high = {v for v in values.values() if v is not None}
    if high == {"1"}:
        return ("posedge %s" % clock,
                "`%s' is 1 at every recorded step" % clock)
    return ("unknown",
            "`%s' is %s across the steps, so no single edge relation is "
            "established" % (clock, sorted(high)))


def from_vcd(job, path, view=None):
    signals, frames = read_vcd(path)
    steps, why = vcd_steps(signals, frames)
    if steps is None:
        return None, why

    clock = (job.get("setup") or {}).get("clock")
    sampling, evidence = sampling_of(signals, steps, clock)
    top = job["target"]["top"]
    target_signals = set(re.findall(r"[A-Za-z_]\w*",
                                    job["target"].get("sentence") or ""))

    described = []
    unrecovered = []
    for identifier, signal in sorted(signals.items(),
                                     key=lambda kv: kv[1]["name"]):
        name = signal["name"]
        if name in ("smt_step", "smt_clock"):
            continue
        scope = signal["scope"]
        # THE LOCAL NAME. The wrapper's scope carries the boundary-visible
        # port names and the DUT's scope carries the module's own; a signal
        # inside the DUT is named as the DUT names it, which is what a
        # module-local reader is looking at.
        inside = [s for s in scope if s != top]
        witness = PREMISE_WITNESS.match(name)
        if GADGET.match(name):
            role = "premise-witness" if witness else "encoding-gadget"
        elif name in target_signals:
            role = "target"
        elif not inside:
            role = "boundary"
        else:
            role = "internal"
        described.append({
            "engine_name": ".".join(scope + [name]),
            "engine_id": identifier,
            "local_name": name,
            "hierarchy": scope,
            "width": signal["width"],
            "msb": signal["width"] - 1,
            "lsb": 0,
            "kind": signal["kind"],
            "value_encoding": "binary",
            "role": role,
        })

    out_steps = []
    for step in steps:
        values = {}
        for signal in described:
            value = step["values"].get(signal["engine_id"])
            if value is None:
                unrecovered.append({
                    "what": "value", "which": signal["engine_name"],
                    "step": step["step"],
                    "reason": "no value for this identifier at or before this "
                              "step in the VCD"})
                continue
            values[signal["engine_name"]] = value
        out_steps.append({"step": step["step"],
                          "engine_time": step["engine_time"],
                          "sampling": sampling,
                          "values": values})

    return _assemble(job, path, "vcd", described, out_steps, sampling,
                     evidence, unrecovered), None


# ---------------------------------------------------------------------------
# reader: ebmc `--json-result'
# ---------------------------------------------------------------------------


# ebmc's `lhs_type' is a bit range or `bool'. It is a WIDTH, stated by the
# engine -- reading it is reading a fact (fable, checkpoint 2). Anything else
# is reported as unrecovered rather than guessed at.
TYPE_RANGE = re.compile(r"^\[(\d+):(\d+)\]$")


def width_of(kind):
    if kind == "bool":
        return 1, 0, 0
    match = TYPE_RANGE.match((kind or "").strip())
    if match is None:
        return None, None, None
    msb, lsb = int(match.group(1)), int(match.group(2))
    return abs(msb - lsb) + 1, msb, lsb


def from_ebmc(job, path, view=None):
    with open(path) as handle:
        document = json.load(handle)
    target = job["target"]["label"]
    found = None
    for prop in document.get("properties", []):
        if prop.get("identifier", "").endswith("." + target) and "trace" in prop:
            found = prop["trace"]
            break
    if found is None:
        return None, "no trace for %s in the ebmc result" % target
    states = found.get("states")
    if not states:
        return None, "the ebmc trace carries no states"

    described = {}
    unrecovered = []
    target_signals = set(re.findall(r"[A-Za-z_]\w*",
                                    job["target"].get("sentence") or ""))
    top = job["target"]["top"]
    for state in states:
        for entry in state:
            name = entry.get("display_name") or entry.get("lhs")
            if name is None or name in described:
                continue
            base = entry.get("base_name") or name.rsplit(".", 1)[-1]
            hierarchy = name.split(".")[:-1]
            inside = [h for h in hierarchy if h != top]
            width, msb, lsb = width_of(entry.get("lhs_type"))
            described[name] = {
                "engine_name": name,
                "engine_id": entry.get("identifier"),
                "local_name": base,
                "hierarchy": hierarchy,
                "width": width, "msb": msb, "lsb": lsb,
                "kind": entry.get("lhs_type"),
                # THE VALUES ARE DECIMAL HERE and binary in a VCD. Neither is
                # converted: the engine's own string is what the engine said,
                # and a consumer that knows the encoding can read it without
                # anybody having re-encoded it in between.
                "value_encoding": "decimal",
                "role": ("target" if base in target_signals else
                         ("boundary" if not inside else "internal")),
                "state_var": entry.get("state_var"),
            }
    for name, signal in described.items():
        if signal["width"] is None:
            unrecovered.append({
                "what": "width", "which": name,
                "reason": "no width in the ebmc type %r, and none is guessed"
                          % signal["kind"]})

    out_steps = []
    for index, state in enumerate(states):
        values = {}
        for entry in state:
            name = entry.get("display_name") or entry.get("lhs")
            if name is not None and "value" in entry:
                values[name] = entry["value"]
        out_steps.append({"step": index, "engine_time": None,
                          "sampling": "unknown", "values": values})

    # THE SAMPLING RELATION IS NOT IN THIS FORMAT EITHER. ebmc's states are
    # transition-system steps with no time and no edge; the clock is a signal
    # like any other. Saying `posedge clk' here would be an inference from
    # nothing.
    unrecovered.append({
        "what": "timing", "which": "step-to-clock relation",
        "reason": "the ebmc JSON trace records transition-system states with "
                  "no time and no edge; the sampling relation is not stated "
                  "in the file"})
    return _assemble(job, path, "ebmc-json", list(described.values()),
                     out_steps, "unknown",
                     "not stated by the format", unrecovered), None


# ---------------------------------------------------------------------------


def _assemble(job, path, fmt, signals, steps, sampling, evidence, unrecovered):
    premises = [p.get("label") or p.get("kind") for p in job.get("premises", [])]
    liftable = sampling != "unknown" and not any(
        u["what"] in ("value", "timing") for u in unrecovered)
    reasons = sorted({u["reason"] for u in unrecovered
                      if u["what"] in ("value", "timing")})
    if sampling == "unknown":
        reasons.insert(0, "the sampling relation is unknown: " + evidence)
    return {
        "schema": SCHEMA,
        "job_id": job["job_id"],
        "source": {"format": fmt, "path": os.path.abspath(path),
                   "sha256": sha256(path)},
        "signals": signals,
        "steps": steps,
        "context": {
            "premises": premises,
            "reset": (job.get("setup") or {}).get("reset"),
            "initial_state": ((job.get("setup") or {}).get("reset") or {})
                             .get("initial_state"),
            "sampling": sampling,
            "sampling_evidence": evidence,
        },
        "unrecovered": unrecovered,
        # LIFTABLE MEANS CONSUMABLE, NOT LIFTED (Astra R4).
        "liftable": liftable,
        "liftable_reason": (None if liftable else "; ".join(reasons)),
    }


READERS = {"vcd": from_vcd, "ebmc-json": from_ebmc}


def normalize(job, raw, view=None):
    """(trace dict, None) or (None, reason). Never raises on a bad file.

    `view' is the attempt's verified execution view, so a reader that needs
    the wrapper or the product text reads the bytes that were compiled rather
    than whatever the source tree holds now. U3 uses it for the bit order.
    """
    reader = READERS.get(raw.get("format"))
    if reader is None:
        return None, "no reader for trace format %r" % raw.get("format")
    path = raw.get("path")
    if not path or not os.path.exists(path):
        return None, "the raw trace file is not there: %r" % path
    try:
        return reader(job, path, view)
    except Exception as exc:                             # noqa: BLE001
        # A trace that will not convert does not change the verdict: the
        # result keeps the engine's answer and the raw file, and this says
        # what stopped it (spec §3).
        return None, "%s: %s" % (type(exc).__name__, exc)
