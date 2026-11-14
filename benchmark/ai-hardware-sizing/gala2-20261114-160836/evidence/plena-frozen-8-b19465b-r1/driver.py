#!/usr/bin/env python3
"""Measure an entire fixed top, without a property-specific reduction.

Arithmetic is bit-mapped before AIG conversion. Inferred memories remain
memories and are counted separately; unresolved cells prevent a complete count.
"""
import argparse
import collections
import datetime
import hashlib
import json
import re
import subprocess
import time
from pathlib import Path


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def save(path, obj):
    tmp = path.with_suffix(path.suffix + '.tmp')
    tmp.write_text(json.dumps(obj, indent=2) + '\n')
    tmp.replace(path)


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def integer(value):
    if "'" in value:
        _, bits = value.split("'", 1)
        if not re.fullmatch('[01]+', bits):
            raise ValueError('nonconstant width/size ' + value)
        return int(bits, 2)
    return int(value)


def category(kind):
    low = kind.lower()
    if kind in ('$mem', '$mem_v2'):
        return 'memory'
    if kind.startswith('$') and ('latch' in low or kind in ('$sr', '$_SR_PP_', '$_SR_NN_', '$_SR_PN_', '$_SR_NP_')):
        return 'latch'
    if kind.startswith('$') and ('dff' in low or kind in ('$ff', '$_FF_')):
        return 'ff'
    if kind in ('$_AND_', '$_NOT_'):
        return 'logic'
    return 'residual'


