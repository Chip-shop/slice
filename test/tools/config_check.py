#!/usr/bin/env python3
"""Known answers for THE SETTINGS FILE (`--config FILE'), SPEC-broadcast D1.

A campaign is reproduced from its settings, and settings spread over twenty
command-line flags are reproduced by copying a shell line -- which is how a
run ends up differing from the one it claims to repeat in a valve nobody
wrote down.  `--config FILE' is the alternative, and this suite pins the two
things that make it worth having:

  the file DECIDES         config wins over the flag, in every direction, and
                           the run says so per field in
                           `effective_config.json'.  A flag left over in a
                           driver script must not silently retune a run whose
                           settings file says otherwise.

  the file CHANGES NOTHING ELSE
                           the same corpus, transported once through flags
                           and once through a file that names the same
                           values, produces the same ledger key for key.  A
                           settings file that also moved a verdict would be a
                           second semantics, not a record.

and the third thing, which is what a settings file is FOR:

  ONE DEFAULT PER VALVE.  A field the file does not mention keeps whatever
  the flag, or the tool's own default, put there -- and the record says
  `default', because that is what decided it.  The rejected alternative was
  a second default for files (symeval off with no file, on with a file that
  does not mention it): it surprises anyone writing a minimal config, and it
  would make the effective record write `config' for a field the file never
  named, which is a false provenance in the one file whose job is
  provenance.  Production turns symeval on by SAYING SO, in
  config/production.toml.

and the fourth thing that makes it safe:

  an unreadable line STOPS THE RUN.  Unknown key, unknown table, wrong shape,
  a value outside its enumeration, the same key twice -- each exits non-zero
  naming the file and the line.  A setting silently ignored is a setting the
  reader believes took effect.

CORPORA
    test/tools/discharge_unit.sv          the design, transported only
    test/tools/config_unit.toml           every valve off its default
    test/tools/config_flagged_unit.toml   the same valves, other values, run
                                          against flags that disagree

No solver runs here: transport only, no `--prove', and `symeval = false' in
both files -- SPEC-broadcast §0 keeps this step to development and unit
corpora.

USAGE
-----
    python3 test/tools/config_check.py
    VEVAL=/path/to/veval python3 test/tools/config_check.py
"""

import json
import os
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))

CORPUS = os.path.join(ROOT, "test", "tools", "discharge_unit.sv")
TOP = "discharge_unit"
CONFIG = os.path.join(ROOT, "test", "tools", "config_unit.toml")
OVERRIDE = os.path.join(ROOT, "test", "tools", "config_flagged_unit.toml")

passes = 0
failures = []


def check(ok, what):
    global passes
    if ok:
        passes += 1
        print("  ok   " + what)
    else:
        failures.append(what)
        print("  FAIL " + what)


def transport(work, name, extra):
    """One transport-only run; returns (transport.json, effective_config.json)."""
    out = os.path.join(work, name + "-out")
    log = os.path.join(work, name + "-log")
    done = subprocess.run(
        [VEVAL, "transport", CORPUS, "--top", TOP, "--out", out, "--log", log]
        + extra,
        capture_output=True, text=True, timeout=600, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d on %s:\n%s"
                         % (done.returncode, name, done.stderr[-4000:]))
    with open(os.path.join(log, "transport.json")) as handle:
        ledger = json.load(handle)
    with open(os.path.join(log, "effective_config.json")) as handle:
        effective = json.load(handle)
    return ledger, effective


def refuses(work, name, extra, expect):
    """The tool must exit non-zero and say `expect'."""
    out = os.path.join(work, name + "-out")
    log = os.path.join(work, name + "-log")
    done = subprocess.run(
        [VEVAL, "transport", CORPUS, "--top", TOP, "--out", out, "--log", log]
        + extra,
        capture_output=True, text=True, timeout=600, cwd=ROOT)
    said = done.stderr + done.stdout
    check(done.returncode != 0 and expect in said,
          "%s -- exit %d, says %r"
          % (name, done.returncode, expect if expect in said
             else said.strip()[-160:]))


def bad(work, name, body, expect):
    path = os.path.join(work, name + ".toml")
    with open(path, "w") as handle:
        handle.write(body)
    refuses(work, name, ["--config", path], expect)


# ---------------------------------------------------------------------------
# A. the file decides, and the record says which field came from where
# ---------------------------------------------------------------------------


