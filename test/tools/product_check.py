#!/usr/bin/env python3
"""Known answers for PLAN-2d -- the product's vocabulary, its split, --prove.

The fourth known-answer corpus in this repository, after the SVA fragment,
the entailment criterion and the attribution codes. Driven through the CLI,
because the product IS the CLI's output and because two of the four things
PLAN-2d promises are only visible from outside: that the .sv file a prover is
handed actually parses, and that regenerating the product does not lose a
verdict an engine established.

Six sections.

  A  VOCABULARY (D1). The retired words -- claim:, equivalent, notice,
     design-stated -- appear nowhere in any product file, over every corpus
     that produces one. A grep, and it is the acceptance criterion verbatim.
  B  THE TIER-1 FILE PARSES (D1/D2). Each <module>_spec.sv is fed back to the
     tool's own frontend together with the design, and must elaborate with
     exactly the properties it declares; and the file ALONE is parsed by the
     vendored ebmc, which is what handing it to a prover means. This is not a
     formality: before PLAN-2d, 379 entries in the frozen products were an
     irep dump and 232 more used `||' between properties, so the file a reader
     was told to hand a prover did not parse at all -- and after PLAN-2d three
     coral products still did not, on a `!!rstn' the elaborating check could
     have caught but no corpus produced. Two printed forms the grammar has no
     production for are named as well -- a select on a bracketed expression
     and a signedness marker after the base letter -- because a parse stops
     at the first bad token and says nothing about the second: eight
     PLENA_full products carried both, and the `32'hs121' on line 220 hid the
     `$past(...)[0]' on line 400 until it was fixed.
  C  THE SPLIT LOSES NOTHING (D2). Against the bytes the PRE-PLAN-2d binary
     wrote -- test/tools/baseline/<top>.pre2d.txt, recorded from HEAD -- every
     item of information in the old single file is found again in the new
     .sv/.md pair: every entry and its label, every property body, every
     `from:' line, every refusal with its code and witness, every uncarried
     signal, every rebase run, every tie-off. Item by item, not by eye.
  D  THE FOUR PROOF LINES (D3, as amended by Leiqi 2026-08-03). proved /
     refuted / bounded-clean / unknown, each genuinely produced by running an
     engine on test/tools/prove_verdicts_unit.sv, plus both valves firing,
     plus the red line: a clean BOUNDED run is `bounded-clean (k=N)' -- its
     own status, never `proved' and no longer swept into `unknown'. And the
     two refinements ruled after the first proving table was read: the
     landing on the whole design is a stated exclusion rather than an
     attempt (R1), and an unknown is followed by one bounded scout whose
     answer, when it has one, replaces it (R3).
  E  ONE-COMMAND REBUILD (D3). The verdicts survive into log/<bench>/
     verdicts.json and come back on a regeneration that does no proving.
  F  A VERDICT IS AN ANSWER TO A QUESTION (Leiqi, the proving round). Edit the
     property a verdict was decided against and it is not replayed onto the
     new text; restore the text and it comes back. Plus the guard that makes
     `--out' safe to sweep: a directory holding a file veval did not generate
     is refused before anything is written or deleted.
  G  THE RESET CONTRACT (PLAN-3a W1, ruling D1). One property is refuted at
     cycle 0 by a free power-on state and decided once the chip's boundary
     states that reset is asserted at the initial instant -- the known-answer
     pair, in both reset polarities. The touchstone alongside it: the
     held-in-reset question is still refutable, which a one-shot reset would
     have made vacuous. And the accounting: the entry is not a Tier-1 entry,
     not in the ledger's count of what the boundary states, and named in the
     product as the premise it is.
  H  DERIVED INPUT FACTS (PLAN-3a W2). A tie-off and two spellings of a
     min-clamp are read off the parent's own instantiation and fed to the
     child; the same property about the same module with a free input in
     front of it is refuted. The proof line counts them separately from the
     carried assumptions.
  I  THE NARROW WHOLE-DESIGN EXCEPTION (PLAN-3a W3, ruling D2). A property
     whose only Tier-1 landing is the whole design is attempted; one that
     lands elsewhere too keeps the stated exclusion.
  J  A VERDICT IS ALSO AN ANSWER IN AN ENVIRONMENT (PLAN-3a, acceptance 3).
     Take the reset contract away and the verdicts decided under it are
     retired, with a reason that says it was the environment and not the
     property text.
  K  THE COUNTEREXAMPLE IS KEPT. A refutation writes the engine's own trace
     to log/<bench>/cex/, the `proof:' line and verdicts.json both point at
     it, and the file says what was asked, at which cycle it broke and what
     the attempt stood on. Only a refutation writes one; the per-timeframe
     cap states what it cut and never cuts the property's own signals; and a
     trace an earlier run left is removed rather than left pointing at a
     verdict that no longer exists.
  M  WHAT A NOTES FILE WRITES OUT, AND WHAT IT COUNTS (ruling D3, as
     amended 2026-08-03). One row per (property, instance) is a Cartesian
     product -- 66,152 not-carried entries over 1,304 files on coral -- and
     almost none of it is about this tool. An entry of its own is written
     for shape-level evidence, sigma refusing the shape of a binding; the
     rest is counted per module and per class, so the mechanism survives
     without the rows. Checked: a written-out entry is byte-identical to
     what it was, a zero-relation row is absent and counted, the classes are
     broken out rather than summed, every ledger states both numbers, and
     the headline a run prints is still the RAW count scripts/table.py reads
     off the log.
  L  THE RESERVED PREFIX IS NOT SWALLOWED IN SILENCE. An `assert' whose label
     claims `reset_contract...' is neither an obligation nor a premise. Two
     warnings name it -- the label, and the landings where it fed nothing --
     and NOT ONE COUNT MOVES: the same corpus with and without the mislabel
     produces the same entries, the same verdicts and the same ledger.

    test/tools/product_check.py                 # expects ./build/veval and
                                                # third_party/.../ebmc/ebmc
    VEVAL=/path/to/veval test/tools/product_check.py
    test/tools/product_check.py --record-pre2d  # ONLY against a pre-2d binary

Both binaries are prerequisites and neither is optional: section B is a
statement about a file a reader hands to a prover, so it is made with the
prover. A missing one stops the suite rather than shrinking it.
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
POST2D_CORPORA = [
    ("unary_print_unit.sv", "unary_print_unit"),
    ("select_print_unit.sv", "select_print_unit"),
    ("reset_contract_unit.sv", "reset_contract_unit"),
    ("reset_contract_unit.sv", "reset_contract_free_unit"),
    ("reset_contract_unit.sv", "reset_contract_high_unit"),
    ("reset_contract_unit.sv", "reset_contract_high_free_unit"),
    ("reset_contract_unit.sv", "reset_contract_mislabel_unit"),
    ("derived_premise_unit.sv", "derived_premise_unit"),
    ("whole_design_sole_unit.sv", "whole_design_sole_unit"),
]

ALL_CORPORA = CORPORA + POST2D_CORPORA


def run(design, top, outDir=None, logDir=None, extra=()):
    argv = [VEVAL, "transport", os.path.join(ROOT, "test/tools", design),
            "--top", top]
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


def products(design, top, extra=()):
    """{filename: text} for one corpus, in a directory of its own."""
    out = tempfile.mkdtemp(prefix="veval_2d_")
    try:
        run(design, top, outDir=out, extra=extra)
        return {name: open(os.path.join(out, name)).read()
                for name in sorted(os.listdir(out))}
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
                sibling = name[:-len("_notes.md")] + "_spec.sv"
                claimsNone = f"there is no `{sibling}'" in text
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
    "3'(host_a_o >> lane_sel_i * 3",
    # (3) the bit select `$rose' leaves on a function call.
    "1'($past(system_break_o, 1))",
    # (4) the signed literal, above the 256 where the printer goes to hex.
    "32'sh121",
    # (5) the non-zero-based bus, printed in the product's own numbering.
    "tag_o[4:2]",
]


def offsetSelect():
    """The non-zero-based select, decided by an engine rather than by eye.

    A select the printer moved names a different part of the same signal and
    is legal Verilog either way, so no parse and no substring can catch it.
    This one can be decided: the bus is tied to a constant at the boundary,
    the boundary property holds of it, and the transported property must
    still hold -- printed one place up it reads 0, 0, 0 instead of 1, 0, 1
    and an engine refutes it. Measured both ways on 2026-08-03: PROVED as
    printed, REFUTED with the offset added back.
    """
    out = tempfile.mkdtemp(prefix="veval_2d_offset_")
    log = tempfile.mkdtemp(prefix="veval_2d_offset_log_")
    try:
        run("select_print_unit.sv", "select_print_unit",
            outDir=out, logDir=log, extra=("--prove",))
        product = os.path.join(out, "tl_a_port_spec.sv")
        proofs = entryProofs(open(product).read())
        verdict = proofs.get("p_tag_field", "<absent>")
        check(verdict.startswith("proved"),
              "select_print_unit/tl_a_port_spec.sv: the select over a bus "
              f"declared [30:8] is still proved of the child -- {verdict[:60]}")
    finally:
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(log, ignore_errors=True)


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
                    [VEVAL, "automaton",
                     os.path.join(ROOT, "test/tools", design), path,
                     "--top", wrapper],
                    capture_output=True, text=True, timeout=900)
                declared = len(ENTRY.findall(open(path).read()))
                converted = len(re.findall(r"^%s\.\w+:" % re.escape(wrapper),
                                           done.stdout, re.M))
                check(done.returncode == 0 and converted == declared and
                      declared > 0,
                      f"{top}/{name}: elaborates with all {declared} of its "
                      f"properties (converted {converted}, exit "
                      f"{done.returncode})")
                # And the file on its own, through the prover binary a reader
                # is told to hand it to. A syntax error is written to stderr
                # and does not always set the exit code, so both are read.
                seen = subprocess.run(
                    [EBMC, path, "--show-modules"],
                    capture_output=True, text=True, timeout=120)
                quiet = seen.returncode == 0 and not seen.stderr.strip()
                check(quiet,
                      f"{top}/{name}: the vendored ebmc parses it"
                      + ("" if quiet else
                         f" -- {seen.stderr.strip().splitlines()[:1]}"))
                # And the two forms the grammar has no production for, named
                # rather than left to be a parse error at the first of them.
                body = open(path).read()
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
    """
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
            collapsed = listedThen - listedNow
            stray = collapsed - counted.get(stem, set())
            check(not stray,
                  f"{top}/{stem}: every entry that is no longer written out "
                  f"is a row the log says is COUNTED here, by label -- "
                  f"{len(collapsed)} left, unaccounted {sorted(stray)}")

            def collapsedBlock(block):
                head = re.match(r"\s*//\s*(?:NOT carried:|claim: partial --)"
                                r"\s*(\S+)", block)
                return head is not None and last(head.group(1)) in collapsed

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
# D + E. --prove: the three lines, both valves, the red line, the replay.

