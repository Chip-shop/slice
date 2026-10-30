.bail on
PRAGMA journal_mode=DELETE;
BEGIN;
CREATE TABLE metadata AS SELECT json(readfile('inputs.json')) AS inputs;
CREATE TABLE raw AS
SELECT json_extract(r.value,'$.design') design, json_extract(r.value,'$.arm') arm,
       json_extract(r.value,'$.source_entry') entry, json_extract(r.value,'$.instance') instance,
       json_extract(r.value,'$.depth') depth, json_extract(r.value,'$.command_status') command_status,
       json_extract(r.value,'$.outcome') outcome, json_extract(r.value,'$.verdict') verdict,
       json_extract(r.value,'$.eligibility') eligibility, r.value data
FROM metadata m, json_each(readfile(json_extract(m.inputs,'$.run') || '/summary/raw-results.json')) r
WHERE json_extract(m.inputs,'$.design')='' OR json_extract(m.inputs,'$.design')=json_extract(r.value,'$.design');
CREATE TABLE sources AS SELECT design,entry FROM raw WHERE arm='local';
CREATE UNIQUE INDEX source_identity ON sources(design,entry);
CREATE TABLE qualifications AS
SELECT json_extract(q.value,'$.design') design, json_extract(q.value,'$.arm') arm,
       json_extract(q.value,'$.path') path, json_extract(q.value,'$.prior') prior,
       json(readfile(json_extract(q.value,'$.path'))) ledger,
       json(readfile(json_extract(q.value,'$.prior'))) old
FROM json_each(readfile('qualifications.json')) q;
CREATE TABLE decisions AS
SELECT q.design,q.arm,json_extract(p.value,'$.entry') entry,
       json_extract(p.value,'$.arms[0].source.status') status,q.path
FROM qualifications q,json_each(q.ledger,'$.properties') p;
CREATE UNIQUE INDEX decision_identity ON decisions(design,arm,entry);
CREATE TABLE proof_checks AS
SELECT q.design,q.arm,json_extract(n.value,'$.attempt_ref') attempt,
       json_extract(n.value,'$.source') entry,json_extract(n.value,'$.instance') instance,
       json_extract(n.value,'$.d2.eligible') eligible,json_extract(n.value,'$.d2.reasons') reasons
FROM qualifications q,json_each(q.ledger,'$.proof_nodes') n;
CREATE UNIQUE INDEX proof_check_identity ON proof_checks(design,arm,attempt);
CREATE TABLE old_decisions AS
SELECT q.design,q.arm,json_extract(p.value,'$.entry') entry,
       json_extract(p.value,'$.arms[0].source.status') status
FROM qualifications q,json_each(q.old,'$.properties') p WHERE q.arm<>'local-replay'
UNION ALL
SELECT q.design,q.arm,p.key entry,json_extract(p.value,'$.status') status
FROM qualifications q,json_each(q.old,'$.source_states') p WHERE q.arm='local-replay';
CREATE TABLE source_results AS
SELECT s.design,a.arm,s.entry,
       CASE WHEN NOT EXISTS(SELECT 1 FROM raw r WHERE r.design=s.design AND
           r.arm=CASE WHEN a.arm='local-replay' THEN 'local' ELSE a.arm END AND
           r.command_status='success') THEN 'not-run' ELSE coalesce(d.status,'missing') END status,
       coalesce(o.status,'missing') prior_status,d.path qualification
FROM sources s CROSS JOIN (SELECT 'local' arm UNION ALL SELECT 'local-replay' UNION ALL SELECT 'all-depth' UNION ALL SELECT 'direct') a
LEFT JOIN decisions d ON d.design=s.design AND d.arm=a.arm AND d.entry=s.entry
LEFT JOIN old_decisions o ON o.design=s.design AND o.arm=a.arm AND o.entry=s.entry;
CREATE UNIQUE INDEX source_result_identity ON source_results(design,arm,entry);
CREATE VIEW qualification_changes AS SELECT * FROM source_results WHERE status<>prior_status AND status<>'not-run';
CREATE VIEW source_conclusions AS
SELECT design,arm,count(*) original_sources,
       sum(status='verified') verified,sum(status='refuted') refuted,
       sum(status='refuted-below') refuted_below,sum(status='unknown') unknown,
       sum(status='not-run') not_run,sum(status='missing') missing,sum(status='conflict') conflict
