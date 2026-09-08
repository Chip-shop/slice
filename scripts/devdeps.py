#!/usr/bin/env python3
"""The development-only dependencies: install them, and verify what is here.

`make test' does not need pyslang or sv-tests.  `make devcheck' does, and it
refuses to print a total when one of them is missing -- a support table with
a silently skipped column has reported a number about a run nobody made.

Two files, on purpose:

  test/devdeps.lock.json   WHAT was used: name, version or commit, source
                           URL, licence, and the selected file list. Version
                           controlled, because it is the identity of the
                           inputs a reader has to be able to reproduce.
  test/devdeps.env.json    WHERE it lives on this machine: paths and the
                           interpreter. Not version controlled. Moving to
                           another machine edits this file and nothing else.

    python3 scripts/devdeps.py verify [--evidence DIR]
    python3 scripts/devdeps.py install [--sv-tests DIR]

`verify' exits non-zero when any dependency is missing or does not match the
lock, and names which. With `--evidence' it also writes what it probed to
`<DIR>/env.json', so a report's numbers can be read back against the
installation that produced them.
"""

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
LOCK = os.path.join(ROOT, "test", "devdeps.lock.json")
ENV = os.path.join(ROOT, "test", "devdeps.env.json")


def load(path, what):
    if not os.path.exists(path):
        raise SystemExit("no %s at %s" % (what, path))
    with open(path) as handle:
        return json.load(handle)


def run(command, **kw):
    """A subprocess, with a program that is not there reported as a result.

    An environment file may name an interpreter this machine does not have.
    That is a state to report, and letting it raise would lose every other
    dependency's row with it (review R1).
    """
    try:
        return subprocess.run(command, capture_output=True, text=True, **kw)
    except (FileNotFoundError, PermissionError, NotADirectoryError) as failure:
        return subprocess.CompletedProcess(command, 127, "", str(failure))


def env_path(args=None):
    """The environment file to read. A caller may point somewhere else.

    The absence tests need a file of their own; overwriting the real one
    and putting it back leaves a forged file behind if the run is
    interrupted (review M4).
    """
    if args is not None and getattr(args, "env", None):
        return args.env
    return ENV


def isolation_flags():
    """The isolation THIS process was started under, passed to the probe.

    `python3 -s scripts/devdeps.py verify' has to see what `python3 -s' sees.
    Probing with a bare interpreter would report the user site-packages copy
    and call it present, which is the opposite of what the caller asked
    (SPEC-generation-baseline §7).
    """
    flags = []
    if getattr(sys.flags, "isolated", 0):
        flags.append("-I")
    elif getattr(sys.flags, "no_user_site", 0):
        flags.append("-s")
    if getattr(sys.flags, "no_site", 0):
        flags.append("-S")
    return flags


def pip_show(name, interpreter=None, environment=None):
    """`pip show', THROUGH THE SAME INTERPRETER that ran the import.

    Asking one interpreter to import and another to report the version can
    synthesise an `ok' out of two different installations (review R1).
    """
    done = run([interpreter or sys.executable, "-m", "pip", "show", name],
               env=environment)
    if done.returncode != 0:
        return None, done.stderr.strip() or done.stdout.strip()
    fields = {}
    for line in done.stdout.splitlines():
        if ": " in line:
            key, value = line.split(": ", 1)
            fields.setdefault(key.strip(), value.strip())
    return fields, done.stdout