CORPUS = "prove_verdicts_unit.sv"
TOP = "prove_verdicts_unit"


def proofLines(text):
    return [line.strip()[len("// proof: "):]
            for line in text.splitlines()
            if line.strip().startswith("// proof: ")]


def proving():
    print("\n== D. the four proof lines, each genuinely produced")
    out = tempfile.mkdtemp(prefix="veval_2d_prove_")
    log = tempfile.mkdtemp(prefix="veval_2d_provelog_")
    try:
        # k-induction, the default under --prove: an unbounded engine, so a
        # `proved' line is allowed to exist.
        run(CORPUS, TOP, outDir=out, logDir=log, extra=["--prove"])
        spec = open(os.path.join(out, "acc_pe_spec.sv")).read()
        lines = proofLines(spec)
        check(len(lines) == 4,
              f"every Tier-1 entry carries a proof line (found {len(lines)} "
              "for 4 entries)")
        check(any(re.match(r"proved \(k-induction, k=\d+", line)
                  for line in lines),
              "p_clear_zeroes is PROVED, and the line names the unbounded "
              "engine and the k it ran at")
        check(not any(line.startswith("bounded-clean") for line in lines),
              "and an unbounded run produces no bounded-clean line")
        refuted = [line for line in lines if line.startswith("refuted -- ")]
        check(len(refuted) == 1 and "counterexample at cycle" in refuted[0],
              "p_stream_sets is REFUTED, and the line points at the "
              "counterexample")
        check(refuted and "verdicts.json" in refuted[0],
              "and at the record the counterexample was written to")
        check(sum(1 for line in lines
                  if line.startswith("unknown (not attempted: assumed here"))
              == 2,
              "the two environment constraints say why no engine was asked "
              "of them, under the `not attempted' reason")

        # R1 (Leiqi, the refinement round). The landing on the wrapper's own
        # child is the design entire; discharging it is the monolithic proof,
        # which is the baseline this tool is measured against. It is a stated
        # exclusion, not a timeout -- and the exclusion is about the INSTANCE:
        # the same two properties one level further down are attempted and
        # decided in the same run.
        wholeDesign = proofLines(open(os.path.join(out,
                                                   "acc_array_spec.sv")).read())
        check(sum(1 for line in wholeDesign
                  if line == "unknown (not attempted: whole-design instance; "
                             "monolithic proof is out of scope)") == 2,
              "the two obligations that landed on u_dut -- the whole design --"
              " are not attempted, and the line says which exclusion it is")
        check(not any(line.startswith("proved") or
                      line.startswith("refuted") or
                      line.startswith("bounded-clean")
                      for line in wholeDesign),
              "and no engine was run on the whole design at all")
        check(any(line.startswith("proved") for line in lines) and
              any(line.startswith("refuted") for line in lines),
              "while the same two properties, landed one level below it, are "
              "decided -- the exclusion is the instance, not the property")
        skipped = {one["instance"] for one in
                   json.load(open(os.path.join(log,
                                               "verdicts.json")))["verdicts"]
                   if "whole-design instance" in one["detail"]}
        check(skipped == {TOP + ".u_dut"},
              "verdicts.json carries the same exclusion, against the "
              f"whole-design instance and nothing else (found {skipped})")

        # THE RED LINE. A clean bounded run is not a proof, and the product
        # is exactly where it would be mistaken for one.
        bounded = tempfile.mkdtemp(prefix="veval_2d_bounded_")
        boundedLog = tempfile.mkdtemp(prefix="veval_2d_boundedlog_")
        try:
            run(CORPUS, TOP, outDir=bounded, logDir=boundedLog,
                extra=["--prove", "--engine", "bounded", "--bound", "8"])
            lines = proofLines(open(os.path.join(bounded,
                                                 "acc_pe_spec.sv")).read())
            check(not any(line.startswith("proved") for line in lines),
                  "a bounded engine writes no `proved' line anywhere")
            check(any(line == "bounded-clean (k=8; assuming 2 environment "
                              "constraint(s))" for line in lines),
                  "the clean bounded run is `bounded-clean (k=8)', the bound "
                  "and all -- its own status, not `unknown'")
            check(any(line.startswith("refuted -- ") for line in lines),
                  "and a bounded refutation is still a refutation")
            # The status travels: a table reading verdicts.json must be able
            # to keep bounded-clean apart from proved without re-parsing
            # prose.
            record = json.load(open(os.path.join(boundedLog,
                                                 "verdicts.json")))
            # At the leaf. The same two properties also land on u_dut, where
            # they are the whole design and are not attempted (R1).
            byProperty = {last(one["property"]): one
                          for one in record["verdicts"]
                          if one["instance"].endswith("u_pe")}
            check(byProperty.get("p_clear_zeroes", {}).get("status") ==
                  "bounded-clean",
                  "and verdicts.json carries `bounded-clean' as the status "
                  "itself, not as a note on an unknown")
        finally:
            shutil.rmtree(bounded, ignore_errors=True)
            shutil.rmtree(boundedLog, ignore_errors=True)

        # THE VALVES. Both are part of the definition: a run that cannot
        # finish must produce a line, not a hang.
        #
        # `--scout-bound 0' on the wall-clock run, because the valve and the
        # scout are two different measurements: with the scout in the chain
        # the timeout is no longer the last word on the line, which is the
        # NEXT check rather than this one.
        valve = tempfile.mkdtemp(prefix="veval_2d_valve_")
        try:
            run(CORPUS, TOP, outDir=valve,
                extra=["--prove", "--prove-timeout", "0.001",
                       "--scout-bound", "0"])
            lines = proofLines(open(os.path.join(valve,
                                                 "acc_pe_spec.sv")).read())
            check(sum(1 for line in lines
                      if line.startswith("unknown (timeout 0.001")) == 2,
                  "the wall clock fires and both attempts say `unknown "
                  "(timeout Ns)'")
            check(not any("scout" in line for line in lines),
                  "and `--scout-bound 0' means exactly that: no second "
                  "attempt is mentioned on any line")

            # The address-space cap, on blackbox_unit rather than on the
            # three-level corpus. FIX-6 is why: the cap may only be blamed
            # when the failure SAYS allocation, and under 5 MB the three-level
            # corpus's child now dies with something that does not -- so it
            # demonstrates the other half of FIX-6 (below) and this corpus
            # demonstrates the valve.
            # The words that make a death an ALLOCATION failure. Read by both
            # halves of FIX-6 below, so it is defined once, here.
            allocation = ("bad_alloc", "allocate memory", "out of memory",
                          "died on signal 9")
            run("blackbox_unit.sv", "blackbox_unit", outDir=valve,
                extra=["--prove", "--prove-memory", "0.005",
                       "--scout-bound", "0"])
            capped = [line
                      for name in sorted(os.listdir(valve))
                      if name.endswith("_spec.sv")
                      for line in proofLines(open(os.path.join(valve,
                                                               name)).read())
                      if line.startswith("unknown (memory cap 0.005")]
            check(len(capped) == 1,
                  "the address-space cap fires and the attempt says `unknown "
                  f"(memory cap NG)' (found {len(capped)})")
            # BELT AND BRACES on the FIX-6 rule below. That rule is `all(...)'
            # over the lines a corpus blamed on the cap, and `all' of an empty
            # list is true -- so a change that stopped blaming ANYTHING on the
            # cap would pass it in silence. This corpus is the one that is
            # known to produce a blamed line, so it is where the list is
            # asserted non-empty and the rule is checked against it.
            check(len(capped) >= 1 and
                  all(any(word in line for word in allocation)
                      for line in capped),
                  "and that blamed line does SAY allocation, so the FIX-6 "
                  f"rule below is checked against a non-empty list -- {capped}")
            run(CORPUS, TOP, outDir=valve,
                extra=["--prove", "--prove-memory", "0.005",
                       "--scout-bound", "0"])
            lines = proofLines(open(os.path.join(valve,
                                                 "acc_pe_spec.sv")).read())
            # FIX-6 ITSELF, rather than a count of which attempt died how.
            # A 5 MB address-space cap is far below what the process has
            # already mapped, so EVERY allocation in the child fails and
            # which one fails first is decided by heap layout -- the length
            # of argv is enough to move it, and adding one object file to
            # the binary moved it in PLAN-3a. Counting `both attempts died
            # this way' pinned that layout; what FIX-6 says is a rule about
            # each line, so each line is what is checked. Whether THIS corpus
            # blames anything on the cap depends on that heap layout, which is
            # why the non-emptiness is asserted on blackbox_unit above rather
            # than here.
            blamed = [line for line in lines
                      if line.startswith("unknown (memory cap")]
            other = [line for line in lines
                     if line.startswith("unknown (error: ")]
            check(all(any(word in line for word in allocation)
                      for line in blamed),
                  "a death under the cap is blamed on the cap only when it "
                  f"SAYS allocation (FIX-6) -- {blamed}")
            # The mirror of the same rule. NOT asserted non-empty, and the
            # reason is measured rather than assumed: under this cap every
            # attempt on this corpus now dies saying `std::bad_alloc' (checked
            # at 0.004, 0.005, 0.006, 0.008 and 0.01 GB -- the whole range
            # between "no failure" and "elaboration cannot start"), so a
            # non-allocation death here is not a known answer at all. It was
            # one line at HEAD and it moved when this file's binary grew,
            # which is precisely the heap-layout lottery the paragraph above
            # describes; pinning it would pin the layout. The half of FIX-6
            # that must never go vacuous is the other one -- do not blame the
            # cap without evidence -- and that is asserted non-empty on
            # blackbox_unit above.
            check(not any(any(word in line for word in allocation)
                          for line in other),
                  "and a death that does not say allocation is never written "
                  f"`unknown (memory cap ...)' (FIX-6) -- {other}")
        finally:
            shutil.rmtree(valve, ignore_errors=True)

        # R3 (Leiqi, the refinement round). THE BMC SCOUT. An unknown has
        # established nothing, so one bounded attempt follows it, and its
        # outcome replaces the unknown when it has one. Both replacements are
        # produced here from the same run: the induction attempt is given a
        # millisecond and loses, the scout is given its own thirty seconds and
        # answers both obligations.
        scout = tempfile.mkdtemp(prefix="veval_2d_scout_")
        scoutLog = tempfile.mkdtemp(prefix="veval_2d_scoutlog_")
        try:
            run(CORPUS, TOP, outDir=scout, logDir=scoutLog,
                extra=["--prove", "--prove-timeout", "0.001"])
            lines = proofLines(open(os.path.join(scout,
                                                 "acc_pe_spec.sv")).read())
            clean = [line for line in lines
                     if line.startswith("bounded-clean (k=20;")]
            check(len(clean) == 1 and "by the BMC scout" in clean[0],
                  "an unknown the scout runs clean to its bound becomes "
                  "`bounded-clean (k=20)', and the line says the scout is "
                  f"where it came from -- {clean}")
            refutedByScout = [line for line in lines
                              if line.startswith("refuted -- ")]
            check(len(refutedByScout) == 1 and
                  "by the BMC scout" in refutedByScout[0] and
                  "counterexample at cycle" in refutedByScout[0] and
                  "verdicts.json" in refutedByScout[0],
                  "an unknown the scout refutes becomes `refuted', with the "
                  "counterexample pointer and the scout's name on it")
            check(not any(line.startswith("unknown (timeout") for line in
                          lines),
                  "and neither obligation is left at the unknown the first "
                  "attempt returned")
            # The status travels into the record, as `bounded-clean' did.
            record = json.load(open(os.path.join(scoutLog, "verdicts.json")))
            byProperty = {last(one["property"]): one
                          for one in record["verdicts"]
                          if one["instance"].endswith("u_pe")}
            check(byProperty.get("p_clear_zeroes", {}).get("status") ==
                  "bounded-clean" and
                  byProperty.get("p_stream_sets", {}).get("status") ==
                  "refuted",
                  "verdicts.json carries the scout's two verdicts as the "
                  "statuses themselves")
            # FIX-7 applies to a scout verdict like any other: it is stored
            # against the property text it was decided from, and replays.
            check(all(one.get("content") for one in record["verdicts"]),
                  "and every scout verdict records the property text it was "
                  "decided against, as an induction verdict does")
            replay = tempfile.mkdtemp(prefix="veval_2d_scoutagain_")
            try:
                run(CORPUS, TOP, outDir=replay, logDir=scoutLog)
                check(open(os.path.join(replay, "acc_pe_spec.sv")).read() ==
                      open(os.path.join(scout, "acc_pe_spec.sv")).read(),
                      "and a regeneration with no --prove replays the scout's "
                      "verdicts byte for byte")
            finally:
                shutil.rmtree(replay, ignore_errors=True)

            # WHEN THE SCOUT LOSES TOO. The first attempt keeps the line --
            # it is the one the run asked for -- and the scout's fate is
            # appended, so `attempted twice and beaten twice' cannot be read
            # as `never attempted'.
            run("blackbox_unit.sv", "blackbox_unit", outDir=scout,
                extra=["--prove", "--prove-memory", "0.005"])
            beaten = [line
                      for name in sorted(os.listdir(scout))
                      if name.endswith("_spec.sv")
                      for line in proofLines(open(os.path.join(scout,
                                                               name)).read())
                      if line.startswith("unknown (memory cap 0.005")]
            check(len(beaten) == 1 and
                  beaten[0].endswith("; BMC scout also failed: memory cap)"),
                  "a scout that is beaten by the same valve leaves the first "
                  f"failure primary and appends its own -- {beaten}")
        finally:
            shutil.rmtree(scout, ignore_errors=True)
            shutil.rmtree(scoutLog, ignore_errors=True)

        print("\n== E. the verdicts survive a regeneration that proves "
              "nothing")
        record = json.load(open(os.path.join(log, "verdicts.json")))
        byProperty = {last(one["property"]): one for one in record["verdicts"]
                      if one["instance"].endswith("u_pe")}
        check(byProperty.get("p_clear_zeroes", {}).get("status") == "proved" and
              byProperty.get("p_stream_sets", {}).get("status") == "refuted",
              "verdicts.json records both verdicts under the property they "
              "belong to")
        # Eight, not four: four landings at the leaf and four on u_dut, which
        # is the whole design and is recorded as not attempted rather than
        # left out of the record altogether.
        check(len(record["verdicts"]) == 8,
              f"and one line per Tier-1 landing (found "
              f"{len(record['verdicts'])})")

        again = tempfile.mkdtemp(prefix="veval_2d_again_")
        try:
            # No --prove: the product must come back identical all the same.
            run(CORPUS, TOP, outDir=again, logDir=log)
            rebuilt = open(os.path.join(again, "acc_pe_spec.sv")).read()
            check(proofLines(rebuilt) == proofLines(spec),
                  "regenerating without --prove replays every verdict from "
                  "verdicts.json rather than resetting it to unknown")
            check(rebuilt == spec,
                  "and the rebuilt product is byte-identical to the proved "
                  "one -- one command, same file")
        finally:
            shutil.rmtree(again, ignore_errors=True)

        # Nobody has asked, and the product says exactly that.
        blank = tempfile.mkdtemp(prefix="veval_2d_blank_")
        try:
            run(CORPUS, TOP, outDir=blank)
            lines = proofLines(open(os.path.join(blank,
                                                 "acc_pe_spec.sv")).read())
            check(sum(1 for line in lines
                      if line == "unknown (not attempted: no engine has been "
                                 "asked; run with --prove)") == 2,
                  "and with no verdicts at all the obligations read `unknown "
                  "(not attempted: no engine has been asked)'")
        finally:
            shutil.rmtree(blank, ignore_errors=True)
    finally:
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(log, ignore_errors=True)


