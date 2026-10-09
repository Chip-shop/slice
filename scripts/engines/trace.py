"""Normalize an engine's counterexample -- consflow-trace/2, spec D7.

WHAT THIS IS FOR.  Proof lifting reads a counterexample at the child and asks
what it means at the parent.  It cannot do that from a VCD full of wrapper
names, nor from a state list with no time in it.  So the adapter writes a
second file beside the raw one: the same trace, with each signal tied to the
local RTL signal it is, each step tied to a sampling relation WHERE ONE CAN BE
ESTABLISHED, and -- the part that makes it usable -- an explicit list of what
could not be recovered, with a reason for each.

FOUR RULES THAT DECIDE THE SHAPE.

  THE RAW FILE IS NEVER REPLACED.  Its path and its sha256 are in the output.
  Normalization is a derived view; if the two ever disagree the raw file is
  right.

  UNKNOWN AND HIGH-IMPEDANCE BITS SURVIVE.  A solver that left a bit free
  wrote `x', and `x' is the value.  Padding it to 0 invents a counterexample
  the engine did not produce -- which is the one way a trace can lie.

  A WIDTH IS NOT A BIT ORDER (review R7's neighbour, spec 9).  `$var wire 8'
  says how many bits, not which way round they were declared.  The declared
  range is read from the DECLARATION -- the wrapper's module header, which is
  the product's prelude verbatim (report 0.7) -- with its file and line, or
  it is reported missing.  `[width-1:0]' is never guessed.

  THE SAMPLING RELATION IS ESTABLISHED OR IT IS UNKNOWN (review R7).  Wave 1
  returned `posedge <clk>' whenever the clock was 1 at every recorded step.
  That is a statement about VALUES AT POINTS, not about an edge, and it never
  read the Job's own `clock_edge' -- so a negedge Job came back marked
  posedge.  Here three pieces of evidence are required and each is recorded:
  the Job's declared edge, the model's own `yosys-smt2-clock' line, and the
  waveform matching the producer's documented convention.  Any one missing or
  disagreeing gives `unknown', and `unknown' makes the trace unconsumable.
"""

import hashlib
import json
import os
import re

SCHEMA = "consflow-trace/2"

PREMISE_WITNESS = re.compile(r"^veval_prem_(\d+)$")

# The module header of a wrapper or product, and one port line inside it.
MODULE_HEAD = re.compile(r"^\s*module\s+(\w+)\s*\(", re.M)
PORT_LINE = re.compile(
    r"^\s*(input|output|inout)\s+(?:logic|wire|reg)?\s*"
    r"(?:\[\s*(\d+)\s*:\s*(\d+)\s*\])?\s*(\w+)\s*[,)]?\s*$")

# yosys writes this into the SMT2 model it actually solved. It is the model's
# own statement about the clock, not a guess from the waveform.
SMT2_CLOCK = re.compile(r"^;\s*yosys-smt2-clock\s+(\S+)\s+(\w+)\s*$")


READ_BLOCK = 1 << 20


