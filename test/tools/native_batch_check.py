#!/usr/bin/env python3
"""Exercise native experiment phases on the attributed discharge corpus."""
import argparse
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--build', default=str(ROOT / 'build'))
    args = parser.parse_args()
    out, build = Path(args.out).resolve(), Path(args.build).resolve()
    assert out.is_relative_to(ROOT / 'experiment') and not out.exists(), out
    out.mkdir(parents=True)
    run = out / 'campaign'
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build))
    calls = 0

    def invoke(phase, *extra):
        nonlocal calls
        calls += 1
        command = ['bash', str(ROOT / 'scripts/experiments/evaluate.sh'), phase,
                   '--run', str(run), *map(str, extra)]
        with (out / ('%02d-%s.log' % (calls, phase))).open('w') as log:
            subprocess.run(command, cwd=ROOT, env=env, stdout=log,
                           stderr=subprocess.STDOUT, check=True, timeout=120)

    # Separate the already attributed corpus's RTL and source-spec modules.
    # The source statements and hardware bodies are copied byte for byte;
    # the solver's design input must not contain unencoded source SVA.
    corpus = (ROOT/'test/tools/discharge_unit.sv').read_text()
    split = corpus.index('module discharge_unit(')
    design, spec = out/'design.sv', out/'spec.sv'
    design.write_text(corpus[:split])
    # One controlled negative is added to the wrapper: a negedge assertion,
    # which the frontend refuses before transport. It must stay in the
    # propagation table with that reason; it changes no other Job.
    wrapper = corpus[split:]
    end = wrapper.rindex('endmodule')
    wrapper = (wrapper[:end] + '    // CONTROLLED NEGATIVE (test only): refused negedge sampling.\n'
               '    p_negedge_control: assert property (@(negedge clk) gnt_o |-> gnt_o);\n' + wrapper[end:])
    spec.write_text('// Source: test/tools/discharge_unit.sv; wrapper unchanged but for one marked negative.\n'+wrapper)
    invoke('prepare', '--spec', spec,
           '--top', 'discharge_unit', '--design', design,
           '--timeout', '20', '--memory', '0' if sys.platform == 'darwin' else '4')
    db = sqlite3.connect(run/'verification/results.sqlite')
    def rows(query):
        return db.execute(query).fetchall()
    inventory = rows('SELECT arm,entry,instance,job_id FROM runtime_queue ORDER BY arm,entry,instance')
    assert inventory and {r[0] for r in inventory} == {'local','ablation','all-depth','direct'}
    # Deepest and All depth stay below the design-under-study root, All depth
    # keeps every (source, instance), Deepest one deepest landing per source.
    top = 'discharge_unit.u_dut'
    landings = lambda name: {(e, i) for a, e, i, _ in inventory if a == name}
    assert all(i != top for e, i in landings('local') | landings('all-depth')), inventory
    assert all(i == top for e, i in landings('direct')), inventory
    assert landings('local') <= landings('all-depth'), inventory
    # A symeval-derived entry is its source property lowered at u_drv.
    lowering = sqlite3.connect(run/'full/log/consflow.sqlite')
    original = dict(lowering.execute("SELECT DISTINCT derived_entry,source_property FROM symeval_records WHERE derived_entry!=''"))
    source = lambda e: original.get(e, e)
    assert len({source(e) for e, _ in landings('local')}) == len(landings('local')), inventory
    for e, i in landings('local'):
        assert all(i.count('.') >= j.count('.') for f, j in landings('all-depth') if source(f) == source(e)), (e, i)
    protocol = (run/'protocol.sh').read_text()
    assert 'placement="single-path"' in protocol and 'method="smtbmc"' in protocol, protocol
    invoke('prepare')
    assert inventory == rows('SELECT arm,entry,instance,job_id FROM runtime_queue ORDER BY arm,entry,instance')
    invoke('pause')
    invoke('run', '--arm', 'local')
    assert rows("SELECT count(*) FROM runtime_queue WHERE status='complete'")[0][0] == 0
    invoke('resume', '--arm', 'local')
    # Known answers at u_drv (test/tools/discharge_unit.sv), now reached by
    # each source's derived lowering rather than by a Top fallback.
    answers = {source(e): v for e, v in rows("SELECT entry,verdict FROM runtime_queue WHERE arm='local'")}
    assert answers['discharge_unit.p_gnt_needs_req'] == 'proved', answers
    assert answers['discharge_unit.p_gnt_holds'] == 'refuted', answers
    attempts = rows('SELECT attempt_id FROM attempts ORDER BY attempt_id')
    invoke('run', '--arm', 'local')
    assert attempts == rows('SELECT attempt_id FROM attempts ORDER BY attempt_id')
    # Simulate a coordinator dying between durable Result and SQL registration.
    db.execute("UPDATE runtime_queue SET status='running' WHERE arm='local' AND entry='discharge_unit.p_gnt_holds'")
    db.commit()
    invoke('run', '--arm', 'local')
    assert attempts == rows('SELECT attempt_id FROM attempts ORDER BY attempt_id')
    invoke('qualify', '--arm', 'local')
    invoke('replay')
    replay = json.loads((run/'replay/work/replay.json').read_text())
    assert replay['complete'], replay
    assert any(c['source_effect']['source_status'] == 'refuted' for c in replay['chains']), replay
    # These are the other three native scheduling arms, using the same corpus.
    for arm in ['ablation', 'all-depth', 'direct']:
        invoke('run', '--arm', arm)
        if arm != 'ablation':
            invoke('qualify', '--arm', arm)
    assert rows("SELECT count(*) FROM runtime_queue WHERE arm='ablation' AND status='complete'")[0][0] > 0
    assert not rows("SELECT arm,entry,status FROM runtime_queue WHERE status NOT IN ('complete','ineligible')")
    assert not rows("SELECT entry FROM runtime_queue WHERE status='complete' AND outcome!='completed'")
    assert 'runtime.files' in dict(rows('SELECT key,value FROM metadata'))
    assert all(not path.name.endswith('.work') for path in (run/'verification/attempts').rglob('*'))
    assert not list((run/'verification/attempts').rglob('*.vcd'))
    invoke('report')
    # Tables come from this run's databases alone and count each source once
    # per method, over the fixed cohort of sources with a below-top landing.
    invoke('tables')
    import csv
    table = lambda name: list(csv.DictReader((run/'tables'/name).open()))
    cohort = {source(e) for e, _ in landings('all-depth')}
    by_method = {}
    for row in table('sources.csv'):
        by_method.setdefault(row['method'], set()).add(row['source'])
    assert by_method == {m: cohort for m in ('Deepest', 'All depth', 'Top')}, by_method
    summary = {row['method']: row for row in table('summary.csv')}
    assert all(int(summary[m]['sources']) == len(cohort) for m in summary), summary
    assert len(table('all-depth-landings.csv')) == len(landings('all-depth')), table('all-depth-landings.csv')
    propagation = {row['source']: row for row in table('propagation.csv')}
    assert {s for s, row in propagation.items() if row['below_top_landings'] != '0'} == cohort, propagation
    assert all(row['not_lowered'] for s, row in propagation.items() if s not in cohort), propagation
    refused = propagation['discharge_unit.p_negedge_control']
    assert refused['below_top_landings'] == '0' and refused['top_landing'] == '0', refused
    assert refused['not_lowered'].startswith('refused before transport: ') and 'posedge' in refused['not_lowered'], refused
    print('Native batch: prepare/resume, four arms, nonempty-Am pairing, pause, crash adoption, qualification and replay passed')
    print('Actual attempts:', rows('SELECT arm,count(*) FROM attempts GROUP BY arm'))


if __name__ == '__main__':
    main()
