#!/usr/bin/env python3
"""Experimental single-property, hierarchical bounded counterexample search.

The original property is never rewritten. Abstraction removes conjunctions
from the original hierarchical SMT model; refinement only restores them.
"""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import sys
import time


def load_smtio():
    candidates = []
    if os.environ.get("YOSYS_DATDIR"):
        candidates.append(Path(os.environ["YOSYS_DATDIR"]) / "python3")
    for name in ("yosys-smtbmc", "yosys"):
        executable = shutil.which(name)
        if executable:
            base = Path(executable).resolve().parent
            candidates.extend((base / "share/python3", base / "../share/yosys/python3"))
    sys.path.extend(str(path) for path in candidates)
    from smtio import SmtIo, SmtOpts
    return SmtIo, SmtOpts


def parse_forms(text):
    """Read expressions without mistaking quoted names for comments/brackets."""
    tokens = re.finditer(r';[^\n]*|\|[^|]*\||"(?:[^"]|"")*"|[()]|[^\s();|]+', text)
    stack, forms = [], []
    for match in tokens:
        token = match.group()
        if token.startswith(";"):
            continue
        if token == "(":
            stack.append([])
        elif token == ")":
            if not stack:
                raise ValueError("Unbalanced SMT expression")
            expr = stack.pop()
            (stack[-1] if stack else forms).append(expr)
        else:
            if not stack:
                raise ValueError("Expected a top-level SMT expression")
            stack[-1].append(token)
    if stack:
        raise ValueError("Unterminated SMT expression")
    return forms


def emit(expr):
    return "(" + " ".join(map(emit, expr)) + ")" if isinstance(expr, list) else expr


def subst(expr, bindings):
    if isinstance(expr, list):
        return [subst(item, bindings) for item in expr]
    return bindings.get(expr, expr)


def conjuncts(expr):
    if isinstance(expr, list) and expr and expr[0] == "and":
        return [term for part in expr[1:] for term in conjuncts(part)]
    return [] if expr == "true" else [expr]


def conjunction(parts):
    return "true" if not parts else parts[0] if len(parts) == 1 else ["and", *parts]


def quoted(name):
    return "|" + name + "|"


def path_name(path):
    return "/".join(path) or "."


def below(path, scope):
    return path[:len(scope)] == scope


def atoms(expr):
    stack = [expr]
    while stack:
        node = stack.pop()
        if isinstance(node, list):
            stack.extend(node)
        else:
            yield node


def referenced_symbols(expr, symbols):
    # Iterating a complete symbol table for each expression makes model
    # loading quadratic. Only visit tokens in this expression.
    return {atom for atom in atoms(expr) if atom in symbols}


class Definitions:
    """Send a definition and its dependencies only when a query uses it."""
    def __init__(self, forms, smt):
        self.forms = {form[1]: form for form in forms}
        self.dependencies = {name: referenced_symbols(form[2:], self.forms) - {name}
                             for name, form in self.forms.items()}
        self.smt = smt
        self.loaded = set()

    def ensure(self, expr):
        pending = [(name, False) for name in sorted(referenced_symbols(expr, self.forms))]
        visiting = set()
        while pending:
            name, ready = pending.pop()
            if name in self.loaded:
                continue
            if ready:
                self.smt.write(emit(self.forms[name]))
                self.loaded.add(name)
                visiting.remove(name)
            else:
                if name in visiting:
                    raise ValueError("Cyclic SMT definition dependency")
                visiting.add(name)
                pending.append((name, True))
                pending.extend((dep, False) for dep in sorted(self.dependencies[name]))


