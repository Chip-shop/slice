#!/usr/bin/env python3
"""Run the experiments once, and never take the host down doing it.

Three things went wrong often enough today to be worth a program.

**The same run, repeated.** The chip transport was run six times over one
afternoon: three because an include path was missing, twice because the
netlist had been regenerated underneath it, once because a timeout differed.
Only two of those were real changes. Here every stage is keyed by a hash of
everything that can change its answer -- the input files' CONTENTS, the
command line, and the veval binary -- and a directory that already carries a
`done` marker is skipped. Editing a specification therefore re-runs exactly
what depends on it and nothing else, and re-running after no change costs a
few milliseconds of hashing.

**Results in a scratch directory.** Fourteen gigabytes of netlists, transport
output and manifests lived in a session-scoped temporary directory, so
"reproduce the frozen run" meant "hope nobody cleaned /tmp". Runs now land
under a durable root, one directory per stage per key, with the inputs'
hashes recorded beside them. The default is ../eval/stages beside this checkout;
VEVAL_RUNS retains an explicit output-root override.

**Parallelism by core count.** Sixty-four cores idle is not permission to
start ten jobs: one entailment attempt on `vector_machine` peaks at 110 GB,
and ten of those exhausted 250 GB of RAM, drove 82 GB into swap, and made the
machine unusable for its owner. Memory is the scarce resource and it is not
knowable in advance for a given attempt, so every job here DECLARES a
reservation, the scheduler admits jobs only while the reservations fit a
budget, and -- this is the part that makes it safe rather than optimistic --
each child gets `RLIMIT_AS` set to its own reservation. A job that exceeds
what it declared dies alone with a recorded verdict instead of taking its
neighbours and the host with it.

  scripts/run.py status                 what exists, what is stale
  scripts/run.py plena transport        build what is missing, skip the rest
  scripts/run.py plena entailment -n    show the plan without running it
  scripts/run.py --budget 120 all
"""
import argparse
import concurrent.futures as futures
import hashlib
import json
import os
import resource
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUNS = os.environ.get("VEVAL_RUNS", os.path.join(os.path.dirname(ROOT), "eval", "stages"))
VEVAL = os.path.join(ROOT, "build/veval")

GB = 1024 ** 3

# What a stage is allowed to take, in gigabytes.
#
# These are declarations, not measurements, and the cap is what makes them
# safe to be wrong about: an attempt that wants more is killed and recorded
# rather than being allowed to compete for the host's memory. The numbers come
# from 713 measured attempts -- p50 10.5 GB, p90 48 GB, and a tail at 110-160
# GB concentrated in whole-chip checks and the widest datapath modules.
RESERVE = {
    "netlist": 8,
    # Text over a netlist: a second of work and a few hundred megabytes.
    "freex": 4,
    "transport": 24,
    # Entailment attempts are the long tail. A boundary whose modules are
    # narrow finishes inside 24; `plena', `vmachine' and `matrix_sram' do not,
    # and are declared separately below.
    "entailment": 32,
    "entailment-wide": 128,
    "drift": 24,
}

# Boundaries whose attempts are known to exceed the ordinary reservation.
# Named rather than discovered, because discovering it costs a host.
WIDE = {"plena", "vmachine", "matrix_sram"}

# Tiers, cheapest first.
#
# The waste on 2026-07-31 was not that the experiments are slow. It was
# running the slowest one while the inputs were still moving: the
# specification changed six times that afternoon -- two tautologies deleted, a
# build-configuration constraint added, an inertness rule split in two -- and
# each change invalidated an entailment campaign that had been running for
# hours. The ordering matters in one direction only. Nothing tier 3 concludes
# is changed by a tier 0-2 result; everything tier 3 concludes is invalidated
# by a specification edit. So tier 3 runs last, once, and only when asked.
#
#   0  seconds    unit tests, and the entailment criterion still separating
#                 the two known-opposite cases in benchmark/entailment_unit.sv
#   1  minutes    ONE small boundary end to end, per design: does the
#                 specification parse, does sigma exist, does round-trip hold
#   2  hours      every boundary, transport only -- the coverage numbers
#   3  overnight  entailment and proofs: the 110 GB tail, run once at freeze
#
# `--tier 3' has to be asked for by name. A bare `run.py all' stops at 2.
TIER = {"netlist": 1, "freex": 1, "transport": 2, "entailment": 3}
SMOKE = "fp_alu"


