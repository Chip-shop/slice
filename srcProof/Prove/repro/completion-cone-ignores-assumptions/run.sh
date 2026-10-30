#!/bin/bash
# Reproducer: the completion-cone pruner (evaluate --tainted) reports a
# transported verdict as completion-independent although it was decided by a
# don't-care read as zero -- through an ASSUMPTION's atoms, which the cone
# never seeds.
here=$(cd "$(dirname "$0")" && pwd)
veval=${VEVAL:-$here/../../../../build/veval}
work=${WORK:-$(mktemp -d)}
ulimit -v 16000000
echo "== zero-read netlist, --tainted names the don't-care wire"
timeout 300 "$veval" evaluate "$here/design.sv" "$here/spec.sv" --top cone_unit \
    --engine k-induction --tainted "$here/tainted.txt" --memory 14 --timeout 120 2>/dev/null \
    | grep -A3 "p_no_gnt$" | sed -E "s/  [0-9.]+s \(.*MB/ .../; s/(\[completion-dependent[^]]*\]).*/\1/; s/  \[query.*//"
echo "== same design with the don't-care made free (veval freex)"
cat "$here/design.sv" "$here/spec.sv" > "$work/joined.sv"
timeout 300 "$veval" freex "$work/joined.sv" --top cone_unit --out "$work/free.sv" \
    --list "$work/free.list" 2>/dev/null
timeout 300 "$veval" evaluate "$work/free.sv" --top cone_unit --engine k-induction \
    --tainted "$work/free.list" --memory 14 --timeout 120 2>/dev/null \
    | grep -A3 "p_no_gnt$" | sed -E "s/  [0-9.]+s \(.*MB/ .../; s/(\[completion-dependent[^]]*\]).*/\1/; s/  \[query.*//"
