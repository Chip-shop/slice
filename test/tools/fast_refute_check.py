#!/usr/bin/env python3
"""Exercise hierarchical BMC on existing PLENA/Coral unit hardware.

Hardware is extracted byte-for-byte from the named corpora. Immediate
assertion harnesses encode their existing safety properties for stock Yosys.
Generated files and measured results live under experiment/ only.
"""

import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time


ROOT = Path(__file__).resolve().parents[2]
OSS = Path(os.environ.get("OSS_CAD_BIN", Path.home() / ".local/oss-cad-suite/bin"))
ENV = dict(os.environ, PATH=str(OSS) + os.pathsep + os.environ.get("PATH", ""),
           PYTHONDONTWRITEBYTECODE="1")


def command(args, cwd, log, expected_return=0):
    start = time.monotonic()
    proc = subprocess.Popen(args, cwd=cwd, env=ENV, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, start_new_session=True)
    try:
        output, _ = proc.communicate(timeout=45)
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        output, _ = proc.communicate()
        log.write_bytes(output)
        raise
    log.write_bytes(output)
    if proc.returncode != expected_return:
        raise AssertionError(f"Command failed ({proc.returncode}): {args}\n{log.read_text()[-6000:]}")
    return round((time.monotonic() - start) * 1000, 3)


def harnesses():
    design = (ROOT / "test/tools/derived_premise_unit.sv").read_text()
    hardware, wrapper = design.split("module derived_premise_unit", 1)
    header = "module fr_case" + wrapper.split(";", 1)[0] + ";\n"
    instance = wrapper.split("    derived_premise_design u_dut", 1)[1].split(";", 1)[0]
    prefix = header + "    derived_premise_design dut" + instance + ";\n"
    capacity = [
        ("clamped", "u_clamped", "clamped_capacity_o", "bounded-clean"),
        ("netlist_clamped", "u_netlist", "netlist_capacity_o", "bounded-clean"),
        ("loose", "u_free", "loose_capacity_o", "refuted"),
    ]
    result = []
    for name, seed, signal, expected in capacity:
        body = prefix + f"  always @(posedge clk) assert({signal} <= 4'd8);\nendmodule\n"
        result.append((name, hardware, body, "dut/" + seed, expected))
    for name, expected in (("tied", "bounded-clean"), ("untied", "refuted")):
        body = (prefix + "  reg past_valid = 0;\n  always @(posedge clk) begin\n"
                "    past_valid <= 1;\n"
                f"    if (past_valid && $past(!rst && !data_{name}_in)) assert(!{name}_out);\n"
                "  end\nendmodule\n")
        result.append((name, hardware, body, "dut/u_" + name, expected))
    hardware = (ROOT / "test/tools/sby_unit_design.v").read_text()
    prefix = """module fr_case(input clk, rst, clear_accumulator,
    system_top_valid, system_left_valid, elem, output acc_out, seen);
  sby_acc_array dut(.clk(clk), .rst(rst), .clear_accumulator(clear_accumulator),
    .system_top_valid(system_top_valid), .system_left_valid(system_left_valid),
    .elem(elem), .acc_out(acc_out), .seen(seen));
  reg past_valid = 0;
  always @(posedge clk) begin
    past_valid <= 1;
    assume(!rst);
"""
    for name, condition, consequent, expected in (
            ("clear", "clear_accumulator", "!acc_out", "bounded-clean"),
            ("stream", "system_top_valid && system_left_valid", "acc_out", "refuted")):
        body = prefix + f"    if (past_valid && $past({condition})) assert({consequent});\n  end\nendmodule\n"
        result.append((name, hardware, body, "dut/u_pe", expected))
    hardware = (ROOT / "test/tools/sby_paths_design.v").read_text()
    wrapper = (ROOT / "test/tools/sby_paths_unit.sv").read_text().split("module sby_paths_unit", 1)[1]
    header = "module fr_case" + wrapper.split(";", 1)[0] + ";\n"
    instance = wrapper.split("    sby_paths_array u_dut", 1)[1].split(";", 1)[0]
    prefix = (header + "    sby_paths_array dut" + instance + ";\n" +
              "  reg past_valid = 0;\n  always @(posedge clk) begin\n"
              "    past_valid <= 1;\n    assume(rst);\n")
    for name, seed, condition, consequent, expected in (
            ("paths_clear", "u_pe_a", "clear_accumulator", "!acc_out_a", "bounded-clean"),
            ("paths_stream", "u_pe_b", "system_top_valid && system_left_valid", "acc_out_b", "refuted")):
        body = prefix + f"    if (past_valid && $past({condition})) assert({consequent});\n  end\nendmodule\n"
        result.append((name, hardware, body, "dut/" + seed, expected))
    return result


