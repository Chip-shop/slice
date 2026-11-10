-- Paper tables from one evaluate.sh run, read from that run's own databases.
-- Attached by the caller: temp table queue (the measured Jobs: the HWMCC
-- matrix, else the diagnostic batch), lowering = full/log/consflow.sqlite; temp table source_list(entry, kind,
-- status, reason) holds the run's selected source entries, including those
-- refused before transport; temp table generated(entry, instance, depth, top)
-- holds every Job the run generated; temp table ledgers(arm, ledger)
-- holds the qualification ledgers that exist (arm `replay': the Deepest
-- ancestor replay). Never invokes a solver.
.bail on
.headers on
.mode csv

-- The existing propagation comparison keeps its matched below-top cohort.
-- An explicit standalone all-source matrix also reports Top-only sources.
CREATE TEMP TABLE IF NOT EXISTS report_policy(cohort, arms);
INSERT INTO report_policy SELECT 'below-top','local,all-depth,direct'
WHERE NOT EXISTS (SELECT 1 FROM report_policy);
CREATE TEMP TABLE IF NOT EXISTS resource_events(job_id,job_oom,pool_oom);

-- One row per Job attempt, with its outcome class. Timeout and an induction
-- step that did not close stay separate; bounded-clean is never a proof.
CREATE TEMP TABLE attempts_classified AS
SELECT q.arm, q.entry, q.instance, q.depth, q.job_id, q.status, q.outcome, q.verdict, q.elapsed_s,
       q.peak_memory_kb, q.peak_measure, q.result_path,
       coalesce((SELECT source_property FROM lowering.symeval_records s WHERE s.derived_entry=q.entry LIMIT 1), q.entry) source,
       json_extract(q.r,'$.timing.started_utc') started_utc, json_extract(q.r,'$.timing.finished_utc') finished_utc,
       CASE
         WHEN q.status!='complete' THEN q.status
         WHEN q.outcome='completed' AND q.verdict IN ('proved','refuted','bounded-clean') THEN q.verdict
         WHEN EXISTS(SELECT 1 FROM resource_events e WHERE e.job_id=q.job_id
                     AND e.job_oom>0 AND e.pool_oom=0) THEN 'memory-limit'
         -- A backend timeout can have a generic ladder-exhausted reason and
         -- a passing base case. Classify its explicit timeout before induction.
         WHEN q.outcome='completed' AND (json_extract(q.r,'$.reason.code')='budget-exhausted'
              OR json_extract(q.r,'$.evidence.status_token')='adapter-timeout'
              OR json_extract(q.r,'$.evidence.raw_status')='adapter-timeout'
              OR json_extract(q.r,'$.timing.stages[#-1].status')='TIMEOUT'
              OR json_extract(q.r,'$.timing.stages[#-1].external_timeout')=1
              OR json_extract(q.r,'$.reason.text')='attempt budget exhausted'
              OR json_extract(q.r,'$.reason.text') LIKE '%deadline%') THEN 'timeout'
         WHEN q.outcome='completed' AND json_extract(q.r,'$.timing.stages[#-1].engine_detail.mode')='prove'
              AND json_extract(q.r,'$.timing.stages[#-1].engine_detail.basecase_completed')=1
              AND lower(json_extract(q.r,'$.timing.stages[#-1].engine_detail.induction'))='fail'
              AND json_extract(q.r,'$.timing.stages[#-1].engine_detail.induction_closed')=0 THEN 'induction-not-closed'
         WHEN q.outcome='completed' THEN 'unknown'
         ELSE q.outcome
       END class
FROM (SELECT *, CASE WHEN result_path IS NOT NULL THEN readfile(result_path) END r FROM queue) q;

-- Every source assertion this run selected, transported or refused before
-- transport; assumptions and reset contracts are not counted.
CREATE TEMP TABLE sources AS
SELECT entry source, status, reason FROM source_list WHERE kind='assert';

-- Ledger statuses; an ancestor replay of the Deepest counterexamples can
-- only add a confirmed refutation or an exclusion, recorded in its own file.
CREATE TEMP TABLE decisions AS
SELECT l.arm, json_extract(p.value,'$.entry') source,
       CASE WHEN l.arm='local' AND json_extract(r.ledger,'$.source_states."' || json_extract(p.value,'$.entry') || '".status')
                 IN ('refuted','verified','conflict')
            THEN json_extract(r.ledger,'$.source_states."' || json_extract(p.value,'$.entry') || '".status')
            ELSE json_extract(p.value,'$.arms[0].source.status') END status
FROM ledgers l LEFT JOIN ledgers r ON r.arm='replay', json_each(l.ledger,'$.properties') p
WHERE l.arm!='replay';

-- The generated landings per original source. A measured queue may hold
-- fewer (the matrix runs Top only for sources with a below-top landing), so
-- what can land is read here and what ran is read from the queue.
CREATE TEMP TABLE landings AS
SELECT DISTINCT coalesce((SELECT source_property FROM lowering.symeval_records s WHERE s.derived_entry=g.entry LIMIT 1), g.entry) source,
       g.entry, g.instance, g.top
FROM generated g;

-- Propagation: all sources, with why a source has no local landing.
.once tables/propagation.csv
SELECT s.source,
       (SELECT count(*) FROM landings l WHERE NOT l.top AND l.source=s.source) below_top_landings,
       EXISTS(SELECT 1 FROM landings l WHERE l.top AND l.source=s.source) top_landing,
       EXISTS(SELECT 1 FROM attempts_classified a WHERE a.arm IN ('local','all-depth') AND a.source=s.source
              AND a.outcome='completed') local_executable,
       CASE WHEN s.status='refused' THEN 'refused before transport: ' || s.reason
            WHEN EXISTS(SELECT 1 FROM landings l WHERE NOT l.top AND l.source=s.source)
            THEN '' ELSE coalesce((SELECT group_concat(reason, '; ') FROM (SELECT DISTINCT r.result || ':' ||
                 coalesce(r.stop_reason,'') reason FROM lowering.routes r WHERE r.entry=s.source AND r.result!='full'
                 ORDER BY reason LIMIT 4)), 'no below-top route') END not_lowered
FROM sources s ORDER BY s.source;

-- One row per source and arm, over the same fixed source set: the sources
-- with a below-top landing. Several landings never count a source twice.
CREATE TEMP TABLE cohort AS
SELECT DISTINCT source FROM attempts_classified WHERE arm='all-depth'
UNION SELECT source FROM sources WHERE (SELECT cohort FROM report_policy)='all';
CREATE TEMP TABLE arm_rows AS
SELECT c.source, m.arm,
       (SELECT group_concat(class, ' ') FROM (SELECT class FROM attempts_classified a
        WHERE a.arm=m.arm AND a.source=c.source ORDER BY a.depth DESC, a.instance)) classes,
       (SELECT count(*) FROM attempts_classified a WHERE a.arm=m.arm AND a.source=c.source) landings,
       (SELECT sum(coalesce(elapsed_s,0)) FROM attempts_classified a WHERE a.arm=m.arm AND a.source=c.source) checked_s,
       (SELECT (julianday(min(a.finished_utc)) - julianday((SELECT min(started_utc) FROM attempts_classified b WHERE b.arm=m.arm)))*86400
        FROM attempts_classified a WHERE a.arm=m.arm AND a.source=c.source AND a.class IN ('proved','refuted')) first_feedback_s,
       (SELECT status FROM decisions d WHERE d.arm=m.arm AND d.source=c.source) source_status
FROM cohort c CROSS JOIN (SELECT 'local' arm UNION ALL SELECT 'all-depth' UNION ALL SELECT 'direct') m
WHERE (SELECT cohort FROM report_policy)!='all'
   OR instr(',' || (SELECT arms FROM report_policy) || ',', ',' || m.arm || ',')>0;

-- The source outcome per arm: proved at any checked landing, else a
-- counterexample at any landing (raw; confirmation is the source column),
-- else the remaining classes in that order. A Job that has not finished is
-- `incomplete', never an unknown verdict.
CREATE TEMP TABLE arm_outcomes AS
SELECT *, CASE arm WHEN 'local' THEN 'Deepest' WHEN 'all-depth' THEN 'All depth' ELSE 'Top' END method,
       CASE WHEN landings=0 THEN 'not-run'
            WHEN classes LIKE '%proved%' THEN 'proved'
            WHEN classes LIKE '%refuted%' THEN 'refuted'
            WHEN classes LIKE '%pending%' OR classes LIKE '%running%' OR classes LIKE '%cancelled%' THEN 'incomplete'
            WHEN classes LIKE '%memory-limit%' THEN 'memory-limit'
            WHEN classes LIKE '%timeout%' THEN 'timeout'
            WHEN classes LIKE '%induction-not-closed%' THEN 'induction-not-closed'
            WHEN classes LIKE '%bounded-clean%' THEN 'bounded-clean'
            WHEN classes LIKE '%unsupported%' OR classes LIKE '%error%' OR classes LIKE '%failed%' THEN 'unsupported-or-error'
            ELSE 'unknown' END outcome
FROM arm_rows;

.once tables/sources.csv
SELECT source, method, landings, outcome, classes, checked_s, first_feedback_s,
       coalesce(source_status,'not-qualified') source_status
FROM arm_outcomes ORDER BY source, CASE arm WHEN 'local' THEN 0 WHEN 'all-depth' THEN 1 ELSE 2 END;

-- Advisory environment metadata, never a verdict filter. A flagged local
-- proof remains a proof; a local counterexample still needs ancestor checking.
CREATE TEMP TABLE IF NOT EXISTS environment_metadata(entry TEXT,instance TEXT,status TEXT,missing INTEGER,path_kind TEXT,ports TEXT,reason TEXT);
.once tables/environment.csv
SELECT a.source,a.entry,a.arm,a.instance,a.class,
       e.status environment_status,e.missing environment_missing,
       e.path_kind environment_path_kind,e.ports environment_ports,e.reason environment_reason
FROM attempts_classified a LEFT JOIN environment_metadata e ON a.entry=e.entry AND a.instance=e.instance
ORDER BY a.source,a.arm,a.depth DESC,a.instance;

-- Every below-top All depth check, with its own cost: the method's time is
-- their sum, never a Top or a queue wait.
.once tables/all-depth-landings.csv
SELECT a.source, a.entry, a.instance, a.depth, a.class, a.elapsed_s, a.peak_memory_kb, a.peak_measure, a.result_path,
       e.status environment_status,e.missing environment_missing,e.path_kind environment_path_kind,e.ports environment_ports
FROM attempts_classified a LEFT JOIN environment_metadata e ON a.entry=e.entry AND a.instance=e.instance
WHERE a.arm='all-depth' ORDER BY a.source,a.depth DESC,a.instance;

.once tables/summary.csv
SELECT method, count(*) sources,
       sum(outcome='proved') proved, sum(outcome='refuted') refuted_feedback,
       sum(coalesce(source_status='refuted',0)) source_refuted_confirmed,
       sum(outcome='timeout') timeout, sum(outcome='induction-not-closed') induction_not_closed,
       sum(outcome='memory-limit') memory_limit,
       sum(outcome='bounded-clean') bounded_clean, sum(outcome='unknown') other_unknown,
       sum(outcome='unsupported-or-error') unsupported_or_error, sum(outcome='incomplete') incomplete,
       sum(outcome='not-run') not_run, round(sum(coalesce(checked_s,0)),3) checked_s
FROM arm_outcomes
GROUP BY method ORDER BY min(CASE method WHEN 'Deepest' THEN 0 WHEN 'All depth' THEN 1 ELSE 2 END);
