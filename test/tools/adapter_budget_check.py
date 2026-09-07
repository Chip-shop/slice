#!/usr/bin/env python3
"""The optional total limit, per-rung budgets, and reaping -- A4 (R1, R2).

R1: wave 1 set the external deadline to `timeout_s * rungs + slack' and gave
every stage the same static `wall_remaining_s', so a three-rung ladder could
solve for about three times the configured number.  R2: on a timeout the sby
backend returned without killing anything, and the real tree -- helper,
/usr/bin/time, sby, two yosys-smtbmc processes, their solvers -- sat in three
process groups inside one session, so no `killpg' reached it.

Everything below runs the REAL production path: the real adapter, the real
helper, real sby, real yosys-smtbmc, real boolector.  The seconds are check
parameters, not a default scheduling policy; the corpus is `sby_unit', and a
BMC to depth 2000 on it takes about thirty seconds, which is what makes a
five-second cap a real interruption rather than a formality.

    python3 test/tools/adapter_budget_check.py
"""

import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "scripts"))

from adapter_common import (ADAPTER, ROOT, Report, adapt, generate,  # noqa: E402
                            retune, transport, VEVAL)
import consflow_contract as contract          # noqa: E402
from consflow_contract import new_attempt_dir as att_dir   # noqa: E402
from engines import attempt as att            # noqa: E402
from engines.attempt import Budget, now as mono   # noqa: E402

report = Report()
check = report.check

# The three-rung ladder every budget case uses. Depth 2000 is real work.
DEEP = 2000


def launch(job_path, out):
    """Start an attempt in the background and return the process."""
    os.makedirs(out, exist_ok=True)
    return subprocess.Popen(
        [sys.executable, ADAPTER, "run", "--job", job_path, "--out", out],
        stdout=open(os.path.join(out, "stdout"), "w"),
        stderr=open(os.path.join(out, "stderr"), "w"), cwd=ROOT)


def backend_session(adapter_pid, patience=20.0):
    """The session id of the backend this adapter started, once it exists."""
    end = time.monotonic() + patience
    while time.monotonic() < end:
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            stat = att.read_stat(int(name))
            if stat and stat[1] == adapter_pid:
                return int(name)
        time.sleep(0.05)
    return None


