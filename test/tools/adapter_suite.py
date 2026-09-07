#!/usr/bin/env python3
"""Run every adapter check, in order, and save what each one said.

The single entry point an integrator calls.  It PROBES FIRST: if sby, yosys,
ebmc or /usr/bin/time is missing it names what is missing, exits non-zero and
prints no total.  A suite that skips a backend and then reports a number has
reported a number about a run nobody made.

    python3 test/tools/adapter_suite.py [--evidence DIR]

With `--evidence' each check's stdout, stderr and exit code are written under
that directory, together with an `env.json' naming the tools, their versions,
their hashes and the commit -- which is what makes the counts in the report
re-readable rather than remembered.
"""

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from engines import config as engine_config      # noqa: E402
from engines import ebmc as ebmc_backend         # noqa: E402

# In dependency order: the contract before the things built on it, the
# grammar before the regressions that read its words.
CHECKS = (
    "adapter_contract_check",
    "adapter_config_check",
    "adapter_budget_check",
    "adapter_endpath_check",
    "adapter_map_check",
    "adapter_trace_check",
    "jobs_check",
    "adapter_sby_check",
    "adapter_ebmc_check",
    "adapter_failure_check",
    "adapter_parity_check",
)

# The helper's own regression. It is NOT an adapter check and its count is
# not added to the adapter total, but this round changed sby_engine.py's
# timing and cancellation, so the compatibility evidence has to be SAVED
# rather than quoted (review M2).
HELPER_CHECKS = ("sby_check",)


def sha256(path):
    if not path or not os.path.exists(path):
        return None
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def version(command):
    try:
        done = subprocess.run(command, capture_output=True, text=True,
                              timeout=60)
        return (done.stdout or done.stderr).strip().splitlines()[0]
    except Exception as failure:                       # noqa: BLE001
        return "unavailable: %s" % failure


def probe():
    """(found, missing). Every program any check in this suite needs."""
    oss = engine_config.default_oss_bin()
    found = {name: engine_config.look_up(name, oss)
             for name in ("sby", "yosys", "yosys-smtbmc", "boolector",
                          "yices-smt2", "z3")}
    found["/usr/bin/time"] = ("/usr/bin/time"
                              if os.path.exists("/usr/bin/time") else None)
    found["ebmc"] = (ebmc_backend.BINARY
                     if os.path.exists(ebmc_backend.BINARY) else None)
    found["veval"] = (os.path.join(ROOT, "build", "veval")
                      if os.path.exists(os.path.join(ROOT, "build", "veval"))
                      else None)
    return found, sorted(name for name, path in found.items() if path is None)


def environment(found):
    oss = engine_config.default_oss_bin()
    return {
        "git_head": version(["git", "rev-parse", "HEAD"]),
        "python": sys.version.split()[0],
        "oss_cad_bin": oss,
        "paths": found,
        "versions": {
            "sby": version([found["sby"], "--version"]) if found["sby"] else None,
            "yosys": version([found["yosys"], "-V"]) if found["yosys"] else None,
            "boolector": (version([found["boolector"], "--version"])
                          if found["boolector"] else None),
            "ebmc": (version([found["ebmc"], "--version"])
                     if found["ebmc"] else None),
        },
        "sha256": {"veval": sha256(found["veval"]),
                   "ebmc": sha256(found["ebmc"])},
    }


def counted(text):
    """The number a check reported, or None when it reported none."""
    for line in reversed(text.splitlines()):
        if "checks passed" in line or "checks as expected" in line:
            for word in line.split():
                if word.isdigit():
                    return int(word)
    return None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--evidence", metavar="DIR",
                        help="where each check's stdout, stderr and env.json go")
    parser.add_argument("--only", action="append", default=[],
                        help="run just this check (repeatable)")
    args = parser.parse_args()

    found, missing = probe()
    if missing:
        sys.stderr.write(
            "MISSING: %s\n"
            "This suite drives the real backends. It will not print a total "
            "for a run that skipped one of them.\n" % ", ".join(missing))
        return 2

    if args.evidence:
        os.makedirs(args.evidence, exist_ok=True)
        with open(os.path.join(args.evidence, "env.json"), "w") as handle:
            json.dump(environment(found), handle, indent=1)

    wanted = args.only or list(CHECKS)
    rows, failed = [], []
    for name in wanted:
        started = time.monotonic()
        done = subprocess.run([sys.executable,
                               os.path.join(HERE, name + ".py")],
                              capture_output=True, text=True, cwd=ROOT)
        elapsed = round(time.monotonic() - started, 1)
        number = counted(done.stdout)
        rows.append((name, done.returncode, number, elapsed))
        if args.evidence:
            for suffix, text in (("stdout", done.stdout), ("stderr", done.stderr)):
                with open(os.path.join(args.evidence,
                                       "%s.%s" % (name, suffix)), "w") as handle:
                    handle.write(text)
        if done.returncode != 0:
            failed.append(name)
        print("%-26s exit %d  %s checks  %6.1fs"
              % (name, done.returncode,
                 "%4d" % number if number is not None else "   ?", elapsed))

    total = sum(number for _, _, number, _ in rows if number)
    print("\n%d check(s) run, %d total assertions" % (len(rows), total))

    helper = []
    if not args.only:
        for name in HELPER_CHECKS:
            started = time.monotonic()
            done = subprocess.run([sys.executable,
                                   os.path.join(HERE, name + ".py")],
                                  capture_output=True, text=True, cwd=ROOT)
            elapsed = round(time.monotonic() - started, 1)
            number = counted(done.stdout)
            helper.append((name, done.returncode, number, elapsed))
            if args.evidence:
                for suffix, text in (("stdout", done.stdout),
                                     ("stderr", done.stderr)):
                    with open(os.path.join(args.evidence, "%s.%s"
                                           % (name, suffix)), "w") as handle:
                        handle.write(text)
            if done.returncode != 0:
                failed.append(name)
            print("%-26s exit %d  %s checks  %6.1fs  (helper regression, not "
                  "in the adapter total)"
                  % (name, done.returncode,
                     "%4d" % number if number is not None else "   ?", elapsed))

    if failed:
        print("FAILED: %s" % ", ".join(failed))
        return 1
    if args.evidence:
        with open(os.path.join(args.evidence, "suite.json"), "w") as handle:
            json.dump({"checks": [{"name": n, "exit": e, "checks": c,
                                   "seconds": s} for n, e, c, s in rows],
                       "helper": [{"name": n, "exit": e, "checks": c,
                                   "seconds": s} for n, e, c, s in helper],
                       "total": total}, handle, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
