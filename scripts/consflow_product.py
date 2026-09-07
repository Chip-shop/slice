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
import os
import re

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


def sha256(path):
    if not path or not os.path.exists(path):
        return None
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def comment_field(comments, name):
    match = re.search(r"^  // %s:\s*(.*)$" % re.escape(name), comments, re.M)
    return match.group(1).strip() if match else None


def route_pairs(comments):
    """The `//   a -> b' lines under a `route:' line, in order."""
    return re.findall(r"^  //   (\S+ -> \S+)$", comments, re.M)


def parse_product(path):
    text = open(path).read()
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


def manifest(path):
    """What the product itself says, from the bytes at `path'.

    The keys are the ones a Job claims about its target, so that the two can
    be compared field by field rather than by a single opaque digest -- a
    mismatch has to be able to name which field is wrong.
    """
    head, entries = parse_product(path)
    assumes = {e["label"]: e for e in entries if e["keyword"] == "assume"}
    targets = {}
    for entry in entries:
        if entry["keyword"] != "assert":
            continue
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
        "sha256": sha256(path),
        "instance": head["instance"],
        "module": head["module"],
        "top": head["wrapper"],
        "reset": reset_of(head, entries),
        "assert_labels": sorted(targets),
        "assume_labels": sorted(assumes),
        "targets": targets,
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


def verify(job, manifest_of_product):
    """[] when the Job describes this product, else a list of mismatches.

    Every entry is {path, reason}, the same shape validate_job returns, so a
    caller reports both the same way.
    """
    errors = []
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

    # THE PREMISES THE PRODUCT PLANTS AT THIS TARGET, by name. The Job may
    # also carry derived environment conditions, which the product states in
    # its own `premise:' lines rather than per target.
    carried = sorted(p["label"] for p in job["premises"]
                     if p["kind"] == "transported-assume" and p["label"])
    stated = sorted(row["premises"])
    if carried != stated:
        errors.append({"path": "premises",
                       "reason": "the Job carries %s; the product plants %s "
                                 "at this target" % (carried or "none",
                                                     stated or "none")})

    derived = [p for p in job["premises"] if p["kind"] == "derived"]
    product_derived = ([manifest_of_product["reset"]["text"]]
                       if manifest_of_product["reset"]["text"] else [])
    for entry in derived:
        if entry["text"] not in product_derived and product_derived:
            errors.append({"path": "premises",
                           "reason": "the Job carries a derived premise the "
                                     "product does not state: %r"
                                     % entry["text"]})

    reset = manifest_of_product["reset"]
    for key in ("kind", "source_entry", "initial_state", "text"):
        if job["setup"]["reset"][key] != reset[key]:
            errors.append({"path": "setup.reset." + key,
                           "reason": "the Job says %r; the product says %r"
                                     % (job["setup"]["reset"][key],
                                        reset[key])})
    return errors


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
        "reset_kind": manifest_of_product["reset"]["kind"],
        "initial_state": manifest_of_product["reset"]["initial_state"],
    }
