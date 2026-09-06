#!/usr/bin/env python3
"""Every way an attempt can end, in both backends -- A5, closing review R6.

R6: wave 1 attached `peak_memory' only on the path that got as far as parsing
the engine's JSON.  Timeout, no-output, corrupt-output, missing-target and
resource-cap failures came back with no limits and no peak, sometimes where
the `/usr/bin/time' file was already written and readable.  The claim that
"both backends now record the same thing" was true of the success path only.

Every case below asserts the SAME SHAPE: an outcome, a reason, the limits
that were actually imposed, a time-file reference, and either a measured peak
or a stated reason there is none.  A failure never writes 0 for a
measurement it did not make.

The misbehaving engines are shims at the protocol boundary, each labelled in
its own header as test data.  They are not hardware cases and they state
nothing about any design.

    python3 test/tools/adapter_endpath_check.py
"""

import json
import os
import stat
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from adapter_common import (EBMC, Report, adapt, generate,        # noqa: E402
                            retune, transport, VEVAL)

report = Report()
check = report.check

LABEL = ("# TEST DATA, NOT A HARDWARE CASE. adapter_endpath_check builds this\n"
         "# to make an engine misbehave in one specific way at the protocol\n"
         "# boundary. It runs no solver and states nothing about a design.\n")

# What a shimmed OSS CAD Suite bin needs to contain for the tool lookup to
# find a complete installation. Only `sby' is ever executed by these cases;
# the rest exist so that "the program is missing" is not what is under test.
STUBS = ("yosys", "yosys-smtbmc", "boolector", "yices-smt2", "bitwuzla",
         "z3", "cvc5")


def script(path, body):
    with open(path, "w") as handle:
        handle.write("#!/bin/sh\n" + LABEL + body)
    os.chmod(path, 0o755)
    return path


def shim_bin(work, name, sby_body):
    """A bin/ directory holding ONE misbehaving `sby' and inert stand-ins.

    Copies and fresh files only. A shim directory must never contain a link
    back into a real installation: writing through such a link destroys the
    tool it was meant to shadow.
    """
    directory = os.path.join(work, "bin-" + name)
    os.makedirs(directory, exist_ok=True)
    script(os.path.join(directory, "sby"), sby_body)
    for stub in STUBS:
        script(os.path.join(directory, stub), 'echo "%s 0.0-stub"\n' % stub)
    return directory


