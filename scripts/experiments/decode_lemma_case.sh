#!/usr/bin/env bash
# Coral-specific experiment: assume an independently proved decode property.
# The original root assertion, RTL, environments and SMT model stay unchanged.
# Invoke via run_bounded_fm.sh so preparation and both obligations share a cap.
set -euo pipefail
if (( $# != 4 )); then
    echo "usage: decode_lemma_case.sh DECODE_PROOF ROOT_PROOF OUTPUT_DIRECTORY cached|fresh" >&2
    exit 2
fi
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
local_case=$(realpath -- "$1")
root_case=$(realpath -- "$2")
out=$(realpath -m -- "$3")
mode=$4
case "$out/" in "$root/experiment/"*) ;; *) exit 2 ;; esac
case "$mode" in cached|fresh) ;; *) exit 2 ;; esac
mkdir -p -- "$out"
[[ ! -e "$out/dependency.json" ]] || { echo "attempt already exists" >&2; exit 2; }

# The lemma must have been proved independently, without extra constraints.
jq -e '.verdict == "proved" and .mode == "prove" and .sby_status == "PASS"
    and .exit_code == 0 and (.extra_smtc_sha256 // "") == ""' \
    "$local_case/summary.json" > "$out/proof-check.log"
rg -q '^mode prove$' "$local_case/proof/config.sby"
if rg -q '^smtc ' "$local_case/proof/config.sby"; then
    echo "local proof used external constraints" >&2; exit 2
fi
rg -q 'successful proof by k-induction' "$local_case/proof/logfile.txt"
rg -q 'Status: passed' "$local_case/proof/engine_0/logfile_basecase.txt"
rg -q 'Status: passed' "$local_case/proof/engine_0/logfile_induction.txt"
sha256sum -c "$local_case/inputs.sha256" > "$out/local-input-check.log"
sha256sum -c "$local_case/model.sha256" > "$out/local-model-check.log"
sha256sum -c "$root_case/inputs.sha256" > "$out/root-input-check.log"
sha256sum -c "$root_case/model.sha256" > "$out/root-model-check.log"
jq -e '.wrapper.asserts == ["rvvcore_decode_lcmd_needs_inst"]
    and .wrapper.assume_count == 0 and .wrapper.assumes == []
    and .wrapper.reset_contract == null and .wrapper.derived_premises == []' \
    "$local_case/wrapper/cell.json" >> "$out/proof-check.log"
jq -e '.wrapper.asserts == ["rvvcore_decode_lcmd_needs_inst"]' \
    "$root_case/wrapper/cell.json" >> "$out/proof-check.log"
jq -e -n --slurpfile local_job "$local_case/job.json" --slurpfile root_job "$root_case/job.json" '
    $local_job[0].target.source_entry == "rvvcore_spec.rvvcore_decode_lcmd_needs_inst"
    and $root_job[0].target.source_entry == $local_job[0].target.source_entry
    and $local_job[0].target.instance == "rvvcore_spec.u_dut.backend.u_decode_de1"
    and $root_job[0].target.instance == "rvvcore_spec.u_dut"
    and ([$local_job[0].inputs[] | select(.role == "design") | .sha256]
      == [$root_job[0].inputs[] | select(.role == "design") | .sha256])' \
    >> "$out/proof-check.log"
jq -n --slurpfile local_cell "$local_case/wrapper/cell.json" \
    --slurpfile root_cell "$root_case/wrapper/cell.json" '
    def bindings: [.observations.mapping[] |
      {symbol,leaf_module,leaf_object,width,signed,offset,increasing,parameters,alias}]
      | sort_by(.symbol);
    {decode:($local_cell[0]|bindings),root:($root_cell[0]|bindings)}
    | . + {identical:(.decode == .root)}' > "$out/bindings.json"
jq -e '.identical and (.decode|length) == 2
    and (all(.decode[]; .width == 1 and .parameters == {}))
    and (any(.decode[]; .leaf_object == "lcmd_valid" and .alias == "veval_observe_1"))
    and (any(.decode[]; .leaf_object == "inst_valid" and .alias == "veval_observe_0"))' \
    "$out/bindings.json" >> "$out/proof-check.log"
for case_dir in "$local_case" "$root_case"; do
    expected=$(jq -r '.wrapper.sha256' "$case_dir/wrapper/cell.json")
    printf '%s  %s\n' "$expected" "$case_dir/wrapper/top.v" |
        sha256sum -c - >> "$out/wrapper-check.log"
    [[ $(rg -c 'assert \(' "$case_dir/wrapper/top.v") == 1 ]]
    rg -Fqx "  always @* if (1'b1) assert (((!(veval_observe_1)) || (veval_observe_0)));" \
        "$case_dir/wrapper/top.v"
done

# "always" applies to both basecase and induction; "state" would omit induction.
printf '%s\n' '# Independently proved decode lemma; keep the root assertion.' \
    'always' 'assume (or (not [veval_observe_1]) [veval_observe_0])' > "$out/lemma.smtc"
sha256sum "$out/lemma.smtc" "$local_case/summary.json" "$local_case/model.sha256" \
    "$local_case/proof/engine_0/logfile_basecase.txt" \
    "$local_case/proof/engine_0/logfile_induction.txt" "$out/bindings.json" \
    > "$out/dependency.sha256"
jq -n --arg local_case "$local_case" --arg root_case "$root_case" \
    --arg mode "$mode" --slurpfile binding "$out/bindings.json" \
    '{schema:"decode-lemma-experiment/1", local_proof:$local_case,
      root_model:$root_case, mode:$mode, local_proof_has_assumptions:false,
      original_root_assertion_preserved:true, bindings:$binding[0],
      lemma:"always (!lcmd_valid || inst_valid)", lemma_source:"lemma.smtc",
      interpretation:"The root proof is conditional on the independently proved local lemma; this case has the same mapped local and top property."}' \
    > "$out/dependency.json"
status=0
if [[ "$mode" == cached ]]; then
    bash "$root/scripts/experiments/check_cached_landing_proof.sh" \
        "$root_case" "$out/check" "$out/lemma.smtc" || status=$?
else
    products=$(dirname -- "$(jq -r '.request.product' "$root_case/wrapper/cell.json")")
    bash "$root/scripts/experiments/module_landing_case.sh" \
        "$root_case/job.json" "$products" "$out/check" 2 prove "$out/lemma.smtc" || status=$?
    if [[ "$status" == 0 ]]; then
        # Reject an unexpected regenerated model before composing proof results.
        cmp "$root_case/wrapper/top.v" "$out/check/wrapper/top.v" \
            > "$out/wrapper-identity.log" || status=$?
        cmp "$root_case/proof/model/design_smt2_nomem.smt2" \
            "$out/check/proof/model/design_smt2_nomem.smt2" \
            > "$out/model-identity.log" || status=$?
    fi
fi
if [[ -e "$out/check/summary.json" ]]; then
    jq --slurpfile dependency "$out/dependency.json" --argjson case_exit "$status" \
        '. + {root_verdict:.verdict,
          verdict:(if .verdict == "conditional-proved" and $case_exit == 0
            then "proved" else "unknown" end), case_exit:$case_exit,
          proof_basis:"independent decode proof plus conditional root proof",
          dependency:$dependency[0]}' "$out/check/summary.json" > "$out/summary.json"
fi
exit "$status"
