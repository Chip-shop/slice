#!/usr/bin/env python3
"""Generate the propagation test version of an SVA family file.

Stage 3 of the support table asks whether a property written at a boundary
reaches a child.  The family files cannot answer it: each is one flat
module, so the only landing is the module the property is already written
in, and a self-landing is not propagation.

So this writes, for each family, a file with the same properties written one
level UP:

    module <family>(<the family's ports>);   // the same module, asserts removed
    endmodule

    module top(<the same ports>);
      <the declarations the asserts depend on>
      <the asserts, labels and signal names unchanged>
      <family> u_<family>(.<port>(<port>), ...);
    endmodule

Source entry is then `top.<label>', source instance `top', target instance
`top.u_<family>', and the route is one binding hop -- which is what stage 3
measures.

WHAT IS CARRIED, AND WHY IT IS CHECKED.  Moving five `assert' lines and
leaving behind the `sequence' they call produces a file that does not
elaborate, and reporting that as "veval does not support named sequences"
would be a fabricated result.  So the declarations an assert depends on
travel with it, transitively, and the generator refuses to write a file
whose asserts name something it did not carry.  A refusal is a TEST
PREPARATION failure and is reported as one, never as a limitation of the
front end under test.

    python3 scripts/sva_xfer.py --family test/tools/sva/boolean.sv --out DIR
    python3 scripts/sva_xfer.py --all --out test/tools/sva/xfer
"""

import argparse
import hashlib
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# A labelled concurrent assertion, from its label to the `;' that ends it.
ASSERT = re.compile(r"^[ \t]*(\w+)[ \t]*:[ \t]*assert[ \t]+property\b",
                    re.M)

# The declaration forms these corpora use. Each is a block with an explicit
# end, or a single statement ending in `;'.
BLOCKS = (("sequence", "endsequence"), ("property", "endproperty"),
          ("clocking", "endclocking"))
STATEMENTS = ("parameter", "localparam", "typedef", "import",
              "default clocking", "default disable")

# Words that are syntax, so a name matching one of them is not a reference
# to a declaration.
KEYWORDS = frozenset("""
assert assume cover property sequence endproperty endsequence module
endmodule input output inout logic wire reg bit posedge negedge edge
disable iff not and or if else always until s_until until_with s_eventually
eventually nexttime s_nexttime throughout within intersect first_match
before implies inside signed unsigned int integer parameter localparam
typedef import package endpackage begin end return void this super null
""".split())


def strip_comments(text):
    """SystemVerilog comments removed, so a word in one is not a name."""
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def statement_end(lines, start):
    """The index of the line that closes a statement beginning at `start'."""
    depth = 0
    for index in range(start, len(lines)):
        depth += lines[index].count("(") - lines[index].count(")")
        if ";" in lines[index] and depth <= 0:
            return index
    return len(lines) - 1


def block_end(lines, start, closer):
    for index in range(start, len(lines)):
        if re.match(r"^\s*%s\b" % closer, lines[index]):
            return index
    return len(lines) - 1


