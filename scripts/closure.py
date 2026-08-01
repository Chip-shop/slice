#!/usr/bin/env python3
"""Resolve the file closure of a top module and run a veval/ebmc command on it.

The frontend needs every module of the hierarchy in one compilation unit, and
nothing in a Verilog source says which file a module lives in. So: start with
the files given, run, and whenever the frontend says `module X not found`, add
the file that declares X and run again. Stops when the answer stops changing.

  scripts/closure.py --top plena_spec --dir benchmark/PLENA/design/rtl/src/src \
      --seed benchmark/PLENA/spec/plena_spec.sv -- --show-properties
"""
import argparse, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", required=True)
    ap.add_argument("--dir", action="append", default=[],
                    help="directory to search for module declarations")
    ap.add_argument("--seed", action="append", default=[],
                    help="file that must be in the compilation unit")
    ap.add_argument("--inc", action="append", default=[])
    ap.add_argument("--define", action="append", default=[])
    ap.add_argument("--tool", default=str(ROOT / "third_party/hw-cbmc/src/ebmc/ebmc"))
    ap.add_argument("--subcommand", default=None,
                    help="for veval: the subcommand to pass first")
    ap.add_argument("--rounds", type=int, default=200)
    ap.add_argument("rest", nargs=argparse.REMAINDER)
    args = ap.parse_args()

    # module -> file, over every source we are allowed to pull in
    mod_of = {}
    for d in args.dir:
        for f in sorted(Path(d).rglob("*")):
            if f.suffix not in (".sv", ".v", ".svh") or not f.is_file():
                continue
            try:
                text = f.read_text(errors="replace")
            except OSError:
                continue
            for m in re.findall(r"^\s*module\s+([A-Za-z_]\w*)", text, re.M):
                mod_of.setdefault(m, f)

    files = [Path(s) for s in args.seed]

    # The top's own file, unless a seed already named it. Without this the
    # first round has nothing to compile and the frontend reports "no design
    # files given" rather than a missing module, so the loop never starts.
    # Appended, not prepended: a --seed is usually a package that must be
    # compiled before anything referring to it, and putting the top ahead of
    # it defeats the point of naming a seed at all.
    if args.top in mod_of and mod_of[args.top] not in files:
        files.append(mod_of[args.top])
    seen = set()
    extra = [a for a in args.rest if a != "--"]

    for _ in range(args.rounds):
        cmd = [args.tool]
        if args.subcommand:
            cmd.append(args.subcommand)
        cmd += [str(f) for f in files]
        cmd += ["--systemverilog", "--top", args.top]
        for i in args.inc:
            cmd += ["-I", i]
        for d in args.define:
            cmd += ["-D", d]
        cmd += extra

        r = subprocess.run(cmd, capture_output=True, text=True, timeout=1800)
        out = r.stdout + r.stderr

        missing = [m for m in re.findall(r"module [`'\"]([A-Za-z_]\w*)['\"] not found", out)
                   if m not in seen and m in mod_of]
        if not missing:
            print(out)

            # Say plainly whether it worked. The closure list looks identical
            # either way, and reading it as success has cost this project real
            # time more than once -- the diagnostic is on stdout, the list on
            # stderr, and greps land on the wrong one.
            failed = r.returncode != 0 or "ERROR" in out
            print(f"--- closure: {len(files)} files  "
                  f"{'FAILED TO ELABORATE' if failed else 'elaborated ok'}",
                  file=sys.stderr)
            for f in files:
                print(f"---   {f}", file=sys.stderr)
            return 1 if failed else 0
        for m in missing:
            files.append(mod_of[m])
            seen.add(m)

    print(out)
    return 1


if __name__ == "__main__":
    sys.exit(main())