class Design:
    """A subject, and how to get a netlist out of it."""

    def __init__(self, name, upstream, recipe, top, spec_dir=None,
                 boundaries=(), includes=(), prelude=(), patches=None,
                 drift_patches=None):
        self.name = name
        self.upstream = upstream          # patched upstream checkout
        self.recipe = recipe              # scripts/<x>_netlist.sh
        self.top = top                    # netlist top for a whole-design run
        self.spec_dir = spec_dir
        self.boundaries = boundaries
        self.includes = includes
        # Files that must be copied and renamed before elaboration. hw-cbmc
        # reads a `.svh' in a different mode from a `.sv', so the TileLink
        # package has to arrive as a source file or the chip specification
        # does not parse. See VEVAL-20260731-001.
        self.prelude = prelude
        # Patches the design needs before it will elaborate. Applied into a
        # copy inside the run directory, never to the upstream checkout: the
        # upstream is somebody else's, and a run that mutates its own inputs
        # cannot be reproduced. Being inputs, the patches are hashed, so
        # editing one re-runs the netlist and everything below it.
        self.patches = patches
        # A second patch set, applied on top of the fixes, that mutates the
        # design under study. Its netlist is a separate artifact with its own
        # key, so the drift pair is two runner-built netlists differing by
        # exactly the patches named here -- which is the condition the gate's
        # numbers are only accepted under.
        self.drift_patches = drift_patches


DESIGNS = {
    "plena": Design(
        name="plena",
        upstream=os.path.join(ROOT, "benchmark/PLENA/design/rtl/src"),
        recipe="PLENA/design/rtl/netlist.sh",
        top="plena",
        patches=os.path.join(ROOT, "benchmark/PLENA/design/rtl"),
        drift_patches=os.path.join(ROOT, "benchmark/PLENA/design/rtl/drift-control"),
        # The four PLENA_* benchmarks share one design and one netlist and
            # differ only in which module is the top. They are nested -- mcu
            # sits inside plena -- so their results are not ten independent
            # designs and must never be added up as if they were.
        spec_dir=os.path.join(ROOT, "benchmark"),
        boundaries=("plena", "systolic", "mcu", "fp_sfu"),
        includes=("include", "src/definitions", "src/memory/HBM/TileLink_Lib"),
        prelude=(("src/memory/HBM/TileLink_Lib/tl_pkg.svh", "tl_pkg.sv"),),
    ),
    "coral": Design(
        name="coral",
        upstream="/home/magna/Projects/research/Consflow/benchmark/public/"
                 "coral-npu/coral-npu-repo",
        recipe="coral-npu/design/rtl/netlist.sh",
        top="RvvCore",
        patches=os.path.join(ROOT, "benchmark/coral-npu/design/rtl"),
        spec_dir=os.path.join(ROOT, "benchmark/coral-npu/spec"),
        boundaries=(),
    ),
    "tinytpu": Design(
        name="tinytpu",
        upstream="/home/magna/Projects/research/Consflow/benchmark/public/"
                 "tiny-tpu/tiny-tpu-repo",
        recipe="tiny-tpu/design/rtl/netlist.sh",
        top="tpu",
        patches=os.path.join(ROOT, "benchmark/tiny-tpu/design/rtl"),
        boundaries=(),
    ),
}


