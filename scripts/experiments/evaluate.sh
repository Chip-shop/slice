#!/usr/bin/env bash
# Native experiment entry. Bash arranges phases; C++ owns Jobs, verdicts and SQL.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
build=${CONSFLOW_BUILD_DIR:-$root/build}
export CONSFLOW_BUILD_DIR=$build
export OSS_CAD_BIN=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
export PATH="$OSS_CAD_BIN:$PATH"
action=${1:-help}; shift || true
run= arm=local spec= top= timeout= memory= solver=boolector depth=5
designs=() includes=() preludes=() pool=()
while (($#)); do
  case $1 in
    --run) run=$2; shift 2;;
    --arm) arm=$2; shift 2;;
    --spec) spec=$2; shift 2;;
    --top) top=$2; shift 2;;
    --design) designs+=("$2"); shift 2;;
    --prelude) preludes+=("$2"); shift 2;;
    --include) includes+=("$2"); shift 2;;
    --timeout) timeout=$2; shift 2;;
    --memory) memory=$2; shift 2;;
    --solver) solver=$2; shift 2;;
    --depth) depth=$2; shift 2;;
    --workers|--pool-memory-gb|--admission-gb|--reserve-gb) pool+=("$1" "$2"); shift 2;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done
if [[ $action == help ]]; then
  cat <<'HELP'
evaluate.sh prepare --run experiment/NAME --spec FILE --top MODULE --design FILE [--design FILE ...]
                    [--include DIR ...] --timeout SECONDS --memory GiB [--solver NAME --depth N]
evaluate.sh run --run experiment/NAME --arm local|ablation|all-depth|direct
evaluate.sh qualify --run experiment/NAME --arm local|all-depth|direct
evaluate.sh replay --run experiment/NAME
evaluate.sh report|pause|resume --run experiment/NAME
There is no automatic retry or overall campaign timeout. Direct runs only when requested.
HELP
  exit 0
