"""Output-only observation routing in an actual specialized Yosys hierarchy.

This module does not derive properties or qualify proofs. It preserves the
original JSON logic and adds only outputs and their parent connections.
"""
import copy
import re


class BindingError(ValueError):
    pass


NAME = re.compile(r"[A-Za-z_][\w$]*")
STATIC_PATH = re.compile(r"(?:[A-Za-z_][\w$]*(?:\[[0-9]+\])?\.)*[A-Za-z_][\w$]*")


def wire_type(wire):
    return {"width": len(wire["bits"]), "signed": bool(wire.get("signed", 0)),
            "offset": wire.get("offset", 0),
            "increasing": bool(wire.get("upto", 0))}


def _driven(module):
    bits = {bit for port in module["ports"].values()
            if port["direction"] == "input" for bit in port["bits"]}
    for cell in module["cells"].values():
        for port, direction in cell.get("port_directions", {}).items():
            if direction == "output":
                bits.update(cell["connections"][port])
    return bits


def _new_name(module, index):
    name = "veval_observe_h%d" % index
    if name in module["ports"] or name in module["netnames"] or name in module["cells"]:
        raise BindingError("observation output name collision: " + name)
    return name


def _output(module, name, bits, actual):
    wire = {"hide_name": 0, "bits": list(bits), "attributes": {}}
    if actual["signed"]:
        wire["signed"] = 1
    if actual["offset"]:
        wire["offset"] = actual["offset"]
    if actual["increasing"]:
        wire["upto"] = 1
    module["netnames"][name] = wire
    port = {"direction": "output", "bits": list(bits)}
    for key in ("signed", "offset", "upto"):
        if key in wire:
            port[key] = wire[key]
    module["ports"][name] = port



def resolve_path(modules, root, relative):
    """Enumerate exact actual cell-key routes; accept one complete solution.

    A key can contain dots and static brackets. Its bytes are never split,
    shortened, normalized, or chosen by longest-prefix preference.
    """
    if not STATIC_PATH.fullmatch(relative):
        raise BindingError("dynamic/unsupported observation path: " + relative)
    solutions = []
    def visit(current, remaining, chain):
        if remaining in modules[current]["netnames"]:
            solutions.append((current, remaining, chain))
        for key, cell in modules[current]["cells"].items():
            prefix = key + "."
            if cell["type"] in modules and remaining.startswith(prefix):
                child = cell["type"]
                edge = {"parent_module": current, "cell": key,
                        "module": child, "parameters": copy.deepcopy(cell["parameters"]),
                        "original_connections": copy.deepcopy(cell["connections"])}
                visit(child, remaining[len(prefix):], chain + [edge])
    visit(root, relative, [])
    if len(solutions) != 1:
        raise BindingError("observation path has %d complete actual cell-key bindings: %s" %
                           (len(solutions), relative))
    return solutions[0]


