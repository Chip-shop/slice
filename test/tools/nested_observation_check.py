#!/usr/bin/env python3
"""Sourced two-hop observation checks; never edit benchmark or fake Results."""
import argparse
import copy
import hashlib
import json
import os
import resource
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
import sby_engine as sby
from observation_binding import BindingError, instrument, verify_additions, verify_readback
from observation_test_support import development_readback


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--labels", nargs="+", default=["p_internal_identity", "p_wrong_sibling"])
    args = parser.parse_args()
    work = Path(args.out).resolve()
    work.mkdir(parents=True, exist_ok=False)
    checks = []
    run_started = time.monotonic()

    def save(path, value):
        Path(path).write_text(json.dumps(value, indent=2) + "\n")

    def check(ok, name, detail=None):
        checks.append(dict(name=name, passed=bool(ok), detail=detail))
        save(work / "checks.json", checks)
        assert ok, name

    identities = {str(p.relative_to(ROOT)): sha(p) for p in
                  [Path(os.environ.get("CONSFLOW_BUILD_DIR", str(ROOT / "build"))) / "veval", Path(__file__), *sorted((ROOT / "scripts").rglob("*.py"))]}
    save(work / "implementation.json", identities)

    def command(name, argv):
        # This driver is used only in an exclusive unit solver window.
        available = int(next(x.split()[1] for x in Path("/proc/meminfo").read_text().splitlines()
                             if x.startswith("MemAvailable:"))) * 1024
        assert available >= 30 * 1024**3, "host reserve below 30GiB"
        started = time.monotonic()
        argv = [str(x) for x in argv]
        remaining = 300 - (time.monotonic() - run_started)
        assert remaining > 0, "exclusive shadow window active cap"
        def limits():
            resource.setrlimit(resource.RLIMIT_AS, (8 * 1024**3, 8 * 1024**3))
        done = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True, timeout=min(120, remaining), preexec_fn=limits)
        (work / (name + ".stdout")).write_text(done.stdout)
        (work / (name + ".stderr")).write_text(done.stderr)
        save(work / (name + ".command.json"), dict(argv=argv, cwd=str(ROOT), exit=done.returncode,
             wall_s=time.monotonic() - started, MemAvailable_before_bytes=available,
             implementation_sha256=sha(work / "implementation.json")))
        assert done.returncode == 0, done.stderr
        return done.stdout

    source = ROOT / "test/corpora/nested-observation/nested_observation_unit.sv"
    design = ROOT / "test/corpora/nested-observation/pe-pair-design.v"
    expectations = {"p_internal_identity": "proved", "p_wrong_sibling": "refuted",
                    "p_input_binding": "proved", "p_output_capture": "proved", "p_internal_hold": "proved"}
    save(work / "expectations.json", dict(before_backend=True, source=str(source), source_sha256=sha(source),
         design=str(design), design_sha256=sha(design), answers=expectations,
         scope="test-only consumption mechanism, not new architecture properties"))

    def generate(name, rtl, src=source, top="nested_observation_spec"):
        target_instance = top + ".u_dut"
        lane = work / name
        command(name + "-transport", [Path(os.environ.get("CONSFLOW_BUILD_DIR", str(ROOT / "build"))) / "veval", "transport", src, rtl,
                "--top", top, "--config", ROOT / "test/corpora/nested-observation/unit.toml", "--out", lane / "products", "--log", lane / "log"])
        command(name + "-jobs", [sys.executable, ROOT / "scripts/consflow_jobs.py", "--out", lane / "products",
                "--log", lane / "log", "--design", rtl, "--jobs", lane / "jobs", "--engine", "sby",
                "--method", "smtbmc", "--solver", "boolector", "--timeout", "30", "--memory", "8",
                "--ladder", '[["prove_d5","prove",5,null]]'])
        return lane, read(lane / "jobs/index.json")

    def attempt(lane, index, label, target_instance="nested_observation_spec.u_dut"):
        row = next(x for x in index["jobs"] if x["label"] == label and x["instance"] == target_instance)
        stdout = command(lane.name + "-" + label, [sys.executable, ROOT / "scripts/engine_adapter.py", "run",
                          "--job", lane / "jobs" / row["file"], "--out", lane / "attempts"])
        path = Path(stdout.strip().split("\t")[-1])
        result = read(path)
        cell = read(path.parent / "engine/cell.json")
        audit = development_readback(path.parent)
        check(audit.get("schema") == "consflow-observation-binding/1", label + ": actual nested audit", audit)
        phases = [audit["preprocess"]]
        check(len(phases) == 1 and all(x.get("exit_code") == 0 and x["address_space_bytes"] == 8 * 1024**3 for x in phases),
              label + ": native preprocessing use8GiB")
        check(0 < phases[0]["remaining_at_start_s"] <= 30,
              label + ": preprocessing keeps a single decreasing deadline")
        check(bool(audit.get("json_bit_bijections_by_module")), label + ": per-module actual readback mappings")
        before, after = read(audit["before"]), read(audit["routed"])
        verify_additions(before, after, audit["additions"])
        verify_readback(after, read(audit["after"]))
        check(result["resources"]["peak_memory"].get("value_kb", 0) > 0, label + ": actual preprocessing/formal peak")
        cell["observations"] = audit
        return result, cell, read(lane / "jobs" / row["file"])

    lane, index = generate("original", design)
    results = {}
    saved = None
    for label in args.labels:
        expected = expectations[label]
        result, cell, job = attempt(lane, index, label)
        results[label] = dict(verdict=result["verdict"], path=result["attempt_dir"])
        check(result["verdict"] == expected, label + ": actual expected answer", result["reason"])
        if label == "p_internal_identity":
            saved = result, cell, job
            typed_lane, typed_index = generate("signed-nonzero", ROOT / "test/corpora/nested-observation/nested-range-design.v",
                  ROOT / "test/corpora/nested-observation/nested_range_spec.sv", "nested_range_spec")
            typed_result, typed_cell, _ = attempt(typed_lane, typed_index, "p_hold", "nested_range_spec.u_dut")
            check(typed_result["verdict"] == "proved", "two-hop signed nonzero hold actually proves", typed_result["reason"])
            mapped = typed_cell["observations"]["mapping"]
            check(len(mapped) == 1 and mapped[0]["actual"] == dict(width=4, signed=True, offset=8, increasing=False),
                  "actual nested alias preserves signed nonzero declaration")
        if label == "p_internal_hold":
            text = (Path(result["attempt_dir"]) / "engine/top.v").read_text()
            check("reg [15:0]" in text, "actual nested whole-register past is16bit")
    result, cell, job = saved
    audit = cell["observations"]
    check(all(len(x["chain"]) == 2 for x in audit["mapping"]), "selected target+real assumption traverse two original cells")
    before = read(audit["before"])
    observations = [dict(x) for x in audit["mapping"]]
    input_observation = dict(observations[0], relative="group.left.pe_enabled", width=1,
                             signed=False, offset=0, increasing=False, parameters={})
    _, input_audit = instrument(before, audit["module"], [input_observation])
    input_mapping = input_audit["mapping"][0]
    check(input_mapping["leaf_kind"] == "input" and
          input_mapping["original_input_parent_connection"] is not None,
          "actual nested input aliases its original driven parent connection")
    edge = input_mapping["chain"][-1]
    for value, name in [("x", "unknown"), (1000000000, "disconnected")]:
        broken = copy.deepcopy(before)
        broken["modules"][edge["parent_module"]]["cells"][edge["cell"]]["connections"]["pe_enabled"] = [value]
        try:
            instrument(broken, audit["module"], [input_observation])
        except BindingError as exc:
            check("parent connection" in str(exc), name + ": nested input parent binding refuses", str(exc))
        else:
            check(False, name + ": nested input must refuse")
    collided = copy.deepcopy(before)
    primitive = next(cell for module in before["modules"].values() for cell in module["cells"].values()
                     if cell["type"] not in before["modules"])
    collided["modules"][audit["module"]]["cells"]["veval_observe_h0"] = copy.deepcopy(primitive)
    try:
        instrument(collided, audit["module"], observations)
    except BindingError as exc:
        check("collision" in str(exc), "existing cell observation-name collision refuses", str(exc))
    else:
        check(False, "cell observation-name collision must refuse")
    shared = copy.deepcopy(before)
    right_edge = next(row for row in observations[0]["chain"] if row["cell"] in ("left", "right"))
    shared["modules"][right_edge["parent_module"]]["cells"]["same_type_other"] = copy.deepcopy(
        shared["modules"][right_edge["parent_module"]]["cells"][right_edge["cell"]])
    try:
        instrument(shared, audit["module"], observations)
    except BindingError as exc:
        check("shared observation module unsupported" in str(exc), "shared affected module signature refuses", str(exc))
    else:
        check(False, "shared affected module must refuse")
    mutations = {
        "missing-cell": lambda x: x[0].update(relative="group.missing._04_"),
        "missing-object": lambda x: x[0].update(relative="group.left.absent"),
        "wrong-width": lambda x: x[0].update(width=2),
        "wrong-sign": lambda x: x[0].update(signed=True),
        "wrong-offset": lambda x: x[0].update(offset=1),
        "wrong-direction": lambda x: x[0].update(increasing=True),
        "unverified-parameter": lambda x: x[0].update(parameters={"NOT_ACTUAL_PARAMETER": "2"}),
    }
    for name, change in mutations.items():
        items = copy.deepcopy(observations); change(items)
        try:
            instrument(before, audit["module"], items)
        except BindingError as exc:
            check(True, name + ": actual JSON refuses before formal", str(exc))
        else:
            check(False, name + ": must refuse")
    routed = read(audit["routed"])
    added = audit["additions"][0]
    routed["modules"][added["module"]]["ports"][added["output"]]["bits"] = ["0"] * observations[0]["width"]
    try:
        verify_additions(before, routed, audit["additions"])
    except BindingError as exc:
        check(True, "fake output disconnected from original object refuses", str(exc))
    else:
        check(False, "fake output must refuse")
    save(work / "summary.json", dict(passed=len(checks), checks=checks, results=results,
         scope="sourced nested observation, actual Results and per-module instrumentation audits"))
    print("PASS %d/%d" % (len(checks), len(checks)))


if __name__ == "__main__":
    main()
