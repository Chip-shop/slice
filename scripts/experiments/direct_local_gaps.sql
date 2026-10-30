-- Run from the repository root into a new SQLite file. No solver is called.
.bail on
ATTACH DATABASE 'file:experiment/result-repair-20261026/recount/results.sqlite?mode=ro' AS historical;
ATTACH DATABASE 'file:experiment/supplement-accounting-20261026/current/results.sqlite?mode=ro' AS current;
ATTACH DATABASE 'file:experiment/isca-20261014-01/supplements/coral-local-3600-20261026/results.sqlite?mode=ro' AS extension8;
ATTACH DATABASE 'file:experiment/isca-20261014-01/supplements/coral-remaining21-20261026/results.sqlite?mode=ro' AS extension21;
ATTACH DATABASE 'file:experiment/isca-20261014-01/context-databases/tiny-tpu/full/consflow.sqlite?mode=ro' AS tiny_lowering;
BEGIN;
CREATE TABLE comparison AS
SELECT p.design,p.source_entry,p.local_instance,p.local_depth,
       p.local_raw AS old_local_raw,p.local_check_s AS old_local_s,p.local_budget_s AS old_local_budget_s,
       coalesce(b.verdict,a.verdict,p.local_raw) AS current_local_raw,
       coalesce(b.elapsed_s,a.elapsed_s,p.local_check_s) AS current_local_s,
       CASE WHEN a.source_entry IS NOT NULL OR b.source_entry IS NOT NULL THEN 3600 ELSE p.local_budget_s END AS current_local_budget_s,
       coalesce(b.result_path,a.result_path,p.local_result) AS current_local_result,
       coalesce(b.action,a.action,'original-local-run') AS local_evidence,
       p.direct_raw,p.direct_check_s AS direct_s,p.direct_budget_s,p.direct_result,
       l.status AS local_replay_source,d.status AS direct_source,p.all_depth_source,
       l.qualification AS local_qualification
FROM historical.local_direct p
JOIN current.source_results l ON l.design=p.design AND l.entry=p.source_entry AND l.arm='local-replay'
JOIN current.source_results d ON d.design=p.design AND d.entry=p.source_entry AND d.arm='direct'
LEFT JOIN extension8.cases a ON a.source_entry=p.source_entry
LEFT JOIN extension21.cases b ON b.source_entry=p.source_entry;
CREATE UNIQUE INDEX pair_identity ON comparison(design,source_entry);
CREATE VIEW current_raw_direct_only AS SELECT * FROM comparison
WHERE direct_raw IN ('proved','refuted') AND current_local_raw NOT IN ('proved','refuted');
CREATE VIEW current_source_direct_only AS SELECT * FROM comparison
WHERE direct_source IN ('verified','refuted') AND local_replay_source NOT IN ('verified','refuted');
CREATE VIEW historical_coral_gaps AS
SELECT source_entry,local_instance,old_local_raw,old_local_s,old_local_budget_s,
       direct_raw,direct_s,direct_budget_s,current_local_raw,current_local_s,
       current_local_budget_s,local_evidence,current_local_result,direct_result
FROM comparison WHERE design='coral-npu' AND direct_raw IN ('proved','refuted')
AND old_local_raw NOT IN ('proved','refuted');
CREATE TEMP TABLE tiny_nodes AS
SELECT json_extract(n.value,'$.proof_id') proof_id,json_extract(n.value,'$.source') source_entry,
       json_extract(n.value,'$.instance') instance,json_extract(n.value,'$.d2.eligible') eligible,
       json_extract(n.value,'$.d2.tier') tier,n.value data
FROM (SELECT DISTINCT local_qualification FROM comparison WHERE design='tiny-tpu') q,
json_each(readfile(q.local_qualification),'$.proof_nodes') n;
CREATE TABLE tiny_dependencies AS
SELECT n.source_entry,n.instance,n.eligible,n.tier,s.source_entry AS supporting_source,
       s.instance AS supporting_instance,s.eligible AS supporting_eligible,s.tier AS supporting_tier
FROM tiny_nodes n,json_each(n.data,'$.d2.support') dep
JOIN tiny_nodes s ON s.proof_id=dep.value
WHERE n.source_entry IN (SELECT source_entry FROM current_source_direct_only WHERE design='tiny-tpu');
CREATE TABLE tiny_owner_sites AS
SELECT s.entry AS premise,s.consumer,s.instance AS required_proof_site,
       n.eligible AS local_proof_eligible,n.tier AS local_proof_tier
FROM tiny_lowering.discharge_sites s LEFT JOIN tiny_nodes n
ON n.source_entry=s.entry AND n.instance=s.instance
WHERE s.entry IN (SELECT DISTINCT supporting_source FROM tiny_dependencies);
CREATE VIEW summary AS
SELECT design,count(*) paired_sources,
 sum(direct_raw IN ('proved','refuted') AND old_local_raw NOT IN ('proved','refuted')) historical_raw_direct_only,
 sum(direct_raw IN ('proved','refuted') AND current_local_raw NOT IN ('proved','refuted')) current_raw_direct_only,
 sum(direct_source IN ('verified','refuted') AND local_replay_source NOT IN ('verified','refuted')) current_source_direct_only
FROM comparison GROUP BY design;
COMMIT;
