#!/usr/bin/env bash
# One documented CSC property at all three actual hierarchy placements.
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd -- "$here/../.." && pwd)
action=${1:?generate|prepare|run|report, or top-generate|top-prepare|top-run|top-report}
study=$(realpath -- "${2:-$root/experiment/nvdla-20261029}")
[[ $study == "$root/experiment/"* ]] || exit 2
example=$study/example
inputs=$example/inputs
spec=$inputs/spec.sv
top=nvdla_csc_example
source_clock=nvdla_core_clk
product_clock=nvdla_core_clk
product_selection=()
expected_jobs=3
scope='CSC subsystem example, one property'
filter=()
job_selection=()
if [[ $action == top-* ]]; then
  action=${action#top-}
  target_property=${3:-csc_bank0_configuration_locked}
  [[ $target_property =~ ^[A-Za-z_][A-Za-z_0-9]*$ ]] || exit 2
  example=$study/top-example
  [[ $target_property == csc_bank0_configuration_locked ]] || example=$study/top-$target_property
  inputs=$study/inputs
  spec=$inputs/nvdla_spec.sv
  top=nvdla_spec
  source_clock=clk
  product_clock=dla_core_clk
  product_selection=(--product-instance "$top.u_dut")
  expected_jobs=1
  scope='NV_nvdla complete nv_full chip, one property at the top'
  grep -qE "^[[:space:]]*$target_property:[[:space:]]*assert property" "$spec"
  filter=(--property "$target_property")
  # --property also filters assumptions. Preserve every original premise,
  # including the chip's initial reset contract, when selecting one target.
  while read -r label; do filter+=(--property "$label"); done < <(
    awk '/^[[:space:]]*[A-Za-z_][A-Za-z_0-9]*:[[:space:]]*assume property/ {sub(/:$/, "", $1); print $1}' "$spec")
  job_selection=(--instance "$top.u_dut")
fi
checks=$example/checks
q() { local s=${1//\'/\'\'}; printf "'%s'" "$s"; }
case $action in
generate)
  build=$study/build
  export CONSFLOW_BUILD_DIR=$build
  export PATH="${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}:$HOME/.local/bin:$PATH"
  [[ ! -e $example/products && ! -e $example/jobs ]] || { echo 'Use a fresh example generation directory.' >&2; exit 2; }
  mkdir -p "$example"
  [[ -f $spec && -f $inputs/design.v ]] || bash "$here/rtl/extract_csc.sh" "$study"
  printf 'symeval = false\nenvironment_profile = "full"\n' > "$example/generation.toml"
  /usr/bin/time -v -o "$example/generation.time" "$build/veval" transport \
    "$spec" "$inputs/design.v" --top "$top" "${filter[@]}" \
    --clock "$product_clock" "${product_selection[@]}" --out "$example/products" --log "$example/log" \
    --config "$example/generation.toml" --generation-profile "$example/generation-phases.jsonl" \
    > /dev/null 2> "$example/generation.log"
  if [[ $expected_jobs == 1 ]]; then
    # Reproduce physical source-platform connections, including constants
    # between clock samples. Sampled assumptions alone do not fix these pins.
    product=$example/products/NV_nvdla_spec.sv
    cp "$product" "$example/generator-product.sv"
    bash "$here/rtl/bind_top_platform.sh" "$spec" "$product" > "$example/platform-bindings.txt"
  fi
  "$build/consflow_jobs" --out "$example/products" --log "$example/log" --jobs "$example/jobs" \
    --design "$inputs/design.v" --whole-design "$top.u_dut" --whole-design-policy keep "${job_selection[@]}" \
    --engine sby --method smtbmc-multiclock --solver boolector --timeout 3600 --no-memory-limit \
    --ladder '[["prove_d5","prove",5,null],["prove_d10","prove",10,null],["prove_d20","prove",20,null]]' \
    > "$example/jobs-generation.txt"
  touch "$example/generation.completed"
  ;;
prepare)
  [[ ! -e $checks && -f $example/jobs/index.json && -f $example/image/image.id ]] || exit 2
  source "$root/scripts/experiments/resources.sh"
  mkdir -p "$checks"/{tools,work,tmp}
  cp "$root/scripts/experiments/rerun_plena.sh" "$checks/runner-source.sh"
  cp "$root/scripts/experiments/resources.sh" "$checks/resources.sh"
  build_affinity_exec "$root" "$checks/tools/affinity-exec"
  printf '%s\n' "$inputs" "$example/products" "$example/jobs" "$example/log" > "$checks/extra-mounts.txt"
  printf '#!/usr/bin/env bash\nset -Eeuo pipefail\nexec %q run --job "$1" --out "$2" --cleanup-margin 10\n' "$study/build/consflow_engine" > "$checks/engine.sh"
  sqlite3 "$checks/results.sqlite" <<SQL
PRAGMA journal_mode=WAL;
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE members(arm,source_entry,instance,priority INTEGER,old_result,source_job,job_id);
CREATE TABLE jobs(case_id INTEGER PRIMARY KEY,job_id TEXT UNIQUE,source_entry,instance,priority INTEGER,job_path,
 status TEXT DEFAULT 'pending',attempt INTEGER DEFAULT 0,exclusive INTEGER DEFAULT 0,result_path,outcome,verdict,
 elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason);
CREATE TABLE attempts(case_id INTEGER,attempt INTEGER,started,finished,result_path,outcome,verdict,
 elapsed_s REAL,outer_wall_s REAL,peak_rss_kb INTEGER,reason,pool_oom INTEGER,PRIMARY KEY(case_id,attempt));
CREATE TABLE pool(started,finished,peak_bytes INTEGER,status);
CREATE TABLE samples(elapsed_s REAL,memory_bytes INTEGER,swap_bytes INTEGER,active_workers INTEGER,oom_kill INTEGER);
INSERT INTO metadata VALUES ('resource_policy','hwmcc-2025'),('max_workers','1'),('timeout_s','$HWMCC_WALL_S'),
 ('job_memory_bytes','$HWMCC_MEMORY_BYTES'),('job_physical_cores','$HWMCC_PHYSICAL_CORES'),
 ('pool_memory_gib','192'),('admission_gib','8'),('reserve_gib','30'),
 ('image',$(q "$(cat "$example/image/image.id")")),('scope',$(q "$scope")),
 ('method','smtbmc-multiclock'),('solver','boolector');
ATTACH $(q "$example/log/consflow.sqlite") AS lowering;
INSERT INTO jobs(job_id,source_entry,instance,priority,job_path)
 SELECT json_extract(j.value,'$.job_id'),json_extract(j.value,'$.source_entry'),i.instance,4-i.depth,
 $(q "$example/jobs/")||json_extract(j.value,'$.file')
 FROM json_each(readfile($(q "$example/jobs/index.json")),'$.jobs') j
 JOIN lowering.instances i ON i.instance=json_extract(j.value,'$.instance') ORDER BY i.depth DESC;
INSERT INTO members SELECT CASE priority WHEN 1 THEN 'deepest' WHEN 2 THEN 'intermediate' ELSE 'top' END,
 source_entry,instance,priority,NULL,job_path,job_id FROM jobs;
SQL
  [[ $(sqlite3 "$checks/results.sqlite" 'SELECT count(*) FROM jobs;') == "$expected_jobs" ]]
  [[ $(sqlite3 "$checks/results.sqlite" 'SELECT count(DISTINCT source_entry) FROM jobs;') == 1 ]]
  # Every selected local clock must be the source clock through actual port
  # ties. A similarly named but independent input does not establish this.
  sqlite3 -header -column "$example/log/consflow.sqlite" <<SQL > "$checks/clock-bindings.txt"
WITH RECURSIVE jobs AS (
 SELECT json_extract(readfile($(q "$example/jobs/")||json_extract(j.value,'$.file')),'$.target.instance') AS instance,
 json_extract(readfile($(q "$example/jobs/")||json_extract(j.value,'$.file')),'$.setup.clock') AS clock
 FROM json_each(readfile($(q "$example/jobs/index.json")),'$.jobs') j
), route(instance,clock,signal) AS (
 SELECT instance,clock,instance||'.'||clock FROM jobs
 UNION SELECT r.instance,r.clock,b.parent_expr FROM route r
 JOIN source_bindings b ON b.port=r.signal
 WHERE b.kind='whole' AND b.parent_expr NOT GLOB '*[^A-Za-z_0-9.]*'
)
SELECT j.instance,j.clock,EXISTS(SELECT 1 FROM route r
 WHERE r.instance=j.instance AND r.clock=j.clock AND r.signal=$(q "$top.$source_clock")) AS connected_to_source FROM jobs j;
SQL
  [[ $(awk 'NR>2 && $NF==1 {n++} END {print n+0}' "$checks/clock-bindings.txt") == "$expected_jobs" ]] || {
    cat "$checks/clock-bindings.txt" >&2; echo 'Clock binding check failed.' >&2; exit 2;
  }
  sha256sum "$checks/runner-source.sh" "$checks/resources.sh" "$checks/engine.sh" > "$checks/runtime.sha256"
  ;;
run|report)
  CONSFLOW_ROOT="$root" bash "$checks/runner-source.sh" "$action" "$checks"
  ;;
*) exit 2;;
esac
