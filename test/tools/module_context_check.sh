#!/usr/bin/env bash
# Known answers for the consflow_context Yosys pass on the existing
# accumulator corpus (test/tools/sby_unit_design.v, shape copied from PLENA
# mx_default_pe; fast_refute_unit.sv carries the immutable assertions).
# Usage: module_context_check.sh YOSYS PLUGIN OUT_DIR
set -u
yosys=$1; plugin=$2; out=$3
root=$(cd "$(dirname "$0")/../.." && pwd)
design="$root/test/tools/sby_unit_design.v"
harness="$root/test/tools/fast_refute_unit.sv"
mkdir -p "$out"
rtlil_options=
if "$yosys" -Q -T -p 'help write_rtlil' | grep -q -- '-readable'; then rtlil_options=-readable; fi
failures=0
ok() { echo "  ok   $1"; }
fail() { echo "  FAIL $1"; failures=$((failures + 1)); }
check() { if eval "$2"; then ok "$1"; else fail "$1"; fi; }

run() { # name keep [extra yosys commands before the pass]
    local name=$1 keep=$2 extra=${3:-}
    "$yosys" -q -l "$out/$name.log" -p "read_verilog -formal $design; read_verilog -formal -sv $harness; prep -top fast_refute_unit; $extra plugin -i $plugin; consflow_context -keep $keep -report $out/$name.json; write_rtlil $rtlil_options $out/$name.il" >/dev/null 2>&1
}
cells() { awk "/^module \\\\$2\$/,/^end\$/" "$out/$1.il" | grep -E '^  cell' | awk '{print $2}' | tr '\n' ' '; }

echo "== A. keep dut/u_pe: the leaf is kept, its sibling is freed, the property keeps its own logic"
run a dut/u_pe; check "pass succeeds" "[ \$? -eq 0 ] && [ -f $out/a.json ]"
check "report names the kept module" "[ \"\$(jq -r .kept_module $out/a.json)\" = sby_acc_pe ]"
check "exactly u_sink is cut in sby_acc_array" "[ \"\$(jq -r '[.modules[]|select(.module==\"sby_acc_array\")|.cut_cells[].cell]|join(\",\")' $out/a.json)\" = u_sink ]"
check "nothing is cut in the top: the monitor is the property's own logic" "[ \"\$(jq -r '[.modules[]|select(.module==\"fast_refute_unit\")|.cut_cells|length]|add' $out/a.json)\" = 0 ]"
check "the assume on rst is kept" "[ \"\$(jq -r '[.modules[]|.kept_assumes|length]|add' $out/a.json)\" = 1 ]"
check "no assume is dropped" "[ \"\$(jq -r '[.modules[]|.dropped_assumes|length]|add' $out/a.json)\" = 0 ]"
check "the property cone crosses no cut instance" "[ \"\$(jq -r '.property_cone_cut_instances|length' $out/a.json)\" = 0 ]"
check "sby_acc_sink leaves the design" "[ \"\$(jq -r '.removed_modules|join(\",\")' $out/a.json)\" = sby_acc_sink ] && ! grep -q '^module \\\\sby_acc_sink' $out/a.il"
check "seen is driven by \$anyseq in sby_acc_array" "awk '/^module \\\\sby_acc_array\$/,/^end\$/' $out/a.il | grep -q 'cell \$anyseq'"
check "u_pe survives with its module intact" "awk '/^module \\\\sby_acc_pe\$/,/^end\$/' $out/a.il | grep -q 'cell \$dff'"
check "the top keeps its registers, muxes and formal cells" "[ \"\$(cells a fast_refute_unit | tr ' ' '\n' | grep -c .)\" = 9 ]"

echo "== B. keep dut: nothing above it needs cutting"
run b dut; check "pass succeeds" "[ \$? -eq 0 ]"
check "no cell is cut anywhere" "[ \"\$(jq -r '[.modules[]|.cut_cells|length]|add' $out/b.json)\" = 0 ]"
check "no module is removed" "[ \"\$(jq -r '.removed_modules|length' $out/b.json)\" = 0 ]"

echo "== C. keep .: the design is unchanged"
run c .; check "pass succeeds" "[ \$? -eq 0 ]"
check "report says unchanged" "[ \"\$(jq -r .changed $out/c.json)\" = false ]"
check "every module is still there" "grep -q '^module \\\\sby_acc_sink' $out/c.il && grep -q '^module \\\\sby_acc_pe' $out/c.il"

echo "== D. keep dut/u_sink: the leaf the property is not about; u_pe is freed instead"
run d dut/u_sink; check "pass succeeds" "[ \$? -eq 0 ]"
check "u_pe is the cut cell" "[ \"\$(jq -r '[.modules[]|select(.module==\"sby_acc_array\")|.cut_cells[].cell]|join(\",\")' $out/d.json)\" = u_pe ]"
check "sby_acc_pe leaves the design" "! grep -q '^module \\\\sby_acc_pe' $out/d.il"