FROM source_results GROUP BY design,arm;
CREATE VIEW stage_results AS
SELECT design,arm,count(*) work_items,sum(eligibility='ready') eligible,
       sum(command_status='success') completed,
       sum(command_status='success' AND outcome='completed' AND verdict='proved') proved,
       sum(command_status='success' AND outcome='completed' AND verdict='refuted') raw_refuted,
       sum(command_status='success' AND outcome='completed' AND verdict='unknown') unknown,
       sum(command_status='success' AND outcome='completed' AND verdict='bounded-clean') bounded_clean,
       sum(command_status='success' AND outcome='error') error
FROM raw GROUP BY design,arm;
CREATE TABLE local_direct AS
SELECT l.design,l.entry source_entry,l.instance local_instance,l.depth local_depth,
       l.verdict local_raw,d.verdict direct_raw,
       (SELECT status FROM source_results s WHERE s.design=l.design AND s.entry=l.entry AND s.arm='local') local_source,
       (SELECT status FROM source_results s WHERE s.design=l.design AND s.entry=l.entry AND s.arm='local-replay') local_replay_source,
       (SELECT status FROM source_results s WHERE s.design=l.design AND s.entry=l.entry AND s.arm='all-depth') all_depth_source,
       (SELECT status FROM source_results s WHERE s.design=l.design AND s.entry=l.entry AND s.arm='direct') direct_source,
       json_extract(l.data,'$.attempts[#-1].elapsed_s') local_check_s,
       json_extract(d.data,'$.attempts[#-1].elapsed_s') direct_check_s,
       (SELECT coalesce(sum(json_extract(a.value,'$.elapsed_s')),0) FROM json_each(l.data,'$.attempts') a
          WHERE a.key<json_array_length(l.data,'$.attempts')-1) local_prior_trial_s,
       json_extract(l.data,'$.attempts[#-1].budget_s') local_budget_s,
       json_extract(d.data,'$.attempts[#-1].budget_s') direct_budget_s,
       json_extract(l.data,'$.attempts[#-1].execution_commit') local_execution_commit,
       json_extract(d.data,'$.attempts[#-1].execution_commit') direct_execution_commit,
       json_extract(l.data,'$.execution_modes') local_execution_modes,
       json_extract(d.data,'$.execution_modes') direct_execution_modes,
       json_extract(l.data,'$.attempts[#-1].result.path') local_result,
       json_extract(d.data,'$.attempts[#-1].result.path') direct_result
FROM raw l JOIN raw d ON l.design=d.design AND l.entry=d.entry
WHERE l.arm='local' AND d.arm='direct' AND l.command_status='success' AND d.command_status='success';
CREATE VIEW timings AS
WITH cohorts AS (
 SELECT 'all-original-sources' cohort,* FROM local_direct
 UNION ALL SELECT 'both-raw-proved',* FROM local_direct WHERE local_raw='proved' AND direct_raw='proved'
 UNION ALL SELECT 'qualified-local-proof',* FROM local_direct WHERE local_raw='proved' AND local_source='verified'
), ranked AS (
 SELECT *,row_number() OVER(PARTITION BY design,cohort ORDER BY local_check_s) lr,
          row_number() OVER(PARTITION BY design,cohort ORDER BY direct_check_s) dr,
          count(*) OVER(PARTITION BY design,cohort) n FROM cohorts
)
SELECT design,cohort,count(*) sources,sum(local_check_s) local_sum_s,sum(direct_check_s) direct_sum_s,
       sum(direct_check_s)/sum(local_check_s) sum_ratio,
       avg(CASE WHEN lr IN ((n+1)/2,(n+2)/2) THEN local_check_s END) local_median_s,
       avg(CASE WHEN dr IN ((n+1)/2,(n+2)/2) THEN direct_check_s END) direct_median_s,
       sum(local_check_s<direct_check_s) local_faster