def result_of(out):
    import json
    with open(os.path.join(out, "stdout")) as handle:
        line = handle.read().strip()
    return json.load(open(line.split("\t")[-1])) if line else None


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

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

        print("== A. one budget for the attempt, and each rung asks what is left")
        ladder = [["r%d" % n, "bmc", DEEP, 5] for n in (1, 2, 3)]
        path = retune(base, work, "capped", timeout_s=30.0, ladder=ladder)
        started = time.monotonic()
        _, capped = adapt(path, root)
        wall = time.monotonic() - started
        stages = capped["timing"]["stages"]
        check(len(stages) == 3, "all three rungs ran")
        remaining = [s["remaining_at_start_s"] for s in stages]
        check(all(isinstance(value, float) for value in remaining),
              "every rung recorded the budget it started with: %s" % remaining)
        check(remaining == sorted(remaining, reverse=True) and
              len(set(remaining)) == 3,
              "and those numbers strictly decrease (R1): %s" % remaining)
        check(all(s["wall_limit_s"] == 5 for s in stages),
              "each rung got its own 5s cap, the smallest limit that applied")
        check(capped["timing"]["elapsed_s"] <= 30 + 5,
              "the whole attempt fits its 30s budget (+5 slack), not 3x30: "
              "%.1fs" % capped["timing"]["elapsed_s"])
        check(wall <= 30 + 8, "and so does the wall clock: %.1fs" % wall)
        check(capped["timing"]["budget_s"] == 30.0 and
              capped["limits"]["wall_s"] == 30.0,
              "the configured total limit is reported as itself")
        check(capped["outcome"] == "completed" and
              capped["verdict"] == "unknown",
              "three exhausted rungs are a completed attempt reporting "
              "unknown, not an error")
        check(att.session_members(os.getpid()) is not None and
              capped["timing"]["cleanup"]["status"].startswith(
                  ("reaped", "not-needed")),
              "cleanup finished: %s" % capped["timing"]["cleanup"]["status"])

        print("== B. a budget spent on the first rung leaves the rest NOT-STARTED")
        path = retune(base, work, "short", timeout_s=6.0,
                      ladder=[["r%d" % n, "bmc", DEEP, None] for n in (1, 2, 3)])
        started = time.monotonic()
        _, short = adapt(path, root)
        wall = time.monotonic() - started
        stages = short["timing"]["stages"]
        skipped = [s for s in stages if s["status"] == "NOT-STARTED"]
        check(skipped and stages[-1]["status"] == "NOT-STARTED",
              "a budget spent early leaves later rungs NOT-STARTED rather "
              "than disappearing: %s" % [s["status"] for s in stages])
        check(all(s.get("reason") for s in skipped),
              "and each of them says why: %s"
              % sorted({s["reason"][:40] for s in skipped}))
        check(len(stages) == 3,
              "every rung of the ladder is accounted for, run or not")
        check(wall <= 6 + 10,
              "the attempt stopped near its 6s budget: %.1fs" % wall)
        check(short["timing"]["budget_s"] == 6.0,
              "the budget it was given is on the record")

        print("== C. no total limit: stage caps still bite, nothing is invented")
        path = retune(base, work, "nolimit", timeout_s=None,
                      ladder=[["r%d" % n, "bmc", DEEP, 3] for n in (1, 2, 3)])
        started = time.monotonic()
        _, unlimited = adapt(path, root)
        wall = time.monotonic() - started
        stages = unlimited["timing"]["stages"]
        ran = [s for s in stages if s["status"] != "NOT-STARTED"]
        check(len(stages) == 3 and ran,
              "all three rungs are accounted for, and at least the first ran: "
              "%s" % [s["status"] for s in stages])
        check(all(s["status"] == "TIMEOUT" for s in ran),
              "every rung that ran hit its own 3s cap")
        check(all(s["wall_limit_s"] == 3 for s in ran),
              "the cap is the rung's own, with no total limit to shrink it")
        check(all(s["remaining_at_start_s"] is None for s in ran),
              "and `remaining' is null, because there is nothing remaining OF")
        # A RUNG MAY LEGITIMATELY NOT RUN. Nothing from a rung is allowed to
        # be alive when the next one starts ("已定的事" 5), so a reap that
        # does not finish inside its window stops the ladder -- and says so,
        # rather than letting two rungs compete for one budget.
        check(all(s.get("reason") for s in stages
                  if s["status"] == "NOT-STARTED"),
              "and any rung that did not run says why: %s"
              % [s.get("reason") for s in stages
                 if s["status"] == "NOT-STARTED"])
        check(all((s["reaped"] or {}).get("survivors") == [] for s in ran[:-1]),
              "no rung handed a survivor to the one after it")
        check(unlimited["timing"]["elapsed_s"] > 3,
              "the cumulative cost exceeds one cap: %.1fs"
              % unlimited["timing"]["elapsed_s"])
        check(unlimited["timing"]["budget_s"] is None and
              unlimited["limits"]["wall_s"] is None,
              "the total limit stays null; no timeout is fabricated")
        check(unlimited["timing"]["overrun"]["seconds"] is None,
              "and there is no overrun to report against a limit nobody set")
        check(unlimited["evidence"]["after_deadline"] is None,
              "`after_deadline' is null, not false (spec 6.1)")

        print("== D. cancelling one attempt reaps its whole session, and only its own")
        path = retune(base, work, "blocking", timeout_s=None,
                      ladder=[["long", "bmc", DEEP, None]])
        victim_out = os.path.join(work, "victim")
        bystander_out = os.path.join(work, "bystander")
        victim = launch(path, victim_out)
        bystander = launch(path, bystander_out)
        victim_sid = backend_session(victim.pid)
        bystander_sid = backend_session(bystander.pid)
        check(victim_sid is not None and bystander_sid is not None and
              victim_sid != bystander_sid,
              "two concurrent attempts run in two different sessions")

        # Let the real tree come up: helper, /usr/bin/time, sby, yosys-smtbmc,
        # solver. The solver is the last to appear and it is the one that
        # matters, so the wait is for a SECOND PROCESS GROUP rather than for a
        # count -- that group is what a killpg on the top process misses.
        end = time.monotonic() + 30
        before, groups = [], set()
        while time.monotonic() < end:
            table = att.process_table(victim_sid)
            seen = {row["pgid"] for row in table}
            if len(table) > len(before):
                before, groups = table, seen
            if len(table) >= 5 and len(seen) >= 2:
                break
            time.sleep(0.1)
        check(len(before) >= 4,
              "the victim's session holds the whole tree: %d processes"
              % len(before))
        check(len(groups) >= 2,
              "spread over %d process groups, which is why killpg is not "
              "enough (R2)" % len(groups))

        victim.terminate()
        victim.wait(timeout=60)
        survivors = att.session_members(victim_sid)
        check(survivors == [],
              "one cancellation left NOTHING alive in that session: %s"
              % survivors)
        killed = result_of(victim_out)
        check(killed is not None and killed["outcome"] == "completed" and
              killed["verdict"] == "unknown",
              "and the cancelled attempt still wrote a Result: %s/%s"
              % (killed and killed["outcome"], killed and killed["verdict"]))
        check(killed["reason"]["code"] == "cancelled",
              "which says it was cancelled")
        check(killed["timing"]["cleanup"]["reaped"] and
              killed["timing"]["cleanup"]["reaped"][0]["survivors"] == [],
              "carrying the before/after process table and no survivors")
        check(killed["toolchain"]["commands"] and killed["raw"]["logs"],
              "with the command it ran and the log it wrote (R6)")
        check(killed["limits"]["memory_bytes"]["applied"].startswith("applied"),
              "and the limits it actually imposed, not `no engine was started'")
        check(killed["resources"]["peak_memory"]["status"] != "measured" and
              killed["resources"]["peak_memory"]["value_kb"] is None and
              killed["resources"]["peak_memory"]["time_file"],
              "the peak it could not measure says so and names the file it "
              "looked in, rather than writing 0")

        alive = att.session_members(bystander_sid)
        check(alive != [],
              "the other attempt was NOT touched: %d process(es) still running"
              % len(alive))
        bystander.terminate()
        bystander.wait(timeout=60)
        check(att.session_members(bystander_sid) == [],
              "and it reaps cleanly in its turn")

        print("== E. a budget already gone before launch is not-run")
        # DETERMINISTIC, unlike racing a signal against a process start: a
        # thousandth of a second is spent on reading, validating and
        # snapshotting, so the engine never starts. Nothing was attempted, so
        # there is nothing to be unknown about (spec 4, last paragraph).
        path = retune(base, work, "spent", timeout_s=0.001,
                      ladder=[["r1", "bmc", DEEP, None]])
        _, spent = adapt(path, os.path.join(work, "spent"))
        check(spent["outcome"] == "not-run" and spent["verdict"] is None,
              "a budget spent before launch is not-run with no verdict")
        check(spent["reason"]["code"] == "budget-gone-before-launch",
              "and says which side of the launch it stopped on")
        check(spent["toolchain"]["commands"] == [],
              "with no engine command, because there was none")
        check(spent["timing"]["phases"].get("snapshot") is not None,
              "the work it DID do is still timed: %s"
              % sorted(spent["timing"]["phases"]))
        check(spent["timing"]["overrun"]["seconds"] > 0,
              "and the overrun against that limit is stated rather than "
              "rounded away")

        print("== F. cancelling during the snapshot leaves no engine behind")
        path = retune(base, work, "early", timeout_s=None,
                      ladder=[["long", "bmc", DEEP, None]])
        early_out = os.path.join(work, "early")
        early = launch(path, early_out)
        time.sleep(0.06)
        early.terminate()
        early.wait(timeout=60)
        result = result_of(early_out)
        if result is None:
            # The signal beat the adapter's own start-up. There is nowhere to
            # write a Result and nothing to write about; what matters is that
            # the exit is not a silent 0 (spec 4).
            check(early.returncode != 0,
                  "cancelled before the adapter was running: a non-zero exit "
                  "(%s), never a silent success" % early.returncode)
        elif result["reason"]["code"] == "cancelled-before-launch":
            check(result["outcome"] == "not-run" and result["verdict"] is None,
                  "cancelled before the engine started: not-run, no verdict")
            check(result["toolchain"]["commands"] == [],
                  "and nothing was launched")
        else:
            # The signal landed after the engine came up. That is the case
            # section D covers, and it is recorded the same way.
            check(result["outcome"] == "completed" and
                  result["verdict"] == "unknown",
                  "the signal landed after launch; completed/unknown, as in D")
        check(not att.session_members(early.pid),
              "either way nothing of that attempt is still running")

        print("== G. the deadline lands INSIDE a long operation (A4(d))")
        # CONSFLOW_TEST_STALL is test instrumentation in the production code:
        # it holds a named phase open long enough for a deadline to land in
        # the middle of it, and it does nothing at all when unset. The
        # alternative was a fixture whose timing depends on the disk.
        margin = 2.0
        # THE BUDGETS HERE ARE COMFORTABLY LARGER THAN PROCESS START-UP and
        # the stalls are several times the budgets. That is what makes the
        # time bound below a real assertion under load: `elapsed <= budget +
        # margin' against a stall five times the budget says the deadline cut
        # the operation short, and it does not become a statement about how
        # busy the machine was when the interpreter started.
        path = retune(base, work, "stall-snapshot", timeout_s=6.0,
                      ladder=[["r1", "bmc", DEEP, None]])
        started = time.monotonic()
        _, snap = adapt(path, os.path.join(work, "stall-snapshot"),
                        env={"CONSFLOW_TEST_STALL": "snapshot:30"})
        wall = time.monotonic() - started
        check(snap["outcome"] == "not-run" and snap["verdict"] is None,
              "a snapshot cut off by the deadline is not-run with no verdict")
        check(snap["reason"]["code"] == "budget-gone-before-launch",
              "and says the budget went before any engine started")
        check("during snapshot" in (snap["reason"]["text"] or ""),
              "naming the phase it stopped in: %r"
              % (snap["reason"]["text"] or "")[:70])
        check(snap["timing"]["elapsed_s"] <= 6.0 + margin,
              "it stopped IN the operation, not after it: %.3fs elapsed "
              "against a 6s budget and a 30s stall"
              % snap["timing"]["elapsed_s"])
        check(wall <= 6.0 + margin + 4,
              "and the process came back with it: %.1fs" % wall)
        check(snap["toolchain"]["commands"] == [],
              "no engine was started")

        # p_stream_sets is the refuting target, so there is a trace to
        # normalize; the stall then holds the normalizer open past the limit.
        refuting = retune(jobs["p_stream_sets"], work, "stall-normalize-2",
                          timeout_s=8.0,
                          ladder=[["prove_d5", "prove", 5, None]])
        started = time.monotonic()
        _, norm = adapt(refuting, os.path.join(work, "stall-normalize"),
                        env={"CONSFLOW_TEST_STALL": "normalize:40"})
        wall = time.monotonic() - started
        check(norm["outcome"] == "completed" and norm["verdict"] == "refuted",
              "a verdict that was already valid SURVIVES a normalizer the "
              "deadline cut off (%s/%s)" % (norm["outcome"], norm["verdict"]))
        check(norm["trace"]["status"].startswith("incomplete"),
              "and the trace says it did not finish: %r"
              % norm["trace"]["status"])
        check("DeadlineExceeded" in (norm["trace"]["reason"] or ""),
              "with the deadline as the reason: %r"
              % (norm["trace"]["reason"] or "")[:70])
        check(norm["trace"]["raw"] and norm["trace"]["normalized"] is None,
              "the raw counterexample is kept and no half-written normalized "
              "trace was published")
        check(norm["timing"]["elapsed_s"] <= 8.0 + margin,
              "the whole attempt is the budget plus one margin, against a "
              "40s stall: %.3fs" % norm["timing"]["elapsed_s"])

        started = time.monotonic()
        _, audit = adapt(refuting, os.path.join(work, "stall-audit"),
                         env={"CONSFLOW_TEST_STALL": "audit:40"})
        check(audit["outcome"] == "completed" and audit["verdict"] == "unknown",
              "a refutation whose premise audit the deadline cut off is "
              "unknown, NOT refuted (%s/%s)"
              % (audit["outcome"], audit["verdict"]))
        check(audit["evidence"]["raw_status"] in ("refuted-unaudited",
                                                  "adapter-timeout"),
              "the engine's own word is kept: %r"
              % audit["evidence"]["raw_status"])
        check(audit["timing"]["elapsed_s"] <= 8.0 + margin,
              "and it stopped at the budget plus one margin, against a 40s "
              "stall: %.3fs" % audit["timing"]["elapsed_s"])

        print("== G2. a REAL long read, with no instrumentation at all")
        # The stalls above prove the checkpoints inside the scanning loops
        # fire. This proves the same property with nothing injected: a big
        # input, a budget measured to be a fraction of what copying and
        # hashing it takes, and a snapshot that has to stop partway.
        big_dir = os.path.join(work, "big")
        os.makedirs(big_dir, exist_ok=True)
        big = os.path.join(big_dir, "big_unit_design.v")
        block = ("// TEST DATA, NOT A HARDWARE CASE: bulk written by "
                 "adapter_budget_check to make a snapshot take measurable "
                 "time. It is never compiled.\n" + "// " + "x" * 120 + "\n")
        with open(big, "w") as handle:
            for _ in range(1 << 17):
                handle.write(block * 64)
        size = os.path.getsize(big)
        blocks = size // contract.READ_BLOCK
        check(blocks >= 100,
              "the controlled input is copied in %d bounded blocks, so the "
              "worst overshoot past the deadline is ONE of them (%d MiB)"
              % (blocks, size >> 20))

        big_job = json.loads(json.dumps(base))
        big_job["inputs"].insert(0, {
            "role": "design", "path": big,
            "sha256": contract.sha256_file(big), "include_dir_index": None})
        big_job["engine"]["timeout_s"] = None
        big_job["job_id"] = contract.job_id(big_job)
        measured = os.path.join(work, "big-measure.json")
        contract.atomic_write_json(measured, big_job)

        # A FIXED budget, not a fraction of a measurement. Copy throughput on
        # this filesystem swings by five between one warm pass and the next,
        # so `measure once, budget a third of it' handed the real run a
        # budget it could sometimes finish inside -- about one run in three.
        # The budget is a constant far below anything a copy of this size has
        # ever taken; the measurement below is reported, not depended on.
        started = time.monotonic()
        _, attempt_dir = att_dir(os.path.join(work, "measure"))
        contract.snapshot_inputs(json.load(open(measured)),
                                 os.path.join(work, "measure"), attempt_dir)
        took = time.monotonic() - started
        budget = 0.3
        check(took > budget * 3,
              "copying it takes %.2fs, several times the %.1fs budget below"
              % (took, budget))

        big_job["engine"]["timeout_s"] = budget
        big_job["job_id"] = contract.job_id(big_job)
        cut = os.path.join(work, "big-cut.json")
        contract.atomic_write_json(cut, big_job)

        root_big = os.path.join(work, "root-big")
        started = time.monotonic()
        _, stopped = adapt(cut, root_big)
        wall = time.monotonic() - started
        check(stopped["outcome"] == "not-run" and
              stopped["reason"]["code"] == "budget-gone-before-launch",
              "a %.1fs budget stops it: %s/%s"
              % (budget, stopped["outcome"], stopped["reason"]["code"]))
        check("during" in (stopped["reason"]["text"] or ""),
              "with nothing injected, naming the phase it stopped in: %r"
              % (stopped["reason"]["text"] or "")[:64])
        check(stopped["timing"]["elapsed_s"] < took,
              "and in less time than the whole copy takes: %.3fs against "
              "%.2fs" % (stopped["timing"]["elapsed_s"], took))
        over = stopped["timing"]["overrun"]["seconds"]
        check(over is not None and over < took / 2,
              "the overshoot past the deadline is a fraction of the "
              "operation, which is what `bounded chunks' buys: %.3fs past a "
              "%.3fs budget on a %.2fs copy" % (over, budget, took))
        check(wall < took + margin + 4,
              "the process came back with it: %.2fs" % wall)
        store = os.path.join(root_big, "inputs",
                             contract.sha256_file(big))
        published = os.path.isdir(store) and os.listdir(store)
        check(not published,
              "the entry it was copying was NOT published: %s" % published)
        leftovers = []
        for base_dir, _, names in os.walk(os.path.join(root_big, "inputs")):
            leftovers += [n for n in names if n.endswith(".part")]
        check(not leftovers,
              "and no half-written file was left behind: %s" % leftovers)

        print("== H. a sub-second cap is a sub-second cap (R10)")
        path = retune(base, work, "subsecond", timeout_s=None,
                      ladder=[["tiny", "bmc", DEEP, 0.4]])
        _, tiny = adapt(path, os.path.join(work, "subsecond"))
        stage = tiny["timing"]["stages"][0]
        check(abs(stage["wall_limit_s"] - 0.4) < 1e-6,
              "the rung's cap is the number the Job wrote, not an integer it "
              "was rounded to: %r" % stage["wall_limit_s"])
        check(stage["sby_timeout_s"] == 1,
              "the .sby file still gets whole seconds -- its option takes "
              "them -- but only as an engine-internal guard: %r"
              % stage["sby_timeout_s"])
        check(stage["solving_s"] is not None and stage["solving_s"] <= 1.0,
              "and the SOLVING stopped at the real cap, not at the rounded "
              "one: %.3fs" % (stage["solving_s"] or -1))
        check(stage["cleanup_s"] is not None,
              "with the cleanup counted separately, so `wall_s' is not read "
              "as solver time: solving %.3fs + cleanup %.3fs = %.3fs"
              % (stage["solving_s"], stage["cleanup_s"], stage["wall_s"]))
        check((stage["reaped"] or {}).get("survivors") == [],
              "and nothing survived that cap")

        print("== H2. a non-integer TOTAL limit is not rounded either (B2.3)")
        # The supervised request used to carry `int(timeout_s)' as well, and
        # the helper took the minimum of it and the real remaining time. So
        # 0.4 became a cap of 0 and 2.5 became 2 -- neither the Job's stage
        # cap nor the live remaining time. The request no longer carries it:
        # the only total limit the helper reads is the absolute deadline.
        reached = None
        for total in (0.4, 2.5):
            path = retune(base, work, "total-%s" % total, timeout_s=total,
                          ladder=[["r1", "bmc", DEEP, None]])
            _, run = adapt(path, os.path.join(work, "total-%s" % total))
            check(run["timing"]["budget_s"] == total,
                  "a %ss total limit is recorded as itself, unrounded" % total)
            stages = run["timing"]["stages"]
            if not stages:
                # Legitimate on a fraction this small: the budget can go on
                # reading, validating and snapshotting before any rung
                # starts. What matters is that it is REPORTED, not rounded up
                # into a rung that never had the time.
                check(run["outcome"] == "not-run" and
                      run["reason"]["code"] == "budget-gone-before-launch",
                      "%ss went before the engine started, and says so: %s/%s"
                      % (total, run["outcome"], run["reason"]["code"]))
                continue
            reached = run
            stage = stages[0]
            check(stage["wall_limit_s"] is not None and
                  0 < stage["wall_limit_s"] < total,
                  "and the rung's cap is what was actually left, a fraction: "
                  "%r against %s" % (stage["wall_limit_s"], total))
            check(stage["wall_limit_s"] != int(total),
                  "not the integer the request used to smuggle in (%d): %r"
                  % (int(total), stage["wall_limit_s"]))
            check(stage["solving_s"] is not None and
                  stage["solving_s"] <= total,
                  "the solving fits inside the total limit: %.3fs"
                  % stage["solving_s"])
            check(run["timing"]["elapsed_s"] <= total + margin,
                  "and the attempt is the limit plus one margin: %.3fs"
                  % run["timing"]["elapsed_s"])

        check(reached is not None,
              "at least one fractional total limit reached the engine")
        with open(os.path.join(
                reached["attempt_dir"], "engine", "request.json")) as handle:
            request = json.load(handle)
        check(request["wall_limit_s"] is None and request["supervised"],
              "the supervised request carries no legacy wall_limit_s at all: "
              "%r" % request["wall_limit_s"])
        check(request["control"] and os.path.exists(request["control"]),
              "only the control file's absolute deadline")

        print("== H3. a rung that ends near the limit cannot borrow a window")
        # A stage cleanup is `now + margin' OR the total deadline, whichever
        # is smaller (PLAN:221-223): reaping a rung consumes work time, so a
        # rung timing out just before the limit cannot spend a further two
        # seconds and let the finalizer latch a fresh window on top.
        near = Budget(mono() - 9.9, 10.0, 2.0)
        stage_window = near.stage_cleanup_deadline()
        check(stage_window <= near.deadline + 1e-6,
              "with 0.1s of a 10s budget left, a stage window ends at the "
              "work deadline, not 2s past it")
        attempt_window = near.begin_cleanup()
        check(attempt_window <= near.deadline + near.cleanup_margin_s + 1e-6,
              "and the attempt window is at most the deadline plus one "
              "margin, however late the cancellation comes")
        late = Budget(mono() - 30.0, 10.0, 2.0)
        check(late.begin_cleanup() <= late.deadline + late.cleanup_margin_s + 1e-6,
              "cancelling twenty seconds late does not buy a later window")
        check(late.stage_cleanup_deadline() <= late.begin_cleanup() + 1e-6,
              "and a stage window never outlives the attempt's")

        # THE SAME NUMBERS ON BOTH SIDES. The helper derives its window from
        # the control file's absolute deadline and margin, and remembers it,
        # so neither process starts a fresh `now + margin' of its own.
        import sby_engine as helper
        control = os.path.join(work, "control-probe.json")
        with open(control, "w") as handle:
            json.dump({"deadline_monotonic": mono() + 0.05,
                       "cleanup_deadline_monotonic": None,
                       "cleanup_margin_s": 2.0, "stop": False}, handle)
        helper.CLEANUP_DEADLINE["at"] = None
        first = helper.cleanup_deadline({"control": control})
        time.sleep(0.2)
        second = helper.cleanup_deadline({"control": control})
        check(first == second,
              "the helper latches its window once and does not restart it")
        check(first <= mono() + 2.0,
              "and bounds it by the work deadline it was given, not by "
              "`now + margin'")

        print("== H4. a worker the deadline can actually END (B2-2)")
        # A checkpoint between blocks stops a loop; it cannot stop one
        # blocking syscall. When a total limit is configured the long
        # operations run in a forked child that leads its own session, and
        # the parent kills that session at the absolute deadline.
        from engines.attempt import DeadlineExceeded, run_bounded
        started = time.monotonic()
        try:
            run_bounded("snapshot", Budget(mono(), 0.5, 2.0),
                        lambda: time.sleep(30) or {"never": True})
            check(False, "an uninterruptible 30s sleep was not stopped")
        except DeadlineExceeded as expiry:
            elapsed = time.monotonic() - started
            check(elapsed < 3.0,
                  "a 30-second sleep with no checkpoint in it is ended at the "
                  "deadline: %.3fs (%s)" % (elapsed, expiry))
        check(run_bounded("x", Budget(mono(), None), lambda: {"a": 1}) ==
              {"a": 1},
              "with no total limit there is nothing to enforce, so the work "
              "runs inline: no fork, no pipe")
        check(run_bounded("x", Budget(mono(), 30.0), lambda: {"a": 1}) ==
              {"a": 1},
              "and a worker that finishes returns its value across the pipe")

        print("== H5. two stage timeouts get two windows (B2-3)")
        import sby_engine as helper
        control = os.path.join(work, "control-stage.json")
        with open(control, "w") as handle:
            json.dump({"deadline_monotonic": mono() + 30.0,
                       "cleanup_deadline_monotonic": None,
                       "cleanup_margin_s": 2.0, "stop": False}, handle)
        helper.CLEANUP_DEADLINE["attempt"] = None
        first = helper.cleanup_deadline({"control": control})
        time.sleep(0.3)
        second = helper.cleanup_deadline({"control": control})
        check(second > first,
              "a second rung's cleanup window is its own, not the first "
              "rung's already-spent one: %.3fs later" % (second - first))
        check(second <= mono() + 2.0 + 1e-6,
              "and it is still one margin, not more")
        with open(control, "w") as handle:
            json.dump({"deadline_monotonic": mono() + 0.05,
                       "cleanup_deadline_monotonic": None,
                       "cleanup_margin_s": 2.0, "stop": False}, handle)
        check(helper.stage_cleanup_deadline({"control": control})
              <= mono() + 0.06,
              "a stage window near the work deadline ends AT it, not two "
              "seconds past")
        with open(control, "w") as handle:
            json.dump({"deadline_monotonic": mono() + 30.0,
                       "cleanup_deadline_monotonic": mono() + 1.0,
                       "cleanup_margin_s": 2.0, "stop": True}, handle)
        latched = helper.cleanup_deadline({"control": control})
        time.sleep(0.2)
        check(latched == helper.cleanup_deadline({"control": control}),
              "once the supervisor latches the attempt window, both "
              "processes share that one and neither restarts it")

        print("== H6. two consecutive rung timeouts, on the real tree")
        # Three deep bmc rungs, each capped, on the real sby tree. Every rung
        # times out, so the per-rung windows and the survivor gate are
        # exercised one after another rather than once.
        path = retune(base, work, "consecutive", timeout_s=30.0,
                      ladder=[["r%d" % n, "bmc", DEEP, 4] for n in (1, 2, 3)])
        _, run = adapt(path, os.path.join(work, "consecutive"))
        stages = run["timing"]["stages"]
        timed = [s for s in stages if s["status"] == "TIMEOUT"]
        check(len(timed) >= 2,
              "at least two rungs timed out in a row: %s"
              % [s["status"] for s in stages])
        for stage in timed:
            reaped = stage["reaped"] or {}
            check(reaped.get("survivors") == [],
                  "%s left no survivor for the next rung: %s"
                  % (stage["stage"], reaped.get("survivors")))
            check(stage["cleanup_s"] is not None and
                  stage["cleanup_s"] <= margin + 0.5,
                  "%s cleaned up inside its OWN window: %.3fs"
                  % (stage["stage"], stage["cleanup_s"]))
        remaining = [s["remaining_at_start_s"] for s in timed]
        check(remaining == sorted(remaining, reverse=True),
              "and each rung started with less budget than the last: %s"
              % remaining)

        print("== H7. a survivor stops the ladder, in BOTH backends")
        # A process that survives SIGKILL does not exist, so the gate cannot
        # be triggered by a real engine on this corpus. It is driven here
        # with a supervisor whose cancel REPORTS a survivor -- labelled as
        # what it is: a controlled reap record, not a hardware case.
        sys.path.insert(0, os.path.join(ROOT, "scripts"))
        from engines import ebmc as ebmc_backend
        from engines import Context
        from engines.attempt import Supervisor

        class StubbornSupervisor(Supervisor):
            """TEST DATA, NOT A HARDWARE CASE: a supervisor whose cancel
            reports that something outlived the window."""

            def wait(self, proc, cap_s):
                return None, True

            def cancel(self, proc, cleanup_deadline):
                record = Supervisor.cancel(self, proc, cleanup_deadline)
                record["survivors"] = [999999]
                record["status"] = "incomplete: 1 survivor(s)"
                return record

        dout, dlog = transport(work, "dis2", ["test/tools/discharge_unit.sv"],
                               "discharge_unit")
        djobs, _ = generate(work, "dis2", dout, dlog,
                            ["test/tools/discharge_unit.sv"],
                            ("--engine", "ebmc", "--timeout", "60",
                             "--whole-design", "discharge_unit.u_dut"))
        ejob = json.loads(json.dumps(djobs["p_gnt_needs_req"]))
        ejob["engine"].update(method="bmc", solver="builtin",
                              ladder=[["r1", "bmc", 5, 1.0],
                                      ["r2", "bmc", 5, 1.0]])
        ejob["job_id"] = contract.job_id(ejob)
        epath = os.path.join(work, "ebmc-survivor.json")
        contract.atomic_write_json(epath, ejob)
        eroot = os.path.join(work, "ebmc-survivor")
        aid, adir = att_dir(eroot)
        verified, view = contract.snapshot_inputs(json.load(open(epath)),
                                                  eroot, adir)
        budget = Budget(mono(), 60.0, 2.0)
        supervisor = StubbornSupervisor(budget)
        context = Context(json.load(open(epath)), view, budget, supervisor,
                          os.path.join(adir, "engine"),
                          {"name": "ebmc", "method": "bmc",
                           "solver": "builtin"}, {},
                          control_path=os.path.join(adir, "control.json"))
        raw = ebmc_backend.run(context)
        records = (raw.extra or {}).get("stage_records") or []
        check(len(records) == 2,
              "ebmc's ladder recorded both rungs: %s"
              % [r["status"] for r in records])
        check(records[1]["status"] == "NOT-STARTED",
              "the second ebmc rung did NOT start after a survivor: %s"
              % records[1]["status"])
        check("survived its cleanup window" in (records[1].get("reason") or ""),
              "and it says why: %r" % records[1].get("reason"))
        supervisor.reap_all(budget.cleanup_deadline())

        print("== I. nothing is still solving after the deadline")
        path = retune(base, work, "after", timeout_s=6.0,
                      ladder=[["r1", "bmc", DEEP, None]])
        runner = launch(path, os.path.join(work, "after"))
        sid = backend_session(runner.pid)
        runner.wait(timeout=120)
        check(sid is None or att.session_members(sid) == [],
              "no solver of that attempt is alive once the Result is written")
        done = result_of(os.path.join(work, "after"))
        check(done["timing"]["elapsed_s"] <= 6.0 + margin,
              "and it took its budget plus one margin: %.3fs"
              % done["timing"]["elapsed_s"])
        check(done["timing"]["cleanup"]["s"] is None or
              done["timing"]["cleanup"]["s"] <= margin + 0.5,
              "the cleanup itself fitted the margin: %s"
              % done["timing"]["cleanup"]["s"])

    return report.finish()


if __name__ == "__main__":
    sys.exit(main())
