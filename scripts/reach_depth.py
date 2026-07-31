#!/usr/bin/env python3
"""How far one signal's value travels, as a function of hop count.

This produces a number that goes in the paper, so it is a script in the
repository rather than something typed at a prompt -- the same rule the drift
patch had to be brought under.

WHY IT EXISTS. The sequential-dependency search in `veval transport' has a hop
bound, and a bound needs a reason. The reason is not cost: the search belongs
to the signal, is cached per signal, and even unbounded it is seconds. The
reason is that an unbounded search on a real design reaches most of it, so
"a path exists" becomes true of nearly every pair and REGISTERED stops
carrying information. The bound is what makes the answer mean something, and
the rule -- frozen in 讨论.md -- is: TAKE THE BOUND BELOW THE FIRST
REACHABILITY CLIFF. This measures where that cliff is.

Every subject gets its curve measured before its attribution run, and the
bound is set by the same rule or the run discloses that it reused another
subject's.

WHAT IT MEASURES, AND WHAT IT DOES NOT. The graph is built from the netlist
text, not from the elaborated design: a node is (module, signal), and the
netlists are fully specialised -- each module name carries its instance path
after `$' -- so the module name is the scope and no hierarchy expansion is
needed. That is an approximation of the graph the tool actually walks, which
has an auxiliary wire per expression and so is roughly twice as deep. It is
the right approximation for locating a cliff, which is an order-of-magnitude
question, and the wrong one for reading off an exact hop count. Where an exact
count is needed, take it from the tool's own witness path.

Three edge kinds:

  comb     assign lhs = f(rhs)       an equality; also measured undirected,
                                     because invar() has no direction and
                                     following it both ways is a design choice
                                     with a measurable cost
  port     .p(expr) on an instance   an equality, always undirected
  delay    q <= d inside an always   crosses one clock edge

  scripts/reach_depth.py netlist.v plena exe_stage_op
"""
import argparse
import collections
import re
import sys

IDENT = re.compile(r"\\[^\s]+|[A-Za-z_][A-Za-z_0-9$]*")
KEYWORDS = {"assign", "always", "posedge", "negedge", "begin", "end", "if",
            "else", "module", "endmodule", "input", "output", "wire", "reg",
            "parameter", "localparam", "or", "and", "not"}


def symbols(text):
    """The names in a fragment: literals and bit indices are not names."""
    text = re.sub(r"\d+'[bhdox][0-9a-fA-FxzXZ_?]*", " ", text)
    return [m.group(0) for m in IDENT.finditer(text)
            if m.group(0) not in KEYWORDS and not m.group(0).isdigit()]


def build(path):
    """(comb, back, delay, port), each a map from node to the nodes it feeds."""
    comb = collections.defaultdict(set)
    back = collections.defaultdict(set)
    delay = collections.defaultdict(set)
    port = collections.defaultdict(set)

    module, pending, in_always, child = None, "", False, None

    with open(path, errors="replace") as handle:
        for raw in handle:
            line = raw.strip()
            if line.startswith("module "):
                module = symbols(line.split("(")[0].replace("module", "", 1))[0]
                continue
            if line.startswith("endmodule"):
                module = None
                continue
            if module is None:
                continue

            header = re.match(r"^(\\\S+)\s+\S+\s*\($", line)
            if header:
                child = header.group(1)
                continue
            if child:
                binding = re.match(r"^\.(\S+)\((.*)\),?$", line)
                if binding:
                    formal = binding.group(1)
                    for name in symbols(binding.group(2)):
                        port[(module, name)].add((child, formal))
                        port[(child, formal)].add((module, name))
                if line.endswith(");") or line == ");":
                    child = None
                continue

            if line.startswith("always"):
                in_always = True
                continue

            pending += " " + line
            if ";" not in pending:
                continue
            statement, pending = pending.split(";", 1)[0], ""

            if "<=" in statement and in_always:
                lhs, rhs = statement.split("<=", 1)
                targets = symbols(lhs)
                if targets:
                    for name in symbols(rhs):
                        delay[(module, name)].add((module, targets[0]))
                in_always = False
                continue
            in_always = False

            if statement.strip().startswith("assign") and "=" in statement:
                lhs, rhs = statement.strip()[len("assign"):].split("=", 1)
                targets = symbols(lhs)
                if not targets:
                    continue
                target = (module, targets[0])
                for name in symbols(rhs):
                    comb[(module, name)].add(target)
                    back[target].add((module, name))

    return comb, back, delay, port


def walk(start, relations, hops=None):
    """(rows, total): the frontier size at each hop, and everything reached."""
    seen, frontier, rows = {start}, [start], []
    hop = 0
    while frontier and (hops is None or hop < hops):
        hop += 1
        nxt = []
        for node in frontier:
            for relation in relations:
                for target in relation.get(node, ()):
                    if target not in seen:
                        seen.add(target)
                        nxt.append(target)
        if not nxt:
            break
        rows.append((hop, len(nxt), len(seen)))
        frontier = nxt
    return rows, len(seen)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("netlist")
    parser.add_argument("module", help="the module the signal is declared in")
    parser.add_argument("signal")
    parser.add_argument("--show", type=int, default=10,
                        help="how many hops to print before summarising")
    args = parser.parse_args()

    comb, back, delay, port = build(args.netlist)

    nodes = set()
    for relation in (comb, back, delay, port):
        for source, targets in relation.items():
            nodes.add(source)
            nodes.update(targets)
    print(f"{len(nodes)} nodes in the design graph\n", file=sys.stderr)

    start = (args.module, args.signal)
    if start not in nodes:
        raise SystemExit(f"{args.module}.{args.signal} is not in the graph")

    forward = [comb, port, delay]
    rows, total = walk(start, forward)
    print(f"forward reach from {args.module}.{args.signal}", file=sys.stderr)
    print(f"{'hop':>5}{'new':>10}{'cumulative':>13}{'of design':>12}",
          file=sys.stderr)
    cliff = None
    previous = 0
    for hop, new, cumulative in rows[:args.show]:
        print(f"{hop:>5}{new:>10}{cumulative:>13}"
              f"{100 * cumulative / len(nodes):>11.2f}%", file=sys.stderr)
        # The cliff: the first hop that multiplies the reached set by an
        # order of magnitude. Named here so the rule is applied by the script
        # rather than by whoever reads the table.
        if cliff is None and previous and new > 10 * previous:
            cliff = hop
        previous = new
    if len(rows) > args.show:
        print(f"  ... {len(rows) - args.show} further hops", file=sys.stderr)

    _, undirected = walk(start, [comb, back, port, delay])
    print(f"\nunbounded, directed  : {total:>9}"
          f"  ({100 * total / len(nodes):.1f}% of the design)", file=sys.stderr)
    print(f"unbounded, undirected: {undirected:>9}"
          f"  ({100 * undirected / len(nodes):.1f}%)", file=sys.stderr)

    if cliff:
        print(f"\nfirst cliff at hop {cliff}; the rule sets the bound at "
              f"{cliff - 1}", file=sys.stderr)
    else:
        print("\nno cliff in the printed range: disclose that this subject "
              "reuses another's bound", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