def check_pip(entry, env):
    """One pip dependency: the RECORDED install, and the pinned version.

    The environment file names an interpreter and a directory. Both are
    load-bearing here, which is what "moving to another machine edits that
    file and nothing else" has to mean:

      * the probe runs the recorded interpreter with `-s' -- no user
        site-packages -- and `PYTHONPATH' set to the recorded directory, so
        the ONLY way the import can succeed is the installation the file
        names. A copy that happens to sit in a global tree cannot answer
        for one that was recorded somewhere else (review R1);
      * the module that answered has to live under that directory;
      * `pip show' runs through the same interpreter with the same
        environment, so the version reported belongs to the install that
        was imported.

    A caller that isolated ITSELF (`python3 -s' / `-I') is asking what is
    reachable with nothing added, so the recorded directory is not put back
    on the path -- that is the spec's way of hiding a dependency and it
    still works.
    """
    row = {"name": entry["name"], "kind": "pip", "want": entry["version"]}
    one = env or {}
    interpreter = one.get("interpreter") or sys.executable
    local = one.get("local_path")
    flags = isolation_flags()
    row["interpreter"] = interpreter
    row["local_path"] = local
    row["isolation"] = flags or None

    environment = dict(os.environ)
    environment.pop("PYTHONPATH", None)
    probe_flags = list(flags)
    if flags:
        row["bound_to_local_path"] = False
    elif local:
        environment["PYTHONPATH"] = os.path.expanduser(local)
        probe_flags = ["-s"]
        row["bound_to_local_path"] = True
    else:
        row["status"] = "missing"
        row["detail"] = ("the environment file names no local_path for %s, "
                         "so there is no recorded installation to check"
                         % entry["name"])
        return row

    probe = run([interpreter] + probe_flags + [
        "-c", "import %s; print(getattr(%s, '__file__', '?'))"
        % (entry["import_name"], entry["import_name"])], env=environment)
    if probe.returncode != 0:
        row["status"] = "missing"
        row["detail"] = (probe.stderr.strip().splitlines() or ["no output"])[-1]
        return row
    row["module_file"] = probe.stdout.strip()
    if flags:
        # Under the caller's own isolation the import is the whole answer.
        row["status"] = "ok"
        row["detail"] = "importable under %s" % " ".join(flags)
        return row

    wanted = os.path.realpath(os.path.expanduser(local))
    found = os.path.realpath(row["module_file"])
    if not found.startswith(wanted + os.sep):
        row["status"] = "mismatch"
        row["detail"] = ("the environment file records %s and the module "
                         "that answered is %s" % (wanted, found))
        return row

    fields, raw = pip_show(entry["name"], interpreter, environment)
    row["pip_show"] = raw
    if fields is None:
        row["status"] = "mismatch"
        row["detail"] = ("importable from the recorded path, and `pip show' "
                         "through the same interpreter does not describe it, "
                         "so the pinned version cannot be confirmed")
        return row
    row["have"] = fields.get("Version")
    row["location"] = fields.get("Location")
    if row["have"] != entry["version"]:
        row["status"] = "mismatch"
        row["detail"] = ("the lock pins %s and the recorded install reports %s"
                         % (entry["version"], row["have"]))
        return row
    if row["location"] and os.path.realpath(
            os.path.expanduser(row["location"])) != wanted:
        row["status"] = "mismatch"
        row["detail"] = ("`pip show' locates it at %s and the environment "
                         "file records %s" % (row["location"], wanted))
        return row
    row["status"] = "ok"
    return row


def check_git(entry, env):
    """One git dependency: is the tree there, and at the pinned commit."""
    row = {"name": entry["name"], "kind": "git", "want": entry["commit"]}
    local = (env or {}).get("local_path")
    row["local_path"] = local
    if not local:
        row["status"] = "missing"
        row["detail"] = ("the environment file names no local_path for %s"
                         % entry["name"])
        return row
    local = os.path.expanduser(local)
    if not os.path.isdir(local):
        row["status"] = "missing"
        row["detail"] = "no directory at %s" % local
        return row
    done = run(["git", "-C", local, "rev-parse", "HEAD"])
    if done.returncode != 0:
        row["status"] = "missing"
        row["detail"] = ("not a git tree: %s"
                         % (done.stderr.strip() or "git said nothing"))
        return row
    row["have"] = done.stdout.strip()
    if row["have"] != entry["commit"]:
        row["status"] = "mismatch"
        row["detail"] = ("the lock pins %s and this tree is at %s"
                         % (entry["commit"][:12], row["have"][:12]))
        return row
    # EVERY SELECTED FILE, not just the tree. A subset chosen at one commit
    # and read at another is a different set of inputs.
    missing = [item["file"] for item in entry.get("selected_files") or ()
               if not os.path.exists(os.path.join(local, item["file"]))]
    row["selected"] = len(entry.get("selected_files") or ())
    row["missing_files"] = missing
    if missing:
        row["status"] = "mismatch"
        row["detail"] = ("%d of %d selected files are not in this tree, "
                         "starting with %s"
                         % (len(missing), row["selected"], missing[0]))
        return row
    row["status"] = "ok"
    return row


def environment(lock, rows):
    return {
        "schema": "veval-devdeps-env-probe/1",
        "git_head": run(["git", "-C", ROOT, "rev-parse", "HEAD"]).stdout.strip(),
        "python": sys.version.split()[0],
        "interpreter": sys.executable,
        "lock": lock,
        "probed": rows,
    }


def verify(args):
    lock = load(LOCK, "lock file")
    where = env_path(args)
    env = {}
    if os.path.exists(where):
        env = {row["name"]: row for row in load(where, "environment file")
               .get("dependencies", [])}
    elif args.require_env:
        raise SystemExit(
            "no environment file at %s. It says where the dependencies live "
            "on THIS machine; the lock says what they are. Copy "
            "test/devdeps.env.example.json and edit the paths." % where)

    rows = []
    for entry in lock["dependencies"]:
        one = env.get(entry["name"])
        if entry["kind"] == "pip":
            rows.append(check_pip(entry, one))
        elif entry["kind"] == "git":
            rows.append(check_git(entry, one))
        else:
            rows.append({"name": entry["name"], "kind": entry["kind"],
                         "status": "mismatch",
                         "detail": "unknown kind %r" % entry["kind"]})

    for row in rows:
        print("%-12s %-10s %s"
              % (row["name"], row["status"], row.get("detail", "")))
    if args.evidence:
        os.makedirs(args.evidence, exist_ok=True)
        with open(os.path.join(args.evidence, "env.json"), "w") as handle:
            json.dump(environment(lock, rows), handle, indent=1)

    bad = [row for row in rows if row["status"] != "ok"]
    if bad:
        # NO TOTAL. A count over a set that skipped a dependency is a count
        # about a run nobody made.
        sys.stderr.write("MISSING or MISMATCHED: %s\n"
                         % ", ".join("%s (%s)" % (r["name"], r["status"])
                                     for r in bad))
        return 1
    print("\n%d development dependenc%s verified against the lock"
          % (len(rows), "y" if len(rows) == 1 else "ies"))
    return 0


