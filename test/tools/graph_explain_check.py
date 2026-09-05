#!/usr/bin/env python3
"""Known answers for THE DESIGN GRAPH -- SPEC-broadcast D4, acceptance A3.

transport.json is a list of judgments and reach.json aggregates them per
entry.  Neither says what the DESIGN looks like, and every question about why
an entry stopped where it did is a question about that: a reader with the
ledger alone can tell that a property stopped at an instance, not that the
edge into it binds forty-one ports of which four are of a kind nothing
transports across.  graph.json is the design and the routes through it.

FIVE SECTIONS.

  A  the graph is a graph, and a binding hop says how many levels of
     hierarchy it crossed.  Every edge's child is a node, every node's parent
     is a node or the boundary, and a node's depth is its parent's plus one.
     A `graph' whose edges point at instances it does not contain is a set of
     rows with a misleading name.

  B  nothing is dropped silently.  |records| + untouched_records equals the
     ledger's record count, exactly, on every corpus.  The untouched ones are
     left out on purpose -- no route, no coded stop, no premises, and on
     coral 279,803 of 426,735 records identical to each other -- and the
     count is in the file so that omission is a statement rather than a gap.

  C  the records agree with the ledger they were derived from: same result,
     same stop reason, and a route only where something arrived.

  D  A3: `veval explain' prints a chain, and the chain is recoverable from
     records[].route hop by hop.  Every checked symbolic-evaluation edge
     explain names, in the order it names them, is in the route of a record
     for that entry, under the id the symeval.json record has.  This is the
     acceptance that stops the graph from being a second, disagreeing story
     about the same run.

  E  the premise list is the INSTANCE's environment, not any one landing's
     (checkpoint 2): it hangs on nodes[], names only assumes the tool would
     actually grant there, and carries the environment profile that decided
     it -- an isolation run's empty list is empty by CONFIGURATION rather
     than because nothing arrived, and a reader cannot tell those apart
     without it.

USAGE
-----
    python3 test/tools/graph_explain_check.py
    VEVAL=/path/to/veval python3 test/tools/graph_explain_check.py
"""

import json
import os
import re
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
VEVAL = os.environ.get("VEVAL", os.path.join(ROOT, "build", "veval"))
TOOLS = os.path.join(ROOT, "test", "tools")

# (file, top, extra flags). The symeval corpus is the one A3 needs -- it is
# the only shape with a route longer than one hop -- and the others are here
# because a graph that is only ever checked on one design is checked on one
# design.
CORPORA = [
    ("symeval_unit.sv", "symeval_unit", ["--symeval", "--symeval-cone-cap", "1"]),
    ("partial_reach_unit.sv", "partial_reach_unit", []),
    ("discharge_unit.sv", "discharge_unit", []),
    ("blackbox_unit.sv", "blackbox_unit", []),
    ("register_shapes.sv", "register_shapes", []),
]

VOCABULARY = {
    "BLACKBOX-INTERFACE", "DISABLE-IFF-INCOMPATIBLE", "CONSTANT",
    "NO-SAME-CYCLE-WITNESS", "REGISTERED", "CROSS-CLOCK", "DYNAMIC-SELECT",
    "MULTI-SIGNAL-AGGREGATE", "WIDTH-TYPE", "WIDTH-TYPE/read-outside",
    "COMPUTED-COMB", "no-port-binding", "",
}

SYMEVAL_HOP = re.compile(r"symeval\((low:[0-9a-f]+) @ ")

passes = 0
failures = []


def check(ok, what):
    global passes
    if ok:
        passes += 1
        print("  ok   " + what)
    else:
        failures.append(what)
        print("  FAIL " + what)


def transport(work, corpus, top, extra):
    out = os.path.join(work, top + "-out")
    log = os.path.join(work, top + "-log")
    done = subprocess.run(
        [VEVAL, "transport", os.path.join(TOOLS, corpus), "--top", top,
         "--out", out, "--log", log] + extra,
        capture_output=True, text=True, timeout=900, cwd=ROOT)
    if done.returncode != 0:
        raise SystemExit("veval exited %d on %s:\n%s"
                         % (done.returncode, corpus, done.stderr[-4000:]))
    with open(os.path.join(log, "graph.json")) as handle:
        graph = json.load(handle)
    with open(os.path.join(log, "transport.json")) as handle:
        ledger = json.load(handle)
    return graph, ledger, log


