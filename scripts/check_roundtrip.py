#!/usr/bin/env python3
"""Check a transport landing without using any of the code that produced it.

The tool already reports a round trip: substitute sigma forward, substitute it
back, see whether the property returns. That check shares `substituteAtoms'
with the transport it is checking, so what it actually establishes is that the
rewriting is INJECTIVE. A rewriter that is consistently wrong -- a segment
offset one bit out, applied the same way in both directions -- passes it every
time. Reporting 796/796 from it and calling the transport verified would be
reporting the strength of the check as the strength of the result.

So this shares nothing with it. Different language, different process,
different derivation:

  * it reads the RAW elaborated equalities out of the certificate and builds
    its own sigma, with its own union-find, from scratch. It never reads
    `claimed_substitution' to decide anything -- only to disagree with it.
  * it applies that map forward to the source tree with its own recursive
    substitution, and requires structural equality with the transported tree.
  * where the tool rebased bit selects, it derives the runs from the raw
    equalities -- concatenation operands most significant first, so the last
    one sits at the port's bit zero -- and recomputes the offsets itself. The
    recorded segments are never read.
  * an atom it can derive no binding for is left unmapped, not excused: if
    the tool renamed it anyway the trees differ and the landing is a
    MISMATCH.

Three outcomes, and the third is the one that matters:

  verified     rebuilt independently, and the trees agree.
  MISMATCH     they do not agree. A finding.
  unverified   this checker could not rebuild the mapping -- evidence missing
               from the certificate, or a construct it does not implement.
               NOT a pass. `--require-all' makes it an exit failure, which is
               how the A6 gate is written: 796/796 verified, not "no
               mismatches found". The two differ exactly when the exported
               evidence is too small, which is the one failure a checker
               cannot detect from the inside.

A worked example of why the third outcome earns its place: the first run of
this checker used "equal" for the equality id, which is "=". Nothing matched,
every alias class became a singleton, and all ten landings came back
unverified. Had the default been to pass what could not be checked, that run
would have read 10 of 10 clean.

  scripts/check_roundtrip.py cert.json --require-all
  scripts/check_roundtrip.py cert.json --corrupt drop-entry   # must FAIL
"""
import argparse
import collections
import copy
import json
import sys


# ---- the irep tree, as this checker chooses to read it --------------------
#
# `{"id": ..., "sub": [...], "namedSub": {...}}'. The serializer is shared
# with the tool -- a checker has to read the same trees, and a serializer that
# lost information would show up as trees that fail to compare equal, never as
# a transport that wrongly passes. The rewriter is not shared, and that is the
# part that matters.

def node_id(node):
    return node.get("id", "")


def sub(node):
    return node.get("sub", [])


def named(node, key):
    return node.get("namedSub", {}).get(key)


def symbol_name(node):
    """The identifier of a symbol node, or None if this is not one."""
    if node_id(node) not in ("symbol", "next_symbol"):
        return None
    identifier = named(node, "identifier")
    return node_id(identifier) if identifier else None


def strip_casts(node):
    while node_id(node) == "typecast" and len(sub(node)) == 1:
        node = sub(node)[0]
    return node


def canonical(node):
    """A comparable form: the tree with source locations dropped.

    Locations differ between the two ends for reasons that have nothing to do
    with whether the property was carried correctly -- the transported monitor
    is built by rewriting, so its nodes carry whatever location the rewriter
    happened to attach. Comparing them would fail every landing and prove
    nothing.
    """
    out = {"id": node_id(node)}
    children = [canonical(child) for child in sub(node)]
    if children:
        out["sub"] = children
    keep = {}
    for key, value in sorted(node.get("namedSub", {}).items()):
        if key in ("#source_location", "#C_source_location"):
            continue
        keep[key] = canonical(value)
    if keep:
        out["namedSub"] = keep
    return out


def same(left, right):
    return canonical(left) == canonical(right)


# ---- sigma, rebuilt --------------------------------------------------------

class Classes:
    """Union-find over signal names. Written here, not imported."""

    def __init__(self):
        self.parent = {}

    def find(self, name):
        self.parent.setdefault(name, name)
        root = name
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[name] != root:
            self.parent[name], name = root, self.parent[name]
        return root

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.parent[ra] = rb

    def members(self):
        groups = collections.defaultdict(list)
        for name in self.parent:
            groups[self.find(name)].append(name)
        return groups


