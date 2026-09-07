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
from engines import attempt as att            # noqa: E402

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
        check([s["status"] for s in stages[1:]] == ["NOT-STARTED"] * 2,
              "rungs 2 and 3 say NOT-STARTED rather than disappearing")
        check(all(s.get("reason") for s in stages[1:]),
              "and each says why")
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
        check(len(stages) == 3 and all(s["status"] == "TIMEOUT" for s in stages),
              "all three rungs ran and each hit its own 3s cap")
        check(all(s["wall_limit_s"] == 3 for s in stages),
              "the cap is the rung's own, with no total limit to shrink it")
        check(all(s["remaining_at_start_s"] is None for s in stages),
              "and `remaining' is null, because there is nothing remaining OF")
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