class Family(object):
    """One family file, split into the parts the transfer version needs."""

    def __init__(self, path):
        self.path = path
        self.name = os.path.basename(path)[:-3]
        self.text = open(path).read()
        self.sha256 = sha256(path)
        lines = self.text.splitlines()

        head = None
        for index, line in enumerate(lines):
            if re.match(r"^\s*module\s+%s\b" % re.escape(self.name), line):
                head = index
                break
        if head is None:
            raise SystemExit("%s: no `module %s'" % (path, self.name))
        self.preamble = lines[:head]
        # The port list runs to the `);' that closes it.
        ports_end = statement_end(lines, head)
        self.header = lines[head:ports_end + 1]
        end = next(i for i in range(len(lines))
                   if re.match(r"^\s*endmodule\b", lines[i]))
        body = lines[ports_end + 1:end]

        self.asserts, self.declarations, self.rest = [], [], []
        index = 0
        while index < len(body):
            line = body[index]
            matched = False
            for opener, closer in BLOCKS:
                if re.match(r"^\s*%s\s+\w+" % opener, line):
                    stop = block_end(body, index, closer)
                    self.declarations.append(
                        (re.match(r"^\s*%s\s+(\w+)" % opener, line).group(1),
                         body[index:stop + 1]))
                    index = stop + 1
                    matched = True
                    break
            if matched:
                continue
            if ASSERT.match(line):
                stop = statement_end(body, index)
                self.asserts.append((ASSERT.match(line).group(1),
                                     body[index:stop + 1]))
                index = stop + 1
                continue
            if any(re.match(r"^\s*%s\b" % word, line) for word in STATEMENTS):
                stop = statement_end(body, index)
                self.declarations.append((None, body[index:stop + 1]))
                index = stop + 1
                continue
            self.rest.append(line)
            index += 1

        self.ports = re.findall(r"\b(\w+)\s*(?:,|\))",
                                " ".join(self.header))
        self.ports = self.port_names()

    def port_names(self):
        """Every identifier declared as a port, in order."""
        text = " ".join(self.header)
        inside = text[text.index("(") + 1:text.rindex(")")]
        names, seen = [], set()
        for piece in inside.split(","):
            piece = re.sub(r"\[[^\]]*\]", " ", piece)
            words = re.findall(r"[A-Za-z_]\w*", piece)
            words = [w for w in words
                     if w not in ("input", "output", "inout", "logic", "wire",
                                  "reg", "bit", "signed", "unsigned", "int")]
            if words and words[-1] not in seen:
                names.append(words[-1])
                seen.add(words[-1])
        return names

    def references(self, lines, drop_label=False):
        """What a fragment REFERS TO: qualified pairs, and bare names.

        `pkg::member' is ONE reference, and splitting it into two unrelated
        words loses the only thing that decides whether it resolves -- that
        the member belongs to that package (review B4). So the pairs come
        out first, and the bare names are what is left.

        Three things that look like identifiers are not references, and
        counting them makes every file look broken: the assertion's own
        label, a sized literal's base and digits, and a system function.
        """
        text = strip_comments("\n".join(lines))
        if drop_label:
            text = re.sub(r"^\s*\w+\s*:", " ", text, count=1)
        text = re.sub(r"\d*'[sS]?[bodhBODH][0-9a-fA-FxXzZ_]+", " ", text)
        text = re.sub(r"\$\w+", " ", text)
        qualified = set(re.findall(r"\b([A-Za-z_]\w*)::([A-Za-z_]\w*)\b",
                                   text))
        text = re.sub(r"\b[A-Za-z_]\w*::[A-Za-z_]\w*\b", " ", text)
        bare = {word for word in re.findall(r"[A-Za-z_]\w*", text)
                if word not in KEYWORDS and not re.match(r"^\d", word)}
        return qualified, bare

    def identifiers(self, lines, drop_label=False):
        """Every name a fragment mentions, qualified ones flattened.

        Only for finding which CARRIED declarations a declaration calls,
        where a package member cannot appear; resolution uses
        `references()' and its pairs.
        """
        qualified, bare = self.references(lines, drop_label)
        return bare | {member for _, member in qualified}

    def local_declarations(self):
        """Names the module body declares that are NOT carried up.

        A `logic', a `wire', a submodule instance: they belong to the design
        and stay in the family module. An assert that names one cannot be
        written at `top', and the generator has to say so before it writes
        a file that would not elaborate (review R3).
        """
        names = set()
        pattern = re.compile(
            r"^\s*(?:logic|wire|reg|bit|byte|int|integer|shortint|longint|"
            r"real|time|genvar|var)\b(?:\s+(?:signed|unsigned))?"
            r"(?:\s*\[[^\]]*\])*\s+(.*?);", re.S)
        for line in self.rest:
            match = pattern.match(line)
            if not match:
                continue
            for piece in match.group(1).split(","):
                piece = re.sub(r"\[[^\]]*\]", " ", piece)
                piece = piece.split("=")[0]
                words = re.findall(r"[A-Za-z_]\w*", piece)
                if words:
                    names.add(words[-1])
        # A submodule instantiation: `module_name instance_name(...)'.
        for line in self.rest:
            match = re.match(r"^\s*([A-Za-z_]\w*)\s+([A-Za-z_]\w*)\s*\(",
                             line)
            if match and match.group(1) not in KEYWORDS:
                names.add(match.group(2))
        return names

    def preamble_scopes(self):
        """What the text ABOVE the module declares, WITH its scoping.

        Returns (packages, top_level, imported):

          packages   {name: {members}} -- each package's own names, kept
                     with the package they belong to. Flattening them into
                     one set makes `pkg_b::Get' resolve because `pkg_a'
                     declared `Get', and makes a bare `Get' resolve with no
                     import at all (review B4).
          top_level  names declared at file scope: typedef names, the
                     literals of a top-level enum, parameters, and the
                     package names themselves.
          imported   what an `import' brought into this file's scope.

        Not names the text merely mentions. A word in a comment, a name in
        an unresolved reference, an identifier inside an initialiser --
        none of those is a declaration (review B1).
        """
        text = strip_comments("\n".join(self.preamble))
        packages, top_level, imported = {}, set(), set()

        def enum_items(body):
            names = set()
            for enum in re.finditer(r"\benum\b[^{]*\{(.*?)\}", body, re.S):
                for item in enum.group(1).split(","):
                    words = re.findall(r"[A-Za-z_]\w*", item.split("=")[0])
                    if words:
                        names.add(words[-1])
            return names

        def declared_in(body):
            names = enum_items(body)
            names |= set(re.findall(
                r"\b(?:parameter|localparam)\b[^;=]*?(\w+)\s*=", body))
            names |= set(re.findall(r"\btypedef\b[^;]*?(\w+)\s*;", body))
            return names

        # Package bodies first, and then REMOVED, so the file-scope scan
        # below cannot pick their contents up a second time.
        rest = text
        for match in re.finditer(r"\bpackage\s+(\w+)\s*;(.*?)\bendpackage",
                                 text, re.S):
            packages[match.group(1)] = declared_in(match.group(2))
            top_level.add(match.group(1))
        rest = re.sub(r"\bpackage\s+\w+\s*;.*?\bendpackage", " ", text,
                      flags=re.S)

        top_level |= declared_in(rest)
        for package, what in re.findall(r"\bimport\s+(\w+)::(\w+|\*)\s*;",
                                        rest):
            top_level.add(package)
            if what == "*":
                imported |= packages.get(package, set())
            else:
                imported.add(what)
        return packages, top_level, imported

    def needed_declarations(self):
        """The declarations the asserts depend on, and what does not resolve.

        Returns (order, declared, unnamed, unresolved). `unresolved' names
        something an assert refers to that the transfer version could not
        offer it: a name declared nowhere, one declared in the module BODY
        (which stays behind), a package member reached without an import,
        or a qualified name whose package does not declare it. Any of those
        would make the generated file fail to elaborate for a reason that
        has nothing to do with what stage 3 measures, so the generator
        refuses and calls it a test preparation failure.
        """
        declared = {name: body for name, body in self.declarations if name}
        wanted_pairs, wanted_bare, carried, seen = set(), set(), [], set()
        for _, body in self.asserts:
            pairs, bare = self.references(body, drop_label=True)
            wanted_pairs |= pairs
            wanted_bare |= bare
        queue = sorted(wanted_bare & set(declared))
        while queue:
            name = queue.pop(0)
            if name in seen:
                continue
            seen.add(name)
            carried.append(name)
            queue += sorted(self.identifiers(declared[name]) & set(declared)
                            - seen)
        order = [name for name, _ in self.declarations if name in seen]
        unnamed = [body for name, body in self.declarations if name is None]

        formals = set()
        for name in seen:
            head = "\n".join(declared[name]).split(";", 1)[0]
            if "(" in head:
                inside = head[head.index("(") + 1:head.rindex(")")] \
                    if ")" in head else ""
                formals |= set(re.findall(r"[A-Za-z_]\w*", inside))

        packages, top_level, imported = self.preamble_scopes()
        self.packages = packages
        available = (set(self.ports) | set(declared) | formals | top_level
                     | imported)
        body_only = self.local_declarations()
        unresolved = []

        for package, member in sorted(wanted_pairs):
            if package not in packages:
                unresolved.append(("%s::%s" % (package, member),
                                   "no package `%s' is declared in this file"
                                   % package))
            elif member not in packages[package]:
                unresolved.append(("%s::%s" % (package, member),
                                   "package `%s' declares %s, and not `%s'"
                                   % (package, sorted(packages[package])
                                      or "nothing", member)))
        for name in sorted(wanted_bare):
            if name in available:
                continue
            if name.startswith("$") or name in KEYWORDS:
                continue
            if re.match(r"^\d", name):
                continue
            owners = sorted(p for p, members in packages.items()
                            if name in members)
            if owners:
                unresolved.append(
                    (name, "a member of package %s, and nothing imports it "
                           "into this scope -- write %s::%s, or import it"
                     % (", ".join("`%s'" % p for p in owners), owners[0],
                        name)))
            elif name in body_only:
                unresolved.append((name, "declared in the module body, which "
                                         "stays with the family module"))
            else:
                unresolved.append((name, "declared nowhere in this file"))
        return order, declared, unnamed, unresolved


