#!/usr/bin/env python3
"""Read a product file, and check that a Job describes the one it names.

SPEC-engine-adapeter-wave2 D1 and D2, closing review R9.

R9: the entry validated the Job's SHAPE, its internal invariants and its input
file hashes, and then handed the backend a product and a LABEL.  The backend
re-parsed the property out of the product and selected the assert by label;
nothing ever compared the Job's `sentence', `source_entry', `instance',
`module', premises or setup against the product actually being compiled.  A
caller could keep the label, rewrite the sentence, recompute `job_id', and get
a self-consistent Job that passed every check -- while the adapter solved the
product's own property and wrote a Result carrying the invented description.
`job_id' does not save that: it identifies the description faithfully, and
says nothing about whether the description is of the thing being compiled.

So the parser lives here, ONE copy, imported by the generator that writes Jobs
and by the adapter that runs them.  The adapter builds a manifest from the
SNAPSHOTTED product -- the bytes the engine will actually read -- and refuses
before any backend starts when the Job and the manifest disagree.

A manifest is a fact about a file.  It is not a judgment about the property,
and it does not decide whether the property holds.
"""

import hashlib
import json
import os
import re

# How often a scanning loop asks whether the work deadline has gone. The
# worst overshoot between two checks is one block or this many lines; the
# hard stop is the cancellable worker in engines/attempt.py (review B2-2).
READ_BLOCK = 1 << 20
SCAN_LINES = 100

HEADER = {
    "module": re.compile(r"^// module:\s+(\S+)", re.M),
    "instance": re.compile(r"^// instance:\s+(\S+)", re.M),
    "boundary": re.compile(r"^// boundary:\s+(\S+)(?:\s+\((.*)\))?\s*$", re.M),
    "depth": re.compile(r"^// depth:\s+(\d+)", re.M),
    "binary": re.compile(r"^// binary:\s+([0-9a-f]{64})", re.M),
}
WRAPPER = re.compile(r"^module\s+(\w+)\s*\(", re.M)
# The entry's first line. The body is read by scanning to the closing `);',
# not by a regex: a property is pretty-printed over as many lines as it needs
# and the last one carries the `);' with it, which no single pattern reads
# without also swallowing the next entry.
ENTRY_HEAD = re.compile(
    r"^  (?P<label>\w+):\s+(?P<keyword>assert|assume)\s+property\s+"
    r"\(@\((?P<edge>posedge|negedge)\s+(?P<clock>\w+)\)\s*$")
DERIVED = re.compile(r"^  // premise:\s+(.*)$", re.M)


def sha256(path, checkpoint=None):
    """The file's hash, in bounded blocks with the deadline checked between.

    The manifest's own hash used to be an unbounded whole-file read on a
    path the budget already governed (review B2-1).
    """
    if not path or not os.path.exists(path):
        return None
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        while True:
            if checkpoint is not None:
                checkpoint("manifest")
            block = handle.read(READ_BLOCK)
            if not block:
                break
            digest.update(block)
    return digest.hexdigest()


def comment_field(comments, name):
    match = re.search(r"^  // %s:\s*(.*)$" % re.escape(name), comments, re.M)
    return match.group(1).strip() if match else None


def route_pairs(comments):
    """The `//   a -> b' lines under a `route:' line, in order."""
    return re.findall(r"^  //   (\S+ -> \S+)$", comments, re.M)


def read_text(path, checkpoint=None, phase="read"):
    """The whole file, read in bounded blocks with the deadline checked.

    `open(path).read()' is one unbounded operation: on a large product it can
    run past the attempt's total limit with nothing able to stop it (review
    B2.1). This reads in blocks and checks between them, so the worst
    overshoot is one block.
    """
    chunks = []
    with open(path, "rb") as handle:
        while True:
            if checkpoint is not None:
                checkpoint(phase)
            block = handle.read(READ_BLOCK)
            if not block:
                break
            chunks.append(block)
    return b"".join(chunks).decode("utf-8", "replace")