# ---------------------------------------------------------------------------
# F. A VERDICT IS AN ANSWER TO A QUESTION (Leiqi, the proving round), and the
# guard on --out.
#
# A stored verdict is replayed only onto the property text it was decided
# against. Edit the property at the boundary and the old answer is an answer
# to the old question: the entry goes back to `unknown', with the reason, and
# an engine's name is never attached to a sentence no engine read.
#
# And --out is swept, so it has to be a directory the tool owns: a hand-
# written .sv in it stops the run before anything is written or removed.

def retirement():
    print("\n== F. an edited property does not inherit the old verdict")
    work = tempfile.mkdtemp(prefix="veval_2d_retire_")
    try:
        source = os.path.join(work, "corpus.sv")
        shutil.copy(os.path.join(ROOT, "test/tools", CORPUS), source)
        out = os.path.join(work, "out")
        log = os.path.join(work, "log")

        def regenerate(outDir, extra=()):
            argv = [VEVAL, "transport", source, "--top", TOP,
                    "--out", outDir, "--log", log] + list(extra)
            done = subprocess.run(argv, capture_output=True, text=True,
                                  timeout=1800)
            if done.returncode != 0:
                print(done.stderr[-2000:], file=sys.stderr)
                raise SystemExit(f"veval exited {done.returncode}")
            return open(os.path.join(outDir, "acc_pe_spec.sv")).read()

        proved = regenerate(out, ["--prove"])
        record = json.load(open(os.path.join(log, "verdicts.json")))
        check(all(one.get("content") for one in record["verdicts"]),
              "every verdict records the property text it was decided "
              "against")

        # The body of p_clear_zeroes, and nothing else: same label, same
        # signals, a different sentence.
        text = open(source).read()
        edited = text.replace("clear_accumulator |=> !acc_out)",
                              "clear_accumulator |=> (acc_out == 0))")
        check(edited != text, "the corpus edit applied (the test is real)")
        open(source, "w").write(edited)

        after = proofLines(regenerate(os.path.join(work, "edited")))
        check(sum(1 for line in after
                  if line == "unknown (not attempted: property text changed "
                             "since last verdict)") == 1,
              "the edited property is not replayed: it reads `unknown (not "
              "attempted: property text changed since last verdict)'")
        check(sum(1 for line in after if line.startswith("refuted")) == 1,
              "and the properties that did not change replay untouched")

        open(source, "w").write(text)
        check(regenerate(os.path.join(work, "restored")) == proved,
              "restoring the property text brings its verdict back -- the "
              "record is retired, never deleted")

        # The guard on --out. A hand-written .sv means this is not the tool's
        # directory, and the run must stop before writing or sweeping.
        theirs = os.path.join(work, "handwritten")
        os.makedirs(theirs)
        open(os.path.join(theirs, "boundary_spec.sv"), "w").write(
            "module boundary_spec;\nendmodule\n")
        done = subprocess.run(
            [VEVAL, "transport", source, "--top", TOP, "--out", theirs],
            capture_output=True, text=True, timeout=1800)
        check(done.returncode != 0 and "refusing to write products" in
              done.stderr,
              "--out refuses a directory holding a file veval did not "
              "generate")
        check(os.listdir(theirs) == ["boundary_spec.sv"],
              "and nothing was written into it or removed from it")
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# G + H + I + J. PLAN-3a: the derived environment, and the narrow whole-design
# exception.
#
# The shape of every check here is a PAIR. A premise that turns a refutation
# into a proof is only evidence when the same property about the same module
# WITHOUT it is still refuted -- otherwise the check passes on a property that
# never needed the premise at all, and a premise that does nothing is
# indistinguishable from one that does the wrong thing.


