#!/usr/bin/env python3
"""Regression checks for generated products and native SBY consumption.

Tests product vocabulary, syntax, property preservation, reset-contract labels,
filters, prerequisites, file layout, and non-zero-based bit selection. Old
embedded-EBMC driver tests retired with that driver; current proof, replay and
resource tests live in the native runtime and check CTest suites.
"""
import collections
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build/veval"))
# The known answers below predate the single-path placement rule (2026-10-21)
# and exercise the transport rewriting, products and discharge with every
# landing placed, so veval runs here with --placement split.
BASELINE = os.path.join(ROOT, "test/tools/baseline")

failures = []
passes = 0


def check(ok, what):
    global passes
    if ok:
        passes += 1
        print(f"  ok   {what}")
    else:
        failures.append(what)
        print(f"  FAIL {what}")


# Every corpus that produces a product. The three PLAN-2c guard corpora are
# here too: their products change shape under D2 like everyone else's, and
# section C is what replaces the byte guard for them.
CORPORA = [
    ("computed_unit.sv", "computed_unit"),
    ("register_shapes.sv", "register_shapes"),
    ("partial_unit.sv", "partial_unit"),
    ("reason_unit.sv", "reason_unit"),
    ("constant_contract_unit.sv", "constant_contract_unit"),
    ("concat_cmd_unit.sv", "concat_cmd_unit"),
    ("concat_refused_unit.sv", "concat_refused_unit"),
    ("assume_unit.sv", "assume_unit"),
    ("select_shapes.sv", "select_shapes"),
    ("blackbox_unit.sv", "blackbox_unit"),
]

# Corpora written AFTER PLAN-2d. Section C compares against bytes a pre-2d
# binary wrote, and no such binary exists to record a baseline from any more,
# so C does not run on these. A and B do, and B is the point: whether the
# product parses is a property of the product, not of any comparison.
#
# `reset_contract_mislabel_unit' is NOT here any more. Under ruling 8 it
# produces no product at all -- the run stops with a named error before a
# single edge is walked -- so a list of "every corpus that produces a product"
# is exactly the list it has left. Section L is where its known answer lives
# now, and it is a refusal rather than a product.
POST2D_CORPORA = [
    ("unary_print_unit.sv", "unary_print_unit"),
    ("select_print_unit.sv", "select_print_unit"),
    ("reset_contract_unit.sv", "reset_contract_unit"),
    ("reset_contract_unit.sv", "reset_contract_free_unit"),
    ("reset_contract_unit.sv", "reset_contract_high_unit"),
    ("reset_contract_unit.sv", "reset_contract_high_free_unit"),
    ("reset_contract_unit.sv", "reset_contract_driven_unit"),
    ("derived_premise_unit.sv", "derived_premise_unit"),
    ("derived_premise_netlist_unit.sv", "derived_premise_netlist_unit"),
    ("whole_design_sole_unit.sv", "whole_design_sole_unit"),
    ("package_ref_unit.sv", "package_ref_unit"),
    ("discharge_unit.sv", "discharge_unit"),
]

ALL_CORPORA = CORPORA + POST2D_CORPORA

# Corpora elaborated from MORE THAN ONE FILE, prerequisites first.
#
# The tool takes its inputs positionally, and for a package the order is part
# of the input rather than a preference (ruling 6) -- which is why
# `benchmark/PLENA_full/config.mk' puts its PRELUDE before its SPEC and why
# this map is a list rather than a set. Everything else in this directory is
# one self-contained file and is not mentioned here.
PRELUDE = {
    "package_ref_unit.sv": ["package_ref_pkg.sv", "package_ref_opcodes.sv"],
}


def sources(design):
    """Every file this corpus elaborates from, prerequisites first."""
    return [os.path.join(ROOT, "test/tools", name)
            for name in PRELUDE.get(design, []) + [design]]



def run(design, top, outDir=None, logDir=None, extra=()):
    argv = [VEVAL, "transport", "--tier2-notes", "--placement", "split"] + sources(design) + ["--top", top]
    if outDir:
        argv += ["--out", outDir]
    if logDir:
        argv += ["--log", logDir]
    argv += list(extra)
    done = subprocess.run(argv, capture_output=True, text=True, timeout=1800)
    if done.returncode != 0:
        print(done.stderr[-2000:], file=sys.stderr)
        raise SystemExit(f"veval exited {done.returncode} on {design}")
    return done.stdout, done.stderr


# THE PRODUCT'S TWO DIRECTORIES (ruling, Leiqi, 2026-08-05). The Tier-1 files
# stay where they were; every notes file is one level down, in `Tier2/', so
# that a directory of 215 specifications is not read as a directory of 4,155
# files. The names did not change and neither did the pairing, which is why
# everything below still reads the product as one {name: text} map -- the
# layout itself is checked, once and on its own, in section O.
TIER2 = "Tier2"


def readProduct(out):
    """{filename: text} for a product directory, both tiers, keyed by name.

    The two tiers cannot collide: one directory holds `_spec.sv' and the other
    `_notes.md', which section O checks rather than assumes.
    """
    files = {name: open(os.path.join(out, name)).read()
             for name in sorted(os.listdir(out))
             if os.path.isfile(os.path.join(out, name))}
    tier2 = os.path.join(out, TIER2)
    if os.path.isdir(tier2):
        files.update({name: open(os.path.join(tier2, name)).read()
                      for name in sorted(os.listdir(tier2))})
    return files


def notesPath(out, name):
    """Where a notes file lives now: one level down, under `Tier2/'."""
    return os.path.join(out, TIER2, name)


def products(design, top, extra=()):
    """{filename: text} for one corpus, in a directory of its own."""
    out = tempfile.mkdtemp(prefix="veval_2d_")
    try:
        run(design, top, outDir=out, extra=extra)
        return readProduct(out)
    finally:
        shutil.rmtree(out, ignore_errors=True)


# ---------------------------------------------------------------------------
# A. the vocabulary.

# Retired by Leiqi's 2026-08-01 ruling. `partial' is handled separately: it is
# a substring of test/tools/partial_unit.sv, which legitimately appears in a
# `boundary:' line, so the rule for it is "not as a word of this product".
RETIRED = ["claim:", "equivalent", "design-stated", "notice"]


def vocabulary():
    print("\n== A. the retired vocabulary is gone from every product")
    for design, top in ALL_CORPORA:
        files = products(design, top)
        offenders = []
        for name, text in files.items():
            for line in text.splitlines():
                for word in RETIRED:
                    if word in line:
                        offenders.append(f"{name}: {line.strip()[:70]}")
                # `partial' has two innocent occurrences and one retired one.
                # test/tools/partial_unit.sv is a path; `partial-bits carried'
                # is a WITNESS KIND, transport's word for which bits of a
                # signal arrived, and was never a claim. Anything else is the
                # retired claim label.
                if (re.search(r"\bpartial\b", line) and
                        "partial_unit" not in line and
                        "partial-bits" not in line):
                    offenders.append(f"{name}: {line.strip()[:70]}")
        check(not offenders,
              f"{top}: no retired term in any of its {len(files)} product "
              f"file(s)" + ("" if not offenders else f" -- {offenders[:2]}"))
        # And the vocabulary that replaced it is actually used.
        if any(name.endswith("_spec.sv") for name in files):
            check(all("Tier-1" in text
                      for name, text in files.items()
                      if name.endswith("_spec.sv")),
                  f"{top}: every .sv states its tier")
        if any(name.endswith("_notes.md") for name in files):
            # Every notes file names the boundary specification in its
            # header, and every ENTRY in one points back at it by property.
            # Under ruling D3 a notes file may hold no entry at all -- its
            # whole content is the count of what has no signal relation to
            # this instance -- and there is no property for such a file to
            # point at. The header pointer is what it has, and it is checked
            # over every file rather than over the ones with entries.
            check(all(re.search(r"^    boundary: \S", text, re.M)
                      for name, text in files.items()
                      if name.endswith("_notes.md")),
                  f"{top}: every notes file names the boundary it came from")
            check(all("Should read spec from" in text
                      for name, text in files.items()
                      if name.endswith("_notes.md") and
                      NEW_HEADING.search(text)),
                  f"{top}: every notes file with an entry points back at the "
                  "specification")
            # The ledger is a statement about the directory, so it is checked
            # against the directory. A notes file that says its .sv does not
            # exist while it does -- or the other way round -- is a product
            # that lies about itself in the one line a reader starts from.
            wrong = []
            for name, text in files.items():
                if not name.endswith("_notes.md"):
                    continue
                # The .sv is named from where the notes file now sits: one
                # level up. A ledger that said `leaf_spec.sv' would be naming
                # a file inside `Tier2/', where there is none.
                sibling = name[:-len("_notes.md")] + "_spec.sv"
                claimsNone = f"there is no `../{sibling}'" in text
                if claimsNone == (sibling in files):
                    wrong.append(name)
            check(not wrong,
                  f"{top}: every notes ledger agrees with what is on disk "
                  f"about its .sv" + ("" if not wrong else f" -- {wrong}"))


# ---------------------------------------------------------------------------
# B. the Tier-1 file parses, and states what it says it states.

ENTRY = re.compile(r"^\s*(\w+):\s*(assert|assume)\s+property", re.M)

# The vendored prover, read as a DOWNSTREAM CONSUMER rather than as a library.
# `veval automaton' and ebmc share this frontend, but they are not the same
# check: automaton is handed the design too, ebmc is handed the .sv alone --
# which is what "hand this file to a prover" actually means, and is how the
# `!!rstn' that made three coral products unreadable was found. Parse only:
# --show-modules stops after the parse trees, so this costs milliseconds and
# proves nothing about the design.
#
# It is a PREREQUISITE, not an option: main() refuses to run without it. An
# earlier draft skipped this check when the binary was absent, which is the
# worst of both -- the suite still printed a green total, one check per
# product smaller, and the run that most needs the check (a fresh tree where
# nobody has built ebmc) is exactly the run that silently stopped making it.
EBMC = os.path.join(ROOT, "third_party/hw-cbmc/src/ebmc/ebmc")