FROM ranked GROUP BY design,cohort;
CREATE TABLE same_budget_depth AS
WITH ranked AS (
 SELECT *,row_number() OVER(PARTITION BY design,entry ORDER BY depth DESC,instance) position
 FROM raw WHERE design='coral-npu' AND arm='all-depth'
), pairs AS (
 SELECT d.entry source_entry,d.instance deepest_instance,
        json_extract(r.data,'$.attempts[0]') root,
        json_extract(d.data,'$.attempts[0]') deepest
 FROM ranked d JOIN ranked r ON d.design=r.design AND d.entry=r.entry AND r.depth=0
 WHERE d.position=1 AND d.depth>0
), results AS (
 SELECT *,json(readfile(json_extract(root,'$.result.path'))) rr,
          json(readfile(json_extract(deepest,'$.result.path'))) dr FROM pairs
)
SELECT source_entry,deepest_instance,
       (json_extract(root,'$.execution_commit')=json_extract(deepest,'$.execution_commit') AND
        json_extract(root,'$.budget_s')=60 AND json_extract(deepest,'$.budget_s')=60 AND
        json_extract(rr,'$.config.requested.memory_gb')=32 AND json_extract(dr,'$.config.requested.memory_gb')=32) included_same_conditions,
       json_extract(root,'$.verdict') root_raw,json_extract(deepest,'$.verdict') deepest_raw,
       (SELECT p.eligible FROM proof_checks p WHERE p.design='coral-npu' AND p.arm='all-depth'
        AND p.attempt=json_extract(dr,'$.identity.attempt_id')) deepest_d2_eligible,
       json_extract(root,'$.execution_commit') root_execution_commit,
       json_extract(deepest,'$.execution_commit') deepest_execution_commit,
       json_extract(root,'$.budget_s') root_budget_s,json_extract(deepest,'$.budget_s') deepest_budget_s,
       json_extract(rr,'$.config.requested.memory_gb') root_memory_gib,
       json_extract(dr,'$.config.requested.memory_gb') deepest_memory_gib,
       json_extract(root,'$.result.path') root_result,json_extract(deepest,'$.result.path') deepest_result
FROM results;
CREATE TABLE ablation AS
WITH pairs AS (
 SELECT json_extract(p.value,'$.design') design,p.value data
 FROM metadata m,json_each(readfile(json_extract(m.inputs,'$.run') || '/summary/ablation-pairs.json')) p
 WHERE json_extract(p.value,'$.eligibility')='ready' AND
       (json_extract(m.inputs,'$.design')='' OR json_extract(m.inputs,'$.design')=json_extract(p.value,'$.design'))
), cohorts AS (
 SELECT 'all-first-pairs' cohort,* FROM pairs
 UNION ALL SELECT 'same-version-first-pairs',* FROM pairs
 WHERE json_extract(data,'$.full.execution_commit')=json_extract(data,'$.empty.execution_commit')
)
SELECT design,cohort,sum(count(*)) OVER(PARTITION BY design,cohort) total_pairs,
       json_extract(data,'$.full.verdict') full_raw,json_extract(data,'$.empty.verdict') empty_raw,count(*) count
FROM cohorts GROUP BY design,cohort,full_raw,empty_raw;
-- Keep relational check results and references, not another copy of both ledgers.
CREATE TABLE qualification_inputs AS SELECT design,arm,path,prior FROM qualifications;
DROP TABLE qualifications;
ALTER TABLE qualification_inputs RENAME TO qualifications;
COMMIT;
VACUUM;