def sha256(path, checkpoint=None):
    """The raw trace's hash, in bounded blocks with the deadline checked."""
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            if checkpoint is not None:
                checkpoint("normalize")
            block = handle.read(READ_BLOCK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def read_bounded(path, checkpoint=None):
    """A whole file, in bounded blocks with the deadline checked between."""
    chunks = []
    with open(path, "rb") as handle:
        while True:
            if checkpoint is not None:
                checkpoint("normalize")
            block = handle.read(READ_BLOCK)
            if not block:
                break
            chunks.append(block)
    return b"".join(chunks).decode("utf-8", "replace")


def declared_ports(path):
    """{name: {msb, lsb, scalar, source}} from a module header, with lines.

    Read from the file that was COMPILED, so that the range in the Trace is
    the range the engine was given. A scalar port has no range and that is
    complete, not missing.
    """
    ports = {}
    if not path or not os.path.exists(path):
        return ports, None
    with open(path, errors="replace") as handle:
        lines = handle.read().splitlines()
    start = None
    for index, line in enumerate(lines):
        if MODULE_HEAD.match(line):
            start = index
            break
    if start is None:
        return ports, None
    for index in range(start + 1, len(lines)):
        line = lines[index]
        match = PORT_LINE.match(line)
        if match:
            msb = None if match.group(2) is None else int(match.group(2))
            lsb = None if match.group(3) is None else int(match.group(3))
            ports[match.group(4)] = {
                "msb": msb, "lsb": lsb, "scalar": msb is None,
                "source": "%s:%d" % (path, index + 1),
            }
        if ");" in line:
            break
    return ports, "%s:%d" % (path, start + 1)


# One deadline check per this many lines of a scan. The worst overshoot is
# that many lines, which is the bounded chunk the spec allows in place of a
# cancellable worker (review B2.1).
SCAN_LINES = 200


def read_vcd(path, checkpoint=None):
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
        for number, line in enumerate(handle):
            # INSIDE THE SCAN, not before it. A check that only runs before
            # `read_vcd' proves that the call can be stopped, not that the
            # walk over a long trace can be (review B2.1).
            if checkpoint is not None and number % SCAN_LINES == 0:
                checkpoint("normalize")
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
    previous_time = None
    for time, changes in frames:
        state.update(changes)
        if counter in changes:
            steps.append({"step": int(state[counter], 2),
                          "engine_time": "#%d" % time,
                          "time": time, "previous_time": previous_time,
                          "values": dict(state)})
        previous_time = time
    return steps, None


# ---------------------------------------------------------------------------
# the sampling relation
# ---------------------------------------------------------------------------

def smt2_clock_line(work_dir):
    """The model's own `; yosys-smt2-clock <clk> <edge>' line, with its place."""
    if not work_dir:
        return None
    path = os.path.join(work_dir, "model", "design_smt2.smt2")
    if not os.path.exists(path):
        return None
    with open(path, errors="replace") as handle:
        for index, line in enumerate(handle):
            match = SMT2_CLOCK.match(line.rstrip())
            if match:
                return {"path": path, "line": index + 1,
                        "clock": match.group(1), "edge": match.group(2),
                        "text": line.strip()}
    return None


def waveform_agrees(signals, frames, steps, clock, edge, top):
    """Does the VCD carry the producer's convention for this edge?

    yosys-smtbmc's MkVcd (smtio.py:1334-1349) writes, for step t: at t = 0
    only the value at `#0'; for t > 0 the INVERTED value half a period
    before the sample and the sampled value at the sample. So a posedge run
    shows 1 at `#0', then 0 just before each later step and 1 at it.

    THE HALF-CYCLE IS THE PRODUCER'S REPRESENTATION, not an observed RTL
    edge, and the rule recorded in the Trace says so. What this checks is
    that the file matches the convention it claims to have been written
    under -- not that a transition was measured.
    """
    if edge not in ("posedge", "negedge"):
        return False, "the Job declares no usable clock edge (%r)" % edge
    identifiers = [i for i, s in signals.items()
                   if s["name"] == clock and s["scope"] == [top]]
    if not identifiers:
        return False, "`%s' is not a signal of the wrapper scope in the VCD" \
                      % clock
    identifier = identifiers[0]
    sampled = "1" if edge == "posedge" else "0"
    inverted = "0" if edge == "posedge" else "1"
    at_time = {}
    state = {}
    for time, changes in frames:
        state.update(changes)
        at_time[time] = dict(state)
    for index, step in enumerate(steps):
        value = at_time.get(step["time"], {}).get(identifier)
        if value != sampled:
            return False, ("`%s' is %r at step %d (%s), and a %s sample "
                           "requires %r" % (clock, value, step["step"],
                                            step["engine_time"], edge, sampled))
        if index == 0:
            continue
        before = step["previous_time"]
        if before is None:
            return False, ("step %d has no preceding timestamp, so the "
                           "half-cycle the producer writes is absent"
                           % step["step"])
        value = at_time.get(before, {}).get(identifier)
        if value != inverted:
            return False, ("`%s' is %r at #%d, half a period before step %d; "
                           "the producer writes %r there"
                           % (clock, value, before, step["step"], inverted))
    return True, ("`%s' is %s at every sampled step and %s at the half-cycle "
                  "before each later one, across %d step(s)"
                  % (clock, sampled, inverted, len(steps)))


SBY_RULE = (
    "engine step t is the state yosys-smtbmc sampled at the %s of `%s'; t=0 "
    "is the initial state. The VCD's half-cycle values are how MkVcd "
    "(smtio.py:1334-1349) represents that sampling, NOT an observed RTL "
    "edge: for t>0 it writes the inverted level at #(10t-5) and the sampled "
    "level at #10t.")


def sby_sampling(job, signals, frames, steps, work_dir, tool_version):
    """Three pieces of evidence, or `unknown' naming the one that is missing."""
    setup = job["setup"]
    clock, edge, model = setup["clock"], setup["clock_edge"], setup["clock_model"]
    top = job["target"]["top"]
    evidence = {"job": {"clock": clock, "clock_edge": edge,
                        "clock_model": model},
                "smt2": None, "waveform": None}
    missing = []

    if model != "single-declared-clock":
        missing.append("the Job's clock_model is %r, so a single sampling "
                       "relation is not claimed" % model)
    if edge not in ("posedge", "negedge") or not clock:
        missing.append("the Job declares no usable clock edge")

    line = smt2_clock_line(work_dir)
    evidence["smt2"] = line
    if line is None:
        missing.append("the solved model carries no `yosys-smt2-clock' line")
    elif clock and (line["clock"] != clock or line["edge"] != edge):
        missing.append("the model says `%s %s' and the Job says `%s %s'"
                       % (line["clock"], line["edge"], clock, edge))

    agrees, why = (False, "not checked")
    if clock:
        agrees, why = waveform_agrees(signals, frames, steps, clock, edge, top)
    evidence["waveform"] = {"agrees": agrees, "detail": why}
    if not agrees:
        missing.append("the waveform does not match the producer's "
                       "convention: %s" % why)

    if missing:
        return {"status": "unknown", "relation": None, "rule": None,
                "tool_version": tool_version, "evidence": evidence,
                "missing": missing}
    return {"status": "established",
            "relation": "engine step t = state sampled at %s %s; t=0 is the "
                        "initial state" % (edge, clock),
            "rule": SBY_RULE % (edge, clock),
            "tool_version": tool_version, "evidence": evidence,
            "missing": []}


# ---------------------------------------------------------------------------
# reader: Yosys-SMTBMC VCD (the sby backend)
# ---------------------------------------------------------------------------

def _sby_material(material):
    """cell.json, the rung's work directory and the wrapper, if they are there."""
    record = (material or {}).get("record")
    cell = {}
    if record and os.path.exists(record):
        try:
            with open(record) as handle:
                cell = json.load(handle)
        except (OSError, ValueError):
            cell = {}
    stages = cell.get("stages") or []
    work_dir = None
    for stage in reversed(stages):
        if stage.get("work_dir"):
            work_dir = stage["work_dir"]
            break
    wrapper = (cell.get("wrapper") or {})
    return cell, work_dir, wrapper


def _sby_liveness(cell, path, steps, checkpoint=None):
    """Keep checked recurrence evidence; never turn a lasso into a prefix."""
    stages = cell.get("stages") or []
    reduced = [stage for stage in stages if stage.get("liveness_reduction")]
    if not (cell.get("wrapper") or {}).get("liveness") and not reduced:
        return None
    candidates = []
    for stage in reduced:
        loop = stage.get("liveness_trace") or {}
        trace = loop.get("trace")
        if isinstance(trace, dict):
            trace = trace.get("path")
        if trace and os.path.realpath(trace) == os.path.realpath(path):
            candidates.append(stage)
    if len(candidates) != 1:
        raise ValueError("liveness trace has no unique checked reduction/loop record")
    stage = candidates[0]
    reduction, loop = stage["liveness_reduction"], stage["liveness_trace"]
    if stage.get("status") != "FAIL" or loop.get("status") != "checked" or loop.get("kind") != "lasso":
        raise ValueError("liveness counterexample lacks a checked full-state lasso")
    start, end, bits = (loop.get(key) for key in ("loop_start", "loop_end", "state_bits"))
    numbers = {step["step"] for step in steps}
    typed_bounds = all(isinstance(v, int) and not isinstance(v, bool)
                       for v in (start, end, bits))
    valid_bounds = typed_bounds and 0 <= start < end and bits > 0
    if not valid_bounds or start not in numbers or end not in numbers:
        raise ValueError("liveness loop bounds/state width invalid or absent from normalized steps")
    audit = loop.get("audit_ref") or {}
    audit_path = audit.get("path")
    reduction_audit = reduction.get("audit_ref") or {}
    same_audit = bool(audit_path) and os.path.isfile(audit_path) and (
        os.path.realpath(audit_path) == os.path.realpath(reduction_audit.get("path") or ""))
    valid_reduction = (reduction.get("schema") == "consflow-live2safety/1" and
                       reduction.get("state_bits") == bits)
    if not same_audit or not valid_reduction:
        raise ValueError("liveness loop is not bound to its full-state reduction audit")
    audit_hash = sha256(audit_path, checkpoint)
    if audit.get("sha256") not in (None, audit_hash) or reduction_audit.get("sha256") not in (None, audit_hash):
        raise ValueError("liveness reduction audit identity changed")
    return {"status": "checked", "kind": "lasso", "loop_start": start,
            "loop_end": end, "state_bits": bits, "trace": os.path.abspath(path),
            "audit_ref": dict(audit, sha256=audit_hash),
            "reduction_schema": reduction["schema"]}


def from_vcd(job, path, material=None):
    checkpoint = (material or {}).get("checkpoint")
    signals, frames = read_vcd(path, checkpoint)
    steps, why = vcd_steps(signals, frames)
    if steps is None:
        return None, why

    cell, work_dir, wrapper = _sby_material(material)
    generated = set(wrapper.get("generated") or [])
    for stage in cell.get("stages") or []:
        generated.update((stage.get("liveness_reduction") or {}).get("generated") or [])
    liveness = _sby_liveness(cell, path, steps, checkpoint)
    witnesses = {"veval_prem_%d" % row["index"]
                 for row in (wrapper.get("premise_witnesses") or [])}
    ports, header = declared_ports(wrapper.get("path"))
    tools = cell.get("tools") or {}
    tool_version = tools.get("yosys") or tools.get("sby")

    sampling = sby_sampling(job, signals, frames, steps, work_dir,
                            tool_version)
    if liveness is not None:
        sampling["evidence"] = dict(sampling.get("evidence") or {}, liveness=liveness)
    top = job["target"]["top"]
    target_signals = set(re.findall(r"[A-Za-z_]\w*",
                                    job["target"].get("sentence") or ""))

    described = []
    unrecovered = []
    for number, (identifier, signal) in enumerate(
            sorted(signals.items(), key=lambda kv: kv[1]["name"])):
        if checkpoint is not None and number % SCAN_LINES == 0:
            checkpoint("normalize")
        name = signal["name"]
        if name in ("smt_step", "smt_clock"):
            continue
        scope = signal["scope"]
        inside = [s for s in scope if s != top]

        # ROLE, FROM A DECLARATION TABLE rather than from a name. A `veval_'
        # prefix is a naming convention anybody could also write in RTL; what
        # decides is whether the wrapper builder actually declared this
        # signal (cell.json `wrapper.generated'), and whether the module
        # header actually lists it as a port.
        if name in witnesses:
            role, source = ("premise-witness",
                            "cell.json wrapper.premise_witnesses")
        elif name in generated:
            role, source = ("encoding-gadget", "cell.json wrapper.generated")
        elif not inside and name in target_signals:
            role, source = ("target",
                            "named in the Job's target sentence and visible "
                            "at the wrapper scope")
        elif not inside and name in ports:
            role, source = ("boundary", "declared as a port at %s"
                            % ports[name]["source"])
        elif not inside:
            role, source = ("boundary",
                            "at the wrapper scope but not in its port list")
        else:
            role, source = ("internal", "inside %s" % ".".join(inside))

        declared = None
        port = ports.get(name) if not inside else None
        scalar = signal["width"] == 1
        if port is not None and not port["scalar"]:
            declared = {"msb": port["msb"], "lsb": port["lsb"],
                        "source": port["source"]}
        elif port is not None and port["scalar"]:
            declared = None
        elif not scalar:
            # A VECTOR WITH NO DECLARATION FOUND. The width is not turned
            # into `[width-1:0]'; it is listed as missing.
            unrecovered.append({
                "what": "bit-order", "which": ".".join(scope + [name]),
                "step": None,
                "reason": "no `[msb:lsb]' for this %d-bit signal in %s; a "
                          "width is not a bit order"
                          % (signal["width"], header or "the wrapper header")})
        described.append({
            "engine_name": ".".join(scope + [name]),
            "engine_id": identifier,
            "local_name": name,
            "hierarchy": scope,
            "width": signal["width"],
            "scalar": scalar,
            "declared_range": declared,
            "original_type": signal["kind"],
            "value_encoding": "binary",
            "role": role,
            "role_source": source,
        })

    out_steps = []
    for step in steps:
        # THE WORK DEADLINE APPLIES HERE TOO (review R10). A long trace is
        # work like any other, and normalizing past the budget spends the
        # cleanup window on something the spec says it may not be spent on.
        if checkpoint is not None:
            checkpoint("normalize")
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
                          "engine_time": float(step["time"]),
                          "values": values})

    return _assemble(job, path, "vcd", described, out_steps, sampling,
                     unrecovered, material), None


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


