#!/usr/bin/env bash
# Prepare the newer PLENA matrix; reuse the measured frozen backend/scheduler.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
study=$(realpath -m -- "${1:?new directory under experiment/}")
generation=$(realpath -- "${2:-$root/experiment/plena-lowering-20261028}")
[[ $study == "$root/experiment/"* && ! -e $study ]] || exit 2
[[ $(sqlite3 -readonly "$generation/results.sqlite" "SELECT status FROM stages WHERE name='lowering';") == completed ]]
prior=$root/experiment/plena-refresh-20261028
image=sha256:94d4e3288b177c28fca6af93814132d7d2c878e711e65f79f0d6dcb30a3e786f
engine=(podman --root "$root/experiment/container-store" --runroot "$root/experiment/container-runroot")
q() { local value=${1//\'/\'\'}; printf "'%s'" "$value"; }
sql() { sqlite3 -cmd '.timeout 30000' "$study/results.sqlite" "$1"; }
source "$root/scripts/experiments/resources.sh"
mkdir -p "$study"/{jobs,work,tmp,tools,full-jobs,isolation/products,isolation/log,isolation/jobs}
exec > >(tee "$study/prepare.txt") 2>&1
cp -- "$root/build/consflow_jobs" "$study/tools/consflow_jobs"
cp -- "$prior/sby_engine.py" "$prior/retention.py" "$study/"
cp -- "$root/scripts/experiments/rerun_plena.sh" "$study/runner-source.sh"
cp -- "$root/scripts/experiments/resources.sh" "$study/resources.sh"
build_affinity_exec "$root" "$study/tools/affinity-exec"
cp -- "${BASH_SOURCE[0]}" "$study/prepare-source.sh"
sed "s|$prior/tmp|$study/tmp|" "$prior/engine.env" | grep -v '^export CONSFLOW_PATH_MAP=' > "$study/engine.env"
cp -- "$prior/engine.sh" "$study/engine.sh"
printf '%s\n' "$generation" > "$study/extra-mounts.txt"
git -C "$root" rev-parse HEAD > "$study/source-commit.txt"
sha256sum "$study/tools/consflow_jobs" "$study/sby_engine.py" "$study/retention.py" "$study/runner-source.sh" "$study/resources.sh" "$study/tools/affinity-exec" > "$study/runtime.sha256"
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
 INSERT INTO metadata VALUES ('source_run',$(q "$generation")),('image',$(q "$image")),
   ('upstream_commit','0cb63778d71e94be7ba58a5d567c062bfc4d437e'),('max_workers','4'),
   ('resource_policy','hwmcc-2025'),('timeout_s','$HWMCC_WALL_S'),
   ('job_memory_bytes','$HWMCC_MEMORY_BYTES'),('job_physical_cores','$HWMCC_PHYSICAL_CORES'),
   ('pool_memory_gib','192'),('admission_gib','22'),('reserve_gib','30'),
   ('policy','new RTL; all below-top instances; shared identical Jobs; original source cohort; Top last');" >/dev/null

# Same source inputs and solver ladder as full generation and the old matrix.
args=(--design "$generation/netlist/tl_pkg.sv" --design "$generation/netlist/design.v")
for directory in "$generation/rtl/compat" "$generation/rtl/src/definitions" "$generation/rtl/src/memory/HBM/TileLink_Lib"; do
  args+=(--include "$directory")
  while IFS= read -r file; do args+=(--include-file "$file"); done < <(find "$directory" -type f | LC_ALL=C sort)
done
args+=(--whole-design plena_spec.u_plena --whole-design-policy keep --engine sby --method smtbmc
       --solver boolector --timeout "$HWMCC_WALL_S" --no-memory-limit
       --ladder '[["prove_d5","prove",5,null],["prove_d10","prove",10,null],["prove_d20","prove",20,null]]')
"$study/tools/consflow_jobs" --out "$generation/products" --log "$generation/log" --jobs "$study/full-jobs" "${args[@]}"

# Generate the isolation profile independently; never just erase a Job premise
# while leaving the original assumption compiled into its product.
sed 's/environment_profile = "full"/environment_profile = "isolation"/' "$generation/generation.toml" > "$study/isolation/generation.toml"
grep -q 'environment_profile = "isolation"' "$study/isolation/generation.toml"
printf '[%s] Preparing isolation products\n' "$(date --iso-8601=seconds)"
"${engine[@]}" run --rm --name "$(basename -- "$study")-prepare" --read-only --network=none \
  --security-opt=label=disable --userns=keep-id --user "$(id -u):$(id -g)" \
  --pids-limit=-1 --memory=192g --memory-swap=192g --tmpfs /tmp:rw,size=64m,mode=1777 \
  --mount "type=bind,src=$study,dst=$study,rw" --mount "type=bind,src=$generation,dst=$generation,ro" \
  -e "STUDY=$study" -e "GENERATION=$generation" -e "TMPDIR=$study/tmp" "$image" /usr/bin/bash -c '
    set -Eeuo pipefail
    cd "$GENERATION"
    /usr/bin/time -v -o "$STUDY/isolation/resources.txt" \
      /home/magna/Projects/research/veval/experiment/lean-20261014/build/veval transport \
      netlist/tl_pkg.sv spec/plena_spec.sv netlist/design.v --top plena_spec \
      --out "$STUDY/isolation/products" --log "$STUDY/isolation/log" --config "$STUDY/isolation/generation.toml" \
      -I "$GENERATION/rtl/compat" -I "$GENERATION/rtl/src/definitions" -I "$GENERATION/rtl/src/memory/HBM/TileLink_Lib" \
      > "$STUDY/isolation/generation.txt" 2>&1
  '
"$study/tools/consflow_jobs" --out "$study/isolation/products" --log "$study/isolation/log" --jobs "$study/isolation/jobs" "${args[@]}"

sqlite3 "$study/results.sqlite" <<SQL
.mode csv
.import "$generation/audit/sources.csv" placements
SQL
sql "CREATE TABLE cohort AS SELECT * FROM placements WHERE new_depth>0;
 CREATE TABLE available AS SELECT json_extract(value,'$.source_entry') source_entry,
   json_extract(value,'$.instance') instance,json_extract(value,'$.job_id') job_id,
   $(q "$study/full-jobs/")||json_extract(value,'$.file') job_path
   FROM json_each(readfile($(q "$study/full-jobs/index.json")),'$.jobs');
 INSERT INTO members(arm,source_entry,instance,priority,source_job,job_id)
   SELECT 'local',a.source_entry,a.instance,1,a.job_path,a.job_id FROM available a JOIN cohort c
   ON a.source_entry=c.source_entry AND a.instance=c.new_deepest;
 INSERT INTO members(arm,source_entry,instance,priority,source_job,job_id)
   SELECT 'all-depth',a.source_entry,a.instance,3,a.job_path,a.job_id FROM available a JOIN cohort c USING(source_entry)
   WHERE a.instance!='plena_spec.u_plena';
 INSERT INTO members(arm,source_entry,instance,priority,source_job,job_id)
   SELECT 'direct',a.source_entry,a.instance,4,a.job_path,a.job_id FROM available a JOIN cohort c USING(source_entry)
   WHERE a.instance='plena_spec.u_plena';"
[[ $(sql 'SELECT count(*) FROM cohort;') == 106 ]]
[[ $(sql "SELECT group_concat(n,',') FROM (SELECT count(*) n FROM members GROUP BY priority ORDER BY priority);") == 106,196,106 ]]

pair_shape='{target,setup,frontend,inputs:[.inputs[]|select(.role!="product")],premises:[.premises[]|select(.kind!="transported-assume")]}'
while IFS=$'\t' read -r source instance full; do
  iso=$(jq -r --arg s "$source" --arg i "$instance" '.jobs[]|select(.source_entry==$s and .instance==$i)|.file' "$study/isolation/jobs/index.json")
  if [[ -n $iso && $(jq '[.premises[]|select(.kind=="transported-assume")]|length' "$full") != 0 ]] &&
     cmp -s <(jq -cS "$pair_shape" "$full") <(jq -cS "$pair_shape" "$study/isolation/jobs/$iso") &&
     [[ $(jq '[.premises[]|select(.kind=="transported-assume")]|length' "$study/isolation/jobs/$iso") == 0 ]]; then
    id=$(jq -r .job_id "$study/isolation/jobs/$iso")
    sql "INSERT INTO members VALUES ('ablation',$(q "$source"),$(q "$instance"),2,NULL,$(q "$study/isolation/jobs/$iso"),$(q "$id"));"
  else
    sql "INSERT INTO ablation_skipped VALUES ($(q "$source"),$(q "$instance"),'no matched nonempty propagated-assumption pair');"
  fi
done < <(sql "SELECT source_entry||char(9)||instance||char(9)||source_job FROM members WHERE arm='local' ORDER BY source_entry;")
sql "INSERT INTO jobs(job_id,source_entry,instance,priority,job_path)
 SELECT job_id,source_entry,instance,min(priority),min(source_job) FROM members GROUP BY job_id ORDER BY min(priority),source_entry,instance;
 INSERT INTO metadata VALUES ('prepared_at',$(q "$(date --iso-8601=seconds)"));"
sql 'SELECT arm,count(*) FROM members GROUP BY priority; SELECT count(*) AS unique_checks FROM jobs;'
printf 'Prepared. Run: bash %q run %q\n' "$study/runner-source.sh" "$study"
