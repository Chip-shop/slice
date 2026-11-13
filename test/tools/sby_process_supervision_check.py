#!/usr/bin/env python3
"""Small checks for process ownership being independent from solve budgets."""

import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "sby_engine", ROOT / "scripts" / "sby_engine.py")
ENGINE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ENGINE)


def main():
    failures = []
    checks = 0

    def expect(ok, message):
        nonlocal checks
        checks += 1
        if not ok:
            failures.append(message)

    expect(ENGINE.process_session_owned({"process_supervised": True}),
           "process_supervised must enable inherited-session ownership")
    expect(not ENGINE.process_session_owned({"supervised": False}),
           "ordinary legacy request must not claim inherited-session ownership")

    original_setsid = os.setsid
    calls = []
    try:
        os.setsid = lambda: calls.append("setsid")
        ENGINE.child_limits_factory(0, False, True)()
        expect(not calls,
               "process_supervised child must inherit, not detach from, its owner session")
        ENGINE.child_limits_factory(0, False, False)()
        expect(calls == ["setsid"],
               "ordinary legacy child must retain its private-session behavior")
    finally:
        os.setsid = original_setsid

    # The process ownership flag must not activate supervised's fractional
    # stage-cap or wall-only wait policy.
    request = {"wall_limit_s": 9.7}
    request_with_ownership = {**request, "process_supervised": True}
    stage = ["bmc", "bmc", 3]
    legacy_cap = ENGINE.stage_cap(request, stage, False)
    owned_cap = ENGINE.stage_cap(request_with_ownership, stage, False)
    supervised_cap = ENGINE.stage_cap(request_with_ownership, stage, True)
    expect(legacy_cap == 9 and owned_cap == legacy_cap,
           "process_supervised changed the legacy integer stage cap")
    expect(supervised_cap == 9.7,
           "the distinct supervised flag no longer selects its exact cap")
    expect(ENGINE.stage_wait_timeout(legacy_cap, False) == 39,
           "process ownership must preserve legacy wall+30 solve grace")
    expect(ENGINE.stage_wait_timeout(supervised_cap, True) == supervised_cap,
           "supervised wait remains tied to the supervised budget mode")

    # A private helper session exercises the real process-table/reaper path:
    # its rung and grandchild create separate PGIDs but retain the same SID.
    real_cancel_script = r'''
import json, os, subprocess, sys
from pathlib import Path
root = Path(sys.argv[1])
spec = __import__("importlib.util", fromlist=["spec_from_file_location"])
module_spec = spec.spec_from_file_location("sby_engine", root / "scripts" / "sby_engine.py")
engine = spec.module_from_spec(module_spec); module_spec.loader.exec_module(engine)
child = ("import os,signal; os.setpgid(0,0); g=os.fork(); "
         "(os.setpgid(0,0), signal.pause()) if g==0 else None; "
         "print(str(os.getpid())+' '+str(g),flush=True); signal.pause()")
proc = subprocess.Popen([sys.executable, "-c", child], stdout=subprocess.PIPE,
                        text=True, preexec_fn=os.setpgrp)
ready = proc.stdout.readline().strip().split()
rc, reaped = engine.cancel_stage(proc, {"cleanup_margin_s": 1.0}, True)
print(json.dumps({"ready": len(ready)==2, "returncode": rc,
                  "record": reaped, "sid": os.getsid(0)}))
'''
    # The Python adapter reaper depends on Linux /proc. The native macOS
    # reaper has its own real cross-group regression (macos_solver_session).
    if sys.platform.startswith("linux"):
        real_cancel = subprocess.run(
            [sys.executable, "-c", real_cancel_script, str(ROOT)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            timeout=5, start_new_session=True, check=False)
        try:
            cancellation = json.loads(real_cancel.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            cancellation = {}
        cancel_record = cancellation.get("record") or {}
        expect(real_cancel.returncode == 0 and cancellation.get("ready") and
               cancellation.get("returncode") is not None and
               cancel_record.get("status") == "reaped" and
               cancel_record.get("survivors") == [],
               "real process_supervised cancellation reaps members across PGIDs and records returncode")

    # This synthetic failed reaper record isolates the ladder safety decision;
    # the platform-specific lifecycle tests separately cover session cleanup.
    record = {"stages": [{"stage": "first", "status": "TIMEOUT"}]}
    stages = [("first", "prove", 3), ("second", "prove", 6),
              ("third", "bmc", 9)]
    failed_stage = {"stage": "first", "reaped": {
        "status": "incomplete: 1 process(es) still alive",
        "survivors": [{"pid": 424242}]}}
    reason = ENGINE.stop_after_unconfirmed_cleanup(record, stages, 0, failed_stage)
    expect(reason is not None and
           [stage["status"] for stage in record["stages"][1:]] ==
           ["NOT-STARTED", "NOT-STARTED"] and
           all("cleanup" in stage["reason"] for stage in record["stages"][1:]),
           "mocked unconfirmed cleanup marks later ladder stages NOT-STARTED")

    # A hand-run request must be refused before any attempt to reap the
    # invoking shell's session. This test itself is not a session leader.
    with tempfile.TemporaryDirectory() as temp:
        request_path = Path(temp) / "request.json"
        request_path.write_text(json.dumps({"process_supervised": True}))
        original_getsid = os.getsid
        try:
            # Simulate an ordinary nonleader caller deterministically, so this
            # safety refusal always runs even when the test runner is a leader.
            os.getsid = lambda _pid: -1
            error = io.StringIO()
            with contextlib.redirect_stderr(error):
                rc = ENGINE.cell(SimpleNamespace(request=str(request_path)))
        finally:
            os.getsid = original_getsid
        expect(rc != 0 and "setsid python3 scripts/sby_engine.py cell --request" in error.getvalue(),
               "manual process_supervised request was not explicitly refused with a reproducible command")

    for failure in failures:
        print("FAIL " + failure)
    print("sby process supervision check: %d/%d passed" % (checks - len(failures), checks))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