def from_ebmc(job, path, material=None):
    checkpoint = (material or {}).get("checkpoint")
    # Bounded read, then one parse. `json.loads' of an already-read string is
    # the one step here with no interior check; it is bounded by the file,
    # and the read that fetched the file was not (review B2.1).
    document = json.loads(read_bounded(path, checkpoint))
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

    view = (material or {}).get("view") or {}
    ports, header = declared_ports(view.get("product"))
    described = {}
    unrecovered = []
    target_signals = set(re.findall(r"[A-Za-z_]\w*",
                                    job["target"].get("sentence") or ""))
    top = job["target"]["top"]
    for number, state in enumerate(states):
        if checkpoint is not None:
            checkpoint("normalize")
        for entry in state:
            name = entry.get("display_name") or entry.get("lhs")
            if name is None or name in described:
                continue
            base = entry.get("base_name") or name.rsplit(".", 1)[-1]
            hierarchy = name.split(".")[:-1]
            inside = [h for h in hierarchy if h != top]
            width, msb, lsb = width_of(entry.get("lhs_type"))
            port = ports.get(base) if not inside else None
            declared = None
            if port is not None and not port["scalar"]:
                declared = {"msb": port["msb"], "lsb": port["lsb"],
                            "source": port["source"]}
            elif width is not None and width > 1 and port is None:
                unrecovered.append({
                    "what": "bit-order", "which": name, "step": None,
                    "reason": "ebmc states the %d-bit type %r, and %s "
                              "declares no `[msb:lsb]' for it"
                              % (width, entry.get("lhs_type"),
                                 header or "the product header")})
            if not inside and base in target_signals:
                role, source = ("target", "named in the Job's target sentence")
            elif port is not None:
                role, source = ("boundary",
                                "declared as a port at %s" % port["source"])
            elif not inside:
                role, source = ("boundary", "at the top scope")
            else:
                role, source = ("internal", "inside %s" % ".".join(inside))
            described[name] = {
                "engine_name": name,
                "engine_id": entry.get("identifier"),
                "local_name": base,
                "hierarchy": hierarchy,
                "width": width,
                "scalar": width == 1,
                "declared_range": declared,
                # KEPT VERBATIM. `lhs_type' is the engine's own statement of
                # the type; reading it is reading a fact, and it is not
                # rewritten into anything.
                "original_type": entry.get("lhs_type"),
                # THE VALUES ARE DECIMAL HERE and binary in a VCD. Neither is
                # converted: the engine's own string is what the engine said,
                # and a consumer that knows the encoding can read it without
                # anybody having re-encoded it in between.
                "value_encoding": "decimal",
                "role": role,
                "role_source": source,
            }
    for name, signal in described.items():
        if signal["width"] is None:
            unrecovered.append({
                "what": "width", "which": name, "step": None,
                "reason": "no width in the ebmc type %r, and none is guessed"
                          % signal["original_type"]})

    out_steps = []
    for index, state in enumerate(states):
        if checkpoint is not None:
            checkpoint("normalize")
        values = {}
        for entry in state:
            name = entry.get("display_name") or entry.get("lhs")
            if name is not None and "value" in entry:
                values[name] = str(entry["value"])
        out_steps.append({"step": index, "engine_time": None,
                          "values": values})

    # THE SAMPLING RELATION IS NOT IN THIS FORMAT. ebmc's states are
    # transition-system steps with no time and no edge; the clock is a signal
    # like any other. Saying `posedge clk' here would be an inference from
    # nothing, and "ebmc has no raw time" is not permission to guess (spec 9.1).
    unrecovered.append({
        "what": "timing", "which": "step-to-clock relation", "step": None,
        "reason": "the ebmc JSON trace records transition-system states with "
                  "no time and no edge; the sampling relation is not stated "
                  "in the file"})
    sampling = {
        "status": "unknown", "relation": None, "rule": None,
        "tool_version": (material or {}).get("engine_version"),
        "evidence": {"job": {"clock": job["setup"]["clock"],
                             "clock_edge": job["setup"]["clock_edge"],
                             "clock_model": job["setup"]["clock_model"]},
                     "format": "ebmc-json carries no time and no edge"},
        "missing": ["the trace format states no relation between a state "
                    "index and a clock event"],
    }
    return _assemble(job, path, "ebmc-json", list(described.values()),
                     out_steps, sampling, unrecovered, material), None