def install(args, execute=None):
    """`execute' replaces the subprocess runner, for a controlled test."""
    """Put the pinned inputs somewhere of their own. Never the system tree.

    EVERY STEP'S EXIT CODE IS THE ANSWER. A `pip install' that could not
    reach the index, a `git fetch' that failed, a `checkout' that did not
    land: any of them and this exits non-zero and writes NO environment
    file. Reporting success and an install location for a tree that is not
    there leaves the caller to discover it in a later verify, which is the
    opposite of what an install entry is for (review B3).

    The environment file is written last and only once everything
    succeeded, through a temporary file and a rename, so an interrupted
    run cannot leave half of one behind.
    """
    lock = load(LOCK, "lock file")
    where = env_path(args)
    step = execute or run
    written, failures = [], []

    for entry in lock["dependencies"]:
        if entry["kind"] == "pip":
            target = args.pip_target or os.path.expanduser(
                "~/.local/veval-devdeps/%s" % entry["name"])
            done = step([sys.executable, "-m", "pip", "install", "--target",
                         target, "%s==%s" % (entry["name"], entry["version"])])
            if done.returncode != 0:
                failures.append("%s: pip install exited %d: %s"
                                % (entry["name"], done.returncode,
                                   (done.stderr or done.stdout).strip()
                                   .splitlines()[-1:] or ["no message"]))
                print("%-12s FAILED" % entry["name"])
                continue
            print("%-12s installed to %s" % (entry["name"], target))
            written.append({"name": entry["name"], "local_path": target,
                            "interpreter": sys.executable,
                            "recorded_by": "devdeps.py install"})
        elif entry["kind"] == "git":
            target = args.sv_tests or os.path.expanduser("~/.local/%s"
                                                         % entry["name"])
            steps = []
            if not os.path.isdir(os.path.join(target, ".git")):
                steps.append(["git", "clone", "--filter=blob:none",
                              "--no-checkout", entry["source_url"], target])
            steps.append(["git", "-C", target, "fetch", "--depth", "1",
                          "origin", entry["commit"]])
            steps.append(["git", "-C", target, "checkout", entry["commit"]])
            broke = None
            for one in steps:
                done = step(one)
                if done.returncode != 0:
                    broke = "%s exited %d: %s" % (
                        " ".join(one[:3]), done.returncode,
                        (done.stderr or done.stdout).strip().splitlines()[-1:]
                        or ["no message"])
                    break
            if broke:
                failures.append("%s: %s" % (entry["name"], broke))
                print("%-12s FAILED" % entry["name"])
                continue
            print("%-12s %s at %s"
                  % (entry["name"], entry["commit"][:12], target))
            written.append({"name": entry["name"], "local_path": target,
                            "recorded_by": "devdeps.py install"})

    if failures:
        sys.stderr.write("install FAILED, and no environment file was "
                         "written:\n  %s\n" % "\n  ".join(failures))
        return 1
    if os.path.exists(where):
        print("%s is already there; leaving it alone" % where)
        return 0
    temporary = where + ".partial"
    with open(temporary, "w") as handle:
        json.dump({"schema": "veval-devdeps-env/1",
                   "note": "where they live HERE; not version controlled",
                   "dependencies": written}, handle, indent=1)
    os.replace(temporary, where)
    print("wrote %s" % where)
    return 0


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("verify", help="is what the lock names actually here")
    check.add_argument("--evidence", metavar="DIR",
                       help="also write the probe to DIR/env.json")
    check.add_argument("--env", metavar="FILE",
                       help="read this environment file; the default is "
                            "test/devdeps.env.json")
    check.add_argument("--require-env", action="store_true",
                       help="fail when the environment file is absent, "
                            "the fallback is whatever is importable")
    setup = sub.add_parser("install", help="fetch the pinned inputs")
    setup.add_argument("--sv-tests", metavar="DIR")
    setup.add_argument("--pip-target", metavar="DIR")
    setup.add_argument("--env", metavar="FILE",
                       help="write this environment file; the default is "
                            "test/devdeps.env.json")
    args = parser.parse_args()
    return verify(args) if args.command == "verify" else install(args)


if __name__ == "__main__":
    sys.exit(main())
