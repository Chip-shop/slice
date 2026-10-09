#!/usr/bin/env python3
"""Hand-vector checks for the native C++ SVA monitor helper.

TEST ONLY.  The stimulus below is deliberately independent of monitor
construction: expected verdicts are literal hand-written rows, and Yosys SAT
checks each sampled prefix.  The source forms are taken from:

* test/tools/sva_crosscheck/implication.sv (## delays, |->, |=>)
* test/tools/sva_crosscheck/sequence_ops.sv (throughout)
* test/tools/abort_window_unit.sv (disable iff over a multi-cycle window)
* test/tools/sva/sampled.sv ($past depths)
* Tiny's a ##1 b |-> ##1 c and Coral's always[1:1] ##1 forms, as identified
  in the native-monitor implementation task.

Run: python3 test/tools/native_sva_check.py
Optional: SVA_HELPER=/absolute/path/to/consflow_sva_monitor YOSYS=/path/to/yosys
"""

import os
import shutil
import subprocess
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
HELPER = os.environ.get("SVA_HELPER", os.path.join(ROOT, "build", "consflow_sva_monitor"))
YOSYS = os.environ.get(
    "YOSYS", shutil.which("yosys") or
    os.path.expanduser("~/.local/oss-cad-suite/bin/yosys"))
TIMEOUT = 30
PREFIX = "veval_sva_0"


def run(args, timeout=TIMEOUT):
    return subprocess.run(args, cwd=ROOT, text=True, capture_output=True,
                          timeout=timeout)


def vectors(signals, rows):
    """Expand {cycle: {signal: value}} into explicit two-state samples."""
    return [{signal: int(row.get(signal, 0)) for signal in signals}
            for row in rows]


def case(name, prop, signals, rows, expected, source):
    assert len(rows) == len(expected), name
    return {"name": name, "prop": prop, "signals": signals,
            "rows": vectors(signals, rows), "expected": expected,
            "source": source}


IMPL = "test/tools/sva_crosscheck/implication.sv"
OPS = "test/tools/sva_crosscheck/sequence_ops.sv"
ABORT = "test/tools/abort_window_unit.sv"
PAST = "test/tools/sva/sampled.sv"
TINY = "Tiny source shape: (a ##1 b) |-> ##1 c"
CORAL = "Coral source shape: always[1:1] ##1 (reset throughout sequence)"

CASES = [
    case("delay1-hit", "a |-> ##1 b", ["a", "b"],
         [{"a": 1}, {"b": 1}], [1, 1], IMPL),
    case("delay1-miss", "a |-> ##1 b", ["a", "b"],
         [{"a": 1}, {}, {}], [1, 0, 0], IMPL),
    case("delay2-hit", "a |-> ##2 b", ["a", "b"],
         [{"a": 1}, {}, {"b": 1}], [1, 1, 1], IMPL),
    case("delay2-off-by-one", "a |-> ##2 b", ["a", "b"],
         [{"a": 1}, {"b": 1}, {}], [1, 1, 0], IMPL),
    case("range-min", "a |-> ##[1:3] b", ["a", "b"],
         [{"a": 1}, {"b": 1}, {}, {}], [1, 1, 1, 1], IMPL),
    case("range-middle", "a |-> ##[1:3] b", ["a", "b"],
         [{"a": 1}, {}, {"b": 1}, {}], [1, 1, 1, 1], IMPL),
    case("range-max", "a |-> ##[1:3] b", ["a", "b"],
         [{"a": 1}, {}, {}, {"b": 1}], [1, 1, 1, 1], IMPL),
    case("range-zero-excluded", "a |-> ##[1:3] b", ["a", "b"],
         [{"a": 1, "b": 1}, {}, {}, {}], [1, 1, 1, 0], IMPL),
    case("range-too-late", "a |-> ##[1:3] b", ["a", "b"],
         [{"a": 1}, {}, {}, {}, {"b": 1}], [1, 1, 1, 0, 0], IMPL),
    case("sequence-overlap-next", "(a ##1 b) |-> ##1 c",
         ["a", "b", "c"], [{"a": 1}, {"b": 1}, {"c": 1}],
         [1, 1, 1], TINY),
    case("sequence-overlap-wrong-tick", "(a ##1 b) |-> ##1 c",
         ["a", "b", "c"], [{"a": 1}, {"b": 1}, {}, {"c": 1}],
         [1, 1, 0, 0], TINY),
    case("sequence-nonoverlap-next", "(a ##1 b) |=> c",
         ["a", "b", "c"], [{"a": 1}, {"b": 1}, {"c": 1}, {}],
         [1, 1, 1, 1], TINY),
    case("sequence-nonoverlap-wrong-tick", "(a ##1 b) |=> c",
         ["a", "b", "c"], [{"a": 1}, {"b": 1, "c": 1}, {}, {}],
         [1, 1, 0, 0], TINY),
    case("overlap-both-obligations", "a |-> ##1 b", ["a", "b"],
         [{"a": 1}, {"a": 1, "b": 1}, {"b": 1}], [1, 1, 1], IMPL),
    case("overlap-one-missed", "a |-> ##1 b", ["a", "b"],
         [{"a": 1}, {"a": 1, "b": 1}, {}], [1, 1, 0], IMPL),
    case("throughout-all-high", "a |-> (g throughout (one ##1 one ##1 one))",
         ["a", "g", "one"], [{"a": 1, "g": 1, "one": 1},
                               {"g": 1, "one": 1}, {"g": 1, "one": 1}],
         [1, 1, 1], OPS),
]

