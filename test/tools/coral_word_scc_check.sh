#!/usr/bin/env bash
# Small real-cone tests: no benchmark transport or full-chip model.
set -euo pipefail
test_repo=$(cd "$(dirname "$0")/../.." && pwd)
test_yosys=$1
test_sby=$2
test_out=$3
mkdir -p "$test_out"
test_out=$(cd "$test_out" && pwd)
cd "$test_repo"
if [[ $(uname -s) == Linux ]]; then ulimit -v 4194304; fi
fragment="$test_repo/test/corpora/coral-word-scc/fragment.v"
oracle="$test_repo/test/corpora/coral-word-scc/check.sv"

cat > "$test_out/original.ys" <<YS
read_verilog -sv -formal $fragment $oracle
prep -top coral_carry_check -flatten
chformal -lower
scc -expect 4
write_json $test_out/before.json
sat -verify -prove-asserts
YS
"$test_yosys" -Q -T -s "$test_out/original.ys" > "$test_out/original.log" 2>&1

cat > "$test_out/split.ys" <<YS
read_json $test_out/before.json
scc -expect 4 -select
select % t:\$pmux %i
select -assert-count 4 %
splitcells
select -clear
scc -expect 0
write_json $test_out/after.json
sat -verify -prove-asserts
write_smt2 $test_out/after.smt2
YS
"$test_yosys" -Q -T -s "$test_out/split.ys" > "$test_out/split.log" 2>&1
# JSON bit identifiers can be renumbered after slicing. Reuse the existing
# complete readback checker to verify the untouched subgraph modulo its exact
# named-wire bit bijection; exclude only the replaced parallel mux cells.
jq -se '
  ([.[0].modules.coral_carry_check.cells[]|select(.type=="$pmux")]|length)==4 and
  ([.[1].modules.coral_carry_check.cells[]|select(.type=="$pmux")]|length)==12
' "$test_out/before.json" "$test_out/after.json" > "$test_out/readback.txt"
for side in before after; do
    jq '.modules[].cells |= with_entries(select(.value.type!="$pmux"))' \
        "$test_out/$side.json" > "$test_out/$side-preserved.json"
done
python3 - "$test_repo" "$test_out" <<'PY'
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(sys.argv[1]) / 'scripts'))
from observation_binding import verify_readback
out = Path(sys.argv[2])
verify_readback(json.loads((out/'before-preserved.json').read_text()),
                json.loads((out/'after-preserved.json').read_text()))
PY

cat > "$test_out/bad.ys" <<YS
read_verilog -sv -formal -D BAD_ORACLE $fragment $oracle
prep -top coral_carry_check -flatten
chformal -lower
scc -select
select % t:\$pmux %i
splitcells
select -clear
scc -expect 0
sat -falsify -prove-asserts -show-ports
YS
"$test_yosys" -Q -T -s "$test_out/bad.ys" > "$test_out/bad.log" 2>&1

# Exercise the actual SBY writer, including its SCC dispatch and normal prep.
export PATH="$(dirname "$test_yosys"):$PATH"
for test_case in good bad; do
    case_dir="$test_out/$test_case"
    mkdir -p "$case_dir"
    cp "$oracle" "$case_dir/top.v"
    if test "$test_case" = bad; then
        { printf '%s\n' '`define BAD_ORACLE'; cat "$oracle"; } > "$case_dir/top.v"
    fi
    python3 - "$test_repo" "$case_dir" "$fragment" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, str(Path(sys.argv[1]) / 'scripts'))
from sby_engine import write_sby
write_sby(Path(sys.argv[2]), 'coral_carry_check',
          'read_verilog -sv -formal ' + sys.argv[3], ('prove_d5', 'prove', 5), 20)
PY
    expected=PASS
    if test "$test_case" = bad; then expected=FAIL; fi
    rc=0
    python3 - "$test_sby" "$case_dir" > "$case_dir/sby.log" 2>&1 <<'PYRUN' || rc=$?
from pathlib import Path
import subprocess
import sys
sby, case = sys.argv[1], Path(sys.argv[2])
raise SystemExit(subprocess.run([sby, "-f", "-d", str(case / "work"), str(case / "prove_d5.sby")],
                                timeout=30).returncode)
PYRUN
    if test "$expected" = PASS; then test "$rc" -eq 0; else test "$rc" -eq 2; fi
    test "$(cut -d ' ' -f1 "$case_dir/work/status")" = "$expected"
    jq -e '.status=="no-cycles" and .internal_design_relation_count==0' \
        "$case_dir/work/src/veval_relation-audit.json" > /dev/null
    test -s "$case_dir/work/src/veval_word_scc-pmux.txt"
    test ! -e "$case_dir/work/src/veval_relation-before.json"
done
printf 'Coral real carry cone: original/split arithmetic PASS, unchanged-cell readback PASS, negative SAT/SBY FAIL as expected, real SBY PASS\n'
