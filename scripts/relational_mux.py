"""Bounded SBY encoding of certified same-frame pure mux relations.

Preserve the same-frame relation of certified non-inverting mux SCCs.
The source language's event-driven latch semantics is outside this boundary.
"""
import argparse
import copy
import hashlib
import json
import re
import shlex
import sys
import time
from pathlib import Path
from collections import defaultdict


class Unsupported(ValueError):
    pass


ATTRIBUTE = "veval_relation_component"


def binary(value):
    return format(value, "032b")


def prepare(before):
    expected = copy.deepcopy(before)
    edits = []
    for module_name, module in before["modules"].items():
        groups = defaultdict(list)
        drivers = defaultdict(list)
        initialized = set()
        for port_name, port in module["ports"].items():
            if port["direction"] in ("input", "inout"):
                for bit in port["bits"]:
                    drivers[bit].append("port:" + port_name)
        for wire in module["netnames"].values():
            if "init" in wire.get("attributes", {}):
                initialized.update(wire["bits"])
        for name, cell in module["cells"].items():
            for port, direction in cell["port_directions"].items():
                if direction == "output":
                    for bit in cell["connections"][port]:
                        drivers[bit].append(name)
            group = cell.get("attributes", {}).get(ATTRIBUTE)
            if group is not None:
                groups[group].append((name, cell))
        identifiers = [bit for wire in module["netnames"].values()
                       for bit in wire["bits"] if isinstance(bit, int)]
        next_bit = max(identifiers, default=1) + 1
        target = expected["modules"][module_name]
        for group, rows in groups.items():
            outputs = [bit for _, c in rows for bit in c["connections"].get("Y", [])]
            output_set = set(outputs)
            if len(outputs) != len(output_set):
                raise Unsupported("SCC mux outputs share a driver bit")
            for name, cell in rows:
                ports = cell["connections"]
                if (cell["type"] not in ("$mux", "$_MUX_") or
                        set(ports) != {"A", "B", "S", "Y"} or
                        cell["port_directions"] !=
                        {"A": "input", "B": "input", "S": "input", "Y": "output"} or
                        not ports["Y"] or len(ports["A"]) != len(ports["Y"]) or
                        len(ports["B"]) != len(ports["Y"]) or len(ports["S"]) != 1):
                    raise Unsupported("SCC is not a supported mux relation")
                if any(bit in output_set for bit in ports["S"]):
                    raise Unsupported("SCC selector depends on its own outputs")
                if any(not isinstance(bit, int) or drivers[bit] != [name]
                       or bit in initialized for bit in ports["Y"]):
                    raise Unsupported("SCC output has unknown/multiple/input/init driver")
                if cell["type"] == "$_MUX_" and len(ports["Y"]) != 1:
                    raise Unsupported("invalid primitive mux width")
                if cell["type"] == "$mux" and cell["parameters"].get("WIDTH") != binary(len(ports["Y"])):
                    raise Unsupported("mux parameter/connection width mismatch")
            for name, cell in rows:
                index = len(edits)
                prefix = "veval_relation_%d" % index
                width = len(cell["connections"]["Y"])
                rhs, valid = prefix + "_rhs", prefix + "_valid"
                names = [rhs, valid, prefix + "_choice", prefix + "_equality", prefix + "_constraint"]
                if any(n in target["netnames"] or n in target["cells"] or n in target["ports"] for n in names):
                    raise Unsupported("generated relation name collision")
                rhs_bits = list(range(next_bit, next_bit + width))
                valid_bits = [next_bit + width]
                next_bit += width + 1
                attributes = {"veval_encoding_gadget": binary(1), "veval_internal_design_relation": binary(1)}
                for wire, bits in [(rhs, rhs_bits), (valid, valid_bits)]:
                    target["netnames"][wire] = {"hide_name": 0, "bits": bits, "attributes": dict(attributes)}
                def added(kind, parameters, connections, directions):
                    return {"hide_name": 0, "type": kind, "parameters": parameters,
                            "attributes": dict(attributes), "connections": connections,
                            "port_directions": directions}
                old = cell["connections"]["Y"]
                target["cells"][name]["connections"]["Y"] = rhs_bits
                target["cells"][prefix + "_choice"] = added("$anyseq", {"WIDTH": binary(width)}, {"Y": old}, {"Y": "output"})
                target["cells"][prefix + "_equality"] = added("$eq", {"A_SIGNED": binary(0), "B_SIGNED": binary(0), "A_WIDTH": binary(width), "B_WIDTH": binary(width), "Y_WIDTH": binary(1)}, {"A": old, "B": rhs_bits, "Y": valid_bits}, {"A": "input", "B": "input", "Y": "output"})
                target["cells"][prefix + "_constraint"] = added("$assume", {}, {"A": valid_bits, "EN": ["1"]}, {"A": "input", "EN": "input"})
                edits.append({"module": module_name, "component": group, "cell": name,
                              "prefix": prefix, "width": width, "original_output_bits": old})
    return expected, edits