class Model:
    def __init__(self, text, smt):
        self.smt = smt
        self.forms = parse_forms(text)
        if any(not form or form[0] not in {"declare-sort", "declare-fun", "define-fun"}
               for form in self.forms):
            raise ValueError("Expected an unmodified Yosys write_smt2 model")
        self.defs = {form[1]: form for form in self.forms if form[0] == "define-fun"}
        self.sorts = {form[1] for form in self.forms if form[0] == "declare-sort" and form[2:] == ["0"]}
        for line in text.splitlines():
            smt.info(line)
        if smt.forall:
            raise ValueError("Quantified designs are not supported")
        self.top = smt.topmod
        self.mods = smt.modinfo
        if self.top not in self.mods:
            raise ValueError("Missing yosys-smt2-topmod metadata")
        self.instances = {}
        self._visit((), self.top, [])
        assertions = [(path, name) for path, mod in self.instances.items()
                      for name in self.mods[mod].asserts]
        if len(assertions) != 1:
            raise ValueError(f"Expected exactly one assertion, found {len(assertions)}")
        self.property_path, self.property_name = assertions[0]
        self.groups = {}
        self.owners = {}
        self.outputs = {}
        self.local_cache = {}
        self.binding_cache = {}
        self.mandatory = {kind: [] for kind in "iuth"}
        self._partition()
        self.guards = {key: quoted(f"veval$fr$g{index}")
                       for index, key in enumerate(sorted(self.groups))}
        defined_names = {form[1] for form in self.forms}
        if defined_names.intersection(self.guards.values()):
            raise ValueError("Model collides with internal guard names")

    def _visit(self, path, mod, ancestors):
        if mod in ancestors:
            raise ValueError("Recursive module hierarchy")
        if quoted(mod + "_s") not in self.sorts:
            raise ValueError("Use write_smt2's default uninterpreted state sorts")
        self.instances[path] = mod
        for cell, child in sorted(self.mods[mod].cells.items()):
            self._visit(path + (cell,), child, ancestors + [mod])

    def state(self, path, frame):
        result = f"fr_s{frame}"
        current = ()
        for cell in path:
            result = [quoted(self.instances[current] + "_h " + cell), result]
            current += (cell,)
        return result

    def _local(self, mod, kind):
        if (mod, kind) in self.local_cache:
            return self.local_cache[mod, kind]
        form = self.defs[quoted(mod + "_" + kind)]
        expected_args = ["state", "next_state"] if kind == "t" else ["state"]
        if [arg[0] for arg in form[2]] != expected_args:
            raise ValueError("Unsupported aggregate predicate arguments")
        child_calls = []
        for cell, child in self.mods[mod].cells.items():
            child_calls.append([quoted(child + "_" + kind),
                                *[[quoted(mod + "_h " + cell), arg]
                                  for arg in expected_args]])
        calls = {emit(term) for term in child_calls}
        original_terms = conjuncts(form[4])
        found = {emit(term) for term in original_terms}
        missing = calls - found
        if missing:
            raise ValueError(
                f"Unsupported hierarchy decomposition in {mod}_{kind}: "
                "child predicates must be positive conjuncts; missing " +
                ", ".join(sorted(missing)))
        terms = [term for term in original_terms if emit(term) not in calls]
        self.local_cache[mod, kind] = terms
        return terms

    def _port_binding(self, mod, term):
        if not isinstance(term, list) or len(term) != 3 or term[0] != "=":
            return None
        if mod not in self.binding_cache:
            bindings = {}
            for cell, child in self.mods[mod].cells.items():
                info = self.mods[child]
                for role, ports in (("in", info.inputs - info.outputs),
                                    ("out", info.outputs - info.inputs)):
                    for port in ports:
                        endpoint = [quoted(child + "_n " + port),
                                    [quoted(mod + "_h " + cell), "state"]]
                        bindings[emit(endpoint)] = (role, cell, port)
            self.binding_cache[mod] = bindings
        for side in term[1:]:
            binding = self.binding_cache[mod].get(emit(side))
            if binding:
                return binding
        return None

    def _add(self, key, owner, kind, path, terms):
        if terms:
            self.groups.setdefault(key, {k: [] for k in "iuth"})[kind].append(
                (path, conjunction(terms)))
            self.owners[key] = owner

    def _partition(self):
        for path, mod in self.instances.items():
            for kind in "iut":
                self._add("body:" + path_name(path), path, kind, path, self._local(mod, kind))
            for term in self._local(mod, "h"):
                binding = self._port_binding(mod, term)
                if binding:
                    role, cell, port = binding
                    key = "bind" + role + ":" + path_name(path + (cell,)) + ":" + port
                    self._add(key, path, "h", path, [term])
                    if role == "out":
                        self.outputs[key] = path + (cell,)
                else:
                    # Initial-state correspondence and unclassified constraints stay intact.
                    self.mandatory["h"].append((path, term))

    def active_for_scope(self, scope):
        result = {key for key, owner in self.owners.items() if below(owner, scope)}
        result.update(key for key, child in self.outputs.items() if below(scope, child))
        for path in ((), self.property_path):
            key = "body:" + path_name(path)
            if key in self.groups:
                result.add(key)
        return result

    def at(self, fragments, frame):
        parts = []
        for kind in ("h", "u", "i" if frame == 0 else "t"):
            for path, expr in fragments[kind]:
                current = frame - 1 if kind == "t" else frame
                parts.append(subst(expr, {"state": self.state(path, current),
                                          "next_state": self.state(path, frame)}))
        return conjunction(parts)

    def bad(self, frame):
        return ["not", [quoted(self.property_name), self.state(self.property_path, frame)]]

    def original(self, frame):
        args = [[quoted(self.top + "_h"), f"fr_s{frame}"],
                [quoted(self.top + "_u"), f"fr_s{frame}"]]
        args.append([quoted(self.top + "_i"), "fr_s0"] if frame == 0 else
                    [quoted(self.top + "_t"), f"fr_s{frame - 1}", f"fr_s{frame}"])
        return conjunction(args)

    def nets(self, paths):
        return [(path, net) for path in sorted(paths)
                for net in sorted(self.mods[self.instances[path]].inputs |
                                  self.mods[self.instances[path]].outputs |
                                  self.mods[self.instances[path]].registers)]

    def net_expr(self, path, net, frame):
        return [quoted(self.instances[path] + "_n " + net), self.state(path, frame)]