def prepare(out):
    cases = []
    for name, hardware, body, seed, expected in harnesses():
        work = out / name
        work.mkdir()
        (work / "design.sv").write_text(hardware)
        (work / "property.sv").write_text(
            "// Existing property from derived_premise_unit.sv, prove_verdicts_unit.sv, or sby_paths_unit.sv.\n" + body)
        (work / "case.sby").write_text(f"""[tasks]
prep
stock
engine

[options]
prep: mode prep
prep: make_model smt2
~prep: mode bmc
~prep: depth 8
~prep: expect {'fail' if expected == 'refuted' else 'pass'}
timeout 30

[engines]
stock: smtbmc z3
engine: fast_refute --seed {seed} --strategy core z3

[script]
read_verilog -sv -formal design.sv property.sv
prep -top fr_case

[files]
design.sv
property.sv
""")
        command(["bash", str(ROOT / "scripts/sby_dev.sh"), "-d", str(work / "prep"),
                 "case.sby", "prep"], work, work / "prep.log")
        cases.append(dict(name=name, work=str(work), seed=seed, expected=expected))
    return cases


def check_partition(model_path, seed, output):
    sys.path.insert(0, str(ROOT / "third_party/sby/sbysrc"))
    from sby_fast_refute import Search, argument_parser, conjunction
    args = argument_parser().parse_args([str(model_path), "--seed", seed, "--output", str(output)])
    search = Search(model_path.read_text(), args)
    try:
        for frame in (0, 1):
            search.definitions.ensure("|" + search.model.top + "_s|")
            search.smt.write(f"(declare-fun fr_s{frame} () |{search.model.top}_s|)")
            partition = conjunction([search.model.at(search.model.mandatory, frame)] +
                                    [search.model.at(group, frame) for group in search.model.groups.values()])
            search.definitions.ensure([search.model.original(frame), partition])
            search.smt.write("(push 1)")
            search.assert_expr(["not", ["=", search.model.original(frame), partition]])
            assert search.smt.check_sat() == "unsat", "Partition changes the full model"
            search.smt.write("(pop 1)")
    finally:
        search.close()


def replay(result, model, work):
    """Ask unmodified SMTBMC to refute the original assertion on our trace."""
    lines = []
    for frame, values in enumerate(result["trace"]):
        lines.append(f"state {frame}")
        for name, bits in values.items():
            if not name.startswith(".:"):
                continue
            name = name[2:]
            # Pin the source interface; monitor internals are independently computed.
            if name.startswith("$") or name == "past_valid":
                continue
            value = ("true" if bits == "1" else "false") if len(bits) == 1 else "#b" + bits
            lines.append(f"assume (= [{name}] {value})")
    path = work / "replay.smtc"
    path.write_text("\n".join(lines) + "\n")
    command([str(OSS / "yosys-smtbmc"), "-s", "z3", "--noprogress", "-t",
             str(len(result["trace"])), "--smtc", str(path), str(model)],
            work, work / "replay.log", expected_return=1)
    assert "Status: FAILED" in (work / "replay.log").read_text()


