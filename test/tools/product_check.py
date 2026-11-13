#!/usr/bin/env python3
"""Known answers for PLAN-2d -- the product's vocabulary, its split, --prove.

The fourth known-answer corpus in this repository, after the SVA fragment,
the entailment criterion and the attribution codes. Driven through the CLI,
because the product IS the CLI's output and because two of the four things
PLAN-2d promises are only visible from outside: that the .sv file a prover is
handed actually parses, and that regenerating the product does not lose a
verdict an engine established.

One section per question, lettered in the order they were added.

  A  VOCABULARY (D1). The retired words -- claim:, equivalent, notice,
     design-stated -- appear nowhere in any product file, over every corpus
     that produces one. A grep, and it is the acceptance criterion verbatim.
  B  THE TIER-1 FILE PARSES (D1/D2; the bar amended by ruling 6). Each
     <module>_spec.sv is fed back to the tool's own frontend together with the
     design, and must elaborate with exactly the properties it declares; and
     the file is parsed by the vendored ebmc, which is what handing it to a
     prover means -- ALONE when it names nothing outside itself, and with the
     prerequisites its own header declares, in the order it declares them,
     when it does. Which half a product gets is decided by the product: the
     block must be there exactly when the file names another compilation
     unit. None of this is a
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
  L  THE RESERVED PREFIX ON AN `assert' STOPS THE RUN (ruling 8, 2026-08-04).
     An `assert' whose label claims `reset_contract...' is neither an
     obligation nor -- in the direction that matters -- something the tool may
     grant the engine as a premise. Both directions are refused by name, with
     a non-zero exit and nothing written; an ordinary boundary is untouched;
     and the OTHER thing the prefix can go wrong at, a correctly written
     reset-contract `assume' that feeds no premise, is still a warning that
     lets the run finish.
  N  A PRODUCT THAT NAMES ANOTHER COMPILATION UNIT SAYS SO (ruling 6,
     2026-08-04). Package-qualified and `$unit::' names are printed as the
     boundary wrote them, so the file is not self-contained -- and its header
     names, in order, the files a prover must read first. Measured five ways:
     the declared order parses, the file alone does not, the file before its
     prerequisites does not, withholding the `$unit' one fails to typecheck by
     name, and the whole set elaborates with the qualified names intact. Plus
     the derivation itself: the paths come from the run's own inputs, so
     moving an input moves the path.
  P  WHO OWES THE ASSUMPTIONS (the discharge round). An assumption granted at
     one instance is sound only because the same property is discharged as an
     obligation where its signals are driven, and until now no file said
     where, or whether it was. Checked: the four classifications (proved,
     refuted, undecided, host-promise) each genuinely produced, refuted
     taking precedence over undecided, the four sentences the product prints
     verbatim and inside the column limit, the three premise tiers in
     discharge.json and in verdicts.json, both directions of the
     authored-assume guard with the manifest entry it writes, and the two
     paths that must agree -- a proving run and a regeneration that proves
     nothing, twice, byte for byte.
  O  THE PRODUCT'S TWO DIRECTORIES (ruling, Leiqi, 2026-08-05). The root
     holds the Tier-1 files and nothing else; every notes file is one level
     down, under `Tier2/'. Checked as a layout -- what is in each directory,
     and that the pointer each file prints at the other resolves from where
     it is read -- plus the sweep that now owns both: a product directory an
     older veval wrote MIGRATES ITSELF, its root-level notes counted as the
     leftovers they are, and a run over its own output writes the same bytes
     and removes nothing.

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


def proof_memory_flags(args):
    if sys.platform == "darwin" and "--prove" in args and "--prove-memory" not in args:
        return ["--prove-memory", "0"]
    return []


def run(design, top, outDir=None, logDir=None, extra=()):
    argv = [VEVAL, "transport", "--tier2-notes", "--placement", "split"] + sources(design) + ["--top", top]
    if outDir:
        argv += ["--out", outDir]
    if logDir:
        argv += ["--log", logDir]
    argv += [*proof_memory_flags(extra), *extra]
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
    the window (src/automaton/BuechiMonitor.cpp).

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
# D + E. --prove: the three lines, both valves, the red line, the replay.

CORPUS = "prove_verdicts_unit.sv"
TOP = "prove_verdicts_unit"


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
        # THE TWO ENVIRONMENT CONSTRAINTS, and what became of them (PART 2).
        # Neither is ever attempted here -- one is the author's `assume', the
        # other an `assert' that is a constraint at this leaf by direction --
        # and both name signals that arrive from OUTSIDE the chip, so no
        # instance in this design drives either and no asserted copy of
        # either exists anywhere. That is a host promise, and the line now
        # says so instead of pointing at a discharge that never happens.
        check(sum(1 for line in lines
                  if line == "assumed here; trusted (host promise, no "
                             "internal owner)") == 2,
              "the two environment constraints are host promises: nothing "
              "inside the design owes either, and the line says so")
        check(not any(line.startswith("unknown (not attempted: assumed here")
                      for line in lines),
              "and the old sentence, which named no site, is gone")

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

            if sys.platform == "darwin":
                refused = subprocess.run([VEVAL, "transport", *sources(CORPUS), "--top", TOP,
                                          "--prove", "--prove-memory", "0.005"],
                                         capture_output=True, text=True, timeout=30)
                check(refused.returncode == 1 and "memory-limited proofs" in refused.stderr,
                      "macOS refuses an unsupported nonzero memory limit")
            else:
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

            if sys.platform != "darwin":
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
# written .sv in it stops the run before anything is written or removed. That
# now covers `Tier2/' as well, which is swept too -- plus any OTHER
# subdirectory, since the writer makes exactly one.

def retirement():
    print("\n== F. an edited property does not inherit the old verdict")
    work = tempfile.mkdtemp(prefix="veval_2d_retire_")
    try:
        source = os.path.join(work, "corpus.sv")
        shutil.copy(os.path.join(ROOT, "test/tools", CORPUS), source)
        out = os.path.join(work, "out")
        log = os.path.join(work, "log")

        def regenerate(outDir, extra=()):
            argv = [VEVAL, "transport", "--tier2-notes", "--placement", "split", source, "--top", TOP,
                    "--out", outDir, "--log", log, *proof_memory_flags(extra), *extra]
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
            [VEVAL, "transport", "--tier2-notes", "--placement", "split", source, "--top", TOP, "--out", theirs],
            capture_output=True, text=True, timeout=1800)
        check(done.returncode != 0 and "refusing to write products" in
              done.stderr,
              "--out refuses a directory holding a file veval did not "
              "generate")
        check(os.listdir(theirs) == ["boundary_spec.sv"],
              "and nothing was written into it or removed from it")

        # AND THE SAME GUARD ON `Tier2/'. The subdirectory is written into and
        # swept like the root, so it is owned like the root: any file in it
        # that veval did not generate stops the run. It is checked whatever
        # the file is called, because the writer makes that directory and
        # nothing else has business putting a file in it.
        def refuses(work, what):
            done = subprocess.run(
                [VEVAL, "transport", "--tier2-notes", "--placement", "split", source, "--top", TOP, "--out", work],
                capture_output=True, text=True, timeout=1800)
            said = done.stderr.strip().splitlines()
            check(done.returncode != 0 and "refusing to write products" in
                  done.stderr,
                  f"--out refuses {what} -- exit {done.returncode}, "
                  f"{said[-1][:80] if said else 'no message'}")

        intruder = os.path.join(work, "intruder")
        os.makedirs(os.path.join(intruder, TIER2))
        open(os.path.join(intruder, TIER2, "notes.md"), "w").write(
            "# somebody's notes\n")
        refuses(intruder, f"a file veval did not generate inside `{TIER2}/'")
        check(os.path.exists(os.path.join(intruder, TIER2, "notes.md")),
              f"and the file in `{TIER2}/' is still there")

        stranger = os.path.join(work, "stranger")
        os.makedirs(os.path.join(stranger, "Tier3"))
        refuses(stranger, "a subdirectory it does not write")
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

    # W2b again, with the netlist's PROVENANCE for the compared signal and not
    # only its spelling of the clamp: the signal arrives through a sibling
    # instance's output port and is a bit-select inside it, which is what
    # coral has and what the corpus above does not. The recogniser used to
    # read the clamp's two sides at two different depths of that chain and
    # refuse a clamp it had in front of it -- so on the real netlist this fed
    # nothing at all while the corpus above passed.
    netlist = {name: entryProofs(text)
               for name, text in products("derived_premise_netlist_unit.sv",
                                          "derived_premise_netlist_unit",
                                          extra=["--prove"]).items()}

    def netlistLine(instance, label):
        for name, entries in netlist.items():
            if instance in name and label in entries:
                return entries[label]
        return ""

    check(netlistLine("u_netlist", "p_netlist_capacity").startswith("proved ("),
          "the clamp is recognised when the signal it compares comes through "
          "a sibling instance's output port, as coral's does -- "
          + netlistLine("u_netlist", "p_netlist_capacity"))
    check("1 derived premise(s)" in netlistLine("u_netlist",
                                                "p_netlist_capacity"),
          "and it is the clamp fact that was fed, counted apart from the "
          "carried assumptions")
    check(netlistLine("u_free", "p_loose_capacity").startswith("refuted"),
          "while the control with a free input in front of it is refuted -- "
          + netlistLine("u_free", "p_loose_capacity"))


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
            argv = [VEVAL, "transport", "--tier2-notes", "--placement", "split", source, "--top", "reset_contract_unit",
                    "--out", outDir, "--log", log, *proof_memory_flags(extra), *extra]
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
                 "--top", top, "--out", out, "--log", log, "--prove", *proof_memory_flags(["--prove"])],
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
                       outDir=plain, logDir=plainLog, extra=["--prove"])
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
                      outDir=driven, logDir=drivenLog, extra=["--prove"])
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


def dischargeReport():
    print("\n== P. the discharge report, the premise tiers and the guard")
    out = tempfile.mkdtemp(prefix="veval_discharge_out_")
    log = tempfile.mkdtemp(prefix="veval_discharge_log_")
    plainOut = tempfile.mkdtemp(prefix="veval_discharge_plain_")
    plainLog = tempfile.mkdtemp(prefix="veval_dischargeplain_log_")
    try:
        _, said = run(DISCHARGE, DISCHARGE_TOP, outDir=out, logDir=log,
                      extra=["--prove"])
        report = json.load(open(os.path.join(log, "discharge.json")))
        byKey = {(r["property"], r["instance"]): r
                 for r in report["discharge"]}

        # --- the shape ---------------------------------------------------
        check(len(report["discharge"]) == 10,
              "one record per assumed landing -- ten of them "
              f"(found {len(report['discharge'])})")
        check(all(set(r) == {"property", "instance", "classification",
                             "discharge", "internally_driven",
                             "granted_over_driven"}
                  for r in report["discharge"]),
              "every record names the property, the consumer, its "
              "classification, its discharge sites and whether it was granted "
              "at a driver of what it names")
        check(all(r["classification"] in
                  ("proved", "refuted", "undecided", "host-promise")
                  for r in report["discharge"]),
              "and no fifth classification exists")
        check(all(set(s) == {"instance", "status", "detail"}
                  for r in report["discharge"] for s in r["discharge"]),
              "every site names the driver instance and what an engine said "
              "about it")

        # --- the four known answers --------------------------------------
        summary = report["summary"]
        check((summary["proved"], summary["refuted"], summary["undecided"],
               summary["host_promise"]) == (1, 1, 1, 7),
              "the four classifications, hand-computed in the corpus: 1 "
              f"proved, 1 refuted, 1 undecided, 7 host promises -- {summary}")

        proved = byKey[(f"{DISCHARGE_TOP}.p_gnt_needs_req", f"{DUT}.u_rcv")]
        check(proved["classification"] == "proved" and
              any(s["instance"] == f"{DUT}.u_drv" and s["status"] == "proved"
                  for s in proved["discharge"]),
              "the assumption u_rcv stands on is DISCHARGED-PROVED, at the "
              "instance that drives the signal")

        refuted = byKey[(f"{DISCHARGE_TOP}.p_gnt_holds", f"{DUT}.u_rcv")]
        check(refuted["classification"] == "refuted" and
              any(s["instance"] == f"{DUT}.u_drv" and s["status"] == "refuted"
                  for s in refuted["discharge"]),
              "the one whose driver broke it is DISCHARGED-REFUTED")
        # PRECEDENCE, and it is the reason the word is `refuted' and not
        # `undecided': the same property also lands on the whole design,
        # which is never attempted.
        check(sorted(s["status"] for s in refuted["discharge"]) ==
              ["refuted", "unknown"],
              "and it keeps that word although a second site was never "
              "decided -- refuted wins over undecided")

        undecided = byKey[(f"{DISCHARGE_TOP}.p_tick_needs_req",
                           f"{DUT}.u_snk")]
        check(undecided["classification"] == "undecided" and
              [s["instance"] for s in undecided["discharge"]] == [DUT],
              "the one whose only asserted copy is the whole design is "
              "UNDECIDED, and the record says where that copy is")

        promises = {(p, i) for (p, i), r in byKey.items()
                    if r["classification"] == "host-promise"}
        check(all(r["discharge"] == [] for r in report["discharge"]
                  if r["classification"] == "host-promise"),
              "a HOST PROMISE has no discharge site at all -- that is what "
              "makes it one")
        check({p for p, _ in promises} ==
              {f"{DISCHARGE_TOP}.a_no_reset",
               f"{DISCHARGE_TOP}.a_gnt_quiet"},
              f"and the two host promises are the two authored assumes -- "
              f"{sorted({p for p, _ in promises})}")

        # THE ONE THING A HOST PROMISE MUST NOT HIDE. `no internal owner' is
        # false for an authored assume over a net the design drives, so the
        # record carries the instances that drive it and never asserted it,
        # and the product prints a different sentence for it (see below).
        check(byKey[(f"{DISCHARGE_TOP}.a_gnt_quiet", f"{DUT}.u_rcv")]
              ["internally_driven"] == [DUT, f"{DUT}.u_drv"],
              "and the host promise over a driven net names the instances "
              "that drive it and were never asked to assert it")
        check(byKey[(f"{DISCHARGE_TOP}.a_no_reset", f"{DUT}.u_rcv")]
              ["internally_driven"] == [],
              "while the one over a chip input names none, which is what "
              "`no internal owner' means")

        # --- the product's four sentences, verbatim -----------------------
        lines = {name: proofLines(open(os.path.join(out, name)).read())
                 for name in sorted(os.listdir(out))
                 if name.endswith("_spec.sv")}
        rcv = lines["rcv_spec.sv"]
        check("assumed here; discharged at "
              f"{DUT}.u_drv: proved (+1 more site)" in rcv,
              "the product says WHERE a discharged-proved assumption was "
              "discharged, and how many other sites there are")
        check("assumed here; discharged at "
              f"{DUT}.u_drv: REFUTED (+1 more site)" in rcv,
              "a REFUTED discharge is shouted, on the file of the module "
              "that was allowed to stand on it")
        check(f"assumed here; undecided at {DUT}" in
              lines["snk_spec.sv"],
              "an undecided one says so, and names the site nobody decided")
        check("assumed here; trusted (host promise, no internal owner)" in
              rcv,
              "and a host promise is written as the trust it is")
        check(not any(line.startswith("unknown (not attempted: assumed here")
                      for file in lines.values() for line in file),
              "the sentence that named no site appears nowhere")

        # TWO TRUSTED SENTENCES, ONE CLASSIFICATION (ruling, Leiqi,
        # 2026-08-06). The tool trusts the specification as written and
        # neither of these is a defect -- but `no internal owner' is a claim
        # about the DESIGN, and it is false for an authored assume over a net
        # the design drives. That one is trusted because its author wrote
        # `assume', which is a different reason, and the file says so.
        check("assumed here; trusted (author's assumption)" in rcv,
              "an authored assume over a driven net is trusted as the "
              "AUTHOR'S assumption, not as a host promise")
        # AND A THIRD SENTENCE WHERE IT IS GRANTED AT THE DRIVER ITSELF (fix
        # B, 2026-08-10). `author's assumption' is the right words at u_rcv,
        # which RECEIVES `gnt_o' and cannot violate the sentence; at u_dut and
        # u_drv, which drive it, the same words understate what happened -- the
        # engine was handed a sentence the module would otherwise have owed --
        # and the tier there is `conditional-granted' because of it.
        drivenSentence = [name for name, file in lines.items()
                          if "assumed here; trusted (author's assumption)"
                          in file]
        check(sorted(drivenSentence) == ["rcv_spec.sv"],
              "and only at the CONSUMER, where the signal arrives through an "
              f"input -- {drivenSentence}")
        grantedSentence = [name for name, file in lines.items()
                           if "assumed here; trusted (author's assumption "
                              "over a net this instance drives)" in file]
        check(sorted(grantedSentence) == ["chain_spec.sv", "drv_spec.sv"],
              "while the two files whose module DRIVES it say that instead, "
              f"which is the sentence their tier is computed from -- "
              f"{grantedSentence}")
        # AND THE CLAIM IT REPLACED IS NEVER MADE OVER A DRIVEN NET. Every
        # entry still printing `no internal owner' is one whose record shows
        # none, which is the whole content of the ruling.
        owners = {r["property"]: r["internally_driven"]
                  for r in report["discharge"]}
        stillPromised = {label
                         for name in lines
                         for label, body in proofEntries(
                             open(os.path.join(out, name)).read()).items()
                         if body == ("assumed here; trusted (host promise, "
                                     "no internal owner)")}
        check(stillPromised == {"a_no_reset"} and
              all(owners[f"{DISCHARGE_TOP}.{label}"] == []
                  for label in stillPromised),
              "`no internal owner' is printed only where the record shows "
              f"none -- {sorted(stillPromised)}")
        # BOTH ARE STILL ONE CLASSIFICATION, so no count a table reads moves:
        # seven host promises, three of them the author's.
        check(summary["host_promise"] == 7 and
              summary["driven_elsewhere"] == 3,
              "the two sentences are one classification -- seven host "
              f"promises, three of them the author's -- {summary}")

        # THE COLUMN LIMIT (PART 2). Only the discharge sentence is wrapped,
        # and it is wrapped rather than truncated: joining the continuation
        # back gives the sentence above, which is what proofLines() did.
        wide = [line for name in lines
                for line in open(os.path.join(out, name)).read().splitlines()
                if len(line) > 79 and
                ("assumed here" in line or line.strip().startswith("//   "))]
        check(not wide, f"no discharge line passes column 79 -- {wide[:1]}")

        # --- the premise tiers -------------------------------------------
        tiers = {(t["instance"], t["property"]): t["tier"]
                 for t in report["premise_tiers"]}
        check(tiers == {
                  (f"{DUT}.u_drv", f"{DISCHARGE_TOP}.p_gnt_needs_req"):
                      "conditional-granted",
                  (f"{DUT}.u_drv", f"{DISCHARGE_TOP}.p_gnt_holds"):
                      "conditional-granted",
                  (f"{DUT}.u_rcv", f"{DISCHARGE_TOP}.p_done_needs_gnt"):
                      "conditional-refuted",
                  (f"{DUT}.u_snk", f"{DISCHARGE_TOP}.p_hold_needs_tick"):
                      "conditional-undecided"},
              f"every decided verdict carries the tier the corpus computes "
              f"by hand -- {sorted(tiers.values())}")
        # A HOST PROMISE IS STILL DISCLOSED TRUST AND STILL DEGRADES NOTHING;
        # WHAT DEGRADES IS BEING GRANTED AT THE DRIVER (fix B, 2026-08-10).
        # u_drv's two premises are `a_no_reset', over a chip input, and
        # `a_gnt_quiet', over `gnt_o' -- which u_drv drives. The first is trust
        # in the host and costs nothing; the second is a sentence u_drv would
        # have owed had its author written `assert', so no verdict here is
        # unconditional. Both verdicts at u_drv read `unconditional' until
        # today, which is the shipped answer this corpus deliberately changes.
        check(tiers[(f"{DUT}.u_drv", f"{DISCHARGE_TOP}.p_gnt_needs_req")] ==
              "conditional-granted",
              "a proof standing on a premise over a net the checked instance "
              "DRIVES is never unconditional, whatever its classification")
        check(byKey[(f"{DISCHARGE_TOP}.a_no_reset", f"{DUT}.u_drv")]
              ["granted_over_driven"] is False and
              byKey[(f"{DISCHARGE_TOP}.a_gnt_quiet", f"{DUT}.u_drv")]
              ["granted_over_driven"] is True,
              "and the flag says which of the two premises did it: the one "
              "over `gnt_o', not the one over the chip's `rst'")
        check(byKey[(f"{DISCHARGE_TOP}.a_gnt_quiet", f"{DUT}.u_rcv")]
              ["granted_over_driven"] is False,
              "the SAME assumption at the consumer is not flagged, so "
              "ordinary assume-guarantee costs no tier -- the test is about "
              "the landing, not about the property")

        record = {(r["instance"], r["property"]): r
                  for r in json.load(open(os.path.join(log, "verdicts.json")))
                  ["verdicts"]}
        check(all(record[key]["premise_tier"] == tier
                  for key, tier in tiers.items()),
              "verdicts.json carries the same word on the same verdict, so a "
              "table reading the record can print the column")
        check(record[(f"{DUT}", f"{DISCHARGE_TOP}.p_tick_needs_req")]
              ["premise_tier"] == "",
              "and a landing nobody decided carries no tier: the word "
              "qualifies a result, and there is none")

        # --- the run says all of it out loud ------------------------------
        check("discharge: 10 assumed landings -- 1 proved, 1 REFUTED, "
              "1 undecided, 7 host promises" in said,
              "the run's own summary counts the classifications")
        check("premise tiers: 4 decided verdicts -- 0 unconditional, "
              "1 conditional-refuted, 1 conditional-undecided, "
              "2 conditional-granted" in said,
              "and the tiers")
        check("discharge: 2 of those are granted AT A DRIVER of what they "
              "name -- no verdict at those instances is unconditional" in said,
              "and the run says how many premises cost a tier, beside the "
              "line that says how many name a net something inside drives")

        # --- the guard, both directions -----------------------------------
        check(said.count("AUTHORED ASSUME OVER A NET THIS DESIGN DRIVES")
              == 2,
              "the guard fires exactly twice -- once per landing of the "
              "authored assume at an instance that drives what it names")
        check(f"warning:   property: {DISCHARGE_TOP}.a_gnt_quiet" in said and
              f"warning:   driver:   {DUT}.u_drv : drv" in said,
              "and it names the property and the internal driver")
        warned = "\n".join(line for line in said.splitlines()
                           if line.startswith("warning:"))
        check("a_no_reset" not in warned,
              "it does NOT fire on the authored assume over a chip input: "
              "nothing inside drives `rst'")
        check("p_gnt_needs_req" not in warned,
              "nor on an `assert' that is an assumption by DIRECTION -- the "
              "guard is about what the author wrote, not about where it "
              "landed")

        manifest = json.load(open(os.path.join(log, "transport.json")))
        flagged = manifest.get("authored_assume_over_driven", [])
        check([(f["property"], f["instance"]) for f in flagged] ==
              [(f"{DISCHARGE_TOP}.a_gnt_quiet", DUT),
               (f"{DISCHARGE_TOP}.a_gnt_quiet", f"{DUT}.u_drv")],
              f"and the manifest records the same two pairs -- {flagged}")
        check(all(f["signal"] for f in flagged),
              "each naming a signal that instance drives")

        # AND NO POINTER TO A FILE NOBODY WROTE. Without `--log' there is no
        # discharge.json and no manifest, so neither the warning nor the
        # summary may send a reader to one.
        _, unlogged = run(DISCHARGE, DISCHARGE_TOP)
        check("authored_assume_over_driven" not in unlogged and
              "discharge.json" not in unlogged,
              "a run that writes no log points at no file: the warning and "
              "the summary state their facts and stop")
        check("AUTHORED ASSUME OVER A NET THIS DESIGN DRIVES" in unlogged and
              "discharge: 10 assumed landings" in unlogged,
              "while saying everything else it said before")

        # NO BEHAVIOUR CHANGE. The flagged entry is still an assumption at
        # every landing, still fed to every attempt at those instances, and
        # the run still succeeds. The flip awaits a ruling; the warning is
        # the whole of what this change does.
        stillAssumed = [name for name in lines
                        if re.search(r"^  a_gnt_quiet: assume property",
                                     open(os.path.join(out, name)).read(),
                                     re.M)]
        check(sorted(stillAssumed) ==
              ["chain_spec.sv", "drv_spec.sv", "rcv_spec.sv"],
              "the flagged entry is still written `assume' in all three "
              f"files it reaches, the driver's included -- {stillAssumed}")
        check("assuming 2 environment constraint(s)" in said,
              "and is still fed to the attempts at the instance that drives "
              "it -- two premises at u_drv, as before")

        # AND NO KEY WHERE THERE IS NOTHING TO RECORD. A manifest from a
        # boundary with no such entry is the manifest it always was.
        _, quiet = run(CORPUS, TOP, outDir=plainOut, logDir=plainLog,
                       extra=["--prove"])
        plain = json.load(open(os.path.join(plainLog, "transport.json")))
        check("authored_assume_over_driven" not in plain,
              "a run that found none writes no such key at all")
        check("AUTHORED ASSUME" not in quiet,
              "and says nothing about it")

        # --- the regeneration path ----------------------------------------
        # PART 2 must work on both paths, and the report is the product's
        # source for the sentence, so the report has to be recomputed on a
        # run that proves nothing and reads its verdicts back.
        again = tempfile.mkdtemp(prefix="veval_discharge_again_")
        third = tempfile.mkdtemp(prefix="veval_discharge_third_")
        try:
            run(DISCHARGE, DISCHARGE_TOP, outDir=again, logDir=log)
            first = json.load(open(os.path.join(log, "discharge.json")))
            regenerated = readProduct(again)
            check(first == report,
                  "a regeneration that proves nothing pairs the assumptions "
                  "exactly as the proving run did")
            check(regenerated == readProduct(out),
                  "and rebuilds the same product, discharge sentences and "
                  "all")
            bytesFirst = open(os.path.join(log, "discharge.json")).read()
            run(DISCHARGE, DISCHARGE_TOP, outDir=third, logDir=log)
            check(open(os.path.join(log, "discharge.json")).read() ==
                  bytesFirst,
                  "and a second regeneration writes discharge.json byte for "
                  "byte again")
            check(readProduct(third) == regenerated,
                  "and the same product bytes again")
        finally:
            shutil.rmtree(again, ignore_errors=True)
            shutil.rmtree(third, ignore_errors=True)

        # --- and with no verdict at all ------------------------------------
        # A host promise is a statement about the DESIGN and does not need an
        # engine; everything else is undecided until one runs. This is the
        # state every product is in before anybody proves anything, and it
        # must not read as though the assumptions had been discharged.
        bare = tempfile.mkdtemp(prefix="veval_discharge_bare_")
        bareLog = tempfile.mkdtemp(prefix="veval_dischargebare_log_")
        try:
            _, unproved = run(DISCHARGE, DISCHARGE_TOP, outDir=bare,
                              logDir=bareLog)
            none = json.load(open(os.path.join(bareLog, "discharge.json")))
            check((none["summary"]["proved"], none["summary"]["refuted"],
                   none["summary"]["undecided"],
                   none["summary"]["host_promise"]) == (0, 0, 3, 7),
                  "with no engine ever asked, the seven host promises stand "
                  "and the other three are undecided -- "
                  f"{none['summary']}")
            check(none["premise_tiers"] == [],
                  "and not one tier is written: no verdict, nothing to "
                  "qualify")
            check("premise tiers: 0 decided verdicts" in unproved,
                  "which the run says out loud")
        finally:
            shutil.rmtree(bare, ignore_errors=True)
            shutil.rmtree(bareLog, ignore_errors=True)
    finally:
        for path in (out, log, plainOut, plainLog):
            shutil.rmtree(path, ignore_errors=True)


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
    proving()
    retirement()
    resetContract()
    derivedPremises()
    soleLanding()
    environmentRetirement()
    counterexampleTrace()
    reservedPrefix()
    filtering()
    d5Product()
    prerequisiteBlock()
    layout()
    dischargeReport()
    print(f"\n{passes} of {passes + len(failures)} checks as expected")
    for what in failures:
        print(f"  FAILED: {what}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
