#!/usr/bin/env bash
# Native experiment entry. Bash arranges phases; C++ owns Jobs, verdicts and SQL.
set -euo pipefail
root=${CONSFLOW_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)}
experiment_scripts=${CONSFLOW_EXPERIMENT_SCRIPTS:-$root/scripts/experiments}
build=${CONSFLOW_BUILD_DIR:-$root/build}
export CONSFLOW_BUILD_DIR=$build
export OSS_CAD_BIN=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
export PATH="$OSS_CAD_BIN:$PATH"
action=${1:-help}; shift || true
macos=false; default_solver=boolector
if [[ $(uname -s) == Darwin ]]; then macos=true; default_solver=z3; fi
run= arm=local spec= top= timeout= memory= solver=$default_solver depth=5
placement= mode= ladder= method= symeval= refresh=false
designs=() includes=() preludes=() pool=() assertions=()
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
    --placement) placement=$2; shift 2;;
    --mode) mode=$2; shift 2;;
    --ladder) ladder=$2; shift 2;;
    --multiclock) method=smtbmc-multiclock; shift;;
    --infer-mappings|--symeval) symeval=$2; shift 2;;
    --assertion) assertions+=("$2"); shift 2;;
    --refresh) [[ $action == qualify ]] || { echo '--refresh is for qualify' >&2; exit 2; }; refresh=true; shift;;
    --workers|--pool-memory-gb|--admission-gb|--reserve-gb) pool+=("$1" "$2"); shift 2;;
    *) echo "Unknown option: $1" >&2; exit 2;;
  esac
done
if [[ $action == help ]]; then
  cat <<'HELP'