def instrument(before, root, observations):
    """Resolve real cells, then append fully enumerated output-only paths.

    Shared affected modules are deliberately unsupported in this first wave.
    The source modules must already be specialized by the actual invocation.
    """
    modules = before["modules"]
    if root not in modules:
        raise BindingError("observation root module is absent")
    incoming = {}
    for parent_name, module in modules.items():
        for cell_name, cell in module["cells"].items():
            if cell["type"] in modules:
                incoming.setdefault(cell["type"], []).append((parent_name, cell_name))
    expected = copy.deepcopy(before)
    edited = expected["modules"]
    mappings, additions = [], []
    drivers = {name: _driven(module) for name, module in modules.items()}
    next_bit = {}
    for name, module in modules.items():
        ids = [bit for wire in module["netnames"].values()
               for bit in wire["bits"] if isinstance(bit, int)]
        ids.extend(bit for cell in module["cells"].values()
                   for bits in cell["connections"].values() for bit in bits if isinstance(bit, int))
        next_bit[name] = max(ids, default=1) + 1
    seen = set()
    for index, item in enumerate(observations):
        relative = item["relative"]
        if relative in seen:
            raise BindingError("duplicate observation path: " + relative)
        seen.add(relative)
        current, leaf, chain = resolve_path(modules, root, relative)
        for edge in chain:
            if len(incoming.get(edge["module"], [])) != 1:
                raise BindingError("shared observation module unsupported: " + edge["module"])
        wire = modules[current]["netnames"][leaf]
        actual = wire_type(wire)
        if not actual["width"] or any(item.get(k) != v for k, v in actual.items()):
            raise BindingError("observation leaf type/range differs: " + relative)
        if any(isinstance(bit, int) and bit not in drivers[current]
               for bit in wire["bits"]):
            raise BindingError("observation leaf contains undriven bits: " + relative)
        if any(isinstance(bit, str) and bit not in ("0", "1") for bit in wire["bits"]):
            raise BindingError("observation leaf contains an unknown constant: " + relative)
        original_input = modules[current]["ports"].get(leaf, {})
        input_connection = None
        if original_input.get("direction") == "input" and chain:
            edge = chain[-1]
            parent_cell = modules[edge["parent_module"]]["cells"][edge["cell"]]
            input_connection = parent_cell["connections"].get(leaf)
            if (input_connection is None or len(input_connection) != actual["width"] or
                    wire["bits"] != original_input["bits"] or
                    any((isinstance(bit, str) and bit not in ("0", "1")) or
                        (isinstance(bit, int) and bit not in drivers[edge["parent_module"]])
                        for bit in input_connection)):
                raise BindingError("nested input has disconnected/unknown parent connection: " + relative)
        # Metadata parameters refer to the product boundary, not an invented
        # leaf default. Every traversed cell's actual parameters are recorded.
        for parameter, value in item.get("parameters", {}).items():
            bits = modules[root].get("parameter_default_values", {}).get(parameter)
            if not isinstance(bits, str) or not re.fullmatch("[01]+", bits):
                raise BindingError("boundary parameter cannot be verified: " + parameter)
            if int(bits, 2) != int(value) % (1 << len(bits)):
                raise BindingError("boundary parameter differs: " + parameter)
        name = _new_name(edited[current], index)
        _output(edited[current], name, wire["bits"], actual)
        hops = [{"module": current, "output": name, "bits": list(wire["bits"]),
                 "origin": "original object", "object": leaf}]
        additions.append({"module": current, "output": name, "object": leaf})
        for edge in reversed(chain):
            parent = edited[edge["parent_module"]]
            cell = parent["cells"][edge["cell"]]
            if name in cell["connections"] or name in cell["port_directions"]:
                raise BindingError("observation child-port collision: " + name)
            start = next_bit[edge["parent_module"]]
            bits = list(range(start, start + actual["width"]))
            next_bit[edge["parent_module"]] += actual["width"]
            cell["connections"][name] = bits
            cell["port_directions"][name] = "output"
            parent_name = _new_name(parent, index)
            _output(parent, parent_name, bits, actual)
            hops.append({"module": edge["parent_module"], "output": parent_name,
                         "bits": bits, "origin": "child output", "cell": edge["cell"],
                         "child_module": edge["module"], "child_output": name})
            additions.append({"module": edge["parent_module"], "output": parent_name,
                              "cell": edge["cell"], "child_output": name})
            name = parent_name
        mappings.append(dict(item, actual=actual, leaf_module=current,
                             leaf_object=leaf, leaf_kind=(
                                 modules[current]["ports"].get(leaf, {}).get("direction")
                                 or "internal"), chain=chain, hops=hops, output=name,
                             before_bits=list(wire["bits"])))
        mappings[-1]["original_input_parent_connection"] = input_connection
    verify_additions(before, expected, additions)
    return expected, {"mapping": mappings, "additions": additions,
                      "shared_module_scope": "affected child modules have exactly one actual parent cell",
                      "original_module_count": len(modules)}