def route(text, edits):
    by_module = defaultdict(list)
    by_cell = {}
    for edit in edits:
        by_module[edit["module"]].append(edit)
        by_cell[(edit["module"], edit["cell"])] = edit
    output, module, cell = [], None, None
    seen = set()
    def name(token):
        return token[1:] if token.startswith("\\") else token
    for line in text.splitlines(keepends=True):
        raw = line.rstrip("\n")
        if raw.startswith("module "):
            module = name(raw.split()[1])
            output.append(line)
            for e in by_module[module]:
                for suffix, width in [("rhs", e["width"]), ("valid", 1)]:
                    output.extend(["  attribute \\veval_encoding_gadget 1\n", "  attribute \\veval_internal_design_relation 1\n", "  wire width %d \\%s_%s\n" % (width, e["prefix"], suffix)])
            continue
        if raw.startswith("  process "):
            raise Unsupported("unlowered process cannot be relation-routed")
        match = re.fullmatch(r"  cell (\S+) (\S+)", raw)
        if match:
            cell = name(match[2])
        edit = by_cell.get((module, cell))
        if edit and raw.startswith("    connect \\Y "):
            key = (module, cell)
            if key in seen:
                raise Unsupported("duplicate original mux output connection")
            seen.add(key)
            edit["original_output_expression"] = raw[len("    connect \\Y "):]
            output.append("    connect \\Y \\%s_rhs\n" % edit["prefix"])
            continue
        if raw == "  end":
            cell = None
        if raw == "end":
            for e in by_module[module]:
                if "original_output_expression" not in e:
                    raise Unsupported("selected mux absent in actual RTLIL")
                prefix, width, old = e["prefix"], e["width"], e["original_output_expression"]
                for kind, suffix, parameters, connections in [
                        ("$anyseq", "choice", [("WIDTH", width)], [("Y", old)]),
                        ("$eq", "equality", [("A_SIGNED", 0), ("B_SIGNED", 0), ("A_WIDTH", width), ("B_WIDTH", width), ("Y_WIDTH", 1)], [("A", old), ("B", "\\" + prefix + "_rhs"), ("Y", "\\" + prefix + "_valid")]),
                        ("$assume", "constraint", [], [("A", "\\" + prefix + "_valid"), ("EN", "1'1")])]:
                    output.extend(["  attribute \\veval_encoding_gadget 1\n", "  attribute \\veval_internal_design_relation 1\n", "  cell %s \\%s_%s\n" % (kind, prefix, suffix)])
                    output.extend("    parameter \\%s %d\n" % pair for pair in parameters)
                    output.extend("    connect \\%s %s\n" % pair for pair in connections)
                    output.append("  end\n")
            module = None
        output.append(line)
    if seen != set(by_cell):
        raise Unsupported("RTLIL edit-set coverage differs")
    return "".join(output)