# ---------------------------------------------------------------------------
# consumability
# ---------------------------------------------------------------------------

def _conditions(signals, steps, sampling, unrecovered, context):
    """Six named conditions, each with the evidence for its answer.

    `liftable' is their conjunction and nothing else. It says this LOCAL
    trace carries what a consumer needs -- never that anything has been
    lifted, and never that the parent's obligation follows (spec 9.2).
    """
    needed = [s for s in signals if s["role"] in ("target", "boundary")]
    names = {s["engine_name"] for s in needed}

    missing_values = [u for u in unrecovered
                      if u["what"] == "value" and u["which"] in names]
    everywhere = not missing_values and bool(steps) and all(
        name in step["values"] for step in steps for name in names)

    vectors = [s for s in needed if not s["scalar"]]
    ranged = all(s["declared_range"] is not None for s in vectors)

    ordered = bool(steps) and [s["step"] for s in steps] == sorted(
        s["step"] for s in steps)

    blocking = [u for u in unrecovered
                if u["what"] in ("value", "timing", "bit-order")
                and (u["which"] in names or u["what"] == "timing")]

    return {
        "boundary_and_target_valued_at_every_step": {
            "ok": everywhere,
            "evidence": ("%d signal(s) across %d step(s)"
                         % (len(names), len(steps)) if everywhere
                         else "missing at: %s"
                              % ", ".join(sorted({u["which"]
                                                  for u in missing_values})
                                          or ["some step"]))},
        "boundary_and_target_vectors_have_a_declared_range": {
            "ok": ranged,
            "evidence": ("%d vector(s), each with its declaration"
                         % len(vectors) if ranged
                         else "no declaration for: %s"
                              % ", ".join(sorted(s["engine_name"]
                                                 for s in vectors
                                                 if s["declared_range"] is None)))},
        "step_order_traceable": {
            "ok": ordered,
            "evidence": ("%d step(s), in order" % len(steps) if ordered
                         else "the step indices are not a increasing "
                              "sequence")},
        "sampling_relation_established": {
            "ok": sampling["status"] == "established",
            "evidence": sampling["relation"] or "; ".join(sampling["missing"])},
        "premise_and_reset_context_locatable": {
            "ok": context["reset"] is not None and
                  context["initial_state"] is not None,
            "evidence": "reset %s, initial state %s"
                        % ((context["reset"] or {}).get("kind"),
                           context["initial_state"])},
        "no_unrecovered_item_touches_boundary_or_target": {
            "ok": not blocking,
            "evidence": ("none" if not blocking
                         else "; ".join(sorted({u["reason"] for u in blocking})))},
    }