def verify_additions(before, expected, additions):
    """Validate the allowed edit set independently of path construction."""
    original, after = before["modules"], expected["modules"]
    if set(original) != set(after):
        raise BindingError("observation changed module set")
    added, cell_additions = {}, {}
    for row in additions:
        added.setdefault(row["module"], set()).add(row["output"])
        if "cell" in row:
            cell_additions.setdefault((row["module"], row["cell"]), []).append(row)
        else:
            original_wire = original[row["module"]]["netnames"].get(row.get("object"))
            alias = after[row["module"]]["netnames"][row["output"]]
            if (not original_wire or original_wire["bits"] != alias["bits"] or
                    wire_type(original_wire) != wire_type(alias)):
                raise BindingError("observation leaf output is not the original object")
    for name, module in original.items():
        now = after[name]
        outputs = added.get(name, set())
        if set(now["ports"]) != set(module["ports"]) | outputs:
            raise BindingError("unexpected observation port additions: " + name)
        if set(now["netnames"]) != set(module["netnames"]) | outputs:
            raise BindingError("unexpected observation wire additions: " + name)
        for key in set(module) - {"ports", "cells", "netnames"}:
            if module[key] != now.get(key):
                raise BindingError("observation changed module metadata: " + name)
        for wire, value in module["netnames"].items():
            if now["netnames"][wire] != value:
                raise BindingError("observation changed original wire: " + name + "/" + wire)
        for port, value in module["ports"].items():
            if now["ports"][port] != value:
                raise BindingError("observation changed original port: " + name + "/" + port)
        if set(module["cells"]) != set(now["cells"]):
            raise BindingError("observation changed original cell set: " + name)
        for cell, value in module["cells"].items():
            allowed = cell_additions.get((name, cell), [])
            permitted = {row["child_output"] for row in allowed}
            current = now["cells"][cell]
            for key in set(value) - {"connections", "port_directions"}:
                if value[key] != current.get(key):
                    raise BindingError("observation changed original cell/state: " + name + "/" + cell)
            for key in ("connections", "port_directions"):
                if set(current[key]) != set(value[key]) | permitted:
                    raise BindingError("unexpected observation cell port: " + name + "/" + cell)
                for port, bits in value[key].items():
                    if current[key][port] != bits:
                        raise BindingError("observation changed original connection: " + name + "/" + cell)
            for row in allowed:
                child_port = row["child_output"]
                child = after[current["type"]]["ports"].get(child_port)
                parent_port = now["ports"][row["output"]]
                if (not child or child["direction"] != "output" or
                        parent_port["direction"] != "output" or
                        current["port_directions"][child_port] != "output" or
                        current["connections"][child_port] != parent_port["bits"] or
                        len(child["bits"]) != len(parent_port["bits"])):
                    raise BindingError("observation output chain is disconnected")
        for output in outputs:
            if (now["ports"][output]["direction"] != "output" or
                    now["ports"][output]["bits"] != now["netnames"][output]["bits"]):
                raise BindingError("observation final output is not an alias")


def verify_readback(expected, actual):
    """Check serialized JSON with a separate bit bijection for each module."""
    if set(expected["modules"]) != set(actual["modules"]):
        raise BindingError("compiled observation module set differs")
    maps = {}
    for name, module in expected["modules"].items():
        now = actual["modules"][name]
        if set(module["netnames"]) != set(now["netnames"]):
            raise BindingError("compiled observation net set differs: " + name)
        mapping, inverse = {}, {}
        for wire, value in module["netnames"].items():
            other = now["netnames"][wire]
            if (wire_type(value) != wire_type(other) or
                    {k: v for k, v in value.items() if k != "bits"} !=
                    {k: v for k, v in other.items() if k != "bits"}):
                raise BindingError("compiled observation wire type differs: " + name + "/" + wire)
            for old, new in zip(value["bits"], other["bits"]):
                if isinstance(old, str) or isinstance(new, str):
                    if old != new:
                        raise BindingError("compiled observation constant bit differs")
                elif mapping.get(old, new) != new or inverse.get(new, old) != old:
                    raise BindingError("compiled observation bit alias/order differs")
                else:
                    mapping[old], inverse[new] = new, old
        def bits(values):
            try:
                return [mapping[value] if isinstance(value, int) else value for value in values]
            except KeyError as exc:
                raise BindingError("compiled unaccounted observation bit") from exc
        if set(module["ports"]) != set(now["ports"]) or set(module["cells"]) != set(now["cells"]):
            raise BindingError("compiled observation cell/port set differs: " + name)
        for port, value in module["ports"].items():
            if dict(value, bits=bits(value["bits"])) != now["ports"][port]:
                raise BindingError("compiled observation port differs: " + name + "/" + port)
        for cell, value in module["cells"].items():
            translated = dict(value, connections={p: bits(v) for p, v in value["connections"].items()})
            if translated != now["cells"][cell]:
                raise BindingError("compiled observation driver/state differs: " + name + "/" + cell)
        if any(module[k] != now.get(k) for k in set(module) - {"ports", "cells", "netnames"}):
            raise BindingError("compiled observation module metadata differs: " + name)
        maps[name] = mapping
    return maps


