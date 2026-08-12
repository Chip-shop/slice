#!/usr/bin/env python3
"""make_table.py -- build the motivation-example ladder table.

Reads the outputs of run_ladder.sh (out/<arm>/stderr.txt and
out/<arm>/log/verdicts.json) and emits the final table in markdown
(out/table.md, also printed to stdout) and LaTeX (out/table.tex).

Columns (fixed by ruling):
  depth | instance path | module | flattened lines |
  time & peak-RSS (with assumes) | time & peak-RSS (no assumes)

The flattened-lines column is computed live from the committed netlist by
the subtree method: a module block belongs to an instance's subtree when
the netlist module name's `$'-suffix instance path equals the instance
path or falls under it (the top module `RvvCore' has no suffix and is the
depth-0 block itself).  Line count of a block = lines from its `module'
line through its `endmodule' line, inclusive.
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
OUT = os.path.join(HERE, "out")
NETLIST = os.path.join(REPO, "benchmark", "coral-npu", "netlist", "design.v")

PROP = "rvvcore_decode_map_vadd"

# depth -> (netlist instance path, module shown in the table, product top /
#           wrapper top used by the measuring arm)
ROWS = [
    (0, "u_dut", "RvvCore",
     "RvvCore"),
    (1, "u_dut.backend", "rvv_backend",
     "RvvCore.backend"),
    (2, "u_dut.backend.u_decode_de1", "rvv_backend_decode",
     "RvvCore.backend.u_decode_de1"),
    (3, "u_dut.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit",
     "rvv_backend_decode_unit",
     "RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit"),
    (4, "u_dut.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode",
     "rvv_backend_decode_unit_ari",
     "RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit.u_ari_decode"),
]

# arm name -> verdict instance the arm measures (in that arm's elaboration).
# d0 arms elaborate through bigmem_top; d1-d3 through generated dN_wrap
# wrappers (their own top is otherwise declined as a whole-design instance);
# d4's landing is its property's only one, so it is attempted unwrapped.
ARM_TARGET = {
    "d0_with": "bigmem_top.u_spec.u_dut",
    "d0_noassume": "bigmem_top.u_spec.u_dut",
    "d1_backend": "d1_wrap.u_spec.u_dut",
    "d2_decode": "d2_wrap.u_spec.u_dut",
    "d3_unit": "d3_wrap.u_spec.u_dut",
    "d4_ari": ("rvv_backend_decode_unit_ari_RvvCore_backend_u_decode_de1"
               "_DECODE_UNIT_0__u_decode_unit_u_ari_decode_spec.u_dut"),
}

# depth -> (arm for the with-assumes column, arm for the no-assumes column).
# At depths 1-4 both columns come from the SAME measurement (footnote a).
DEPTH_ARMS = {
    0: ("d0_with", "d0_noassume"),
    1: ("d1_backend", "d1_backend"),
    2: ("d2_decode", "d2_decode"),
    3: ("d3_unit", "d3_unit"),
    4: ("d4_ari", "d4_ari"),
}

FOOTNOTES = [
    ("a", "No authored assumption reaches below depth 0, so the two "
          "column-pairs coincide at depths 1-4: one measurement fills both "
          "columns."),
    ("b", "The depth-1 attempt carries 3 tool-derived structural premises "
          "(no authored assumption)."),
    ("c", "The depth-0 comparison is the live one: 49 authored assumptions "
          "versus 0."),
]


def subtree_lines(netlist_path):
    """Module-block line counts by the subtree method."""
    blocks = {}
    name, count, inside = None, 0, False
    mod_re = re.compile(r"\s*module\s+(\\\S+|\S+?)\s*[(#;]")
    with open(netlist_path) as f:
        for line in f:
            if not inside:
                m = mod_re.match(line)
                if m:
                    inside = True
                    name = m.group(1).lstrip("\\")
                    count = 1
            else:
                count += 1
                if line.strip().startswith("endmodule"):
                    blocks[name] = blocks.get(name, 0) + count
                    inside = False

    def subtree(path):
        total = 0
        for n, c in blocks.items():
            if "$" in n:
                suffix = n.split("$", 1)[1]
                if suffix == path or suffix.startswith(path + "."):
                    total += c
            elif path == "RvvCore" and n == "RvvCore":
                total += c
        return total

    return subtree


def read_arm(arm):
    """Return dict with status/detail/time_s/peak_gb for one arm, or None."""
    arm_dir = os.path.join(OUT, arm)
    stderr_path = os.path.join(arm_dir, "stderr.txt")
    verdicts_path = os.path.join(arm_dir, "log", "verdicts.json")
    if not os.path.isfile(stderr_path):
        return None
    target = ARM_TARGET[arm]
    result = {"status": None, "detail": "", "time_s": None, "peak_gb": None}

    # status + detail from verdicts.json (authoritative)
    if os.path.isfile(verdicts_path):
        try:
            with open(verdicts_path) as f:
                for v in json.load(f).get("verdicts", []):
                    if (v.get("instance") == target
                            and v.get("property", "").endswith("." + PROP)):
                        result["status"] = v.get("status")
                        result["detail"] = v.get("detail", "")
                        break
        except (json.JSONDecodeError, OSError) as e:
            print(f"warning: {verdicts_path}: {e}", file=sys.stderr)

    # per-attempt wall time from the stderr prove line (proved/refuted only)
    prove_re = re.compile(
        r"^prove\s+\S+\." + re.escape(PROP) + r"\s+->\s+"
        + re.escape(target) + r"\s+:\s+\S+\s+"
        r"(proved|refuted)\s*\(.*\)\s+([0-9.]+)s\s*$")
    with open(stderr_path, errors="replace") as f:
        for line in f:
            m = prove_re.match(line.rstrip())
            if m:
                if result["status"] is None:
                    result["status"] = m.group(1)
                result["time_s"] = float(m.group(2))
        f.seek(0)
        text = f.read()

    # peak RSS: /usr/bin/time -v, else the 1 Hz sampler
    m = re.search(r"Maximum resident set size \(kbytes\): (\d+)", text)
    if m:
        result["peak_gb"] = int(m.group(1)) / 1e6
    else:
        rss_path = os.path.join(arm_dir, "rss.log")
        if os.path.isfile(rss_path):
            peak = 0
            with open(rss_path) as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        peak = max(peak, int(parts[1]))
            if peak:
                result["peak_gb"] = peak / 1e6

    if result["status"] is None:
        result["status"] = "no verdict recorded"
    return result


def cell(measure, note=""):
    if measure is None:
        return "[pending]" + note
    peak = (f"{measure['peak_gb']:.1f} GB" if measure["peak_gb"] is not None
            else "peak n/a")
    if measure["status"] in ("proved", "refuted") and measure["time_s"] is not None:
        return f"{measure['status']} {measure['time_s']:.1f} s / {peak}{note}"
    # resource outcome or missing: summarise the detail's first clause
    detail = measure["detail"].split(";")[0].strip()
    if "bad_alloc" in measure["detail"] or "memory cap" in measure["detail"]:
        detail = detail or "memory cap"
        return f"abort: {detail} / {peak}{note}"
    if "timeout" in measure["detail"]:
        return f"timeout / {peak}{note}"
    label = measure["status"] or "unknown"
    if detail:
        label += f" ({detail[:60]})"
    return f"{label} / {peak}{note}"


def main():
    subtree = subtree_lines(NETLIST)
    measures = {arm: read_arm(arm) for arm in ARM_TARGET}

    table_rows = []
    for depth, inst, module, netpath in ROWS:
        arm_with, arm_no = DEPTH_ARMS[depth]
        shared = arm_with == arm_no
        m_with = measures[arm_with]
        m_no = measures[arm_no]
        with_note = " (b)" if depth == 1 else (" (c)" if depth == 0 else "")
        no_note = " (a)" if shared else (" (c)" if depth == 0 else "")
        table_rows.append({
            "depth": depth,
            "inst": inst,
            "module": module,
            "lines": subtree(netpath),
            "with": cell(m_with, with_note),
            "no": cell(m_no, no_note),
        })

    # ---- markdown ----
    md = []
    md.append("| 深度/depth | instance path | module | flattened lines | "
              "time & peak-RSS (with assumes) | time & peak-RSS (no assumes) |")
    md.append("|---|---|---|---|---|---|")
    for r in table_rows:
        md.append(f"| {r['depth']} | {r['inst']} | {r['module']} | "
                  f"{r['lines']} | {r['with']} | {r['no']} |")
    md.append("")
    for tag, text in FOOTNOTES:
        md.append(f"({tag}) {text}")
    markdown = "\n".join(md) + "\n"

    # ---- LaTeX (header kept ASCII so it compiles without CJK support) ----
    def tex_escape(s):
        return (s.replace("\\", r"\textbackslash{}").replace("_", r"\_")
                .replace("&", r"\&").replace("%", r"\%").replace("$", r"\$")
                .replace("#", r"\#").replace("[", "{[}").replace("]", "{]}"))

    tex = []
    tex.append(r"% generated by artifact/motivation/make_table.py")
    tex.append(r"\begin{tabular}{rllrll}")
    tex.append(r"\toprule")
    tex.append(r"depth & instance path & module & flattened lines & "
               r"time \& peak-RSS (with assumes) & "
               r"time \& peak-RSS (no assumes) \\")
    tex.append(r"\midrule")
    for r in table_rows:
        tex.append(f"{r['depth']} & {tex_escape(r['inst'])} & "
                   f"{tex_escape(r['module'])} & {r['lines']} & "
                   f"{tex_escape(r['with'])} & {tex_escape(r['no'])} \\\\")
    tex.append(r"\bottomrule")
    tex.append(r"\end{tabular}")
    tex.append("")
    for tag, text in FOOTNOTES:
        tex.append(f"% ({tag}) {text}")
    latex = "\n".join(tex) + "\n"

    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "table.md"), "w") as f:
        f.write(markdown)
    with open(os.path.join(OUT, "table.tex"), "w") as f:
        f.write(latex)
    sys.stdout.write(markdown)
    print(f"\nwrote {os.path.join(OUT, 'table.md')} and "
          f"{os.path.join(OUT, 'table.tex')}", file=sys.stderr)


if __name__ == "__main__":
    main()