class Search:
    def __init__(self, text, args, log=print):
        SmtIo, SmtOpts = load_smtio()
        opts = SmtOpts()
        opts.solver = args.solver
        opts.timeinfo = False
        opts.smt2_options[":produce-unsat-cores"] = "true"
        opts.smt2_options[":timeout" if args.solver == "z3" else ":tlimit-per"] = str(args.query_timeout)
        self.smt = SmtIo(opts)
        self.model = Model(text, self.smt)
        self.args, self.log = args, log
        self.scope = () if args.seed == "." else tuple(args.seed.split("/"))
        if self.scope not in self.model.instances:
            raise ValueError(f"Unknown seed instance {args.seed!r}; use '/' between cells")
        self.active = (set(self.model.groups) if args.strategy == "direct" else
                       self.model.active_for_scope(self.scope))
        self.emitted = {key: 0 for key in self.model.groups}
        self.frames = 0
        self.events = []
        self.refinements = 0
        self.started = time.monotonic()
        self.first_candidate_ms = None
        self.trace = None
        self.dump = open(args.dump_smt2, "w") if args.dump_smt2 else None
        self.smt.debug_file = self.dump
        # Logic metadata is known before the first lazily emitted definition.
        for line in text.splitlines():
            if line.startswith(";"):
                self.smt.write(line)
        self.definitions = Definitions(self.model.forms, self.smt)
        if args.encoding == "eager":
            self.definitions.ensure(list(self.definitions.forms))
        for guard in self.model.guards.values():
            self.smt.write(f"(declare-fun {guard} () Bool)")

    def close(self):
        if self.smt.p is not None:
            self.smt.write("(exit)")
            self.smt.wait()
        if self.dump:
            self.dump.close()

    def assert_expr(self, expr):
        if expr != "true":
            self.definitions.ensure(expr)
            self.smt.write("(assert " + emit(expr) + ")")

    def materialize(self, keys):
        for key in sorted(keys):
            for frame in range(self.emitted[key], self.frames):
                term = self.model.at(self.model.groups[key], frame)
                if term != "true":
                    self.assert_expr(["=>", self.model.guards[key], term])
            self.emitted[key] = self.frames

    def add_frame(self):
        frame = self.frames
        self.definitions.ensure(quoted(self.model.top + "_s"))
        self.smt.write(f"(declare-fun fr_s{frame} () {quoted(self.model.top + '_s')})")
        initial = [quoted(self.model.top + "_is"), f"fr_s{frame}"]
        self.assert_expr(initial if frame == 0 else ["not", initial])
        self.assert_expr(self.model.at(self.model.mandatory, frame))
        self.frames += 1
        self.materialize(self.active)

    def begin_query(self, keys, frame, projection=None, named=False):
        self.materialize(keys)
        self.definitions.ensure(self.model.bad(frame))
        paths = set(self.model.instances) if keys == set(self.model.groups) else self.projection_paths()
        # Defining new state accessors after check-sat can invalidate its model.
        for path, net in self.model.nets(paths):
            self.definitions.ensure(self.model.net_expr(path, net, 0))
        if keys == set(self.model.groups):
            for step in range(frame + 1):
                self.definitions.ensure(self.model.original(step))
        self.smt.write("(push 1)")
        for index, (key, guard) in enumerate(self.model.guards.items()):
            term = guard if key in keys else ["not", guard]
            if named and key in keys:
                term = ["!", term, ":named", f"fr_context_{index}"]
            self.assert_expr(term)
        if projection:
            for expr, value in projection:
                self.assert_expr(["=", expr, value])
        self.assert_expr(self.model.bad(frame))

    def check(self, phase, frame, keys):
        start = time.monotonic()
        status = self.smt.check_sat()
        event = dict(phase=phase, frame=frame, status=status,
                     active_groups=len(keys), total_groups=len(self.model.groups),
                     loaded_definitions=len(self.definitions.loaded),
                     total_definitions=len(self.definitions.forms),
                     solver_ms=round((time.monotonic() - start) * 1000, 3))
        self.events.append(event)
        self.log("FR " + json.dumps(event), flush=True)
        return status

    def snapshot(self, paths, frame):
        nets = self.model.nets(paths)
        projection, trace = [], []
        for step in range(frame + 1):
            exprs = [self.model.net_expr(path, net, step) for path, net in nets]
            values = self.smt.get_list([emit(expr) for expr in exprs])
            if len(values) != len(exprs):
                raise ValueError("Incomplete solver model")
            projection.extend(zip(exprs, values))
            trace.append({path_name(path) + ":" + net: self.smt.bv2bin(value)
                          for (path, net), value in zip(nets, values)})
        return projection, trace

    def projection_paths(self):
        paths = {self.scope}
        if self.args.projection == "active":
            paths.update(((), self.model.property_path))
            paths.update(path for path in self.model.instances
                         if "body:" + path_name(path) in self.active)
        return paths

    def core_keys(self):
        self.smt.write("(get-unsat-core)")
        # smtio.read joins stripped lines without whitespace. CVC5 prints core
        # atoms on separate lines, which would concatenate their identifiers.
        lines, balance = [], 0
        while True:
            line = self.smt.p_read()
            if not line:
                raise ValueError("Solver exited while returning its unsat core")
            lines.append(line.strip())
            balance += line.count("(") - line.count(")")
            if balance == 0:
                break
        response = " ".join(lines)
        if response.startswith("(error"):
            raise ValueError("Solver could not return an unsat core: " + response)
        labels = set(self.smt.parse(response))
        return {key for index, key in enumerate(self.model.guards)
                if f"fr_context_{index}" in labels}

    def result(self, verdict, frame, reason=""):
        return dict(verdict=verdict, depth=self.args.depth, last_frame=frame,
                    bounded_clean_frames=frame + (verdict == "bounded-clean"),
                    property=self.model.property_name,
                    property_instance=path_name(self.model.property_path),
                    strategy=self.args.strategy, seed=self.args.seed,
                    projection=self.args.projection, encoding=self.args.encoding,
                    active_groups=len(self.active), total_groups=len(self.model.groups),
                    refinements=self.refinements, queries=self.events, reason=reason,
                    first_candidate_ms=self.first_candidate_ms,
                    loaded_definitions=len(self.definitions.loaded),
                    total_definitions=len(self.definitions.forms),
                    elapsed_ms=round((time.monotonic() - self.started) * 1000, 3),
                    trace=self.trace)

    def write_vcd(self, filename):
        from smtio import MkVcd
        nets = self.model.nets(set(self.model.instances))
        with filename.open("w") as stream:
            vcd = MkVcd(stream)
            for path, net in nets:
                info = self.model.mods[self.model.instances[path]]
                name = [self.model.top, *path, net]
                if net in info.clocks:
                    vcd.add_clock(name, info.clocks[net])
                else:
                    vcd.add_net(name, info.wsize[net])
            for frame, values in enumerate(self.trace):
                vcd.set_time(frame)
                for path, net in nets:
                    vcd.set_net([self.model.top, *path, net], values[path_name(path) + ":" + net])
            vcd.set_time(len(self.trace))

    def confirm(self, frame, all_keys):
        for step in range(frame + 1):
            self.assert_expr(self.model.original(step))
        status = self.check("confirm", frame, all_keys)
        if status == "unsat":
            raise ValueError("Full partition disagrees with original model")
        if status != "sat":
            self.smt.write("(pop 1)")
            return self.result("unknown", frame, "Confirmation query: " + status)
        _, self.trace = self.snapshot(set(self.model.instances), frame)
        self.smt.write("(pop 1)")
        return self.result("refuted", frame)

    def run(self):
        all_keys = set(self.model.groups)
        for frame in range(self.args.depth):
            self.add_frame()
            while True:
                self.begin_query(self.active, frame)
                status = self.check("local", frame, self.active)
                if status == "unsat":
                    self.smt.write("(pop 1)")
                    break
                if status != "sat":
                    self.smt.write("(pop 1)")
                    return self.result("unknown", frame, "Local query: " + status)
                if self.first_candidate_ms is None:
                    self.first_candidate_ms = round((time.monotonic() - self.started) * 1000, 3)
                if self.active == all_keys:
                    # Read back the unmodified predicates before accepting a witness.
                    return self.confirm(frame, all_keys)
                projection, _ = self.snapshot(self.projection_paths(), frame)
                self.smt.write("(pop 1)")
                self.begin_query(all_keys, frame, projection, named=True)
                validation = self.check("validate", frame, all_keys)
                if validation == "sat":
                    return self.confirm(frame, all_keys)
                if validation != "unsat":
                    self.smt.write("(pop 1)")
                    return self.result("unknown", frame, "Validation query: " + validation)
                core = self.core_keys() if self.args.strategy == "core" else set()
                self.smt.write("(pop 1)")
                if self.args.strategy == "core":
                    added = core - self.active
                    if not added:
                        raise ValueError("Infeasible candidate has no missing context in its core")
                else:
                    added = set()
                    while not added and self.scope:
                        self.scope = self.scope[:-1]
                        added = self.model.active_for_scope(self.scope) - self.active
                    if not added:
                        added = all_keys - self.active
                self.active.update(added)
                self.refinements += 1
                event = dict(phase="refine", frame=frame, added=sorted(added))
                self.events.append(event)
                self.log("FR " + json.dumps(event), flush=True)
        return self.result("bounded-clean", self.args.depth - 1)