def check_unknown(cases, out):
    from sby_fast_refute import Search, argument_parser
    case = next(case for case in cases if case["name"] == "stream")
    model = Path(case["work"]) / "prep/model/design_smt2.smt2"
    results = []
    for phase in ("local", "validate", "confirm"):
        args = argument_parser().parse_args([str(model), "--seed", case["seed"],
                                             "--output", str(out / "unused.json")])
        search = Search(model.read_text(), args, log=lambda *args, **kwargs: None)
        original = search.check
        search.check = lambda current, frame, keys: (
            "unknown" if current == phase else original(current, frame, keys))
        try:
            result = search.run()
            assert result["verdict"] == "unknown" and result["trace"] is None, result
            results.append(dict(phase=phase, reason=result["reason"]))
        finally:
            search.close()
    (out / "unknown-controls.json").write_text(json.dumps(results, indent=2) + "\n")


def check_depths(cases, out):
    case = next(case for case in cases if case["name"] == "stream")
    work = Path(case["work"])
    model = work / "prep/model/design_smt2.smt2"
    driver = ROOT / "third_party/sby/sbysrc/sby_fast_refute.py"
    for depth in (1, 2, 3):
        path = out / f"depth-{depth}.json"
        command([str(OSS / "tabbypy3"), "-B", str(driver), str(model), "--seed", case["seed"],
                 "--depth", str(depth), "--output", str(path)], work, path.with_suffix(".log"))
        result = json.loads(path.read_text())
        assert result["verdict"] == ("refuted" if depth == 3 else "bounded-clean"), result
        command([str(OSS / "yosys-smtbmc"), "-s", "z3", "--noprogress", "-t", str(depth), str(model)],
                work, out / f"depth-{depth}-stock.log", expected_return=1 if depth == 3 else 0)