# Each low point is a separate negative to catch endpoint and interior errors.
for tick in range(3):
    rowset = [{"a": 1, "g": 1, "one": 1}, {"g": 1, "one": 1},
              {"g": 1, "one": 1}]
    rowset[tick]["g"] = 0
    CASES.append(case("throughout-low-%d" % tick,
                      "a |-> (g throughout (one ##1 one ##1 one))",
                      ["a", "g", "one"], rowset,
                      [1] * tick + [0] * (3 - tick), OPS))

# The reset-throughout shape is independently present in the Coral properties;
# keep its source-style atom name rather than relying only on the generic `g'.
CASES.append(case(
    "coral-reset-throughout",
    "a |-> (reset throughout (one ##1 one ##1 one))",
    ["a", "reset", "one"],
    [{"a": 1, "reset": 1, "one": 1},
     {"reset": 1, "one": 1}, {"reset": 1, "one": 1}],
    [1, 1, 1], CORAL))
for tick in range(3):
    rowset = [{"a": 1, "reset": 1, "one": 1},
              {"reset": 1, "one": 1}, {"reset": 1, "one": 1}]
    rowset[tick]["reset"] = 0
    CASES.append(case("coral-reset-throughout-low-%d" % tick,
                      "a |-> (reset throughout (one ##1 one ##1 one))",
                      ["a", "reset", "one"], rowset,
                      [1] * tick + [0] * (3 - tick), CORAL))

# Coral's bounded always[1:1] form, with the ##1 sequence preserved beneath
# the operator.  It checks the next sampled start and its following endpoint.
CASES.extend([
    case("coral-always1-delay-hit", "always[1:1] (a ##1 b)",
         ["a", "b"], [{}, {"a": 1}, {"a": 1, "b": 1},
                       {"a": 1, "b": 1}],
         [1, 1, 1, 1], CORAL),
    case("coral-always1-delay-miss", "always[1:1] (a ##1 b)",
         ["a", "b"], [{}, {"a": 1}, {"a": 1}, {"a": 1, "b": 1}],
         [1, 1, 0, 0], CORAL),
])

# disable iff is sampled on the start, every pending cycle, and the due cycle.
ABORT_PROP = "disable iff (rst) (a |-> ##[1:3] b)"
CASES.extend([
    case("abort-at-start", ABORT_PROP, ["rst", "a", "b"],
         [{"rst": 1, "a": 1}, {}, {}, {}], [1, 1, 1, 1], CORAL),
    case("abort-in-middle", ABORT_PROP, ["rst", "a", "b"],
         [{"a": 1}, {"rst": 1}, {}, {}], [1, 1, 1, 1], ABORT),
    case("abort-at-deadline", ABORT_PROP, ["rst", "a", "b"],
         [{"a": 1}, {}, {"rst": 1}, {}], [1, 1, 1, 1], CORAL),
    case("abort-restart-new-obligation", ABORT_PROP, ["rst", "a", "b"],
         [{"a": 1}, {"rst": 1}, {"a": 1}, {"b": 1}],
         [1, 1, 1, 1], ABORT),
    case("abort-restart-new-obligation-miss", ABORT_PROP, ["rst", "a", "b"],
         [{"a": 1}, {"rst": 1}, {"a": 1}, {}, {}, {}],
         [1, 1, 1, 1, 1, 0], ABORT),
])

