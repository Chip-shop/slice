#!/usr/bin/env python3
"""Keep sampled-value field queries from aborting an entire source catalog."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

binary, corpus, output = map(Path, sys.argv[1:])
output.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='sampled-field-', dir=output) as name:
    run = Path(name)
    with (run / 'transport.log').open('w') as log:
        subprocess.run([str(binary.resolve()), 'transport', str(corpus.resolve()),
                        '--top', 'sampled_field_case', '--symeval',
                        '--out', str(run / 'products'), '--log', str(run / 'log')],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=45)
    records = json.loads((run / 'log/symeval.json').read_text())
    sink = {r['source_property'].rsplit('.', 1)[1]: r for r in records
            if r['instance'] == 'sampled_field_case.u_sink'}
    assert sink['p_plain']['status'] == sink['p_after']['status'] == 'full'
    history = sink['p_history']
    assert history['status'] != 'full'
    assert history['obligation']['status'] == 'unverified'
    assert 'single-frame field query does not encode verilog_past' in history['reason']
    assert 'verilog_past' in history['source_text'] and '$past' in history['target_text']
    queries = [p['equivalence'] for p in history['field']['ap_pairs']]
    assert any(q['status'] == 'unsupported' and 'verilog_past' in q['reason'] for q in queries)
    assert not any(q['status'] == 'sat' for q in queries)
    with sqlite3.connect(run / 'log/consflow.sqlite') as db:
        assert {r[0] for r in db.execute('SELECT entry FROM source_properties')} == {
            'sampled_field_case.' + label for label in ('p_plain', 'p_history', 'p_after')}
        assert db.execute("SELECT count(*) FROM routes WHERE entry='sampled_field_case.p_history' AND result='full'").fetchone()[0] > 0
print('PASS: sampled field query is unverified; source retained; other fields still checked.')
