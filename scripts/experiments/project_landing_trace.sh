#!/usr/bin/env bash
# Export checked local interface values as constraints for the original model.
set -euo pipefail
if (( $# < 4 || $# > 5 )); then
    echo "usage: project_landing_trace.sh CASE ORIGINAL_INSTANCE OUTPUT_SMTC all|property [PORTS_JSON]" >&2
    exit 2
fi
case_dir=$(realpath -- "$1")
instance=$2
output=$3
mode=$4
[[ "$instance" =~ ^[A-Za-z_][A-Za-z0-9_.]*$ ]] || {
    echo "this experiment exporter only supports simple instance names" >&2; exit 2;
}
top=$(jq -r '.target.top' "$case_dir/job.json")
ports=$(awk -v top="$top" '
    $1 == ";" && $2 == "yosys-smt2-module" { active=($3 == top) }
    active && $1 == ";" && ($2 == "yosys-smt2-input" || $2 == "yosys-smt2-output") {
        print $3 "\t" $4
    }' "$case_dir/prep/model/design_smt2_nomem.smt2" |
    jq -Rn '[inputs | split("\t") | {name:.[0],width:(.[1]|tonumber)}]')
if [[ "$mode" == property ]]; then
    (( $# == 5 )) || exit 2
    ports=$(jq --argjson names "$5" '[.[] | select(.name as $n | $names | index($n))]' <<< "$ports")
    jq -en --argjson ports "$ports" --argjson names "$5" \
        '($ports|map(.name)|sort) == ($names|sort)' >/dev/null
elif [[ "$mode" != all ]]; then
    exit 2
fi
jq -e --argjson ports "$ports" '
    .witness_checked == true and .verdict == "refuted" and (.trace|length)>0 and
    ($ports|length)>0 and all($ports[]; .name|test("^[A-Za-z_][A-Za-z0-9_]*$")) and
    all(.trace[]; . as $frame | all($ports[];
        . as $port | $frame[".:" + $port.name] as $value |
        ($value|type) == "string" and ($value|test("^[01]+$")) and
        ($value|length) == $port.width))
    ' "$case_dir/local.json" >/dev/null
jq -r --arg instance "$instance" --argjson ports "$ports" '
    .trace | to_entries[] |
    "state \(.key)",
    (.value as $frame | $ports[] |
        . as $port | $frame[".:" + $port.name] as $value |
        (if $port.width == 1 then
             (if $value == "1" then "true" else "false" end)
         else "#b" + $value end) as $literal |
        "assume (= [\($instance).\($port.name)] \($literal))")
    ' "$case_dir/local.json" > "$output"
jq -n --arg instance "$instance" --arg mode "$mode" --argjson ports "$ports" \
    '{instance:$instance,projection:$mode,ports:$ports}' > "$output.json"
