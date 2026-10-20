#!/usr/bin/env bash
# Prepare and check one archived ConsFlow landing without changing its property.
# Invoke through run_bounded_fm.sh so preparation and solving share one budget.
set -euo pipefail
if (( $# < 4 || $# > 6 )); then
    echo "usage: module_landing_case.sh JOB_JSON PRODUCT_DIRECTORY CASE_DIRECTORY DEPTH [bmc|prove] [EXTRA_SMTC]" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
job=$(realpath -- "$1")
products=$(realpath -- "$2")
out=$(realpath -m -- "$3")
depth=$4
mode=${5:-bmc}
case "$mode" in
    bmc|prove) ;;
    *) echo "mode must be bmc or prove" >&2; exit 2 ;;
esac
extra_smtc=
if (( $# == 6 )); then
    [[ "$mode" == prove ]] || { echo "EXTRA_SMTC requires prove mode" >&2; exit 2; }
    extra_smtc=$(realpath -- "$6")
fi
case "$out/" in
    "$root/experiment/"*) ;;
    *) echo "case directory must be under experiment/" >&2; exit 2 ;;
esac
[[ "$depth" =~ ^[1-9][0-9]*$ ]] || exit 2
mkdir -p -- "$out"
[[ ! -e "$out/request.json" ]] || { echo "case already exists" >&2; exit 2; }
extra_hash=
if [[ -n "$extra_smtc" ]]; then
    cp -- "$extra_smtc" "$out/extra.smtc"
    extra_hash=$(sha256sum "$out/extra.smtc" | cut -d ' ' -f 1)
fi
cp -- "$job" "$out/job.json"
product_name=$(jq -r '.inputs[] | select(.role == "product") | .path | split("/")[-1]' "$job")
product="$products/$product_name"
design="$root/benchmark/coral-npu/netlist/design.v"
expected_product=$(jq -r '.inputs[] | select(.role == "product") | .sha256' "$job")
expected_design=$(jq -r '.inputs[] | select(.role == "design") | .sha256' "$job")
printf '%s  %s\n%s  %s\n' "$expected_product" "$product" "$expected_design" "$design" \
    > "$out/inputs.sha256"
sha256sum -c "$out/inputs.sha256" > "$out/input-check.log"
jq --arg product "$product" --arg design "$design" --arg out "$out/wrapper" \
    '{product:$product, instance:.target.instance, property:.target.source_entry,
      label:.target.label, module:.target.module, work_dir:$out,
      design_files:[$design], include_paths:[], defines:[], systemverilog:true,
      stages:[], prepare_only:true}' "$job" > "$out/request.json"
export CONSFLOW_SVA_MONITOR="$root/experiment/builds/20261011/build/consflow_sva_monitor"
export CONSFLOW_YOSYS_IDENTIFIER="$root/experiment/builds/20261011/build/consflow_yosys_identifier"
export CONSFLOW_OBSERVATION="$root/experiment/lean-20261014/build/consflow_observation.so"
phase() {
    local name=$1
    shift
    printf '%s %s\n' "$(date -Is)" "$name" >> "$out/phases.log"
    /usr/bin/time -v -o "$out/$name.time" "$@" > "$out/$name.log" 2>&1
}
# This is the existing adapter, used unchanged; new orchestration is shell/jq.
phase wrapper python3 "$root/scripts/sby_engine.py" cell --request "$out/request.json"
label=$(jq -r '.target.label' "$job")
jq -e --arg property_label "$label" '.wrapper.asserts == [$property_label]' "$out/wrapper/cell.json" \
    > "$out/wrapper-check.log"
read_design=$(jq -r --arg design "$design" '.observations.design // $design' "$out/wrapper/cell.json")
top=$(jq -r '.target.top' "$job")
options=$'mode prep\nmake_model smt2_nomem'
engine=
extra_file=
if [[ "$mode" == prove ]]; then
    options=$(printf 'mode prove\ndepth %s' "$depth")
    engine='smtbmc --nomem z3 -- --noincr --smt2-option :timeout=120000'
    if [[ -n "$extra_smtc" ]]; then
        options+=$'\nsmtc extra.smtc'
        extra_file="extra.smtc $out/extra.smtc"
    fi
fi
cat > "$out/landing.sby" <<EOF
[options]
$options
timeout 1180

[engines]
$engine

[script]
read_verilog -sv -formal -noautowire design.v
read_verilog -sv -formal -noautowire top.v
prep -top $top

[files]
design.v $read_design
top.v $out/wrapper/top.v
$extra_file
EOF
if [[ "$mode" == prove ]]; then
    proof_exit=0
    phase proof "$root/scripts/sby_dev.sh" -d "$out/proof" "$out/landing.sby" || proof_exit=$?
    model="$out/proof/model/design_smt2_nomem.smt2"
    if [[ -f "$model" ]]; then sha256sum "$model" > "$out/model.sha256"; fi
    sby_status=$(awk 'NR == 1 {print $1}' "$out/proof/status" 2>/dev/null || true)
    verdict=unknown
    # Require both proof obligations, not a BMC PASS or an induction trace alone.
    if [[ "$proof_exit" == 0 && "$sby_status" == PASS ]] &&
        rg -q 'successful proof by k-induction' "$out/proof/logfile.txt" &&
        rg -q 'Status: passed' "$out/proof/engine_0/logfile_basecase.txt" &&
        rg -q 'Status: passed' "$out/proof/engine_0/logfile_induction.txt"; then
        verdict=proved
        if [[ -n "$extra_smtc" ]]; then verdict=conditional-proved; fi
    fi
    jq -n --arg verdict "$verdict" --arg status "$sby_status" \
        --arg extra_hash "$extra_hash" \
        --argjson exit_code "$proof_exit" --argjson depth "$depth" \
        '{verdict:$verdict, sby_status:$status, exit_code:$exit_code,
          mode:"prove", depth_budget:$depth, solver:"z3", incremental:false,
          query_timeout_ms:120000, extra_smtc_sha256:$extra_hash}' > "$out/summary.json"
    printf '%s finished\n' "$(date -Is)" >> "$out/phases.log"
    exit "$proof_exit"
fi
phase prep "$root/scripts/sby_dev.sh" -d "$out/prep" "$out/landing.sby"
model="$out/prep/model/design_smt2_nomem.smt2"
sha256sum "$model" > "$out/model.sha256"
phase local "$root/experiment/fast-refute-m1/release-build/veval-fast-refute" \
    "$model" --seed . --strategy direct --depth "$depth" --solver z3 \
    --activation scoped --full-query qfufbv --query-timeout 120000 \
    --output "$out/local.json"
jq '{verdict,reason,elapsed_ms,depth,last_frame,bounded_clean_frames,
     total_groups,total_definitions,loaded_definitions,witness_checked,
     assumption_consistency,cleanup_confirmed,
     trace_frames:(.trace|length),queries}' "$out/local.json" > "$out/summary.json"
printf '%s finished\n' "$(date -Is)" >> "$out/phases.log"