def check_import_contract(cases, out):
    from sby_fast_refute import (Model, atoms, conjunction, conjuncts, emit,
                                 load_smtio, quoted, referenced_symbols)
    SmtIo, SmtOpts = load_smtio()
    source = (Path(cases[0]["work"]) / "prep/model/design_smt2.smt2").read_text()
    model = Model(source, SmtIo(SmtOpts()))
    comments = "\n".join(line for line in source.splitlines() if line.startswith(";"))
    cell, child = next(iter(model.mods[model.top].cells.items()))
    checks = []
    for kind in "iuth":
        name = quoted(model.top + "_" + kind)
        form = model.defs[name]
        arguments = ("state", "next_state") if kind == "t" else ("state",)
        call = [quoted(child + "_" + kind),
                *[[quoted(model.top + "_h " + cell), arg] for arg in arguments]]
        terms = conjuncts(form[4])
        assert call in terms
        for mode in ("missing", "negative"):
            changed = [term for term in terms if term != call]
            if mode == "negative":
                changed.append(["not", call])
            replacement = [*form[:4], conjunction(changed)]
            mutated = comments + "\n" + "\n".join(
                emit(replacement if item[1] == name else item) for item in model.forms)
            # These are malformed import-contract specimens, not new hardware.
            try:
                Model(mutated, SmtIo(SmtOpts()))
            except ValueError as error:
                assert "child predicates must be positive conjuncts" in str(error), error
                checks.append(dict(predicate=kind, mutation=mode, rejected=True))
            else:
                raise AssertionError(f"Accepted unsupported {kind} hierarchy: {mode}")

    class CountedSymbols(dict):
        visits = 0
        lookups = 0

        def __iter__(self):
            for key in super().__iter__():
                self.visits += 1
                yield key

        def __contains__(self, key):
            self.lookups += 1
            return super().__contains__(key)

    symbols = {form[1]: form for form in model.forms}
    counted = CountedSymbols(symbols)
    token_count = 0
    for form in model.forms:
        tokens = list(atoms(form[2:]))
        token_count += len(tokens)
        assert referenced_symbols(form[2:], counted) == {token for token in tokens if token in symbols}
    assert counted.visits == 0 and counted.lookups == token_count
    (out / "import-contract.json").write_text(json.dumps(
        dict(rejections=checks, definitions=len(symbols), symbol_visits=counted.visits,
             membership_lookups=counted.lookups), indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    out = args.out.resolve()
    if not out.is_relative_to(ROOT / "experiment"):
        raise SystemExit("--out must be under experiment/")
    out.mkdir(parents=True, exist_ok=False)
    os.environ.update(ENV)
    cases = prepare(out)
    rows = []
    driver = ROOT / "third_party/sby/sbysrc/sby_fast_refute.py"
    for case in cases:
        work = Path(case["work"])
        model = work / "prep/model/design_smt2.smt2"
        check_partition(model, case["seed"], work / "partition.json")
        command(["bash", str(ROOT / "scripts/sby_dev.sh"), "-d", str(work / "stock"),
                 "case.sby", "stock"], work, work / "stock.log")
        command(["bash", str(ROOT / "scripts/sby_dev.sh"), "-d", str(work / "engine"),
                 "case.sby", "engine"], work, work / "engine.log")
        engine_result = json.loads((work / "engine/engine_0/result.json").read_text())
        assert engine_result["verdict"] == case["expected"]
        if engine_result["verdict"] == "refuted":
            assert (work / "engine/engine_0/trace.vcd").stat().st_size > 0
            replay(engine_result, model, work)
        variants = [("direct", "boundary", "lazy", "z3"),
                    ("ancestor", "boundary", "lazy", "z3"),
                    ("core", "boundary", "lazy", "z3"),
                    ("core", "active", "lazy", "z3"),
                    ("core", "boundary", "eager", "z3"),
                    ("core", "boundary", "lazy", "cvc5")]
        for strategy, projection, encoding, solver in variants:
            for repeat in range(args.repeat):
                name = f"{strategy}-{projection}-{encoding}-{solver}-{repeat}"
                result_path = work / (name + ".json")
                elapsed = command([str(OSS / "tabbypy3"), "-B", str(driver), str(model),
                                   "--seed", case["seed"], "--strategy", strategy,
                                   "--projection", projection, "--depth", "8",
                                   "--encoding", encoding, "--solver", solver,
                                   "--output", str(result_path)], work, work / (name + ".log"))
                result = json.loads(result_path.read_text())
                assert result["verdict"] == case["expected"], result
                if result["verdict"] == "refuted":
                    assert result["trace"], "A source refutation must have a completed trace"
                if case["name"] in ("clamped", "netlist_clamped", "tied") and strategy != "direct":
                    assert result["refinements"] > 0, "The test must exercise a spurious candidate"
                rows.append(dict(case=case["name"], strategy=strategy, projection=projection,
                                 encoding=encoding, solver=solver,
                                 repeat=repeat, verdict=result["verdict"],
                                 refinements=result["refinements"], active=result["active_groups"],
                                 groups=result["total_groups"], queries=len(result["queries"]),
                                 first_candidate_ms=result["first_candidate_ms"],
                                 first_query_definitions=result["queries"][0]["loaded_definitions"],
                                 total_definitions=result["total_definitions"],
                                 solver_loop_ms=result["elapsed_ms"], wall_ms=elapsed))
        print(f"PASS {case['name']}: {case['expected']}; stock SBY, engine, {len(variants)} variants", flush=True)
        (out / "measurements.json").write_text(json.dumps(rows, indent=2) + "\n")
    check_unknown(cases, out)
    check_depths(cases, out)
    check_import_contract(cases, out)
    print(f"PASS: {len(cases)} sourced cases, 3 UNKNOWN controls, 3 depth boundaries, "
          f"8 import rejections and dependency-scan check; measurements in {out}", flush=True)


if __name__ == "__main__":
    main()
