#!/usr/bin/env bash
# Snapshot completed PLENA measurements and recheck their source conclusions.
# This never starts a solver or changes the running campaign.
set -Eeuo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
study=$root/experiment/plena-refresh-20261028
out=${1:-$study/paper/$(date -u +%Y%m%dT%H%M%SZ)}
out=$(realpath -m -- "$out")
[[ $out == "$study/paper/"* && ! -e $out ]] || { echo 'Use a new directory under the PLENA study/paper/.' >&2; exit 2; }
cd "$root"
q() { local value=${1//\'/\'\'}; printf "'%s'" "$value"; }
mkdir -p "$out/tools"
exec > >(tee "$out/workflow.txt") 2>&1
sqlite3 -cmd '.timeout 30000' "$study/results.sqlite" ".backup '$out/results.sqlite'"
sql() { sqlite3 -cmd '.timeout 30000' "$out/results.sqlite" "$1"; }
date -u --iso-8601=seconds > "$out/snapshot-at.txt"
sql "INSERT INTO metadata VALUES ('snapshot_at',$(q "$(cat "$out/snapshot-at.txt")"));
  CREATE TABLE prior(arm,entry,instance,result_ref,PRIMARY KEY(arm,result_ref));
  CREATE TABLE replacements(arm,old_result,new_result,PRIMARY KEY(arm,old_result));
  CREATE TABLE source_results(design,arm,entry,status,qualification,root_confirmation,
    PRIMARY KEY(design,arm,entry));"
prior=$root/experiment/result-repair-20261026/plena/PLENA_full
for arm in local-replay all-depth; do
  sql "INSERT INTO prior SELECT DISTINCT $(q "$arm"),json_extract(p.value,'$.entry'),
    json_extract(l.value,'$.instance'),json_extract(l.value,'$.result_ref')
    FROM json_each(readfile($(q "$prior/$arm/lift.json")),'$.properties') p,
         json_each(p.value,'$.arms[0].source.landings') l
    WHERE json_extract(l.value,'$.instance') LIKE 'plena_spec.u_plena.%';"
done
# Reuse a new All depth measurement for an existing replay placement only
# when its complete saved Job matches, apart from the declared budgets/id.
normalize='del(.job_id,.engine.timeout_s,.engine.memory_gb) | .engine.ladder |= map(.[3]=null)'
while IFS=$'\t' read -r arm old_result new_result job; do
  old_job=${old_result%/result.json}/request.json
  if cmp -s <(jq -S "$normalize" "$old_job") <(jq -S "$normalize" "$job"); then
    sql "INSERT INTO replacements VALUES ($(q "$arm"),$(q "$old_result"),$(q "$new_result"));"
  else
    echo "Cannot replace a different saved Job: $arm $old_result" >&2
    exit 2
  fi
done < <(sql "SELECT p.arm||char(9)||p.result_ref||char(9)||j.result_path||char(9)||j.job_path
  FROM prior p JOIN members m ON m.arm='all-depth' AND m.source_entry=p.entry AND m.instance=p.instance
  JOIN jobs j USING(job_id) WHERE j.status='completed' ORDER BY p.arm,p.result_ref;")
for arm in local-replay all-depth direct; do
  mkdir -p "$out/$arm"
  if [[ $arm == direct ]]; then
    query="SELECT result_path path FROM members m JOIN jobs j USING(job_id) WHERE m.arm='direct' AND j.status='completed'"
  else
    query="SELECT DISTINCT coalesce(r.new_result,p.result_ref) path FROM prior p LEFT JOIN replacements r
      ON r.arm=p.arm AND r.old_result=p.result_ref WHERE p.arm=$(q "$arm")"
  fi
  sqlite3 -json "$out/results.sqlite" "$query ORDER BY path;" > "$out/$arm/inputs.json"
done
cp --reflink=auto "$root/experiment/isca-20261014-01/context-databases/PLENA_full/full/consflow.sqlite" "$out/context.sqlite"
trap 'rm -f -- "$out/context.sqlite" "$out/context.sqlite-wal" "$out/context.sqlite-shm"' EXIT
for tool in consflow_qualify consflow_root_readback veval; do cp -- "$root/build/$tool" "$out/tools/$tool"; done
sha256sum "$out/tools/"* > "$out/tools.sha256"
export CONSFLOW_PATH_MAP=$root/experiment/isca-20261014-01/paths.tsv
log=$(jq -r '.run.log' "$prior/local-replay/lift.json")
for arm in local-replay all-depth direct; do
  engine_arm=$arm; [[ $arm != local-replay ]] || engine_arm=local
  echo "Checking saved $arm results: $(jq length "$out/$arm/inputs.json")"
  "$out/tools/consflow_qualify" --database "$out/context.sqlite" --log "$log" \
    --inputs "$out/$arm/inputs.json" --out "$out/$arm/lift.json" \
    --arm "$engine_arm" --role workflow --source-frontend "$out/tools/veval" \
    --qualification-budget-s 0 --qualification-read-cap-s 0 --memory-gb 0 \
    > "$out/$arm/stdout.txt" 2> "$out/$arm/stderr.txt"
  jq -e '.reason==null and all(.stages[]; .reason==null)' "$out/$arm/lift.json.qualification.json" >/dev/null
  sql "INSERT INTO source_results(design,arm,entry,status,qualification)
    SELECT 'PLENA_full',$(q "$arm"),json_extract(p.value,'$.entry'),
      CASE WHEN $(q "$arm")='direct' AND NOT EXISTS
        (SELECT 1 FROM members m JOIN jobs j USING(job_id) WHERE m.arm='direct'
         AND m.source_entry=json_extract(p.value,'$.entry') AND j.status='completed')
        THEN 'not-run' ELSE json_extract(p.value,'$.arms[0].source.status') END,
      $(q "$out/$arm/lift.json")
    FROM json_each(readfile($(q "$out/$arm/lift.json")),'$.properties') p
    WHERE json_extract(p.value,'$.entry') IN (SELECT source_entry FROM members WHERE arm='direct');
    INSERT INTO source_results(design,arm,entry,status,qualification)
    SELECT 'PLENA_full',$(q "$arm"),m.source_entry,'not-run',$(q "$out/$arm/lift.json")
    FROM members m JOIN jobs j USING(job_id)
    WHERE $(q "$arm")='direct' AND m.arm='direct' AND j.status!='completed'
      AND NOT EXISTS(SELECT 1 FROM source_results s WHERE s.arm='direct' AND s.entry=m.source_entry);"
done
# Root refutations confirm violations of the same source; root proofs never
# create Deepest/All depth proofs or enter their below-top proof dependencies.
sql "UPDATE source_results AS local SET status='refuted',root_confirmation=(SELECT qualification
    FROM source_results top WHERE top.arm='direct' AND top.entry=local.entry AND top.status='refuted')
  WHERE local.arm!='direct' AND local.status='refuted-below' AND EXISTS
    (SELECT 1 FROM source_results top WHERE top.arm='direct' AND top.entry=local.entry AND top.status='refuted');
  CREATE TABLE confirmation_gaps AS SELECT json_extract(p.value,'$.entry') entry,
    json_extract(l.value,'$.result_ref') result_path,
    json_extract(l.value,'$.root_context.reasons') reasons
    FROM json_each(readfile($(q "$out/direct/lift.json")),'$.properties') p,
         json_each(p.value,'$.arms[0].source.landings') l
    WHERE json_extract(p.value,'$.arms[0].source.status')='refuted-below';
  CREATE VIEW source_conclusions AS SELECT arm,count(*) total,sum(status='verified') verified,
    sum(status='refuted') refuted,sum(status='refuted-below') refuted_below,
    sum(status='unknown') unknown,sum(status='not-run') not_run FROM source_results GROUP BY arm;"
[[ $(sql "SELECT count(*) FROM source_results;") == 318 ]]
[[ $(sql "SELECT count(*) FROM source_results WHERE status NOT IN ('verified','refuted','refuted-below','unknown','not-run');") == 0 ]]
[[ $(sql "SELECT count(*) FROM source_results l JOIN source_results t USING(entry) WHERE l.arm!='direct' AND t.arm='direct' AND ((l.status='verified' AND t.status='refuted') OR (l.status='refuted' AND t.status='verified'));") == 0 ]]
for name in source_results source_conclusions; do
  sqlite3 -header -csv "$out/results.sqlite" "SELECT * FROM $name;" > "$out/$name.csv"
done
sql 'SELECT * FROM source_conclusions;'
printf '%s\n' "${out#"$root/experiment/"}/results.sqlite" > "$study/paper-current.txt.tmp"
mv -- "$study/paper-current.txt.tmp" "$study/paper-current.txt"
echo "Paper snapshot ready: $out"
