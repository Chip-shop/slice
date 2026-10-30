#!/usr/bin/env bash
# Recheck retained Results and rebuild paper tables. Never invoke a solver.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
usage() {
    echo 'Usage: recount.sh --run CAMPAIGN --out NEW_DIRECTORY [--design NAME] [--build BUILD_DIRECTORY]'
}
run= out= design= build="$repo/build"
while (($#)); do
    case "$1" in
        --run) run=${2:?}; shift 2;;
        --out) out=${2:?}; shift 2;;
        --design) design=${2:?}; shift 2;;
        --build) build=${2:?}; shift 2;;
        --help) usage; exit 0;;
        *) usage >&2; exit 2;;
    esac
done
[[ -n "$run" && -n "$out" ]] || { usage >&2; exit 2; }
run=$(realpath -- "$run")
out=$(realpath -m -- "$out")
build=$(realpath -- "$build")
[[ "$out" == "$repo/experiment/"* && ! -e "$out" ]] || {
    echo 'Use a new output directory under veval/experiment/.' >&2; exit 2;
}
for tool in jq sqlite3; do command -v "$tool" >/dev/null; done
for tool in consflow_qualify consflow_root_readback veval; do
    [[ -x "$build/$tool" ]] || { echo "Build $tool first." >&2; exit 2; }
done
for input in raw-results.json qualification-index.json replay-index.json; do
    [[ -f "$run/summary/$input" ]] || { echo "Missing $input" >&2; exit 2; }
done
export CONSFLOW_PATH_MAP="$run/paths.tsv"
[[ -f "$CONSFLOW_PATH_MAP" ]] || { echo 'Missing campaign path map.' >&2; exit 2; }
mkdir -p -- "$out"
exec > >(tee "$out/workflow.txt") 2>&1
trap 'rc=$?; printf "%s\n" "$rc" > "$out/exit-status.txt"' EXIT
printf 'Recount started: %s\nRun: %s\nOutput: %s\n' "$(date --iso-8601=seconds)" "$run" "$out"
jq -n --arg run "$run" --arg build "$build" --arg design "$design" \
    '{run:$run,build:$build,design:$design,new_solver_jobs:0,timing_basis:"saved Result; rechecking timed separately"}' > "$out/inputs.json"
git -C "$repo" rev-parse HEAD > "$out/source-commit.txt"
sha256sum "$build/consflow_qualify" "$build/consflow_root_readback" "$build/veval" > "$out/builds.sha256"
jq --arg design "$design" '
    reduce .[] as $r ({}; .[($r.operation|split("/")|.[0:2]|join("/"))]=$r)
    | to_entries | map(.value | . + {design:(.operation|split("/")[0]),arm:(.operation|split("/")[1])})
    | map(select($design=="" or .design==$design))
    | sort_by(.design,.arm)' "$run/summary/qualification-index.json" > "$out/plan.json"
[[ $(jq length "$out/plan.json") -gt 0 ]] || { echo 'No matching completed arms.' >&2; exit 2; }
relocate() {
    local path=$1 old new
    while IFS=$'\t' read -r old new; do
        if [[ "$path" == "$old" || "$path" == "$old/"* ]]; then
            printf '%s\n' "$new${path#"$old"}"; return
        fi
    done < "$CONSFLOW_PATH_MAP"
    printf '%s\n' "$path"
}
qualify() {
    local name=$1 arm=$2 role=$3 directory=$4 db=$5 log=$6
    printf '[%s] %s/%s: reading %s saved Results\n' "$(date +%T)" "$name" "$arm" "$(jq length "$directory/inputs.json")"
    local start=$SECONDS
    "$build/consflow_qualify" --database "$db" --log "$log" \
        --inputs "$directory/inputs.json" --out "$directory/lift.json" \
        --arm "$arm" --role "$role" --source-frontend "$build/veval" \
        --qualification-budget-s 0 --qualification-read-cap-s 0 --memory-gb 0 \
        > "$directory/stdout.txt" 2> "$directory/stderr.txt"
    printf '%s\n' "$((SECONDS-start))" > "$directory/recheck-wall-s.txt"
    jq -e '.reason == null and all(.stages[]; .reason == null)' \
        "$directory/lift.json.qualification.json" >/dev/null
}
while IFS=$'\t' read -r name arm prior; do
    directory="$out/$name/$arm"
    mkdir -p -- "$directory"
    prior=$(relocate "$prior")
    db="$out/$name/context.sqlite"
    if [[ ! -f "$db" ]]; then
        # The qualifier writes attempt indices. Only its disposable copy is writable.
        cp --reflink=auto -- "$run/context-databases/$name/full/consflow.sqlite" "$db"
    fi
    log=$(relocate "$(sqlite3 -readonly "$db" "SELECT value FROM metadata WHERE key='log';")")
    jq '[.attempts[].result_ref] | unique | map({path:.})' "$prior" > "$directory/inputs.json"
    role=$(jq -r '.arms[0].role' "$prior")
    qualify "$name" "$arm" "$role" "$directory" "$db" "$log"
    jq -n --arg design "$name" --arg arm "$arm" --arg prior "$prior" \
        --arg path "$directory/lift.json" '{design:$design,arm:$arm,prior:$prior,path:$path}' >> "$out/qualifications.ndjson"
    if [[ "$arm" == local ]]; then
        replay=$(jq -r --arg name "$name" '[.[]|select((.operation|split("/")[0])==$name)]|last|.artifact.path // empty' "$run/summary/replay-index.json")
        if [[ -n "$replay" ]]; then
            replay=$(relocate "$replay")
            directory="$out/$name/local-replay"
            mkdir -p -- "$directory"
            jq -s '[.[0].attempts[].result_ref, (.[1].chains[] | .candidate.result_ref, .ladder[]?.result_ref)]
                | map(select(type=="string" and length>0)) | unique | map({path:.})' \
                "$prior" "$replay" > "$directory/inputs.json"
            # Recheck local and ancestor Results together; do not run ancestors.
            qualify "$name" local workflow "$directory" "$db" "$log"
            jq -n --arg design "$name" --arg prior "$replay" --arg path "$directory/lift.json" \
                '{design:$design,arm:"local-replay",prior:$prior,path:$path}' >> "$out/qualifications.ndjson"
        fi
    fi
done < <(jq -r '.[]|[.design,.arm,.artifact.path]|@tsv' "$out/plan.json")
jq -s . "$out/qualifications.ndjson" > "$out/qualifications.json"
(cd -- "$out" && sqlite3 results.sqlite < "$repo/scripts/experiments/recount.sql")
for table in stage_results source_conclusions source_results qualification_changes local_direct timings same_budget_depth ablation; do
    sqlite3 -readonly -header -csv "$out/results.sqlite" "SELECT * FROM $table;" > "$out/${table//_/-}.csv"
done
# The original context remains the reproducible input; avoid retaining GB copies.
while IFS= read -r name; do rm -- "$out/$name/context.sqlite"; done < <(jq -r '.[].design' "$out/plan.json" | sort -u)
printf 'Complete: %s/results.sqlite\n' "$out"
sqlite3 -readonly -header -column "$out/results.sqlite" 'SELECT * FROM source_conclusions;'
