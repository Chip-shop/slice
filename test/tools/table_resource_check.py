#!/usr/bin/env python3
"""Controlled receipts test resource accounting, never benchmark evidence."""
import csv
import json
from pathlib import Path
import sqlite3
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
with tempfile.TemporaryDirectory(prefix='veval-table-resource-', dir=ROOT/'experiment') as temp:
    work = Path(temp)
    (work/'tables').mkdir()
    db = sqlite3.connect(work/'test.sqlite')
    db.executescript('''
      ATTACH ':memory:' AS lowering;
      CREATE TABLE lowering.symeval_records(derived_entry,source_property);
      CREATE TABLE lowering.routes(entry,result,stop_reason);
      CREATE TABLE queue(arm,entry,instance,depth,job_id,status,outcome,verdict,elapsed_s,
        peak_memory_kb,peak_measure,result_path);
      CREATE TABLE source_list(entry,kind,status,reason);
      CREATE TABLE generated(entry,instance,depth,top);
      CREATE TABLE ledgers(arm,ledger);
      CREATE TABLE resource_events(job_id,job_oom,pool_oom);
    ''')
    receipts = {
      'memory': ({}, 1, 0, 'unknown', 'memory-limit'),
      'pool': ({}, 1, 1, 'unknown', 'unknown'),
      'timeout': ({'reason':{'code':'budget-exhausted'}}, 0, 0, 'unknown', 'timeout'),
      'induction': ({'timing':{'stages':[{'engine_detail':{'mode':'prove',
        'basecase_completed':True,'induction':'fail','induction_closed':False}}]}},
        0,0,'unknown','induction-not-closed'),
      'proved': ({}, 1, 0, 'proved', 'proved'),
      'refuted': ({}, 0, 0, 'refuted', 'refuted'),
    }
    # Persist lowering separately because sqlite3 CLI is a new connection.
    db.execute("DETACH lowering")
    lower = sqlite3.connect(work/'lowering.sqlite')
    lower.executescript('CREATE TABLE symeval_records(derived_entry,source_property);'
                        'CREATE TABLE routes(entry,result,stop_reason);')
    lower.close()
    for name,(receipt,job_oom,pool_oom,verdict,expected) in receipts.items():
        path = work/(name+'.json')
        path.write_text(json.dumps(receipt))
        db.execute('INSERT INTO source_list VALUES (?,?,?,?)',(name,'assert','transported',None))
        db.execute('INSERT INTO generated VALUES (?,?,?,?)',(name,'unit.child',2,0))
        db.execute('INSERT INTO resource_events VALUES (?,?,?)',(name,job_oom,pool_oom))
        for arm in ('local','all-depth','direct'):
            db.execute('INSERT INTO queue VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                       (arm,name,'unit.child',2,name,'complete','completed',verdict,1,1,'job-process-tree',str(path)))
    db.commit(); db.close()
    subprocess.run(['sqlite3',str(work/'test.sqlite'),
      f"ATTACH '{work/'lowering.sqlite'}' AS lowering;",
      'CREATE TEMP TABLE resource_events AS SELECT * FROM main.resource_events;',
      "CREATE TEMP TABLE environment_metadata(entry,instance,status,missing,path_kind,ports,reason);"
      "INSERT INTO environment_metadata VALUES('proved','unit.child','checked',1,'reg','[{\"port\":\"en\"}]',NULL);"
      "INSERT INTO environment_metadata VALUES('refuted','unit.child','checked',1,'comb','[{\"port\":\"ready\"}]',NULL);",
      f'.read {ROOT/"scripts/experiments/tables.sql"}'],cwd=work,check=True)
    with (work/'tables/sources.csv').open() as f:
        for row in csv.DictReader(f):
            assert row['outcome']==receipts[row['source']][-1],row
    with (work/'tables/summary.csv').open() as f:
        for row in csv.DictReader(f):
            for field in ('sources','proved','refuted_feedback','timeout','induction_not_closed','memory_limit','other_unknown'):
                assert int(row[field])==(6 if field=='sources' else 1),(field,row)
    for filename in ('environment.csv','all-depth-landings.csv'):
        with (work/'tables'/filename).open() as f:
            marked=[row for row in csv.DictReader(f) if row['environment_missing']=='1']
        assert {row['entry'] for row in marked}=={'proved','refuted'},marked
        assert all(row['class']==row['entry'] for row in marked),marked
        assert all(json.loads(row['environment_ports']) for row in marked),marked
print('PASS: resource reasons stay distinct; environment flags preserve both proof and refutation outcomes.')