def parse_product(path, checkpoint=None):
    text = read_text(path, checkpoint, "manifest")
    head = {}
    for name, pattern in HEADER.items():
        match = pattern.search(text)
        head[name] = match.group(1) if match else None
    boundary = HEADER["boundary"].search(text)
    head["boundary_spec"] = boundary.group(2) if boundary and boundary.group(2) else None
    wrapper = WRAPPER.search(text)
    head["wrapper"] = wrapper.group(1) if wrapper else None
    head["derived_premises"] = DERIVED.findall(text)

    entries = []
    lines = text.splitlines()
    comments = []
    index = 0
    while index < len(lines):
        if checkpoint is not None and index % SCAN_LINES == 0:
            checkpoint("manifest")
        line = lines[index]
        if line.lstrip().startswith("//"):
            comments.append(line)
            index += 1
            continue
        match = ENTRY_HEAD.match(line)
        if match is None:
            if not line.strip():
                pass          # a blank line does not end the comment block
            else:
                comments = []  # any other code line does
            index += 1
            continue
        body = []
        index += 1
        while index < len(lines):
            body.append(lines[index])
            if lines[index].rstrip().endswith(");"):
                index += 1
                break
            index += 1
        block = "\n".join(comments)
        text_of = " ".join(" ".join(body).split())
        entries.append({
            "label": match.group("label"),
            "keyword": match.group("keyword"),
            "clock": match.group("clock"),
            "clock_edge": match.group("edge"),
            # The sentence as the file states it, minus the closing `);'.
            "body": text_of[:-2].strip() if text_of.endswith(");") else text_of,
            "source_entry": comment_field(block, "from"),
            "route": comment_field(block, "route"),
            "route_pairs": route_pairs(block),
            "arrival": comment_field(block, "arrival"),
            "premises": (comment_field(block, "premises") or "").split(),
            "proof": comment_field(block, "proof"),
            # A `guarantee:' line marks an assume this tool PROVED at a child
            # and carried here. It is the reader's half of SPEC-lift D3: the
            # id is parseable, so the premise's identity in the Job can be
            # bound to the sentence actually compiled, rather than to a
            # comment a human would have to read.
            "guarantee": comment_field(block, "guarantee"),
            "environment_relation": comment_field(block, "environment-relation"),
            "design_binding": (json.loads(comment_field(block, "design-binding"))
                               if comment_field(block, "design-binding") else None),
        })
        comments = []
    return head, entries


def reset_of(head, entries):
    """The reset the product states, from the derived-premise line.

    Read, not guessed: the line is written by prove::environment() and names
    the boundary entry it came from. When there is none the field says so
    rather than naming a signal nobody stated.
    """
    for line in head["derived_premises"]:
        match = re.search(r"reset asserted at the initial instant, from `(\S+)'", line)
        if match:
            return {"kind": "reset-contract", "source_entry": match.group(1),
                    "initial_state": "reset-asserted-at-0", "text": line}
    # NOT `none'. The product states a reset contract or it states nothing;
    # it never states that there is no reset. `not-provided' is the fact,
    # and the model that follows from it is an unconstrained initial state.
    return {"kind": "not-provided", "source_entry": None,
            "initial_state": "unconstrained", "text": None}


def clock_model_of(entry, assumes):
    """What the product DECLARES about clocks at this target.

    The target sentence names one clock; each premise the target carries
    names its own. When they agree the Job says so and gives U3 the single
    clock it needs for a sampling relation. When they disagree the Job says
    that instead. Nothing here is inferred from a waveform.
    """
    clocks = {entry["clock"]}
    for label in entry["premises"]:
        assume = assumes.get(label)
        if assume:
            clocks.add(assume["clock"])
    clocks.discard(None)
    if not clocks:
        return "not-provided"
    return "single-declared-clock" if len(clocks) == 1 \
        else "multiple-declared-clocks"