# Two shapes the grammar has no production for, checked over every product of
# every corpus rather than only where a corpus happens to produce one. Both
# were live in Result/PLENA_fullSpec on 2026-08-03 and both came out of the
# printer, not out of anything anyone wrote.
#
#   A SELECT ON SOMETHING THAT IS NOT AN IDENTIFIER. 1800-2017 A.8.4 hangs
#   `[msb:lsb]' and `[i]' off a hierarchical identifier and off nothing else,
#   so `(host_a_o >> 178)[2:0]', `$past(x, 1)[0]' and `{a, b}[3:0]' are all
#   unreadable however they are bracketed. The regexes look for a select
#   suffix on a closing bracket or brace.
#
#   A SIGNEDNESS MARKER AFTER THE BASE LETTER. 5.7.1 spells a signed sized
#   literal `32'sh121'; written `32'hs121' the lexer takes `32'h' and reads
#   the rest as an identifier.
#
# Neither is a matter of taste: a Tier-1 product is a compilable obligation
# and the ebmc parse below is the acceptance criterion. These two say WHICH
# defect it is when it fires, which a parse error at the first bad token
# cannot -- the `32'hs121' on line 220 hid a `)[' on line 400 for a day.
#   AN UNSIZED LITERAL INSIDE A CONCATENATION. 11.4.12 forbids it, because
#   the width of an unsized number is context-determined and a concatenation
#   provides no context. The printer can reach it: convert_constant prints a
#   value below 256 in a type wider than 7 bits as a plain decimal, and the
#   zero-padding lower() puts round an out-of-range part select is exactly
#   that -- `from_integer(0, unsignedbv[k])' for a k above 7 prints `0', and
#   it is a concatenation operand. No product carries one today; this is the
#   guard, not a report of a defect.
ILLEGAL_FORMS = [
    (re.compile(r"[)}]\s*\["), "a select on a bracketed expression"),
    (re.compile(r"\d+'[hH][sS]"), "a signedness marker after the base letter"),
    (re.compile(r"[{,]\s*\d+\s*[,}]"), "an unsized literal in a concatenation"),
]

# RULING 6 (Leiqi, 2026-08-04). A product may print a name that belongs to
# another compilation unit -- `tl_pkg::Get', `$unit::C_BREAK' -- because
# printing the number instead would be a different sentence. Such a file is
# not self-contained and is not asked to be; it is asked to SAY what must be
# read before it. So the bar in section B splits in two, and which half a
# product gets is decided by the product itself:
#
#   names no other unit   the file ALONE, exactly as before. Every corpus in
#                         this directory but one.
#   names another unit    the file WITH the prerequisites its own header
#                         declares, fed in the order it declares them. A
#                         product whose block is missing, or names a file that
#                         does not make it parse, fails here.
SCOPED = re.compile(r"(?:\$unit|[A-Za-z_]\w*)::[A-Za-z_]\w*")
BLOCK = re.compile(r"^// PREREQUISITES -- THIS FILE IS NOT SELF-CONTAINED\.",
                   re.M)
# Only the FEEDABLE half. The block distinguishes a source file, which goes on
# the prover's command line before the product, from a header, which is
# `include'd because hw-cbmc reads a `.svh' given on the command line in
# another mode (VEVAL-20260731-001) -- so a header is named as `declared in:'
# and is deliberately not matched here.
PREREQUISITE = re.compile(r"^//\s+prerequisite:\s+(\S.*?)\s*$", re.M)


def scopedNames(text):
    """{`tl_pkg::Get', ...} -- the qualified names this file's CODE prints.

    Comments are stripped first, and not out of tidiness: the prerequisite
    block itself is a comment, and so is a `proof:' line that says
    `std::bad_alloc' after a memory cap fires. Reading raw lines would find a
    C++ namespace and a header that quotes itself.
    """
    found = set()
    for line in text.splitlines():
        found.update(SCOPED.findall(line.split("//", 1)[0]))
    return found


def declaredPrerequisites(text):
    """[path, ...] in the order the product's own header declares them."""
    return PREREQUISITE.findall(text)


def illegalForms(text):
    """[(line, what)] for every grammar-illegal form in a product."""
    found = []
    for line in text.splitlines():
        body = line.split("//", 1)[0]
        for pattern, what in ILLEGAL_FORMS:
            if pattern.search(body):
                found.append((body.strip()[:70], what))
    return found


# The known answers for test/tools/select_print_unit.sv, each the printed
# form of one shape that corpus copies off PLENA. Substrings, because the
# property they sit in is checked by the ebmc parse rather than by eye.
#
# The fifth is not about spelling. `tag' is declared `[30:8]', so the
# boundary writes `tag[12 -: 3]' and the product must name the same three
# bits over a port it declares `[22:0]' -- which is `tag_o[4:2]', zero-based,
# because lower() has already subtracted the operand's offset. `tag_o[12:10]'
# is equally legal Verilog and a different property; offsetSelect() below
# settles it with an engine rather than with this substring.
SELECT_PRINT_ANSWERS = [
    # (1) the index folds and the base is a port: a direct part select, and
    # the bounds are the ones the specification wrote -- 289-1 down 3.
    "host_a_o[288:286]",
    # (2) the index does not fold: the general form, which the grammar has a
    # production for.
    "3'(host_a_o >> 32'(lane_sel_i) * "
    "unsigned'(32'sb00000000000000000000000000000011) - "
    "32'b00000000000000000000000000000000)",
    # (3) the bit select `$rose' leaves on a function call.
    "1'($past(system_break_o, 1))",
    # (4) the signed literal, above the 256 where the printer goes to hex.
    "32'sh121",
    # (5) the non-zero-based bus, printed in the product's own numbering.
    "tag_o[4:2]",
]


def offsetSelect():
    """Check a non-zero-based bus slice using the separate SBY adapter.

    Both slices are syntactically legal. Only the correct [4:2] denotes the
    original tag[12 -: 3]; a shifted slice must produce a counterexample.
    """
    build = os.path.dirname(VEVAL)
    with tempfile.TemporaryDirectory(prefix="veval_2d_offset_") as work:
        out, log = os.path.join(work, "products"), os.path.join(work, "log")
        run("select_print_unit.sv", "select_print_unit", outDir=out, logDir=log)
        product = os.path.join(out, "tl_a_port_spec.sv")
        original = open(product).read()
        # Give Yosys the unchanged design module, not the source assertion
        # wrapper. SVA compilation is handled by the adapter's monitor pass.
        source = open(sources("select_print_unit.sv")[0]).read()
        start = source.index("module tl_a_port(")
        end = source.index("endmodule", start) + len("endmodule")
        design = os.path.join(work, "design.sv")
        with open(design, "w") as f:
            f.write(source[start:end] + "\n")
        for name, sentence, verdict in (
                ("correct", original, "proved"),
                ("shifted", original.replace("tag_o[4:2]", "tag_o[12:10]"), "refuted")):
            assert sentence != original or name == "correct", "slice mutation did not apply"
            with open(product, "w") as f:
                f.write(sentence)
            jobs = os.path.join(work, name + "-jobs")
            command = [os.path.join(build, "consflow_jobs"), "--out", out,
                       "--jobs", jobs, "--engine", "sby", "--timeout", "30",
                       "--no-memory-limit", "--design", design]
            if sys.platform == "darwin":
                command += ["--solver", "z3"]
            subprocess.run(command, capture_output=True, text=True, check=True, timeout=60)
            index = json.load(open(os.path.join(jobs, "index.json")))
            selected = [r for r in index["jobs"] if r["label"] == "p_tag_field"]
            assert len(selected) == 1, selected
            case = os.path.join(work, name + "-check")
            done = subprocess.run([os.path.join(build, "consflow_engine"), "run", "--job",
                                   os.path.join(jobs, selected[0]["file"]), "--out", case],
                                  capture_output=True, text=True, check=True, timeout=60)
            result = json.load(open(done.stdout.strip().splitlines()[-1].split(" ", 1)[1]))
            if result["outcome"] != "completed":
                for directory, _, files in os.walk(case):
                    for filename in files:
                        if filename.endswith(".stdout"):
                            print(open(os.path.join(directory, filename)).read()[-2000:],
                                  file=sys.stderr)
            check(result["outcome"] == "completed" and result["verdict"] == verdict,
                  f"non-zero-based select ({name}): expected {verdict}, got {result['verdict']} "
                  f"({result.get('reason')})")


def compiles():
    print("\n== B. every <module>_spec.sv parses and elaborates")
    for design, top in ALL_CORPORA:
        out = tempfile.mkdtemp(prefix="veval_2d_parse_")
        try:
            run(design, top, outDir=out)
            for name in sorted(os.listdir(out)):
                if not name.endswith("_spec.sv"):
                    continue
                path = os.path.join(out, name)
                wrapper = name[:-3]
                # The tool's own frontend is the parser a prover would use:
                # `automaton' elaborates and converts every property it finds.
                done = subprocess.run(
                    [VEVAL, "automaton"] + sources(design) +
                    [path, "--top", wrapper],
                    capture_output=True, text=True, timeout=900)
                declared = len(ENTRY.findall(open(path).read()))
                converted = len(re.findall(r"^%s\.\w+:" % re.escape(wrapper),
                                           done.stdout, re.M))
                check(done.returncode == 0 and converted == declared and
                      declared > 0,
                      f"{top}/{name}: elaborates with all {declared} of its "
                      f"properties (converted {converted}, exit "
                      f"{done.returncode})")
                # And the file through the prover binary a reader is told to
                # hand it to -- ALONE, unless its own header says otherwise
                # (ruling 6). A syntax error is written to stderr and does not
                # always set the exit code, so both are read.
                body = open(path).read()
                needs = declaredPrerequisites(body)
                named = scopedNames(body)
                # THE BLOCK IS PRESENT EXACTLY WHEN IT IS NEEDED. A missing
                # block on a file that names another unit is the defect the
                # ruling is about; a block on a file that names none would be
                # an instruction to read a file for no reason, and both are
                # failures of the same statement.
                check(bool(BLOCK.search(body)) == bool(named),
                      f"{top}/{name}: a prerequisite block exactly when the "
                      f"file names another compilation unit -- names "
                      f"{sorted(named) if named else 'none'}, block "
                      f"{'present' if BLOCK.search(body) else 'absent'}")
                seen = subprocess.run(
                    [EBMC] + needs + [path, "--show-modules"],
                    capture_output=True, text=True, timeout=120)
                quiet = seen.returncode == 0 and not seen.stderr.strip()
                check(quiet,
                      f"{top}/{name}: the vendored ebmc parses it"
                      + (" with the "
                         f"{len(needs)} prerequisite(s) its header declares"
                         if needs else " on its own")
                      + ("" if quiet else
                         f" -- {seen.stderr.strip().splitlines()[:1]}"))
                # And the two forms the grammar has no production for, named
                # rather than left to be a parse error at the first of them.
                bad = illegalForms(body)
                check(not bad,
                      f"{top}/{name}: no grammar-illegal printed form"
                      + ("" if not bad else " -- " + "; ".join(
                          f"{what}: {line}" for line, what in bad)))
                # The known answers for the shapes select_print_unit.sv
                # copies off PLENA: that the file parses says the printer is
                # legal, not that it printed the right select.
                if top == "select_print_unit":
                    missing = [answer for answer in SELECT_PRINT_ANSWERS
                               if answer not in body]
                    check(not missing,
                          f"{top}/{name}: prints all five select shapes"
                          + ("" if not missing else f" -- missing {missing}"))
                    offsetSelect()
        finally:
            shutil.rmtree(out, ignore_errors=True)


