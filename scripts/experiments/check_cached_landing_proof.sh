#!/usr/bin/env bash
# Recheck both induction obligations on an unchanged, previously exported model.
# Run through run_bounded_fm.sh; both children share that aggregate resource cap.
set -euo pipefail
if (( $# < 2 || $# > 3 )); then
    echo "usage: check_cached_landing_proof.sh PROOF_CASE OUTPUT_DIRECTORY [EXTRA_SMTC]" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
source_case=$(realpath -- "$1")
out=$(realpath -m -- "$2")
extra_smtc=
if (( $# == 3 )); then extra_smtc=$(realpath -- "$3"); fi
case "$out/" in
    "$root/experiment/"*) ;;
    *) echo "output must be under experiment/" >&2; exit 2 ;;
esac
mkdir -p -- "$out"
[[ ! -e "$out/request.json" ]] || { echo "attempt already exists" >&2; exit 2; }
jq -e '.mode == "prove" and .solver == "z3" and .incremental == false
    and .query_timeout_ms == 120000' "$source_case/summary.json" >/dev/null
depth=$(jq -r '.depth_budget' "$source_case/summary.json")
[[ "$depth" =~ ^[1-9][0-9]*$ ]] || exit 2
model="$source_case/proof/model/design_smt2_nomem.smt2"
sha256sum -c "$source_case/model.sha256" > "$out/model-check.log"
sha256sum -c "$source_case/inputs.sha256" > "$out/input-check.log"
sha256sum "$model" > "$out/model.sha256"
cmp "$source_case/model.sha256" "$out/model.sha256"
extra_hash=
if [[ -n "$extra_smtc" ]]; then
    cp -- "$extra_smtc" "$out/extra.smtc"
    extra_hash=$(sha256sum "$out/extra.smtc" | cut -d ' ' -f 1)
fi
jq -n --arg source "$source_case" --arg model "$model" --argjson depth "$depth" \
    --arg extra "$extra_smtc" --arg extra_hash "$extra_hash" \
    '{source_case:$source, model:$model, depth:$depth,
      mode:"cached-smt-basecase-and-induction", obligations_concurrent:true,
      solver:"z3", incremental:false, query_timeout_ms:120000,
      extra_smtc:$extra, extra_smtc_sha256:$extra_hash}' > "$out/request.json"
common=(-s z3 --noincr --smt2-option :timeout=120000 --presat --noprogress
    -t "$depth" --append 0)
if [[ -n "$extra_smtc" ]]; then common+=(--smtc "$out/extra.smtc"); fi
run_obligation() {
    local name=$1
    shift
    /usr/bin/time -v -o "$out/$name.time" yosys-smtbmc "${common[@]}" "$@" \
        --dump-vcd "$out/$name.vcd" --dump-yw "$out/$name.yw" \
        --dump-vlogtb "$out/${name}_tb.v" --dump-smtc "$out/$name.smtc" \
        "$model" > "$out/$name.log" 2>&1
}
run_obligation basecase &
base_pid=$!
run_obligation induction -i &
induction_pid=$!
base_exit=0
induction_exit=0
wait "$base_pid" || base_exit=$?
wait "$induction_pid" || induction_exit=$?
verdict=unknown
status=1
if [[ "$base_exit" == 0 && "$induction_exit" == 0 ]] &&
    rg -q 'Status: PASSED' "$out/basecase.log" &&
    rg -q 'Status: PASSED' "$out/induction.log" &&
    rg -q 'Temporal induction successful' "$out/induction.log"; then
    verdict=proved
    if [[ -n "$extra_smtc" ]]; then verdict=conditional-proved; fi
    status=0
fi
jq -n --arg verdict "$verdict" --arg extra_hash "$extra_hash" --argjson base "$base_exit" \
    --argjson induction "$induction_exit" --argjson depth "$depth" \
    '{verdict:$verdict, basecase_exit:$base, induction_exit:$induction,
      depth_budget:$depth, extra_smtc_sha256:$extra_hash}' > "$out/summary.json"
exit "$status"