def digest(paths, extra=""):
    """Hash file CONTENTS, not names or times.

    Names and mtimes both lie: a regenerated netlist keeps its name, and
    `touch' changes its time without changing its answer. Contents are what a
    stage's output actually depends on.
    """
    h = hashlib.sha256()
    h.update(extra.encode())
    for path in sorted(paths):
        h.update(path.encode())
        try:
            with open(path, "rb") as handle:
                while chunk := handle.read(1 << 20):
                    h.update(chunk)
        except OSError:
            h.update(b"<missing>")
    return h.hexdigest()[:12]


class Job:
    def __init__(self, design, stage, label, argv, inputs, reserve,
                 outfile="out.txt"):
        self.design, self.stage, self.label = design, stage, label
        self.argv, self.inputs, self.reserve = argv, inputs, reserve
        self.outfile = outfile
        self.key = digest(inputs, " ".join(argv))
        self.dir = os.path.join(RUNS, design, stage, f"{label}-{self.key}")

    @property
    def done(self):
        return os.path.exists(os.path.join(self.dir, "done"))

    @property
    def output(self):
        return os.path.join(self.dir, self.outfile)

    def run(self):
        os.makedirs(self.dir, exist_ok=True)
        limit = self.reserve * GB

        def cap():
            # The whole point. Without this a job that under-declared takes
            # the host with it; with it, it takes only itself.
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))

        started = time.time()
        with open(self.output, "wb") as out, \
             open(os.path.join(self.dir, "stderr.txt"), "wb") as err:
            code = subprocess.call(self.argv, stdout=out, stderr=err,
                                   preexec_fn=cap, cwd=ROOT)
        elapsed = time.time() - started

        meta = dict(design=self.design, stage=self.stage, label=self.label,
                    key=self.key, argv=self.argv, inputs=sorted(self.inputs),
                    reserve_gb=self.reserve, exit_code=code,
                    seconds=round(elapsed, 1))
        with open(os.path.join(self.dir, "meta.json"), "w") as handle:
            json.dump(meta, handle, indent=2)
        if code == 0:
            open(os.path.join(self.dir, "done"), "w").close()
        return code, elapsed


def patch_files(design, drift=False):
    d = DESIGNS[design]
    dirs = [d.patches]
    if drift:
        dirs.append(d.drift_patches)
    found = []
    for where in dirs:
        if not where or not os.path.isdir(where):
            continue
        found += sorted(os.path.join(where, name)
                        for name in os.listdir(where)
                        if name.endswith(".patch"))
    return found


def netlist_job(design, drift=False):
    d = DESIGNS[design]
    sources = []
    for base, _, names in os.walk(d.upstream):
        for name in names:
            if name.endswith((".sv", ".svh", ".vh", ".v")):
                sources.append(os.path.join(base, name))
    recipe = os.path.join(ROOT, "benchmark", d.recipe)
    patches = patch_files(design, drift)
    job = Job(design, "netlist", d.top + ("-drift" if drift else ""),
              [recipe, d.upstream, "OUT"], sources + [recipe] + patches,
              RESERVE["netlist"], outfile="log.txt")

    # The recipe reads a patched copy and writes the netlist, so both paths
    # are only known once the key -- and therefore the directory -- is.
    source = os.path.join(job.dir, "source")
    job.argv = ["sh", "-c", "set -e; " + " ".join([
        f"rm -rf {source}",
        f"&& cp -r {d.upstream} {source}",
    ] + [
        # Ensure applied, rather than apply.
        #
        # The upstream trees under benchmark/ are the ones the owners handed
        # us, and some of them arrived with our fixes already in them -- the
        # PLENA tree was patched in place, months before this runner learned
        # to work on its own copy. A blind `patch --forward' then prompts for
        # a filename, exits non-zero, and takes the whole netlist stage with
        # it; that is how this path came to have never once run to completion.
        #
        # So: if the patch reverses cleanly it is already present, which is
        # the fact we actually want to establish. Otherwise apply it. If
        # neither works the tree is not what we documented, and `set -e' stops
        # the run rather than synthesising something nobody can reproduce.
        f"&& (cd {source} && (patch -p1 -R --dry-run --silent < {patch} "
        f">/dev/null 2>&1 || patch -p1 --silent < {patch}))"
        for patch in patches
    ] + [
        f"&& {recipe} {source} {os.path.join(job.dir, 'netlist.v')}",
    ])]
    return job