# ---------------------------------------------------------------------------
# C. the split loses nothing.
#
# `atoms' is deliberately format-agnostic where it can be: a refusal is a
# (signal, code, witness) triple whether it was written `//   x refused: C'
# or `  - x refused: C'. Where the two formats cannot be read by one rule --
# a property name that was `// NOT carried: top.p_x' and is now a `## p_x'
# heading -- each side gets its own rule and both reduce to the same atom.

REFUSAL = re.compile(r"(\S+) refused: (\S+)(?:\s+\[([^\]]*)\])?")
ARRIVED = re.compile(r"(\S+) arrived as (\S+)")
RUNS = re.compile(r"(\S+) -> (\S+) in (\d+) run\(s\):(.*)")
TIE = re.compile(r"(sigma_tie_\d+): assume property \(@\(posedge (\w+)\)\s*\n"
                 r"\s*(.+?)\);", re.S)
BODY = re.compile(r"^\s*(\w+):\s*(assert|assume)\s+property\s*"
                  r"\(@\(posedge (\w+)\)\s*\n\s*(.*?)\);\s*$", re.M | re.S)
FROM = re.compile(r"//\s*from:\s*(\S+)")
OLD_NOTICE = re.compile(r"//\s*NOT carried:\s*(\S+)")
OLD_PARTIAL = re.compile(r"//\s*claim: partial\s*--\s*(\S+)")
NEW_HEADING = re.compile(r"^##\s+(\S+)\s+--\s+(.*)$", re.M)
# Ruling D3's counted breakdown: the heading with its total, and one line per
# class. Deliberately NOT matched by NEW_HEADING -- it names no property, so
# it must not be read as a Tier-2 entry by anything that counts them.
AGGREGATE = re.compile(r"^## Not written out: (\d+) propert\w+, counted by "
                       r"what stopped them$", re.M)
CLASS_LINE = re.compile(r"^  - [^:\n]+: (\d+)$", re.M)
LONE = re.compile(r"^\s*(?://\s+|-\s+)([\w.$\[\]]+)\s*$", re.M)


def last(name):
    return name.split(".")[-1]


def unabort(body):
    """`disable iff (C) (always X)' -> `always C || X', the vendored fold.

    THE SECOND LICENSED REWRITING, and the reason it is licensed. Until
    2026-08-11 a `disable iff (C) BODY' entry was printed as the vendored
    normalisation of itself, `always (C or BODY)' -- which reads the guard at
    the attempt's FIRST cycle only and is strictly stronger than the sentence
    the author wrote. The printer now keeps the abort where SVA puts it, at
    the head of the property, and the automaton applies it at every cycle of
    the window (src/frontend/sva/PropertyMonitor.cpp).

    That changes the product's BYTES for every guarded entry, and the pre-2d
    baseline holds the old bytes. What section C asks is whether the
    INFORMATION survived, so this folds the new form back onto the old one:
    the guard and the body are both still there, and after the fold the atom
    is character-for-character what it was. Note the direction -- new folded
    onto old, never the reverse. Folding old onto new would claim the old file
    said something it did not, which is exactly backwards for a guard that
    used to be read once and is now read every cycle.
    """
    head = re.match(r"\s*disable\s+iff\s*\(", body)
    if not head:
        return body
    depth, index = 0, head.end() - 1
    while index < len(body):
        if body[index] == "(":
            depth += 1
        elif body[index] == ")":
            depth -= 1
            if depth == 0:
                break
        index += 1
    condition, rest = body[head.end():index], body[index + 1:].strip()
    if rest.startswith("(") and rest.endswith(")"):
        rest = rest[1:-1].strip()
    if re.match(r"^always\b(?!\s*\[)", rest):
        return "always %s || %s" % (condition, rest[len("always"):].strip())
    return "%s || %s" % (condition, rest)


def canonical(body):
    """A property body as a token sequence, insensitive to the SVA spelling.

    PLAN-2d rewrites `a || (always [1:1] b)' -- which reads well and is not
    SystemVerilog, `||' being a boolean operator -- into `(a) or (always [1:1]
    b)'. The two say the same thing, and an equivalence check that called them
    different would be checking the printer's punctuation rather than the
    property. So the keywords are folded back onto the symbols and the
    grouping is dropped; what is compared is which signals, constants and
    operators the property is made of, which is what a silent drop would
    change.

    `disable iff' gets the same treatment for the same reason, one layer up --
    see unabort().
    """
    body = unabort(body)
    for keyword, symbol in ((" implies ", "=>"), (" or ", "||"),
                            (" and ", "&&")):
        body = body.replace(keyword, symbol)
    return re.sub(r"[()\s]", "", body)


def atoms(text, markdown=False):
    """Every item of information one product file carries, as a set of atoms.

    Not a normalisation of the file: a set of the things a reader could learn
    from it. Two files carry the same information exactly when they yield the
    same set.
    """
    found = set()
    for label, keyword, clock, body in BODY.findall(text):
        if label.startswith("sigma_tie_"):
            found.add(("tie", clock, canonical(body)))
            continue
        found.add(("entry", label, keyword))
        found.add(("body", label, canonical(body)))
    for name in FROM.findall(text):
        found.add(("from", last(name)))
    for signal, code, witness in REFUSAL.findall(text):
        found.add(("refused", last(signal), code, (witness or "").strip()))
    for signal, port in ARRIVED.findall(text):
        found.add(("arrived", last(signal), last(port)))
    for name, port, count, segments in RUNS.findall(text):
        found.add(("runs", last(name), last(port), count,
                   " ".join(segments.split())))
    if markdown:
        for name, rest in NEW_HEADING.findall(text):
            found.add(("tier2", last(name)))
    else:
        for name in OLD_NOTICE.findall(text):
            found.add(("tier2", last(name)))
        for name in OLD_PARTIAL.findall(text):
            found.add(("tier2", last(name)))
    for name in LONE.findall(text):
        # The uncarried-signal lists, on both sides. Everything else on a line
        # of its own is a word of prose, and prose is not an atom.
        if "." in name or "[" in name:
            found.add(("uncarried", last(name)))
    return found


def pre2dPath(top):
    return os.path.join(BASELINE, top + ".pre2d.txt")


def readSections(text):
    """`### product <name>' sections back into {name: text}."""
    sections = {}
    name = None
    for line in text.splitlines(keepends=True):
        if line.startswith("### product "):
            name = line[len("### product "):].strip()
            sections[name] = ""
        elif name is not None:
            sections[name] += line
    return sections


def sanitize(name):
    """The writer's filename rule (ModuleSpec.cpp): anything else -> `_'."""
    return "".join(ch if (ch.isalnum() or ch == "_") else "_" for ch in name)


# EdgeFact SliceOutside / SliceRefused, as writeJson renders them into the
# route tags. A row with one of these among its REFUSED observations is
# written out; every other not-carried row is counted.
SHAPE_TAGS = {"read-outside", "shape-refused"}


def countedRows(design, top):
    """{file stem: {property label}} for the rows the writer only COUNTS.

    Read from the log rather than from the product, so that "the entries that
    left the file are exactly the ones the breakdown counts" is checked
    against the record and not against the same file it is a claim about.
    """
    log = tempfile.mkdtemp(prefix="veval_d3_counted_")
    try:
        run(design, top, logDir=log)
        data = json.load(open(os.path.join(log, "transport.json")))
        found = collections.defaultdict(set)
        for row in data["transports"]:
            if row["result"] != "blocked":
                continue
            if last(row["property"]).startswith("reset_contract"):
                continue
            shape = any(tag in SHAPE_TAGS
                        for signal in row.get("signals", ())
                        if not signal.get("reached")
                        for tag in signal.get("path", ()))
            if shape:
                continue
            for stem in (sanitize(row["module"]),
                         sanitize(row["module"] + "__" + row["instance"])):
                found[stem].add(last(row["property"]))
        return found
    finally:
        shutil.rmtree(log, ignore_errors=True)


# T16 named semantic changes, independently checked in fixed_layout_check.
# Frozen pre2d files are retained. No other row may disappear from comparison.
T16_PRINTABLE = {
    "partial_unit": {"p_exp": ("exp_add", "partial_unit.u_exp", "always exp_a[3:0] != 4'b0101")},
    "reason_unit": {"p_outside": ("leaf__reason_unit_u_agg", "reason_unit.u_agg", "disable iff(rst) (a[3:2] != 2'b11)")},
    "concat_refused_unit": {
        "p_inst_top": ("sink9", "concat_refused_unit.u_slicemem", "always d[8:5] != 4'b1111"),
        "p_evstart_mid": ("sink9", "concat_refused_unit.u_slicemem", "always d[4:2] != 3'b111"),
        "p_exp_low": ("sink16", "concat_refused_unit.u_signext", "always d[11:8] != 4'b0101"),
        "p_evl_in_bundle": ("sink16", "concat_refused_unit.u_signext", "always d[3:0] != 4'b0000"),
        "p_csr": ("sink8", "concat_refused_unit.u_pad", "always d[3:0] != 4'b0101"),
    },
}


