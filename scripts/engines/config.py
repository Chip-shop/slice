"""What (backend, method, solver, stage mode) this adapter actually runs.

SPEC-engine-adapeter-wave2 D3, closing review R5.

R5 was that `engine.method' was written into every Job and read by nobody:
`scripts/engines/sby.py' picked its engine from `engine.solver', so a Job
saying `method="abc pdr", solver=null' -- the shape checkpoint 1 ruled -- ran
`smtbmc boolector' and then wrote `abc pdr' into the solver field of the
result.  Here method decides which engine path runs, and solver is passed
only to the paths that take one.

THREE DIFFERENT FACTS, KEPT APART (spec 5):

    implemented   this adapter knows how to build the command
    installed     the program is actually on this machine
    exercised     this round ran it and has the output

Only the first decides acceptance.  Implemented but not installed is
`not-run' with the tool lookup recorded -- the request was fine, the machine
was not.  Not implemented is `unsupported'.  Neither is an execution failure,
and none of the three is a verdict.
"""

import os
import shutil
import sys

# --- sby -------------------------------------------------------------------
#
# `[engines] smtbmc <solver>' and `[engines] abc <mode>' are the two shapes
# the line has. abc pdr is an ENGINE, unbounded, and does not go through
# smtbmc at all -- which is why it takes no solver.
SBY_SMTBMC_SOLVERS = ("boolector", "yices", "bitwuzla", "z3", "cvc5")

SBY_METHODS = {
    "smtbmc": {"solvers": SBY_SMTBMC_SOLVERS, "modes": ("prove", "bmc"),
               "engines_line": "smtbmc %s"},
    "abc pdr": {"solvers": (None,), "modes": ("prove",),
                "engines_line": "abc pdr"},
}

# --- ebmc ------------------------------------------------------------------
#
# One ebmc process per rung ("已定的事" 6). The mode a rung asks for and the
# method have to agree: `--k-induction' answers an unbounded question and
# `--bound' answers a bounded one, and running one where the other was asked
# for would answer a question nobody put.
#
# `bdd' is here because S0(4) ran it and got `PROVED ... via=BDD' on a real
# unit corpus. `ic3' and `new-ic3' are NOT here: the same probe got no JSON
# and `no support for assumptions' from this binary, which is a fact about
# the program rather than about this adapter, and the reason says so.
EBMC_METHODS = {
    "k-induction": {"solvers": ("builtin", "boolector", "z3", "yices", "cvc4"),
                    "modes": ("prove",), "flags": ["--k-induction"],
                    "bounded": False},
    "bdd":         {"solvers": (None,), "modes": ("prove",),
                    "flags": ["--bdd"], "bounded": False},
    "bmc":         {"solvers": ("builtin", "boolector", "z3", "yices", "cvc4"),
                    "modes": ("bmc",), "flags": [], "bounded": True},
    "aig":         {"solvers": (None,), "modes": ("bmc",),
                    "flags": ["--aig"], "bounded": True},
}

# THE LOGICAL NAME IS NOT THE EXECUTABLE NAME (review R12). Both back ends
# shell out by name and both mean the same program by `yices': yosys-smtbmc
# runs `yices-smt2' (smtio.py) and HW-CBMC's Yices branch asks for
# `solver_binary_name("yices-smt2")'
# (third_party/hw-cbmc/lib/cbmc/src/solvers/smt2/smt2_dec.cpp:119-123).
# Probing for `yices' therefore answered a question neither engine asks: on a
# machine carrying only `yices-smt2' it reports `program-missing' for a
# configuration that would have run, and on one carrying only `yices' it
# passes the probe and then fails at run time.
#
# One map, used by every lookup. `builtin' names no executable at all.
SOLVER_EXECUTABLE = {
    "yices": "yices-smt2",
    "builtin": None,
}


def executable_for(solver):
    """The program a solver name actually starts, or None when it starts none."""
    if solver is None:
        return None
    return SOLVER_EXECUTABLE.get(solver, solver)


EBMC_SOLVER_FLAGS = {
    "builtin": [],                  # ebmc's own SAT back end
    "boolector": ["--boolector"],
    "z3": ["--z3"],
    "yices": ["--yices"],
    "cvc4": ["--cvc4"],
}

# Methods this adapter deliberately does not implement, and why. Kept as
# data so the reason in a Result is the reason in the table.
NOT_IMPLEMENTED = {
    ("ebmc", "ic3"): "the binary reports `no support for assumptions' and "
                     "writes no JSON on this corpus (report 0.4); every Job "
                     "here carries premises, so there is nothing to run",
    ("ebmc", "new-ic3"): "the binary reports `no support for assumptions' and "
                         "writes no JSON on this corpus (report 0.4)",
}


class Refusal(object):
    """Why a configuration will not run, and which kind of `will not'."""

    def __init__(self, outcome, code, text):
        self.outcome = outcome        # "unsupported" or "not-run"
        self.code = code
        self.text = text

    def as_tuple(self):
        return self.outcome, self.code, self.text


def _mode_of(rung):
    return rung[1]