def proved(lines, label):
    """The proof line of one entry, by its label, from a product file."""
    return lines.get(label, "")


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


def resetContract():
    print("\n== G. the reset contract decides what a free power-on state did "
          "not")
    for top, polarity in (("reset_contract_unit", "active-low"),
                          ("reset_contract_high_unit", "active-high")):
        leaf = "cfg_route_spec.sv" if polarity == "active-low" \
            else "cfg_route_high_spec.sv"
        withContract = products("reset_contract_unit.sv", top,
                                extra=["--prove"])
        free = products("reset_contract_unit.sv",
                        top.replace("_unit", "_free_unit"), extra=["--prove"])
        held = entryProofs(withContract[leaf])
        loose = entryProofs(free[leaf])

        check(held.get("p_published_cfg_defined", "").startswith("proved ("),
              f"{polarity}: with the contract the published configuration is "
              f"decided -- {held.get('p_published_cfg_defined')}")
        check(loose.get("p_published_cfg_defined", "").startswith(
                  "refuted -- counterexample at cycle 0"),
              f"{polarity}: without it the same property is refuted at cycle "
              f"0, which is the artefact -- "
              f"{loose.get('p_published_cfg_defined')}")

        # THE TOUCHSTONE. Reset is asserted at the initial instant and free
        # afterwards, so a property about what the design does while held in
        # reset is still answerable -- and the answer is still a
        # counterexample. A one-shot reset would have made it vacuously true
        # and lost the finding.
        check(held.get("p_reset_no_accept", "").startswith("refuted"),
              f"{polarity}: the held-in-reset question is still refuted with "
              f"the contract in force -- {held.get('p_reset_no_accept')}")

        # THE ACCOUNTING. Not an intent, so not a Tier-1 entry anywhere and
        # not in the count of what the boundary states.
        entries = {label
                   for name, text in withContract.items()
                   if name.endswith("_spec.sv")
                   for label in entryProofs(text)}
        check(not any(label.startswith("reset_contract") for label in entries),
              f"{polarity}: the reset-contract entry is written out as a "
              "property nowhere in the product")
        stated = {re.search(r"ledger: boundary states (\d+) propert", text)
                  .group(1)
                  for name, text in withContract.items()
                  if name.endswith("_spec.sv")}
        check(stated == {"3"},
              f"{polarity}: the ledger counts the three properties the "
              f"boundary states and not the environment fact (found {stated})")
        check("premise: reset asserted at the initial instant" in
              withContract[leaf],
              f"{polarity}: the product names the premise the attempt stood "
              "on, and where it came from")