def equivalence(record=False):
    print("\n== C. the two files carry what the one file carried")
    for design, top in CORPORA:
        files = products(design, top)
        if not record:
            counted = countedRows(design, top)
        if record:
            with open(pre2dPath(top), "w") as handle:
                for name, text in files.items():
                    handle.write(f"### product {name}\n{text}")
            print(f"  recorded {pre2dPath(top)}")
            continue
        if not os.path.exists(pre2dPath(top)):
            check(False, f"{top}: no pre-2d baseline at {pre2dPath(top)}")
            continue
        old = readSections(open(pre2dPath(top)).read())

        # Every module that had a file then has at least one file now, and the
        # atoms of the old file are all in the union of the new pair.
        for name, text in old.items():
            stem = name[:-len("_spec.sv")]
            now = files.get(stem + "_spec.sv", "") + "\n" + \
                files.get(stem + "_notes.md", "")
            notes = files.get(stem + "_notes.md", "")

            # RULING D3. An entry the old file wrote out one by one may now
            # be inside the counted breakdown instead. That is the one
            # licensed way for an item to leave this product, and it is
            # licensed BY LABEL, not by arithmetic: each entry that left has
            # to be a row the log says is counted at this very instance. A
            # count alone would pass a file that dropped one entry and
            # counted a different one.
            listedNow = {label for label, _ in NEW_HEADING.findall(notes)}
            listedThen = {last(one) for one in OLD_NOTICE.findall(text)} | \
                {last(one) for one in OLD_PARTIAL.findall(text)}
            promoted = set()
            for label, keyword, clock, body in BODY.findall(files.get(stem+"_spec.sv", "")):
                expected = T16_PRINTABLE.get(top, {}).get(label)
                if expected and expected[0] == stem:
                    exact = (keyword == "assume" and clock == "clk" and
                             canonical(body) == canonical(expected[2]) and
                             "// instance: "+expected[1]+"\n" in now and
                             "// from: "+top+"."+label+"\n" in now)
                    check(exact, f"{top}/{stem}: named T16 {label} has exact source/instance/field/type-preserving body and assume role")
                    if exact: promoted.add(label)
            collapsed = listedThen - listedNow - promoted
            stray = collapsed - counted.get(stem, set())
            check(not stray,
                  f"{top}/{stem}: every entry that is no longer written out "
                  f"is a row the log says is COUNTED here, by label -- "
                  f"{len(collapsed)} left, unaccounted {sorted(stray)}")

            def collapsedBlock(block):
                head = re.match(r"\s*//\s*(?:NOT carried:|claim: partial --)"
                                r"\s*(\S+)", block)
                return head is not None and last(head.group(1)) in (collapsed | promoted)

            text = "\n\n".join(block for block in text.split("\n\n")
                               if not collapsedBlock(block))
            breakdown = AGGREGATE.search(notes)
            check(not collapsed or
                  (breakdown is not None and
                   int(breakdown.group(1)) >= len(collapsed)),
                  f"{top}/{stem}: and the breakdown's total is at least the "
                  f"{len(collapsed)} of them "
                  f"({breakdown.group(1) if breakdown else 'no breakdown'})")
            # And the breakdown's class lines add up to the number it claims.
            # A total that does not match its own parts is the one way this
            # line could be wrong and still look right.
            if breakdown is not None:
                parts = sum(int(n) for n in CLASS_LINE.findall(notes))
                check(parts == int(breakdown.group(1)),
                      f"{top}/{stem}: the breakdown's class counts add up to "
                      f"the total it states ({parts} vs "
                      f"{breakdown.group(1)})")

            was = atoms(text)
            # A property body HEAD could not print at all -- the irep dump --
            # cannot be compared as text; what must survive is the entry.
            broken = {label for label, _, _, body in BODY.findall(text)
                      if "* type:" in body}
            was = {atom for atom in was
                   if not (atom[0] == "body" and atom[1] in broken)}
            if top == "reason_unit" and stem == "leaf__reason_unit_u_agg":
                check("reason: WIDTH-TYPE/read-outside" in notes and
                      "reason_unit.wide refused: WIDTH-TYPE/read-outside" in notes,
                      "T16 fixed aggregate layout exposes the genuinely missing wide[1:0], still refused")
                was = {atom for atom in was if not (atom[0]=="refused" and atom[1]=="wide" and atom[2]=="MULTI-SIGNAL-AGGREGATE")}
            # T17 restores implicit per-sample checks under disable from the
            # real author AST. These exact source/instance/body pairs are
            # intentional emitter changes; do not flatten arbitrary G.
            if top == "reason_unit":
                guarded = {
                    "leaf2": ("reason_unit.u_slice", {"p_aggregate": "a[1:0] != 2'b11"}),
                    "leaf__reason_unit_u_whole": ("reason_unit.u_whole", {
                        "p_aggregate": "a[1:0] != 2'b11",
                        "p_outside": "a[3:2] != 2'b11",
                        "p_whole": "a != 4'b1111"}),
                }.get(stem)
                if guarded:
                    instance, bodies = guarded
                    for label, predicate in bodies.items():
                        actual = [(kw, clock, body) for name, kw, clock, body
                                  in BODY.findall(files.get(stem + "_spec.sv", ""))
                                  if name == label]
                        wanted = "disable iff (rst) (" + predicate + ")"
                        exact = (len(actual) == 1 and actual[0][:2] == ("assume", "clk") and
                                 canonical(actual[0][2]) == canonical(wanted) and
                                 "// instance: " + instance + "\n" in now and
                                 "// from: reason_unit." + label + "\n" in now)
                        check(exact, f"reason_unit/{stem}/{label}: exact original abort and implicit sampling body")
                        if exact:
                            was.discard(("body", label, canonical("always rst || " + predicate)))
                            was.add(("body", label, canonical(wanted)))
            # The old printer lost the width of this corpus's 8'hFF.
            # Require the exact restored unsigned eight-bit literal here;
            # do not erase widths from arbitrary bodies or rewrite the
            # historical baseline, especially for concatenation operands.
            if top == "blackbox_unit":
                for label in ("p_other", "p_wdata"):
                    old = ("body", label, canonical("always a_wdata_i != 255"))
                    if old in was:
                        was.remove(old)
                        was.add(("body", label,
                                 canonical("always a_wdata_i != 8'b11111111")))
            missing = was - atoms(files.get(stem + "_spec.sv", "")) - \
                atoms(files.get(stem + "_notes.md", ""), markdown=True)
            check(not missing,
                  f"{top}/{stem}: all {len(was)} item(s) of the old single "
                  f"file are in the new pair" +
                  ("" if not missing else f" -- lost {sorted(missing)[:3]}"))
            if broken:
                check(all(f"{label}:" in now for label in broken),
                      f"{top}/{stem}: the {len(broken)} entr(ies) HEAD could "
                      "not print are present, and now printable")
            # The other direction: the .sv holds Tier-1 and constants only,
            # the .md holds Tier-2 only. A Tier-2 heading in the .sv or a
            # property statement in the .md is the split done wrong.
            check("## " not in files.get(stem + "_spec.sv", ""),
                  f"{top}/{stem}: no Tier-2 entry leaked into the .sv")
            check(not BODY.findall(files.get(stem + "_notes.md", "")),
                  f"{top}/{stem}: the notes file asserts and assumes nothing")


# ---------------------------------------------------------------------------


def proofLines(text):
    """Every `proof:' body, with a wrapped one joined back into a sentence.

    The discharge sentence on an assumed entry is wrapped to the file's column
    limit (PART 2), and only that one is -- the continuation is a `//   ' line
    following a `// proof: ' line, so the two are joined here and nothing else
    in the file can be mistaken for one.
    """
    bodies = []
    inProof = False
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("// proof: "):
            bodies.append(stripped[len("// proof: "):])
            inProof = True
        elif inProof and stripped.startswith("//   "):
            bodies[-1] += " " + stripped[len("//   "):]
        else:
            inProof = False
    return bodies

def proofEntries(text):
    """{label: proof body} for one `_spec.sv', wrapped sentences joined.

    proofLines() answers `what does this file say'; this answers `about
    which entry', which is what a check on one sentence of one property
    needs. The statement follows its own `proof:' comment immediately, so
    the pairing is the file's own layout rather than an index into it.
    """
    entries = {}
    body = None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("// proof: "):
            body = stripped[len("// proof: "):]
            continue
        if body is not None and stripped.startswith("//   "):
            body += " " + stripped[len("//   "):]
            continue
        declaration = re.match(r"^  (\w+): ass(?:ert|ume) property", line)
        if declaration and body is not None:
            entries[declaration.group(1)] = body
        body = None
    return entries

def entryProofs(text):
    """{label: proof line} for one product file."""
    found, pending = {}, None
    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("// proof: "):
            pending = stripped[len("// proof: "):]
            continue
        hit = re.match(r"(\w+):\s*(assert|assume)\s+property", stripped)
        if hit and pending is not None:
            found[hit.group(1)] = pending
            pending = None
    return found