def rebuild(equalities):
    """Alias classes and the type each name was seen with.

    An equality between two bare signals says they are the same net, whichever
    way round it is written and whichever of them happens to be a port. That
    is the whole of the derivation: no notion of `binding', no direction, no
    port list -- those are the tool's reading, and re-using them is what would
    make this a second consumer of the same possibly-wrong reading.
    """
    classes = Classes()
    types = {}

    def learn(node):
        name = symbol_name(node)
        if name and named(node, "type") is not None:
            types.setdefault(name, named(node, "type"))
        for child in sub(node):
            learn(child)

    for equality in equalities:
        learn(equality)

    for equality in equalities:
        # The id is `=', not `equal'. Written out rather than guessed: an id
        # that never matches makes every class a singleton, every landing
        # `unverified', and nothing else -- which is the right direction to
        # fail in, and is how this was caught, but it checks nothing.
        if node_id(equality) != "=" or len(sub(equality)) != 2:
            continue
        left, right = strip_casts(sub(equality)[0]), strip_casts(sub(equality)[1])
        left_name, right_name = symbol_name(left), symbol_name(right)
        for node, name in ((left, left_name), (right, right_name)):
            if name and named(node, "type") is not None:
                types.setdefault(name, named(node, "type"))
        # Only symbol-to-symbol. A port bound to a computed term is not a
        # rename and must not become one -- that refusal is the soundness
        # property this checker exists to police, so it is enforced here too
        # rather than assumed of the tool.
        if left_name and right_name:
            classes.union(left_name, right_name)

    return classes, types


def width(node):
    """The bit width a node's type declares, or None."""
    type_node = named(node, "type")
    if not type_node:
        return None
    declared = type_node.get("namedSub", {}).get("width")
    return int(node_id(declared)) if declared else None


def constant_value(node):
    if node_id(node) != "constant":
        return None
    value = named(node, "value")
    try:
        return int(node_id(value))
    except (TypeError, ValueError):
        return None


def as_run(node):
    """`extractbits<w>(sym, #lo)' -> (sym, lo, w), else None."""
    node = strip_casts(node)
    if node_id(node) != "extractbits" or len(sub(node)) != 2:
        return None
    name = symbol_name(strip_casts(sub(node)[0]))
    low = constant_value(sub(node)[1])
    bits = width(node)
    if name is None or low is None or bits is None:
        return None
    return name, low, bits


def slice_bindings(equalities, inside):
    """signal -> [(port, [(port_lo, sig_lo, width), ...])].

    Derived here, from the equalities, with this checker's own reading of a
    concatenation: operands are most significant first, so the LAST one sits
    at the port's bit zero. A binding that mixes signals, pads with a
    constant, or indexes dynamically yields nothing -- and yielding nothing
    means the landing goes to `unverified', never to a pass.
    """
    found = collections.defaultdict(list)
    for equality in equalities:
        if node_id(equality) != "=" or len(sub(equality)) != 2:
            continue
        for port_side, value_side in ((0, 1), (1, 0)):
            port = symbol_name(strip_casts(sub(equality)[port_side]))
            if port is None or not inside(port):
                continue
            value = strip_casts(sub(equality)[value_side])

            operands = (sub(value) if node_id(value) == "concatenation"
                        else [value])
            segments, source, position, ok = [], None, 0, True
            for operand in reversed(operands):
                run = as_run(operand)
                if run is None:
                    ok = False
                    break
                name, low, bits = run
                if source is None:
                    source = name
                elif source != name:
                    ok = False
                    break
                segments.append((position, low, bits))
                position += bits
            if ok and source and segments:
                found[source].append((port, segments))
    return found


def rebase(node, slices, types):
    """Move bit selects onto the port, computing the offsets here.

    The tool records the segments it used; those are deliberately not read.
    This recomputes them from the equalities and rewrites independently, so a
    segment offset one bit out shows up as trees that do not match.
    """
    run = as_run(node)
    if run is not None:
        name, low, bits = run
        for port, segments in slices.get(name, []):
            for port_lo, sig_lo, seg_width in segments:
                if low < sig_lo or low + bits > sig_lo + seg_width:
                    continue
                moved = copy.deepcopy(node)
                moved["sub"] = [
                    symbol_node(port, types.get(port)),
                    {"id": "constant",
                     "namedSub": {"type": {"id": "integer"},
                                  "value": {"id": str(port_lo + low - sig_lo)}}},
                ]
                return moved, True
        return node, False

    changed = False
    out = dict(node)
    if "sub" in node:
        kids = [rebase(child, slices, types) for child in node["sub"]]
        out["sub"] = [k for k, _ in kids]
        changed = any(c for _, c in kids)
    if "namedSub" in node:
        kids = {k: rebase(v, slices, types) for k, v in node["namedSub"].items()}
        out["namedSub"] = {k: v for k, (v, _) in kids.items()}
        changed = changed or any(c for _, (_, c) in kids.items())
    return out, changed