def route_rtlil(text, before, expected, additions):
    """Append the audited output chain to the actual proc-lowered RTLIL.

    read_json discards some original wire signed flags. Keeping original
    RTLIL lines verbatim avoids that loss; JSON remains the edit-set/readback
    oracle. Only the flat post-proc module/cell blocks are supported here.
    """
    verify_additions(before, expected, additions)
    per_module, per_cell = {}, {}
    for row in additions:
        per_module.setdefault(row["module"], []).append(row)
        if "cell" in row:
            per_cell.setdefault((row["module"], row["cell"]), []).append(row)
    max_port = {name: 0 for name in before["modules"]}
    declared_wires = {name: set() for name in before["modules"]}
    current = None
    def decode(token):
        return token[1:] if token.startswith("\\") else token
    for line in text.splitlines():
        match = re.fullmatch(r"module (\S+)", line)
        if match:
            current = decode(match[1])
        elif line == "end":
            current = None
        elif current and line.startswith("  wire "):
            declaration = line.split()
            wire_name = decode(declaration[-1])
            wire = before["modules"][current]["netnames"].get(wire_name)
            options = declaration[1:-1]
            actual = {"width": 1, "signed": False, "offset": 0, "increasing": False}
            cursor = 0
            while cursor < len(options):
                token = options[cursor]
                if token in ("width", "offset", "input", "output", "inout"):
                    if cursor + 1 >= len(options) or not re.fullmatch(r"-?\d+", options[cursor + 1]):
                        raise BindingError("unsupported original RTLIL wire declaration")
                    if token in ("width", "offset"):
                        actual[token] = int(options[cursor + 1])
                    cursor += 2
                elif token in ("signed", "upto"):
                    actual["signed" if token == "signed" else "increasing"] = True
                    cursor += 1
                else:
                    raise BindingError("unsupported original RTLIL wire option: " + token)
            if wire is None or wire_type(wire) != actual:
                raise BindingError("original JSON/RTLIL wire signed/range/type differs: " + current + "/" + wire_name)
            if wire_name in declared_wires[current]:
                raise BindingError("duplicate original RTLIL wire declaration")
            declared_wires[current].add(wire_name)
            ids = re.findall(r"\b(?:input|output) (\d+)\b", line)
            max_port[current] = max([max_port[current], *map(int, ids)])
    if any(names != set(before["modules"][module]["netnames"])
           for module, names in declared_wires.items()):
        raise BindingError("original JSON/RTLIL wire coverage differs")
    output, current, cell = [], None, None
    seen_modules, seen_cells = set(), set()
    for line in text.splitlines(keepends=True):
        raw = line.rstrip("\n")
        match = re.fullmatch(r"module (\S+)", raw)
        if match:
            current = decode(match[1])
            if current not in before["modules"] or current in seen_modules:
                raise BindingError("RTLIL module identity is absent/ambiguous")
            seen_modules.add(current)
            output.append(line)
            for row in per_module.get(current, []):
                actual = wire_type(expected["modules"][current]["netnames"][row["output"]])
                max_port[current] += 1
                options = ["width", str(actual["width"])]
                if actual["signed"]:
                    options.append("signed")
                if actual["increasing"]:
                    options.append("upto")
                if actual["offset"]:
                    options.extend(["offset", str(actual["offset"])])
                options.extend(["output", str(max_port[current])])
                output.append("  wire %s \\%s\n" % (" ".join(options), row["output"]))
            continue
        if raw.startswith("  process "):
            raise BindingError("unlowered RTLIL process unsupported")
        match = re.fullmatch(r"  cell (\S+) (\S+)", raw)
        if match:
            if cell is not None or current is None:
                raise BindingError("unsupported RTLIL cell nesting")
            cell = decode(match[2])
            seen_cells.add((current, cell))
        elif raw == "  end" and cell is not None:
            for row in per_cell.get((current, cell), []):
                output.append("    connect \\%s \\%s\n" % (row["child_output"], row["output"]))
            cell = None
        elif raw == "end":
            if current is None or cell is not None:
                raise BindingError("unsupported RTLIL block termination")
            for row in per_module.get(current, []):
                if "object" in row:
                    output.append("  connect \\%s \\%s\n" % (row["output"], row["object"]))
            current = None
        output.append(line)
    if set(per_module) - seen_modules or set(per_cell) - seen_cells or current is not None or cell is not None:
        raise BindingError("RTLIL observation module/cell path was not written")
    return "".join(output)
