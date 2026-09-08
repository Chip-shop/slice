#!/usr/bin/env python3
"""The development dependencies are identified, located and checkable.

SPEC-generation-baseline A2.  Two files with two different jobs: the lock
says WHAT was used and is version controlled; the environment file says
WHERE it is on this machine and is not.  `verify' has to pass here, and it
has to FAIL -- naming which dependency -- when one is taken away.

Taking one away is done by isolation only: `python3 -s' for the interpreter,
a temporary environment file pointing somewhere that does not exist for the
tree.  Nothing is moved and nothing real is overwritten.

    python3 test/tools/devdeps_check.py
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

from adapter_common import Report            # noqa: E402

LOCK = os.path.join(ROOT, "test", "devdeps.lock.json")
ENV = os.path.join(ROOT, "test", "devdeps.env.json")
DEVDEPS = os.path.join(ROOT, "scripts", "devdeps.py")

report = Report()
check = report.check


def verify(*extra, **kw):
    flags = kw.pop("flags", [])
    return subprocess.run([sys.executable] + flags + [DEVDEPS, "verify"]
                          + list(extra), capture_output=True, text=True,
                          cwd=ROOT)


def with_env(document, work, name):
    """Write a controlled environment file OF ITS OWN.

    Overwriting the real one and putting it back leaves a forged file
    behind whenever a run is interrupted, and two runs at once would fight
    over it. `verify --env' reads whichever file it is given (review M4).
    """
    path = os.path.join(work, "%s.env.json" % name)
    with open(path, "w") as handle:
        json.dump(document, handle, indent=1)
    return path


def edited(real, name, **fields):
    document = json.loads(json.dumps(real))
    for row in document["dependencies"]:
        if row["name"] == name:
            for key, value in fields.items():
                if value is None:
                    row.pop(key, None)
                else:
                    row[key] = value
    return document


def main():
    print("== A. the lock says what, and only what")
    check(os.path.exists(LOCK), "test/devdeps.lock.json is there")
    lock = json.load(open(LOCK))
    names = {entry["name"] for entry in lock["dependencies"]}
    check(names == {"pyslang", "sv-tests"},
          "it names the two this task needs: %s" % sorted(names))
    for entry in lock["dependencies"]:
        for field in ("name", "kind", "source_url", "license", "why"):
            check(entry.get(field),
                  "%s states its %s" % (entry["name"], field))
        pin = entry.get("version") or entry.get("commit")
        check(pin, "%s is pinned: %s" % (entry["name"], pin))
    subset = next(e for e in lock["dependencies"]
                  if e["name"] == "sv-tests")["selected_files"]
    check(len(subset) >= 20,
          "the sv-tests subset is listed file by file: %d" % len(subset))
    check(all(row.get("file") and row.get("tags") for row in subset),
          "each with the path and the LRM tag the metadata gave it")
    check(any(row.get("should_fail_because") for row in subset),
          "and the subset includes negative tests, which are the ones a "
          "`correct rejection' is measured against: %d"
          % sum(1 for row in subset if row.get("should_fail_because")))

    print("== B. the environment file says where, and is not the lock")
    check(os.path.exists(ENV), "test/devdeps.env.json is there")
    env = json.load(open(ENV))
    located = {row["name"] for row in env["dependencies"]}
    check(located == names,
          "it locates every dependency the lock names: %s" % sorted(located))
    ignored = open(os.path.join(ROOT, ".gitignore")).read()
    check("test/devdeps.env.json" in ignored,
          "and .gitignore keeps it out of version control")
    tracked = subprocess.run(["git", "ls-files", "test/devdeps.env.json"],
                             capture_output=True, text=True, cwd=ROOT)
    check(not tracked.stdout.strip(),
          "git does not track it: %r" % tracked.stdout.strip())
    tracked_lock = subprocess.run(
        ["git", "ls-files", "test/devdeps.lock.json"],
        capture_output=True, text=True, cwd=ROOT).stdout.strip()
    check(tracked_lock == "test/devdeps.lock.json",
          "while the lock IS tracked: %r" % tracked_lock)

    print("== C. verify passes on this machine")
    done = verify()
    check(done.returncode == 0,
          "exit 0: %s" % done.stdout.strip().splitlines()[-1:])
    check("verified against the lock" in done.stdout,
          "and it says what it verified")

    print("== D. it writes what it probed, for a report to read back")
    with tempfile.TemporaryDirectory() as work:
        done = verify("--evidence", work)
        probe = json.load(open(os.path.join(work, "env.json")))
        check(probe["git_head"] and probe["interpreter"],
              "env.json carries the commit and the interpreter: %s"
              % probe["git_head"][:12])
        check(probe["lock"] == lock,
              "a copy of the lock it checked against")
        rows = {row["name"]: row for row in probe["probed"]}
        check(all(row["status"] == "ok" for row in rows.values()),
              "and one row per dependency with what was found: %s"
              % {k: v["status"] for k, v in rows.items()})
        check(rows["pyslang"].get("have") == "10.0.0" and
              rows["pyslang"].get("pip_show"),
              "the pip one keeps `pip show' verbatim, so the version is "
              "readable afterwards")
        check(rows["sv-tests"].get("have") ==
              next(e for e in lock["dependencies"]
                   if e["name"] == "sv-tests")["commit"],
              "and the git one keeps the commit it actually found")

    print("== E. an absent dependency FAILS, and is named")
    done = verify(flags=["-s"])
    check(done.returncode != 0,
          "`python3 -s' hides pyslang and verify exits %d" % done.returncode)
    check("pyslang" in done.stderr and "MISSING" in done.stderr,
          "naming it: %s" % done.stderr.strip().splitlines()[0])
    check("verified against the lock" not in done.stdout,
          "and printing no total, because the set was not checked")
    check("sv-tests     ok" in done.stdout,
          "the dependency that IS here still reports ok -- hiding one does "
          "not hide the others")

    done = verify(flags=["-I"])
    check(done.returncode != 0 and "pyslang" in done.stderr,
          "`python3 -I' does the same: %d" % done.returncode)

    print("== F. a controlled environment file, and the real one untouched")
    before = open(ENV, "rb").read()
    real = json.loads(before.decode())
    work = tempfile.mkdtemp(prefix="devdeps-check-")

    nowhere = with_env(edited(real, "sv-tests",
                              local_path="/tmp/no-such-sv-tests-at-all"),
                       work, "nowhere")
    done = verify("--env", nowhere, "--require-env")
    check(done.returncode != 0 and "sv-tests" in done.stderr,
          "an env file pointing nowhere: exit %d, named" % done.returncode)
    check("no directory at" in done.stdout,
          "with the reason: %s"
          % [l for l in done.stdout.splitlines() if "sv-tests" in l])
    check("pyslang      ok" in done.stdout, "and pyslang is still ok")

    wrong = with_env(edited(real, "sv-tests", local_path=ROOT), work, "wrong")
    done = verify("--env", wrong, "--require-env")
    check(done.returncode != 0 and "mismatch" in done.stdout,
          "a git tree at the WRONG commit is a mismatch, not ok: %s"
          % [l for l in done.stdout.splitlines() if "sv-tests" in l])

    print("== F2. the RECORDED pyslang install is what gets checked")
    empty = os.path.join(work, "recorded-but-empty")
    os.makedirs(empty, exist_ok=True)
    somewhere_else = with_env(edited(real, "pyslang", local_path=empty),
                              work, "elsewhere")
    done = verify("--env", somewhere_else, "--require-env")
    check(done.returncode != 0 and "pyslang" in done.stderr,
          "an env recording a path with no pyslang in it FAILS, even though "
          "a copy is importable from the global tree: exit %d"
          % done.returncode)
    check("No module named" in done.stdout,
          "  because the probe is bound to the recorded path: %s"
          % [l.strip() for l in done.stdout.splitlines() if "pyslang" in l])

    gone = with_env(edited(real, "pyslang",
                           interpreter="/usr/bin/python-does-not-exist"),
                    work, "gone")
    done = verify("--env", gone, "--require-env")
    check(done.returncode != 0 and "pyslang" in done.stdout,
          "an env recording an interpreter this machine does not have is "
          "reported, not a crash: %s"
          % [l.strip() for l in done.stdout.splitlines() if "pyslang" in l])
    check("sv-tests     ok" in done.stdout,
          "  and the other dependency still gets its row")

    nopath = with_env(edited(real, "pyslang", local_path=None), work, "nopath")
    done = verify("--env", nopath, "--require-env")
    check(done.returncode != 0 and "no local_path" in done.stdout,
          "an env that records no path at all is refused: %s"
          % [l.strip() for l in done.stdout.splitlines() if "pyslang" in l])

    done = verify("--env", os.path.join(work, "not-a-file.json"),
                  "--require-env")
    check(done.returncode != 0 and "environment file" in done.stderr,
          "and --require-env refuses to fall back to whatever is importable "
          "when there is no env file: %s"
          % done.stderr.strip().splitlines()[:1])

    probe = os.path.join(work, "probe")
    done = verify("--env", ENV, "--require-env", "--evidence", probe)
    written = json.load(open(os.path.join(probe, "env.json")))
    row = next(r for r in written["probed"] if r["name"] == "pyslang")
    check(row.get("bound_to_local_path") is True,
          "the probe records that it was bound to the recorded path")
    check(row["module_file"].startswith(
              os.path.realpath(os.path.expanduser(row["local_path"]))),
          "and that the module which answered lives under it: %s"
          % row["module_file"])
    check(row["interpreter"] == next(
              r["interpreter"] for r in real["dependencies"]
              if r["name"] == "pyslang"),
          "through the interpreter the env file names: %s"
          % row["interpreter"])

    check(open(ENV, "rb").read() == before,
          "and the real environment file is byte for byte what it was -- "
          "no test ever wrote to it")

    print("== G0. install fails loudly, and writes no env when it does")
    # A CONTROLLED FAILURE, offline. The runner is replaced, so pip's index,
    # DNS and retry policy are not part of this regression and `devcheck'
    # does not need the network to make it (review M2).
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import devdeps

    stage = tempfile.mkdtemp(prefix="devdeps-install-")

    class Ask(object):
        env = os.path.join(stage, "env.json")
        sv_tests = os.path.join(stage, "git")
        pip_target = os.path.join(stage, "pip")

    tried = []

    def refuse(command):
        tried.append(command)
        return subprocess.CompletedProcess(command, 1, "",
                                           "controlled failure")

    code = devdeps.install(Ask(), execute=refuse)
    check(code != 0, "every step failing: install returns %d" % code)
    check(not os.path.exists(Ask.env),
          "and no environment file was written -- a caller cannot be told "
          "where something is when it is not there")
    check(not os.path.exists(Ask.env + ".partial"),
          "not even a half-written one")
    check(any("pip" in " ".join(c) for c in tried) and
          any("git" in " ".join(c) for c in tried),
          "both kinds of dependency were attempted: %d command(s)"
          % len(tried))

    calls = {"n": 0}

    def one_bad(command):
        calls["n"] += 1
        # The pip step succeeds; the first git step does not.
        if "pip" in " ".join(command):
            return subprocess.CompletedProcess(command, 0, "", "")
        return subprocess.CompletedProcess(command, 128, "", "controlled")

    class Ask2(Ask):
        env = os.path.join(stage, "env2.json")

    code = devdeps.install(Ask2(), execute=one_bad)
    check(code != 0,
          "ONE step failing is enough: install returns %d" % code)
    check(not os.path.exists(Ask2.env),
          "and still writes no env, even though pip succeeded -- a partly "
          "installed set is not an installation")

    def succeed(command):
        return subprocess.CompletedProcess(command, 0, "", "")

    class Ask3(Ask):
        env = os.path.join(stage, "env3.json")

    code = devdeps.install(Ask3(), execute=succeed)
    check(code == 0 and os.path.exists(Ask3.env),
          "and when every step succeeds it writes one: %s" % code)
    written = json.load(open(Ask3.env))
    check({row["name"] for row in written["dependencies"]} == names,
          "naming every dependency: %s"
          % sorted(row["name"] for row in written["dependencies"]))
    check(not os.path.exists(Ask3.env + ".partial"),
          "and the temporary is gone -- it was renamed, not copied")

    print("== G. the default ctest set is untouched")
    listed = subprocess.run(["ctest", "--test-dir", os.path.join(ROOT, "build"),
                             "-N"], capture_output=True, text=True, cwd=ROOT)
    tests = [line.split(": ", 1)[1].strip()
             for line in listed.stdout.splitlines() if "Test #" in line]
    check(tests == ["connection_map", "property_transport", "free_dont_care",
                    "monitor_proof", "premise_validation"],
          "the five S0(8) recorded, in order: %s" % tests)
    makefile = open(os.path.join(ROOT, "Makefile")).read()
    body = makefile.split("\ntest:", 1)[1].split("\n\n", 1)[0]
    check(body.count("python3") == 22,
          "and `make test' still runs its 22 python checks: %d"
          % body.count("python3"))
    check("devcheck" in makefile,
          "while `devcheck' is a target of its own")

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
