#!/usr/bin/env bash
# Organize system, subsystem and leaf inputs using the existing native runner.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
action=${1:-help}; shift || true
case_id= run= dry=false arm=local workers=4 pool=192 admission=22 reserve=30 suite=property
assertions=()
while (($#)); do
  case $1 in
    --case) case_id=${2:?case id}; shift 2;;
    --suite) suite=${2:?property, assumption or systematic}; shift 2;;
    --run) run=${2:?run directory}; shift 2;;
    --arm) arm=${2:?arm}; shift 2;;
    --assertion) assertions+=("${2:?label}"); shift 2;;
    --workers) workers=${2:?workers}; shift 2;;
    --pool-memory-gb) pool=${2:?GiB}; shift 2;;
    --admission-gb) admission=${2:?GiB}; shift 2;;
    --reserve-gb) reserve=${2:?GiB}; shift 2;;
    --dry-run) dry=true; shift;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done
manifests=(
  "$root/benchmark/coral-npu/spec/propagation/cases.tsv"
  "$root/benchmark/PLENA_full/spec/propagation/cases.tsv"
)
case $suite in
  property) ;;
  assumption) manifests=("$root/benchmark/coral-npu/spec/assumption-propagation/cases.tsv");;
  systematic) manifests=("$root/benchmark/coral-npu/spec/systematic/cases.tsv" "$root/benchmark/PLENA_full/spec/systematic/cases.tsv");;
  *) echo 'Use --suite property, assumption or systematic' >&2; exit 2;;
esac
usage() {
  cat <<'HELP'
propagation_suite.sh list
propagation_suite.sh check
propagation_suite.sh prepare --case ID --run experiment/NAME [--assertion LABEL ...] [--dry-run]
propagation_suite.sh image|matrix|measure|pause|resume|report|tables --case ID --run experiment/NAME [--dry-run]
propagation_suite.sh qualify --case ID --run experiment/NAME --arm local|all-depth|direct [--dry-run]
propagation_suite.sh replay --case ID --run experiment/NAME [--dry-run]
propagation_suite.sh assumptions --case ID --run experiment/NAME [--dry-run]

Add --suite assumption for Coral's shared-interface environment study.
Add --suite systematic for the complete instruction/interface catalogs.
Both A and P use the selected DUT's own ports/shared wires, never a child path.
The default property suite and its source/localization counts stay separate.

One case per run directory; a changed source or assertion selection needs a new run.
prepare generates products and Jobs, but starts no verification matrix.
check runs the source/elaboration checks only (Python development dependencies).
No command starts another case or removes an existing pause except explicit resume.

System/subsystem: Deepest, matched nonempty-assumption ablation, All depth and Top.
Leaf component: Top-only checks over all generated sources; no propagation claim.
Each measured Job: 3600 s, 120,000,000,000 bytes, 16 physical cores, no swap;
Boolector prove ladder 5/10/20 shares the Job deadline. Machine options for
measure/resume: --workers N --pool-memory-gb N --admission-gb N --reserve-gb N
(defaults 4/192/22/30; memory-pool values are GiB, separate from the Job limit).
HELP
}
invoke() {
  if [[ $dry == true ]]; then printf '%q ' "$@"; printf '\n'; else "$@"; fi
}
case $action in
  help|--help|-h) usage; exit 0;;
  list)
    printf 'case_id\tscope\tasserts\tassumes\ttop\n'
    for manifest in "${manifests[@]}"; do
      [[ -f $manifest ]] || { echo "Missing source manifest: $manifest" >&2; exit 2; }
      awk -F '\t' 'NR > 1 && NF {print $1 "\t" $7 "\t" $8 "\t" $9 "\t" $2}' "$manifest"
    done
    exit 0;;
  check)
    if [[ $suite == systematic ]]; then
      invoke python3 "$root/test/tools/systematic_spec_check.py"
      invoke python3 "$root/test/tools/systematic_mac_reference_check.py"
      invoke python3 "$root/test/tools/source_scope_check.py" --manifest "${manifests[0]}" --manifest "${manifests[1]}" \
        --out "$root/experiment/systematic-1103/audit/source-scope.csv"
      exit 0
    fi
    tests=(coral_system_spec_check coral_component_spec_check plena_system_spec_check plena_component_spec_check source_scope_check)
    [[ $suite != assumption ]] || tests=(coral_assumption_spec_check)
    for test in "${tests[@]}"; do
      invoke python3 "$root/test/tools/$test.py"
    done
    exit 0;;
  prepare|image|matrix|measure|pause|resume|report|tables|qualify|replay|assumptions) ;;
  *) echo "Unknown action: $action" >&2; exit 2;;
