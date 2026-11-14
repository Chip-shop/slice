"""What the wave 2 adapter checks all need: a corpus, a Job, an attempt.

Not a check.  Three of them (config, budget, end paths) drive the same real
unit corpora through the same real entry, and copying eighty lines of
subprocess plumbing into each would give three places for the plumbing to
drift.  The assertions stay in the checks; only the plumbing is here.
"""

import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import consflow_contract as contract          # noqa: E402

VEVAL = os.path.join(os.environ.get("CONSFLOW_BUILD_DIR", os.path.join(ROOT, "build")), "veval")
GENERATOR = os.path.join(ROOT, "scripts", "consflow_jobs.py")
ADAPTER = os.path.join(ROOT, "scripts", "engine_adapter.py")
EBMC = (os.environ.get("EBMC_BINARY") or shutil.which("ebmc") or "ebmc")


def transport(work, name, sources, top):
    out = os.path.join(work, name + "-out")
    log = os.path.join(work, name + "-log")
    done = subprocess.run(
        [VEVAL, "transport"] + [os.path.join(ROOT, s) for s in sources] +
        ["--top", top, "--out", out, "--log", log],
        capture_output=True, text=True, timeout=900, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d on %s:\n%s"
                         % (done.returncode, name, done.stderr[-4000:]))
    return out, log


def generate(work, name, out, log, design, extra=()):
    """Real Jobs from a real product. Returns {label: job}, and the directory."""
    jobs = os.path.join(work, name + "-jobs")
    done = subprocess.run(
        [sys.executable, GENERATOR, "--out", out, "--log", log,
         "--jobs", jobs]
        + [a for f in design for a in ("--design", os.path.join(ROOT, f))]
        + list(extra),
        capture_output=True, text=True, timeout=300, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("generator exited %d:\n%s"
                         % (done.returncode, done.stderr[-4000:]))
    index = json.load(open(os.path.join(jobs, "index.json")))
    loaded = {}
    for row in index["jobs"]:
        loaded[row["label"]] = json.load(open(os.path.join(jobs, row["file"])))
    return loaded, jobs


def retune(job, directory, tag, **engine):
    """A copy of a Job with a different engine block, re-fingerprinted.

    Changing the configuration means a NEW Job with a new content identity;
    there is no CLI override that would let a job_id describe a run it did
    not configure (spec 5).
    """
    other = json.loads(json.dumps(job))
    other["engine"].update(engine)
    other["job_id"] = contract.job_id(other)
    path = os.path.join(directory, tag + ".json")
    contract.atomic_write_json(path, other)
    return path


def adapt(job_path, out, env=None, timeout=900, expect_zero=True):
    """Run one attempt. Returns (completed process, Result or None)."""
    environment = dict(os.environ)
    environment.update(env or {})
    done = subprocess.run(
        [sys.executable, ADAPTER, "run", "--job", job_path, "--out", out],
        capture_output=True, text=True, timeout=timeout, cwd=ROOT,
        env=environment)
    if expect_zero and done.returncode != 0:
        raise SystemExit("adapter exited %d:\n%s\n%s"
                         % (done.returncode, done.stdout, done.stderr[-4000:]))
    result = None
    if done.stdout.strip():
        result = json.load(open(done.stdout.strip().split("\t")[-1]))
    return done, result


class Report(object):
    """One counter, one printer, one exit code."""

    def __init__(self):
        self.passes = 0
        self.failures = []

    def check(self, ok, what):
        if ok:
            self.passes += 1
            print("  ok   " + what)
        else:
            self.failures.append(what)
            print("  FAIL " + what)

    def finish(self):
        print("\n%d checks passed" % self.passes)
        if self.failures:
            print("%d FAILED:" % len(self.failures))
            for what in self.failures:
                print("  - " + what)
            return 1
        return 0