def summarize(out, top):
    stat = json.loads((out / 'stat.json').read_text())
    modules = {k.lstrip('\\'): v for k, v in stat['modules'].items()}
    counts = modules[top]['num_cells_by_type']
    if 'design' in stat:
        assert stat['design']['num_cells_by_type'] == counts, 'top must be flattened'
    assert modules[top].get('num_processes', 0) == 0
    state_counts = collections.Counter()
    bits = collections.Counter()
    cell = None
    module = None
    with (out / 'state.rtlil').open() as f:
        for raw in f:
            line = raw.strip()
            if line.startswith('module '):
                module = line.split(maxsplit=1)[1].lstrip('\\')
            elif line.startswith('cell '):
                cell = {'kind': line.split(maxsplit=2)[1].lstrip('\\'), 'parameters': {}}
            elif cell is not None and line.startswith('parameter '):
                parts = line.split()
                i = next(i for i, p in enumerate(parts) if p.startswith('\\'))
                cell['parameters'][parts[i].lstrip('\\')] = parts[i + 1]
            elif line == 'end' and cell is not None:
                assert module == top, ('unflattened state module', module)
                kind, params = cell['kind'], cell['parameters']
                cat = category(kind)
                state_counts[kind] += 1
                if cat == 'memory':
                    bits['memory_bits'] += integer(params['WIDTH']) * integer(params['SIZE'])
                elif cat in ('ff', 'latch'):
                    width = integer(params['WIDTH']) if 'WIDTH' in params else 1 if kind.startswith('$_') else None
                    assert width is not None, ('missing width', kind)
                    bits[cat + '_bits'] += width
                else:
                    raise ValueError('Unexpected state cell ' + kind)
                cell = None
    for kind, n in counts.items():
        if category(kind) in ('ff', 'latch', 'memory'):
            assert state_counts[kind] == n, ('state/stat mismatch', kind, state_counts[kind], n)
    residual = {k: v for k, v in counts.items() if category(k) == 'residual'}
    return {
        'and2': counts.get('$_AND_', 0), 'inverters': counts.get('$_NOT_', 0),
        'flipflop_bits': bits['ff_bits'], 'latch_bits': bits['latch_bits'],
        'memory_bits': bits['memory_bits'], 'residual_cells': residual,
        'complete_logic_mapping': not residual,
        'total_cells_including_storage': sum(counts.values()), 'cells_by_type': counts,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('out', type=Path)
    args = ap.parse_args()
    out = args.out.resolve()
    manifest = json.loads((out / 'manifest.json').read_text())
    assert not (out / 'result.json').exists(), 'Do not overwrite a result'
    assert not (out / 'yosys.log').exists(), 'Use a new directory for another attempt'
    top = manifest['top']
    assert re.fullmatch('[A-Za-z_][A-Za-z_0-9]*', top)
    sources = out / 'sources.f'
    assert not any(c.isspace() for c in str(sources)), 'slang command-file path must have no spaces'
    q = lambda p: '"' + str(p).replace('\\', '\\\\').replace('"', '\\"') + '"'
    frontend = manifest.get('frontend', 'slang')
    parameters = manifest.get('parameters', {})
    for key, value in parameters.items():
        assert re.fullmatch('[A-Za-z_][A-Za-z_0-9]*', key)
        assert re.fullmatch('-?[0-9]+', str(value))
    if frontend == 'slang':
        read_command = 'read_slang --top ' + top + ' -j 4 --ignore-assertions -DSYNTHESIS -f ' + str(sources)
        options = manifest.get('frontend_options', [])
        assert all(x in ('--single-unit', '--libraries-inherit-macros', '--relax-enum-conversions', '--allow-use-before-declare', '--allow-dup-initial-drivers', '--keep-hierarchy', '--ignore-timing', '--allow-bare-value-param-assigment', '-Wno-error=duplicate-definition') for x in options)
        read_command += ''.join(' ' + x for x in options)
        read_command += ''.join(' -G' + key + '=' + str(value) for key, value in parameters.items())
    elif frontend == 'verilog':
        args = ['read_verilog', '-sv', '-DSYNTHESIS']
        for line in sources.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith(('#', '//')):
                continue
            if line.startswith('+incdir+'):
                for incdir in line[len('+incdir+'):].split('+'):
                    assert not any(c.isspace() for c in incdir)
                    args.append('-I' + incdir)
            elif line.startswith('+define+'):
                args.extend('-D' + v for v in line[len('+define+'):].split('+'))
            else:
                args.append(q(line))
        read_command = ' '.join(args)
        if parameters:
            read_command += '\n' + ' '.join(['chparam', *[x for key, value in parameters.items() for x in ('-set', key, str(value))], top])
    else:
        raise ValueError('unknown frontend ' + frontend)
    script = '\n'.join([
        read_command,
        'hierarchy -check -top ' + top,
        'proc', 'flatten', 'hierarchy -check -top ' + top,
        'synth -top ' + top + ' -noabc -nofsm -noshare -run coarse:coarse',
        'tee -o ' + q(out / 'coarse-stat.json') + ' stat -json -top ' + top,
        'write_verilog -noattr ' + q(out / 'coarse.v'),
        'techmap', 'opt -fast', 'aigmap', 'opt_clean',
        'hierarchy -check -top ' + top,
        'dump -m -o ' + q(out / 'state.rtlil') + ' t:$*dff* t:$ff t:$*latch* t:$sr t:$mem* t:$_*DFF* t:$_*LATCH* t:$_SR_* t:$_FF_',
        'tee -o ' + q(out / 'stat.json') + ' stat -json -top ' + top,
        'write_verilog -noattr -noexpr ' + q(out / 'mapped.v'),
        'check', '',
    ])
    (out / 'measure.ys').write_text(script)
    command = [
        '/usr/bin/time', '-v', '-o', str(out / 'time.txt'),
        manifest['yosys'], '-Q', '-T', '-m', manifest['slang_plugin'],
        '-l', str(out / 'yosys.log'), '-s', str(out / 'measure.ys'),
    ]
    save(out / 'command.json', command)
    started = time.monotonic()
    status = {'status': 'running', 'started_utc': now(), 'top': top, 'commit': manifest['commit']}
    save(out / 'status.json', status)
    with (out / 'stdout.log').open('w') as log:
        p = subprocess.run(command, cwd=out, stdout=log, stderr=subprocess.STDOUT)
    # Read while this service is still alive, before systemd removes its cgroup.
    cgroup = next(line.split('::', 1)[1] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::'))
    cgroot = Path('/sys/fs/cgroup') / cgroup.lstrip('/')
    resources = {'cgroup': cgroup, 'observed_utc': now()}
    for key in ('memory.current', 'memory.peak', 'memory.max', 'memory.swap.max', 'memory.events', 'cpu.stat'):
        f = cgroot / key
        if f.exists():
            resources[key] = f.read_text().strip()
    save(out / 'resources.json', resources)
    status.update(finished_utc=now(), wall_s=time.monotonic() - started, returncode=p.returncode)
    if p.returncode:
        status['status'] = 'failed'
        save(out / 'status.json', status)
        raise SystemExit(p.returncode)
    result = summarize(out, top)
    with (out / 'yosys.log').open('rb') as f:
        f.seek(max(0, (out / 'yosys.log').stat().st_size - 100000))
        tail = f.read().decode(errors='replace')
    problems = re.findall(r'Found (?:and reported )?(\d+) problems', tail)
    result['structural_check_problems'] = int(problems[-1]) if problems else None
    result['frontend'] = frontend
    result.update(design=manifest['design'], commit=manifest['commit'], top=top,
                  snapshot_year=manifest['measurement_snapshot_year'], wall_s=status['wall_s'],
                  completed_utc=now(), property_specific_reduction=False,
                  memory_policy=manifest['memory_policy'], netlist_files={}, tool_version=manifest['yosys_version'])
    for name in ('coarse.v', 'mapped.v'):
        p = out / name
        with p.open('rb') as f:
            lines = sum(block.count(b'\n') for block in iter(lambda: f.read(4 * 1024 * 1024), b''))
        result['netlist_files'][name] = {'bytes': p.stat().st_size, 'lines': lines, 'sha256': digest(p)}
    for name, sha in manifest['file_hashes'].items():
        assert digest(Path(name)) == sha, ('input changed', name)
    result['input_hashes_verified'] = True
    save(out / 'result.json', result)
    # User requested cleanup after measurements. Retain scripts, source hashes,
    # narrow state evidence, stat JSON, logs and resource measurements.
    cleanup = {'utc': now(), 'reason': 'user requested removal of reproducible bulky intermediates after data verification', 'deleted': []}
    for name in ('coarse.v', 'mapped.v'):
        p = out / name
        assert digest(p) == result['netlist_files'][name]['sha256']
        cleanup['deleted'].append({'path': str(p), **result['netlist_files'][name]})
        p.unlink()
    for name in ('state.rtlil', 'yosys.log', 'stdout.log'):
        p = out / name
        if p.stat().st_size > 1024 * 1024:
            original = digest(p)
            subprocess.run(['zstd', '-q', '-3', '-T1', '--keep', str(p)], check=True)
            z = subprocess.Popen(['zstd', '-qdc', str(p) + '.zst'], stdout=subprocess.PIPE)
            h = hashlib.sha256()
            for block in iter(lambda: z.stdout.read(4 * 1024 * 1024), b''):
                h.update(block)
            assert z.wait() == 0 and h.hexdigest() == original, 'archive hash mismatch'
            cleanup['deleted'].append({'path': str(p), 'bytes': p.stat().st_size, 'sha256': original, 'retained_zstd': str(p) + '.zst'})
            p.unlink()
    save(out / 'cleanup.json', cleanup)
    status['status'] = 'finished'
    status['complete_logic_mapping'] = result['complete_logic_mapping']
    save(out / 'status.json', status)
    print(json.dumps(result), flush=True)


if __name__ == '__main__':
    main()
