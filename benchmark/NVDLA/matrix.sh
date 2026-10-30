#!/usr/bin/env bash
# Prepare native Jobs for the existing HWMCC container scheduler.
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd -- "$here/../.." && pwd)
study=$(realpath -- "${1:-$root/experiment/nvdla-20261029}")
[[ $study == "$root/experiment/"* ]] || exit 2
matrix=$study/matrix
[[ ! -e $matrix && -s $study/image/image.id && -f $study/full/jobs.completed && -f $study/isolation/jobs.completed ]] || {
    echo 'Complete preparation/image first; use a fresh matrix directory.' >&2; exit 2;
}
source "$root/scripts/experiments/resources.sh"
mkdir -p "$matrix"/{jobs,work,tmp,tools}
q() { local s=${1//\'/\'\'}; printf "'%s'" "$s"; }
sql() { sqlite3 -cmd '.timeout 30000' "$matrix/results.sqlite" "$1"; }
image=$(cat "$study/image/image.id")
cp "$root/scripts/experiments/rerun_plena.sh" "$matrix/runner-source.sh"
cp "$root/scripts/experiments/resources.sh" "$matrix/resources.sh"
build_affinity_exec "$root" "$matrix/tools/affinity-exec"
printf '%s\n' "$study/inputs" "$study/full" "$study/isolation" > "$matrix/extra-mounts.txt"
printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexport CONSFLOW_BUILD_DIR=%q\nexec %q run --job "$1" --out "$2" --cleanup-margin 10\n' \
    "$study/build" "$study/build/consflow_engine" > "$matrix/engine.sh"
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
 INSERT INTO metadata VALUES ('image',$(q "$image")),('resource_policy','hwmcc-2025'),
   ('source_run',$(q "$study")),('timeout_s','$HWMCC_WALL_S'),
   ('job_memory_bytes','$HWMCC_MEMORY_BYTES'),('job_physical_cores','$HWMCC_PHYSICAL_CORES'),
   ('max_workers','2'),('pool_memory_gib','192'),('admission_gib','44'),('reserve_gib','30'),
   ('method','smtbmc-multiclock'),('solver','boolector'),
   ('policy','Deepest, ablation, all below-top placements, matched Top; identical Jobs shared');
 ATTACH $(q "$study/full/log/consflow.sqlite") AS lowering;
 CREATE TABLE available AS SELECT json_extract(j.value,'$.source_entry') source_entry,
   json_extract(j.value,'$.instance') instance,json_extract(j.value,'$.job_id') job_id,i.depth,
   $(q "$study/full/jobs/")||json_extract(j.value,'$.file') job_path
   FROM json_each(readfile($(q "$study/full/jobs/index.json")),'$.jobs') j
   JOIN lowering.instances i ON i.instance=json_extract(j.value,'$.instance');
 CREATE TABLE cohort AS SELECT DISTINCT source_entry FROM available WHERE instance!='nvdla_spec.u_dut';
 INSERT INTO members(arm,source_entry,instance,priority,source_job,job_id)
   SELECT 'local',source_entry,instance,1,job_path,job_id FROM
   (SELECT a.*,row_number() OVER (PARTITION BY source_entry ORDER BY depth DESC,instance) pick
    FROM available a JOIN cohort USING(source_entry)) WHERE pick=1;
 INSERT INTO members(arm,source_entry,instance,priority,source_job,job_id)
   SELECT 'all-depth',source_entry,instance,3,job_path,job_id FROM available JOIN cohort USING(source_entry)
   WHERE instance!='nvdla_spec.u_dut';
 INSERT INTO members(arm,source_entry,instance,priority,source_job,job_id)
   SELECT 'direct',source_entry,instance,4,job_path,job_id FROM available JOIN cohort USING(source_entry)
   WHERE instance='nvdla_spec.u_dut';" >/dev/null
[[ $(sql "SELECT count(*) FROM members WHERE arm='local';") == $(sql "SELECT count(*) FROM members WHERE arm='direct';") ]] || {
    echo 'A propagated property lacks its matched Top Job.' >&2; exit 2;
}
shape='{target,setup,frontend,inputs:[.inputs[]|select(.role!="product")],premises:[.premises[]|select(.kind!="transported-assume")]}'
while IFS=$'\t' read -r source instance full; do
    iso=$(jq -r --arg s "$source" --arg i "$instance" '.jobs[]|select(.source_entry==$s and .instance==$i)|.file' "$study/isolation/jobs/index.json")
    if [[ -n $iso && $(jq '[.premises[]|select(.kind=="transported-assume")]|length' "$full") != 0 ]] &&
       cmp -s <(jq -cS "$shape" "$full") <(jq -cS "$shape" "$study/isolation/jobs/$iso") &&
       [[ $(jq '[.premises[]|select(.kind=="transported-assume")]|length' "$study/isolation/jobs/$iso") == 0 ]]; then
        id=$(jq -r .job_id "$study/isolation/jobs/$iso")
        sql "INSERT INTO members VALUES ('ablation',$(q "$source"),$(q "$instance"),2,NULL,$(q "$study/isolation/jobs/$iso"),$(q "$id"));"
    else
        sql "INSERT INTO ablation_skipped VALUES ($(q "$source"),$(q "$instance"),'no matched nonempty propagated-assumption pair');"
    fi
done < <(sql "SELECT source_entry||char(9)||instance||char(9)||source_job FROM members WHERE arm='local' ORDER BY source_entry;")
sql "INSERT INTO jobs(job_id,source_entry,instance,priority,job_path)
 SELECT job_id,source_entry,instance,min(priority),min(source_job) FROM members GROUP BY job_id
 ORDER BY min(priority),source_entry,instance;"
printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexport CONSFLOW_ROOT=%q\nexec bash %q run %q "$@"\n' \
    "$root" "$matrix/runner-source.sh" "$matrix" > "$matrix/launch.sh"
chmod +x "$matrix/launch.sh"
sha256sum "$matrix/runner-source.sh" "$matrix/resources.sh" "$matrix/engine.sh" "$matrix/tools/affinity-exec" > "$matrix/runtime.sha256"
sql 'SELECT arm,count(*) FROM members GROUP BY priority; SELECT count(*) AS distinct_jobs FROM jobs;'
printf 'Prepared, not started. Launch: %s\n' "$matrix/launch.sh"