def check_sby(engine):
    method, solver = engine["method"], engine["solver"]
    row = SBY_METHODS.get(method)
    if row is None:
        return Refusal("unsupported", "method-not-implemented",
                       "this adapter implements sby methods %s; the Job asks "
                       "for %r"
                       % (", ".join(sorted(SBY_METHODS)), method))
    if solver not in row["solvers"]:
        if solver is None:
            return Refusal("unsupported", "solver-required",
                           "sby method %r needs one of %s"
                           % (method, ", ".join(row["solvers"])))
        if row["solvers"] == (None,):
            return Refusal("unsupported", "solver-not-applicable",
                           "sby method %r drives its own engine and takes no "
                           "solver; the Job asks for %r. `abc pdr' is a "
                           "method, not a solver." % (method, solver))
        return Refusal("unsupported", "solver-not-implemented",
                       "sby method %r accepts %s; the Job asks for %r"
                       % (method, ", ".join(row["solvers"]), solver))
    for rung in engine["ladder"]:
        if _mode_of(rung) not in row["modes"]:
            return Refusal("unsupported", "mode-not-implemented",
                           "sby method %r runs %s rungs; rung %r asks for %r"
                           % (method, "/".join(row["modes"]), rung[0],
                              _mode_of(rung)))
    return None


def check_ebmc(engine):
    method, solver = engine["method"], engine["solver"]
    named = NOT_IMPLEMENTED.get(("ebmc", method))
    if named:
        return Refusal("unsupported", "method-not-available", named)
    row = EBMC_METHODS.get(method)
    if row is None:
        return Refusal("unsupported", "method-not-implemented",
                       "this adapter implements ebmc methods %s; the Job asks "
                       "for %r" % (", ".join(sorted(EBMC_METHODS)), method))
    if solver not in row["solvers"]:
        if row["solvers"] == (None,):
            return Refusal("unsupported", "solver-not-applicable",
                           "ebmc method %r takes no separate solver; the Job "
                           "asks for %r" % (method, solver))
        return Refusal("unsupported", "solver-not-implemented",
                       "ebmc method %r accepts %s; the Job asks for %r"
                       % (method, ", ".join(str(s) for s in row["solvers"]),
                          solver))
    for rung in engine["ladder"]:
        if _mode_of(rung) not in row["modes"]:
            return Refusal("unsupported", "mode-not-implemented",
                           "ebmc method %r answers %s rungs; rung %r asks for "
                           "%r. A bounded flag does not answer an unbounded "
                           "question." % (method, "/".join(row["modes"]),
                                          rung[0], _mode_of(rung)))
    return None


CHECKS = {"sby": check_sby, "ebmc": check_ebmc}


def check_combination(job):
    """Refusal or None. Acceptance is decided by what is IMPLEMENTED only."""
    engine = job["engine"]
    checker = CHECKS.get(engine["name"])
    if checker is None:
        return None               # `fake' exercises the driver, not a table
    return checker(engine)


# ---------------------------------------------------------------------------
# what is installed
# ---------------------------------------------------------------------------

def default_oss_bin():
    return os.environ.get("OSS_CAD_BIN",
                          os.path.expanduser("~/.local/oss-cad-suite/bin"))


def look_up(name, oss_bin=None):
    """Where a program is, on the same PATH the backend will use."""
    path = os.environ.get("PATH", "")
    if oss_bin:
        path = oss_bin + os.pathsep + path
    return shutil.which(name, path=path)


def tool_lookup(job, ebmc_binary=None):
    """{name: path or None} for everything this configuration needs."""
    engine = job["engine"]
    oss_bin = default_oss_bin()
    found = {}
    if engine["name"] == "fake":
        # The controlled backend runs a Python program of its own. It needs
        # no solver, and pretending it does would refuse every Job aimed at
        # it for the absence of a tool it never calls.
        found["python"] = sys.executable
    elif engine["name"] == "sby":
        found["sby"] = look_up("sby", oss_bin)
        found["yosys"] = look_up("yosys", oss_bin)
        if engine["method"] == "smtbmc":
            found["yosys-smtbmc"] = look_up("yosys-smtbmc", oss_bin)
            program = executable_for(engine["solver"])
            if program:
                found[program] = look_up(program, oss_bin)
    elif engine["name"] == "ebmc":
        found["ebmc"] = (ebmc_binary
                         if ebmc_binary and os.path.exists(ebmc_binary)
                         else None)
        program = executable_for(engine["solver"])
        if program:
            found[program] = look_up(program, oss_bin)
    found["/usr/bin/time"] = ("/usr/bin/time"
                              if os.path.exists("/usr/bin/time") else None)
    return found


def missing_programs(found):
    """IMPLEMENTED BUT NOT INSTALLED is not-run, not unsupported (spec 5)."""
    absent = sorted(name for name, path in found.items() if path is None)
    if not absent:
        return None
    return Refusal("not-run", "program-missing",
                   "this adapter implements the configuration; the machine "
                   "does not have %s. Nothing was run, and this is not a "
                   "statement about the property." % ", ".join(absent))


def effective_engine(job, found):
    """The configuration as it will actually be executed."""
    engine = job["engine"]
    effective = {"name": engine["name"], "method": engine["method"],
                 "solver": engine["solver"],
                 "ladder": [list(rung) for rung in engine["ladder"]],
                 "timeout_s": engine["timeout_s"],
                 "memory_gb": engine["memory_gb"]}
    if engine["name"] == "sby":
        row = SBY_METHODS.get(engine["method"])
        if row:
            effective["engines_line"] = (
                row["engines_line"] % engine["solver"]
                if "%s" in row["engines_line"] else row["engines_line"])
    elif engine["name"] == "ebmc":
        row = EBMC_METHODS.get(engine["method"])
        if row:
            effective["flags"] = list(row["flags"]) + list(
                EBMC_SOLVER_FLAGS.get(engine["solver"] or "builtin", []))
    effective["tool_paths"] = dict(found)
    return effective