def decides(work):
    print("\n== A. config wins over the flag, per field")

    # Every flag here disagrees with every line of the file.
    _, viaConfig = transport(
        work, "override",
        ["--config", OVERRIDE, "--symeval", "--symeval-cone-cap", "9",
         "--symeval-timeout", "99", "--environment-profile", "isolation"])
    values = viaConfig["effective"]
    origin = viaConfig["from"]

    check(values["symeval"] is False and origin["symeval"] == "config",
          "--symeval asked for it and the file said false: effective false, "
          "from config")
    check(values["symeval_cone_cap"] == 4001 and
          origin["symeval_cone_cap"] == "config",
          "cone cap: flag 9, file 4001, effective %s"
          % values["symeval_cone_cap"])
    check(values["symeval_timeout"] == 3 and
          origin["symeval_timeout"] == "config",
          "timeout: flag 99, file 3, effective %s" % values["symeval_timeout"])
    check(values["environment_profile"] == "full" and
          origin["environment_profile"] == "config",
          "profile: flag isolation, file full, effective %s"
          % values["environment_profile"])

    # And the other direction: a field the file does not mention keeps what
    # the flag put there, and says so.
    _, viaFlag = transport(
        work, "flagsonly",
        ["--symeval-cone-cap", "137", "--symeval-timeout", "7.5",
         "--environment-profile", "isolation"])
    check(viaFlag["from"]["symeval_cone_cap"] == "flag" and
          viaFlag["from"]["symeval"] == "default",
          "with no file: a given flag reads `flag', an untouched valve reads "
          "`default'")
    check(viaFlag["config"] is None,
          "and `config' is null in the record, not an empty string")


# ---------------------------------------------------------------------------
# B. the file changes nothing but the record
# ---------------------------------------------------------------------------


def unchanged(work):
    print("\n== B. same values through a file and through flags: same ledger")

    viaFlagLedger, viaFlagRecord = transport(
        work, "b-flags",
        ["--no-symeval", "--symeval-cone-cap", "137",
         "--symeval-timeout", "7.5", "--environment-profile", "isolation"])
    viaFileLedger, viaFileRecord = transport(
        work, "b-file", ["--config", CONFIG])

    check(viaFlagLedger == viaFileLedger,
          "transport.json is equal key for key (%d records)"
          % len(viaFileLedger["transports"]))
    check(viaFlagRecord["effective"] == viaFileRecord["effective"],
          "and the effective values agree: %s" % viaFileRecord["effective"])
    check(viaFileRecord["config"]["path"].endswith("config_unit.toml") and
          len(viaFileRecord["config"]["sha256"]) == 64,
          "the record names the file and its SHA-256")
    check(viaFileRecord["argv"][:2] == [VEVAL, "transport"] and
          "--config" in viaFileRecord["argv"],
          "and keeps the command line verbatim")
    check(len(viaFileRecord["binary"]["sha256"]) == 64,
          "and the binary's SHA-256")


# ---------------------------------------------------------------------------
# C. engine: parsed, recorded, NOT applied
# ---------------------------------------------------------------------------


def engine(work):
    print("\n== C. [engine] is recorded and marked unapplied")

    _, record = transport(work, "c-engine", ["--config", CONFIG])
    block = record["engine"]
    check(block is not None and block["applied"] is False,
          "the record carries the engine block with applied: false")
    check(block["name"] == "k-induction" and block["timeout"] == 900 and
          block["memory"] == 190 and
          block["ladder"] == "prove:5,prove:10,bmc:25",
          "with the four fields as written: %s" % block)

    _, none = transport(work, "c-noengine", ["--config", OVERRIDE])
    check(none["engine"] is None,
          "a file with no [engine] records null, not an empty object")


# ---------------------------------------------------------------------------
# D. an unreadable line stops the run
# ---------------------------------------------------------------------------