STEM = "veval_relation"


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def receipt(path):
    return {"path": str(Path(path).resolve()), "sha256": digest(path),
            "bytes": Path(path).stat().st_size}


def write_json(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + "\n")


def formal_cells(design):
    return [{"module": module, "name": name, "cell": cell}
            for module, data in design["modules"].items()
            for name, cell in data["cells"].items()
            if cell["type"] in ("$assert", "$assume", "$check", "$cover", "$live", "$fair")]


def undriven_bits(module):
    """Inventory original undefined nets without changing their interpretation."""
    driven = {bit for port in module["ports"].values()
              if port["direction"] in ("input", "inout") for bit in port["bits"]}
    driven.update(bit for cell in module["cells"].values()
                  for port, direction in cell["port_directions"].items()
                  if direction == "output" for bit in cell["connections"][port])
    return {bit for wire in module["netnames"].values() for bit in wire["bits"]
            if isinstance(bit, int) and bit not in driven}


def certify_membership(before, members):
    cells = {module + "/" + name for module, data in before["modules"].items()
             for name in data["cells"]}
    wires = {module + "/" + name for module, data in before["modules"].items()
             for name in data["netnames"]}
    marked = {module + "/" + name for module, data in before["modules"].items()
              for name, cell in data["cells"].items()
              if ATTRIBUTE in cell.get("attributes", {})}
    if (not marked or marked != (members & cells) or members - cells - wires):
        raise Unsupported("standard SCC membership/attribute coverage differs")
    return marked


def dispatch():
    """Only select the handoff script; empty SCCs do not dump the design."""
    members = Path(STEM + "-members.txt")
    if not members.is_file():
        raise Unsupported("standard SCC membership was not produced")
    audit = {"status": "no-cycles" if not members.read_text().strip() else "pending",
             "standard_membership": receipt(members),
             "helper": receipt(__file__), "checker": receipt(Path(__file__).with_name("observation_binding.py")),
             "python_executable": receipt(sys.executable),
             "python_flags": ["-E"],
             "placement": "after actual user prep/flatten, before unchanged SBY automatic prep",
             "budget": "same supervised attempt deadline/session/RLIMIT; no new allowance",
             "generated_wire_names": [], "internal_design_relation_count": 0}
    write_json(STEM + "-audit.json", audit)
    script = ""
    if audit["status"] == "pending":
        # exec uses a shell; simple frozen local filenames avoid interpolating
        # any circuit identifier, property text or untrusted file path.
        if not re.fullmatch(r"/[A-Za-z0-9_./+\-]+", sys.executable):
            raise Unsupported("unsupported interpreter path for Yosys exec")
        # OSS CAD's launcher sets PYTHONHOME for its bundled interpreter. This
        # helper uses the adapter's interpreter; -E keeps that exact runtime
        # while ignoring incompatible inherited Python-only search variables.
        command = shlex.quote(sys.executable) + " -E relational_mux.py "
        script = ("write_json " + STEM + "-before.json\n"
                  "write_rtlil " + STEM + "-before.il\n"
                  "exec -expect-return 0 -- " + command + "convert\n"
                  "design -reset\n"
                  "read_rtlil " + STEM + "-after.il\n"
                  # Preserve the existing SBY undefined-net policy. The exact
                  # driver/readback checks certify our edit; a new whole-design
                  # check -assert would reject pre-existing nondeterministic nets.
                  "check\n"
                  "scc -expect 0\n"
                  "write_json " + STEM + "-readback.json\n"
                  "exec -expect-return 0 -- " + command + "verify\n")
    Path(STEM + "-handoff.ys").write_text(script)
    print("VEVAL_RELATION_DISPATCH " + audit["status"])


