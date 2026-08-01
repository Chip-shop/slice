#!/usr/bin/env python3
"""How many of a design's modules does the frontend elaborate?

Elaborates each module in turn, resolving its file closure the way any real
flow would, and prints a tally plus the reason for every failure.

The point of the closure resolution is that a failure should mean the
frontend could not handle the module, not that this script did not hand it
the right files. Getting that wrong understates the frontend badly: an
earlier version of this survey fed each module a single file and no synthesis
define, and reported six modules as broken that elaborate cleanly when asked
properly.

  scripts/elaboration_survey.py --dir benchmark/PLENA/design/rtl/src/src \\
      --inc benchmark/PLENA/design/rtl/src/include --inc benchmark/PLENA/design/rtl/src/src/definitions \\
      --define VIVADO_SYNTHESIS --modules modules.txt
"""
import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EBMC = ROOT / "third_party/hw-cbmc/src/ebmc/ebmc"

MODULE_RE = re.compile(r"^\s*module\s+([A-Za-z_]\w*)", re.M)
PACKAGE_RE = re.compile(r"^\s*package\s+([A-Za-z_]\w*)", re.M)
NOT_FOUND_RE = re.compile(r"module [`'\"]([A-Za-z_]\w*)['\"] not found")

# `child u_child (' or `child #(...) u_child ('. Deliberately loose about
# what sits between the two names, because a parameter list can contain
# anything; the name that opens the item is what identifies the instance.
INSTANCE_RE = re.compile(
    r"^[ \t]*([A-Za-z_]\w*)[ \t\r\n]*(?:#[^;]*?)?[ \t\r\n]+([A-Za-z_]\w*)"
    r"[ \t\r\n]*(?:\[[^\]]*\][ \t\r\n]*)?\(", re.M | re.S)

# Words that open a statement and would otherwise read as a module name.
NOT_A_MODULE = {
    "if", "else", "for", "while", "case", "casex", "casez", "repeat",
    "forever", "always", "always_ff", "always_comb", "always_latch",
    "initial", "assign", "return", "function", "task", "module", "endmodule",
    "generate", "begin", "end", "assert", "assume", "cover", "property",
    "sequence", "posedge", "negedge", "wait", "disable", "typedef", "import",
}


def index_sources(dirs):
    """module/package name -> the file that declares it."""
    modules, packages = {}, {}
    for d in dirs:
        for f in sorted(Path(d).rglob("*")):
            if f.suffix not in (".sv", ".v", ".svh") or not f.is_file():
                continue
            try:
                text = f.read_text(errors="replace")
            except OSError:
                continue
            for name in MODULE_RE.findall(text):
                modules.setdefault(name, f)
            for name in PACKAGE_RE.findall(text):
                packages.setdefault(name, f)
    return modules, packages


def module_bodies(dirs):
    """module name -> its own text, from `module X' to the next `endmodule'."""
    bodies = {}
    for d in dirs:
        for f in sorted(Path(d).rglob("*")):
            if f.suffix not in (".sv", ".v") or not f.is_file():
                continue
            try:
                text = f.read_text(errors="replace")
            except OSError:
                continue
            text = re.sub(r"//[^\n]*", "", text)
            text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            for m in re.finditer(r"^\s*module\s+([A-Za-z_]\w*)", text, re.M):
                stop = text.find("endmodule", m.end())
                bodies.setdefault(
                    m.group(1),
                    text[m.end():stop if stop != -1 else len(text)])
    return bodies


def instantiation_closure(top, modules, dirs):
    """Every module reachable from `top' by instantiation, including `top'.

    This is what makes the survey's denominator derivable from the design
    rather than from a hand-kept list: the question worth asking is how much
    of what a top ACTUALLY instantiates the frontend takes, and a list that
    lives outside the repository cannot be checked by anyone else.

    The scan is lexical and deliberately over-approximates -- a known module
    name appearing where an instantiation would appear is counted, comments
    and strings having been stripped first. Over-approximating is the safe
    direction: it can only enlarge the denominator, never flatter the result.
    """
    bodies = module_bodies(dirs)
    reached, queue = set(), [top]

    while queue:
        name = queue.pop()
        if name in reached:
            continue
        reached.add(name)
        for child, _instance in INSTANCE_RE.findall(bodies.get(name, "")):
            if child in NOT_A_MODULE or child == name:
                continue
            if child in modules and child not in reached:
                queue.append(child)

    return sorted(reached)