def sha256_text(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def design_binding_ref(binding):
    if not binding:
        return None
    return "design-binding:" + sha256_text(json.dumps(binding, sort_keys=True, separators=(",", ":")))


def check_design_binding(stated, landing):
    """Check the actual sentence against the original typed input equality.

    Graph fixed_bindings are the frontend's original invar port relations,
    not property-derived promises. The finite checker independently parses
    the printed constraint; a name/comment or self-hash cannot establish it.
    """
    import local_contracts as relations
    binding = stated.get("design_binding") or {}
    if (binding.get("schema") != "consflow-design-binding/1" or
            binding.get("instance") != landing.get("instance") or
            binding.get("module") != landing.get("module") or
            binding.get("relation") not in landing.get("fixed_bindings", [])):
        return False, "design binding has no matching original instance input equality"
    equality = binding["relation"]
    expected_id = "Verilog::$root." + binding["instance"] + "." + binding.get("port", "")
    if (equality.get("id") != "=" or len(equality.get("sub", [])) != 2 or
            relations.identifier(equality["sub"][0]) != expected_id):
        return False, "design binding does not identify the exact input port"
    try:
        r = relations.Relations({"format": "veval-transport-certificate/1",
                                 "evidence": {"equalities": [equality]}})
        # All RHS dimensions must be constants. A computed/open relation is
        # not promoted to a fixed design fact by this interface.
        if any(bit[0] != "$constant" for bit in r.bits(equality["sub"][1])):
            return False, "design binding is not a constant input relation"
        # The only fixed-fact sentence is whole-input == a defined integer
        # literal. Handle SV's unsized decimal (at least signed 32 bits)
        # separately from sized literals, including comparison extension.
        match = re.fullmatch(r"\s*%s\s*==\s*(-?\d+|\d+'[sS]?[bBhHdD][0-9a-fA-F_]+)\s*" %
                             re.escape(binding["port"]), stated["text"])
        if not match:
            return False, "design binding sentence is outside whole-port constant equality grammar"
        literal = match.group(1)
        lhs = r.bits(equality["sub"][1]); lhs_width = len(lhs)
        lhs_value = sum(bit[1] << i for i, bit in enumerate(lhs))
        lhs_signed = relations.typename(equality["sub"][0])["id"] == "signedbv"
        if "'" in literal:
            sized = re.fullmatch(r"(\d+)'([sS]?)([bBhHdD])([0-9a-fA-F_]+)", literal)
            rhs_width = int(sized.group(1)); rhs_signed = bool(sized.group(2))
            rhs_value = int(sized.group(4).replace("_", ""), {"b": 2, "h": 16, "d": 10}[sized.group(3).lower()])
        else:
            rhs_value = int(literal); rhs_width = max(32, rhs_value.bit_length() + 1); rhs_signed = True
        if not lhs_width or not rhs_width:
            return False, "design binding has unresolved literal/port width"
        rhs_value %= 1 << rhs_width
        if lhs_signed and rhs_signed:
            if lhs_value & (1 << (lhs_width - 1)):
                lhs_value -= 1 << lhs_width
            if rhs_value & (1 << (rhs_width - 1)):
                rhs_value -= 1 << rhs_width
        if lhs_value != rhs_value:
            return False, "compiled design binding contradicts original constant equality"
    except (relations.Unsupported, ValueError, KeyError) as exc:
        return False, "design binding check unsupported: %s" % exc
    return True, None


def manifest(path, checkpoint=None):
    """What the product itself says, from the bytes at `path'.

    The keys are the ones a Job claims about its target, so that the two can
    be compared field by field rather than by a single opaque digest -- a
    mismatch has to be able to name which field is wrong.
    """
    head, entries = parse_product(path, checkpoint)
    assume_entries = [e for e in entries if e["keyword"] == "assume"]
    assert_entries = [e for e in entries if e["keyword"] == "assert"]
    # DUPLICATE LABELS ARE NOT COLLAPSED. Building these maps with a dict
    # kept the LAST entry of a repeated label while sby went on compiling
    # both, and left the adapter with no unique selector for a repeated
    # assert (review B1-1). They are counted here and refused in `verify'.
    duplicates = {
        "assume": sorted({e["label"] for e in assume_entries
                          if [x["label"] for x in assume_entries].count(
                              e["label"]) > 1}),
        "assert": sorted({e["label"] for e in assert_entries
                          if [x["label"] for x in assert_entries].count(
                              e["label"]) > 1}),
    }
    assumes = {e["label"]: e for e in assume_entries}
    targets = {}
    for entry in assert_entries:
        targets[entry["label"]] = {
            "label": entry["label"],
            "source_entry": entry["source_entry"],
            "sentence": entry["body"],
            "sentence_sha256": sha256_text(entry["body"] or ""),
            "clock": entry["clock"],
            "clock_edge": entry["clock_edge"],
            "clock_model": clock_model_of(entry, assumes),
            "premises": list(entry["premises"]),
        }
    return {
        "path": os.path.abspath(path),
        "sha256": sha256(path, checkpoint),
        "instance": head["instance"],
        "module": head["module"],
        "top": head["wrapper"],
        "reset": reset_of(head, entries),
        "assert_labels": sorted(targets),
        "assume_labels": sorted(assumes),
        # WHAT THE BACKENDS ACTUALLY COMPILE. sby's build_wrapper emits an
        # assume for EVERY assume block in the file -- it filters asserts by
        # the selected target and nothing else -- and ebmc is handed the whole
        # product. So the environment a target is solved in is the file's
        # whole assume set, which can be a superset of the `// premises:'
        # line under that target (review B1-1). In file order.
        "compiled_assumes": [e["label"] for e in assume_entries],
        "duplicate_labels": duplicates,
        "targets": targets,
        # EVERY ASSUME'S FULL CONTENT, not just its name (review B1). The
        # parser had these all along and the first cut of `verify' compared
        # only the label set, so a caller could keep the name and rewrite
        # what the premise SAYS, where it came from, how it arrived and what
        # the run recorded about it.
        "assumes": {label: {
            "label": label,
            "text": entry["body"],
            "source_entry": entry["source_entry"],
            "route": entry["route"],
            "arrival": entry["arrival"],
            "discharge_status": entry["proof"],
            "clock": entry["clock"],
            "clock_edge": entry["clock_edge"],
            "guarantee": entry["guarantee"],
            "environment_relation": entry["environment_relation"],
            "design_binding": entry["design_binding"],
        } for label, entry in assumes.items()},
        # The assumes that are lifted guarantees, by label. They are compiled
        # like any other assume; what distinguishes them is that the file
        # says which proof they stand on.
        "lifted_assumes": {label: entry["guarantee"]
                           for label, entry in assumes.items()
                           if entry["guarantee"]},
        # AND EVERY DERIVED PREMISE, in the order the product states them.
        # The first cut looked only at the reset line, so a product stating
        # two derived premises had one of them unchecked.
        "derived_premises": list(head["derived_premises"]),
    }


# What the adapter compares, and the message when it does not match. `job' is
# the path inside the Job; `read' is how to get the same fact out of the
# manifest's target row.
COMPARED = (
    ("target.source_entry", lambda job, row, m: row["source_entry"]),
    ("target.instance",     lambda job, row, m: m["instance"]),
    ("target.module",       lambda job, row, m: m["module"]),
    ("target.top",          lambda job, row, m: m["top"]),
    ("target.sentence",     lambda job, row, m: row["sentence"]),
    ("setup.clock",         lambda job, row, m: row["clock"]),
    ("setup.clock_edge",    lambda job, row, m: row["clock_edge"]),
    ("setup.clock_model",   lambda job, row, m: row["clock_model"]),
)


def _at(document, path):
    node = document
    for key in path.split("."):
        if not isinstance(node, dict) or key not in node:
            return None
        node = node[key]
    return node


def duplicate_errors(manifest_of_product):
    """Repeated labels, refused before anything is compiled (review B1-1)."""
    errors = []
    for kind in ("assert", "assume"):
        repeated = manifest_of_product["duplicate_labels"][kind]
        if repeated:
            errors.append({
                "path": "product.%s_labels" % kind,
                "reason": "the product states %s more than once: %s. A "
                          "repeated assert has no unique selector and a "
                          "repeated assume is compiled twice."
                          % (kind, ", ".join(repeated))})
    return errors


def verify(job, manifest_of_product):
    """[] when the Job describes this product, else a list of mismatches.

    Every entry is {path, reason}, the same shape validate_job returns, so a
    caller reports both the same way.
    """
    errors = duplicate_errors(manifest_of_product)
    if errors:
        return errors
    label = job["target"]["label"]
    row = manifest_of_product["targets"].get(label)
    if row is None:
        return [{"path": "target.label",
                 "reason": "the product states no assert %r; it states %s"
                           % (label,
                              ", ".join(manifest_of_product["assert_labels"])
                              or "none")}]

    for path, read in COMPARED:
        want = read(job, row, manifest_of_product)
        got = _at(job, path)
        if got != want:
            errors.append({"path": path,
                           "reason": "the Job says %r; the product this "
                                     "attempt compiles says %r" % (got, want)})

    # THE HASH HAS TO BE OF THE SENTENCE IT IS BESIDE. A stale one means the
    # sentence was edited by something that did not re-derive it.
    claimed = job["target"]["sentence_sha256"]
    own = sha256_text(job["target"]["sentence"] or "")
    if claimed != own:
        errors.append({"path": "target.sentence_sha256",
                       "reason": "%s is not the hash of the sentence beside "
                                 "it (%s)" % (claimed, own)})

    errors += _premise_errors(job, manifest_of_product, row)

    reset = manifest_of_product["reset"]
    for key in ("kind", "source_entry", "initial_state", "text"):
        if job["setup"]["reset"][key] != reset[key]:
            errors.append({"path": "setup.reset." + key,
                           "reason": "the Job says %r; the product says %r"
                                     % (job["setup"]["reset"][key],
                                        reset[key])})
    return errors


# What the product itself states about a transported premise, and can
# therefore be checked. `evidence_ref' is NOT here: it names where the run
# recorded the discharge status, which is the caller's provenance and not
# something the product file says. The contract calls it a caller claim.
PREMISE_FIELDS = ("text", "source_entry", "route", "arrival",
                  "discharge_status", "clock", "clock_edge")

CALLER_CLAIMS = ("evidence_ref",)


def _premise_errors(job, manifest_of_product, row):
    """Both directions, every field, no duplicates (review B1)."""
    errors = []
    # THE SET THE BACKENDS ACTUALLY COMPILE, not the target's `// premises:'
    # line. That line names which assumes were transported TO this target;
    # sby emits every assume block in the file and ebmc compiles the whole
    # product, so an assume the line does not mention is still in force
    # (review B1-1). The Job has to carry all of them, and say which is
    # which in `scope'.
    # The transported set excludes the lifted ones: a guarantee is not an
    # assume the boundary transported here, and counting it in that set
    # would make every Job carrying one look wrong.
    environment_labels = {label for label, p in manifest_of_product["assumes"].items() if p.get("environment_relation")}
    fixed_labels = {label for label, p in manifest_of_product["assumes"].items() if p.get("design_binding")}
    lifted_labels = set(manifest_of_product.get("lifted_assumes") or {}) | environment_labels | fixed_labels
    compiled = [name for name in manifest_of_product["compiled_assumes"]
                if name not in lifted_labels]
    named = set(row["premises"])
    carried = [p for p in job["premises"]
               if p["kind"] == "transported-assume"]

    names = [p["label"] for p in carried]
    if sorted(names) != sorted(compiled):
        errors.append({"path": "premises",
                       "reason": "the Job carries transported premises %s; "
                                 "the backends compile %s with this product"
                                 % (sorted(names) or "none",
                                    sorted(compiled) or "none")})
    if len(set(names)) != len(names):
        errors.append({"path": "premises",
                       "reason": "a transported premise is carried more than "
                                   "once: %s" % sorted(names)})

    fixed = [p for p in job["premises"] if p["kind"] == "design-binding"]
    if {p.get("label") for p in fixed} != fixed_labels or len(fixed) != len(fixed_labels):
        errors.append({"path": "premises", "reason": "design binding premise set differs from actual product"})
    for entry in fixed:
        stated = manifest_of_product["assumes"].get(entry.get("label"), {})
        expected = design_binding_ref(stated.get("design_binding"))
        for field, value in (("text", stated.get("text")), ("clock", stated.get("clock")),
                             ("clock_edge", stated.get("clock_edge")), ("source_entry", None),
                             ("scope", "derived-from-design"), ("evidence_ref", expected)):
            if entry.get(field) != value:
                errors.append({"path": "premises[%s].%s" % (entry.get("label"), field),
                               "reason": "design binding differs from compiled product"})

    # LIFTED GUARANTEES ARE COMPILED ASSUMES TOO, and they are checked
    # against the file that carries them: the label has to be there, the
    # sentence has to match, and the `guarantee:' id in the product has to be
    # the `evidence_ref' in the Job. Otherwise a Job could name a proof the
    # inserted assume knows nothing about (SPEC-lift D3).
    lifted = [p for p in job["premises"] if p["kind"] == "lifted-guarantee"]
    stated_lifted = manifest_of_product.get("lifted_assumes") or {}
    for entry in lifted:
        label = entry.get("label")
        if label not in stated_lifted:
            errors.append({
                "path": "premises[%s]" % label,
                "reason": "the Job carries a lifted guarantee %r; the product "
                          "this attempt compiles states no such guarantee "
                          "(it states %s)"
                          % (label, sorted(stated_lifted) or "none")})
            continue
        if entry.get("evidence_ref") != stated_lifted[label]:
            errors.append({
                "path": "premises[%s].evidence_ref" % label,
                "reason": "the Job names %r; the assume actually compiled "
                          "names %r" % (entry.get("evidence_ref"),
                                        stated_lifted[label])})
        stated = manifest_of_product["assumes"][label]
        for field in ("text", "clock", "clock_edge"):
            if entry.get(field) != stated[field]:
                errors.append({
                    "path": "premises[%s].%s" % (label, field),
                    "reason": "the Job says %r; the compiled assume says %r"
                              % (entry.get(field), stated[field])})
    for label in sorted(stated_lifted):
        if not any(p.get("label") == label for p in lifted):
            errors.append({
                "path": "premises",
                "reason": "the product compiles a lifted guarantee %r that "
                          "the Job does not carry" % label})

    environment = [p for p in job["premises"] if p["kind"] == "environment-relation"]
    if sorted(p["label"] for p in environment) != sorted(environment_labels):
        errors.append({"path": "premises", "reason": "environment relation set differs from compiled product"})
    for entry in environment:
        label = entry.get("label")
        stated = manifest_of_product["assumes"].get(label) or {}
        for field in ("text", "clock", "clock_edge", "source_entry", "discharge_status", "route", "arrival"):
            if entry.get(field) != stated.get(field):
                errors.append({"path": "premises[%s].%s" % (label, field), "reason": "environment relation differs from compiled product"})
        if entry.get("evidence_ref") != stated.get("environment_relation"):
            errors.append({"path": "premises[%s].evidence_ref" % label, "reason": "environment relation evidence differs from compiled product"})

    by_label = {}
    for entry in carried:
        by_label.setdefault(entry["label"], entry)
    for label in compiled:
        entry = by_label.get(label)
        if entry is None:
            continue                      # already reported by the set check
        stated_facts = manifest_of_product["assumes"].get(label)
        if stated_facts is None:
            errors.append({"path": "premises",
                           "reason": "the target names premise %r and the "
                                     "product states no assume by that name"
                                     % label})
            continue
        for field in PREMISE_FIELDS:
            if entry.get(field) != stated_facts[field]:
                errors.append({
                    "path": "premises[%s].%s" % (label, field),
                    "reason": "the Job says %r; the product states %r"
                              % (entry.get(field), stated_facts[field])})
        # AND ITS SCOPE: whether this target's own line names it, or it is
        # merely compiled alongside. D1 asks for each premise's applicable
        # scope, and the two are not the same environment claim.
        scope = "named-by-target" if label in named else "compiled-with-product"
        if entry.get("scope") != scope:
            errors.append({
                "path": "premises[%s].scope" % label,
                "reason": "the Job says %r; this product %s it at this target"
                          % (entry.get("scope"),
                             "names" if label in named
                             else "does not name")})

    # DERIVED PREMISES, BOTH WAYS AND IN ORDER. One-directional checking let
    # a caller delete the product's reset-derived premise without a
    # mismatch, and a product stating two of them had the second unchecked.
    job_derived = [p["text"] for p in job["premises"] if p["kind"] == "derived"]
    product_derived = list(manifest_of_product["derived_premises"])
    if job_derived != product_derived:
        errors.append({"path": "premises",
                       "reason": "the Job's derived premises are %s; the "
                                 "product states %s, in that order"
                                 % (job_derived or "none",
                                    product_derived or "none")})
    return errors


def verified_premises(manifest_of_product, label):
    """The premise facts the product states, for a Result to be built from."""
    row = manifest_of_product["targets"].get(label) or {}
    named = set(row.get("premises") or [])
    out = [{"kind": "derived", "label": None, "text": text,
            "scope": "derived-from-design"}
           for text in manifest_of_product["derived_premises"]]
    for name in manifest_of_product["compiled_assumes"]:
        stated = manifest_of_product["assumes"].get(name)
        if stated is None:
            out.append({"kind": "transported-assume", "label": name,
                        "text": None, "scope": "named-but-absent"})
            continue
        entry = {"kind": "transported-assume"}
        entry.update(stated)
        if stated.get("design_binding"):
            entry.update(kind="design-binding", scope="derived-from-design",
                         evidence_ref=design_binding_ref(stated["design_binding"]))
            out.append(entry)
            continue
        entry["scope"] = ("named-by-target" if name in named
                          else "compiled-with-product")
        # A LIFTED GUARANTEE IS NOT A TRANSPORTED ASSUME. Both are compiled,
        # and only one of them was proved by this tool somewhere else; a
        # Result that called the second one the first would misdescribe what
        # its verdict stands on (SPEC-lift D3).
        if stated.get("guarantee"):
            entry["kind"] = "lifted-guarantee"
            entry["scope"] = "compiled-with-product"
            entry["evidence_ref"] = stated["guarantee"]
        if stated.get("environment_relation"):
            entry["kind"] = "environment-relation"
            entry["scope"] = "compiled-with-product"
            entry["evidence_ref"] = stated["environment_relation"]
        out.append(entry)
    return out


def summary(manifest_of_product, label):
    """The part of a manifest a Result keeps: the facts that were verified."""
    row = manifest_of_product["targets"].get(label) or {}
    return {
        "path": manifest_of_product["path"],
        "sha256": manifest_of_product["sha256"],
        "instance": manifest_of_product["instance"],
        "module": manifest_of_product["module"],
        "top": manifest_of_product["top"],
        "label": label,
        "source_entry": row.get("source_entry"),
        "sentence_sha256": row.get("sentence_sha256"),
        "clock": row.get("clock"),
        "clock_edge": row.get("clock_edge"),
        "clock_model": row.get("clock_model"),
        "premises": list(row.get("premises") or []),
        "compiled_assumes": list(manifest_of_product["compiled_assumes"]),
        # The verified facts themselves, so a Result is built from what the
        # product states rather than from the Job's account of it (B1).
        "verified_premises": verified_premises(manifest_of_product, label),
        "derived_premises": list(manifest_of_product["derived_premises"]),
        "reset_kind": manifest_of_product["reset"]["kind"],
        "initial_state": manifest_of_product["reset"]["initial_state"],
    }
