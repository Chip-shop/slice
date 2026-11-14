#!/usr/bin/env python3
"""Known-answer solves, budget/refusal boundaries and database publication."""
import argparse
import copy
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_contract as contract


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--jobs-work', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--build', default=str(ROOT / 'build'))
    p.add_argument('--engine', choices=['sby', 'ebmc'], default='sby')
    args = p.parse_args()
    out, build = Path(args.out).resolve(), Path(args.build).resolve()
    assert out.is_relative_to(ROOT / 'experiment')
    out.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build),
               OSS_CAD_BIN=str(Path.home() / '.local/oss-cad-suite/bin'))
    env['PATH'] = env['OSS_CAD_BIN'] + ':' + env['PATH']
    db = out / 'results.sqlite'
    count = 0

    def job(corpus, engine, label, instance):
        source = Path(args.jobs_work) / corpus / ('keep-' + engine + '-native')
        index = json.loads((source / 'index.json').read_text())
        selected = [r for r in index['jobs'] if r['label'] == label and r['instance'].endswith(instance)]
        assert len(selected) == 1, selected
        return json.loads((source / selected[0]['file']).read_text())

    def run(name, value, expected, verdict, fingerprint=True, overrides=None):
        nonlocal count
        value = copy.deepcopy(value)
        if sys.platform == "darwin":
            value["engine"]["memory_gb"] = None
        if fingerprint:
            value['job_id'] = contract.job_id(value)
        case = out / name
        case.mkdir(exist_ok=True)
        path = case / 'job.json'
        path.write_text(json.dumps(value))
        done = subprocess.run([str(build / 'consflow_engine'), 'run', '--job', str(path),
                               '--out', str(case), '--db', str(db)],
                              capture_output=True, text=True,
                              env=dict(env, **(overrides or {})), timeout=40)
        assert done.returncode == 0, (name, done.stdout, done.stderr)
        result_path = Path(done.stdout.strip().splitlines()[-1].split(' ', 1)[1])
        result = json.loads(result_path.read_text())
        assert not contract.validate_result(result), (name,contract.validate_result(result))
        assert result['outcome'] == expected and result['verdict'] == verdict, (name,result)
        if verdict == 'proved':
            assert result['evidence']['method_token'] in ('temporal-induction','k-induction','pdr','bdd'), result
            assert all(s['solving_s'] >= 0 and s['cleanup_s'] >= 0 for s in result['timing']['stages']), result
        count += 1
        return result

    if args.engine == 'ebmc':
        eg = job('discharge_unit','ebmc','p_done_needs_gnt','u_rcv')
        run('ebmc-proof',eg,'completed','proved')
        eb = copy.deepcopy(eg)
        eb['engine'].update(method='bmc',ladder=[['bmc','bmc',5,None]])
        run('ebmc-bounded',eb,'completed','bounded-clean')
        temporal = job('discharge_unit','ebmc','p_gnt_holds','u_dut')
        run('ebmc-temporal-refusal',temporal,'unsupported',None)
        temporal['engine'].update(method='bmc',ladder=[['bmc','bmc',5,None]])
        run('ebmc-refutation',temporal,'completed','refuted')
        reset = run('ebmc-reset-refusal',job('handshake_valid_unit','ebmc','p_holds_while_stalled','valid_reg'),'unsupported',None)
        assert not reset['timing']['stages'], reset
        assert reset['limits']['memory_bytes']['applied'].startswith('not-applied:'), reset
        with sqlite3.connect(db) as sql:
            assert sql.execute('SELECT count(*) FROM attempts').fetchone()[0] == count
        print('%d external EBMC adapter cases passed' % count)
        return

    good = job('sby_unit','sby','p_clear_zeroes','u_dut')
    run('sby-proof',good,'completed','proved')
    leaf = job('handshake_valid_unit','sby','p_holds_while_stalled','valid_reg')
    run('sby-refutation',leaf,'completed','refuted')
    bc = copy.deepcopy(good)
    bc['engine']['ladder'] = [['bmc','bmc',5,None]]
    run('sby-bounded',bc,'completed','bounded-clean')
    early = copy.deepcopy(good)
    early['engine']['timeout_s'] = 0.000001
    run('expired-before-launch',early,'not-run',None)
    bad = copy.deepcopy(good)
    bad['target']['sentence'] = 'always (0)'
    run('product-mismatch',bad,'error',None)
    bad['job_id'] = '0' * 64
    run('identity-mismatch',bad,'error',None,fingerprint=False)
    bad_solver = copy.deepcopy(good)
    bad_solver['engine']['solver'] = 'nonexistent-solver'
    run('unsupported-solver',bad_solver,'unsupported',None)
    # A controlled helper refusal must remain diagnosable after normal scratch
    # cleanup. The real Job/product checks still run; only the helper is replaced.
    helper = out / 'refuse-monitor.sh'
    helper.write_text('#!/usr/bin/env bash\n'
                      "printf '%016384d\\n' 0\n"
                      "printf '%s\\n' 'deliberate helper diagnostic: unsupported sampled-value control'\n"
                      'exit 1\n')
    helper.chmod(0o700)
    native = job('sby_unit','sby','p_stream_eventually','u_dut')
    refused = run('sva-diagnostic-after-cleanup',native,'unsupported',None,
                  overrides={'CONSFLOW_SVA_MONITOR': str(helper)})
    assert not (Path(refused['attempt_dir']) / 'engine/sva').exists(), refused
    assert 'deliberate helper diagnostic' in refused['reason']['text'], refused['reason']
    assert len(refused['reason']['text']) < 10000, 'helper diagnostics must stay bounded'
    assert not refused['timing']['stages'], refused
    with sqlite3.connect(db) as sql:
        rows = sql.execute('SELECT verdict,count(*) FROM attempts GROUP BY verdict').fetchall()
    assert sum(n for _,n in rows) >= count - 1, rows
    print('%d native adapter cases passed; Results validate and SQLite records are present' % count)


if __name__ == '__main__':
    main()
