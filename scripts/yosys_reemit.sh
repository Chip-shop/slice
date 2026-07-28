#!/bin/sh
# Re-emit SystemVerilog that our frontend refuses, via Yosys + slang.
#
# The frontend is not the contribution and it is not going to be complete.
# When it refuses a module, the answer is not to hand-write an abstraction --
# that is how a verification result becomes a statement about something
# nobody wrote -- but to run the real source through another frontend and
# keep the real semantics.
#
# `--keep-hierarchy' is load-bearing and not an optimisation. Without it
# Yosys flattens the design into a single module, and a single module has no
# instantiation edges: sigma is empty, nothing transports, and the whole
# point of the tool is gone. Anything that changes this script must check
# that `veval sigma' still reports edges afterwards.
#
# `--blackbox PATTERN' throws a module's body away and keeps its interface.
# See below for why it is not optional on PLENA. Anything blackboxed must be
# named in the write-up: a property that reaches such a module is a property
# about nothing.
#
# What is lost is real and must be stated when this path is used.
#
# The output is Yosys's netlist-level view of the source, so names are
# Yosys's names, and any SVA in the input does not survive. Properties have
# to be stated against the re-emitted names, or -- better -- stated at a
# parent that our own frontend does take, and transported down.
#
# And a module instantiated with different parameters becomes several
# modules: `mx_first_row_pe$top.row_inx[0]...' and so on, one per instance.
# That is not a defect -- it is what parameter specialisation means once the
# hierarchy is kept -- but it changes what "verify the child once" buys. Two
# instances of the same source module with the same parameters do share a
# re-emitted module; two with different parameters do not, and cannot.
#
# Needs yosys with the slang plugin. oss-cad-suite ships both; point
# YOSYS at it if it is not on PATH.
#
#   scripts/yosys_reemit.sh -o out.v -I include/ -D SYNTHESIS a.sv b.sv ...

set -eu

yosys=${YOSYS:-}
if [ -z "$yosys" ]; then
    for candidate in \
        "$(command -v yosys 2>/dev/null || true)" \
        "$HOME/.local/oss-cad-suite/bin/yosys"
    do
        [ -n "$candidate" ] && [ -x "$candidate" ] && yosys=$candidate && break
    done
fi
if [ -z "$yosys" ] || [ ! -x "$yosys" ]; then
    echo "yosys not found. Install oss-cad-suite, or set YOSYS=/path/to/yosys" >&2
    exit 1
fi

out=
top=
slang_args=
files=
blackbox=

while [ $# -gt 0 ]; do
    case $1 in
        -o) out=$2; shift 2 ;;
        --top) top=$2; shift 2 ;;
        --blackbox) blackbox="$blackbox $2"; shift 2 ;;
        -I) slang_args="$slang_args -I$2"; shift 2 ;;
        -I*) slang_args="$slang_args $1"; shift ;;
        -D) slang_args="$slang_args -D$2"; shift 2 ;;
        -D*) slang_args="$slang_args $1"; shift ;;
        -h|--help)
            echo "usage: $0 -o OUT.v [--top MODULE] [--blackbox PATTERN]" \
                 "[-I DIR] [-D NAME] FILE..." >&2
            exit 0 ;;
        -*) echo "$0: unknown option $1" >&2; exit 1 ;;
        *)  files="$files $1"; shift ;;
    esac
done

if [ -z "$out" ]; then
    echo "$0: -o OUT.v is required" >&2
    exit 1
fi
if [ -z "$files" ]; then
    echo "$0: no input files" >&2
    exit 1
fi

# --single-unit: the sources are one compilation unit, which is what the
#   design assumes -- a package declared in one file is visible in the next.
# --keep-hierarchy: see above. Do not remove.
# --ignore-assertions: the input's own immediate assertions are elaboration
#   -time parameter checks, and carrying them through only adds noise -- our
#   properties come from the spec, not from here. It is also load-bearing on
#   PLENA: the plugin cannot translate `assert (...) else $fatal("...")' at
#   all and stops with "Feature unimplemented".
read_cmd="read_slang --single-unit --keep-hierarchy --ignore-assertions${slang_args}$files"
[ -n "$top" ] && read_cmd="$read_cmd --top $top"

# bwmuxmap, bmuxmap, demuxmap: Yosys has internal cells with no Verilog
# spelling, and write_verilog emits them as instantiations of modules it
# never defines -- `module `$bwmux' not found' from the next tool along.
# These passes lower them to ordinary logic. They do not flatten anything,
# so the hierarchy survives.
# Blackboxing keeps a module's interface and throws its body away, so the
# next tool sees ports with nothing driving the outputs -- free, which is the
# sound direction. It is the standard move for a memory, and it is not
# optional here: PLENA's vector SRAM is a genuine dual-WRITE-port RAM, and
# our engine's assignment tracker drops a non-constant array index to "the
# whole symbol", so it cannot say "different addresses of the same array" and
# treats two write ports as a conflict.
#
# It is an ABSTRACTION and has to be reported as one. A property that reaches
# a blackboxed module is a property about nothing.
bb_cmd=
for pattern in $blackbox; do
    bb_cmd="$bb_cmd blackbox $pattern;"
done

# Two writes, then concatenate. `write_verilog' SKIPS a blackboxed module
# entirely unless -blackboxes is given, and with -blackboxes it writes ONLY
# those, so neither call alone produces a complete file. The blackbox pass
# emits the interface with no body, which is exactly the stub we want, and
# -noattr strips the `blackbox' attribute so the next tool reads it as an
# ordinary module whose outputs nothing drives.
if [ -n "$bb_cmd" ]; then
    bodies=$(mktemp) && stubs=$(mktemp)
    trap 'rm -f "$bodies" "$stubs"' EXIT

    "$yosys" -m slang -p \
        "$read_cmd; bwmuxmap; bmuxmap; demuxmap;$bb_cmd \
         write_verilog -noattr $bodies; \
         write_verilog -noattr -blackboxes $stubs"

    cat "$stubs" "$bodies" > "$out"
else
    "$yosys" -m slang -p \
        "$read_cmd; bwmuxmap; bmuxmap; demuxmap; write_verilog -noattr $out"
fi

echo "wrote $out" >&2