def derivedPremises():
    print("\n== H. the parent's own logic is read as the child's environment")
    files = products("derived_premise_unit.sv", "derived_premise_unit",
                     extra=["--prove"])
    byInstance = {name: entryProofs(text) for name, text in files.items()}

    def line(instance, label):
        for name, entries in byInstance.items():
            if instance in name and label in entries:
                return entries[label]
        return ""

    # W2a: the tie-off.
    check(line("u_tied", "p_tied_follows").startswith("proved ("),
          "a tie-off the design itself states is fed to the child -- "
          + line("u_tied", "p_tied_follows"))
    check("1 derived premise(s)" in line("u_tied", "p_tied_follows"),
          "and the line counts it apart from the carried assumptions")
    check(line("u_untied", "p_untied_follows").startswith("refuted"),
          "while the same property at the instance whose `stall' is a free "
          "input is refuted -- " + line("u_untied", "p_untied_follows"))

    # W2b: the clamp, in both spellings.
    check(line("u_clamped", "p_clamped_capacity").startswith("proved ("),
          "a min-clamp in the parent's driving expression bounds the child's "
          "input -- " + line("u_clamped", "p_clamped_capacity"))
    check(line("u_netlist", "p_netlist_capacity").startswith("proved ("),
          "and the same clamp as the netlist spells it -- a ternary through "
          "an alias chain, widened by a zero concatenation -- is recognised "
          "too: " + line("u_netlist", "p_netlist_capacity"))
    check(line("u_free", "p_loose_capacity").startswith("refuted"),
          "while the same property at the instance with no clamp in front of "
          "it is refuted -- " + line("u_free", "p_loose_capacity"))