esac
[[ -n $case_id && -n $run ]] || { echo '--case and --run are required' >&2; exit 2; }
[[ $case_id =~ ^(coral|plena)-[a-z0-9-]+$ ]] || { echo 'Invalid case id' >&2; exit 2; }
selected=()
for manifest in "${manifests[@]}"; do
  [[ -f $manifest ]] || { echo "Missing source manifest: $manifest" >&2; exit 2; }
  while IFS= read -r line; do selected+=("$line"); done < <(awk -F '\t' -v id="$case_id" '$1 == id' "$manifest")
done
[[ ${#selected[@]} == 1 ]] || { echo "Expected one manifest entry for $case_id, found ${#selected[@]}" >&2; exit 2; }
IFS=$'\t' read -r id top spec design prelude includes scope nassert nassume extra <<< "${selected[0]}"
[[ -z ${extra:-} && $nassert =~ ^[0-9]+$ && $nassume =~ ^[0-9]+$ ]] || { echo 'Malformed source manifest' >&2; exit 2; }
[[ $scope == system || $scope == subsystem || $scope == component ]] || { echo "Unknown scope: $scope" >&2; exit 2; }
for path in "$spec" "$design"; do
  [[ $path != /* && $path != *..* && -f $root/$path ]] || { echo "Missing or invalid input: $path" >&2; exit 2; }
done
[[ $run == /* ]] || run="$root/$run"
run=$(realpath -m -- "$run")
[[ $run == "$root/experiment/"* ]] || { echo 'Use a run below veval/experiment/.' >&2; exit 2; }
saved="$run/source-case.tsv"
if [[ -f $saved ]]; then
  [[ $(cat "$saved") == "${selected[0]}" ]] || { echo 'The run belongs to a different source case; use a fresh directory.' >&2; exit 2; }
elif [[ $action != prepare && $dry == false ]]; then
  echo 'Prepare this case in the run directory first.' >&2; exit 2
elif [[ $action == prepare && -e $run ]]; then
  echo 'Use a fresh run directory; this directory has no source-case record.' >&2; exit 2
fi
if [[ $action != prepare && ${#assertions[@]} != 0 ]]; then
  echo '--assertion is valid only during prepare.' >&2; exit 2
fi
if [[ $scope == component && ( $action == replay || ( $action == qualify && $arm != direct ) ) ]]; then
  echo 'A leaf component has only a direct arm; use qualify --arm direct.' >&2; exit 2
fi
evaluate=(bash "$root/scripts/experiments/evaluate.sh")
matrix=(bash "$root/scripts/experiments/hwmcc_matrix.sh")
case $action in
  prepare)
    args=(prepare --run "$run")
    if [[ ! -f $run/protocol.sh ]]; then
      args+=(--spec "$root/$spec" --top "$top" --design "$root/$design"
        --timeout 3600 --memory cgroup --solver boolector --ladder '5 10 20')
      [[ $prelude == - ]] || args+=(--prelude "$root/$prelude")
      if [[ $includes != - ]]; then
        IFS=';' read -ra dirs <<< "$includes"
        for dir in "${dirs[@]}"; do args+=(--include "$root/$dir"); done
      fi
      for label in "${assertions[@]}"; do args+=(--assertion "$label"); done
    elif [[ ${#assertions[@]} != 0 ]]; then
      echo 'A resumed preparation keeps its saved assertion selection; omit --assertion.' >&2; exit 2
    fi
    if [[ $dry == false && ! -f $saved ]]; then
      mkdir -p -- "$run"
      printf '%s\n' "${selected[0]}" > "$saved"
    fi
    invoke "${evaluate[@]}" "${args[@]}"
    ;;
  matrix)
    if [[ $scope == component ]]; then
      invoke "${matrix[@]}" prepare "$run/matrix" --jobs "$run/full/jobs" \
        --lowering "$run/full/log/consflow.sqlite" --image "$run/image" --mount "$run" \
        --cohort all --arms direct
    else
      invoke "${evaluate[@]}" matrix --run "$run"
    fi
    ;;
  measure|resume)
    invoke "${evaluate[@]}" "$action" --run "$run" --workers "$workers" \
      --pool-memory-gb "$pool" --admission-gb "$admission" --reserve-gb "$reserve"
    ;;
  qualify) invoke "${evaluate[@]}" qualify --run "$run" --arm "$arm";;
  assumptions) invoke bash "$root/scripts/experiments/assumption_report.sh" "$run";;
  *) invoke "${evaluate[@]}" "$action" --run "$run";;
esac