# L. THE RESERVED PREFIX ON AN `assert' IS A HARD ERROR (ruling 8, 2026-08-04).
#
# `reset_contract...' is read as a reset-contract environment fact, and an
# `assert' that claims it is neither an obligation (reset contracts are never
# proved) nor -- when its signals are ones the instance drives -- a premise.
# It used to vanish with no diagnostic anywhere (report.md, section 12,
# leftover 4); then it was a loud warning; ruling 8 makes it a REFUSAL.
#
# The reason the gate is the hardest one available is the OTHER direction of
# the same accident: an `assert' over signals the instance only RECEIVES
# becomes an initial-state premise, so a sentence written as an obligation is
# GRANTED to the engine instead of discharged. That is the error class that
# can put an undischarged proof into a published table, and the prefix has no
# legal `assert' use at all, so the gate costs nothing in false positives.
#
# FOUR KNOWN ANSWERS, and the last two are what stop this from being a check
# that a tool which refuses everything would also pass:
#
#   the driven direction    `reset_contract_mislabel_unit' -- refused, named,
#                           non-zero exit, nothing written.
#   the granted direction   `reset_contract_granted_unit' -- the same, and it
#                           is the direction the ruling is really about.
#   an ordinary boundary    `reset_contract_unit' -- unchanged: exit zero, no
#                           error, the same three properties as ever.
#   the surviving warning   `reset_contract_driven_unit' -- a correctly
#                           written reset-contract ASSUME that can feed no
#                           premise is still a warning and the run still
#                           finishes, which is the half of the old behaviour
#                           ruling 8 deliberately did not touch.
#
# The last two are checked AGAINST EACH OTHER as well as on their own: the
# quiet boundary must warn about nothing (so "the warning fired" means
# something), and the two must produce the same counts, the same ledger and
# the same verdicts (so the warning means only that -- a warning).

MISLABELLED = [
    ("reset_contract_mislabel_unit", "reset_contractual_silence",
     "over a signal the instance drives"),
    ("reset_contract_granted_unit", "reset_contractual_quiet_request",
     "over signals the instance only receives"),
]


def reservedPrefix():
    print("\n== L. the reserved prefix on an `assert' stops the run")
    for top, label, direction in MISLABELLED:
        out = tempfile.mkdtemp(prefix="veval_prefix_out_")
        log = tempfile.mkdtemp(prefix="veval_prefix_log_")
        try:
            # NOT `run()': that helper raises on a non-zero exit, and a
            # non-zero exit is the answer being checked.
            done = subprocess.run(
                [VEVAL, "transport", "--tier2-notes", "--placement", "split",
                 os.path.join(ROOT, "test/tools", "reset_contract_unit.sv"),
                 "--top", top, "--out", out, "--log", log],
                capture_output=True, text=True, timeout=1800)
            check(done.returncode != 0,
                  f"{top}: the run exits non-zero ({direction}) -- exit "
                  f"{done.returncode}")
            check(f"error: reserved label -- {top}.{label}:" in done.stderr,
                  "and the offending label is named, as an error")
            check("must be written `assume property'" in done.stderr,
                  "and the message says what to do about it")
            check("Nothing was transported and nothing was proved" in
                  done.stderr and "ruling 8" in done.stderr,
                  "and the summary line says nothing was done, citing the "
                  "ruling")
            # BEFORE ANY WORK. The refusal is worth nothing if a product, a
            # log or a verdict was already written when it fired.
            left = sorted(os.listdir(out)) + sorted(os.listdir(log))
            check(not left,
                  f"{top}: neither a product nor a log was written -- {left}")
            check("wrote " not in done.stderr,
                  "and the run announced writing nothing")
        finally:
            shutil.rmtree(out, ignore_errors=True)
            shutil.rmtree(log, ignore_errors=True)

    # AND THE BOUNDARY THAT IS NOT MISLABELLED IS UNTOUCHED. Same file, one
    # entry different.
    plain = tempfile.mkdtemp(prefix="veval_prefix_plain_")
    plainLog = tempfile.mkdtemp(prefix="veval_prefixlog_plain_")
    driven = tempfile.mkdtemp(prefix="veval_prefix_driven_")
    drivenLog = tempfile.mkdtemp(prefix="veval_prefixlog_driven_")
    try:
        _, quiet = run("reset_contract_unit.sv", "reset_contract_unit",
                       outDir=plain, logDir=plainLog)
        check("reserved label" not in quiet,
              "the same boundary without the mislabel is not refused and "
              "warns about no label")
        # AND WARNS ABOUT NOTHING ELSE EITHER. The negative control for the
        # surviving warning below: a boundary whose reset contract does feed
        # its premise must say nothing at all, or "the warning fired" stops
        # being evidence that anything in particular happened.
        check("fed no initial premise" not in quiet,
              "nor about a premise, since its reset contract feeds one")
        stated = {re.search(r"ledger: boundary states (\d+) propert",
                            open(os.path.join(plain, name)).read()).group(1)
                  for name in sorted(os.listdir(plain))
                  if name.endswith("_spec.sv")}
        check(stated == {"3"},
              f"and its ledger still counts three properties (found {stated})")

        # THE OTHER DIRECTION, STILL A WARNING (ruling 8's second half). A
        # reset contract written correctly as an `assume' that cannot feed a
        # premise -- its signal is one the instance drives -- is announced and
        # the run finishes with its product intact.
        _, loud = run("reset_contract_unit.sv", "reset_contract_driven_unit",
                      outDir=driven, logDir=drivenLog)
        check("fed no initial premise at 2 landing(s)" in loud and
              "reset_contract_driven_unit.reset_contract_published_quiet" in
              loud,
              "a reset-contract `assume' that feeds no premise is still a "
              "warning, naming the entry and the landings")
        check("error: reserved label" not in loud,
              "and it is NOT refused -- the prefix is legal on an `assume'")

        # NOT ONE COUNT MOVES, over the two boundaries that still produce a
        # product. The warning is a warning: it says something happened, it
        # does not make anything happen. The tool's own summary lines first --
        # the paths in them name each run's own directories, so the
        # comparison is of the counts and not of the sentences.
        def counts(stderr):
            return [line.split(" -- ")[1] for line in stderr.splitlines()
                    if line.startswith("wrote ") and " -- " in line] + \
                   [line.split(" to ")[0] for line in stderr.splitlines()
                    if line.startswith("wrote ") and "verdict(s)" in line]
        check(counts(quiet) == counts(loud) and counts(quiet),
              f"and the product's counts are unchanged -- {counts(loud)}")
        drivenStated = {re.search(r"ledger: boundary states (\d+) propert",
                                  open(os.path.join(driven, name)).read())
                        .group(1)
                        for name in sorted(os.listdir(driven))
                        if name.endswith("_spec.sv")}
        # THREE ON BOTH SIDES, and the second reset-contract entry is why
        # this is worth its line: an environment fact is never counted as
        # intent, whether or not it managed to feed a premise.
        check(drivenStated == {"3"},
              "and its ledger counts the same three properties -- the extra "
              "reset-contract entry is an environment fact either way (found "
              f"{drivenStated})")

        def decided(where):
            entries = entryProofs(open(os.path.join(where,
                                                    "cfg_route_spec.sv")).read())
            return {label: line.split("; recorded in")[0]
                    for label, line in entries.items()}
        check(decided(plain) == decided(driven) and decided(plain),
              "and every entry, verdict and premise count is the boundary's "
              f"own -- {decided(driven)}")
        check(not any(label.startswith("reset_contract")
                      for label in decided(driven)),
              "with the reset-contract entries still not written out as "
              "properties anywhere")
    finally:
        for path in (plain, plainLog, driven, drivenLog):
            shutil.rmtree(path, ignore_errors=True)


# ---------------------------------------------------------------------------
# M. RULING D3 -- WHAT A NOTES FILE WRITES OUT, AND WHAT IT COUNTS.
#
# 66,152 Tier-2 not-carried entries over 1,304 notes files on coral-npu, and
# the measured population is that almost none of them is about this tool: on
# the frozen log 56,320 say `rstn arrived and nothing else did', 9,680 say
# `the reset guard does not reach here', and NOT ONE is a binding shape sigma
# refused. So an entry of its own is written for shape-level evidence --
# EdgeFact SliceOutside or SliceRefused -- and everything else is counted, by
# class, per module.
#
# The known answers are reason_unit's, which has all four cases at once;
# blackbox_unit's, where the criterion is sharpest (BLACKBOX-INTERFACE is a
# real refusal code and is still counted rather than written out, because
# `the target has no body' is a fact about the module, not a binding shape);
# and select_shapes' `p_exp @ u_exp', the landing that arrived and failed its
# round trip, which this ruling moved OUT of the counted bucket.
#
# FIVE THINGS ARE CHECKED, and the first is the one that makes the rest
# meaningful: a written-out entry is BYTE-IDENTICAL to what it was before the
# filter. The ruling changed which entries are in the file and nothing else.
#
# The fifth is the arithmetic, and it is about THREE populations rather than
# two: the headline partitions into written-out plus counted-by-class, and
# the class lines in the notes files total MORE than either, because they
# also count the pairs nothing arrived at and no premise fired on. Each
# number the run prints is checked against the population it names.

# leaf2 receives `p_staged' refused as WIDTH-TYPE/read-outside: the port
# carries clean runs of `wide' and this property reads outside them, which is
# exactly the shape-level evidence the ruling keeps. Pinned verbatim.
KEPT_ENTRY = """## p_staged -- did not arrive

Should read spec from {spec} (p_staged)

reason: WIDTH-TYPE/read-outside

Stopped by:

  - reason_unit.wide refused: WIDTH-TYPE/read-outside  \
[partial-bits carried by reason_unit.u_slice.a]
"""


def notCarriedRaw(design, top):
    """How many rows scripts/table.py would count in its Tier-2 column.

    Its `concerned' predicate over the blocked rows of the log, which is what
    the chip tables have always shown and what ruling D3 must not move: the
    filter decides what a reader of one module is SHOWN, and the tables read
    the log.
    """
    if os.path.join(ROOT, "scripts") not in sys.path:
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import table as chipTable

    log = tempfile.mkdtemp(prefix="veval_d3_log_")
    try:
        run(design, top, logDir=log)
        data = json.load(open(os.path.join(log, "transport.json")))
        return sum(1 for row in data["transports"]
                   if row["result"] == "blocked" and chipTable.concerned(row)
                   and not last(row["property"]).startswith("reset_contract"))
    finally:
        shutil.rmtree(log, ignore_errors=True)