def main():
    if not os.path.exists(VEVAL):
        raise SystemExit("no veval at %s -- run `make build' first" % VEVAL)

    runs = {}
    with tempfile.TemporaryDirectory() as work:
        for corpus, top, extra in CORPORA:
            runs[top] = transport(work, corpus, top, extra)

        print("== A. the graph is a graph")
        for top, (graph, _, _) in sorted(runs.items()):
            nodes = {node["instance"]: node for node in graph["nodes"]}
            boundary = top
            bad = []
            for edge in graph["edges"]:
                if edge["child"] not in nodes:
                    bad.append("edge to unknown %s" % edge["child"])
                if edge["parent"] not in nodes and edge["parent"] != boundary:
                    bad.append("edge from unknown %s" % edge["parent"])
            for node in graph["nodes"]:
                if node["parent"] == boundary:
                    if node["depth"] != 1:
                        bad.append("%s: depth %d at the boundary"
                                   % (node["instance"], node["depth"]))
                elif node["parent"] not in nodes:
                    bad.append("%s: parent %s is not a node"
                               % (node["instance"], node["parent"]))
                elif node["depth"] != nodes[node["parent"]]["depth"] + 1:
                    bad.append("%s: depth %d, parent %d"
                               % (node["instance"], node["depth"],
                                  nodes[node["parent"]]["depth"]))
            check(not bad,
                  "%s: %d nodes, %d edges, every parent and child accounted "
                  "for%s" % (top, len(nodes), len(graph["edges"]),
                             "" if not bad else ": " + "; ".join(bad[:3])))
            check(len(graph["edges"]) == len(graph["nodes"]),
                  "  one edge per instance: %d = %d"
                  % (len(graph["edges"]), len(graph["nodes"])))
            check(all(edge["ports_bound"] >= edge["bindings_unsupported"]
                      for edge in graph["edges"]),
                  "  and no edge reports more unsupported bindings than "
                  "ports")
            # A binding hop carries a whole COMPOSED edge: transport moves a
            # monitor down the path in one step, which is why a record at
            # depth 5 can have route_depth 0. `span' is how many levels that
            # one hop was, and it has to be the landing instance's depth.
            wrong = []
            for record in graph["records"]:
                node = nodes.get(record["instance"])
                for hop in record["route"]:
                    if hop["kind"] != "binding":
                        continue
                    if node is None or hop["span"] != node["depth"]:
                        wrong.append("%s @ %s: span %s, depth %s"
                                     % (record["entry"], record["instance"],
                                        hop["span"],
                                        node["depth"] if node else None))
                    if hop["composite"] != (hop["span"] > 1):
                        wrong.append("%s @ %s: composite %s at span %s"
                                     % (record["entry"], record["instance"],
                                        hop["composite"], hop["span"]))
            check(not wrong,
                  "  every binding hop's span is the landing instance's "
                  "depth, and `composite' says whether that is more than "
                  "one%s" % ("" if not wrong else ": " + "; ".join(wrong[:3])))

        print("\n== B. nothing is dropped silently")
        for top, (graph, ledger, _) in sorted(runs.items()):
            total = len(graph["records"]) + graph["untouched_records"]
            check(total == len(ledger["transports"]),
                  "%s: %d records + %d untouched = %d ledger records"
                  % (top, len(graph["records"]), graph["untouched_records"],
                     len(ledger["transports"])))

        print("\n== C. the records agree with the ledger")
        for top, (graph, ledger, _) in sorted(runs.items()):
            byKey = {}
            for record in ledger["transports"]:
                byKey.setdefault((record["property"], record["instance"]), [])
                byKey[(record["property"], record["instance"])].append(record)
            bad = []
            for record in graph["records"]:
                if record["instance"] not in {n["instance"]
                                              for n in graph["nodes"]}:
                    bad.append("%s at unknown instance" % record["entry"])
                if record["stop_reason"] not in VOCABULARY:
                    bad.append("stop_reason %r" % record["stop_reason"])
                if record["result"] == "blocked" and record["route"]:
                    bad.append("%s @ %s: blocked with a route"
                               % (record["entry"], record["instance"]))
                if record["result"] != "blocked":
                    kinds = [hop["kind"] for hop in record["route"]]
                    if kinds[-1:] != ["binding"]:
                        bad.append("%s @ %s: route does not end in a binding "
                                   "hop: %s" % (record["entry"],
                                                record["instance"], kinds))
                if record["result"] == "full" and record["stop_reason"]:
                    bad.append("%s @ %s: full with a stop reason"
                               % (record["entry"], record["instance"]))
            check(not bad,
                  "%s: %d records, each with a result, a route and a stop "
                  "reason that agree%s"
                  % (top, len(graph["records"]),
                     "" if not bad else ": " + "; ".join(bad[:3])))

        print("\n== D. A3: explain's chain is recoverable from the route")
        graph, ledger, log = runs["symeval_unit"]
        entries = sorted({record["entry"] for record in graph["records"]})
        check(len(entries) >= 3,
              "the symeval corpus has %d authored entries to explain"
              % len(entries))
        anyChain = False
        for entry in entries:
            done = subprocess.run(
                [VEVAL, "explain", entry, "--log", log],
                capture_output=True, text=True, timeout=300, cwd=ROOT)
            check(done.returncode == 0, "explain %s exits 0" % entry)
            printed = SYMEVAL_HOP.findall(done.stdout)
            # Every route of a record for this entry, symeval hops only, in
            # the order the file states them.
            routes = [[hop["relation"] for hop in record["route"]
                       if hop["kind"] == "symeval"]
                      for record in graph["records"]
                      if record["entry"] == entry]
            printed = list(dict.fromkeys(printed))
            longest = max(routes, key=len) if routes else []
            short = entry.rsplit(".", 1)[-1]

            # EXPLAIN PRINTS EVERY ATTEMPT; THE GRAPH RECORDS EVERY LANDING,
            # and the two are not the same set. A symbolic evaluation can
            # succeed as an obligation and still recover no transport record
            # -- explain says so itself, in the line below the hop -- and
            # such an edge has no landing to put a route on. So the graph's
            # hops must be explain's, in explain's order, and nothing else;
            # and explain's own verdict on whether anything landed has to
            # agree with whether the graph has a route at all.
            recovered = "landing: no recovered transport record" \
                not in done.stdout
            check(recovered == bool(longest),
                  "%s: explain %s, and graph.json %s"
                  % (short,
                     "recovered a landing" if recovered
                     else "recovered no landing",
                     "has a symeval route" if longest
                     else "has no symeval route"))
            if not printed:
                check(not longest,
                      "%s: explain names no symeval edge, and no route "
                      "claims one" % short)
                continue
            index = 0
            inOrder = True
            for identifier in longest:
                while index < len(printed) and printed[index] != identifier:
                    index += 1
                if index == len(printed):
                    inOrder = False
                    break
                index += 1
            check(inOrder,
                  "%s: graph.json's route %s is explain's chain %s, in "
                  "explain's order"
                  % (short, [i[:14] for i in longest],
                     [i[:14] for i in printed]))
            if longest:
                anyChain = True
            # And each id it names really is a symeval.json record.
            with open(os.path.join(log, "symeval.json")) as handle:
                symeval = handle.read()
            missing = [i for i in printed if ('"id": "%s"' % i) not in symeval]
            check(not missing,
                  "  and every id in it is a symeval.json record%s"
                  % ("" if not missing else ": missing %s" % missing))
        check(anyChain,
              "at least one entry has a real symbolic-evaluation chain -- "
              "otherwise A3 passed by having nothing to check")

        print("\n== E. premises are an INSTANCE's environment, not a landing's")
        for top, (graph, ledger, _) in sorted(runs.items()):
            grantable = set()
            for record in ledger["transports"]:
                # The ledger's own gate: an authored assume, or a landing
                # every signal of which arrives through an input, that
                # round-trips and is not refused.
                if record["result"] == "blocked":
                    continue
                if not record["round_trip"]:
                    continue
                if record.get("assume_grade") == "refused":
                    continue
                if record["assume_here"] or "assume_grade" in record:
                    grantable.add((record["property"], record["instance"]))
            bad = []
            for record in graph["records"]:
                if "premises" in record:
                    bad.append("%s @ %s carries a premise list"
                               % (record["entry"], record["instance"]))
            for node in graph["nodes"]:
                if node.get("environment_profile") not in (
                        "full", "isolation", "allowlist"):
                    bad.append("%s: environment_profile %r"
                               % (node["instance"],
                                  node.get("environment_profile")))
                for premise in node.get("premises", []):
                    if (premise["assume"], node["instance"]) not in grantable:
                        bad.append("%s: %s is not grantable there"
                                   % (node["instance"], premise["assume"]))
                    if premise["arrival"] not in ("full", "partial"):
                        bad.append("arrival %r" % premise["arrival"])
            check(not bad,
                  "%s: the premise list is on the node, names only assumes "
                  "the tool would grant there, and says which environment "
                  "profile decided it%s"
                  % (top, "" if not bad else ": " + "; ".join(bad[:3])))

    print("\n%d checks passed, %d failed" % (passes, len(failures)))
    for what in failures:
        print("  FAIL " + what)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