def elaborate(top, modules, packages, args):
    """Add files until the frontend stops asking for more, then report."""
    files, seen = [], set()
    if top in modules:
        files.append(modules[top])
        seen.add(top)
    else:
        return None, "no source declares this module", []

    package_seeded = set()

    for _ in range(args.rounds):
        cmd = [str(EBMC)] + [str(f) for f in files]
        cmd += ["--systemverilog", "--top", top, "--show-trans"]
        for i in args.inc:
            cmd += ["-I", i]
        for d in args.define:
            cmd += ["-D", d]

        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               timeout=args.timeout)
        except subprocess.TimeoutExpired:
            return False, f"timeout after {args.timeout}s", files

        out = r.stdout + r.stderr

        missing = [m for m in NOT_FOUND_RE.findall(out)
                   if m not in seen and m in modules]
        if missing:
            for m in missing:
                files.append(modules[m])
                seen.add(m)
            continue

        # A package the compilation unit has not been given. Add only the
        # one that was named: seeding every package header instead breaks
        # any module whose own headers then get declared twice.
        named = [p for p in packages
                 if p not in package_seeded and
                 re.search(r"\b" + re.escape(p) + r"\b", out)]
        if named:
            for p in named:
                package_seeded.add(p)
                if packages[p] not in files:
                    files.insert(0, packages[p])
            continue

        if r.returncode == 0 and "ERROR" not in out:
            return True, "", files

        return False, first_diagnostic(out), files

    return False, "closure did not settle", files


def first_diagnostic(out):
    """The frontend's own message, not the generic trailer after it."""
    generic = ("CONVERSION ERROR", "PARSING ERROR")
    lines = [l for l in out.splitlines() if l.strip()]

    for line in lines:
        if re.search(r"error|not found|failed|Invariant|unknown", line, re.I) \
                and line.strip() not in generic:
            return re.sub(r"^.*?line \d+: ", "", line)[:120]

    # An invariant violation prints its report before the trailer.
    body = [l for l in lines if l.strip() not in generic]
    return (body[-1] if body else "unknown")[:120]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", action="append", required=True,
                    help="directory to search for module declarations")
    ap.add_argument("--inc", action="append", default=[])
    ap.add_argument("--define", action="append", default=[])
    ap.add_argument("--modules", help="file listing the modules to survey; "
                                      "default is every module found")
    ap.add_argument("--closure-of", metavar="TOP",
                    help="survey the instantiation closure of TOP instead of "
                         "every module; this is the scope that a claim about "
                         "a design should be measured against")
    ap.add_argument("--json", help="write the full result here")
    ap.add_argument("--rounds", type=int, default=200)
    ap.add_argument("--timeout", type=int, default=600)
    args = ap.parse_args()

    modules, packages = index_sources(args.dir)

    if args.modules:
        wanted = Path(args.modules).read_text().split()
    elif args.closure_of:
        if args.closure_of not in modules:
            print(f"no source declares `{args.closure_of}'", file=sys.stderr)
            return 1
        wanted = instantiation_closure(args.closure_of, modules, args.dir)
        print(f"instantiation closure of {args.closure_of}: "
              f"{len(wanted)} modules\n")
    else:
        wanted = sorted(modules)

    rows, tally = [], Counter()

    for name in wanted:
        ok, reason, files = elaborate(name, modules, packages, args)
        if ok is None:
            status = "NO_SOURCE"
        elif ok:
            status = "ELABORATED"
        else:
            status = "FAILED"
        tally[status] += 1
        rows.append({"module": name, "status": status, "reason": reason,
                     "closure": len(files)})
        mark = {"ELABORATED": "ok  ", "FAILED": "FAIL", "NO_SOURCE": "----"}[status]
        print(f"  {mark} {name}" + (f"  <- {reason}" if reason else ""), flush=True)

    print()
    print("TALLY:", dict(tally), f" of {len(wanted)} modules")

    buckets = Counter()
    for r in rows:
        if r["status"] == "FAILED":
            buckets[re.sub(r"[`'\"][^`'\"]*[`'\"]", "X", r["reason"])[:70]] += 1
    if buckets:
        print("\nFAILURE PATTERNS:")
        for k, v in buckets.most_common():
            print(f"  {v:4d}  {k}")

    if args.json:
        Path(args.json).write_text(
            json.dumps({"tally": dict(tally), "rows": rows}, indent=1))

    return 0


if __name__ == "__main__":
    sys.exit(main())
