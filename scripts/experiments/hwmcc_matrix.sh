#!/usr/bin/env bash
# HWMCC-limited measurement of generated Jobs. Every Job runs in its own
# container: 3600 s, 120,000,000,000 bytes for its whole process tree, swap
# off, 16 physical cores; all containers share one machine pool. Bash prepares
# the queue; the existing container runner (rerun_plena.sh run) executes it.
set -Eeuo pipefail
root=${CONSFLOW_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)}
experiment_scripts=${CONSFLOW_EXPERIMENT_SCRIPTS:-$root/scripts/experiments}
source "$experiment_scripts/resources.sh"
action=${1:-help}
if [[ $action == help || $action == --help ]]; then
  cat <<'HELP'
hwmcc_matrix.sh image IMAGE_DIR [--build DIR]
    package the build as a runtime image (scripts/containers/build_runtime.sh)
hwmcc_matrix.sh prepare MATRIX --jobs DIR --lowering DB --image IMAGE_DIR [--isolation-jobs DIR]
                [--mount DIR ...] [--arms local,ablation,all-depth,direct] [--cohort below-top|all]
    queue Deepest, ablation, All depth (below the root) and Top for the sources
    with a below-top landing; identical Jobs are run once and shared by arms.
    --cohort all also admits sources with only a Top Job. Use it with
    --arms direct for standalone leaf-component checks; it does not invent
    below-top landings. The default remains below-top.
hwmcc_matrix.sh run MATRIX [--workers N --pool-memory-gib N --admission-gib N --reserve-gib N]
hwmcc_matrix.sh report MATRIX
Touch MATRIX/PAUSE to stop admission after the running Jobs; run again to resume.
Jobs must carry the 3600 s deadline and no per-process memory field
(evaluate.sh --memory cgroup): the container cgroup is the Job memory limit.
HELP
  exit 0
