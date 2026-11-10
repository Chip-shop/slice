#!/usr/bin/env python3
"""Real field generation shares preprocessed bytes; both readers accept them."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import symeval_fields

binary, qualifier, corpus, output = map(Path, sys.argv[1:5])
output.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory(prefix='frontend-storage-', dir=output) as name:
    run = Path(name).resolve()
    with (run / 'transport.log').open('w') as log:
        subprocess.run([str(binary.resolve()), 'transport', str(corpus.resolve()),
                        '--top', 'sampled_field_case', '--symeval',
                        '--out', str(run / 'products'), '--log', str(run / 'log')],
                       stdout=log, stderr=subprocess.STDOUT, check=True, timeout=45)
    records_file = run / 'log/symeval.json'
    records = json.loads(records_file.read_text())
    full = [r for r in records if r.get('schema') == 'consflow-symeval/3' and r['status'] == 'full']
    assert len(full) >= 2, 'multiple real fields required to check sharing'
    streams = [r['field']['frontend_configuration']['expanded_inputs'] for r in full]
    assert all(s == streams[0] for s in streams), 'all fields must share the same inputs'
    paths = set()
    for stream in streams[0]:
        assert 'expanded_text' not in stream
        path = Path(stream['expanded_text_ref'])
        assert path.is_absolute() and path.is_file()
        raw = path.read_bytes()
        assert hashlib.sha256(raw).hexdigest() == stream['sha256']
        assert symeval_fields.expanded_text(stream) == raw.decode('utf-8')
        legacy = {k: v for k, v in stream.items() if k != 'expanded_text_ref'}
        legacy['expanded_text'] = raw.decode('utf-8')
        assert symeval_fields.expanded_text(legacy) == symeval_fields.expanded_text(stream)
        paths.add(path)
    assert len(paths) == len(streams[0])
    assert set(next(iter(paths)).parent.glob('*.sv')) == paths
    symeval_fields.validate_run(records, records_file)
    subprocess.run([str(qualifier.resolve()), '--fields', str(run / 'log/consflow.sqlite')],
                   check=True, timeout=45)
    # Missing referenced data must refuse instead of appearing to contain no includes.
    path = next(iter(paths))
    hidden = path.with_suffix('.saved')
    path.rename(hidden)
    try:
        refused = subprocess.run([str(qualifier.resolve()), '--fields',
                                  str(run / 'log/consflow.sqlite')],
                                 capture_output=True, text=True, timeout=45)
        assert refused.returncode != 0 and 'unreadable input' in refused.stderr
    finally:
        hidden.rename(path)
print('PASS: shared frontend files, independent byte check, native/dev readers, missing-file refusal.')