def freex_job(design, netlist):
    """The free-don't-care twin of a netlist.

    A separate stage, and a separate file, on purpose. Which model a verdict
    came from is exactly what the two-sided protocol has to keep straight --
    PROVED from free don't-cares, REFUTED from a concrete completion -- so the
    two netlists have separate hashes and separate run directories, and no
    flag can silently switch between them.
    """
    job = Job(design, "freex", "netlist",
              [VEVAL, "freex", netlist, "--out", "OUT", "--list", "LIST"],
              [netlist, VEVAL], RESERVE["freex"], outfile="log.txt")
    job.argv = [VEVAL, "freex", netlist,
                "--out", os.path.join(job.dir, "netlist.v"),
                "--list", os.path.join(job.dir, "tainted.txt")]
    return job


BENCHMARK = {"plena": "PLENA_full", "systolic": "PLENA_systolic",
             "mcu": "PLENA_mcu", "fp_sfu": "PLENA_fp_sfu"}


def spec_path(d, boundary):
    """Where a benchmark's specification lives.

    One folder per benchmark, per PLENA_full / PLENA_mcu / ... The four PLENA
    benchmarks share `PLENA/design` and differ only in their top module.
    """
    name = BENCHMARK.get(boundary)
    if name:
        return os.path.join(d.spec_dir, name, "spec", f"{boundary}_spec.sv")
    return os.path.join(d.spec_dir, f"{boundary}_spec.sv")


def transport_jobs(design, netlist):
    d = DESIGNS[design]
    jobs = []
    for boundary in d.boundaries:
        spec = spec_path(d, boundary)
        if not os.path.exists(spec):
            continue
        argv = [VEVAL, "transport"]
        inputs = [spec, netlist, VEVAL]
        for src, name in d.prelude:
            argv.append(os.path.join(os.path.dirname(netlist), name))
            inputs.append(os.path.join(sources_root(design, netlist), src))
        argv += [spec, netlist, "--top", f"{boundary}_spec", "--verilog",
                 "--json-out", "OUT"]
        for inc in d.includes:
            argv.append("-I" + os.path.join(sources_root(design, netlist), inc))
        job = Job(design, "transport", boundary, argv, inputs,
                  RESERVE["transport"])
        # The output path is only known once the key, and so the directory,
        # is. Text goes to out.txt for a reader; the same run writes the JSON
        # the manifest consumes, so the two can never be different executions.
        job.argv = [a if a != "OUT" else os.path.join(job.dir, "out.json")
                    for a in job.argv]
        jobs.append(job)
    return jobs


def entailment_jobs(design, netlist, timeout, bound):
    d = DESIGNS[design]
    jobs = []
    for boundary in d.boundaries:
        spec = spec_path(d, boundary)
        if not os.path.exists(spec):
            continue
        reserve = RESERVE["entailment-wide" if boundary in WIDE
                          else "entailment"]
        argv = [VEVAL, "evaluate"]
        inputs = [spec, netlist, VEVAL]
        for src, name in d.prelude:
            argv.append(os.path.join(os.path.dirname(netlist), name))
            inputs.append(os.path.join(sources_root(design, netlist), src))
        argv += [spec, netlist, "--top", f"{boundary}_spec", "--verilog",
                 "--entailment", "--no-monolithic",
                 "--timeout", str(timeout), "--bound", str(bound)]
        for inc in d.includes:
            argv.append("-I" + os.path.join(sources_root(design, netlist), inc))
        jobs.append(Job(design, "entailment", boundary, argv, inputs, reserve))
    return jobs