def shape(result, what, expect_outcome, launched=True):
    """The five fields every end path owes, whatever it ended as."""
    check(result["outcome"] == expect_outcome,
          "%s: outcome %s" % (what, expect_outcome))
    check(result["verdict"] is None or result["outcome"] == "completed",
          "%s: a verdict only under `completed'" % what)
    check(result["reason"]["code"] or result["verdict"],
          "%s: says what happened" % what)
    applied = result["limits"]["memory_bytes"]["applied"]
    check(bool(applied) and (applied.startswith("applied") if launched
                             else applied.startswith("not-applied")),
          "%s: the memory limit's actual state is recorded (%s)"
          % (what, applied[:44]))
    peak = result["resources"]["peak_memory"]
    check(peak["status"] and (peak["value_kb"] is None or
                              isinstance(peak["value_kb"], int)),
          "%s: peak is measured or the reason is stated (%s)"
          % (what, peak["status"][:52]))
    check(peak["value_kb"] != 0,
          "%s: an unmeasured peak is never 0" % what)
    if launched:
        check(peak["time_file"] is not None,
              "%s: and the time file it looked in is named" % what)
        check(result["toolchain"]["commands"],
              "%s: the command that ran is on the record" % what)
    check(result["timing"]["elapsed_s"] >= 0 and
          result["timing"]["cleanup"]["status"],
          "%s: elapsed and cleanup status are both there" % what)


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)
    if not os.path.exists(EBMC):
        raise SystemExit("no ebmc at %s -- this check drives the real second "
                         "backend" % EBMC)

    with tempfile.TemporaryDirectory() as work:
        out, log = transport(work, "sby", ["test/tools/sby_unit.sv",
                                           "test/tools/sby_unit_design.v"],
                             "sby_unit")
        jobs, _ = generate(work, "sby", out, log,
                           ["test/tools/sby_unit_design.v"],
                           ("--engine", "sby", "--timeout", "180",
                            "--whole-design", "sby_unit.u_dut"))
        base = jobs["p_clear_zeroes"]
        root = os.path.join(work, "root")

        print("== A. sby, the real path: success, timeout, memory")
        _, ok = adapt(retune(base, work, "sby-ok"), root)
        shape(ok, "sby success", "completed")
        check(ok["verdict"] == "proved" and
              ok["resources"]["peak_memory"]["status"] == "measured",
              "sby success: proved, with a measured peak")

        _, slow = adapt(retune(base, work, "sby-timeout", timeout_s=6.0,
                               ladder=[["r1", "bmc", 2000, None]]), root)
        shape(slow, "sby timeout", "completed")
        check(slow["verdict"] == "unknown" and
              slow["verdict_reason"] == "timeout",
              "sby timeout: completed/unknown with reason timeout, never an "
              "error and never a bounded-clean")

        _, tight = adapt(retune(base, work, "sby-memory", memory_gb=0.004), root)
        shape(tight, "sby memory", tight["outcome"])
        check(tight["outcome"] in ("error", "completed"),
              "sby under a 4 MiB address space ends as %s" % tight["outcome"])
        check(tight["limits"]["memory_bytes"]["requested"] == int(0.004 * 1024 ** 3),
              "and the cap it was given is recorded exactly")

        print("== B. sby, a helper whose engine misbehaves")
        cases = (
            ("no status file",
             'exit 0\n'),
            ("a status nobody can read",
             'for a in "$@"; do case "$a" in -d) next=1;; *) '
             'if [ "$next" = 1 ]; then d="$a"; next=0; fi;; esac; done\n'
             'mkdir -p "$d"; printf "%s\\n" "NOT-A-STATUS" > "$d/status"\n'
             'exit 0\n'),
            ("a non-zero exit and nothing else",
             'echo "the engine fell over" >&2\nexit 7\n'),
        )
        for what, body in cases:
            directory = shim_bin(work, what.replace(" ", "-")[:20], body)
            _, broken = adapt(
                retune(base, work, "shim-" + what.replace(" ", "-")[:16]),
                root, env={"OSS_CAD_BIN": directory})
            shape(broken, "sby with %s" % what, broken["outcome"])
            check(broken["outcome"] in ("error", "completed"),
                  "sby with %s: %s, never a proof" % (what, broken["outcome"]))
            check(broken["verdict"] not in ("proved", "refuted",
                                            "bounded-clean"),
                  "sby with %s: no verdict was invented from it" % what)

        print("== C. sby, a helper that cannot even be parsed")
        garbage = script(os.path.join(work, "garbage-python"),
                         'echo "\\x00 not a key-value block at all"\nexit 0\n')
        _, unreadable = adapt(retune(base, work, "sby-garbage"), root,
                              env={"PYTHON": garbage})
        shape(unreadable, "sby with an unreadable helper", "error",
              launched=True)
        check(unreadable["verdict"] is None,
              "an unparseable helper produces no verdict at all")

        print("== D. sby, a target that is not in the product")
        absent = json.loads(json.dumps(base))
        absent["target"]["label"] = "p_not_in_this_product"
        absent["target"]["sentence"] = "always (1)"
        path = retune(absent, work, "sby-absent")
        _, missing = adapt(path, root)
        check(missing["outcome"] in ("unsupported", "error"),
              "a target the product does not carry is %s, not a verdict"
              % missing["outcome"])
        check(missing["verdict"] is None, "with no verdict")

        print("== E. ebmc, the real path")
        dout, dlog = transport(work, "dis", ["test/tools/discharge_unit.sv"],
                               "discharge_unit")
        djobs, _ = generate(work, "dis", dout, dlog,
                            ["test/tools/discharge_unit.sv"],
                            ("--engine", "ebmc", "--timeout", "180",
                             "--whole-design", "discharge_unit.u_dut"))
        dbase = djobs["p_gnt_needs_req"]
        droot = os.path.join(work, "droot")
        _, eok = adapt(retune(dbase, work, "ebmc-ok", method="k-induction",
                              solver="builtin",
                              ladder=[["kind_d5", "prove", 5, None]]), droot)
        shape(eok, "ebmc success", "completed")
        check(eok["verdict"] == "proved" and
              eok["resources"]["peak_memory"]["status"] == "measured",
              "ebmc success: proved, with a measured peak")

        _, etight = adapt(retune(dbase, work, "ebmc-memory",
                                 method="k-induction", solver="builtin",
                                 memory_gb=0.004,
                                 ladder=[["kind_d5", "prove", 5, None]]),
                          droot)
        shape(etight, "ebmc memory", etight["outcome"])
        check(etight["verdict"] in (None, "unknown"),
              "an address-space failure is never a property result")

        print("== F. ebmc, a binary that misbehaves")
        shims = (
            ("no JSON at all", 'exit 0\n', ("error",)),
            ("JSON that is not JSON",
             'for a in "$@"; do if [ "$prev" = "--json-result" ]; then '
             'printf "{ not json" > "$a"; fi; prev="$a"; done\nexit 0\n',
             ("error",)),
            ("a result naming another property",
             'for a in "$@"; do if [ "$prev" = "--json-result" ]; then '
             'printf \'{"properties":[{"identifier":"x.y","status":"PROVED"}]}\' '
             '> "$a"; fi; prev="$a"; done\nexit 0\n', ("error",)),
            ("an exec that fails", 'exit 127\n', ("error",)),
        )
        for what, body, expected in shims:
            binary = script(os.path.join(work, "ebmc-" + what.replace(" ", "-")[:18]),
                            body)
            _, bad = adapt(retune(dbase, work,
                                  "ebmc-shim-" + what.replace(" ", "-")[:14],
                                  method="k-induction", solver="builtin",
                                  ladder=[["kind_d5", "prove", 5, None]]),
                           droot, env={"EBMC_BINARY": binary})
            shape(bad, "ebmc with %s" % what, bad["outcome"])
            check(bad["outcome"] in expected,
                  "ebmc with %s: %s" % (what, bad["outcome"]))
            check(bad["verdict"] is None,
                  "ebmc with %s: no verdict" % what)
            check(bad["raw"]["logs"],
                  "ebmc with %s: the log it wrote is referenced" % what)

        print("== G. the fake backend on the shared finalizer")
        fake_root = os.path.join(work, "fake")
        for mode, expected in (("bounded", "completed"), ("silent", "error"),
                               ("garbage", "error"), ("exit", "error"),
                               ("memory", "error"),
                               ("raise-after-launch", "error")):
            path = retune(base, work, "fake-" + mode, name="fake",
                          method="smtbmc", solver=mode,
                          memory_gb=0.05 if mode == "memory" else 32.0)
            _, faked = adapt(path, fake_root)
            shape(faked, "fake/%s" % mode, expected)
            if mode == "raise-after-launch":
                check(faked["reason"]["code"] == "backend-raised",
                      "a backend that raises after launching leaves a Result "
                      "with its command and logs, not a traceback")
                check(faked["toolchain"]["commands"] and faked["raw"]["logs"],
                      "and both are actually there")

        _, slept = adapt(retune(base, work, "fake-sleep", name="fake",
                                method="smtbmc", solver="sleep",
                                timeout_s=4.0,
                                ladder=[["r1", "prove", 5, 2.0]]), fake_root)
        shape(slept, "fake/sleep", "completed")
        check(slept["verdict"] == "unknown",
              "a fake engine that never answers is completed/unknown")
        reaped = slept["timing"]["cleanup"]["reaped"]
        check(reaped and all(record["survivors"] == [] for record in reaped),
              "and the shared reaper left nothing behind")

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