fi
target=$(realpath -m -- "${2:?directory below experiment/}"); shift 2
[[ $target == "$root/experiment/"* ]] || { echo 'Use a directory below veval/experiment/.' >&2; exit 2; }
q() { local s=${1//\'/\'\'}; printf "'%s'" "$s"; }
case $action in
  image)
    build=$root/build
    while (($#)); do case $1 in --build) build=$2; shift 2;; *) echo "Unknown option: $1" >&2; exit 2;; esac; done
    build=$(realpath -- "$build")
    tag=localhost/veval-$(basename -- "$(dirname -- "$target")")-$(basename -- "$target")
    tag=${tag,,}
    bash "$root/scripts/containers/build_runtime.sh" --tag "$tag" --out "$target" --build "$build"
    printf '%s\n' "$build" > "$target/build-dir.txt"
    ;;
  prepare)
    jobs= lowering= image= isolation= arms=local,ablation,all-depth,direct cohort=below-top mounts=()
    while (($#)); do
      case $1 in
        --jobs) jobs=$(realpath -- "$2"); shift 2;;
        --lowering) lowering=$(realpath -- "$2"); shift 2;;
        --image) image=$(realpath -- "$2"); shift 2;;
        --isolation-jobs) isolation=$(realpath -- "$2"); shift 2;;
        --mount) mounts+=("$(realpath -- "$2")"); shift 2;;
        --arms) arms=$2; shift 2;;
        --cohort) cohort=$2; shift 2;;
        *) echo "Unknown option: $1" >&2; exit 2;;
      esac
    done
    [[ -n $jobs && -n $lowering && -n $image && -f $jobs/index.json && -s $image/image.id && -s $image/build-dir.txt ]] || {
      echo 'prepare needs --jobs, --lowering and a built --image directory' >&2; exit 2; }
    [[ ! -e $target ]] || { echo 'Use a fresh matrix directory.' >&2; exit 2; }
    [[ ,$arms, != *,ablation,* || -n $isolation ]] || { echo 'the ablation arm needs --isolation-jobs' >&2; exit 2; }
    for arm in ${arms//,/ }; do [[ $arm =~ ^(local|ablation|all-depth|direct)$ ]] || { echo "unknown arm: $arm" >&2; exit 2; }; done
    [[ $cohort == below-top || $cohort == all ]] || { echo "unknown cohort: $cohort" >&2; exit 2; }
    cohort_where='WHERE instance NOT IN (SELECT instance FROM root)'
    [[ $cohort != all ]] || cohort_where=
    # The runner enforces memory per Job cgroup and refuses any other protocol.
    while IFS= read -r file; do
      jq -e --argjson wall "$HWMCC_WALL_S" '.engine.timeout_s == $wall and .engine.memory_gb == null' "$jobs/$file" >/dev/null || {
        echo "Job $file is not on the HWMCC protocol (timeout_s $HWMCC_WALL_S, memory_gb null); regenerate them without a per-process memory limit (evaluate.sh --memory cgroup, consflow_jobs --no-memory-limit)" >&2
        exit 2; }
    done < <(jq -r '.jobs[].file' "$jobs/index.json")
    build=$(cat "$image/build-dir.txt")
    mkdir -p "$target"/{jobs,work,tmp,tools}
    sql() { sqlite3 -cmd '.timeout 30000' "$target/results.sqlite" "$1"; }
    cp "$experiment_scripts/rerun_plena.sh" "$target/runner-source.sh"
    cp "$experiment_scripts/resources.sh" "$target/resources.sh"
    build_affinity_exec "$root" "$target/tools/affinity-exec"
    # Read-only mounts for the runner; a path inside a listed one is not
    # mounted again.
    needed=("${mounts[@]}" "$(dirname -- "$jobs")" "$(dirname -- "$lowering")")
    [[ -z $isolation ]] || needed+=("$(dirname -- "$isolation")")
    : > "$target/extra-mounts.txt"
    for path in $(printf '%s\n' "${needed[@]}" | LC_ALL=C sort -u); do
      covered=false
      for other in "${needed[@]}"; do [[ $path == "$other"/* ]] && covered=true; done
      [[ $covered == true ]] || printf '%s\n' "$path" >> "$target/extra-mounts.txt"
    done
    printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexport CONSFLOW_BUILD_DIR=%q\nexec %q run --job "$1" --out "$2" --cleanup-margin 10\n' \
      "$build" "$build/consflow_engine" > "$target/engine.sh"
    sql "PRAGMA journal_mode=WAL;
     CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
     CREATE TABLE members(arm,source_entry,instance,priority INTEGER,old_result,source_job,job_id,
       UNIQUE(arm,source_entry,instance));
     CREATE TABLE jobs(case_id INTEGER PRIMARY KEY,job_id TEXT UNIQUE,source_entry,instance,priority INTEGER,
       job_path,status DEFAULT 'pending',attempt INTEGER DEFAULT 0,exclusive INTEGER DEFAULT 0,
       result_path,outcome,verdict,elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason);
     CREATE TABLE attempts(case_id INTEGER,attempt INTEGER,started,finished,result_path,outcome,verdict,
       elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason,pool_oom INTEGER,PRIMARY KEY(case_id,attempt));
     CREATE TABLE pool(started,finished,peak_bytes INTEGER,status);
     CREATE TABLE samples(elapsed_s REAL,memory_bytes INTEGER,swap_bytes INTEGER,active_workers INTEGER,oom_kill INTEGER);
     CREATE TABLE ablation_skipped(source_entry,instance,reason);
     INSERT INTO metadata VALUES ('image',$(q "$(cat "$image/image.id")")),('resource_policy','hwmcc-2025'),
       ('jobs',$(q "$jobs")),('lowering',$(q "$lowering")),('timeout_s','$HWMCC_WALL_S'),
       ('job_memory_bytes','$HWMCC_MEMORY_BYTES'),('job_physical_cores','$HWMCC_PHYSICAL_CORES'),
       ('max_workers','2'),('pool_memory_gib','192'),('admission_gib','44'),('reserve_gib','30'),
       ('arms',$(q "$arms")),('cohort',$(q "$cohort")),
       ('policy',$(q "Deepest, ablation, all below-root landings, Top; cohort=$cohort; identical Jobs shared"));
     ATTACH $(q "$lowering") AS lowering;
     CREATE TABLE root AS SELECT instance FROM lowering.instances WHERE depth=(SELECT min(depth) FROM lowering.instances);
     CREATE TABLE available AS SELECT json_extract(j.value,'\$.source_entry') source_entry,
       coalesce((SELECT source_property FROM lowering.symeval_records s
                 WHERE s.derived_entry=json_extract(j.value,'\$.source_entry') LIMIT 1),json_extract(j.value,'\$.source_entry')) source,
       json_extract(j.value,'\$.instance') instance,json_extract(j.value,'\$.job_id') job_id,i.depth,
       $(q "$jobs/")||json_extract(j.value,'\$.file') job_path
       FROM json_each(readfile($(q "$jobs/index.json")),'\$.jobs') j
       JOIN lowering.instances i ON i.instance=json_extract(j.value,'\$.instance');" >/dev/null
    [[ $(sql 'SELECT count(*) FROM root;') == 1 ]] || { echo 'lowering has no single design root' >&2; exit 2; }
    sql "CREATE TABLE cohort AS SELECT DISTINCT source FROM available $cohort_where;
     INSERT INTO members(arm,source_entry,instance,priority,source_job,job_id)
       SELECT 'local',source_entry,instance,1,job_path,job_id FROM
       (SELECT a.*,row_number() OVER (PARTITION BY source ORDER BY depth DESC,instance,source_entry) pick
        FROM available a JOIN cohort USING(source) WHERE instance NOT IN (SELECT instance FROM root)) WHERE pick=1;
     INSERT INTO members(arm,source_entry,instance,priority,source_job,job_id)
       SELECT 'all-depth',source_entry,instance,3,job_path,job_id FROM available JOIN cohort USING(source)
       WHERE instance NOT IN (SELECT instance FROM root);
     INSERT INTO members(arm,source_entry,instance,priority,source_job,job_id)
       SELECT 'direct',source_entry,instance,4,job_path,job_id FROM available JOIN cohort USING(source)
       WHERE instance IN (SELECT instance FROM root);" >/dev/null
    if [[ ,$arms, == *,ablation,* ]]; then
      shape='{target,setup,frontend,inputs:[.inputs[]|select(.role!="product")],premises:[.premises[]|select(.kind!="transported-assume")]}'
      while IFS=$'\t' read -r source instance full; do
        iso=$(jq -r --arg s "$source" --arg i "$instance" '.jobs[]|select(.source_entry==$s and .instance==$i)|.file' "$isolation/index.json")
        if [[ -n $iso && $(jq '[.premises[]|select(.kind=="transported-assume")]|length' "$full") != 0 ]] &&
           cmp -s <(jq -cS "$shape" "$full") <(jq -cS "$shape" "$isolation/$iso") &&
           [[ $(jq '[.premises[]|select(.kind=="transported-assume")]|length' "$isolation/$iso") == 0 ]]; then
          sql "INSERT INTO members VALUES ('ablation',$(q "$source"),$(q "$instance"),2,NULL,$(q "$isolation/$iso"),$(q "$(jq -r .job_id "$isolation/$iso")"));"
        else
          sql "INSERT INTO ablation_skipped VALUES ($(q "$source"),$(q "$instance"),'no matched nonempty propagated-assumption pair');"
        fi
      done < <(sql "SELECT source_entry||char(9)||instance||char(9)||source_job FROM members WHERE arm='local' ORDER BY source_entry;")
    fi
    sql "DELETE FROM members WHERE ',' || $(q "$arms") || ',' NOT LIKE '%,' || arm || ',%';
     INSERT INTO jobs(job_id,source_entry,instance,priority,job_path)
       SELECT job_id,source_entry,instance,min(priority),min(source_job) FROM members GROUP BY job_id
       ORDER BY min(priority),source_entry,instance;"
    printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexport CONSFLOW_ROOT=%q\nexec bash %q run %q "$@"\n' \
      "$root" "$target/runner-source.sh" "$target" > "$target/launch.sh"
    chmod +x "$target/launch.sh"
    sha256sum "$target/runner-source.sh" "$target/resources.sh" "$target/engine.sh" "$target/tools/affinity-exec" > "$target/runtime.sha256"
    sql 'SELECT arm,count(*) FROM members GROUP BY arm ORDER BY min(priority); SELECT count(*) AS distinct_jobs FROM jobs;'
    printf 'Prepared, not started. Run: hwmcc_matrix.sh run %s\n' "$target"
    ;;
  run) [[ -x $target/launch.sh ]] || { echo 'prepare the matrix first' >&2; exit 2; }; exec "$target/launch.sh" "$@";;
  report) CONSFLOW_ROOT=$root exec bash "$target/runner-source.sh" report "$target";;
  *) echo "Unknown action: $action" >&2; exit 2;;
esac