def drift_jobs(design, baseline_netlist, drift_netlist):
    """The chip-boundary transport, once against each netlist of the pair.

    Only the boundary the drift is measured at. The gate compares landings
    between the two runs, so both sides have to come from the same tool build
    and the same specification -- which is what putting them in one stage
    buys.
    """
    d = DESIGNS[design]
    spec = os.path.join(d.spec_dir, f"{d.top}_spec.sv")
    jobs = []
    for side, netlist in (("baseline", baseline_netlist),
                          ("drifted", drift_netlist)):
        if not os.path.exists(netlist):
            continue
        argv = [VEVAL, "transport"]
        inputs = [spec, netlist, VEVAL]
        for src, name in d.prelude:
            argv.append(os.path.join(os.path.dirname(netlist), name))
            inputs.append(os.path.join(sources_root(design, netlist), src))
        argv += [spec, netlist, "--top", f"{d.top}_spec", "--verilog", "--json"]
        for inc in d.includes:
            argv.append("-I" + os.path.join(sources_root(design, netlist), inc))
        jobs.append(Job(design, "drift", side, argv, inputs, RESERVE["drift"]))
    return jobs


def sources_root(design, netlist):
    """Where the patched sources ended up, for includes and preludes.

    Never the upstream checkout: transport must read the same text the
    netlist was built from, or a patch would apply to one and not the other.
    """
    patched = os.path.join(os.path.dirname(netlist), "source")
    return patched if os.path.isdir(patched) else DESIGNS[design].upstream


def materialise_prelude(design, netlist):
    """Copy the files that have to change extension before elaboration."""
    d = DESIGNS[design]
    root = sources_root(design, netlist)
    for src, name in d.prelude:
        target = os.path.join(os.path.dirname(netlist), name)
        if not os.path.exists(target):
            shutil.copy(os.path.join(root, src), target)


def schedule(jobs, budget, dry_run):
    """Admit jobs while their DECLARED reservations fit the budget.

    Not a thread pool sized by cores. The constraint is memory, the sizes are
    wildly uneven -- 0.6 GB to 110 GB across the same campaign -- and the
    scheduler has to reason about the declarations rather than the count.
    """
    pending = [j for j in jobs if not j.done]
    skipped = len(jobs) - len(pending)
    if skipped:
        print(f"skipping {skipped} stage(s) already done")
    if not pending:
        return 0

    pending.sort(key=lambda j: -j.reserve)
    for job in pending:
        print(f"  {job.design:<8}{job.stage:<12}{job.label:<14}"
              f"{job.reserve:>4} GB  {job.key}")
    if dry_run:
        return 0

    failures = 0
    running, reserved = {}, 0
    with futures.ThreadPoolExecutor(max_workers=len(pending)) as pool:
        queue = list(pending)
        while queue or running:
            while queue:
                # Largest first, and a job bigger than the whole budget still
                # runs -- alone -- rather than deadlocking the queue.
                nxt = next((j for j in queue
                            if reserved + j.reserve <= budget
                            or (not running and j.reserve > budget)), None)
                if nxt is None:
                    break
                queue.remove(nxt)
                reserved += nxt.reserve
                running[pool.submit(nxt.run)] = nxt
                print(f"start  {nxt.label:<14} {nxt.reserve:>4} GB  "
                      f"({reserved} GB reserved)")
            done, _ = futures.wait(list(running), return_when="FIRST_COMPLETED")
            for future in done:
                job = running.pop(future)
                reserved -= job.reserve
                code, elapsed = future.result()
                mark = "ok  " if code == 0 else "FAIL"
                if code:
                    failures += 1
                print(f"{mark}   {job.label:<14} {elapsed:>7.0f}s  {job.dir}")
    return failures