class PreparationFailure(Exception):
    """The transfer version could not be built. Not a front-end limitation."""


def render(family, command):
    order, declared, unnamed, unresolved = family.needed_declarations()
    if unresolved:
        raise PreparationFailure(
            "%s: the asserts name %s; the transfer version would not "
            "elaborate and that is a TEST PREPARATION FAILURE, not a "
            "front-end limitation"
            % (family.path,
               ", ".join("`%s' (%s)" % pair for pair in unresolved)))
    ports = family.port_names()
    header = "\n".join(family.header)
    lines = [
        "// TEST DATA -- GENERATED, do not edit. The propagation test version",
        "// of %s." % os.path.relpath(family.path, ROOT),
        "//",
        "// The same properties, written one level up, so that stage 3 of the",
        "// support table has a real cross-level landing to measure: source",
        "// entry `top.<label>', source instance `top', target instance",
        "// `top.u_%s', one binding hop between them. A property written in" % family.name,
        "// the module it is about lands on itself, and a self-landing is not",
        "// propagation.",
        "//",
        "// command: %s" % command,
        "// source:  %s" % os.path.relpath(family.path, ROOT),
        "// sha256:  %s" % family.sha256,
        "// carried: %s" % (", ".join(order) if order
                            else "no declarations to carry"),
        "",
        "// Everything the source file declared above the module -- a",
        "// package, a typedef, an import -- travels with it: the asserts",
        "// name it, and a file that dropped it would not elaborate.",
    ] + list(family.preamble) + [
        "",
        "// The family module, with its assertions removed and nothing else",
        "// changed. It is what `top' instantiates.",
        header.replace("module %s" % family.name, "module %s" % family.name, 1),
    ]
    lines += family.rest
    lines.append("endmodule")
    lines.append("")
    lines.append("module top" + header[header.index("("):])
    for name in order:
        lines += declared[name]
        lines.append("")
    for body in unnamed:
        lines += body
    for _, body in family.asserts:
        lines += body
    lines.append("")
    bindings = ", ".join(".%s(%s)" % (port, port) for port in ports)
    lines.append("  %s u_%s(%s);" % (family.name, family.name, bindings))
    lines.append("endmodule")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--family", action="append", default=[])
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    families = list(args.family)
    if args.all:
        source = os.path.join(ROOT, "test", "tools", "sva")
        families = sorted(os.path.join(source, name)
                          for name in os.listdir(source)
                          if name.endswith(".sv"))
    if not families:
        raise SystemExit("nothing to do: pass --family or --all")

    os.makedirs(args.out, exist_ok=True)
    refused = 0
    for path in families:
        family = Family(path)
        command = ("python3 scripts/sva_xfer.py --family %s --out %s"
                   % (os.path.relpath(path, ROOT),
                      os.path.relpath(args.out, ROOT)))
        target = os.path.join(args.out, os.path.basename(path))
        try:
            body = render(family, command)
        except PreparationFailure as failure:
            refused += 1
            # A STALE TARGET IS WORSE THAN NONE. If an earlier run produced
            # a file for this source and the source can no longer be
            # generated from, leaving the old one behind would let a later
            # stage measure a transfer version that no longer corresponds
            # to anything (review M3).
            if os.path.exists(target):
                os.remove(target)
                print("REMOVED  %s (it no longer corresponds to its source)"
                      % os.path.relpath(target, ROOT))
            print("REFUSED %s" % failure)
            continue
        with open(target, "w") as handle:
            handle.write(body)
        print("%-46s %d assert(s)" % (os.path.relpath(target, ROOT),
                                      len(family.asserts)))
    return 1 if refused else 0


if __name__ == "__main__":
    sys.exit(main())