def soleLanding():
    print("\n== I. the whole design is attempted when it is the only landing")
    out = tempfile.mkdtemp(prefix="veval_3a_sole_")
    log = tempfile.mkdtemp(prefix="veval_3a_solelog_")
    try:
        run("whole_design_sole_unit.sv", "whole_design_sole_unit", outDir=out,
            logDir=log, extra=["--prove"])
        design = entryProofs(open(os.path.join(out,
                                               "sole_design_spec.sv")).read())
        leaf = entryProofs(open(os.path.join(out,
                                             "sole_leaf_spec.sv")).read())

        sole = design.get("p_idle_excludes_request", "")
        check("only landing, so it was attempted" in sole,
              "the property whose only Tier-1 landing is the whole design is "
              f"attempted, and the line says which exception it is -- {sole}")
        check(sole.startswith("proved (") or sole.startswith("refuted") or
              sole.startswith("bounded-clean") or
              sole.startswith("unknown (timeout") or
              sole.startswith("unknown (memory cap"),
              "and what is recorded is a measured outcome rather than a "
              f"stated exclusion -- {sole}")

        shared = design.get("p_leaf_clear_zeroes", "")
        check(shared == "unknown (not attempted: whole-design instance; "
                        "monolithic proof is out of scope)",
              "the property that lands on a module inside keeps the stated "
              f"exclusion on the whole design -- {shared}")
        check(leaf.get("p_leaf_clear_zeroes", "").startswith("proved ("),
              "and is decided where it belongs -- "
              + leaf.get("p_leaf_clear_zeroes", ""))

        record = json.load(open(os.path.join(log, "verdicts.json")))
        skipped = {one["property"].split(".")[-1] for one in record["verdicts"]
                   if "monolithic proof is out of scope" in one["detail"]}
        check(skipped == {"p_leaf_clear_zeroes"},
              "and verdicts.json carries the exclusion for that property "
              f"alone (found {skipped})")
    finally:
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(log, ignore_errors=True)


def environmentRetirement():
    print("\n== J. a verdict is retired when its environment changes")
    work = tempfile.mkdtemp(prefix="veval_3a_env_")
    try:
        source = os.path.join(work, "corpus.sv")
        shutil.copy(os.path.join(ROOT, "test/tools/reset_contract_unit.sv"),
                    source)
        log = os.path.join(work, "log")

        def regenerate(outDir, extra=()):
            argv = [VEVAL, "transport", source, "--top", "reset_contract_unit",
                    "--out", outDir, "--log", log] + list(extra)
            done = subprocess.run(argv, capture_output=True, text=True,
                                  timeout=1800)
            if done.returncode != 0:
                print(done.stderr[-2000:], file=sys.stderr)
                raise SystemExit(f"veval exited {done.returncode}")
            return open(os.path.join(outDir, "cfg_route_spec.sv")).read()

        decided = regenerate(os.path.join(work, "out"), ["--prove"])
        record = json.load(open(os.path.join(log, "verdicts.json")))
        check(all(one.get("environment") for one in record["verdicts"]),
              "every verdict records the environment it was decided in")
        check(entryProofs(decided).get(
                  "p_published_cfg_defined", "").startswith("proved ("),
              "the property is decided under the contract")

        # Take the contract away and nothing else. The property text is
        # untouched, so the reason must name the environment.
        text = open(source).read()
        edited = text.replace(
            "    reset_contract_power_on: assume property "
            "(@(posedge clk) !rstn);\n",
            "", 1)
        check(edited != text, "the corpus edit applied (the test is real)")
        open(source, "w").write(edited)

        after = entryProofs(regenerate(os.path.join(work, "without")))
        check(after.get("p_published_cfg_defined") ==
              "unknown (not attempted: the environment it was proved in "
              "changed since last verdict)",
              "the verdict decided under the contract is not replayed once "
              "the contract is gone, and the reason names the environment -- "
              + str(after.get("p_published_cfg_defined")))

        open(source, "w").write(text)
        check(regenerate(os.path.join(work, "restored")) == decided,
              "putting the contract back brings the verdict back -- the "
              "record is retired, never deleted")
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------------------------------------------------------------------
# K. THE COUNTEREXAMPLE IS KEPT.
#
# `counterexample at cycle N' is the same sentence for a real defect and for
# an artefact of a free power-on state, and coral's sixteen refutations had to
# be re-derived by hand because the tool kept nothing else (report.md, section
# 11 addendum; section 12 leftover 1). The trace is what closes that: the
# engine's own witness, written where the verdict points.
#
# The known answer is reset_contract_unit's touchstone -- `p_reset_no_accept'
# is refuted at cycle 1, every run, because `ready_o' has no reset term at all
# -- so the file's cycle, its premises and its signal values are all pinned.

