#!/usr/bin/env python3
"""The support table says what was measured, and can be recounted.

SPEC-generation-baseline A3 and A4.  The table is only worth having if the
words in it mean one thing each, if a correct refusal is not quietly
rewritten as support, if the propagation test versions really do put the
source one level above the target, and if hiding a dependency changes the
cells that depend on it and nothing else.

    python3 test/tools/sva_support_check.py
"""

import collections
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from adapter_common import Report            # noqa: E402
import sva_support_table as table_module     # noqa: E402

report = Report()
check = report.check

TABLE = os.path.join(ROOT, "scripts", "sva_support_table.py")
XFER = os.path.join(ROOT, "test", "tools", "sva", "xfer")
FAMILIES = os.path.join(ROOT, "test", "tools", "sva")
OSS = os.path.expanduser("~/.local/oss-cad-suite/bin")
SPOT = os.path.expanduser("~/.local/bin")


def build(out, only=None, env=None, flags=None):
    command = [sys.executable] + (flags or []) + [TABLE, "--out", out]
    for one in only or []:
        command += ["--only", one]
    environment = dict(os.environ)
    environment["PATH"] = os.pathsep.join([SPOT, OSS, "/usr/bin", "/bin"])
    environment.update(env or {})
    done = subprocess.run(command, capture_output=True, text=True, cwd=ROOT,
                          env=environment)
    if done.returncode != 0:
        raise SystemExit("the table exited %d:\n%s"
                         % (done.returncode, done.stderr[-2500:]))
    return json.load(open(os.path.join(out, "support-table.json")))


def cells(document, **wanted):
    out = []
    for row in document["cells"]:
        if all(row.get(key) == value for key, value in wanted.items()):
            out.append(row)
    return out


