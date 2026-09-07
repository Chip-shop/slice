#!/usr/bin/env python3
"""The configuration decides the execution -- A3, closing review R5.

R5: `engine.method' was written into every wave 1 Job and read by nobody.
The sby backend picked its engine out of `engine.solver', so the Job shape
checkpoint 1 ruled -- `method="abc pdr", solver=null' -- ran `smtbmc
boolector' and reported `abc pdr' as its solver.  Every positive case here
runs a REAL engine and reads the command, the generated .sby and the engine's
own log back; a table that agreed with itself would prove nothing.

    python3 test/tools/adapter_config_check.py
"""

import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from adapter_common import (EBMC, ROOT, Report, adapt, generate,  # noqa: E402
                            retune, transport, VEVAL)

report = Report()
check = report.check


def sby_file(result, stage):
    directory = os.path.join(result["attempt_dir"], "engine")
    path = os.path.join(directory, stage + ".sby")
    return open(path).read() if os.path.exists(path) else ""


def stage_log(result, stage):
    path = os.path.join(result["attempt_dir"], "engine", stage + ".stdout")
    return open(path, errors="replace").read() if os.path.exists(path) else ""


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    if not os.path.exists(EBMC):
        raise SystemExit(
            "no ebmc at %s -- this check drives the REAL second backend and "
            "will not report a pass for one nobody ran" % EBMC)

    with tempfile.TemporaryDirectory() as work:
        out, log = transport(work, "sby", ["test/tools/sby_unit.sv",
                                           "test/tools/sby_unit_design.v"],
                             "sby_unit")
        jobs, jobs_dir = generate(
            work, "sby", out, log, ["test/tools/sby_unit_design.v"],
            ("--engine", "sby", "--timeout", "180",
             "--whole-design", "sby_unit.u_dut"))
        base = jobs["p_clear_zeroes"]
        root = os.path.join(work, "root")

        print("== A. sby, method smtbmc: the solver that was named is the one that ran")
        path = retune(base, work, "smtbmc", method="smtbmc", solver="boolector")
        _, smtbmc = adapt(path, root)
        check(smtbmc["outcome"] == "completed" and smtbmc["verdict"] == "proved",
              "smtbmc boolector proves the real property")
        check(smtbmc["config"]["effective"]["engines_line"] == "smtbmc boolector",
              "the effective configuration names the engine line it built")
        check("[engines]\nsmtbmc boolector" in sby_file(smtbmc, "prove_d5"),
              "and the .sby that was actually written carries it")
        check(smtbmc["config"]["requested"]["method"] == "smtbmc" and
              smtbmc["config"]["effective"]["solver"] == "boolector",
              "requested and effective method/solver are both recorded")
        check(smtbmc["evidence"]["method_token"] == "temporal-induction",
              "the method in the evidence is the audited token the log "
              "supports")

        print("== B. sby, method `abc pdr', solver null -- the case R5 is about")
        path = retune(base, work, "pdr", method="abc pdr", solver=None)
        _, pdr = adapt(path, root)
        check(pdr["outcome"] == "completed" and pdr["verdict"] == "proved",
              "abc pdr proves the same property")
        check(pdr["config"]["effective"]["engines_line"] == "abc pdr",
              "the effective engine line is `abc pdr'")
        check("[engines]\nabc pdr" in sby_file(pdr, "prove_d5"),
              "the .sby says `abc pdr', NOT `smtbmc boolector' (R5)")
        check(pdr["config"]["effective"]["solver"] is None and
              pdr["config"]["requested"]["solver"] is None,
              "the solver field stays null: `abc pdr' is a method, not a solver")
        check("abc" in stage_log(pdr, "prove_d5"),
              "and sby's own log shows the abc engine running")
        check(pdr["evidence"]["method_token"] == "pdr",
              "the evidence calls it pdr, never temporal-induction")
        check(pdr["timing"]["stages"][0]["engines"] == "abc pdr",
              "the stage record carries the engine that ran")

        print("== C. sby: the combinations this adapter refuses")
        for name, engine, code in (
                ("method null-ish, solver `abc pdr'",
                 {"method": "smtbmc", "solver": "abc pdr"},
                 "solver-not-implemented"),
                ("`abc pdr' with a solver",
                 {"method": "abc pdr", "solver": "boolector"},
                 "solver-not-applicable"),
                ("`abc pdr' on a bmc rung",
                 {"method": "abc pdr", "solver": None,
                  "ladder": [["b", "bmc", 5, None]]},
                 "mode-not-implemented"),
                ("a method this adapter does not implement",
                 {"method": "smtbmc-lite", "solver": "boolector"},
                 "method-not-implemented"),
        ):
            path = retune(base, work, name.replace(" ", "_")[:24], **engine)
            done, refused = adapt(path, root)
            check(refused["outcome"] == "unsupported" and
                  refused["verdict"] is None,
                  "%s: unsupported, no verdict" % name)
            check(refused["reason"]["code"] == code,
                  "%s: reason %s" % (name, code))
            check(refused["toolchain"]["commands"] == [],
                  "%s: no engine was started" % name)

        print("== D. implemented but not installed is not-run, not unsupported")
        path = retune(base, work, "yices", method="smtbmc", solver="yices")
        empty = os.path.join(work, "no-tools")
        os.makedirs(empty, exist_ok=True)
        _, missing = adapt(path, root,
                           env={"OSS_CAD_BIN": empty, "PATH": empty})
        check(missing["outcome"] == "not-run" and missing["verdict"] is None,
              "a configuration whose programs are absent is not-run")
        check(missing["reason"]["code"] == "program-missing",
              "with reason program-missing")
        check(any(value is None
                  for value in missing["toolchain"]["paths"].values()),
              "and the tool lookup that found nothing is in the Result")
        check(missing["toolchain"]["commands"] == [],
              "nothing was launched")

        print("== E. ebmc: the built-in solver and a real external one")
        dout, dlog = transport(work, "dis", ["test/tools/discharge_unit.sv"],
                               "discharge_unit")
        djobs, djobs_dir = generate(
            work, "dis", dout, dlog, ["test/tools/discharge_unit.sv"],
            ("--engine", "ebmc", "--timeout", "180",
             "--whole-design", "discharge_unit.u_dut"))
        dbase = djobs["p_gnt_needs_req"]
        droot = os.path.join(work, "droot")

        path = retune(dbase, work, "ebmc-builtin", method="k-induction",
                      solver="builtin", ladder=[["kind_d5", "prove", 5, None]])
        _, builtin = adapt(path, droot)
        check(builtin["outcome"] == "completed" and
              builtin["verdict"] == "proved",
              "ebmc proves it with its built-in SAT solver")
        check("--k-induction" in builtin["toolchain"]["commands"][0],
              "the command carries --k-induction")
        check(not any(flag in builtin["toolchain"]["commands"][0]
                      for flag in ("--boolector", "--z3", "--yices", "--cvc4")),
              "and no external solver flag, because none was asked for")

        path = retune(dbase, work, "ebmc-z3", method="k-induction", solver="z3",
                      ladder=[["kind_d5", "prove", 5, None]])
        _, external = adapt(path, droot)
        check("--z3" in external["toolchain"]["commands"][0],
              "asking for z3 puts --z3 on the command line")
        check(external["config"]["effective"]["solver"] == "z3",
              "and the effective solver is z3, not a substitution")
        check(external["outcome"] in ("completed", "error", "not-run"),
              "the external solver run reports an outcome, whatever it is: %s"
              % external["outcome"])

        print("== F. ebmc: mode and method have to agree")
        for name, engine, code in (
                ("k-induction on a bmc rung",
                 {"method": "k-induction", "solver": "builtin",
                  "ladder": [["b", "bmc", 5, None]]}, "mode-not-implemented"),
                ("aig with a solver",
                 {"method": "aig", "solver": "z3",
                  "ladder": [["b", "bmc", 5, None]]},
                 "solver-not-applicable"),
                ("ic3, which this binary cannot do",
                 {"method": "ic3", "solver": None,
                  "ladder": [["p", "prove", 5, None]]},
                 "method-not-available"),
        ):
            path = retune(dbase, work, "ebmc_" + name.replace(" ", "_")[:20],
                          **engine)
            _, refused = adapt(path, droot)
            check(refused["outcome"] == "unsupported",
                  "ebmc, %s: unsupported" % name)
            check(refused["reason"]["code"] == code,
                  "ebmc, %s: reason %s" % (name, code))
        check("no support for assumptions" in
              (json.dumps(refused["reason"]["text"])),
              "and the ic3 reason names the binary's own message, not "
              "`this adapter has not got round to it'")

        print("== G2. a solver's logical name is not its executable (R12)")
        # Both back ends mean `yices-smt2' by `yices': yosys-smtbmc runs it
        # (smtio.py) and HW-CBMC asks for solver_binary_name("yices-smt2")
        # (smt2_dec.cpp:119-123). Probing for `yices' therefore answered a
        # question neither engine asks.
        import shutil as _shutil
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from engines import config as engine_config
        check(engine_config.executable_for("yices") == "yices-smt2",
              "`yices' names the program `yices-smt2'")
        check(engine_config.executable_for("z3") == "z3" and
              engine_config.executable_for("builtin") is None,
              "a name with no mapping is itself, and `builtin' names none")

        def bin_dir(name, programs):
            """A PATH with exactly these programs in it. Fresh files only."""
            directory = os.path.join(work, "bin-" + name)
            os.makedirs(directory, exist_ok=True)
            for program in programs:
                full = os.path.join(directory, program)
                with open(full, "w") as handle:
                    handle.write("#!/bin/sh\n"
                                 "# TEST DATA, NOT A HARDWARE CASE: a stand-in "
                                 "so that a tool lookup finds this name.\n"
                                 'echo "%s 0.0-stub"\n' % program)
                os.chmod(full, 0o755)
            return directory

        real = engine_config.default_oss_bin()
        only_smt2 = bin_dir("only-smt2", ["ebmc-unused"])
        _shutil.copyfile(os.path.join(real, "yices-smt2"),
                         os.path.join(only_smt2, "yices-smt2"))
        os.chmod(os.path.join(only_smt2, "yices-smt2"), 0o755)
        only_plain = bin_dir("only-plain", ["yices"])

        path = retune(dbase, work, "ebmc-yices", method="k-induction",
                      solver="yices", ladder=[["kind_d5", "prove", 5, None]])
        _, present = adapt(path, droot,
                           env={"OSS_CAD_BIN": only_smt2,
                                "PATH": only_smt2 + os.pathsep
                                        + os.environ["PATH"]})
        check(present["outcome"] != "not-run",
              "with only `yices-smt2' on PATH the configuration is NOT "
              "reported missing: %s/%s"
              % (present["outcome"], present["reason"]["code"]))
        check("--yices" in (present["toolchain"]["commands"] or [[]])[0],
              "it launches, with --yices on the command line")

        _, absent = adapt(path, droot,
                          env={"OSS_CAD_BIN": only_plain,
                               "PATH": only_plain})
        check(absent["outcome"] == "not-run" and
              absent["reason"]["code"] == "program-missing",
              "with only a program called `yices' the lookup is honest: "
              "not-run/program-missing (%s/%s)"
              % (absent["outcome"], absent["reason"]["code"]))
        check("yices-smt2" in (absent["reason"]["text"] or ""),
              "and it names the program that is actually missing: %r"
              % (absent["reason"]["text"] or "")[:80])
        check(absent["toolchain"]["commands"] == [],
              "nothing was launched")
        check("yices-smt2" in absent["toolchain"]["paths"],
              "the tool lookup recorded is of the real executable name: %s"
              % sorted(absent["toolchain"]["paths"]))

        path = retune(base, work, "sby-yices", method="smtbmc", solver="yices")
        _, sby_absent = adapt(path, root,
                              env={"OSS_CAD_BIN": only_plain,
                                   "PATH": only_plain})
        check("yices-smt2" in sby_absent["toolchain"]["paths"],
              "sby's lookup uses the same map, so the two back ends cannot "
              "disagree about what `yices' is: %s"
              % sorted(sby_absent["toolchain"]["paths"]))

        print("== G. bdd, which S0 ran and got a proof from")
        path = retune(dbase, work, "ebmc-bdd", method="bdd", solver=None,
                      ladder=[["bdd_d5", "prove", 5, None]])
        _, bdd = adapt(path, droot)
        check("--bdd" in bdd["toolchain"]["commands"][0],
              "the bdd rung runs --bdd")
        check(bdd["outcome"] == "completed" and bdd["verdict"] == "proved",
              "and it proves the property on this corpus")
        check((bdd["evidence"]["method_token"] or "").upper() == "BDD",
              "with BDD as the method, from ebmc's own proof_via")

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