evaluate.sh prepare --run experiment/NAME --spec FILE --top MODULE --design FILE [--design FILE ...]
                    [--include DIR ...] --timeout SECONDS --memory GiB|cgroup [--solver NAME --depth N]
                    [--placement single-path|split] [--mode prove|bmc] [--ladder "5 10 20"] [--multiclock]
                    [--infer-mappings off] [--assertion LABEL ...]
  Every choice, defaulted or not, is saved in protocol.sh and passed explicitly:
  placement single-path, mode prove, one rung at --depth, method smtbmc, infer-mappings off.
  Mapping-inference research code has been archived; only off is accepted for new generation.
  Ordinary symbolic rewriting remains enabled. The redundant ports-only side is omitted.
  --assertion selects source assertions by exact label; every assumption is kept.
  --ladder replaces the single rung; --multiclock selects smtbmc-multiclock.
  --memory cgroup: Jobs carry no per-process memory field; the HWMCC runner's
  per-Job cgroup is their memory limit (required by `matrix').
  On macOS, use --memory 0 for native diagnostic runs and replay. The default
  solver is Z3 and the session supervisor enforces the Job deadline.

HWMCC measurement (each Job in its own container: 3600 s, 120,000,000,000 bytes
for its whole process tree, 16 physical cores; one machine pool):
evaluate.sh image --run experiment/NAME          package this build as the runtime image
evaluate.sh matrix --run experiment/NAME         queue Deepest, ablation, All depth, Top
evaluate.sh measure --run experiment/NAME [--workers N --pool-memory-gb N --admission-gb N --reserve-gb N]
Diagnostic only (Job deadline and a per-process address-space limit, no Job
cgroup or core set; not an HWMCC measurement):
evaluate.sh run --run experiment/NAME --arm local|ablation|all-depth|direct
Both:
evaluate.sh qualify --run experiment/NAME --arm local|all-depth|direct [--refresh]
  --refresh replaces the exported ledger, keeping the database cache and measured Results.
evaluate.sh replay --run experiment/NAME       (--memory cgroup: starts no solver; every
  ancestor answer is the Result the matrix measured for that Job)
evaluate.sh report|pause|resume|tables --run experiment/NAME
qualify, report, pause, resume and tables use the matrix when one was prepared.
There is no automatic retry or overall campaign timeout. Top runs only when requested.
HELP
  exit 0
fi
[[ -n $run ]] || { echo '--run is required' >&2; exit 2; }
# New runs default to off. Callers loading an old protocol can supply its
# historical fallback; an explicit saved choice always wins.
protocol_defaults() { placement=${placement:-single-path} mode=${mode:-prove} method=${method:-smtbmc} symeval=${symeval:-${1:-off}}; }
# The saved Job ladder. One rung keeps its historical name `check'; an
# explicit ladder names each rung MODE_dK, as veval check does.
protocol_ladder() {
  local k out=
  if [[ -z $ladder ]]; then printf '[["check","%s",%s,null]]' "$mode" "$depth"; return; fi
  for k in $ladder; do
    [[ $k =~ ^[1-9][0-9]*$ ]] || { echo "invalid ladder depth: $k" >&2; return 2; }
    out+="${out:+,}[\"${mode}_d$k\",\"$mode\",$k,null]"
  done
  printf '[%s]' "$out"
}
if $macos; then
  run=$(python3 -c 'from pathlib import Path; import sys; print(Path(sys.argv[1]).resolve())' "$run")
else
  run=$(realpath -m -- "$run")
fi
case $run in "$root"/experiment/*) ;; *) echo 'Run must be below veval/experiment/' >&2; exit 2;; esac
mkdir -p -- "$run"
case $action in
  prepare)
    command -v ltl2tgba >/dev/null || { echo 'prepare requires Spot ltl2tgba on PATH' >&2; exit 2; }
    exec 9>"$run/prepare.lock"
    if $macos; then
      # Descriptor 9 remains open in this shell after Python takes the lock.
      python3 -c 'import fcntl; fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)'
    else
      flock -n 9
    fi
    if $macos && [[ -n $memory && $memory != 0 ]]; then
      echo 'macOS diagnostic preparation requires --memory 0' >&2; exit 2
    fi
    if [[ -f $run/protocol.sh ]]; then
      [[ -z $spec && -z $top && -z $timeout && -z $memory && -z $placement && -z $mode && -z $ladder && -z $method && -z $symeval && ${#assertions[@]} == 0 && ${#designs[@]} == 0 && ${#preludes[@]} == 0 && ${#includes[@]} == 0 ]] || { echo "Resume preparation with only --run; use a new directory for changed inputs." >&2; exit 2; }
      source "$run/protocol.sh"; protocol_defaults on
    else
    [[ -n $spec && -n $top && -n $timeout && -n $memory && ${#designs[@]} -gt 0 ]] || { echo 'prepare requires spec, top, design, timeout and memory' >&2; exit 2; }
    mkdir -p "$run/inputs"
    # A single reflink-capable snapshot preserves relative include layout.
    snapshot() {
      local source dest
      if $macos; then
        source=$(python3 -c 'from pathlib import Path; import sys; print(Path(sys.argv[1]).resolve(strict=True))' "$1")
      else
        source=$(realpath -- "$1")
      fi
      dest="$run/inputs$source"
      mkdir -p -- "$(dirname -- "$dest")"
      if [[ ! -e $dest ]]; then
        if $macos; then cp -RLp "$source" "$dest"; else cp -aL --reflink=auto -- "$source" "$dest"; fi
      fi
      printf '%s\n' "$dest"
    }
    spec=$(snapshot "$spec")
    for i in "${!preludes[@]}"; do preludes[i]=$(snapshot "${preludes[i]}"); done
    for i in "${!designs[@]}"; do designs[i]=$(snapshot "${designs[i]}"); done
    for i in "${!includes[@]}"; do includes[i]=$(snapshot "${includes[i]}"); done
    chmod -R a-w "$run/inputs"
    protocol_defaults
    [[ $placement == single-path || $placement == split ]] || { echo "invalid placement: $placement" >&2; exit 2; }
    [[ $mode == prove || $mode == bmc ]] || { echo "invalid mode: $mode" >&2; exit 2; }
    [[ $symeval == on || $symeval == off ]] || { echo "invalid infer-mappings: $symeval" >&2; exit 2; }
    [[ $memory == cgroup || $memory =~ ^[0-9]+([.][0-9]+)?$ ]] || { echo "invalid memory: $memory" >&2; exit 2; }
    { declare -p spec top timeout memory solver depth placement mode ladder method symeval designs includes preludes assertions; } > "$run/protocol.sh.tmp"
    mv "$run/protocol.sh.tmp" "$run/protocol.sh"
    fi
    transport_inputs=()
    for p in ${preludes[@]+"${preludes[@]}"} "$spec" ${designs[@]+"${designs[@]}"}; do
      for seen in ${transport_inputs[@]+"${transport_inputs[@]}"}; do [[ $seen != "$p" ]] || continue 2; done
      transport_inputs+=("$p")
    done
    inc=(); job_inc=(); job_design=()
    for p in ${includes[@]+"${includes[@]}"}; do inc+=(-I "$p"); job_inc+=(--include "$p"); done
    for p in ${preludes[@]+"${preludes[@]}"} ${designs[@]+"${designs[@]}"}; do job_design+=(--design "$p"); done
    ladder_json=$(protocol_ladder)
    memory_flags=(--memory "$memory")
    if [[ $memory == cgroup ]] || { $macos && [[ $memory == 0 ]]; }; then memory_flags=(--no-memory-limit); fi
    # Clock-event Jobs need clock-event products: sampling on the port the
    # source clock reaches, with the design's ties in the connections.
    [[ $symeval == off ]] || { echo "Mapping inference was archived; use the original tool for this historical protocol, or start a new run with --infer-mappings off." >&2; exit 2; }
    transport_flags=(); [[ $method != smtbmc-multiclock ]] || transport_flags=(--multiclock)
    for label in ${assertions[@]+"${assertions[@]}"}; do transport_flags+=(--assertion "$label"); done
    sides=(ports-only full isolation); [[ $symeval == on ]] || sides=(full isolation)
    for side in "${sides[@]}"; do
      dir="$run/$side"; mkdir -p "$dir"
      symbolic=true; profile=full
      [[ $symeval == on ]] || symbolic=false
      [[ $side != ports-only ]] || symbolic=false
      [[ $side != isolation ]] || profile=isolation
      printf 'infer_mappings = %s\nenvironment_profile = "%s"\n' "$symbolic" "$profile" > "$dir/generation.toml"
      if [[ ! -f $dir/generation.completed ]]; then
      # stdout is a complete human-readable transport table, already present
      # in the lowering database. Keep diagnostics without duplicating it.
      "$build/veval" transport ${transport_inputs[@]+"${transport_inputs[@]}"} --top "$top" ${inc[@]+"${inc[@]}"} --placement "$placement" ${transport_flags[@]+"${transport_flags[@]}"} \
        --out "$dir/products" --log "$dir/log" --config "$dir/generation.toml" > /dev/null 2> "$dir/generation.log"
      touch "$dir/generation.completed"
      fi
      if [[ ! -f $dir/jobs.completed ]]; then
      "$build/consflow_jobs" --out "$dir/products" --log "$dir/log" --jobs "$dir/jobs" \
        ${job_design[@]+"${job_design[@]}"} ${job_inc[@]+"${job_inc[@]}"} --engine sby --solver "$solver" --method "$method" \
        --ladder "$ladder_json" --timeout "$timeout" "${memory_flags[@]}" --whole-design-policy keep
      touch "$dir/jobs.completed"
      fi
    done
    for arm in local ablation all-depth direct; do
      select=deepest; extra=()
      [[ $arm != all-depth ]] || select=all-depth
      [[ $arm != direct ]] || select=root
      [[ $arm != ablation ]] || extra=(--isolation-jobs "$run/isolation/jobs")
      "$build/consflow_batch" prepare --out "$run/verification" --jobs "$run/full/jobs" \
        --database "$run/full/log/consflow.sqlite" --arm "$arm" --select "$select" ${extra[@]+"${extra[@]}"}
    done
    touch "$run/prepared"
    ;;
  run)
    [[ -f $run/prepared ]] || { echo 'prepare did not complete' >&2; exit 2; }
    if $macos; then
      echo 'Diagnostic run: Job deadline with macOS session supervision.' >&2
    else
      echo 'Diagnostic run: Job deadline and per-process address-space limit only; HWMCC measurements use image/matrix/measure.' >&2
    fi
    exec "$build/consflow_batch" run --out "$run/verification" --arm "$arm" ${pool[@]+"${pool[@]}"}
    ;;
  image) exec bash "$root/scripts/experiments/hwmcc_matrix.sh" image "$run/image" --build "$build";;
  matrix)
    [[ -f $run/prepared ]] || { echo 'prepare did not complete' >&2; exit 2; }
    exec bash "$root/scripts/experiments/hwmcc_matrix.sh" prepare "$run/matrix" --jobs "$run/full/jobs" \
      --lowering "$run/full/log/consflow.sqlite" --isolation-jobs "$run/isolation/jobs" --image "$run/image" --mount "$run"
    ;;
  measure)
    settings=()
    for ((i = 0; i < ${#pool[@]}; i += 2)); do
      case ${pool[i]} in
        --workers) settings+=(--workers "${pool[i+1]}");;
        --pool-memory-gb) settings+=(--pool-memory-gib "${pool[i+1]}");;
        --admission-gb) settings+=(--admission-gib "${pool[i+1]}");;
        --reserve-gb) settings+=(--reserve-gib "${pool[i+1]}");;
      esac
    done
    exec bash "$root/scripts/experiments/hwmcc_matrix.sh" run "$run/matrix" ${settings[@]+"${settings[@]}"}
    ;;
  qualify)
    [[ $arm == local || $arm == all-depth || $arm == direct ]] || { echo 'qualify expects an arm with source assumptions intact' >&2; exit 2; }
    mkdir -p "$run/qualification/$arm"
    db="$run/qualification/$arm/results.sqlite"
    if [[ ! -e $db ]]; then
      if $macos; then cp "$run/full/log/consflow.sqlite" "$db"; else cp --reflink=auto "$run/full/log/consflow.sqlite" "$db"; fi
    fi
    role=workflow; [[ $arm != direct ]] || role=direct
    results=(--attempts "$run/verification/attempts/$arm")
    if [[ -f $run/matrix/results.sqlite ]]; then
      # The arm's measured Results; a Job shared by several arms is read once.
      sqlite3 -readonly -json "$run/matrix/results.sqlite" \
        "SELECT DISTINCT j.result_path path FROM members m JOIN jobs j USING(job_id) WHERE m.arm='$arm' AND j.result_path IS NOT NULL ORDER BY path;" \
        > "$run/qualification/$arm/inputs.json"
      [[ -s $run/qualification/$arm/inputs.json ]] || echo '[]' > "$run/qualification/$arm/inputs.json"
      results=(--inputs "$run/qualification/$arm/inputs.json")
    fi
    export_dir="$run/qualification/$arm"
    # Cached source checks can reference earlier native work directories.
    # Keep them and the database; only the current export pointer changes.
    [[ $refresh != true ]] || export_dir=$(mktemp -d "$export_dir/export.XXXXXX")
    qualifier=("$build/consflow_qualify" --database "$db" "${results[@]}"
      --arm "$arm" --role "$role" --out "$export_dir/lift.json" --source-frontend "$build/veval"
      --qualification-budget-s 0 --qualification-read-cap-s 0 --memory-gb 0)
    if [[ $refresh == true ]]; then
      "${qualifier[@]}"
      ln -sfn "${export_dir##*/}/lift.json" "$run/qualification/$arm/lift.json"
      ln -sfn "${export_dir##*/}/lift.json.qualification.json" "$run/qualification/$arm/lift.json.qualification.json"
    else
      exec "${qualifier[@]}"
    fi
    ;;
  replay)
    source "$run/protocol.sh"; protocol_defaults on
    mkdir -p "$run/replay"
    gib=$memory; [[ $memory != cgroup ]] || gib=null
    jq -n --argjson seconds "$timeout" --argjson gib "$gib" --arg solver "$solver" --arg method "$method" \
      --argjson ladder "$(protocol_ladder)" \
      '{config:{engine:{name:"sby",method:$method,solver:$solver,ladder:$ladder},budgets:{replay:{timeout_s:$seconds,memory_gb:$gib},qualification:{timeout_s:null}}}}' > "$run/replay/runtime.json"
    replay=(--database "$run/qualification/local/results.sqlite" --jobs "$run/full/jobs"
      --work "$run/replay/work" --initial-ledger "$run/qualification/local/lift.json" --runtime "$root"
      --manifest "$run/replay/runtime.json" --qualifier "$build/consflow_qualify" --arm local)
    if [[ $memory == cgroup ]]; then
      # cgroup Jobs have no per-process limit, so replay starts no solver: every
      # ancestor of a Deepest landing is an All depth or Top member of the HWMCC
      # matrix, and replay reads that Job's measured Result.
      [[ -f $run/matrix/results.sqlite && -f $run/qualification/local/inputs.json ]] ||
        { echo 'replay under --memory cgroup reads the ancestor Results the HWMCC matrix measured: run image, matrix, measure and qualify --arm local first' >&2; exit 2; }
      sqlite3 -readonly -json "$run/matrix/results.sqlite" \
        "SELECT DISTINCT j.job_id,j.status,j.outcome,j.verdict,j.reason,j.result_path FROM jobs j JOIN members m USING(job_id)
         WHERE m.arm IN ('local','all-depth','direct') ORDER BY j.job_id;" > "$run/replay/measured-jobs.json"
      [[ -s $run/replay/measured-jobs.json ]] || echo '[]' > "$run/replay/measured-jobs.json"
      meta() { sqlite3 -readonly "$run/matrix/results.sqlite" "SELECT value FROM metadata WHERE key='$1';"; }
      jq -n --arg matrix "$run/matrix/results.sqlite" --arg policy "$(meta resource_policy)" \
        --argjson seconds "$(meta timeout_s)" --argjson bytes "$(meta job_memory_bytes)" --argjson cores "$(meta job_physical_cores)" \
        --slurpfile jobs "$run/replay/measured-jobs.json" \
        '{schema:"veval-measured-ancestors/1",matrix:$matrix,resource_policy:$policy,timeout_s:$seconds,
          job_memory_bytes:$bytes,job_physical_cores:$cores,jobs:$jobs[0]}' > "$run/replay/measured.json"
      replay+=(--reuse-only true --measured "$run/replay/measured.json" --native-supervisor "$build/veval")
    fi
    exec "$build/consflow_replay" "${replay[@]}"
    ;;
  report)
    [[ ! -f $run/matrix/results.sqlite ]] || exec bash "$root/scripts/experiments/hwmcc_matrix.sh" report "$run/matrix"
    exec "$build/consflow_batch" report --out "$run/verification";;
  tables)
    # Paper tables from this run's own databases and ledgers only; read-only.
    [[ -f $run/verification/results.sqlite && -f $run/full/log/consflow.sqlite ]] || { echo 'No prepared run data' >&2; exit 2; }
    mkdir -p "$run/tables"; cd "$run"
    report_policy=
    resources=
    # The measured queue: the HWMCC matrix when one was prepared (Job peak =
    # whole process tree), else the diagnostic batch (largest single process).
    if [[ -f matrix/results.sqlite ]]; then
      main=matrix/results.sqlite
      matrix_cohort=$(sqlite3 -readonly "$main" "SELECT coalesce((SELECT value FROM metadata WHERE key='cohort'),'below-top');")
      [[ $matrix_cohort == below-top || $matrix_cohort == all ]] || { echo 'Unknown matrix cohort' >&2; exit 2; }
      if [[ $matrix_cohort == all ]]; then
        matrix_arms=$(sqlite3 -readonly "$main" "SELECT value FROM metadata WHERE key='arms';")
        for matrix_arm in ${matrix_arms//,/ }; do
          [[ $matrix_arm =~ ^(local|ablation|all-depth|direct)$ ]] || { echo 'Unknown matrix arm' >&2; exit 2; }
        done
        report_policy="CREATE TEMP TABLE report_policy(cohort,arms); INSERT INTO report_policy VALUES('all','$matrix_arms');"
      fi
      queue="CREATE TEMP TABLE queue AS SELECT m.arm,m.source_entry entry,m.instance,i.depth,j.job_id,
        CASE j.status WHEN 'completed' THEN 'complete' ELSE j.status END status,j.outcome,j.verdict,j.elapsed_s,
        (SELECT r.peak_tree_bytes/1024 FROM job_resources r WHERE r.case_id=j.case_id AND r.attempt=j.attempt) peak_memory_kb,
        'job-process-tree' peak_measure,j.result_path
        FROM main.members m JOIN main.jobs j USING(job_id) JOIN lowering.instances i ON i.instance=m.instance;"
      [[ $(sqlite3 -readonly "$main" "SELECT count(*) FROM sqlite_master WHERE name='job_resources';") == 1 ]] ||
        queue=${queue//"(SELECT r.peak_tree_bytes/1024 FROM job_resources r WHERE r.case_id=j.case_id AND r.attempt=j.attempt)"/NULL}
      if [[ $(sqlite3 -readonly "$main" "SELECT count(*) FROM sqlite_master WHERE name='job_resources';") == 1 ]]; then
        resources="CREATE TEMP TABLE resource_events AS SELECT j.job_id,r.job_oom,r.pool_oom
          FROM jobs j JOIN job_resources r ON r.case_id=j.case_id AND r.attempt=j.attempt;"
      fi
    else
      main=verification/results.sqlite
      queue="CREATE TEMP TABLE queue AS SELECT arm,entry,instance,depth,job_id,status,outcome,verdict,elapsed_s,
        peak_memory_kb,'largest-single-process' peak_measure,result_path FROM runtime_queue;"
    fi
    # The run's source inventory; a lowering database written before it was
    # recorded falls back to its routes, which omit entries refused before
    # transport -- that fallback is said in the output.
    if [[ $(sqlite3 -readonly full/log/consflow.sqlite "SELECT count(*) FROM sqlite_master WHERE name='source_properties';") == 1 ]]; then
      inventory="CREATE TEMP TABLE source_list AS SELECT entry,kind,status,reason FROM lowering.source_properties;"
    else
      echo 'warning: this lowering database has no source inventory; refused entries are missing from propagation.csv' >&2
      inventory="CREATE TEMP TABLE source_list AS SELECT DISTINCT entry,CASE WHEN entry IN (SELECT entry FROM lowering.node_premises) OR entry LIKE '%.reset_contract%' THEN 'assume' ELSE 'assert' END kind,'transported' status,NULL reason FROM lowering.routes;"
    fi
    # Every Job the run generated, whether or not the measured queue selected
    # it: landing counts and Top existence come from here.
    generated="CREATE TEMP TABLE generated AS SELECT json_extract(j.value,'\$.source_entry') entry,
      json_extract(j.value,'\$.instance') instance,i.depth,i.depth=(SELECT min(depth) FROM lowering.instances) top
      FROM json_each(readfile('full/jobs/index.json'),'\$.jobs') j JOIN lowering.instances i ON i.instance=json_extract(j.value,'\$.instance');"
    ledgers="CREATE TEMP TABLE ledgers(arm TEXT, ledger TEXT);"
    for a in local all-depth direct; do
      [[ ! -f qualification/$a/lift.json ]] || ledgers+="INSERT INTO ledgers VALUES('$a',json(readfile('qualification/$a/lift.json')));"
    done
    [[ ! -f replay/work/replay.json ]] || ledgers+="INSERT INTO ledgers VALUES('replay',json(readfile('replay/work/replay.json')));"
    environment="CREATE TEMP TABLE environment_metadata(entry TEXT,instance TEXT,status TEXT,missing INTEGER,path_kind TEXT,ports TEXT,reason TEXT);"
    if [[ $(sqlite3 -readonly full/log/consflow.sqlite "SELECT count(*) FROM sqlite_master WHERE name='environment_dependencies';") == 1 ]]; then
      environment+="INSERT INTO environment_metadata SELECT * FROM lowering.environment_dependencies;"
    fi
    sqlite3 -readonly "$main" \
      "ATTACH 'file:full/log/consflow.sqlite?mode=ro' AS lowering;" "$queue" "$inventory" "$generated" "$ledgers" "$report_policy" "$resources" "$environment" ".read $experiment_scripts/tables.sql"
    printf 'Tables: %s\n' "$run/tables"; column -s, -t < tables/summary.csv
    ;;
  pause)
    if [[ -d $run/matrix ]]; then touch "$run/matrix/PAUSE"; else mkdir -p "$run/verification"; touch "$run/verification/PAUSE"; fi;;
  resume)
    if [[ -d $run/matrix ]]; then rm -f -- "$run/matrix/PAUSE"; exec bash "$0" measure --run "$run" ${pool[@]+"${pool[@]}"}; fi
    rm -f -- "$run/verification/PAUSE"; exec "$build/consflow_batch" run --out "$run/verification" --arm "$arm" ${pool[@]+"${pool[@]}"};;
  *) echo "Unknown action: $action" >&2; exit 2;;
esac
