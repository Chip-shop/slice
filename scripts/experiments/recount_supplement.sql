.bail on
CREATE TABLE metadata AS SELECT json(readfile('inputs.json')) inputs;
ATTACH DATABASE (SELECT 'file:' || json_extract(inputs,'$.base') || '?mode=ro' FROM metadata) AS previous;
BEGIN;
CREATE TEMP TABLE require_true(ok INTEGER CHECK(ok=1));
CREATE TEMP TABLE fresh AS
SELECT json_extract(p.value,'$.entry') entry,json_extract(p.value,'$.arms[0].source.status') status,p.value data
FROM metadata m,json_each(readfile(json_extract(m.inputs,'$.qualification')),'$.properties') p;
CREATE UNIQUE INDEX fresh_entry ON fresh(entry);
CREATE TABLE supplement_results AS
SELECT json_extract(c.value,'$.source_entry') entry,json_extract(c.value,'$.action') action,
       json_extract(c.value,'$.result_path') local_result,json_extract(c.value,'$.direct_result') root_confirmation,
       json_extract(c.value,'$.old_local_result') prior_local_result,
       json_extract(c.value,'$.old_local_elapsed_s') prior_local_elapsed_s,
       json_extract(c.value,'$.elapsed_s') extended_local_elapsed_s,
       json_extract(c.value,'$.direct_elapsed_s') root_confirmation_elapsed_s,
       json_extract(c.value,'$.verdict') raw_verdict,
       json_extract(c.value,'$.action')='run-local' new_local_run,
       json_extract(c.value,'$.result_path')<>json_extract(c.value,'$.direct_result') separate_root_confirmation,
       1 root_result_reused
FROM json_each(readfile('cases.json')) c;
CREATE UNIQUE INDEX supplement_entry ON supplement_results(entry);
CREATE TEMP TABLE landings AS
SELECT f.entry,json_extract(l.value,'$.entry') actual_entry,
       json_extract(l.value,'$.result_ref') result_ref,json_extract(l.value,'$.verdict') verdict,
       json_extract(l.value,'$.outcome') outcome,json_extract(l.value,'$.root_context.confirmed') root_confirmed,
       json_extract(l.value,'$.checked_source_correspondence.checked') correspondence_checked,
       json_extract(l.value,'$.checked_source_correspondence.original_entry') original_entry
FROM fresh f,json_each(f.data,'$.arms[0].source.landings') l;
CREATE INDEX landing_reference ON landings(entry,result_ref);
-- Every extension was unknown in the historical local workflow, and both the
-- actual local Result and its root confirmation were read by the C++ checker.
INSERT INTO require_true SELECT NOT EXISTS(
 SELECT 1 FROM supplement_results s,metadata m
 WHERE NOT EXISTS(SELECT 1 FROM previous.source_results b WHERE b.design=json_extract(m.inputs,'$.design')
                  AND b.arm='local-replay' AND b.entry=s.entry AND b.status='unknown')
    OR NOT EXISTS(SELECT 1 FROM landings l WHERE l.entry=s.entry AND l.result_ref=s.local_result
                  AND l.outcome='completed' AND l.verdict='refuted'
                  AND (l.actual_entry=l.entry OR (l.correspondence_checked=1 AND l.original_entry=l.entry)))
    OR NOT EXISTS(SELECT 1 FROM landings l WHERE l.entry=s.entry AND l.result_ref=s.root_confirmation
                  AND l.outcome='completed' AND l.verdict='refuted' AND l.root_confirmed=1)
);
-- Check the whole original-source inventory, not just the eight upgraded rows.
INSERT INTO require_true SELECT
 (SELECT count(*) FROM fresh)=(SELECT count(*) FROM previous.source_results b,metadata m
     WHERE b.design=json_extract(m.inputs,'$.design') AND b.arm='local-replay')
 AND NOT EXISTS(SELECT 1 FROM fresh f,metadata m WHERE NOT EXISTS(
     SELECT 1 FROM previous.source_results b WHERE b.design=json_extract(m.inputs,'$.design')
     AND b.arm='local-replay' AND b.entry=f.entry));
INSERT INTO require_true SELECT NOT EXISTS(
 SELECT 1 FROM fresh f JOIN previous.source_results b ON b.entry=f.entry,metadata m
 WHERE b.design=json_extract(m.inputs,'$.design') AND b.arm='local-replay'
   AND b.status<>f.status AND f.entry NOT IN (SELECT entry FROM supplement_results));
CREATE TABLE source_results AS
SELECT b.design,b.arm,b.entry,
       CASE WHEN b.design=json_extract(m.inputs,'$.design') AND b.arm='local-replay' THEN f.status ELSE b.status END status,
       b.status prior_status,
       CASE WHEN b.design=json_extract(m.inputs,'$.design') AND b.arm='local-replay'
            THEN json_extract(m.inputs,'$.qualification') ELSE b.qualification END qualification
FROM previous.source_results b CROSS JOIN metadata m LEFT JOIN fresh f ON f.entry=b.entry
WHERE b.arm IN ('local-replay','direct');
CREATE UNIQUE INDEX source_identity ON source_results(design,arm,entry);
INSERT INTO require_true SELECT NOT EXISTS(SELECT 1 FROM source_results WHERE status IS NULL OR status IN ('missing','conflict'));
INSERT INTO require_true SELECT NOT EXISTS(SELECT 1 FROM fresh f JOIN supplement_results s ON s.entry=f.entry WHERE f.status<>'refuted');
CREATE VIEW source_conclusions AS
SELECT design,arm,count(*) original_sources,sum(status='verified') verified,sum(status='refuted') refuted,
       sum(status='refuted-below') refuted_below,sum(status='unknown') unknown,sum(status='not-run') not_run
FROM source_results GROUP BY design,arm;
CREATE VIEW changes AS SELECT * FROM source_results WHERE status<>prior_status;
COMMIT;
DETACH DATABASE previous;