echo "== E. refusals"
run e1 dut/nope; check "unknown instance is refused" "[ \$? -ne 0 ] && grep -q 'no cell .nope' $out/e1.log"
run e2 dut/u_pe "chformal -assume2assert; "; check "a second assertion above the kept instance is refused" "[ \$? -ne 0 ] && grep -q 'exactly one assertion' $out/e2.log"
run e3 dut/u_pe/nope; check "a path through a leaf is refused" "[ \$? -ne 0 ]"


echo "== F. unpacked memory: a kept read port keeps the memory's write and init ports"
memory="$root/test/tools/memory_context_unit.sv"
"$yosys" -q -l "$out/f.log" -p "read_verilog -formal -sv $memory $design; prep -top array_desc; memory_unpack; plugin -i $plugin; consflow_context -keep keep_sink -report $out/f.json; write_rtlil $rtlil_options $out/f.il" >/dev/null 2>&1
check "pass succeeds" "[ \$? -eq 0 ] && [ -f $out/f.json ]"
check "no memory write port is cut" "[ \"\$(jq -r '[.modules[]|.cut_cells[]|select(.type|test(\"memwr|meminit\"))]|length' $out/f.json)\" = 0 ]"
check "the write ports are kept with the read port" "[ \"\$(jq -r '[.modules[]|.kept_cells[]|select(.type==\"\$memwr_v2\")]|length' $out/f.json)\" -ge 1 ]"
check "the cut design still writes the memory" "awk '/^module \\\\array_desc\$/,/^end\$/' $out/f.il | grep -q 'cell \$memwr_v2'"

echo "== G. assertions elsewhere in the hierarchy"
two="$root/test/tools/fast_refute_two_asserts.sv"
"$yosys" -q -l "$out/g1.log" -p "read_verilog -formal $design; read_verilog -formal -sv $two; prep -top two_assert_unit; plugin -i $plugin; consflow_context -keep dut -report $out/g1.json" >/dev/null 2>&1
check "a second assertion inside an instance off the path is refused" "[ \$? -ne 0 ] && grep -q 'exactly one assertion' $out/g1.log"
"$yosys" -q -l "$out/g2.log" -p "read_verilog -formal $design; read_verilog -formal -sv $two; prep -top two_assert_unit; cd two_assert_unit; chformal -assert -remove; cd ..; plugin -i $plugin; consflow_context -keep stream_watch -report $out/g2.json" >/dev/null 2>&1
check "the single assertion may sit inside the kept instance" "[ \$? -eq 0 ] && [ \"\$(jq -r .target.location $out/g2.json)\" = inside-kept ]"
check "then the top keeps only the path cell and the assume" "[ \"\$(jq -r '[.modules[]|select(.module==\"two_assert_unit\")|.cut_cells[].cell]|map(select(.==\"dut\"))|length' $out/g2.json)\" = 1 ]"
"$yosys" -q -l "$out/g3.log" -p "read_verilog -formal $design; read_verilog -formal -sv $two; prep -top two_assert_unit; cd two_assert_unit; chformal -assert -remove; cd ..; plugin -i $plugin; consflow_context -keep dut -report $out/g3.json" >/dev/null 2>&1
check "an assertion inside an instance the cut would remove is refused" "[ \$? -ne 0 ] && grep -q 'would remove' $out/g3.log"


echo "== H. one monitor module at two instance paths: assertions are counted per instance"
shared="$root/test/tools/fast_refute_shared_monitor.sv"
"$yosys" -q -l "$out/h1.log" -p "read_verilog -formal $design; read_verilog -formal -sv $two $shared; prep -top shared_monitor_top; plugin -i $plugin; consflow_context -keep good -report $out/h1.json" >/dev/null 2>&1
check "keeping one of two instances of the asserting module is refused" "[ \$? -ne 0 ] && grep -q 'found 2' $out/h1.log"
"$yosys" -q -l "$out/h2.log" -p "read_verilog -formal $design; read_verilog -formal -sv $two $shared; prep -top shared_monitor_top; cd stream_monitor; chformal -assert -remove; cd ..; plugin -i $plugin; consflow_context -keep good -report $out/h2.json" >/dev/null 2>&1
check "with no assertion left anywhere the pass refuses too" "[ \$? -ne 0 ] && grep -q 'found 0' $out/h2.log"
check "the report names the assertion by instance path" "[ \"\$(jq -r .target.instance $out/g2.json)\" = stream_watch ]"

echo
if [ $failures -eq 0 ]; then echo "module_context_check: all checks passed"; exit 0; fi
echo "module_context_check: $failures failure(s)"; exit 1
