#!/usr/bin/env python3
"""R4: sourced sby_unit real refutation/replay, input identity and live limits.

Run only in the assigned serial solver window:
  python3 test/tools/readiness_replay_check.py --out NEW_EVIDENCE_DIRECTORY
Successful design body is byte-identical to sby_unit_design.v; the prefix is
an explicitly labelled include/define compiler guard, not a new RTL design.
No controlled Results; all Results below come from engine_adapter/public replay.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_lift as lift

TIMEOUT = 20.0
MEMORY = 1.0
BYTES = int(MEMORY * 1024 ** 3)


def read(path):
    return json.loads(Path(path).read_text())


def write(path, value):
    Path(path).write_text(json.dumps(value, indent=2) + '\n')


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def descendants(pid):
    found = []
    try:
        children = Path('/proc/%d/task/%d/children' % (pid, pid)).read_text().split()
    except OSError:
        return found
    for child in children:
        found.append(int(child))
        found.extend(descendants(int(child)))
    return found


def execute(argv, work, name, sample=False):
    start = time.monotonic()
    proc = subprocess.Popen(argv, cwd=ROOT, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True)
    observations = {}
    stop = threading.Event()

    def monitor():
        while not stop.is_set():
            for pid in descendants(proc.pid):
                try:
                    command = Path('/proc/%d/cmdline' % pid).read_bytes().replace(b'\0', b' ').decode()
                    if not any(token in command for token in ('yosys', 'boolector', '/sby ')):
                        continue
                    limits = Path('/proc/%d/limits' % pid).read_text()
                    address = next(line for line in limits.splitlines()
                                   if line.startswith('Max address space'))
                    observations[(pid, command)] = {'pid': pid, 'command': command,
                                                   'address_space': address}
                except (OSError, StopIteration, UnicodeDecodeError):
                    pass
            stop.wait(.005)
    thread = threading.Thread(target=monitor, daemon=True)
    if sample:
        thread.start()
    try:
        stdout, stderr = proc.communicate(timeout=120)
    finally:
        stop.set()
        if sample:
            thread.join()
        if proc.poll() is None:
            proc.kill()
            proc.communicate()
    record = {'argv': [str(a) for a in argv], 'returncode': proc.returncode,
              'elapsed_s': time.monotonic() - start,
              'live_process_limits': list(observations.values())}
    write(work / (name + '.command.json'), record)
    (work / (name + '.stdout')).write_text(stdout)
    (work / (name + '.stderr')).write_text(stderr)
    assert proc.returncode == 0, '%s failed: %s' % (name, stderr[-2000:])
    return stdout, record


def inspect_attempt(result_path, expected_config, header, checks):
    result = read(result_path)
    attempt = Path(result['attempt_dir'])
    job = read(attempt / 'request.json')
    assert result['verdict'] == 'refuted' and result['outcome'] == 'completed', result['reason']
    assert job['engine']['timeout_s'] == TIMEOUT
    assert job['engine']['memory_gb'] == MEMORY
    assert result['config']['requested']['timeout_s'] == TIMEOUT
    assert result['config']['requested']['memory_gb'] == MEMORY
    assert result['limits']['memory_bytes']['requested'] == BYTES
    assert 'RLIMIT_AS' in result['limits']['memory_bytes']['applied']
    assert result['limits']['wall_s'] == TIMEOUT
    assert job['provenance']['effective_config']['sha256'] == sha(expected_config)
    expected_defines = {'R4_INPUT_OK': '1'} if header else {}
    assert job['frontend']['defines'] == expected_defines
    includes = [r for r in job['inputs'] if r['role'] == 'include']
    if header:
        assert len(includes) == 1 and includes[0]['sha256'] == sha(header)
    else:
        assert includes == []
    backend_requests = []
    for path in attempt.rglob('request.json'):
        document = read(path)
        if document.get('supervised') is True:
            backend_requests.append((path, document))
    assert len(backend_requests) == 1
    backend_path, backend = backend_requests[0]
    assert backend['address_space_bytes'] == BYTES
    assert backend['defines'] == (['R4_INPUT_OK=1'] if header else [])
    assert bool(backend['include_paths']) == bool(header)
    control = read(backend['control'])
    assert abs(control['deadline_monotonic'] - result['timing']['t0_monotonic'] - TIMEOUT) < .01
    stages = result['timing']['stages']
    remaining = [row['remaining_at_start_s'] for row in stages
                 if row.get('remaining_at_start_s') is not None]
    assert remaining and all(0 < value <= TIMEOUT for value in remaining)
    assert remaining == sorted(remaining, reverse=True)
    compiler_inputs = [p for p in attempt.rglob('*.sby')
                       if ('R4_INPUT_OK=1' if header else 'read_verilog') in p.read_text()]
    assert compiler_inputs, 'actual SBY compiler script must contain the define'
    if header:
        assert any('-I' in p.read_text() for p in compiler_inputs)
    checks.append({'result': str(result_path), 'instance': result['target']['instance'],
                   'backend_request': str(backend_path), 'control': backend['control'],
                   'memory_bytes': BYTES, 'remaining_at_start_s': remaining,
                   'compiler_scripts': [str(p) for p in compiler_inputs],
                   'include_identity': includes})
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--plain', action='store_true',
                        help='Original RTL bytes, no frontend guard, full source-confirmation lane')
    args = parser.parse_args()
    work = Path(args.out).resolve()
    work.mkdir(parents=True, exist_ok=False)
    checks = []
    try:
        (work / 'include').mkdir()
        header = work / 'include/r4_guard.vh'
        header.write_text('// R4 compiler guard only; original RTL body below is unchanged.\n'
                          '`ifndef R4_INPUT_OK\nR4_missing_required_define_is_a_syntax_error\n`endif\n')
        original = ROOT / 'test/tools/sby_unit_design.v'
        design = work / 'sby_unit_design.v'
        prefix = '// R4 sourced copy: original test/tools/sby_unit_design.v follows byte-for-byte.\n`include "r4_guard.vh"\n'
        design.write_bytes((b'' if args.plain else prefix.encode()) + original.read_bytes())
        config = work / 'config.toml'
        config.write_text('symeval = false\nsymeval_cone_cap = 1999\nenvironment_profile = "full"\n')
        manifest = {'schema': 'consflow-lift-manifest/1', 'run_id': 'readiness-r4-sourced',
                    'inputs': {'sources': [str(ROOT / 'test/tools/sby_unit.sv'), str(design)],
                               'design': [str(design)], 'top': 'sby_unit', 'config': str(config),
                               'include_files': [] if args.plain else [str(header)]},
                    'frontend': {'include_order': [] if args.plain else [str(header.parent)],
                                 'defines': {} if args.plain else {'R4_INPUT_OK': '1'},
                                 'systemverilog': True},
                    'arms': [{'arm_id': 'workflow', 'role': 'workflow',
                              'measurement_scope': 'full'}],
                    'engine': {'name': 'sby', 'method': 'smtbmc', 'solver': 'boolector',
                               'timeout_s': TIMEOUT, 'memory_gb': MEMORY,
                               'ladder': [['prove_d5', 'prove', 5, None],
                                          ['prove_d10', 'prove', 10, None]]}}
        # Save the commands prepare_inputs/generate_jobs actually issue.
        real_run = lift.subprocess.run
        commands = []
        def recording_run(argv, **kwargs):
            completed = real_run(argv, **kwargs)
            commands.append({'argv': argv, 'returncode': completed.returncode,
                             'stdout': completed.stdout, 'stderr': completed.stderr})
            return completed
        lift.subprocess.run = recording_run
        prep = work / 'prepare'
        prep.mkdir()
        ready = lift.prepare_inputs(manifest, manifest['arms'][0], str(prep))
        manifest['inputs'].update(out=ready['out'], products=ready['out'], log=ready['log'])
        effective = Path(ready['log']) / 'effective_config.json'
        # The nondefault applied transport setting must be observable in its log.
        assert '1999' in effective.read_text()
        index = lift.generate_jobs(manifest, ready['out'], ready['log'], str(work / 'jobs'),
                                   'sby_unit.u_dut', 'keep')
        row = next(r for r in index['jobs'] if r['source_entry'] == 'sby_unit.p_stream_sets'
                   and r['instance'] == 'sby_unit.u_dut.u_pe')
        write(work / 'manifest.json', manifest)
        write(work / 'preparation-commands.json', commands)
        lift.subprocess.run = real_run
        if not args.plain:
            # Remove only the guard's define: the same source/include must now fail compilation.
            negative = json.loads(json.dumps(manifest))
            negative['frontend']['defines'] = {}
            negative_work = work / 'negative-missing-define'
            negative_work.mkdir()
            lift.subprocess.run = recording_run
            try:
                lift.prepare_inputs(negative, negative['arms'][0], str(negative_work))
            except SystemExit as exc:
                negative_failure = str(exc)
            else:
                raise AssertionError('missing required define unexpectedly compiled')
            lift.subprocess.run = real_run
            write(work / 'negative-input.json', {'reason': negative_failure, 'command': commands[-1]})
        # Config contrast: change an actually applied setting, leave design/defines intact.
        contrast = work / 'contrast.toml'
        contrast.write_text(config.read_text().replace('1999', '1998'))
        contrasting = json.loads(json.dumps(manifest))
        contrasting['inputs']['config'] = str(contrast)
        contrast_work = work / 'contrast'
        contrast_work.mkdir()
        lift.subprocess.run = recording_run
        contrast_ready = lift.prepare_inputs(contrasting, contrasting['arms'][0], str(contrast_work))
        contrast_log = Path(contrast_ready['log']) / 'effective_config.json'
        assert '1998' in contrast_log.read_text() and sha(contrast_log) != sha(effective)
        contrast_index = lift.generate_jobs(contrasting, contrast_ready['out'], contrast_ready['log'],
                                            str(work / 'contrast-jobs'), 'sby_unit.u_dut', 'keep')
        contrast_row = next(r for r in contrast_index['jobs']
                            if r['source_entry'] == row['source_entry'] and r['instance'] == row['instance'])
        assert contrast_row['job_id'] != row['job_id'], 'effective config must enter Job identity'
        contrast_job = read(work / 'contrast-jobs' / contrast_row['file'])
        assert contrast_job['provenance']['effective_config']['sha256'] == sha(contrast_log)
        write(work / 'config-contrast.json', {'primary_job': row['job_id'],
                                             'contrast_job': contrast_row['job_id'],
                                             'primary_effective': str(effective),
                                             'contrast_effective': str(contrast_log)})
        write(work / 'preparation-commands.json', commands)
        lift.subprocess.run = real_run
        local_stdout, local_command = execute([sys.executable, str(ROOT / 'scripts/engine_adapter.py'),
                                               'run', '--job', str(work / 'jobs' / row['file']),
                                               '--out', str(work / 'local')], work, 'local', True)
        local_path = local_stdout.strip().split('\t')[-1]
        inspect_attempt(local_path, effective, None if args.plain else header, checks)
        _, replay_command = execute([sys.executable, str(ROOT / 'scripts/consflow_lift.py'), 'replay',
                                     '--manifest', str(work / 'manifest.json'), '--arm', 'workflow',
                                     '--attempts', str(work / 'local'), '--work', str(work / 'replay-work'),
                                     '--out', str(work / 'replay.json')], work, 'replay', True)
        replay = read(work / 'replay.json')
        assert replay['candidates'] == 1 and len(replay['chains']) == 1
        chain = replay['chains'][0]
        assert chain['stop_reason'] == 'root-reached'
        assert chain['source_effect']['source_status'] == 'refuted'
        assert chain['root_context']['confirmed']
        assert chain['root_context']['reset']['recognised']
        source_sigma = chain['root_context']['original_source_sigma']
        assert source_sigma['recorded_input_identity']
        assert source_sigma['address_space_bytes'] == BYTES
        # The declared finite read cap is preserved; provenance validation
        # consumes part of that same deadline before the subprocess starts.
        assert source_sigma['requested_cap_s'] == TIMEOUT
        assert 0 < source_sigma['phase_cap_s'] <= TIMEOUT
        if not args.plain:
            assert '-I' in source_sigma['argv'] and 'R4_INPUT_OK=1' in source_sigma['argv']
            assert [str(header), sha(header)] in source_sigma['inputs']
        for rung in chain['ladder']:
            assert rung['source'] == 'executed'
            inspect_attempt(rung['result_ref'], effective, None if args.plain else header, checks)
        assert local_command['elapsed_s'] + replay_command['elapsed_s'] <= 120
        live = local_command['live_process_limits'] + replay_command['live_process_limits']
        capped = [row for row in live if row['address_space'].split()[-3:-1] == [str(BYTES), str(BYTES)]]
        assert capped, 'must observe actual engine child RLIMIT_AS in /proc, beyond metadata'
        write(work / 'summary.json', {'passed': True, 'checks': checks, 'live_capped_processes': capped,
                                     'original_design_sha256': sha(original), 'compiled_copy_sha256': sha(design),
                                     'source': 'test/tools/lift_replay_check.py A2; sby_unit headers document provenance',
                                     'chain': chain['stop_reason'], 'source_status': chain['source_effect']['source_status'],
                                     'note': 'Real chain stops on first decided rung; later-stage reset budget is not exercised.'})
        print('PASS: real replay reaches root; budgets verified; source status=' + chain['source_effect']['source_status'])
    except BaseException as exc:
        write(work / 'failure.json', {'type': type(exc).__name__, 'reason': str(exc), 'completed_checks': checks})
        raise


if __name__ == '__main__':
    main()