TRACE_NAME = ("reset_contract_unit.p_reset_no_accept"
              "__reset_contract_unit.u_dut.u_leaf.txt")


def timeframes(text):
    """[(index, [signal lines])] for one trace file."""
    blocks, current = [], None
    for line in text.splitlines():
        hit = re.match(r"timeframe (\d+)", line)
        if hit:
            current = (int(hit.group(1)), [])
            blocks.append(current)
            continue
        if current is not None and line.startswith("  "):
            current[1].append(line.strip())
    return blocks


def counterexampleTrace():
    print("\n== K. a refutation leaves the engine's own trace behind")
    out = tempfile.mkdtemp(prefix="veval_cex_")
    log = tempfile.mkdtemp(prefix="veval_cexlog_")
    try:
        run("reset_contract_unit.sv", "reset_contract_unit", outDir=out,
            logDir=log, extra=["--prove"])
        entries = entryProofs(open(os.path.join(out,
                                                "cfg_route_spec.sv")).read())
        refuted = entries.get("p_reset_no_accept", "")
        pointer = re.search(r"; trace: (\S+)$", refuted)
        check(pointer is not None,
              f"the refuted entry's proof line points at a trace -- {refuted}")
        check("; recorded in " in refuted and
              refuted.index("; recorded in ") < refuted.index("; trace: "),
              "and the two pointers are in the order a reader follows them, "
              "the record then the counterexample")

        path = pointer.group(1) if pointer else ""
        check(path == os.path.join(log, "cex", TRACE_NAME),
              "the file is named from the property and the instance, "
              f"deterministically -- {path}")
        check(os.path.exists(path), f"and it is there -- {path}")

        text = open(path).read() if os.path.exists(path) else ""
        header = dict(re.findall(r"^(property|instance|module|engine|fails at|"
                                 r"timeframes|premises|assumptions):\s+(.*)$",
                                 text, re.M))
        check(header.get("property") == "reset_contract_unit.p_reset_no_accept"
              and header.get("instance") ==
              "reset_contract_unit.u_dut.u_leaf" and
              header.get("module") == "cfg_route",
              "the header names the property, the instance and the module it "
              f"was decided about -- {header}")
        check(header.get("engine", "").startswith("k-induction"),
              f"and which engine found it -- {header.get('engine')}")

        # THE CYCLE COUNT, against the proof line rather than against a
        # number written here: one refutation, one cycle, said twice and
        # never allowed to drift.
        online = re.search(r"counterexample at cycle (\d+)", refuted)
        check(online is not None and
              header.get("fails at") == f"cycle {online.group(1)}",
              "the cycle in the trace is the cycle on the proof line -- "
              f"{header.get('fails at')} vs {refuted[:60]}")
        check(header.get("fails at") == "cycle 1",
              "and it is the known answer: the leaf accepts a request one "
              f"cycle into reset -- {header.get('fails at')}")

        # WHAT THE ATTEMPT STOOD ON, in the file itself. A trace whose
        # premises have to be looked up elsewhere is a trace nobody can
        # triage, which is the whole complaint the ledger recorded.
        check(header.get("premises", "").startswith("1 fed") and
              "initial: reset asserted at the initial instant, from "
              "`reset_contract_unit.reset_contract_power_on'" in text,
              "the header names the premise set that was fed, and where it "
              f"came from -- {header.get('premises')}")
        check(header.get("assumptions", "").startswith("1 carried") and
              "reset_contract_unit.a_cfg_legal" in text,
              "and the assumptions carried to the instance -- "
              f"{header.get('assumptions')}")

        blocks = timeframes(text)
        check([index for index, _ in blocks] == [0, 1] and
              header.get("timeframes", "").startswith("2 written of"),
              "one block per timeframe up to the failure, and no block after "
              f"it -- {[index for index, _ in blocks]}")
        failing = dict(blocks).get(1, [])
        check("reset_contract_unit.u_dut.u_leaf.rstn = 0" in failing and
              "reset_contract_unit.u_dut.u_leaf.ready_o = 1" in failing,
              "and the failing timeframe carries the values that are the "
              f"finding: held in reset, and accepting -- {failing[:4]}")
        check(all(line.startswith("reset_contract_unit.u_dut.u_leaf.")
                  for line in failing),
              "signals are named as the design names them, not as the "
              f"isolated harness does -- {failing[:2]}")

        # ONLY A REFUTATION WRITES ONE.
        record = json.load(open(os.path.join(log, "verdicts.json")))
        traced = {one["property"]: one["trace"] for one in record["verdicts"]
                  if one.get("trace")}
        check(list(traced) == ["reset_contract_unit.p_reset_no_accept"] and
              traced["reset_contract_unit.p_reset_no_accept"] == path,
              "verdicts.json carries the pointer, against the refuted "
              f"landing and no other -- {traced}")
        check(sorted(os.listdir(os.path.join(log, "cex"))) == [TRACE_NAME],
              "and the directory holds that one file: a proved or unknown "
              "attempt has no counterexample and writes nothing -- "
              f"{sorted(os.listdir(os.path.join(log, 'cex')))}")
        check(not any("trace:" in line for label, line in entries.items()
                      if label != "p_reset_no_accept"),
              "no other proof line points at a trace")

        # THE SIZE CAP. What it cut is stated, and what it never cuts is the
        # part a reader came for: the signals the property and its premises
        # name are written first.
        small = tempfile.mkdtemp(prefix="veval_cexcap_")
        smallLog = tempfile.mkdtemp(prefix="veval_cexcaplog_")
        try:
            run("reset_contract_unit.sv", "reset_contract_unit", outDir=small,
                logDir=smallLog, extra=["--prove", "--trace-signals", "2"])
            capped = open(os.path.join(smallLog, "cex", TRACE_NAME)).read()
            cut = [line for _, lines in timeframes(capped) for line in lines
                   if line.startswith("... truncated:")]
            check(len(cut) == 2 and all("(cap 2)" in line for line in cut),
                  "the per-timeframe cap says how many signals it cut, in "
                  f"every timeframe -- {cut}")
            first = dict(timeframes(capped)).get(1, [])
            check(first[:2] == ["reset_contract_unit.u_dut.u_leaf.rstn = 0",
                                "reset_contract_unit.u_dut.u_leaf.req_i = 1"],
                  "and what survives the cut is what the property names -- "
                  f"{first[:2]}")
        finally:
            shutil.rmtree(small, ignore_errors=True)
            shutil.rmtree(smallLog, ignore_errors=True)

        # A TRACE NEVER OUTLIVES ITS REFUTATION. The file an earlier run left
        # for a landing is removed before that landing is decided OR SKIPPED,
        # so `cex/' can never hold evidence for a verdict that is no longer
        # refuted -- which would be worse than holding nothing.
        #
        # THE SKIPPED PATHS ARE THE ONES WORTH PINNING. A landing that is
        # attempted again overwrites its own file whatever the removal does;
        # a landing that stops being attempted -- a property flipped to an
        # assumption, a second landing appearing so the whole-design skip
        # takes over -- is where a file could be orphaned, and each of those
        # exits the loop by its own `continue'. One planted file per exit.
        stale = {
            "decided": "reset_contract_unit.p_published_cfg_defined"
                       "__reset_contract_unit.u_dut.u_leaf.txt",
            "assumed here": "reset_contract_unit.a_cfg_legal"
                            "__reset_contract_unit.u_dut.u_leaf.txt",
            "whole-design skip": "reset_contract_unit.p_reset_no_accept"
                                 "__reset_contract_unit.u_dut.txt",
        }
        for name in stale.values():
            open(os.path.join(log, "cex", name), "w").write(
                "a trace from a run whose verdict has changed\n")
        run("reset_contract_unit.sv", "reset_contract_unit", outDir=out,
            logDir=log, extra=["--prove"])
        left = [why for why, name in stale.items()
                if os.path.exists(os.path.join(log, "cex", name))]
        check(not left,
              "a stale trace is removed on every path a landing can take, "
              f"the skipped ones included -- {left or 'none left'}")
        check(os.path.exists(path),
              "while the refuted landing's trace is rewritten in place")
    finally:
        shutil.rmtree(out, ignore_errors=True)
        shutil.rmtree(log, ignore_errors=True)


