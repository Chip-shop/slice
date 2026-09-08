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

    def identifiers(self, lines):
        return {word for word in re.findall(r"[A-Za-z_]\w*",
                                            "\n".join(lines))
                if word not in KEYWORDS}

    def needed_declarations(self):
        """The declarations the asserts depend on, transitively.

        Returns (carried, missing). `missing' names something an assert
        refers to that is declared nowhere in this file -- which would make
        the transfer version fail to elaborate for a reason that has nothing
        to do with what stage 3 measures.
        """
        declared = {name: body for name, body in self.declarations if name}
        wanted, carried, seen = set(), [], set()
        for _, body in self.asserts:
            wanted |= self.identifiers(body)
        queue = sorted(wanted & set(declared))
        while queue:
            name = queue.pop(0)
            if name in seen:
                continue
            seen.add(name)
            carried.append(name)
            queue += sorted(self.identifiers(declared[name]) & set(declared)
                            - seen)
        # Order them the way the file did, so a reader can compare.
        order = [name for name, _ in self.declarations if name in seen]
        unnamed = [body for name, body in self.declarations if name is None]
        # WHAT THE ASSERTS NAME AND NOBODY DECLARES. A name declared above
        # the module -- a package, a typedef, an import -- is carried with
        # the preamble, so it is present; only a name declared nowhere in
        # the file would make the transfer version fail to elaborate.
        preamble = "\n".join(self.preamble)
        missing = sorted(name for name in wanted
                         if name not in declared and name not in self.ports
                         and name not in seen
                         and re.match(r"^[a-z_]", name)
                         and name not in preamble
                         and name not in self.text)
        return order, declared, unnamed, missing


def render(family, command):
    order, declared, unnamed, missing = family.needed_declarations()
    if missing:
        raise SystemExit("%s: the asserts name %s, which this file does not "
                         "declare; the transfer version would not elaborate "
                         "and that is a test preparation failure, not a "
                         "front-end limitation" % (family.path, missing))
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
    written = []
    for path in families:
        family = Family(path)
        command = ("python3 scripts/sva_xfer.py --family %s --out %s"
                   % (os.path.relpath(path, ROOT),
                      os.path.relpath(args.out, ROOT)))
        target = os.path.join(args.out, os.path.basename(path))
        with open(target, "w") as handle:
            handle.write(render(family, command))
        written.append((target, len(family.asserts)))
        print("%-46s %d assert(s)" % (os.path.relpath(target, ROOT),
                                      len(family.asserts)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