fi
[[ -n $run ]] || { echo '--run is required' >&2; exit 2; }
run=$(realpath -m -- "$run")
case $run in "$root"/experiment/*) ;; *) echo 'Run must be below veval/experiment/' >&2; exit 2;; esac
mkdir -p -- "$run"
case $action in
  prepare)
    command -v ltl2tgba >/dev/null || { echo 'prepare requires Spot ltl2tgba on PATH' >&2; exit 2; }
    exec 9>"$run/prepare.lock"; flock -n 9
    if [[ -f $run/protocol.sh ]]; then
      [[ -z $spec && -z $top && -z $timeout && -z $memory && ${#designs[@]} == 0 && ${#preludes[@]} == 0 && ${#includes[@]} == 0 ]] || { echo "Resume preparation with only --run; use a new directory for changed inputs." >&2; exit 2; }
      source "$run/protocol.sh"
    else
    [[ -n $spec && -n $top && -n $timeout && -n $memory && ${#designs[@]} -gt 0 ]] || { echo 'prepare requires spec, top, design, timeout and memory' >&2; exit 2; }
    mkdir -p "$run/inputs"
    # A single reflink-capable snapshot preserves relative include layout.
    snapshot() {
      local source dest
      source=$(realpath -- "$1"); dest="$run/inputs$source"
      mkdir -p -- "$(dirname -- "$dest")"
      [[ -e $dest ]] || cp -aL --reflink=auto -- "$source" "$dest"
      printf '%s\n' "$dest"
    }
    spec=$(snapshot "$spec")
    for i in "${!preludes[@]}"; do preludes[i]=$(snapshot "${preludes[i]}"); done
    for i in "${!designs[@]}"; do designs[i]=$(snapshot "${designs[i]}"); done
    for i in "${!includes[@]}"; do includes[i]=$(snapshot "${includes[i]}"); done
    chmod -R a-w "$run/inputs"
    { declare -p spec top timeout memory solver depth designs includes preludes; } > "$run/protocol.sh.tmp"
    mv "$run/protocol.sh.tmp" "$run/protocol.sh"
    fi
    transport_inputs=(); declare -A transport_seen=()
    for p in "${preludes[@]}" "$spec" "${designs[@]}"; do
      if [[ ! ${transport_seen[$p]+present} ]]; then
        transport_seen[$p]=1; transport_inputs+=("$p")
      fi
    done
    inc=(); job_inc=(); job_design=()
    for p in "${includes[@]}"; do inc+=(-I "$p"); job_inc+=(--include "$p"); done
    for p in "${preludes[@]}" "${designs[@]}"; do job_design+=(--design "$p"); done
    ladder=$(printf '[["check","prove",%s,null]]' "$depth")
    for side in ports-only full isolation; do
      dir="$run/$side"; mkdir -p "$dir"
      symbolic=true; profile=full
      [[ $side != ports-only ]] || symbolic=false
      [[ $side != isolation ]] || profile=isolation
      printf 'symeval = %s\nenvironment_profile = "%s"\n' "$symbolic" "$profile" > "$dir/generation.toml"
      if [[ ! -f $dir/generation.completed ]]; then
      "$build/veval" transport "${transport_inputs[@]}" --top "$top" "${inc[@]}" \
        --out "$dir/products" --log "$dir/log" --config "$dir/generation.toml" > "$dir/generation.log" 2>&1
      touch "$dir/generation.completed"
      fi
      if [[ ! -f $dir/jobs.completed ]]; then
      "$build/consflow_jobs" --out "$dir/products" --log "$dir/log" --jobs "$dir/jobs" \
        "${job_design[@]}" "${job_inc[@]}" --engine sby --solver "$solver" --method smtbmc \
        --ladder "$ladder" --timeout "$timeout" --memory "$memory" --whole-design-policy keep
      touch "$dir/jobs.completed"
      fi
    done
    for arm in local ablation all-depth direct; do
      select=deepest; extra=()
      [[ $arm != all-depth ]] || select=all-depth
      [[ $arm != direct ]] || select=root
      [[ $arm != ablation ]] || extra=(--isolation-jobs "$run/isolation/jobs")
      "$build/consflow_batch" prepare --out "$run/verification" --jobs "$run/full/jobs" \
        --database "$run/full/log/consflow.sqlite" --arm "$arm" --select "$select" "${extra[@]}"
    done
    touch "$run/prepared"
    ;;
  run)
    [[ -f $run/prepared ]] || { echo 'prepare did not complete' >&2; exit 2; }
    exec "$build/consflow_batch" run --out "$run/verification" --arm "$arm" "${pool[@]}"
    ;;
  qualify)
    [[ $arm == local || $arm == all-depth || $arm == direct ]] || { echo 'qualify expects an arm with source assumptions intact' >&2; exit 2; }
    mkdir -p "$run/qualification/$arm"
    db="$run/qualification/$arm/results.sqlite"
    [[ -e $db ]] || cp --reflink=auto "$run/full/log/consflow.sqlite" "$db"
    role=workflow; [[ $arm != direct ]] || role=direct
    exec "$build/consflow_qualify" --database "$db" --attempts "$run/verification/attempts/$arm" \
      --arm "$arm" --role "$role" --out "$run/qualification/$arm/lift.json" --source-frontend "$build/veval" \
      --qualification-budget-s 0 --qualification-read-cap-s 0 --memory-gb 0
    ;;
  replay)
    source "$run/protocol.sh"
    mkdir -p "$run/replay"
    jq -n --argjson seconds "$timeout" --argjson gib "$memory" --arg solver "$solver" --argjson depth "$depth" \
      '{config:{engine:{name:"sby",method:"smtbmc",solver:$solver,ladder:[["check","prove",$depth,null]]},budgets:{replay:{timeout_s:$seconds,memory_gb:$gib},qualification:{timeout_s:null}}}}' > "$run/replay/runtime.json"
    exec "$build/consflow_replay" --database "$run/qualification/local/results.sqlite" --jobs "$run/full/jobs" \
      --work "$run/replay/work" --initial-ledger "$run/qualification/local/lift.json" --runtime "$root" \
      --manifest "$run/replay/runtime.json" --qualifier "$build/consflow_qualify" --arm local
    ;;
  report) exec "$build/consflow_batch" report --out "$run/verification";;
  pause) mkdir -p "$run/verification"; touch "$run/verification/PAUSE";;
  resume) rm -f -- "$run/verification/PAUSE"; exec "$build/consflow_batch" run --out "$run/verification" --arm "$arm" "${pool[@]}";;
  *) echo "Unknown action: $action" >&2; exit 2;;
esac