def _assemble(job, path, fmt, signals, steps, sampling, unrecovered, material):
    checkpoint = (material or {}).get("checkpoint")
    context = {
        "premises": [p.get("label") or p.get("kind")
                     for p in job.get("premises", [])],
        "reset": job["setup"]["reset"],
        "initial_state": job["setup"]["reset"]["initial_state"],
        "clock": job["setup"]["clock"],
        "clock_edge": job["setup"]["clock_edge"],
        "clock_model": job["setup"]["clock_model"],
    }
    conditions = _conditions(signals, steps, sampling, unrecovered, context)
    if (sampling.get("evidence") or {}).get("liveness") is not None:
        conditions["lasso_replay_supported"] = {
            "ok": False, "evidence": "downstream replay has no lasso semantics; this is not a finite-prefix counterexample"}
    return {
        "schema": SCHEMA,
        "job_id": job["job_id"],
        "attempt_id": (material or {}).get("attempt_id") or "unknown",
        "target": job["target"],
        "source": {"format": fmt, "path": os.path.abspath(path),
                   "sha256": sha256(path, checkpoint)},
        "signals": signals,
        "steps": steps,
        "context": context,
        "sampling": {key: sampling[key] for key in
                     ("status", "relation", "rule", "tool_version",
                      "evidence")},
        "unrecovered": unrecovered,
        # LIFTABLE MEANS CONSUMABLE, NOT LIFTED.
        "liftable": all(row["ok"] for row in conditions.values()),
        "liftable_conditions": conditions,
    }


READERS = {"vcd": from_vcd, "ebmc-json": from_ebmc}


def normalize(job, raw, material=None):
    """(trace dict, None) or (None, reason). Never raises on a bad file.

    `material' carries what the readers need from the attempt itself: the
    verified execution view, the attempt id, and the backend's own record,
    from which the wrapper, the solved model and the tool versions are found.
    """
    reader = READERS.get(raw.get("format"))
    if reader is None:
        return None, "no reader for trace format %r" % raw.get("format")
    path = raw.get("path")
    if not path or not os.path.exists(path):
        return None, "the raw trace file is not there: %r" % path
    try:
        return reader(job, path, material)
    except Exception as exc:                             # noqa: BLE001
        # A trace that will not convert does not change the verdict: the
        # result keeps the engine's answer and the raw file, and this says
        # what stopped it (spec 8). A deadline is one of the reasons, and it
        # reads the same way to a consumer: the trace is not there, and this
        # is why.
        return None, "%s: %s" % (type(exc).__name__, exc)