# EBMC's frozen two-state semantics initializes sampled history with the
# expression type's default value (zero); these rows pin depths 0, 1 and 2.
for depth in range(3):
    prop = "a |-> $past(b, %d)" % depth
    if depth == 0:
        rows = [{"a": 0, "b": 1}, {"a": 1, "b": 1},
                {"a": 1, "b": 0}, {"a": 0, "b": 1}]
        expected = [1, 1, 0, 0]
    elif depth == 1:
        rows = [{"a": 0, "b": 1}, {"a": 1, "b": 0},
                {"a": 1, "b": 0}, {"a": 0, "b": 1}]
        expected = [1, 1, 0, 0]
    else:
        rows = [{"a": 0, "b": 1}, {"a": 0, "b": 0},
                {"a": 1, "b": 1}, {"a": 1, "b": 0},
                {"a": 0, "b": 1}]
        expected = [1, 1, 1, 0, 0]
    CASES.append(case("past-depth-%d" % depth, prop, ["a", "b"], rows,
                      expected, PAST))
    if depth:
        CASES.append(case("past-default-zero-depth-%d" % depth, prop,
                          ["a", "b"], [{"a": 1, "b": 1}], [0], PAST))


def source_file(path, signals, prop):
    ports = ", ".join(["input logic clk"] +
                       ["input logic %s" % signal for signal in signals])
    with open(path, "w") as out:
        out.write("module consflow_sva_input(%s);\n" % ports)
        out.write("  property_case: assert property (@(posedge clk) %s);\n" % prop)
        out.write("endmodule\n")


def metadata(path):
    result = {}
    with open(path) as handle:
        for line in handle:
            fields = line.rstrip("\n").split("\t", 1)
            if len(fields) == 2:
                result[fields[0]] = fields[1]
    return result


def run_case(test, work):
    case_dir = os.path.join(work, test["name"])
    os.makedirs(case_dir)
    source = os.path.join(case_dir, "property.sv")
    source_file(source, test["signals"], test["prop"])
    helper = run([HELPER, "--top", "consflow_sva_input", "--prefix", PREFIX,
                  "--out", case_dir, source])
    if helper.returncode:
        raise RuntimeError("%s helper failed: %s" % (test["name"], helper.stderr[-1800:]))
    meta = metadata(os.path.join(case_dir, "monitor.tsv"))
    ok = meta.get("expr")
    if not ok:
        raise RuntimeError("%s helper omitted monitor expr" % test["name"])

    ports = ", ".join(["input wire clk", "output wire monitor_ok"] +
                       ["input wire %s" % signal for signal in test["signals"]])
    wrapper = os.path.join(case_dir, "check.v")
    with open(wrapper, "w") as out:
        out.write("module check(%s);\n" % ports)
        out.write(open(os.path.join(case_dir, "monitor.v")).read())
        out.write("  assign monitor_ok = %s;\nendmodule\n" % ok)

    result = []
    for end, expected in enumerate(test["expected"], 1):
        args = [YOSYS, "-p", "read_verilog -formal -sv %s; prep -top check; "
                "sat -seq %d" % (wrapper, end)]
        for frame, row in enumerate(test["rows"][:end], 1):
            for signal in test["signals"]:
                args[-1] += " -set-at %d %s %d" % (frame, signal, row[signal])
        args[-1] += " -prove monitor_ok %d -prove-skip %d -show monitor_ok" % (
            expected, end - 1)
        done = run(args)
        success = "SUCCESS" in done.stdout and "FAIL" not in done.stdout
        result.append(success)
        if not success:
            detail = (done.stderr + "\n" + done.stdout)[-900:]
            raise RuntimeError("%s prefix t=%d expected monitor_ok=%d; Yosys did not prove it:\n%s"
                               % (test["name"], end - 1, expected, detail))
    return meta, result


def main():
    if not os.path.isfile(HELPER) or not os.access(HELPER, os.X_OK):
        raise SystemExit("native SVA helper not executable: %s" % HELPER)
    if not shutil.which(YOSYS):
        raise SystemExit("Yosys not found: %s" % YOSYS)
    failures = 0
    with tempfile.TemporaryDirectory(prefix="native-sva-") as work:
        for test in CASES:
            try:
                meta, checks = run_case(test, work)
                print("PASS %-38s mode=%s steps=%d source=%s" %
                      (test["name"], meta.get("mode", "?"), len(checks), test["source"]))
            except (RuntimeError, subprocess.TimeoutExpired) as error:
                failures += 1
                print("FAIL %-38s %s" % (test["name"], error))
    print("%d cases, %d failures" % (len(CASES), failures))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