def filtering():
    print("\n== M. what a notes file writes out, and what it counts (D3)")

    files = products("reason_unit.sv", "reason_unit")

    # 1. THE KEPT ENTRY IS BYTE-IDENTICAL. Nothing about a notice with
    #    shape-level evidence changed; only which notices are in the file.
    expected = KEPT_ENTRY.format(spec=os.path.join(ROOT,
                                                   "test/tools/reason_unit.sv"))
    check(expected in files["leaf2_notes.md"],
          "the WIDTH-TYPE/read-outside entry is written out, byte for byte "
          "as it was before the filter, plus the `reason:' line D5 adds -- "
          "the D3 vocabulary, so joining this file to reach.json joins one "
          "word to itself")
    aggregate = products("reason_unit.sv", "reason_unit")["leaf__reason_unit"
                                                          "_u_agg_notes.md"]
    check("refused: WIDTH-TYPE/read-outside" in aggregate and "[3:2] -> [3:2]" in aggregate,
          "the known fixed concatenation remains refused because the requested low bits are absent")

    # 2. THE ZERO-RELATION ROWS ARE NOT WRITTEN OUT, AND ARE COUNTED. At
    #    `u_const' every property of the boundary observes `wide', which no
    #    binding of that instance mentions; the only thing that arrives is
    #    `rst'. The old product wrote three entries here saying `rst arrived
    #    as rst' and nothing else.
    const = files["leaf__reason_unit_u_const_notes.md"]
    check(not NEW_HEADING.search(const),
          "the instance no property of the boundary has a port-binding "
          "relation to writes out no entry at all")
    for label in ("p_aggregate", "p_outside", "p_whole"):
        check(f"## {label} " not in const,
              f"{label} is not an entry of its own at u_const")
    check(re.search(r"^  - no port-binding relation: 4$", const, re.M),
          "and all four are counted under `no port-binding relation' -- the "
          "label says what sigma established, not that the nets are "
          "unconnected")
    check("no relation:" not in const,
          "and the bare label `no relation', which reads as `structurally "
          "unconnected', is nowhere in the product")

    # 3. THE CLASSES ARE THE MECHANISM, not one undifferentiated number. At
    #    `u_staged' the same properties are turned away by two different
    #    things -- the `disable iff' guard cannot travel, and `wide' reaches
    #    the instance only across a clock edge -- and the breakdown says so.
    staged = files["leaf_nr_notes.md"]
    check(re.search(r"^  - DISABLE-IFF-INCOMPATIBLE: 3$", staged, re.M) and
          re.search(r"^  - NO-SAME-CYCLE-WITNESS: 1$", staged, re.M),
          "the counted rows are broken down by the class that stopped them, "
          "not summed into one number")
    check(not NEW_HEADING.search(staged),
          "and none of them is written out one by one")

    # BLACKBOX-INTERFACE is the sharp case: a code fired, and it is still
    # counted. `other' has no binding into the blackbox at all, so the
    # property has nothing to do with that module -- what the code says is
    # that the module has no body, which is not a binding shape.
    blackbox = products("blackbox_unit.sv", "blackbox_unit")["ram_2p_notes.md"]
    check("## p_other" not in blackbox and
          re.search(r"^  - BLACKBOX-INTERFACE: 1$", blackbox, re.M),
          "a refusal code that is a fact about the TARGET rather than about "
          "the binding shape is counted, not written out")

    # THE LANDING THAT DID NOT ROUND-TRIP. Ruling D3 moved it out of the
    # counted bucket, where it was described as having no relation to the
    # module -- false about a landing that arrived. select_shapes' `p_exp @
    # u_exp' is the measured case: the atom is retyped through a packed-
    # struct cast the round trip does not recover. It gains that corpus a
    # ninth notes file and moves its `Tier-2 not whole' from 0 to 1.
    shapes = products("select_shapes.sv", "select_shapes")
    check("exp_pe_notes.md" in shapes,
          "a landing that arrived and failed its round trip gets a notes "
          f"file of its own -- {sorted(shapes)}")
    check(len([name for name in shapes if name.endswith("_notes.md")]) == 9,
          "nine notes files, the ninth being that one")
    entry = shapes.get("exp_pe_notes.md", "")
    check("## p_exp -- arrived, but not as a property of this module" in entry,
          "and it is written out as an entry, not counted")
    check("Stopped by: substituting sigma back into the transported\n"
          "property does not recover the property it came from." in entry,
          "and the entry says the round trip is what stopped it, rather than "
          f"leaving `Stopped by' empty -- {entry[-400:][:200]!r}")
    where = tempfile.mkdtemp(prefix="veval_d3_shapes_")
    try:
        _, shapesSummary = run("select_shapes.sv", "select_shapes",
                               outDir=where)
    finally:
        shutil.rmtree(where, ignore_errors=True)
    check("1 Tier-2 not whole" in shapesSummary,
          "and the run counts it as Tier-2 not whole, which was 0 before "
          f"-- {[l for l in shapesSummary.splitlines() if 'Tier-2' in l]}")

    # 4. THE HEADER IS HONEST. Both numbers, separately, in every notes file
    #    in every corpus -- and a breakdown in every one of them, so no file
    #    can read as "this is everything that did not carry".
    for design, top in ALL_CORPORA:
        made = products(design, top)
        notes = {name: text for name, text in made.items()
                 if name.endswith("_notes.md")}
        if not notes:
            continue
        ledgers = []
        for name, text in notes.items():
            hit = re.search(r"^Ledger: .*?; (?:nothing is|(\d+) (?:is|are)) "
                            r"written out below; (\d+) more did not carry and "
                            r"(?:is|are) counted by class below, not written "
                            r"out\.$", text, re.M)
            ledgers.append((name, hit))
        check(all(hit for _, hit in ledgers),
              f"{top}: every notes ledger states what it writes out and what "
              "it only counts, as two numbers -- " +
              str([name for name, hit in ledgers if not hit]))
        # The written-out number is the number of entries actually there.
        wrong = [name for name, hit in ledgers
                 if hit and len(NEW_HEADING.findall(notes[name])) !=
                 int(hit.group(1) or 0)]
        check(not wrong,
              f"{top}: and the number it claims to write out is the number of "
              f"entries in the file -- {wrong}")
        check(all(AGGREGATE.search(text) for text in notes.values()),
              f"{top}: every notes file carries the breakdown, `0' included, "
              "so none of them reads as a complete listing")

    # 5. EVERY PRINTED NUMBER IS TRUE, and there are THREE populations, not
    #    two. They are nested and they are not equal, so each is checked
    #    against what it actually counts:
    #
    #      headline    the pairs that DID NOT CARRY and that an earlier run
    #                  wrote out -- what scripts/table.py's Tier-2 column
    #                  counts off the log, and what report.md's 66,152 is.
    #                  Partitioned exactly by `written out' + `counted by
    #                  class'
    #      breakdowns  what the class lines in the notes files add up to,
    #                  which is LARGER: they also count the pairs nothing
    #                  arrived at and no premise fired on, which no run has
    #                  ever written out. Stated on its own line when it
    #                  differs, with the difference named
    #
    #    Reporting one number for both is the failure this check exists for:
    #    a reader who adds up the breakdowns and gets more than the headline
    #    must find that difference explained rather than have to guess.
    for design, top in ALL_CORPORA:
        out = tempfile.mkdtemp(prefix="veval_d3_out_")
        try:
            _, summary = run(design, top, outDir=out)
            files = {name: text for name, text in readProduct(out).items()
                     if name.endswith("_notes.md")}
        finally:
            shutil.rmtree(out, ignore_errors=True)
        hit = re.search(r"(\d+) Tier-2 not carried \((\d+) written out, "
                        r"(\d+) counted by class\)", summary)
        raw = notCarriedRaw(design, top)
        check(hit is not None and int(hit.group(1)) == raw,
              f"{top}: the headline `N Tier-2 not carried' is still the raw "
              f"count scripts/table.py shows ({hit.group(1) if hit else None} "
              f"vs {raw})")
        check(hit is not None and
              int(hit.group(2)) + int(hit.group(3)) == int(hit.group(1)),
              f"{top}: and `written out' + `counted by class' PARTITIONS it "
              f"-- {hit.group(0) if hit else None}")

        # The other population, and the line that discloses it.
        breakdowns = sum(int(n) for text in files.values()
                         for n in CLASS_LINE.findall(text))
        aggregated = int(hit.group(3)) if hit else -1
        extra = re.search(r"the class lines in those notes files count (\d+) "
                          r"in all -- (\d+) more pair", summary)
        if breakdowns == aggregated:
            check(extra is None,
                  f"{top}: the breakdowns total the same {breakdowns}, so no "
                  "second line is printed")
        else:
            check(extra is not None and
                  int(extra.group(1)) == breakdowns and
                  int(extra.group(2)) == breakdowns - aggregated,
                  f"{top}: the class lines total {breakdowns}, more than the "
                  f"{aggregated} of the headline, and the run says so with "
                  f"both numbers -- {extra.group(0) if extra else 'no line'}")


# ---------------------------------------------------------------------------
# N. THE PREREQUISITE BLOCK IS A PARSE INSTRUCTION (ruling 6, 2026-08-04).
#
# Section B checks that every product parses, each against its own bar. This
# section checks that the bar is not being met vacuously: that the block says
# something a reader could not have guessed, that it is load-bearing in both
# of the ways it claims to be, and that the paths in it came from the run
# rather than from the tool's source.
#
# The corpus is test/tools/package_ref_unit.sv, which copies PLENA_full's two
# shapes: a package-qualified opcode (`plena_spec.sv:390-392', `tl_pkg::Get')
# and two compilation-unit-scope opcodes (`plena_spec.sv:575-582',
# `$unit::C_BREAK' / `$unit::INVALID_OPCODE'). Those are the shapes that made
# eight of PLENA_full's products unreadable on their own.

