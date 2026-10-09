#!/usr/bin/env bash
set -euo pipefail
helper=$1
yosys=$2
out=$3
mkdir -p "$out"
fixture=$(cd "$(dirname "$0")" && pwd)/real_decode_modules.v
module=$($helper module 'rvv_backend_decode_unit$RvvCore.backend.u_decode_de1.DECODE_UNIT[0].u_decode_unit')
wire=$($helper wire valid_ari)
for invalid in 'a;select *' 'a[?]' 'a[0]*' 'a/b' 'a[0] b' 'a[-1]' 'a"'; do
    if "$helper" module "$invalid" > /dev/null 2>&1; then exit 1; fi
done
cat > "$out/exact.ys" <<YS
read_verilog $fixture
proc
write_json $out/before.json
select -clear
select -module $module
select $wire
select -assert-count 1 $wire
expose
select -clear
write_json $out/after.json
YS
"$yosys" -Q -T -s "$out/exact.ys" > "$out/exact.stdout"
jq -e --arg dut "$module" '
.modules[$dut].ports.valid_ari.direction == "output" and
(.modules["rvv_backend_decode_unit$RvvCore.backend.u_decode_de1.DECODE_UNIT[1].u_decode_unit"].ports | has("valid_ari") | not)
' "$out/after.json" > /dev/null
python3 - "$out" "$(dirname "$fixture")/../../../scripts" "$module" <<'PYTEST'
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[2])
from observation_binding import verify_readback
out=Path(sys.argv[1]); module=sys.argv[3]
before=json.loads((out/"before.json").read_text())
wire=before["modules"][module]["netnames"]["valid_ari"]
before["modules"][module]["ports"]["valid_ari"]={"direction":"output","bits":wire["bits"]}
verify_readback(before,json.loads((out/"after.json").read_text()))
PYTEST
cat > "$out/top.ys" <<YS
read_verilog $fixture
hierarchy -top $module
write_json $out/top.json
YS
"$yosys" -Q -T -s "$out/top.ys" > "$out/top.stdout"
jq -e --arg dut "$module" '.modules[$dut].attributes.top == "00000000000000000000000000000001" and (.modules|length)==1' "$out/top.json" > /dev/null
printf 'exact specialized module and adjacent instance isolation: PASS\n'
CONSFLOW_YOSYS_IDENTIFIER="$helper" python3 "$(dirname "$fixture")/check_paths.py" "$out/ordinary-paths" "$yosys"
batch=$($helper module ordinary q valid)
test "$batch" = $'ordinary\nw:q\nw:valid'
if "$helper" module ordinary 'q;select *' > /dev/null 2>&1; then exit 1; fi
