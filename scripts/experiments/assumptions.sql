-- Source A, route evidence, and executable Job environments are different
-- denominators. Read the native lowering database; do not infer source proof.
.bail on
.headers on
.mode csv
CREATE TEMP TABLE canonical_routes AS
SELECT coalesce(s.source_property,r.entry) source, r.entry, r.instance, r.result, r.stop_reason
FROM routes r LEFT JOIN symeval_records s ON s.derived_entry=r.entry;

.once tables/assumption-sources.csv
SELECT p.entry, p.status, p.reason,
       (SELECT count(DISTINCT r.instance) FROM canonical_routes r WHERE r.source=p.entry AND r.result='full') full_instances,
       (SELECT count(DISTINCT r.instance) FROM canonical_routes r WHERE r.source=p.entry AND r.result='partial') partial_instances,
       (SELECT count(DISTINCT r.instance) FROM canonical_routes r WHERE r.source=p.entry AND r.result='blocked') blocked_instances
FROM source_properties p WHERE p.kind='assume' ORDER BY p.entry;

.once tables/assumption-arrivals.csv
SELECT DISTINCT r.source, r.entry route_entry, r.instance, r.result, r.stop_reason,
       EXISTS(SELECT 1 FROM node_premises n WHERE n.instance=r.instance AND n.entry=r.entry) recorded_as_node_premise
FROM canonical_routes r JOIN source_properties p ON p.entry=r.source AND p.kind='assume'
ORDER BY r.source,r.instance,r.entry,r.result;

CREATE TEMP TABLE generated_jobs AS
SELECT json_extract(j.value,'$.file') job_file,
       readfile('full/jobs/' || json_extract(j.value,'$.file')) job
FROM json_each(CAST(readfile('full/jobs/index.json') AS TEXT),'$.jobs') j;

.once tables/job-assumptions.csv
SELECT json_extract(g.job,'$.job_id') job_id,
       json_extract(g.job,'$.target.source_entry') source_property,
       json_extract(g.job,'$.target.instance') instance,
       json_extract(g.job,'$.target.label') label,
       (SELECT count(*) FROM json_each(g.job,'$.premises') p
        WHERE json_extract(p.value,'$.kind')='transported-assume') transported_assumptions,
       (SELECT group_concat(json_extract(p.value,'$.source_entry'),';') FROM json_each(g.job,'$.premises') p
        WHERE json_extract(p.value,'$.kind')='transported-assume') assumption_entries,
       g.job_file
FROM generated_jobs g ORDER BY source_property,instance;