def substitute(node, mapping):
    """Rename atoms. This checker's own recursion, deliberately."""
    name = symbol_name(node)
    if name is not None and node_id(node) == "symbol" and name in mapping:
        return copy.deepcopy(mapping[name])
    out = dict(node)
    if "sub" in node:
        out["sub"] = [substitute(child, mapping) for child in node["sub"]]
    if "namedSub" in node:
        out["namedSub"] = {k: substitute(v, mapping)
                           for k, v in node["namedSub"].items()}
    return out


def symbol_node(name, type_node):
    node = {"id": "symbol", "namedSub": {"identifier": {"id": name}}}
    if type_node is not None:
        node["namedSub"]["type"] = type_node
    return node


# ---- the check -------------------------------------------------------------

def check(landing, classes, types, equalities):
    """(status, detail). Never returns a pass it could not establish."""
    source, transported = landing["source"], landing["transported"]

    # The two namings have to be related, and this checker relates them with
    # its own rule rather than being handed the mapping. Landings name the
    # instance the way a reader would (`reason_unit.u_slice'); the elaborated
    # equalities carry the frontend's identifiers
    # (`Verilog::$root.reason_unit.u_slice.rst'). A name is inside the
    # instance when the instance path appears in it at a component boundary.
    path = landing["instance"]

    def inside(name):
        return name.startswith(path + ".") or ("." + path + ".") in name

    slices = slice_bindings(equalities, inside)

    # Bit selects first, whole renames after. The other order renames the
    # symbol inside the select and the select is then never recognised.
    rewritten = {}
    for field in ("init", "trans", "error", "liveness"):
        rewritten[field], _ = rebase(source[field], slices, types)

    mapping = {}
    for atom in source["atoms"]:
        # The port is whatever member of this signal's class lives inside the
        # target instance. Derived, not read from the tool's map.
        members = classes.members().get(classes.find(atom), [atom])
        ports = sorted(m for m in members if inside(m))
        if not ports:
            # No rename derivable for this atom -- either every occurrence was
            # a bit select already moved onto a port, or the binding is one no
            # rename exists for (a port tiling two signals, say), which is why
            # the landing is partial.
            #
            # Left unmapped rather than reported unverified, because the tree
            # comparison then does the policing: if the tool renamed an atom
            # this checker could derive no binding for, the trees differ and
            # it comes back MISMATCH. Under-renaming yields a monitor that
            # still mentions the parent -- unusable, but not unsound; renaming
            # without a binding is the failure that matters.
            continue
        if len(ports) > 1:
            # More than one port of this instance is the same net. Either is a
            # correct rename, so agreeing with the tool's pick is not evidence
            # of anything; report rather than pretend to have checked.
            picked = [p for p in ports
                      if any(symbol_name(strip_casts(entry["to"])) == p
                             for entry in landing["claimed_substitution"]
                             if entry["from"] == atom)]
            if len(picked) != 1:
                return "unverified", (f"{atom} reaches {path} through "
                                      f"{len(ports)} ports")
            ports = picked
        mapping[atom] = symbol_node(ports[0], types.get(ports[0]))

    for field in ("init", "trans", "error", "liveness"):
        moved = substitute(rewritten[field], mapping)
        if not same(moved, transported[field]):
            return "MISMATCH", f"{field} differs after independent rewriting"

    # A second, sharper test, and the reason the claim is in the file at all:
    # the tool's own map must agree with the one rebuilt here. Disagreement is
    # a finding even when the trees happen to match.
    claimed = {entry["from"]: symbol_name(strip_casts(entry["to"]))
               for entry in landing["claimed_substitution"]}
    for atom, port in mapping.items():
        want = symbol_name(port)
        if atom in claimed and claimed[atom] != want:
            return "MISMATCH", (f"claimed {atom} -> {claimed[atom]}, "
                                f"rebuilt {atom} -> {want}")

    return "verified", ""


# ---- corruption tests ------------------------------------------------------
#
# A checker that cannot fail has checked nothing, so failing is part of what
# `done' means. Each mutation below is applied to a certificate that verifies
# clean, and each must produce a MISMATCH.