def argument_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("--seed", required=True, help="Instance path separated by '/', or '.'")
    parser.add_argument("--strategy", choices=("core", "ancestor", "direct"), default="core")
    parser.add_argument("--solver", choices=("z3", "cvc5"), default="z3")
    parser.add_argument("--projection", choices=("boundary", "active"), default="boundary")
    parser.add_argument("--encoding", choices=("lazy", "eager"), default="lazy")
    parser.add_argument("--depth", type=int, default=20, help="Number of frames, as in SBY")
    parser.add_argument("--query-timeout", type=int, default=10000, help="Milliseconds per query")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--dump-smt2", type=Path)
    parser.add_argument("--vcd", type=Path)
    return parser


def main():
    args = argument_parser().parse_args()
    if args.depth < 1 or args.query_timeout < 1:
        raise SystemExit("depth and query-timeout must be positive")
    search = None
    try:
        search = Search(args.model.read_text(), args)
        result = search.run()
        if result["verdict"] == "refuted" and args.vcd:
            search.write_vcd(args.vcd)
    except (ValueError, KeyError) as error:
        result = dict(verdict="error", reason=str(error))
    finally:
        if search is not None:
            search.close()
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print("FR_RESULT " + result["verdict"], flush=True)
    return 1 if result["verdict"] == "error" else 0


if __name__ == "__main__":
    sys.exit(main())
