#!/usr/bin/env bash
# Tiny sourced array shape only; no benchmark transport or chip solver.
set -euo pipefail
repo=$1
out=$2
yosys=$3
mkdir -p "$out"
corpus="$repo/test/corpora/array-observation"
rtlil_options=
if "$yosys" -Q -T -p 'help write_rtlil' | grep -q -- '-readable'; then rtlil_options=-readable; fi
"$repo/build/veval" transport "$corpus/array-spec.sv" "$corpus/array-design.sv" --top array_spec --config "$corpus/unit.toml" --out "$out/products" --log "$out/log" > "$out/transport.stdout"
"$repo/build/test_array_typed_print" "$corpus" "$out/products" > "$out/typed-roundtrip.stdout"
for module in array_desc array_asc array_desc_offset array_asc_offset; do
  lane="$out/$module"
  mkdir -p "$lane"
  python3 - "$repo" "$out/products/${module}_spec.sv" "$lane/request.json" <<'PYSHELL'
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1]+'/scripts')
from sby_engine import parse_product
p=parse_product(Path(sys.argv[2]))
Path(sys.argv[3]).write_text(json.dumps(dict(module=p['observations'][0]['module'],instance=p['instance'],observations=p['observations'],bodies=[b for b in p['blocks'] if b['label']!='p_dynamic'])))
PYSHELL
  cat > "$lane/read.ys" <<YS
read_verilog -sv $corpus/array-design.sv
hierarchy -check -top $module
proc
write_json $lane/before.json
write_rtlil $rtlil_options $lane/before.il
YS
  "$yosys" -Q -T -s "$lane/read.ys" > "$lane/read.stdout"
  "$repo/build/consflow_array_observation" --action plan --input "$lane/request.json" --before "$lane/before.json" --out-dir "$lane/plan"
  cat > "$lane/map.ys" <<YS
read_rtlil $lane/before.il
script $lane/plan/memory-map.ys
write_json $lane/mapped.json
write_rtlil $rtlil_options $lane/mapped.il
YS
  "$yosys" -Q -T -s "$lane/map.ys" > "$lane/map.stdout"
  "$repo/build/consflow_array_observation" --action bind --input "$lane/request.json" --before "$lane/mapped.json" --rtlil "$lane/mapped.il" --out-dir "$lane/bind"
  cat > "$lane/readback.ys" <<YS
read_rtlil $lane/bind/routed.il
write_json $lane/readback.json
YS
  "$yosys" -Q -T -s "$lane/readback.ys" > "$lane/readback.stdout"
  python3 - "$repo" "$lane" <<'PYCHECK'
import json,sys
from pathlib import Path
sys.path.insert(0,sys.argv[1]+'/scripts')
from observation_binding import verify_readback
lane=Path(sys.argv[2])
verify_readback(json.loads((lane/'bind/expected.json').read_text()),json.loads((lane/'readback.json').read_text()))
PYCHECK
 done
printf 'array plan/bind/typed roundtrip: PASS\n'
# Exercise original and mapped sequential read/write behavior with different
# element values. The negative control must fail rather than swap element order.
for module in array_desc array_asc array_desc_offset array_asc_offset; do
  lane="$out/$module"
  case "$module" in *_offset) low=8; high=11;; *) low=0; high=7;; esac
  for phase in before mapped; do
    for choice in low high; do
      if [[ $choice == low ]]; then index=$low; value=11; else index=$high; value=22; fi
      if [[ $phase == mapped ]]; then
        target=$(jq -r --argjson index "$index" '.replacements[]|select(.original.array.declared_index==$index)|.alias' "$lane/bind/binding.json")
        input="$lane/bind/routed.il"
      else target=out; input="$lane/before.il"; fi
      cat > "$lane/sentinel-$phase-$choice.ys" <<YS
read_rtlil $input
memory_map
prep -top $module
sat -seq 4 -set rst 0 -set we 0 -set-at 1 rst 1 -set-at 2 we 1 -set-at 2 write_operand $low -set-at 2 data 128'h00000000000000110000000000000011 -set-at 3 we 1 -set-at 3 write_operand $high -set-at 3 data 128'h00000000000000220000000000000022 -set-at 4 read_operand $index -prove $target 128'h00000000000000${value}00000000000000${value} -prove-skip 3 -verify
YS
      "$yosys" -Q -T -s "$lane/sentinel-$phase-$choice.ys" > "$lane/sentinel-$phase-$choice.stdout"
    done
  done
  sed 's/00000000000000110000000000000011 -prove-skip/00000000000000220000000000000022 -prove-skip/' "$lane/sentinel-mapped-low.ys" > "$lane/sentinel-negative.ys"
  if "$yosys" -Q -T -s "$lane/sentinel-negative.ys" > "$lane/sentinel-negative.stdout" 2>&1; then
    printf 'wrong-element sentinel unexpectedly passed\n' >&2; exit 1
  fi
  grep -q 'proof did fail' "$lane/sentinel-negative.stdout"
done
printf 'memory-map original/mapped sentinel reads and wrong-element controls: PASS\n'

# Corrupt metadata and a dynamic selected property must both be refused natively.
lane="$out/array_desc"
jq '.observations[0].array.internal_index=2' "$lane/request.json" > "$lane/bad-layout.json"
if "$repo/build/consflow_array_observation" --action plan --input "$lane/bad-layout.json" --before "$lane/before.json" --out-dir "$lane/bad-layout" > "$lane/bad-layout.stdout" 2>&1; then exit 1; fi
jq '.bodies=[{label:"dynamic",body:"u_dut.hbm_addr[index][127:64] == 0"}]' "$lane/request.json" > "$lane/dynamic.json"
if "$repo/build/consflow_array_observation" --action plan --input "$lane/dynamic.json" --before "$lane/before.json" --out-dir "$lane/dynamic" > "$lane/dynamic.stdout" 2>&1; then exit 1; fi
printf 'array metadata mismatch and dynamic index refusal: PASS\n'