def prerequisiteBlock():
    print("\n== N. a product that names another compilation unit says so")
    out = tempfile.mkdtemp(prefix="veval_prereq_")
    moved = tempfile.mkdtemp(prefix="veval_prereq_moved_")
    try:
        run("package_ref_unit.sv", "package_ref_unit", outDir=out)
        product = os.path.join(out, "tl_ref_master_spec.sv")
        body = open(product).read()

        # WHAT THE PRODUCT PRINTS is the boundary's own vocabulary, not a
        # number. If this ever stops holding, the ruling has no subject.
        check(scopedNames(body) ==
              {"tl_ref_pkg::Get", "$unit::C_BREAK", "$unit::INVALID_OPCODE"},
              "the product prints the qualified names the boundary wrote -- "
              f"{sorted(scopedNames(body))}")

        needs = declaredPrerequisites(body)
        pkg = os.path.join(ROOT, "test/tools/package_ref_pkg.sv")
        unit = os.path.join(ROOT, "test/tools/package_ref_opcodes.sv")
        # THE PACKAGE COMES FIRST, and that is the requirement rather than an
        # ordering of convenience: a file that names a package must be read
        # after it.
        check(needs == [pkg, unit],
              f"its header declares the package file first -- {needs}")
        check("$unit -- $unit::C_BREAK, $unit::INVALID_OPCODE" in body and
              "tl_ref_pkg -- tl_ref_pkg::Get" in body,
              "and says which names each prerequisite answers for")
        # The design file is an input of the run and declares neither, so it
        # must not be listed: a prerequisite list that names every input is a
        # list that says nothing.
        check(os.path.join(ROOT, "test/tools/package_ref_unit.sv")
              not in needs,
              "and does NOT list the run's other input, which declares "
              "neither")

        def ebmc(argv):
            done = subprocess.run([EBMC] + argv, capture_output=True,
                                  text=True, timeout=300)
            return done.returncode, done.stdout, done.stderr

        # 1. THE DECLARED ORDER PARSES. Section B makes this check too; it is
        #    repeated here because the four negatives below mean nothing
        #    without it.
        code, _, why = ebmc(needs + [product, "--show-modules"])
        check(code == 0 and not why.strip(),
              f"the declared order parses -- exit {code} {why.strip()[:60]}")

        # 2. THE FILE ALONE DOES NOT. The block is not decoration.
        code, _, why = ebmc([product, "--show-modules"])
        check(code != 0 and "syntax error" in why,
              "and the file alone is a syntax error, which is why the block "
              f"exists -- {why.strip().splitlines()[:1]}")

        # 3. THE ORDER IS LOAD-BEARING. Same files, product first.
        code, _, why = ebmc([product] + needs + ["--show-modules"])
        check(code != 0 and "syntax error" in why,
              "and the same files with the product FIRST are a syntax error, "
              "so `read these first' is the instruction it says it is")

        # 4. THE `$unit' HALF IS LOAD-BEARING TOO, and it is invisible to a
        #    parse: a qualified name in the compilation unit parses and then
        #    fails to typecheck. Withheld, the failure names the scope.
        code, _, why = ebmc([pkg,
                             os.path.join(ROOT,
                                          "test/tools/package_ref_unit.sv"),
                             product, "--top", "tl_ref_master_spec",
                             "--show-properties"])
        check(code != 0 and "not found in package $unit" in why,
              "withholding the compilation-unit prerequisite fails to "
              f"typecheck, by name -- {why.strip().splitlines()[:1]}")

        # 5. AND WITH EVERYTHING, IT ELABORATES -- the properties come back
        #    with their qualified names intact, which is the sentence the
        #    boundary wrote and the reason none of this was solved by printing
        #    numbers.
        code, said, why = ebmc(needs +
                               [os.path.join(ROOT,
                                             "test/tools/package_ref_unit.sv"),
                                product, "--top", "tl_ref_master_spec",
                                "--show-properties"])
        check(code == 0 and "tl_ref_pkg::Get" in said and
              "$unit::C_BREAK" in said,
              "and with every prerequisite it typechecks and synthesises, "
              f"the qualified names intact -- exit {code}")

        # THE PATHS ARE DERIVED FROM THE RUN, not compiled into the tool.
        # Move the two declarations somewhere else, point the run at the
        # copies, and the header must follow them.
        for name in ("package_ref_pkg.sv", "package_ref_opcodes.sv"):
            shutil.copy(os.path.join(ROOT, "test/tools", name),
                        os.path.join(moved, name))
        elsewhere = tempfile.mkdtemp(prefix="veval_prereq_out_")
        try:
            argv = [VEVAL, "transport", "--tier2-notes", "--placement", "split",
                    os.path.join(moved, "package_ref_pkg.sv"),
                    os.path.join(moved, "package_ref_opcodes.sv"),
                    os.path.join(ROOT, "test/tools/package_ref_unit.sv"),
                    "--top", "package_ref_unit", "--out", elsewhere]
            done = subprocess.run(argv, capture_output=True, text=True,
                                  timeout=1800)
            if done.returncode != 0:
                raise SystemExit(done.stderr[-2000:])
            declared = declaredPrerequisites(
                open(os.path.join(elsewhere,
                                  "tl_ref_master_spec.sv")).read())
            check(declared == [os.path.join(moved, "package_ref_pkg.sv"),
                               os.path.join(moved, "package_ref_opcodes.sv")],
                  "the paths follow the run's own inputs rather than being "
                  f"constants -- {declared}")
        finally:
            shutil.rmtree(elsewhere, ignore_errors=True)

        # AND THE RUN SAYS HOW MANY of its products a reader cannot hand to a
        # prover on their own, rather than leaving it in the headers.
        announced = tempfile.mkdtemp(prefix="veval_prereq_say_")
        try:
            _, said = run("package_ref_unit.sv", "package_ref_unit",
                          outDir=announced)
            check("2 of those module spec(s) name another compilation unit" in
                  said,
                  "and the run announces both of them")
        finally:
            shutil.rmtree(announced, ignore_errors=True)
    finally:
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(moved, ignore_errors=True)


# ---------------------------------------------------------------------------
# O. THE PRODUCT'S TWO DIRECTORIES (ruling, Leiqi, 2026-08-05).
#
# The split of the product into two files gave it two readers; on a real
# benchmark it also gave the first reader a directory he cannot read. The
# product of PLENA_full is 215 `_spec.sv' among 3,940 `_notes.md': the files
# the tool exists to produce are 5% of their own directory. So the notes go one
# level down, into `Tier2/', and the root holds the Tier-1 files alone.
#
# It is a LAYOUT change and nothing else -- the same files, the same entries,
# the same counts -- so what this section checks is the layout itself, and the
# one thing a move can silently break: a pointer from one file to the other
# that no longer resolves from where it is read.
#
# Plus the two operational consequences. The sweep now owns two directories,
# which is what MIGRATES a product directory an older veval wrote: its
# root-level notes files are stale by the fact of where they sit, and the next
# run deletes them as it writes the new ones below. And the whole thing has to
# be idempotent, because a product directory is regenerated over itself.

SPEC_IN_NOTES = re.compile(r"[\w./]*\w_spec\.sv")
NOTES_IN_SPEC = re.compile(r"[\w./]*\w_notes\.md")