def convert():
    start = time.monotonic()
    audit_path = STEM + "-audit.json"
    audit = json.loads(Path(audit_path).read_text())
    before_path, il_path = STEM + "-before.json", STEM + "-before.il"
    before = json.loads(Path(before_path).read_text())
    member_path = Path(STEM + "-members.txt")
    if receipt(member_path) != audit["standard_membership"]:
        raise Unsupported("standard membership changed during handoff")
    marked = certify_membership(before, set(member_path.read_text().splitlines()))
    expected, edits = prepare(before)
    if marked != {row["module"] + "/" + row["cell"] for row in edits}:
        raise Unsupported("entire actual SCC was not converted")
    original = formal_cells(before)
    if any(expected["modules"][row["module"]]["cells"][row["name"]] != row["cell"] for row in original):
        raise Unsupported("original formal cell changed")
    undefined = {}
    for name, module in before["modules"].items():
        old = undriven_bits(module)
        if old != undriven_bits(expected["modules"][name]):
            raise Unsupported("original undefined-net set changed or new undefined net added")
        undefined[name] = sorted(old)
    routed = route(Path(il_path).read_text(), edits)
    write_json(STEM + "-expected.json", expected)
    Path(STEM + "-after.il").write_text(routed)
    write_json(STEM + "-edits.json", edits)
    audit.update(status="converted-pending-readback",
                 before_json=receipt(before_path), before_il=receipt(il_path),
                 expected_json=receipt(STEM + "-expected.json"), after_il=receipt(STEM + "-after.il"),
                 edits=receipt(STEM + "-edits.json"), original_formal_cells=original,
                 original_cycle_cell_count=len(edits), internal_design_relation_count=len(edits),
                 generated_wire_names=[row["prefix"] + suffix for row in edits for suffix in ("_rhs", "_valid")],
                 no_added_temporal_state_or_init=True, construction_wall_s=time.monotonic()-start)
    audit["unchanged_original_undriven_bits"] = undefined
    write_json(audit_path, audit)
    print("VEVAL_RELATION_CONVERTED %d internal-design equations" % len(edits))


def verify():
    from observation_binding import verify_readback
    start = time.monotonic()
    audit_path = STEM + "-audit.json"
    audit = json.loads(Path(audit_path).read_text())
    for key in ("standard_membership", "helper", "checker", "expected_json", "after_il", "edits", "before_json", "before_il"):
        if digest(audit[key]["path"]) != audit[key]["sha256"]:
            raise Unsupported("handoff artifact changed: " + key)
    expected = json.loads(Path(STEM + "-expected.json").read_text())
    actual = json.loads(Path(STEM + "-readback.json").read_text())
    maps = verify_readback(expected, actual)
    count = sum(cell["type"] == "$assume" and "veval_internal_design_relation" in cell.get("attributes", {})
                for module in actual["modules"].values() for cell in module["cells"].values())
    if count != audit["internal_design_relation_count"]:
        raise Unsupported("compiled internal equation count differs")
    audit.update(status="checked", strict_complete_readback=True, scc_zero=True,
                 readback_json=receipt(STEM + "-readback.json"),
                 module_bit_bijection_sizes={key: len(value) for key,value in maps.items()},
                 verification_wall_s=time.monotonic()-start,
                 semantic_boundary="same-frame prepared two-state netlist relation; no event-driven four-state equivalence",
                 premise_ledger="original source/reset/target cells unchanged; new tagged equations are internal design relations, not transported Am")
    write_json(audit_path, audit)
    print("VEVAL_RELATION_READBACK_CHECKED %d internal-design equations" % count)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("dispatch", "convert", "verify"))
    args = parser.parse_args()
    try:
        {"dispatch": dispatch, "convert": convert, "verify": verify}[args.action]()
    except (Unsupported, ValueError, KeyError, OSError) as exc:
        path = Path(STEM + "-audit.json")
        audit = json.loads(path.read_text()) if path.exists() else {}
        audit.update(status="unsupported", reason=str(exc))
        write_json(path, audit)
        print("VEVAL_RELATION_UNSUPPORTED " + str(exc), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