def status():
    if not os.path.isdir(RUNS):
        print(f"no runs under {RUNS}")
        return
    print(f"{'DESIGN':<10}{'STAGE':<12}{'LABEL':<16}{'KEY':<14}{'STATE':<8}SECONDS")
    print("-" * 72)
    for design in sorted(os.listdir(RUNS)):
        for stage in sorted(os.listdir(os.path.join(RUNS, design))):
            base = os.path.join(RUNS, design, stage)
            for entry in sorted(os.listdir(base)):
                d = os.path.join(base, entry)
                label, _, key = entry.rpartition("-")
                state = "done" if os.path.exists(os.path.join(d, "done")) \
                    else "partial"
                seconds = ""
                meta = os.path.join(d, "meta.json")
                if os.path.exists(meta):
                    seconds = str(json.load(open(meta)).get("seconds", ""))
                print(f"{design:<10}{stage:<12}{label:<16}{key:<14}"
                      f"{state:<8}{seconds}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("design", nargs="?", choices=list(DESIGNS) + ["all"])
    parser.add_argument("stage", nargs="?",
                        choices=["netlist", "freex", "transport", "drift",
                                 "entailment", "all"])
    parser.add_argument("--budget", type=int, default=120,
                        help="gigabytes of RAM the scheduler may commit")
    parser.add_argument("--timeout", type=int, default=3600)
    parser.add_argument("--bound", type=int, default=10)
    parser.add_argument("--tier", type=int, default=2,
                        help="highest tier to run: 1 netlist, 2 transport, "
                             "3 entailment and proofs (must be asked for)")
    parser.add_argument("--smoke", action="store_true",
                        help="tier 1: one small boundary end to end")
    parser.add_argument("-n", "--dry-run", action="store_true")
    parser.add_argument("--status", action="store_true")
    parser.add_argument("--paths", action="store_true",
                        help="print the run directory of each job this "
                             "invocation would schedule, and nothing else")
    args = parser.parse_args()

    if args.status or args.design is None:
        status()
        return 0

    if args.paths:
        # The manifest has to read THIS run's outputs, not whichever stale
        # directories a glob happens to match. The keys are derived here
        # anyway, so ask for them rather than paste them.
        for design in (list(DESIGNS) if args.design == "all" else [args.design]):
            netlist = os.path.join(netlist_job(design).dir, "netlist.v")
            jobs = []
            if args.stage in (None, "all", "transport"):
                jobs += transport_jobs(design, netlist)
            if args.stage in ("entailment",):
                jobs += entailment_jobs(design, netlist, args.timeout,
                                        args.bound)
            for job in jobs:
                print(job.dir)
        return 0

    designs = list(DESIGNS) if args.design == "all" else [args.design]
    stages = ["netlist", "freex", "transport", "entailment"] \
        if args.stage in (None, "all") else [args.stage]

    failures = 0
    for design in designs:
        netlist_stage = netlist_job(design)
        if "netlist" in stages or not netlist_stage.done:
            failures += schedule([netlist_stage], args.budget, args.dry_run)
        netlist = os.path.join(netlist_stage.dir, "netlist.v")
        if not os.path.exists(netlist):
            if not args.dry_run:
                print(f"{design}: no netlist yet; run the netlist stage first")
            continue
        materialise_prelude(design, netlist)

        if "freex" in stages:
            failures += schedule([freex_job(design, netlist)], args.budget,
                                 args.dry_run)

        if "drift" in stages:
            if not DESIGNS[design].drift_patches:
                print(f"{design}: no drift patches declared")
                continue
            drift_stage = netlist_job(design, drift=True)
            if not drift_stage.done:
                failures += schedule([drift_stage], args.budget, args.dry_run)
            drift_netlist = os.path.join(drift_stage.dir, "netlist.v")
            materialise_prelude(design, drift_netlist)
            failures += schedule(
                drift_jobs(design, netlist, drift_netlist), args.budget,
                args.dry_run)
            continue

        jobs = []
        if "transport" in stages and args.tier >= TIER["transport"]:
            jobs += transport_jobs(design, netlist)
        if "entailment" in stages and args.tier >= TIER["entailment"]:
            jobs += entailment_jobs(design, netlist, args.timeout, args.bound)
        elif "entailment" in stages:
            print("entailment is tier 3; ask for it with --tier 3")
        if args.smoke:
            jobs = [j for j in jobs if j.label == SMOKE]
        if jobs:
            failures += schedule(jobs, args.budget, args.dry_run)

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