# ---------------------------------------------------------------------------
# L. THE RESERVED PREFIX IS NOT SWALLOWED IN SILENCE.
#
# `reset_contract...' is read as a reset-contract environment fact, and an
# `assert' that claims it is therefore neither an obligation (reset contracts
# are never proved) nor a premise (its signals are ones the instance drives).
# It used to vanish with no diagnostic anywhere -- measured on this corpus,
# report.md section 12, leftover 4.
#
# The fix is a WARNING AND NOTHING ELSE, so this section is a pair: the two
# warnings fire, and the same corpus with and without the mislabelled entry
# produces the same everything.

def reservedPrefix():
    print("\n== L. a mislabelled entry is announced, and changes nothing")
    plain = tempfile.mkdtemp(prefix="veval_prefix_plain_")
    plainLog = tempfile.mkdtemp(prefix="veval_prefixlog_plain_")
    mislabel = tempfile.mkdtemp(prefix="veval_prefix_mis_")
    mislabelLog = tempfile.mkdtemp(prefix="veval_prefixlog_mis_")
    try:
        _, quiet = run("reset_contract_unit.sv", "reset_contract_unit",
                       outDir=plain, logDir=plainLog, extra=["--prove"])
        _, loud = run("reset_contract_unit.sv", "reset_contract_mislabel_unit",
                      outDir=mislabel, logDir=mislabelLog, extra=["--prove"])

        label = ("reserved label -- "
                 "reset_contract_mislabel_unit.reset_contractual_silence:")
        check(label in loud and "must be written `assume property'" in loud,
              "the entry that claims the reserved prefix and is an `assert' "
              "is named on stderr, with what to do about it")
        check("fed no initial premise at 2 landing(s)" in loud and
              "reset_contract_mislabel_unit.reset_contractual_silence" in
              loud.split("fed no initial premise")[0].splitlines()[-1],
              "and the landings where it fed nothing are named too, "
              "aggregated rather than one line per instance")
        check("reserved label" not in quiet and
              "fed no initial premise" not in quiet,
              "while the same boundary without the mislabel warns about "
              "nothing")

        # NOT ONE COUNT MOVES. The tool's own summary lines, and then the
        # verdicts themselves.
        def counts(stderr):
            return [line.split(" -- ")[1] for line in stderr.splitlines()
                    if line.startswith("wrote ") and " -- " in line] + \
                   [line.split(" to ")[0] for line in stderr.splitlines()
                    if line.startswith("wrote ") and "verdict(s)" in line]
        check(counts(quiet) == counts(loud) and counts(quiet),
              f"the product's counts are unchanged -- {counts(loud)}")

        def decided(outDir):
            entries = entryProofs(open(os.path.join(outDir,
                                                    "cfg_route_spec.sv")).read())
            # The paths in a refuted line name the run's own directories, so
            # the comparison stops where the counts stop.
            return {label: line.split("; recorded in")[0]
                    for label, line in entries.items()}
        check(decided(plain) == decided(mislabel) and decided(plain),
              "and so is every entry, every verdict and every premise count "
              f"-- {decided(mislabel)}")
        check(not any(label.startswith("reset_contract")
                      for label in decided(mislabel)),
              "the mislabelled entry is still not written out as a property "
              "anywhere -- the warning is a warning, not a behaviour change")
        stated = {re.search(r"ledger: boundary states (\d+) propert",
                            open(os.path.join(where, name)).read()).group(1)
                  for where in (plain, mislabel)
                  for name in sorted(os.listdir(where))
                  if name.endswith("_spec.sv")}
        check(stated == {"3"},
              f"and the ledger counts three properties in both (found {stated})")
    finally:
        for path in (plain, plainLog, mislabel, mislabelLog):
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
          "the WIDTH-TYPE/read-outside entry is written out, byte for byte as "
          "it was before the filter")
    aggregate = products("reason_unit.sv", "reason_unit")["leaf__reason_unit"
                                                          "_u_agg_notes.md"]
    check("refused: MULTI-SIGNAL-AGGREGATE" in aggregate,
          "and so is the refused concatenation, the other shape-level class")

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
            files = {name: open(os.path.join(out, name)).read()
                     for name in sorted(os.listdir(out))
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
    proving()
    retirement()
    resetContract()
    derivedPremises()
    soleLanding()
    environmentRetirement()
    counterexampleTrace()
    reservedPrefix()
    filtering()
    print(f"\n{passes} of {passes + len(failures)} checks as expected")
    for what in failures:
        print(f"  FAILED: {what}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
