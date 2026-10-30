#!/usr/bin/env bash
# Incorporate completed resource extensions and explicitly reused root checks.
# This consumes saved Results only; it does not run a solver.
set -euo pipefail
repo=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
base= supplement= out= design= build="$repo/build"
usage() { echo 'recount_supplement.sh --base RECOUNT --supplement DATABASE --design NAME --out NEW_DIRECTORY [--build DIR]'; }
while (($#)); do
    case "$1" in
        --base) base=${2:?}; shift 2;;
        --supplement) supplement=${2:?}; shift 2;;
        --out) out=${2:?}; shift 2;;
        --design) design=${2:?}; shift 2;;
        --build) build=${2:?}; shift 2;;
        --help) usage; exit 0;;
        *) usage >&2; exit 2;;
    esac
done
[[ -n "$base" && -n "$supplement" && -n "$out" && "$design" =~ ^[A-Za-z0-9_-]+$ ]] || { usage >&2; exit 2; }
base=$(realpath -- "$base")
supplement=$(realpath -- "$supplement")
out=$(realpath -m -- "$out")
build=$(realpath -- "$build")
[[ "$out" == "$repo/experiment/"* && ! -e "$out" ]] || { echo 'Use a fresh directory under experiment/.' >&2; exit 2; }
for tool in jq sqlite3; do command -v "$tool" >/dev/null; done
for tool in consflow_qualify consflow_root_readback veval; do [[ -x "$build/$tool" ]]; done
run=$(sqlite3 -readonly "$base/results.sqlite" "SELECT json_extract(inputs,'$.run') FROM metadata;")
supplement_run=$(sqlite3 -readonly "$supplement" "SELECT value FROM metadata WHERE key='source_run';")
[[ "$run" == "$supplement_run" ]] || { echo 'Supplement belongs to another campaign.' >&2; exit 2; }
prior=$(sqlite3 -readonly "$base/results.sqlite" "SELECT path FROM qualifications WHERE design='$design' AND arm='local-replay';")
[[ -f "$prior" && -f "$run/paths.tsv" ]] || { echo 'Missing checked base results or path map.' >&2; exit 2; }
mkdir -p "$out/check"
exec > >(tee "$out/workflow.txt") 2>&1
trap 'rc=$?; printf "%s\n" "$rc" > "$out/exit-status.txt"' EXIT
export CONSFLOW_PATH_MAP="$run/paths.tsv"
jq -n --arg base "$base/results.sqlite" --arg supplement "$supplement" --arg design "$design" \
    --arg run "$run" --arg qualification "$out/check/lift.json" \
    '{base:$base,supplement:$supplement,design:$design,run:$run,qualification:$qualification,
      new_solver_jobs:0,interpretation:"current conclusions include completed extensions; root confirmations explicitly reused; no new timing aggregate"}' > "$out/inputs.json"
sqlite3 -readonly -json "$supplement" 'SELECT * FROM cases ORDER BY source_entry;' > "$out/cases.json"
jq -e 'length>0 and all(.[]; .outcome=="completed" and .verdict=="refuted" and
    ((.action=="run-local" and .status=="completed") or
     (.action=="reuse-identical-direct" and .status=="reused" and .result_path==.direct_result)))' "$out/cases.json" >/dev/null
jq -s '[.[0].attempts[].result_ref, (.[1][]|.result_path,.direct_result)]
    | unique | map({path:.})' "$prior" "$out/cases.json" > "$out/check/inputs.json"
cp --reflink=auto "$run/context-databases/$design/full/consflow.sqlite" "$out/check/context.sqlite"
log=$(jq -r '.run.log' "$prior")
sha256sum "$build/consflow_qualify" "$build/consflow_root_readback" "$build/veval" > "$out/builds.sha256"
printf '[%s] Rechecking %s retained Results, including the selected root confirmations.\n' "$(date +%T)" "$(jq length "$out/check/inputs.json")"
start=$SECONDS
"$build/consflow_qualify" --database "$out/check/context.sqlite" --log "$log" \
    --inputs "$out/check/inputs.json" --out "$out/check/lift.json" --arm local --role workflow \
    --source-frontend "$build/veval" --qualification-budget-s 0 --qualification-read-cap-s 0 --memory-gb 0 \
    > "$out/check/stdout.txt" 2> "$out/check/stderr.txt"
printf '%s\n' "$((SECONDS-start))" > "$out/check/recheck-wall-s.txt"
jq -e '.reason==null and all(.stages[]; .reason==null)' "$out/check/lift.json.qualification.json" >/dev/null
(cd -- "$out" && sqlite3 results.sqlite < "$repo/scripts/experiments/recount_supplement.sql")
for table in source_results source_conclusions supplement_results changes; do
    sqlite3 -readonly -header -csv "$out/results.sqlite" "SELECT * FROM $table;" > "$out/${table//_/-}.csv"
done
rm -- "$out/check/context.sqlite"
sqlite3 -readonly -header -column "$out/results.sqlite" 'SELECT * FROM source_conclusions;'
printf 'Current conclusions: %s/results.sqlite; no new solver jobs.\n' "$out"