def refusals(work):
    print("\n== D. every malformed line exits non-zero, naming file and line")

    bad(work, "unknown-key", "symeval = true\nsimeval = false\n",
        "unknown key `simeval'")
    bad(work, "unknown-table", "[solver]\nname = \"x\"\n",
        "unknown table [solver]")
    bad(work, "bad-bool", "symeval = yes\n",
        "symeval takes true or false")
    bad(work, "bad-number", "symeval_cone_cap = \"2000\"\n",
        "symeval_cone_cap takes a number")
    bad(work, "fractional-count", "symeval_cone_cap = 2000.5\n",
        "symeval_cone_cap takes a whole number")
    bad(work, "negative", "symeval_timeout = -1\n",
        "symeval_timeout cannot be negative")
    bad(work, "bad-enum", "environment_profile = \"none\"\n",
        "environment_profile must be full, isolation, or allowlist")
    bad(work, "unquoted-enum", "environment_profile = full\n",
        "environment_profile takes a quoted string")
    bad(work, "twice", "symeval = true\nsymeval = false\n",
        "symeval is set twice")
    bad(work, "no-equals", "symeval true\n", "expected `key = value'")
    bad(work, "no-value", "symeval =\n", "symeval has no value")
    bad(work, "unknown-engine-key", "[engine]\nbound = 10\n",
        "unknown key `engine.bound'")
    bad(work, "unterminated", "[engine\n", "unterminated table header")

    missing = os.path.join(work, "not-here.toml")
    refuses(work, "missing-file", ["--config", missing],
            "cannot read --config")

    # The line number is part of the contract: a reader gets sent to the line,
    # not to the file.
    path = os.path.join(work, "line.toml")
    with open(path, "w") as handle:
        handle.write("# a comment\n\nsymeval = true\nnonsense = 1\n")
    done = subprocess.run(
        [VEVAL, "transport", CORPUS, "--top", TOP,
         "--out", os.path.join(work, "line-out"),
         "--log", os.path.join(work, "line-log"), "--config", path],
        capture_output=True, text=True, timeout=600, cwd=ROOT)
    check(done.returncode != 0 and (path + ":4:") in done.stderr,
          "and it names the line: %s" % done.stderr.strip()[-120:])

    # `--config' belongs to transport, and a command with none of its valves
    # says so instead of accepting the flag and ignoring it.
    done = subprocess.run(
        [VEVAL, "sigma", CORPUS, "--top", TOP, "--config", CONFIG],
        capture_output=True, text=True, timeout=600, cwd=ROOT)
    check(done.returncode != 0 and "--config belongs to `transport'"
          in done.stderr,
          "`sigma --config' is refused, not silently ignored")


# ---------------------------------------------------------------------------
# E. comments and blanks are not values
# ---------------------------------------------------------------------------


def lexing(work):
    print("\n== E. comments, blanks and quoted `#'")

    path = os.path.join(work, "comments.toml")
    with open(path, "w") as handle:
        handle.write("\n# leading comment\n\n"
                     "symeval_cone_cap = 42   # trailing comment\n"
                     "\n[engine]\n"
                     "ladder = \"prove:5 # not a comment\"\n")
    _, record = transport(work, "e-comments", ["--config", path])
    check(record["effective"]["symeval_cone_cap"] == 42,
          "a trailing comment is dropped, the value is not")
    check(record["engine"]["ladder"] == "prove:5 # not a comment",
          "and a `#' inside quotes stays in the string")


def production(work):
    print("\n== F. one default per valve, and production says so (D2)")

    root = os.path.join(ROOT, "config", "production.toml")
    check(os.path.exists(root), "config/production.toml is in the tree")
    _, shipped = transport(work, "f-shipped", ["--config", root])
    check(shipped["effective"]["symeval"] is True and
          shipped["from"]["symeval"] == "config",
          "the shipped production settings turn symeval on by SAYING so, and "
          "the record credits the file")

    # ONE DEFAULT PER VALVE. A file that says nothing about symeval leaves it
    # where the tool's default put it, and the record says `default' --
    # writing `config' for a field the file never named would be a false
    # provenance in the one file whose job is provenance.
    quiet = os.path.join(work, "quiet.toml")
    with open(quiet, "w") as handle:
        handle.write("symeval_cone_cap = 2000\n")
    _, record = transport(work, "f-quiet", ["--config", quiet])
    check(record["effective"]["symeval"] is False,
          "a settings file that does not mention symeval leaves it off: one "
          "default per valve, and it is the tool's")
    check(record["from"]["symeval"] == "default" and
          record["from"]["symeval_cone_cap"] == "config",
          "and the record says `default' for the field the file is silent "
          "about and `config' for the one it names -- %s" % record["from"])

    # And with NO file at all the tool answers what it always answered.
    _, bare = transport(work, "f-bare", [])
    check(bare["effective"]["symeval"] is False and
          bare["from"]["symeval"] == "default",
          "with no settings file symeval stays off: every frozen ledger was "
          "produced that way, and a bare run must keep answering what it "
          "answered")
    check(bare["from"]["symeval"] == record["from"]["symeval"],
          "and a file that is silent about it reads the same as no file at "
          "all -- the file adds settings, it does not switch defaults")

    # A5's control arm: the file can still turn it off, explicitly.
    off = os.path.join(work, "off.toml")
    with open(off, "w") as handle:
        handle.write("symeval = false\n")
    _, control = transport(work, "f-off", ["--config", off])
    check(control["effective"]["symeval"] is False,
          "`symeval = false' in the file turns it off -- A5's control arm")


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    with tempfile.TemporaryDirectory() as work:
        decides(work)
        unchanged(work)
        engine(work)
        refusals(work)
        lexing(work)
        production(work)

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