def layout():
    print("\n== O. the Tier-1 root and the Tier2/ subdirectory")
    pairs = orphans = 0
    for design, top in ALL_CORPORA:
        out = tempfile.mkdtemp(prefix="veval_layout_")
        try:
            run(design, top, outDir=out)
            entries = sorted(os.listdir(out))
            rootFiles = [name for name in entries
                         if os.path.isfile(os.path.join(out, name))]
            subdirs = [name for name in entries
                       if not os.path.isfile(os.path.join(out, name))]
            # THE ROOT IS THE TIER-1 DIRECTORY. Nothing else is in it, which
            # is the whole point: `ls' answers "what can I hand a prover".
            stray = [name for name in rootFiles
                     if not name.endswith("_spec.sv")]
            check(not stray,
                  f"{top}: the product root holds Tier-1 files only -- "
                  f"{len(rootFiles)} file(s)" +
                  ("" if not stray else f", strays {stray}"))
            check(subdirs in ([], [TIER2]),
                  f"{top}: and one subdirectory at most, `{TIER2}/' -- "
                  f"{subdirs}")

            tier2 = os.path.join(out, TIER2)
            notes = sorted(os.listdir(tier2)) if os.path.isdir(tier2) else []
            stray = [name for name in notes
                     if not name.endswith("_notes.md") or
                     not os.path.isfile(os.path.join(tier2, name))]
            check(not stray,
                  f"{top}: `{TIER2}/' holds Tier-2 notes only -- "
                  f"{len(notes)} file(s)" +
                  ("" if not stray else f", strays {stray}"))

            # EVERY POINTER RESOLVES FROM WHERE IT IS READ. A file naming its
            # counterpart by the bare name would have been right yesterday and
            # is an instruction to open a file that is not there today, so the
            # names are checked by opening them, relative to the file that
            # prints the name.
            #
            # The one name that is NOT a pointer: a notes ledger saying `there
            # is no `../X_spec.sv'' is telling the reader the file does not
            # exist, and is checked as such in section A.
            broken = []
            for name in rootFiles:
                text = open(os.path.join(out, name)).read()
                for named in set(NOTES_IN_SPEC.findall(text)):
                    if not os.path.isfile(os.path.join(out, named)):
                        broken.append(f"{name} -> {named}")
            for name in notes:
                text = open(os.path.join(tier2, name)).read()
                for named in set(SPEC_IN_NOTES.findall(text)):
                    if f"there is no `{named}'" in text:
                        continue
                    if not os.path.isfile(os.path.join(tier2, named)):
                        broken.append(f"{TIER2}/{name} -> {named}")
            check(not broken,
                  f"{top}: every pointer between the two tiers resolves from "
                  f"the file that prints it -- {broken[:3]}")

            # And the two shapes the ruling is about, counted over the suite
            # rather than asserted of one corpus.
            for name in notes:
                stem = name[:-len("_notes.md")]
                spec = stem + "_spec.sv"
                text = open(os.path.join(tier2, name)).read()
                if spec in rootFiles:
                    pairs += 1
                    check(f"see {TIER2}/{name}" in
                          open(os.path.join(out, spec)).read() and
                          f"`../{spec}'" in text,
                          f"{top}/{stem}: both tiers -- the .sv at the root "
                          f"points at `{TIER2}/{name}', the notes back at "
                          f"`../{spec}'")
                else:
                    orphans += 1
                    check(f"there is no `../{spec}'" in text or
                          f"`../{spec}' holds the design's own constants"
                          in text,
                          f"{top}/{stem}: Tier-2 only -- the notes file is "
                          f"under `{TIER2}/', nothing of it is at the root, "
                          "and its ledger says why")
        finally:
            shutil.rmtree(out, ignore_errors=True)
    check(pairs > 0 and orphans > 0,
          f"the corpora exercise both shapes -- {pairs} module(s) with both "
          f"tiers, {orphans} with Tier-2 alone")

    # THE SELF-MIGRATION. A product directory an older veval wrote has its
    # notes at the root; the sweep deletes them there, counts them, and the
    # run says so. Both cases: a module this run no longer writes at all, and
    # -- the sharp one -- a module it writes now under `Tier2/', where the
    # name is in the run's own written set and only the DIRECTORY says the
    # root copy is a leftover.
    work = tempfile.mkdtemp(prefix="veval_migrate_")
    try:
        out = os.path.join(work, "out")
        run("reason_unit.sv", "reason_unit", outDir=out)
        before = readProduct(out)
        # The pre-split layout, built out of this run's own bytes: the same
        # notes file at the root, where an older veval put it, under a name
        # this run writes and under one it does not.
        current = before["leaf2_notes.md"]
        open(os.path.join(out, "leaf2_notes.md"), "w").write(current)
        open(os.path.join(out, "gone_notes.md"), "w").write(current)
        _, summary = run("reason_unit.sv", "reason_unit", outDir=out)
        check("removed 2 file(s) left by an earlier run" in summary,
              "a pre-split product directory migrates itself: both root-level "
              "notes files are counted as stale -- " +
              str([line for line in summary.splitlines()
                   if "left by an earlier run" in line]))
        left = [name for name in sorted(os.listdir(out))
                if name.endswith("_notes.md")]
        check(not left,
              f"and neither is at the root any more -- {left}")
        check(os.path.isfile(notesPath(out, "leaf2_notes.md")),
              "while the notes file this run wrote, one level down, is "
              "untouched")

        # IDEMPOTENCE. The migrated directory is byte for byte the one a
        # clean run wrote, and a further run over it changes and sweeps
        # nothing.
        after = readProduct(out)
        check(after == before,
              "and what is left is byte for byte what a clean run wrote")
        _, again = run("reason_unit.sv", "reason_unit", outDir=out)
        check("left by an earlier run" not in again,
              "and a run over its own output removes nothing -- stale is 0")
        check(readProduct(out) == after,
              "and writes the same bytes a third time")
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# P. THE DISCHARGE REPORT, THE PREMISE TIERS AND THE AUTHORED-ASSUME GUARD.
#
# An assumption granted at one instance is sound only because the same
# property is discharged as an obligation at the instance that drives its
# signals. The tool always performed that pairing and never wrote it down: a
# product said `assumed here, discharged where it is asserted' about a
# property that may have been REFUTED at its driver, and nothing anywhere
# said which.
#
# Every number below is hand-computed in test/tools/discharge_unit.sv's own
# header, from the task book, before the tool was run over it -- the corpus is
# the statement of the known answers and this section is the comparison.
#
#   the four classifications   proved / refuted / undecided / host-promise,
#                              one of each of the first three and seven host
#                              promises, over ten assumed landings
#   precedence                 the refuted record also has an undecided site
#                              and is still `refuted': one instance failing
#                              to establish a property is not made good by
#                              another instance not being asked
#   the three tiers            unconditional (the premises are host
#                              promises), conditional-refuted (u_rcv is fed a
#                              premise refuted at its driver) and
#                              conditional-undecided (u_snk is fed one nobody
#                              decided)
#   the guard, both ways       it fires on the authored `assume' over `gnt_o',
#                              which u_drv drives, and does NOT fire on the
#                              authored `assume' over `rst', a chip input --
#                              nor on an `assert' that is an assumption at a
#                              leaf by direction, which is not an authoring
#                              question at all
#   and no behaviour change    the flagged entry is still `assume' in every
#                              file it lands in, still fed to every attempt
#                              at those instances, and the run still exits 0

DISCHARGE = "discharge_unit.sv"
DISCHARGE_TOP = "discharge_unit"
DUT = "discharge_unit.u_dut"


def d5Product():
    """THE PRODUCT'S SHAPE (SPEC-broadcast D5).

    The old product was one undifferentiated list of entries, and a reader
    scanning it for `what may this module rely on?' had to read every
    keyword. It also said where an entry CAME FROM and never how it got
    there, which is the question a reader who doubts a landing actually
    asks.
    """
    print("\n== O. the product's two sections, and what each entry says (D5)")

    files = products("discharge_unit.sv", "discharge_unit")
    spec = files["drv_spec.sv"]

    # 1. THE HEADER
    for line, what in (
            ("// depth:", "how deep this instance sits below the boundary"),
            ("// arrived:", "the four buckets restricted to this instance")):
        check(line in spec, f"the header carries `{line}' -- {what}")
    check("// command:  recorded verbatim in the run's effective_config.json"
          in spec,
          "and points at the command rather than embedding it: the product "
          "is a byte stream other things fingerprint, and the proving run "
          "and the regeneration that replays it differ in their argv by "
          "construction")
    depth = re.search(r"^// depth:\s+(\d+)", spec, re.M)
    check(depth is not None and depth.group(1) == "2",
          f"drv sits 2 below the boundary -- {depth.group(1) if depth else None}")

    # 2. THE TWO SECTIONS, in this order: a property's `premises:' line names
    #    the assumptions, so the assumptions have to have been read first.
    assumptions = spec.find("// ---- assumptions ----")
    properties = spec.find("// ---- properties ----")
    check(assumptions != -1 and properties != -1,
          "both section headings are in the file")
    check(assumptions < properties,
          "assumptions come first: a property's `premises:' line names them")
    for label, section in (("a_gnt_quiet", "assumptions"),
                           ("a_no_reset", "assumptions"),
                           ("p_gnt_holds", "properties"),
                           ("p_gnt_needs_req", "properties")):
        at = spec.find(f"\n  {label}:")
        start = assumptions if section == "assumptions" else properties
        end = properties if section == "assumptions" else len(spec)
        check(start < at < end, f"{label} is in the {section} section")

    # 3. EVERY ENTRY SAYS WHERE IT CAME FROM AND HOW IT GOT HERE.
    entries = [block for block in spec.split("\n\n")
               if "assert property" in block or "assume property" in block]
    check(len(entries) == 4, f"four entries in drv_spec.sv -- {len(entries)}")
    missing = [e.strip().splitlines()[-2][:40] for e in entries
               if "// from:" not in e or "// route:" not in e]
    check(not missing, f"each has a `from:' and a `route:' -- {missing}")

    # 4. THE ROUTE IS THE ONE graph.json RECORDS. Not a similar one: the
    #    product prints `routeOf', the same function the graph exports, so
    #    two readers of a landing cannot tell two stories about it.
    log = tempfile.mkdtemp(prefix="veval_d5_log_")
    try:
        run("discharge_unit.sv", "discharge_unit", logDir=log)
        graph = json.load(open(os.path.join(log, "graph.json")))
    finally:
        shutil.rmtree(log, ignore_errors=True)
    record = next(r for r in graph["records"]
                  if r["entry"].endswith("p_gnt_holds")
                  and r["instance"].endswith("u_drv"))
    hop = [h for h in record["route"] if h["kind"] == "binding"][0]
    check(hop["composite"] and hop["span"] == 2,
          f"graph.json calls the hop composite over 2 levels -- {hop['span']}")
    check("// route: binding(composite, 2 level(s))" in spec,
          "and the product says the same words")
    for pair in hop["relation"].split("; "):
        check(f"  //   {pair}" in spec,
              f"and lists the pair `{pair[:52]}'")

    # 5. ARRIVAL on an assumption, PREMISES on a property.
    check("// arrival: full" in spec,
          "an assumption says how much of it arrived")
    check("// premises: a_gnt_quiet a_no_reset" in spec,
          "and a property names the assumptions this file plants for it")
    check(spec.count("// premises:") == 2 and spec.count("// arrival:") == 2,
          "one of each per entry, and never both on one entry")

    # 6. A LOCAL PROPERTY THAT READS INSIDE A SUB-INSTANCE keeps its name,
    #    and the header says why. Ruling: such a property is a step on the
    #    ownership path, and rewriting or dropping it would lose the step.
    inside = products("ownership_path_unit.sv", "ownership_path_unit")
    mid = inside["mid_spec.sv"]
    check("always !u_dut.u_inner.q" in mid,
          "mid_spec.sv retains the exact nested DUT object at the ownership "
          "step with its legal wrapper hierarchy; no free wrapper alias or "
          "rewrite into mid ports replaces it")
    check("name a signal INSIDE a sub-instance" in mid and
          "ownership path" in mid,
          "and the header says so, and says it is a step on the ownership "
          "path rather than a leaked name")
    check("name a signal INSIDE a sub-instance" not in inside["inner_spec.sv"],
          "while inner_spec.sv, where the signal is the module's own `q', "
          "says nothing of the kind")


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit(f"{VEVAL} not found; cmake --build build first")
    # Section B needs the vendored prover, and a check that quietly does not
    # run is a check that passes. Refuse the whole suite instead, naming the
    # binary and how to get it: a smaller N with the same `all as expected'
    # line is indistinguishable from a green run.
    if not os.path.exists(EBMC):
        raise SystemExit(
            f"{EBMC} not found -- section B parses every product with the "
            "vendored prover and will not be skipped; build it with "
            "`make -C third_party/hw-cbmc/src -j\"$(nproc)\"'")
    record = "--record-pre2d" in sys.argv
    if record:
        equivalence(record=True)
        return 0
    vocabulary()
    compiles()
    equivalence()
    reservedPrefix()
    filtering()
    d5Product()
    prerequisiteBlock()
    layout()
    print(f"\n{passes} of {passes + len(failures)} checks as expected")
    for what in failures:
        print(f"  FAILED: {what}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
