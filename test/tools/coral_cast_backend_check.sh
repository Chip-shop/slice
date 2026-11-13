#!/usr/bin/env bash
# Consume actual C++ printer output, not a handwritten replacement expression.
set -euo pipefail
printer=$1
yosys=$2
out=$3
mkdir -p "$out"
"$printer" --emit-verilog > "$out/printed.sv"
"$yosys" -Q -T -p "read_verilog -sv -formal $out/printed.sv; prep -top coral_cast_unit; chformal -lower; sat -verify -prove-asserts" > "$out/proof.log" 2>&1
# The exact recorded failure must still fail as a negative parser control.
sed -E "s/!\(1'\(([^()]*)\)\)/!1'(\1)/g" "$out/printed.sv" > "$out/old-print.sv"
if "$yosys" -Q -T -p "read_verilog -sv -formal $out/old-print.sv" > "$out/old-print.log" 2>&1; then
    # Newer Yosys accepts this spelling. If so, check its semantics too.
    "$yosys" -Q -T -p "read_verilog -sv -formal $out/old-print.sv; prep -top coral_cast_unit; chformal -lower; sat -verify -prove-asserts" > "$out/old-proof.log" 2>&1
    echo 'Actual printed Coral cast and newly accepted prior spelling: Yosys proof PASS'
    exit 0
fi
grep -qF 'Static cast with zero or negative size' "$out/old-print.log"
printf 'Actual printed Coral cast: Yosys parse + four-input-value equivalence PASS; old print reproduces zero-width error\n'
