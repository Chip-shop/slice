#!/usr/bin/env bash
# One source snapshot, one runtime, and one resource pool across module cases.
set -Eeuo pipefail
root=${CONSFLOW_ROOT:-$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)}
action=${1:-help}; shift || true
if [[ $action == help || $action == --help ]]; then
  cat <<'HELP'
systematic_campaign.sh init RUN MANIFEST [MANIFEST ...]
systematic_campaign.sh generate|image|matrix|measure|sync|finish|run|status RUN
systematic_campaign.sh entry-index RUN
systematic_campaign.sh schedule-main RUN
systematic_campaign.sh measure-entry|finish-entry RUN ENTRY_ID
systematic_campaign.sh pause RUN

init freezes the complete case list, input files and current native executables.
run resumes generation, packages one image, merges the per-case queues into one
machine pool, completes and qualifies one specification entry at a time. Each solver
Job still checks one assertion. The module source may contain many assertions.
Within an entry: Deepest, ablation, remaining below-top checks, then Top.
Completed Jobs are reused, including completed timeouts. Entries with completed
Deepest checks are finished first, then started entries, then manifest order.
schedule-main selects only Deepest/All depth/Top, and fixes an entry order that
puts smaller files first and interleaves designs within size bands. Existing
ablation Results are kept; unmeasured ablation waits for an explicit decision.
Touch RUN/PAUSE to stop admission; remove it explicitly before resuming.
Generation failures remain in cases.sqlite and do not discard other cases.
Machine concurrency starts at PLENA 6, Coral 12, other entries 4 workers,
then adapts to CPU headroom and measured per-target memory peaks (up to 24).
Set WORKERS for fixed concurrency, or ADAPTIVE_POOL=0 to disable adaptation.
This never changes per-Job budgets or the entry/arm order.
GENERATION_WORKERS (default 4) independently controls case preparation. Each
case has its own files; a pause lets active cases finish before admission stops.
HELP
  exit 0
