#!/bin/bash
# Reproducer: the in-process prove path (transport --prove) decides a landing
# on the module's DEFAULT elaboration when the instance overrides a
# `parameter type'; evaluate's elaborationMismatch guard catches the same
# landing, transport --prove does not.
here=$(cd "$(dirname "$0")" && pwd)
veval=${VEVAL:-$here/../../../../build/veval}
work=${WORK:-$(mktemp -d)}
ulimit -v 16000000
echo "== transport --prove (in-process prove path)"
timeout 300 "$veval" transport "$here/design.sv" "$here/spec.sv" --top typeparam_unit \
    --log "$work/log" --prove --prove-memory 14 --out "$work/out" 2>&1 | grep -E '^prove '
grep -h "  // proof:" "$work/out/fixed_mult_zero_spec.sv"
echo "== evaluate (monolithic baseline, same engine)"
timeout 300 "$veval" evaluate "$here/design.sv" "$here/spec.sv" --top typeparam_unit \
    --engine k-induction --memory 14 --timeout 120 2>/dev/null | grep -A3 'p_zero_needs_zero_operand$' | cut -c1-200