def main():
    work = tempfile.mkdtemp(prefix="sva-support-")

    print("== A. every applicable cell carries the four fields")
    full = build(os.path.join(work, "full"))
    check(full["cells"], "the table has cells: %d" % len(full["cells"]))
    for row in full["cells"]:
        pass
    bad = [row for row in full["cells"]
           if not row.get("observed") or row.get("check") not in
           ("pass", "fail", "n/a")]
    check(not bad, "each has an observed and a check: %d without" % len(bad))
    vocabulary = {row["observed"].split("(")[0] for row in full["cells"]}
    check(vocabulary <= set(table_module.OBSERVED),
          "and every observed value is from the vocabulary: %s"
          % sorted(vocabulary))
    reasoned = [row for row in full["cells"]
                if row["observed"].split("(")[0] != "supported"
                and not row["reason"]]
    check(not reasoned,
          "every cell that is not plain support states a reason: %d without"
          % len(reasoned))
    families = sorted(name[:-3] for name in os.listdir(FAMILIES)
                      if name.endswith(".sv"))
    seen = {row["case"] for row in full["cells"]}
    check(all(f in seen and "%s.xfer" % f in seen for f in families),
          "all %d families are here, original and transfer version: %s"
          % (len(families), families))
    check(any(row["origin"] == "crosscheck" for row in full["cells"]) and
          any(row["origin"] == "product" for row in full["cells"]) and
          any(row["origin"] == "sv-tests" for row in full["cells"]),
          "so are the crosscheck, product and sv-tests cases")

    print("== B. a correct refusal stays a refusal")
    xz = cells(full, case="xz_sensitive", stage="2-monitor")
    refused = [row for row in xz if row["unit"].startswith("xz_")]
    passed = [row for row in xz if row["unit"].startswith("ok_")]
    check(len(refused) == 4 and len(passed) == 3,
          "xz_sensitive splits 4 refuse / 3 convert: %d / %d"
          % (len(refused), len(passed)))
    check(all(row["observed"].startswith("unsupported") and
              row["expected"] == "unsupported" and row["check"] == "pass"
              for row in refused),
          "the four are unsupported, expected unsupported, and PASS: %s"
          % [(r["unit"], r["observed"].split("(")[0], r["check"])
             for r in refused])
    check(all("XZ-CONSTRUCT" in row["reason"] for row in refused),
          "each with the tool's own reason, not a summary")
    check(all(row["observed"] == "supported" and row["check"] == "pass"
              for row in passed),
          "the three controls convert and pass")
    supported_here = [row for row in xz if row["observed"] == "supported"]
    check(len(supported_here) == 3,
          "so the SUPPORTED count for this file is 3, not 7: %d"
          % len(supported_here))

    print("== C. the transfer versions put the source one level up")
    for family in families:
        path = os.path.join(XFER, "%s.sv" % family)
        check(os.path.exists(path), "%s has a transfer version" % family)
        text = open(path).read()
        check("TEST DATA -- GENERATED" in text,
              "  labelled as generated test data")
        claimed = re.search(r"// sha256:\s+([0-9a-f]{64})", text)
        check(claimed, "  and it names the source sha256")
        source = os.path.join(FAMILIES, "%s.sv" % family)
        actual = hashlib.sha256(open(source, "rb").read()).hexdigest()
        check(claimed and claimed.group(1) == actual,
              "  which is RECOMPUTED and matches the source it names: %s"
              % actual[:16])
        original = open(os.path.join(FAMILIES, "%s.sv" % family)).read()
        labels = re.findall(r"^\s*(\w+)\s*:\s*assert\s+property",
                            original, re.M)
        carried = re.findall(r"^\s*(\w+)\s*:\s*assert\s+property", text, re.M)
        check(sorted(labels) == sorted(carried),
              "  every assert moved, labels unchanged: %d" % len(carried))
        check("module top" in text and
              "%s u_%s(" % (family, family) in text,
              "  and `top' instantiates u_%s below them" % family)

    named = open(os.path.join(XFER, "named.sv")).read()
    for declaration in ("sequence handshake", "sequence delayed",
                        "property guarded", "property responds"):
        check(declaration in named,
              "named.sv's transfer version carries `%s' with the asserts "
              "that call it" % declaration)
    check(named.index("sequence handshake") < named.index("n_sequence:"),
          "declared before it is used, so the file can elaborate at all")

    landings = cells(full, stage="3-transport")
    crossed = [row for row in landings if row["observed"] == "supported"]
    check(crossed, "stage 3 has real cross-level landings: %d" % len(crossed))
    for row in crossed:
        check(row["source_instance"] == "top" and
              row["target_instance"].startswith("top.u_") and
              row["source_instance"] != row["target_instance"],
              "%s/%s: source %s, target %s -- two different instances"
              % (row["case"], row["unit"], row["source_instance"],
                 row["target_instance"]))
        check(row["route"] == [row["target_instance"]],
              "  and the route is the one hop to it: %s" % row["route"])
    originals = [row for row in landings if row["origin"] == "family"]
    check(originals and all(row["observed"].startswith("not-applicable")
                            for row in originals),
          "the original files are not-applicable at stage 3: %d cells"
          % len(originals))
    blocked = [row for row in landings
               if row["observed"].startswith("unsupported")]
    check(all(row["reason"] for row in blocked),
          "a landing that did not arrive keeps the lowering's own record: %s"
          % [(r["case"], r["unit"]) for r in blocked][:4])

    print("== D. hiding a dependency moves the cells that depend on it")
    hidden = build(os.path.join(work, "hidden"), ["families"],
                   env={"PATH": os.pathsep.join([OSS, "/usr/bin", "/bin"])})
    monitor = cells(hidden, stage="2-monitor")
    check(monitor and all(row["observed"] ==
                          "dependency-missing(ltl2tgba)" for row in monitor),
          "with ltl2tgba off PATH every stage-2 cell is "
          "dependency-missing(ltl2tgba): %d cells" % len(monitor))
    stage1 = cells(hidden, stage="1-read", unit="veval")
    before = {row["case"]: row["observed"]
              for row in cells(full, stage="1-read", unit="veval")
              if row["origin"] in ("family", "xfer")}
    after = {row["case"]: row["observed"] for row in stage1}
    check(all(after.get(case) == observed
              for case, observed in before.items()),
          "while stage 1 is unchanged -- it does not need ltl2tgba")
    slang_before = {row["case"]: row["observed"]
                    for row in cells(full, stage="1-read", unit="pyslang")
                    if row["origin"] in ("family", "xfer")}
    slang_after = {row["case"]: row["observed"]
                   for row in cells(hidden, stage="1-read", unit="pyslang")}
    check(all(slang_after.get(case) == observed
              for case, observed in slang_before.items()),
          "and so is the pyslang column")

    downstream = [row for row in cells(hidden, stage="3-transport")
                  if row["origin"] == "xfer"]
    check(downstream,
          "the xfer stage-3 cells are there: %d" % len(downstream))
    check(all(row["observed"].startswith("not-checked(upstream")
              for row in downstream),
          "and EVERY one is not-checked(upstream ...): %s"
          % sorted({r["observed"][:44] for r in downstream}))
    check(any("ltl2tgba missing" in row["reason"] for row in downstream),
          "naming the dependency that went: %s"
          % sorted({r["reason"][:40] for r in downstream}))
    check(not any("full at" in str(row["reason"]) for row in downstream),
          "and no transport was RUN -- no cell reports a landing")
    every = {row["case"] for row in downstream}
    for family in families:
        check("%s.xfer" % family in every,
              "  %s.xfer has its stage-3 cells too" % family)

    without = build(os.path.join(work, "nopyslang"), ["families"],
                    flags=["-s"])
    slang = cells(without, stage="1-read", unit="pyslang")
    check(slang and all(row["observed"] == "dependency-missing(pyslang)"
                        for row in slang),
          "under `python3 -s' every pyslang cell is "
          "dependency-missing(pyslang): %d cells" % len(slang))
    veval_still = {row["case"]: row["observed"]
                   for row in cells(without, stage="1-read", unit="veval")}
    check(all(veval_still.get(case) == observed
              for case, observed in before.items()),
          "and the veval column is untouched")

    print("== E. stage 4 is four consumers, and compile is not translate")
    consume = [row for row in cells(full, stage="4-consume")
               if row["origin"] == "product"]
    products = {row["case"] for row in consume}
    check(len(products) >= 3,
          "three real products were consumed: %s" % sorted(products))
    units = {row["unit"] for row in consume}
    check(units == {"sby-translator", "sby-compile", "ebmc", "pyslang"},
          "by four consumers each: %s" % sorted(units))
    compiled = [row for row in consume if row["unit"] == "sby-compile"]
    check(all("prepared" not in str(row["reason"]) for row in compiled),
          "the compile cell never reports `prepared' -- that word belongs "
          "to the translator, which does not run yosys")
    check(all(row["script"].startswith("read_verilog -sv -formal")
              for row in compiled if row.get("script")),
          "it runs the read/prep a real .sby runs: %s"
          % [row.get("script", "")[:44] for row in compiled][:1])
    check(all(row["observed"] == "supported" for row in compiled),
          "and yosys read every one: %s"
          % [(r["case"].split(".")[-1], r["observed"]) for r in compiled])
    translator = [row for row in consume if row["unit"] == "sby-translator"]
    check(all("NOT evidence" in str(row["reason"]) for row in translator),
          "the translator cell says in words that it is not compile evidence")
    ebmc = [row for row in consume if row["unit"] == "ebmc"]
    check(all(row["observed"] == "supported" for row in ebmc),
          "ebmc listed the properties of every product")
    check(all(row.get("targets_present") and row.get("premises_present")
              for row in ebmc),
          "with the targets AND the premises in the list: %s"
          % [(r["case"].split(".")[-1], len(r["targets_present"]),
              len(r["premises_present"])) for r in ebmc])

    print("== F. the two old entries run, on the real corpora")
    for script, expect in (("sva_coverage.sh", "family"),
                           ("sva_crosscheck.sh", "crosscheck")):
        body = open(os.path.join(ROOT, "scripts", script)).read()
        check("test/tools/sva" in body,
              "%s points at the corpus that exists" % script)
        code = "\n".join(line for line in body.splitlines()
                          if not line.lstrip().startswith("#"))
        check("benchmark/sva" not in code,
              "  and `benchmark/sva' survives only in the comment that "
              "explains it, never in the code")
        check(not re.search(r"^[^#]*\.\*proved\.\*", body, re.M),
              "  and it has no `.*proved.*' outside a comment")
        done = subprocess.run(["sh", os.path.join(ROOT, "scripts", script)],
                              capture_output=True, text=True, cwd=ROOT,
                              env=dict(os.environ, OUT=os.path.join(
                                  work, script),
                                  PATH=os.pathsep.join(
                                      [SPOT, OSS, "/usr/bin", "/bin"])))
        check(done.returncode == 0, "  it runs: exit %d" % done.returncode)
        saved = json.load(open(os.path.join(work, script,
                                            "support-table.json")))
        origins = {row["origin"] for row in saved["cells"]}
        check(saved["cells"] and expect in origins,
              "  and produces %s cells: %d" % (expect, len(saved["cells"])))

    print("== G. the two counts are recomputable from the JSON")
    document = full
    by_observed = collections.Counter(row["observed"].split("(")[0]
                                      for row in document["cells"])
    by_check = collections.Counter(row["check"] for row in document["cells"])
    check(dict(by_observed) == document["counts"]["by_observed"],
          "the observed counts equal a recount: %s" % dict(by_observed))
    check(all(document["counts"]["by_check"][key] == by_check.get(key, 0)
              for key in ("pass", "fail", "n/a")),
          "and so do the check counts: %s"
          % {k: by_check.get(k, 0) for k in ("pass", "fail", "n/a")})
    markdown = open(os.path.join(work, "full", "support-table.md")).read()
    for key, value in document["counts"]["by_observed"].items():
        check("| `%s` | %d |" % (key, value) in markdown,
              "the markdown prints the same observed count for %s: %d"
              % (key, value))
    check(sum(document["counts"]["by_observed"].values()) ==
          sum(document["counts"]["by_check"].values()) ==
          len(document["cells"]),
          "and the two counts cover the same cells: %d"
          % len(document["cells"]))
    check("never rewritten as supported" in markdown,
          "the markdown says what a correct refusal counts as")

    print("== H. semantics: two implementations, on a window shown to match")
    semantics = cells(full, stage="5-semantics")
    check(semantics, "stage 5 has cells: %d" % len(semantics))
    decided = [row for row in semantics if row.get("hand_verdict")]
    check(decided, "with hand verdicts on %d of them" % len(decided))
    for row in decided:
        check(row["ebmc"]["state"] == row["hand_verdict"] and
              row["veval"]["state"] == row["hand_verdict"],
              "%s: hand %s, ebmc %s, veval %s"
              % (row["unit"], row["hand_verdict"], row["ebmc"]["state"],
                 row["veval"]["state"]))
    check(all(row["check"] == "pass" for row in decided),
          "every decided row passes: %s"
          % collections.Counter(r["check"] for r in decided))
    check(any(row["veval"].get("instance", "").startswith("top.u_")
              for row in decided),
          "and veval reached its verdict at the CHILD, which is a different "
          "route to the same answer: %s"
          % sorted({r["veval"].get("instance") for r in decided}))

    print("== I. sv-tests cases are stage 1 only, and carry their origin")
    sv = [row for row in full["cells"] if row["origin"] == "sv-tests"]
    check(sv, "the subset is in the table: %d cells" % len(sv))
    later = [row for row in sv if row["stage"] != "1-read"]
    check(all(row["observed"].startswith("not-applicable")
              for row in later),
          "every stage after 1 is not-applicable: %d cells" % len(later))
    check(all(row.get("license") == "ISC" for row in later),
          "each carrying its licence")
    check(all(row.get("sv_tests_file") for row in later),
          "and the file it came from")
    negatives = [row for row in sv
                 if row["stage"] == "1-read" and row["expected"]]
    check(negatives,
          "the negative tests have an expectation: %d cells" % len(negatives))
    check(all(row["expected"] == "unsupported" for row in negatives),
          "and it is `unsupported' -- a rejection is what they are for")
    simulation_only = [row for row in later
                       if (row.get("should_fail_because") and
                           row.get("sv_tests_type") == "simulation")]
    check(all(not row["expectation_applies_at_stage_1"]
              for row in simulation_only),
          "a negative test whose :type: is simulation carries NO stage-1 "
          "expectation: %s"
          % sorted({r["case"] for r in simulation_only}))

    print("== L. stage 4 scores on the premises too (CONTROLLED lists)")
    # A controlled property list, so the rule can be exercised without a
    # backend that is missing a property. The lists are hand-made and the
    # manifest is a real one (review R2).
    import consflow_product as product_reader
    product = os.path.join(ROOT, "docs", "report", "evidence", "lift",
                           "reproduce", "sby_unit", "out",
                           "sby_acc_pe_spec.sv")
    check(os.path.exists(product), "a real product to score against")
    manifest = product_reader.manifest(product)
    targets = set(manifest["assert_labels"])
    premises = set(manifest["assume_labels"])
    check(targets and premises,
          "which has both targets and premises: %d and %d"
          % (len(targets), len(premises)))

    # THE PRODUCTION RULE ITSELF, not a copy of it: two conditions that
    # look alike today can drift apart tomorrow (review, minor 1).
    def score(names):
        return table_module.score_listing(targets, premises, names)[0]

    check(score(targets | premises) == "supported",
          "a complete list is supported")
    for dropped in sorted(premises):
        got = score((targets | premises) - {dropped})
        check(got == "unsupported(missing premises)",
              "dropping the premise %s makes it %s -- NOT supported"
              % (dropped, got))
    for dropped in sorted(targets):
        got = score((targets | premises) - {dropped})
        check(got == "unsupported(missing targets)",
              "dropping the target %s makes it %s" % (dropped, got))
    check(score(set()) == "unsupported(missing targets and premises)",
          "and an empty list names both")
    real = [row for row in cells(full, stage="4-consume", unit="ebmc")
            if row["origin"] == "product"]
    check(real and all(row["missing_targets"] == [] and
                       row["missing_premises"] == [] for row in real),
          "the saved rows record the missing sets, both empty here: %s"
          % [(r["case"].split(".")[-1], len(r["targets"]), len(r["premises"]))
             for r in real])

    print("== M. no declared label may vanish from a stage")
    for family in families + ["types"]:
        source = os.path.join(FAMILIES, "%s.sv" % family)
        if not os.path.exists(source):
            continue
        declared = set(re.findall(r"^\s*(\w+)\s*:\s*assert\s+property",
                                  open(source).read(), re.M))
        for case, stage in ((family, "2-monitor"),
                            ("%s.xfer" % family, "2-monitor"),
                            ("%s.xfer" % family, "3-transport")):
            rows = cells(full, case=case, stage=stage)
            units = {row["unit"] for row in rows}
            if units == {"-"}:
                check(all(row["observed"].startswith("not-checked") or
                          row["observed"].startswith("dependency-missing")
                          for row in rows),
                      "%s %s: one row for the whole case, and it says why: "
                      "%s" % (case, stage,
                              [r["observed"][:40] for r in rows]))
                continue
            check(declared <= units,
                  "%s %s: every declared label has a row -- missing %s"
                  % (case, stage, sorted(declared - units)))

    print("== N. the generator refuses what it cannot carry (CONTROLLED)")
    import sva_xfer
    made = tempfile.mkdtemp(prefix="xfer-refuse-")
    cases = {
        "undeclared.sv": ("module undeclared(input clk, input logic a);\n"
                          "  u_bad: assert property (@(posedge clk) "
                          "a && nowhere_at_all);\nendmodule\n",
                          "declared nowhere"),
        "localsig.sv": ("module localsig(input clk, input logic a);\n"
                        "  logic inner;\n  assign inner = ~a;\n"
                        "  u_local: assert property (@(posedge clk) "
                        "a |-> inner);\nendmodule\n",
                        "declared in the module body"),
    }
    for name, (body, expected) in sorted(cases.items()):
        source = os.path.join(made, name)
        open(source, "w").write("// CONTROLLED TEST DATA\n" + body)
        family_obj = sva_xfer.Family(source)
        failed = None
        try:
            sva_xfer.render(family_obj, "controlled")
        except sva_xfer.PreparationFailure as failure:
            failed = str(failure)
        check(failed and expected in failed,
              "%s is refused before anything is written: %s"
              % (name, (failed or "IT WAS WRITTEN")[:96]))
        check(not os.path.exists(os.path.join(made, "out", name)),
              "  and no file was produced")

    ghost = os.path.join(made, "comment_only.sv")
    open(ghost, "w").write(
        "// CONTROLLED TEST DATA. `ghost' appears in THIS COMMENT and\n"
        "// nowhere else -- being mentioned is not being declared.\n"
        "module comment_only(input logic clk, input logic a);\n"
        "  p: assert property (@(posedge clk) a |-> ghost);\nendmodule\n")
    failed = None
    try:
        sva_xfer.render(sva_xfer.Family(ghost), "controlled")
    except sva_xfer.PreparationFailure as failure:
        failed = str(failure)
    check(failed and "ghost" in failed,
          "a name that only appears in a COMMENT is refused: %s"
          % (failed or "IT WAS WRITTEN")[:90])

    phantom = os.path.join(made, "unresolved_preamble.sv")
    open(phantom, "w").write(
        "// CONTROLLED TEST DATA. The preamble REFERS to `phantom' and\n"
        "// declares nothing of that name.\n"
        "typedef logic [phantom-1:0] narrow_t;\n\n"
        "module unresolved_preamble(input logic clk, input logic a);\n"
        "  p: assert property (@(posedge clk) a |-> phantom);\n"
        "endmodule\n")
    failed = None
    try:
        sva_xfer.render(sva_xfer.Family(phantom), "controlled")
    except sva_xfer.PreparationFailure as failure:
        failed = str(failure)
    check(failed and "phantom" in failed,
          "and so is an unresolved reference in the preamble: %s"
          % (failed or "IT WAS WRITTEN")[:90])

    print("== N2. and the CLI writes no file when it refuses")
    out = os.path.join(made, "cli-out")
    done = subprocess.run([sys.executable,
                           os.path.join(ROOT, "scripts", "sva_xfer.py"),
                           "--family", ghost, "--out", out],
                          capture_output=True, text=True, cwd=ROOT)
    check(done.returncode != 0,
          "the generator exits non-zero: %d" % done.returncode)
    check("REFUSED" in done.stdout, "and says REFUSED: %s"
          % done.stdout.strip().splitlines()[:1])
    check(not os.path.exists(os.path.join(out, "comment_only.sv")),
          "no target file was written")

    print("== N3. package SCOPE, not one flat set of names")
    # A package member belongs to its package. Flattening every member into
    # one global set makes `pkg_b::Get' resolve because pkg_a declared
    # `Get', and makes a bare `Get' resolve with no import at all
    # (review B4). Six cases, three that must be refused and three that
    # must be accepted.
    PACKAGES = ("package pkg_a;\n"
                "  typedef enum logic [2:0] { Get = 3'h4, Put = 3'h0 } op_e;\n"
                "endpackage\n\n"
                "package pkg_b;\n"
                "  typedef enum logic [1:0] { Other = 2'h1 } other_e;\n"
                "endpackage\n")

    def scoped(name, preamble, body, decls=""):
        source = os.path.join(made, "%s.sv" % name)
        open(source, "w").write(
            "// CONTROLLED TEST DATA\n" + preamble
            + "\nmodule %s(input logic clk, input logic [2:0] op);\n" % name
            + decls
            + "  p: assert property (@(posedge clk) %s);\nendmodule\n" % body)
        try:
            sva_xfer.render(sva_xfer.Family(source), "controlled")
            return None
        except sva_xfer.PreparationFailure as failure:
            return str(failure)

    failed = scoped("bare_member", PACKAGES, "op == Get")
    check(failed and "nothing imports it" in failed,
          "a BARE package member with no import is refused: %s"
          % (failed or "IT WAS ACCEPTED")[-96:])
    failed = scoped("wrong_package", PACKAGES, "op == pkg_b::Get")
    check(failed and "and not `Get'" in failed,
          "`pkg_b::Get' where pkg_a declares Get is refused: %s"
          % (failed or "IT WAS ACCEPTED")[-96:])
    failed = scoped("no_such_package", PACKAGES, "op == pkg_z::Get")
    check(failed and "no package `pkg_z'" in failed,
          "and a package that is not declared at all: %s"
          % (failed or "IT WAS ACCEPTED")[-72:])

    check(scoped("qualified_ok", PACKAGES, "op == pkg_a::Get") is None,
          "the qualified name with the package that DOES declare it is "
          "accepted")
    check(scoped("wildcard_import", PACKAGES + "\nimport pkg_a::*;\n",
                 "op == Get") is None,
          "a bare member IS accepted after `import pkg_a::*'")
    check(scoped("explicit_import", PACKAGES + "\nimport pkg_a::Get;\n",
                 "op == Get") is None,
          "and after `import pkg_a::Get'")
    failed = scoped("explicit_import_other",
                    PACKAGES + "\nimport pkg_a::Get;\n", "op == Put")
    check(failed and "nothing imports it" in failed,
          "while a DIFFERENT member of the same package is still refused: "
          "%s" % (failed or "IT WAS ACCEPTED")[-72:])

    check(scoped("toplevel_enum",
                 "typedef enum logic [1:0] { Idle = 2'h0, Busy = 2'h1 } "
                 "state_e;\n", "op == Busy") is None,
          "a TOP-LEVEL enum literal is in this file's own scope and is "
          "accepted -- refusing it would be a false rejection")

    print("== N3b. an import is RESOLVED, not taken at its word (CONTROLLED)")
    # `import pkg::member' put the member in scope on the strength of the
    # word `import' alone: an import of a package this file does not
    # declare, or of a member that package does not declare, was accepted
    # and copied verbatim into a file that cannot elaborate (review B5).
    failed = scoped("import_absent_member",
                    PACKAGES + "\nimport pkg_a::Absent;\n", "op == pkg_a::Get")
    check(failed and "import pkg_a::Absent" in failed
          and "and not `Absent'" in failed,
          "`import pkg_a::Absent' is refused -- pkg_a declares no `Absent': "
          "%s" % (failed or "IT WAS ACCEPTED")[-110:])
    failed = scoped("import_absent_package",
                    PACKAGES + "\nimport pkg_z::Get;\n", "op == pkg_a::Get")
    check(failed and "import pkg_z::Get" in failed
          and "no package `pkg_z'" in failed,
          "and so is an import of a package that is not declared here: %s"
          % (failed or "IT WAS ACCEPTED")[-110:])
    # Neither assert above names the imported member: the import itself is
    # what is refused, because the generated file copies it either way.

    # The other direction. A declaration in the MODULE BODY that render()
    # carries to `top' -- an import, a localparam, a typedef -- is in scope
    # at `top', and refusing a name it declares is a false rejection.
    check(scoped("body_wildcard_import", PACKAGES, "op == Get",
                 "  import pkg_a::*;\n") is None,
          "a bare member IS accepted after a MODULE-BODY `import pkg_a::*'")
    check(scoped("body_explicit_import", PACKAGES, "op == Get",
                 "  import pkg_a::Get;\n") is None,
          "and after a module-body `import pkg_a::Get'")
    check(scoped("body_localparam", "", "op == WIDTH",
                 "  localparam WIDTH = 3;\n") is None,
          "and a module-body `localparam' is in scope for the same reason")
    failed = scoped("body_import_absent", PACKAGES, "op == pkg_a::Get",
                    "  import pkg_a::Absent;\n")
    check(failed and "import pkg_a::Absent" in failed,
          "while a BAD module-body import is refused like a preamble one: %s"
          % (failed or "IT WAS ACCEPTED")[-96:])

    carried = sva_xfer.render(
        sva_xfer.Family(os.path.join(made, "body_wildcard_import.sv")),
        "controlled")
    top = carried[carried.index("module top"):]
    check("import pkg_a::*;" in top,
          "and the accepted body import really is written at `top' -- the "
          "scope model and what is generated are the same text")

    print("== N3c. a module-body declaration is COPIED up, and STAYS")
    # The rest of the design uses it. A body `localparam W' that a
    # `logic [W-1:0]' reads has to remain in the module that reads it;
    # moving it to `top' left the family module missing a name of its own,
    # and no assert had to mention W for that to happen (review B7).
    def two_scopes(name, body_decl, design, expression, preamble=""):
        source = os.path.join(made, "%s.sv" % name)
        open(source, "w").write(
            "// CONTROLLED TEST DATA\n" + preamble
            + "module %s(input logic clk, input logic a);\n" % name
            + body_decl + design
            + "  p: assert property (@(posedge clk) %s);\n" % expression
            + "endmodule\n")
        written = sva_xfer.render(sva_xfer.Family(source), "controlled")
        child = written[written.index("module %s(" % name):
                        written.index("module top")]
        return child, written[written.index("module top"):]

    child, top = two_scopes("width_used", "  localparam W = 1;\n",
                            "  logic [W-1:0] retained_design_state;\n", "a")
    check("localparam W = 1;" in child,
          "a body `localparam' the design reads STAYS in the family module")
    check("retained_design_state" in child,
          "  beside the declaration that reads it")
    check("p: assert" not in child, "  and the asserts are the only thing "
          "the family module lost")

    child, top = two_scopes("type_used", "  typedef logic [1:0] pair_t;\n",
                            "  pair_t retained_pair;\n", "a")
    check("typedef logic [1:0] pair_t;" in child and "retained_pair" in child,
          "a body `typedef' the design uses stays as well")

    child, top = two_scopes("import_used", "  import pkg_a::*;\n",
                            "  logic held;\n", "a", preamble=PACKAGES)
    check("import pkg_a::*;" in child,
          "and so does a body `import' -- what the design can see is "
          "unchanged")
    check("import pkg_a::*;" in top,
          "  while `top' has its own copy: two module scopes may declare "
          "the same name")

    child, top = two_scopes("carried_and_kept", "  localparam WIDE = 2;\n",
                            "  logic [WIDE-1:0] both;\n", "a && (WIDE == 2)")
    check("localparam WIDE = 2;" in child and "localparam WIDE = 2;" in top,
          "a declaration BOTH scopes use is in both scopes")

    named_source = os.path.join(made, "kept_sequence.sv")
    open(named_source, "w").write(
        "// CONTROLLED TEST DATA\n"
        "module kept_sequence(input logic clk, input logic a, input logic b);\n"
        "  sequence unused_by_asserts;\n    a ##1 b;\n  endsequence\n"
        "  p: assert property (@(posedge clk) a |-> b);\nendmodule\n")
    written = sva_xfer.render(sva_xfer.Family(named_source), "controlled")
    check("sequence unused_by_asserts" in
          written[written.index("module kept_sequence("):
                  written.index("module top")],
          "and a named declaration no assert calls is not silently dropped")

    print("== N3d. an import inside a PACKAGE BODY is resolved too")
    # Removing the package bodies before the import scan hid these
    # entirely, and the generated file copies the preamble verbatim
    # (review B8).
    def packaged(name, body):
        source = os.path.join(made, "%s.sv" % name)
        open(source, "w").write(
            "// CONTROLLED TEST DATA\n"
            "package other_p;\n"
            "  typedef enum logic { Fine = 1'b1 } fine_e;\n"
            "endpackage\n"
            "package local_p;\n%s  typedef logic local_t;\nendpackage\n"
            "\nmodule %s(input logic clk, input logic a);\n" % (body, name)
            + "  p: assert property (@(posedge clk) a);\nendmodule\n")
        try:
            sva_xfer.render(sva_xfer.Family(source), "controlled")
            return None
        except sva_xfer.PreparationFailure as failure:
            return str(failure)

    failed = packaged("pkg_import_missing", "  import missing_p::Missing;\n")
    check(failed and "in package local_p" in failed
          and "no package `missing_p'" in failed,
          "an import of a package that is not declared, inside a package "
          "body, is refused: %s" % (failed or "IT WAS ACCEPTED")[-104:])
    failed = packaged("pkg_import_absent", "  import other_p::Absent;\n")
    check(failed and "in package local_p" in failed
          and "and not `Absent'" in failed,
          "and so is a member that package does not declare: %s"
          % (failed or "IT WAS ACCEPTED")[-104:])
    check(packaged("pkg_import_ok", "  import other_p::Fine;\n") is None,
          "while an import a declared package DOES declare is accepted")
    check(packaged("pkg_import_wildcard", "  import other_p::*;\n") is None,
          "and so is a wildcard import of a declared package")

    family_types = sva_xfer.Family(os.path.join(FAMILIES, "types.sv"))
    packages, top_level, imported, refusals = family_types.carried_scopes()
    check(refusals == [],
          "types.sv asks for no import it cannot honour: %s" % refusals)
    check(packages.get("types_ref_pkg") and
          {"Get", "PutFullData", "op_e"} <= packages["types_ref_pkg"],
          "types.sv's members stay WITH their package: %s"
          % sorted(packages.get("types_ref_pkg", ())))
    check("Get" not in top_level and "Get" not in imported,
          "and `Get' is NOT a bare name in this file -- types.sv writes "
          "types_ref_pkg::Get, which is what makes it resolve")
    check("types_ref_pkg" in top_level,
          "the package name itself is at file scope")

    print("== N3e. what is COPIED is resolved, not only what the asserts say")
    # A carried `sequence' that calls a child-local `logic' loses that name
    # when it moves up. Checking the asserts alone let exactly that
    # through: the assert named only the sequence, and the sequence was
    # there (review B9).
    def copied(name, body, ports="input logic clk, input logic a, "
                              "input logic b"):
        source = os.path.join(made, "%s.sv" % name)
        open(source, "w").write(
            "// CONTROLLED TEST DATA\n"
            "module %s(%s);\n" % (name, ports) + body + "endmodule\n")
        try:
            return None, sva_xfer.render(sva_xfer.Family(source),
                                         "controlled")
        except sva_xfer.PreparationFailure as failure:
            return str(failure), None

    failed, _ = copied("nested_local",
                       "  logic inner;\n"
                       "  sequence uses_inner;\n    inner ##1 a;\n"
                       "  endsequence\n"
                       "  p: assert property (@(posedge clk) uses_inner);\n")
    check(failed and "called from `uses_inner'" in failed
          and "declared in the module body" in failed,
          "a carried sequence that calls a CHILD-LOCAL name is refused, "
          "though the assert names only the sequence: %s"
          % (failed or "IT WAS ACCEPTED")[-104:])

    failed, _ = copied("deep_local",
                       "  logic inner;\n"
                       "  sequence low;\n    inner ##1 a;\n  endsequence\n"
                       "  sequence high;\n    low ##1 a;\n  endsequence\n"
                       "  p: assert property (@(posedge clk) high);\n")
    check(failed and "called from `low'" in failed,
          "and so is one reached two calls deep: %s"
          % (failed or "IT WAS ACCEPTED")[-96:])

    failed, _ = copied("nested_package",
                       "  sequence uses_member;\n    (a == pkg_z::Get) ##1 "
                       "b;\n  endsequence\n"
                       "  p: assert property (@(posedge clk) uses_member);\n")
    check(failed and "called from `uses_member'" in failed
          and "no package `pkg_z'" in failed,
          "a qualified name inside a carried declaration is resolved too: "
          "%s" % (failed or "IT WAS ACCEPTED")[-96:])

    failed, _ = copied("formal_leak",
                       "  property guarded(p);\n    a |-> p;\n"
                       "  endproperty\n"
                       "  q: assert property (@(posedge clk) guarded(a) "
                       "and p);\n")
    check(failed and "`p'" in failed and "declared nowhere" in failed
          and "called from" not in failed,
          "a declaration's FORMAL does not lend its name to the assert: %s"
          % (failed or "IT WAS ACCEPTED")[-96:])

    failed, _ = copied("formal_cross",
                       "  property guarded(pp);\n    a |-> pp;\n"
                       "  endproperty\n"
                       "  sequence uses_pp;\n    pp ##1 a;\n  endsequence\n"
                       "  q: assert property (@(posedge clk) guarded(a) "
                       "and uses_pp);\n")
    check(failed and "called from `uses_pp'" in failed,
          "nor to a different declaration: %s"
          % (failed or "IT WAS ACCEPTED")[-96:])

    failed, _ = copied("unnamed_dep",
                       "  logic [3:0] inner;\n"
                       "  localparam N = $bits(inner);\n"
                       "  p: assert property (@(posedge clk) a);\n")
    check(failed and "in the copied `localparam N" in failed
          and "declared in the module body" in failed,
          "an unnamed declaration render() always copies is resolved as "
          "well: %s" % (failed or "IT WAS ACCEPTED")[-104:])

    failed, written = copied("legal_chain",
                             "  sequence low;\n    a ##1 b;\n  endsequence\n"
                             "  sequence high;\n    low ##1 b;\n"
                             "  endsequence\n"
                             "  property wrapped(x);\n    x |-> b;\n"
                             "  endproperty\n"
                             "  p: assert property (@(posedge clk) "
                             "wrapped(high));\n")
    check(failed is None, "while a legal multi-level call is still accepted: "
          "%s" % (failed or "accepted")[-96:])
    if written:
        top = written[written.index("module top"):]
        check(all(what in top for what in ("sequence low", "sequence high",
                                           "property wrapped")),
              "  with every declaration it reaches written at `top'")
        check("wrapped(high)" in top,
              "  and the assert that calls them beside it")

    failed, written = copied("kept_dep",
                             "  localparam WIDE = 2;\n"
                             "  logic [WIDE-1:0] held;\n"
                             "  p: assert property (@(posedge clk) a);\n")
    check(failed is None and written
          and written.count("localparam WIDE = 2;") == 2,
          "and a copied declaration whose dependencies are all in scope is "
          "kept in BOTH scopes")

    print("== N4b. a refusal from a copied scope writes no file either")
    b9_out = os.path.join(made, "b9-out")
    done = subprocess.run([sys.executable,
                           os.path.join(ROOT, "scripts", "sva_xfer.py"),
                           "--family", os.path.join(made, "nested_local.sv"),
                           "--out", b9_out],
                          capture_output=True, text=True, cwd=ROOT)
    check(done.returncode != 0 and "REFUSED" in done.stdout,
          "the CLI refuses it: %d" % done.returncode)
    check(not os.path.exists(os.path.join(b9_out, "nested_local.sv")),
          "and leaves no file that a later stage would read as a product")

    print("== N4. the generator removes ITS OWN stale target, and no other")

    def generate(source, out):
        return subprocess.run([sys.executable,
                               os.path.join(ROOT, "scripts", "sva_xfer.py"),
                               "--family", source, "--out", out],
                              capture_output=True, text=True, cwd=ROOT)

    # Case one: a target this generator wrote, whose source can no longer be
    # generated from. Leaving it behind would let a later stage measure a
    # transfer version that corresponds to nothing (review M3).
    owned_out = os.path.join(made, "owned")
    drifting = os.path.join(made, "drifting.sv")
    open(drifting, "w").write(
        "// CONTROLLED TEST DATA\n"
        "module drifting(input logic clk, input logic a, input logic b);\n"
        "  p: assert property (@(posedge clk) a |-> b);\nendmodule\n")
    done = generate(drifting, owned_out)
    target = os.path.join(owned_out, "drifting.sv")
    check(done.returncode == 0 and os.path.exists(target),
          "a valid source is generated first: %s" % done.stdout.strip()[:70])
    open(drifting, "w").write(
        "// CONTROLLED TEST DATA. The source now names something it does\n"
        "// not declare, so it can no longer be generated from.\n"
        "module drifting(input logic clk, input logic a, input logic b);\n"
        "  p: assert property (@(posedge clk) a |-> gone_missing);\n"
        "endmodule\n")
    done = generate(drifting, owned_out)
    check(done.returncode != 0, "the generator then refuses: %d"
          % done.returncode)
    check(not os.path.exists(target),
          "and the target IT WROTE is removed, so no later stage measures a "
          "transfer version that corresponds to nothing")
    check("REMOVED" in done.stdout,
          "saying so: %s" % [l for l in done.stdout.splitlines()
                             if "REMOVED" in l])

    # Case two: a file of the same name that this generator did not write.
    # `--out' is any directory and the target name is the source's name, so
    # the two cannot be told apart by name. Deleting a user's file because
    # it collides is data loss, not cleanup (review B6).
    stale_out = os.path.join(made, "stale")
    os.makedirs(stale_out, exist_ok=True)
    stale = os.path.join(stale_out, "comment_only.sv")
    MINE = "// a hand-written file that happens to share the name\n"
    open(stale, "w").write(MINE)
    done = generate(ghost, stale_out)
    check(done.returncode != 0, "on a refused source it still refuses: %d"
          % done.returncode)
    check(os.path.exists(stale) and open(stale).read() == MINE,
          "and a same-named file THIS GENERATOR DID NOT WRITE is untouched")
    check("KEPT" in done.stdout and "REMOVED" not in done.stdout,
          "saying it kept it: %s" % [l for l in done.stdout.splitlines()
                                     if "KEPT" in l])

    # Case three: the same collision on the WRITE path. Overwriting a file
    # the tool does not own loses it just as completely as removing it.
    open(stale, "w").write(MINE)
    # Same file name as the source that was refused above, so the target it
    # would write is exactly the file already sitting there.
    os.makedirs(os.path.join(made, "good"), exist_ok=True)
    good = os.path.join(made, "good", "comment_only.sv")
    open(good, "w").write(
        "// CONTROLLED TEST DATA\n"
        "module comment_only(input logic clk, input logic a, input logic b);\n"
        "  p: assert property (@(posedge clk) a |-> b);\nendmodule\n")
    done = subprocess.run([sys.executable,
                           os.path.join(ROOT, "scripts", "sva_xfer.py"),
                           "--family", good, "--out", stale_out],
                          capture_output=True, text=True, cwd=ROOT)
    check(done.returncode != 0 and "REFUSED" in done.stdout,
          "a generation that WOULD succeed is refused when the target is "
          "somebody else's file: %s" % done.stdout.strip()[:80])
    check(open(stale).read() == MINE, "and that file is unchanged")
    check("KEPT" in done.stdout,
          "  and it says KEPT here too, the same word the refusal path uses")

    chain = os.path.join(made, "transitive.sv")
    open(chain, "w").write(
        "// CONTROLLED TEST DATA\n"
        "module transitive(input clk, input logic a, b);\n"
        "  sequence inner;\n    a ##1 b;\n  endsequence\n"
        "  sequence outer;\n    inner ##1 a;\n  endsequence\n"
        "  u_chain: assert property (@(posedge clk) outer);\nendmodule\n")
    body = sva_xfer.render(sva_xfer.Family(chain), "controlled")
    check("sequence inner" in body and "sequence outer" in body,
          "a transitive chain IS carried: both declarations travel")
    check(body.index("sequence inner") < body.index("u_chain:"),
          "and they are written before the assert that calls them")

    print("== J. the second crosscheck family, and the tick measured apart")
    families_seen = {row["case"] for row in semantics}
    check(len(families_seen) >= 2,
          "two crosscheck families are compared: %s" % sorted(families_seen))
    implication = [row for row in semantics
                   if row["case"] == "crosscheck.implication"]
    check(len(implication) >= 8,
          "the new one has at least eight properties: %d" % len(implication))
    shapes = " ".join(row["unit"] for row in implication)
    for shape in ("impl_now", "impl_1", "nonoverlap", "range", "disable"):
        check(shape in shapes,
              "  covering %s" % shape)
    check(all(row["check"] == "pass" for row in implication),
          "every one of its verdicts matches the hand verdict: %s"
          % collections.Counter(r["check"] for r in implication))

    ticks = cells(full, stage="5-tick")
    check(ticks, "the violation tick is a stage of its own: %d cells"
          % len(ticks))
    check(all(row.get("hand_tick") is not None for row in ticks),
          "each with the tick the corpus computed by hand before the run")
    check(all(row.get("ebmc_tick") is not None and
              row.get("veval_tick") is not None for row in ticks),
          "and the smallest refuting bound each side actually reached")
    agreeing = [row for row in ticks if row["check"] == "pass"]
    check(len(agreeing) >= 8,
          "%d of %d ticks agree three ways" % (len(agreeing), len(ticks)))
    disagreeing = [row for row in ticks if row["check"] == "fail"]
    check(len(disagreeing) == 1 and disagreeing[0]["unit"] == "bad_within",
          "and the one that does not is `bad_within': %s"
          % [(r["case"].split(".")[-1], r["unit"]) for r in disagreeing])
    row = disagreeing[0]
    three = [row["hand_tick"], row["ebmc_tick"], row["veval_tick"]]
    check(len(set(three)) == 3,
          "three different answers, pairwise: hand %s, ebmc %s, veval %s"
          % tuple(three))
    verdict_row = [r for r in semantics
                   if r["case"] == row["case"] and r["unit"] == row["unit"]][0]
    check(verdict_row["check"] == "pass",
          "while the VERDICT for the same property agrees -- a verdict and "
          "the cycle it settles at are two facts, and the table keeps them "
          "apart")
    check(any("within" in name for name in os.listdir(os.path.join(
              ROOT, "docs", "report", "evidence", "generation-baseline",
              "U3"))),
          "the minimal example is written out as a finding")

    print("== K. the types family, every shape with its source line")
    types_path = os.path.join(FAMILIES, "types.sv")
    check(os.path.exists(types_path), "test/tools/sva/types.sv is there")
    body = open(types_path).read()
    labels = re.findall(r"^\s*(t_\w+)\s*:\s*assert", body, re.M)
    check(len(labels) >= 8,
          "with at least eight shapes: %d" % len(labels))
    references = re.findall(r"SHAPE PROVENANCE: (\S+):(\d+)", body)
    check(len(references) >= 4,
          "and %d of them name a real boundary specification and line"
          % len(references))
    for where, line in references:
        target = os.path.join(ROOT, where)
        check(os.path.exists(target), "  %s exists" % where)
        text = open(target).read().splitlines()
        check(int(line) <= len(text),
              "  and has a line %s: %s" % (line, text[int(line) - 1].strip()[:60]))
    monitored = cells(full, case="types", stage="2-monitor")
    check(len(monitored) == len(labels),
          "the table measured every shape at stage 2: %d" % len(monitored))
    check(all(row["observed"] == "supported" for row in monitored),
          "and each converted: %s"
          % collections.Counter(r["observed"].split("(")[0]
                                for r in monitored))
    xfer_types = cells(full, case="types.xfer", stage="3-transport")
    check(xfer_types, "its transfer version was transported: %d cells"
          % len(xfer_types))
    landed = [row for row in xfer_types if row["observed"] == "supported"]
    check(landed and all(row["target_instance"] == "top.u_types"
                         for row in landed),
          "%d of them onto top.u_types" % len(landed))

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