def corrupt(document, kind, verified):
    """Mutate a landing that currently VERIFIES CLEAN, and only such a one.

    Corrupting an already-`unverified' landing tests nothing: the checker
    stops before it ever compares the trees, reports unverified as it did
    before, and the corruption is scored MISSED for a reason that has nothing
    to do with whether the checker can detect it. Both of the first two
    corruption tests failed exactly this way.
    """
    if not verified:
        raise SystemExit("no landing verifies clean: nothing to corrupt")
    landing = verified[0]

    if kind == "drop-entry":
        # An equality removed from the evidence: the checker can no longer
        # derive where an atom went. Detected as unverified, not as a pass.
        atom = landing["source"]["atoms"][0]
        document["evidence"]["equalities"] = [
            e for e in document["evidence"]["equalities"]
            if atom not in json.dumps(e)]
        return "unverified-or-mismatch"

    if kind == "swap-atoms":
        # Two atoms exchanged in the TRANSPORTED monitor. Structurally a
        # perfectly good monitor; about the wrong signals.
        atoms = landing["transported"]["atoms"]
        if len(atoms) < 2:
            for other in verified:
                if len(other["transported"]["atoms"]) >= 2:
                    landing = other
                    atoms = landing["transported"]["atoms"]
                    break
        if len(atoms) < 2:
            raise SystemExit("need a landing with two atoms to swap")
        a, b = atoms[0], atoms[1]
        blob = json.dumps(landing["transported"])
        blob = blob.replace(a, "\0MARK\0").replace(b, a).replace("\0MARK\0", b)
        landing["transported"] = json.loads(blob)
        return "MISMATCH"

    if kind == "retype":
        # A width changed on the child side. The rename is right and the
        # property is about a different number of bits.
        for field in ("init", "trans", "error"):
            blob = json.dumps(landing["transported"][field])
            if '"width"' in blob:
                landing["transported"][field] = json.loads(
                    blob.replace('"width"', '"WIDTHX"', 1))
                return "MISMATCH"
        raise SystemExit("no width to change in the first full landing")

    raise SystemExit(f"unknown corruption {kind}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("certificate")
    parser.add_argument("--require-all", action="store_true",
                        help="exit non-zero unless every landing verified")
    parser.add_argument("--corrupt", default="",
                        help="drop-entry | swap-atoms | retype")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    with open(args.certificate) as handle:
        document = json.load(handle)

    if document.get("format") != "veval-transport-certificate/1":
        raise SystemExit(f"not a certificate: {document.get('format')!r}")

    equalities = document["evidence"]["equalities"]
    classes, types = rebuild(equalities)

    expect = ""
    if args.corrupt:
        # The clean pass first, so the corruption lands on something the
        # checker actually checks.
        clean = [l for l in document["landings"]
                 if check(l, classes, types, equalities)[0] == "verified"]
        expect = corrupt(document, args.corrupt, clean)
        equalities = document["evidence"]["equalities"]
        classes, types = rebuild(equalities)

    counts = collections.Counter()
    findings = []
    for landing in document["landings"]:
        status, detail = check(landing, classes, types, equalities)
        counts[status] += 1
        if status != "verified":
            findings.append((status, landing["property"],
                             landing["instance"], detail))

    for status, prop, instance, detail in findings if args.verbose \
            else findings[:20]:
        print(f"{status:<11} {prop.split('.')[-1]} @ {instance}: {detail}",
              file=sys.stderr)
    if not args.verbose and len(findings) > 20:
        print(f"... {len(findings) - 20} more", file=sys.stderr)

    total = sum(counts.values())
    evidence = document.get("evidence", {})
    print(f"\n{total} landing(s) from "
          f"{evidence.get('conjuncts_exported', '?')} exported equalities "
          f"(closure complete: {evidence.get('complete')})", file=sys.stderr)
    for status in ("verified", "unverified", "MISMATCH"):
        if counts[status]:
            print(f"  {counts[status]:>8}  {status}", file=sys.stderr)

    if args.corrupt:
        # Inverted: under a corruption, a clean run is the failure.
        caught = counts["MISMATCH"] > 0 or (
            expect == "unverified-or-mismatch" and counts["unverified"] > 0)
        print(f"\ncorruption {args.corrupt}: "
              f"{'CAUGHT' if caught else 'MISSED'}", file=sys.stderr)
        return 0 if caught else 1

    if counts["MISMATCH"]:
        return 1
    if args.require_all and counts["unverified"]:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