fi
run=$(realpath -m -- "${1:?run directory}"); shift
[[ $run == "$root/experiment/"* ]] || { echo 'Use veval/experiment/.' >&2; exit 2; }
q() { local v=${1//\'/\'\'}; printf "'%s'" "$v"; }
sql() { sqlite3 -cmd '.timeout 30000' "$run/cases.sqlite" "$1"; }
matrix_sql() { sqlite3 -cmd '.timeout 30000' "$run/matrix/results.sqlite" "$1"; }
measurement_scope() { matrix_sql "SELECT coalesce((SELECT value FROM metadata WHERE key='measurement_scope'),'all');"; }
primary_filter=" AND job_id IN (SELECT job_id FROM members WHERE arm IN ('local','all-depth','direct'))"
if [[ $action == init ]]; then
  [[ ! -e $run && $# -gt 0 ]] || { echo 'init needs a fresh run and manifests.' >&2; exit 2; }
  mkdir -p "$run"/{sources,build,cases,logs,scripts}
  cp --reflink=auto "$root/build/veval" "$root"/build/consflow_* "$run/build/"
  # Keep the orchestration used for this campaign reviewable and reproducible.
  cp "$root/scripts/experiments/"{systematic_campaign,evaluate,hwmcc_matrix,rerun_plena,resources,adaptive_pool,campaign_exit_notify}.sh "$run/scripts/"
  cp "$root/scripts/experiments/tables.sql" "$run/scripts/"
  printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexport CONSFLOW_ROOT=%q\nexec bash %q run %q\n' \
    "$root" "$run/scripts/systematic_campaign.sh" "$run" > "$run/launch.sh"
  git -C "$root" rev-parse HEAD > "$run/source-commit.txt"
  git -C "$root" diff --binary > "$run/source-diff.patch"
  sql 'CREATE TABLE cases(id TEXT PRIMARY KEY,ordinal INTEGER,top,spec,design,prelude,includes,scope,
       assertions INTEGER,assumptions INTEGER,phase DEFAULT "pending",error);
       CREATE TABLE events(at,case_id,phase,detail);' >/dev/null
  snapshot() {
    local source target
    source=$(realpath -- "$1"); target="$run/sources$source"
    mkdir -p -- "$(dirname -- "$target")"
    [[ -e $target ]] || cp -aL --reflink=auto -- "$source" "$target"
    printf '%s' "$target"
  }
  ordinal=0
  for manifest in "$@"; do
    [[ -f $manifest ]] || { echo "Missing manifest: $manifest" >&2; exit 2; }
    while IFS=$'\t' read -r id top spec design prelude includes scope np na extra; do
      [[ $id != case_id && -n $id ]] || continue
      [[ -z ${extra:-} && $id =~ ^[a-z0-9-]+$ && $np =~ ^[0-9]+$ && $na =~ ^[0-9]+$ ]]
      spec=$(snapshot "$root/$spec"); design=$(snapshot "$root/$design")
      [[ $prelude == - ]] || prelude=$(snapshot "$root/$prelude")
      if [[ $includes != - ]]; then
        IFS=';' read -ra dirs <<< "$includes"; includes=
        for dir in "${dirs[@]}"; do includes+="${includes:+;}$(snapshot "$root/$dir")"; done
      fi
      ordinal=$((ordinal+1))
      sql "INSERT INTO cases(id,ordinal,top,spec,design,prelude,includes,scope,assertions,assumptions)
        VALUES ($(q "$id"),$ordinal,$(q "$top"),$(q "$spec"),$(q "$design"),$(q "$prelude"),$(q "$includes"),$(q "$scope"),$np,$na);"
    done < "$manifest"
  done
  chmod -R a-w "$run/sources" "$run/build"
  sql 'SELECT count(*)||" cases, "||sum(assertions)||" source assertion placements, "||sum(assumptions)||" assumptions" FROM cases;'
  exit 0
fi
[[ -f $run/cases.sqlite ]] || { echo 'Initialize the campaign first.' >&2; exit 2; }
export CONSFLOW_BUILD_DIR="$run/build"
export CONSFLOW_ROOT="$root"
export CONSFLOW_EXPERIMENT_SCRIPTS="$run/scripts"
export OSS_CAD_BIN=${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}
export PATH="$OSS_CAD_BIN:$PATH"
evaluate() { bash "$run/scripts/evaluate.sh" "$@"; }
matrix() { bash "$run/scripts/hwmcc_matrix.sh" "$@"; }
event() { sql "INSERT INTO events VALUES ($(q "$(date --iso-8601=seconds)"),$(q "$1"),$(q "$2"),$(q "$3"));"; }
generate_worker() {
  local slot=$1 workers=$2
  while IFS=$'\t' read -r id top spec design prelude includes scope; do
    [[ ! -e $run/PAUSE ]] || return 0
    directory="$run/cases/$id"
    args=(prepare --run "$directory")
    if [[ ! -f $directory/protocol.sh ]]; then
      args+=(--spec "$spec" --top "$top" --design "$design" --timeout 3600 --memory cgroup
        --solver boolector --ladder '5 10 20' --placement single-path)
      [[ $prelude == - ]] || args+=(--prelude "$prelude")
      if [[ $includes != - ]]; then
        IFS=';' read -ra dirs <<< "$includes"
        for dir in "${dirs[@]}"; do args+=(--include "$dir"); done
      fi
    fi
    printf '[%s] GENERATE %s\n' "$(date +%T)" "$id"
    sql "UPDATE cases SET phase='generating',error=NULL WHERE id=$(q "$id");"
    event "$id" generation-started "case-worker $slot of $workers"
    if evaluate "${args[@]}" > "$run/logs/$id.generate.log" 2>&1; then
      sql "UPDATE cases SET phase='generated',error=NULL WHERE id=$(q "$id");"
      event "$id" generated 'Complete source catalog retained in lowering database'
    else
      code=$?
      sql "UPDATE cases SET phase='generation-failed',error='prepare exit $code; see logs' WHERE id=$(q "$id");"
      event "$id" generation-failed "prepare exit $code"
      printf '[%s] FAILED %s: preparation exit %s\n' "$(date +%T)" "$id" "$code"
    fi
  done < <(sql "SELECT id,top,spec,design,prelude,includes,scope FROM cases WHERE phase IN ('pending','generating') AND ordinal % $workers = $slot ORDER BY ordinal;" | tr '|' '\t')
}
generate() {
  local workers=${GENERATION_WORKERS:-4} slot status=0 pid
  local -a generators=()
  [[ $workers =~ ^[1-9][0-9]*$ && $workers -le 16 ]] || {
    echo 'GENERATION_WORKERS must be between 1 and 16.' >&2; return 2; }
  # Serialize campaign admission. The separate workers own disjoint ordinals,
  # so no case can be generated twice or share an output directory.
  exec 7>"$run/generation.lock"; flock -n 7
  event all generation-pool "$workers independent case workers; solver Jobs remain independent"
  for ((slot=0;slot<workers;slot++)); do
    generate_worker "$slot" "$workers" & generators+=("$!")
  done
  for pid in "${generators[@]}"; do wait "$pid" || status=$?; done
  flock -u 7; exec 7>&-
  return "$status"
}
image() { [[ -s $run/image/image.id ]] || matrix image "$run/image" --build "$run/build"; }
prepare_matrix() {
  local incomplete
  incomplete=$(sql "SELECT count(*) FROM cases WHERE phase NOT IN ('generated','finished','main-finished','finish-failed');")
  if [[ $incomplete != 0 ]]; then
    echo "Generation incomplete for $incomplete cases; no measurement matrix was prepared." >&2
    sql "SELECT id,phase,error FROM cases WHERE phase NOT IN ('generated','finished','main-finished','finish-failed') ORDER BY ordinal;" >&2
    return 2
  fi
  # Per-case ledgers keep the existing qualification and table semantics.
  while IFS=$'\t' read -r id scope; do
    directory="$run/cases/$id"
    if [[ ! -f $directory/matrix/results.sqlite ]]; then
      args=(prepare "$directory/matrix" --jobs "$directory/full/jobs" --lowering "$directory/full/log/consflow.sqlite"
        --image "$run/image" --mount "$run")
      if [[ $scope == component ]]; then args+=(--cohort all --arms direct)
      else args+=(--isolation-jobs "$directory/isolation/jobs"); fi
      matrix "${args[@]}" > "$run/logs/$id.matrix.log" 2>&1
    fi
  done < <(sql "SELECT id,scope FROM cases WHERE phase='generated' ORDER BY ordinal;" | tr '|' '\t')
  [[ ! -e $run/matrix ]] || return 0
  first=$(sql "SELECT id FROM cases WHERE phase='generated' ORDER BY ordinal LIMIT 1;")
  [[ -n $first ]] || { echo 'No successfully generated case.' >&2; return 2; }
  src="$run/cases/$first/matrix"; dest="$run/matrix"
  mkdir -p "$dest"/{jobs,work,tmp,tools}
  cp "$src/"{engine.sh,runner-source.sh,resources.sh} "$dest/"
  cp "$src/tools/affinity-exec" "$dest/tools/"
  sqlite3 "$src/results.sqlite" ".backup '$dest/results.sqlite'"
  sqlite3 "$dest/results.sqlite" 'DELETE FROM jobs; DELETE FROM members; DELETE FROM ablation_skipped;
    DROP TABLE available; DROP TABLE root; DROP TABLE cohort;
    CREATE TABLE campaign_cases(id TEXT PRIMARY KEY,matrix TEXT);
    CREATE TABLE job_resources(case_id INTEGER,attempt INTEGER,job_memory_bytes INTEGER,
      peak_tree_bytes INTEGER,job_oom INTEGER,pool_oom INTEGER,cpu_list TEXT,wall_limit_s INTEGER,
      PRIMARY KEY(case_id,attempt));
    UPDATE metadata SET value="multiple: see campaign_cases" WHERE key IN ("jobs","lowering");'
  printf '%s\n' "$run" > "$dest/extra-mounts.txt"
  while IFS= read -r id; do
    db="$run/cases/$id/matrix/results.sqlite"
    sqlite3 "$dest/results.sqlite" "ATTACH $(q "$db") AS item; BEGIN;
      INSERT INTO campaign_cases VALUES ($(q "$id"),$(q "$db"));
      INSERT INTO members SELECT * FROM item.members;
      INSERT INTO jobs(job_id,source_entry,instance,priority,job_path)
        SELECT job_id,source_entry,instance,priority,job_path FROM item.jobs ORDER BY case_id;
      INSERT INTO ablation_skipped SELECT * FROM item.ablation_skipped;
      COMMIT; DETACH item;"
  done < <(sql "SELECT id FROM cases WHERE phase='generated' ORDER BY ordinal;")
  cp "$run/scripts/adaptive_pool.sh" "$dest/adaptive-source.sh"
  cp "$run/build/consflow_adaptive_pool" "$dest/tools/adaptive-pool"
  printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexport CONSFLOW_ROOT=%q\nexec bash %q %q "$@"\n' \
    "$root" "$dest/adaptive-source.sh" "$dest" > "$dest/launch.sh"
  chmod +x "$dest/launch.sh"
  sha256sum "$dest/runner-source.sh" "$dest/resources.sh" "$dest/engine.sh" "$dest/tools/affinity-exec" > "$dest/runtime.sha256"
  sha256sum "$dest/adaptive-source.sh" "$dest/tools/adaptive-pool" > "$dest/scheduler.sha256"
  sqlite3 "$dest/results.sqlite" 'SELECT count(*)||" distinct measured Jobs" FROM jobs;'
}
entry_index() {
  [[ -f $run/matrix/results.sqlite ]] || { echo 'Prepare the matrix first.' >&2; return 2; }
  [[ $(matrix_sql "SELECT count(*) FROM jobs WHERE status='running';") == 0 ]] || {
    echo 'Pause admission and let active Jobs finish before changing entry scheduling.' >&2; return 2;
  }
  matrix_sql 'CREATE TABLE IF NOT EXISTS entry_jobs(job_id TEXT PRIMARY KEY,entry_id TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS entry_jobs_by_entry ON entry_jobs(entry_id,job_id);
    CREATE TABLE IF NOT EXISTS entry_queue(entry_id TEXT PRIMARY KEY,ordinal INTEGER UNIQUE,reason TEXT);' >/dev/null
  local id db mismatch
  while IFS=$'\t' read -r id db; do
    [[ $id =~ ^[a-z0-9][a-z0-9-]*$ && -f $db ]] || return 2
    mismatch=$(matrix_sql "ATTACH $(q "file:$db?mode=ro") AS item;
      SELECT count(*) FROM item.jobs i JOIN entry_jobs e USING(job_id) WHERE e.entry_id!=$(q "$id");")
    [[ $mismatch == 0 ]] || { echo "A Job belongs to conflicting entries: $id" >&2; return 2; }
    matrix_sql "ATTACH $(q "file:$db?mode=ro") AS item;
      INSERT OR IGNORE INTO entry_jobs SELECT job_id,$(q "$id") FROM item.jobs;" >/dev/null
  done < <(matrix_sql 'SELECT id,matrix FROM campaign_cases ORDER BY id;' | tr '|' '\t')
  [[ $(matrix_sql 'SELECT (SELECT count(*) FROM entry_jobs)=(SELECT count(*) FROM jobs)
    AND NOT EXISTS(SELECT 1 FROM entry_jobs e LEFT JOIN jobs j USING(job_id) WHERE j.job_id IS NULL);') == 1 ]] || {
    echo 'Entry index does not cover exactly the measured Jobs.' >&2; return 2;
  }
  matrix_sql "ATTACH $(q "file:$run/cases.sqlite?mode=ro") AS specs;
    INSERT INTO entry_queue
      WITH progress AS (
        SELECT c.id,c.ordinal,coalesce(sum(j.status='completed'),0) completed,
          coalesce(sum(j.priority=1 AND j.status IN ('pending','running')),0) deepest_open
        FROM specs.cases c LEFT JOIN entry_jobs e ON e.entry_id=c.id
          LEFT JOIN jobs j USING(job_id) GROUP BY c.id,c.ordinal)
      SELECT id,row_number() OVER (ORDER BY
          CASE WHEN completed>0 AND deepest_open=0 THEN 0 WHEN completed>0 THEN 1 ELSE 2 END,ordinal),
        CASE WHEN completed>0 AND deepest_open=0 THEN 'finish-existing-deepest'
             WHEN completed>0 THEN 'continue-started-entry' ELSE 'manifest-order' END
      FROM progress WHERE NOT EXISTS(SELECT 1 FROM entry_queue);
    INSERT OR IGNORE INTO metadata VALUES ('scheduling','entry');
    INSERT OR REPLACE INTO metadata VALUES ('policy',
      CASE WHEN (SELECT value FROM metadata WHERE key='measurement_scope')='primary'
        THEN 'Complete Deepest, All depth and Top per entry; ablation deferred until a user decision'
        ELSE 'One specification entry at a time: Deepest, ablation, remaining below-root checks, Top; completed Jobs reused' END);" >/dev/null
  [[ $(matrix_sql "ATTACH $(q "file:$run/cases.sqlite?mode=ro") AS specs;
    SELECT (SELECT count(*) FROM entry_queue)=(SELECT count(*) FROM specs.cases)
      AND NOT EXISTS(SELECT 1 FROM entry_queue q LEFT JOIN specs.cases c ON c.id=q.entry_id WHERE c.id IS NULL);") == 1 ]] || {
    echo 'Entry order differs from the frozen case list.' >&2; return 2;
  }
}
schedule_main() {
  entry_index
  [[ $(matrix_sql "SELECT count(*) FROM metadata WHERE key='primary_order_version' AND value='1';") == 0 ]] || return 0
  # Order uses only fixed input scope and Job counts, never solver outcomes or
  # measured times. All entries remain in the campaign, including zero-Job ones.
  matrix_sql "ATTACH $(q "file:$run/cases.sqlite?mode=ro") AS specs;
    BEGIN;
    CREATE TABLE IF NOT EXISTS entry_order_before_main AS SELECT * FROM entry_queue;
    DELETE FROM entry_queue;
    INSERT INTO entry_queue
      WITH sizes AS (
        SELECT c.id,c.ordinal,c.scope,
          substr(c.id,1,instr(c.id,'-')-1) design,
          (SELECT count(*) FROM jobs j JOIN entry_jobs e USING(job_id)
           WHERE e.entry_id=c.id AND j.job_id IN
             (SELECT job_id FROM members WHERE arm IN ('local','all-depth','direct'))) n
        FROM specs.cases c),
      bands AS (
        SELECT *,CASE WHEN n=0 THEN 3 WHEN n<=32 THEN 0 WHEN n<=160 THEN 1 ELSE 2 END band
        FROM sizes),
      ranked AS (
        SELECT *,row_number() OVER (PARTITION BY band,design ORDER BY n,ordinal) turn FROM bands)
      SELECT id,row_number() OVER (ORDER BY band,turn,design,ordinal),
        'main-only; fixed Job-count band='||band||'; design turn='||turn||'; main Jobs='||n FROM ranked;
    INSERT OR REPLACE INTO metadata VALUES ('measurement_scope','primary'),
      ('scheduling','primary-entry'),('primary_order_version','1'),
      ('policy','Complete Deepest, All depth and Top per entry; ablation deferred until a user decision');
    COMMIT;" >/dev/null
  event all primary-order 'Small specification files first; designs interleaved within size bands; ablation requires a later decision'
}
sync_results() {
  [[ -f $run/matrix/results.sqlite ]] || return 0
  local mappings id db where=
  [[ -z ${1:-} ]] || where="WHERE id=$(q "$1")"
  mappings=$(sqlite3 -readonly -cmd '.timeout 30000' -separator $'\t' "$run/matrix/results.sqlite" \
    "SELECT id,matrix FROM campaign_cases $where;") || return $?
  [[ -n $mappings ]] || return 0
  while IFS=$'\t' read -r id db; do
    sqlite3 -cmd '.timeout 30000' "$db" "ATTACH $(q "$run/matrix/results.sqlite") AS measured;
      CREATE TABLE IF NOT EXISTS job_resources(case_id INTEGER,attempt INTEGER,job_memory_bytes INTEGER,
        peak_tree_bytes INTEGER,job_oom INTEGER,pool_oom INTEGER,cpu_list TEXT,wall_limit_s INTEGER,
        PRIMARY KEY(case_id,attempt));
      BEGIN;
      UPDATE jobs AS j SET (status,attempt,exclusive,result_path,outcome,verdict,elapsed_s,outer_wall_s,peak_rss_kb,reason)=
       (SELECT status,attempt,exclusive,result_path,outcome,verdict,elapsed_s,outer_wall_s,peak_rss_kb,reason
        FROM measured.jobs m WHERE m.job_id=j.job_id);
      DELETE FROM attempts;
      INSERT INTO attempts SELECT j.case_id,a.attempt,a.started,a.finished,a.result_path,a.outcome,a.verdict,
        a.elapsed_s,a.outer_wall_s,a.peak_rss_kb,a.reason,a.pool_oom
        FROM measured.attempts a JOIN measured.jobs m USING(case_id) JOIN jobs j USING(job_id);
      DELETE FROM job_resources;
      INSERT INTO job_resources SELECT j.case_id,r.attempt,r.job_memory_bytes,r.peak_tree_bytes,
        r.job_oom,r.pool_oom,r.cpu_list,r.wall_limit_s FROM measured.job_resources r
        JOIN measured.jobs m USING(case_id) JOIN jobs j USING(job_id);
      INSERT OR REPLACE INTO metadata SELECT key,value FROM measured.metadata
        WHERE key IN ('max_workers','pool_memory_gib','admission_gib','reserve_gib');
      COMMIT; DETACH measured;" || return $?
  done <<< "$mappings"
}
finish_entry() {
  local id=${1:?entry ID} scope directory filter= completion_phase=finished
  local -a arms
  [[ $(measurement_scope) != primary ]] || filter=$primary_filter
  scope=$(sql "SELECT scope FROM cases WHERE id=$(q "$id");")
  [[ -n $scope ]] || { echo "Unknown specification entry: $id" >&2; return 2; }
  [[ $(matrix_sql "SELECT count(*) FROM jobs WHERE status IN ('pending','running')
    AND job_id IN (SELECT job_id FROM entry_jobs WHERE entry_id=$(q "$id")) $filter;") == 0 ]] || {
    echo "Entry $id still has unmeasured Jobs; its source results are not complete." >&2; return 2;
  }
  sync_results "$id" || return $?
  directory="$run/cases/$id"
  arms=(local all-depth direct); [[ $scope != component ]] || arms=(direct)
  if (
    set -e
    for arm in "${arms[@]}"; do evaluate qualify --run "$directory" --arm "$arm" --refresh || exit $?; done
    if [[ $scope != component ]]; then evaluate replay --run "$directory" || exit $?; fi
    evaluate tables --run "$directory" || exit $?
  ) > "$run/logs/$id.finish.log" 2>&1; then
    if [[ -n $filter && $(matrix_sql "SELECT count(*) FROM jobs WHERE status IN ('pending','running')
      AND job_id IN (SELECT job_id FROM entry_jobs WHERE entry_id=$(q "$id"));") != 0 ]]; then
      completion_phase=main-finished
    fi
    sql "UPDATE cases SET phase=$(q "$completion_phase"),error=NULL WHERE id=$(q "$id");" || return $?
    event "$id" "$completion_phase" 'Selected entry Jobs terminal; source qualification, replay and tables exported' || return $?
    printf '[%s] ENTRY %s %s -> %s/tables\n' "$(date +%T)" "$completion_phase" "$id" "$directory"
  else
    sql "UPDATE cases SET phase='finish-failed',error='qualification/replay/tables failed; see logs' WHERE id=$(q "$id");"
    return 1
  fi
}
finish() {
  entry_index
  local id
  while IFS= read -r id; do finish_entry "$id" || return $?; done \
    < <(sql "SELECT id FROM cases WHERE phase IN ('generated','finish-failed') ORDER BY ordinal;")
}
measure_entry() {
  local id=${1:?entry ID} phase remaining failures rc=0 filter= workers=${WORKERS:-}
  local -a selected=()
  if [[ $(measurement_scope) == primary ]]; then filter=$primary_filter; selected+=(--main-only); fi
  [[ $(matrix_sql "SELECT count(*) FROM entry_queue WHERE entry_id=$(q "$id");") == 1 ]] || {
    echo "Unknown specification entry: $id" >&2; return 2;
  }
  phase=$(sql "SELECT phase FROM cases WHERE id=$(q "$id");")
  remaining=$(matrix_sql "SELECT count(*) FROM jobs WHERE status IN ('pending','running')
    AND job_id IN (SELECT job_id FROM entry_jobs WHERE entry_id=$(q "$id")) $filter;")
  [[ ( $phase != finished && $phase != main-finished ) || $remaining != 0 ]] || return 0
  [[ ! -e $run/PAUSE && ! -e $run/matrix/PAUSE ]] || return 0
  printf '[%s] ENTRY %s (%s unmeasured Jobs)\n' "$(date +%T)" "$id" "$remaining"
  if (( remaining )); then
    if [[ -z $workers ]]; then
      case $id in
        plena-*) workers=6 ;;
        coral-*) workers=12 ;;
        *) workers=4 ;;
      esac
    fi
    matrix run "$run/matrix" --entry "$id" "${selected[@]}" --workers "$workers" --pool-memory-gib 192 --admission-gib 22 --reserve-gib 30 || rc=$?
  fi
  if [[ -e $run/PAUSE || -e $run/matrix/PAUSE ]]; then
    sync_results "$id" || return $?
    return 0
  fi
  if (( rc!=0 )); then
    sync_results "$id" || return $?
    remaining=$(matrix_sql "SELECT count(*) FROM jobs WHERE status IN ('pending','running')
      AND job_id IN (SELECT job_id FROM entry_jobs WHERE entry_id=$(q "$id")) $filter;") || return $?
    failures=$(matrix_sql "SELECT count(*) FROM jobs WHERE (status='infrastructure-failed' OR outcome='error')
      AND job_id IN (SELECT job_id FROM entry_jobs WHERE entry_id=$(q "$id")) $filter;") || return $?
    # The saved runner returns 1 after terminal per-Job errors. Those errors
    # stay errors in every ledger, but do not cancel independent entries.
    # An interrupted queue or any other exit code is still a scheduler failure.
    if (( rc==1 && remaining==0 && failures>0 )); then
      printf '[%s] ENTRY %s: %s failed Jobs recorded; continuing independent work.\n' "$(date +%T)" "$id" "$failures"
    else
      return "$rc"
    fi
  fi
  finish_entry "$id"
}
measure() {
  entry_index
  local id
  while IFS= read -r id; do
    [[ ! -e $run/PAUSE && ! -e $run/matrix/PAUSE ]] || break
    measure_entry "$id" || return $?
  done < <(matrix_sql 'SELECT entry_id FROM entry_queue ORDER BY ordinal;')
}
case $action in
  generate) generate;;
  image) image;;
  matrix) prepare_matrix;;
  entry-index) entry_index;;
  schedule-main) schedule_main;;
  measure) measure;;
  measure-entry) entry_index; measure_entry "${1:?entry ID}";;
  finish-entry) entry_index; finish_entry "${1:?entry ID}";;
  sync) sync_results;;
  finish) finish;;
  run)
    exec 8>"$run/campaign.lock"; flock -n 8
    printf '%s\n' "$$" > "$run/runner.pid"
    # Preserve the original exit status even if delivery itself fails.
    trap 'rc=$?; trap - EXIT; bash "$run/scripts/campaign_exit_notify.sh" "$run" "$rc" || true; exit "$rc"' EXIT
    exec > >(tee -a "$run/workflow.txt") 2>&1
    generate
    [[ ! -e $run/PAUSE ]] || exit 0
    image; prepare_matrix
    [[ ! -e $run/PAUSE ]] || exit 0
    measure;;
  pause) touch "$run/PAUSE"; [[ ! -d $run/matrix ]] || touch "$run/matrix/PAUSE";;
  status)
    sql 'SELECT phase,count(*),sum(assertions) FROM cases GROUP BY phase;'
    [[ ! -f $run/matrix/results.sqlite ]] || sqlite3 -readonly -cmd '.timeout 30000' "$run/matrix/results.sqlite" \
      'SELECT status,coalesce(verdict,outcome,""),count(*) FROM jobs GROUP BY status,verdict,outcome;';;
  *) echo "Unknown action: $action" >&2; exit 2;;
esac
