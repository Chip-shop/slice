#!/usr/bin/env python3
"""Public, serial ConsFlow experiment entry. See scripts/experiments/README-artifact.md.

No historical results or docs/ scripts are executable dependencies. Preparation,
local solving, qualification, replay, and direct solving are separate commands.
Use --out experiment/<run-id> for init and --run experiment/<run-id> thereafter
(relative to the checkout); explicit paths remain required.
"""
import argparse
from collections import Counter
from contextlib import closing, contextmanager
import copy
import csv
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from unittest.mock import patch

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
BUILD = Path(os.environ.get('CONSFLOW_BUILD_DIR', str(ROOT / 'build'))).expanduser().resolve()
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_contract as contract
from experiments import evaluation_measurement as measurement
from experiments import artifact_process

SCHEMA = 'consflow-experiment/1'
SIDES = ('ports-only', 'full', 'isolation')
ARMS = ('local', 'all-depth', 'ablation', 'direct')
PATH_MAPPINGS = []


class IncompleteResultCleanup(RuntimeError):
    """A matching Result is quarantined by its inner cleanup snapshot."""


def relocated(value):
    if isinstance(value, str):
        for old, new in PATH_MAPPINGS:
            if value == old or value.startswith(old + '/'):
                return new + value[len(old):]
    elif isinstance(value, list):
        return [relocated(v) for v in value]
    elif isinstance(value, dict):
        return {k: relocated(v) for k, v in value.items()}
    return value


def load(path):
    return relocated(json.loads(Path(path).read_text()))


def save(path, value):
    contract.atomic_write_json(str(path), value)


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def positive(n, label, zero=False):
    if isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) or (n < 0 if zero else n <= 0):
        raise ValueError('%s must be finite and %s' % (label, 'nonnegative' if zero else 'positive'))
    return n


def ref(path):
    # Ordinary artifacts, not an integrity chain. Jobs still distinguish the
    # target, assumptions, solver configuration and budget of each attempt.
    path = Path(path).absolute()
    return {'path': str(path)}


def check_refs(refs):
    for r in refs:
        if not Path(r['path']).is_file():
            raise ValueError('file missing: ' + r['path'])


def git(*args):
    return subprocess.check_output(['git', '-C', str(ROOT), *args], text=True).strip()


def tool_path(path):
    # Some native/backend command writers do not quote filenames. Refuse this
    # known upstream limitation before launching them, including shell syntax.
    value = str(path)
    if not re.fullmatch(r'[A-Za-z0-9_./+\-]+', value):
        raise ValueError('native/backend paths currently require ASCII without spaces or shell metacharacters: ' + value)
    return value


def runtime_refs(record_hashes=False):
    files = [BUILD / 'veval', BUILD / 'consflow_qualify', BUILD / 'consflow_replay', Path(sys.executable)]
    # Native adapters and Yosys plugins participate in the executed semantics.
    # Record the installed build artifacts alongside the main executable.
    files += sorted(p for p in BUILD.glob('consflow_*') if p.is_file())
    files += sorted((ROOT / 'scripts').rglob('*.py'))
    return [dict(ref(p), sha256=sha(p), bytes=p.stat().st_size) if record_hashes else ref(p)
            for p in dict.fromkeys(files)]


def record_tools(tools, env):
    """Record actual installed binaries once at setup, outside measured work."""
    for name, item in tools.items():
        item['sha256'] = sha(item['path'])
        if name == 'yosys-smtbmc':
            item['version'] = 'bundled with the recorded yosys installation (no --version interface)'
            continue
        try:
            flag = '-V' if name == 'yosys' else '--version'
            v = subprocess.run([item['path'], flag], env=env, capture_output=True, text=True, timeout=5)
            item['version'] = dict(returncode=v.returncode, output=(v.stdout + v.stderr)[:2000])
        except (OSError, subprocess.TimeoutExpired) as exc:
            item['version'] = dict(error=str(exc))


def source_inventory(design):
    """Inventory authored, labelled boundary assertions, before any transport.

    This is a census, not a SystemVerilog semantic parser. Refuse unnamed,
    duplicate or conditional declarations rather than silently losing a row.
    Macros inside an assertion's expression are left to the real frontend.
    """
    path = Path(design['spec'])
    text = re.sub(r'/\*.*?\*/|//[^\n]*', '', path.read_text(), flags=re.S)
    modules = list(re.finditer(r'\bmodule\s+(\w+)\b(.*?)\bendmodule\b', text, re.S))
    found = [m for m in modules if m[1] == design['top']]
    if len(found) != 1:
        raise ValueError('spec must contain exactly one named boundary module: ' + design['top'])
    body = found[0][2]
    if re.search(r'`(?:ifdef|ifndef|elsif|else|endif)\b', body):
        raise ValueError('conditional source declarations need an explicit elaborated census: ' + str(path))
    hits = list(re.finditer(r'\b(\w+)\s*:\s*(assert|assume)\s+property\s*\(', body))
    if len(hits) != len(re.findall(r'\b(?:assert|assume)\s+property\s*\(', body)):
        raise ValueError('all source assertions/assumptions must have unique labels')
    entries = []
    from sby_engine import balanced_end
    for m in hits:
        end = balanced_end(body, m.end() - 1)
        sentence = body[m.start():end + 1]
        kind = 'reset-contract' if m[1].startswith('reset_contract') else 'P' if m[2] == 'assert' else 'A'
        entries.append(dict(entry=design['top'] + '.' + m[1], label=m[1], kind=kind,
                            sha256=hashlib.sha256(sentence.encode()).hexdigest(), statement=sentence))
    if not entries or len({r['entry'] for r in entries}) != len(entries):
        raise ValueError('empty or duplicate source inventory: ' + str(path))
    return dict(source=ref(path), entries=entries,
                counts={k: sum(r['kind'] == k for r in entries) for k in ('A', 'P', 'reset-contract')})


def normalize_config(config, names):
    c = copy.deepcopy(config)
    if c.get('schema') != SCHEMA:
        raise ValueError('expected config schema ' + SCHEMA)
    all_names = [d['name'] for d in c['designs']]
    if len(all_names) != len(set(all_names)) or any(not re.fullmatch(r'[A-Za-z0-9_-]+', n) for n in all_names):
        raise ValueError('design names must be unique safe directory names')
    if names and set(names) - set(all_names):
        raise ValueError('unknown designs: ' + ', '.join(sorted(set(names) - set(all_names))))
    c['designs'] = [d for d in c['designs'] if not names or d['name'] in names]
    if not c['designs']:
        raise ValueError('select at least one design')
    for d in c['designs']:
        for key in ('spec',):
            d[key] = str((ROOT / d[key]).resolve())
        for key in ('sources', 'design', 'includes'):
            d[key] = [str((ROOT / p).resolve()) for p in d.get(key, [])]
        if not d['design'] or d['spec'] not in d['sources']:
            raise ValueError('ordered sources must include spec; ordered design must be nonempty')
        d.setdefault('defines', {})
        d.setdefault('systemverilog', True)
        d['include_files'] = sorted({str(p.resolve()) for folder in d['includes']
                                    for p in Path(folder).rglob('*') if p.is_file()})
        for p in d['includes'] + d['include_files']:
            tool_path(p)
        for p in d['includes']:
            if not Path(p).is_dir():
                raise ValueError('missing include directory: ' + p)
        for p in d['sources'] + d['design'] + [d['spec']]:
            tool_path(p)
            if not Path(p).is_file():
                raise ValueError('missing input (build/netlist generation is explicit): ' + p)
        for key in ('timeout_s', 'memory_gb'):
            positive(d['generation'][key], d['name'] + '.generation.' + key)
    for name in ('local', 'direct', 'replay', 'prepare', 'qualification'):
        for key in ('timeout_s', 'memory_gb'):
            positive(c['budgets'][name][key], name + '.' + key)
    if c['budgets'].get('retry'):
        for k in ('timeout_s', 'memory_gb'):
            positive(c['budgets']['retry'][k], 'retry.' + k)
    positive(c['budgets']['qualification']['read_cap_s'], 'qualification.read_cap_s')
    positive(c['reserve_gb'], 'reserve_gb', zero=True)
    positive(c['cleanup_s'], 'cleanup_s')
    positive(c['generation']['symeval_timeout'], 'symeval_timeout')
    positive(c['generation']['symeval_cone_cap'], 'symeval_cone_cap')
    engine = dict(c['engine'], **c['budgets']['local'])
    stage_timeout = c['budgets']['replay'].get('stage_timeout_s')
    if stage_timeout is not None:
        positive(stage_timeout, 'replay.stage_timeout_s')
    from engines.config import check_combination
    issue = check_combination({'engine': engine})
    if issue:
        raise ValueError('unsupported engine configuration: ' + str(issue))
    if engine['name'] not in ('sby', 'ebmc'):
        raise ValueError('the public experiment runner only accepts real engines')
    return c


def initialize(args):
    global PATH_MAPPINGS
    out = Path(args.out).resolve()
    tool_path(out)
    tool_path(ROOT)
    if out.exists():
        raise ValueError('choose a new output directory; existing runs are never overwritten')
    c = normalize_config(load(args.config), args.design)
    dirty = git('status', '--porcelain', '--untracked-files=no')
    untracked_code = git('ls-files', '--others', '--exclude-standard', 'scripts', 'src', 'config')
    if untracked_code:
        dirty += '\nUntracked runtime/artifact files:\n' + untracked_code
    if dirty and not args.allow_dirty:
        raise ValueError('tracked checkout is dirty; commit first or use --allow-dirty for a development run')
    env = {k: os.environ[k] for k in ('HOME', 'USER', 'LOGNAME', 'TMPDIR') if k in os.environ}
    oss = str(Path(args.oss_cad_bin or os.environ.get('OSS_CAD_BIN', '~/.local/oss-cad-suite/bin')).expanduser().resolve())
    dirs = [str(Path(p).expanduser().resolve()) for p in args.tool_dir]
    for folder in [oss, *dirs]:
        tool_path(folder)
    env.update(PATH=os.pathsep.join(dirs + [oss, os.environ.get('PATH', os.defpath)]),
               OSS_CAD_BIN=oss, PYTHON=sys.executable, LC_ALL='C', LANG='C', PYTHONDONTWRITEBYTECODE='1',
               EBMC_BINARY=os.environ.get('EBMC_BINARY', shutil.which('ebmc') or 'ebmc'))
    env['CONSFLOW_BUILD_DIR'] = str(BUILD)
    env['TMPDIR'] = str(out / 'tmp')
    if os.environ.get('CONSFLOW_RESULT_DB'):
        env['CONSFLOW_RESULT_DB'] = str(Path(os.environ['CONSFLOW_RESULT_DB']).resolve())
    if os.environ.get('CONSFLOW_EXPERIMENT_STORE'):
        env['CONSFLOW_EXPERIMENT_STORE'] = str(Path(os.environ['CONSFLOW_EXPERIMENT_STORE']).resolve())
    for variable, executable in (
            ('CONSFLOW_SVA_MONITOR', 'consflow_sva_monitor'),
            ('CONSFLOW_YOSYS_IDENTIFIER', 'consflow_yosys_identifier'),
            ('CONSFLOW_ARRAY_OBSERVATION', 'consflow_array_observation'),
            ('CONSFLOW_OBSERVATION', 'consflow_observation.so'),
            ('CONSFLOW_LIVE2SAFETY', 'consflow_live2safety.so'),
            ('CONSFLOW_LIVE_TRACE', 'consflow_live_trace')):
        env[variable] = str(BUILD / executable)
    tools = {}
    required = ['cvc5', 'ltl2tgba']
    for name in dict.fromkeys(required):
        # The backend prepends OSS_CAD_BIN when looking up solver programs.
        search = env['PATH'] if name in ('cvc5', 'ltl2tgba') else oss + os.pathsep + env['PATH']
        actual = shutil.which(name, path=search)
        if not actual:
            raise ValueError('required tool unavailable: ' + name + '; use --tool-dir /path/to/bin')
        tools[name] = dict(ref(actual), lookup_path=search)
    from engines.config import tool_lookup
    with patch.dict(os.environ, env, clear=True):
        backend = tool_lookup({'engine': c['engine']}, ebmc_binary=env['EBMC_BINARY'])
    for name, actual in backend.items():
        if not actual:
            raise ValueError('required backend tool unavailable: ' + name)
        tools[name] = ref(actual)
    record_tools(tools, env)
    files = runtime_refs(record_hashes=True)
    for d in c['designs']:
        files += [ref(p) for p in dict.fromkeys(d['sources'] + d['design'] + d['include_files'])]
        d['source_inventory'] = source_inventory(d)
    # Explicit extra assets are recorded once. Do not copy or hash entire
    # tool installations and Python package trees for each experiment.
    dependencies = set()
    for folder in args.dependency_dir:
        p = Path(folder).expanduser().resolve()
        if not p.is_dir():
            raise ValueError('missing dependency directory: ' + str(p))
        dependencies.update(f for f in p.rglob('*') if f.is_file() and '__pycache__' not in f.parts)
    files += [ref(p) for p in sorted(dependencies)] + list(tools.values())
    files = list({r['path']: r for r in files}.values())
    from experiments.remeasure import snapshot_inputs
    out.mkdir(parents=True)
    (out / 'tmp').mkdir()
    mapping, snapshot = snapshot_inputs(sys.modules[__name__], c, out)
    PATH_MAPPINGS = [mapping]
    c, files = relocated(c), relocated(files)
    for design in c['designs']:
        design['source_inventory']['source']['sha256'] = next(
            p['sha256'] for p in snapshot['files'] if p['path'] == design['spec'])
    lock = dict(schema=SCHEMA, config=c, config_source=ref(args.config), root=str(ROOT), output=str(out),
                commit=git('rev-parse', 'HEAD'), tags=git('tag', '--points-at', 'HEAD').splitlines(),
                tracked_changes=dirty, development=bool(dirty or args.allow_dirty), environment=env,
                tools=tools, refs=files, python=sys.version, input_snapshot=snapshot,
                host=dict(platform=platform.platform(), hostname=platform.node(), cpu_count=os.cpu_count(),
                          affinity=sorted(os.sched_getaffinity(0)), memory=measurement.memory()),
                created_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()))
    save(out / 'manifest.json', lock)
    save(out / 'state.json', dict(schema='consflow-experiment-state/1', manifest_sha256=sha(out / 'manifest.json'), operations={}))
    shutil.copyfile(args.config, out / 'config.input.json')
    print('Initialized %s (%s); no transport or solver started.' % (out, ', '.join(d['name'] for d in c['designs'])))
    print('Next: python3 scripts/run_evaluation.py prepare --run ' + str(out))


class Run:
    def __init__(self, path, verify=True, retry_failed=False):
        global PATH_MAPPINGS, BUILD
        self.path = Path(path).resolve()
        self.manifest = json.loads((self.path / 'manifest.json').read_text())
        PATH_MAPPINGS = sorted(self.manifest.get('path_mappings', []), key=lambda p: len(p[0]), reverse=True)
        if self.manifest['environment'].get('CONSFLOW_BUILD_DIR'):
            BUILD = Path(self.manifest['environment']['CONSFLOW_BUILD_DIR'])
        self.state = load(self.path / 'state.json')
        self.config = self.manifest['config']
        self.retry_failed = retry_failed
        override = self.path / 'operator/runtime.json'
        self.runtime = load(override) if override.is_file() else {}
        self.execution_commit = self.runtime.get('commit', self.manifest['commit'])
        if self.state['manifest_sha256'] != sha(self.path / 'manifest.json'):
            raise ValueError('manifest changed; budgets/inputs require a new run')
        if verify:
            if sys.executable != self.manifest['environment']['PYTHON'] or sys.version != self.manifest['python']:
                raise ValueError('Python interpreter differs from the frozen run')
            if self.manifest['root'] != str(ROOT) or self.manifest['output'] != str(self.path):
                raise ValueError('resume at original paths; on another machine initialize a fresh run from config')
            if self.execution_commit != git('rev-parse', 'HEAD'):
                raise ValueError('checkout commit changed; explicitly upgrade-runtime or initialize a new run')

    def flush(self):
        save(self.path / 'state.json', self.state)

    def previous(self, key):
        rows = self.state['operations'].get(key, [])
        if not rows:
            return None
        last = rows[-1]
        check_refs(last.get('evidence', []))
        if last['status'] == 'success':
            check_refs(last['outputs'])
            if last.get('retry_requested'):
                return None
            return last
        if last['status'] == 'running' or not last.get('cleanup_confirmed', False):
            raise ValueError('unfinished/unverified process ownership for %s; inspect its command receipt before any further run' % key)
        if not self.retry_failed and last['status'] != 'not-started':
            raise ValueError('%s previously %s; inspect logs and use --retry-failed to create a new attempt (old files stay)' % (key, last['status']))
        return None

    def command(self, key, make_argv, budget, expected=(), extra_s=0):
        prior = self.previous(key)
        if prior:
            return Path(prior['directory'])
        directory, argv = self.begin_command(key, make_argv)
        timeout_s = budget['timeout_s'] + extra_s if budget['timeout_s'] is not None else None
        result, error = None, None
        try:
            result = artifact_process.execute(argv, directory, ROOT, self.manifest['environment'],
                                              timeout_s, budget['memory_gb'],
                                              self.config['reserve_gb'], self.config['cleanup_s'], save)
        except Exception as exc:
            error = exc
        return self.finish_command(key, directory, result, expected, error)

    def begin_command(self, key, make_argv, concurrent_keys=(), scheduling=None):
        """Only the coordinator owns operation histories; workers own receipts."""
        identity_check_s = 0.0
        for name, rows in self.state['operations'].items():
            if (name not in concurrent_keys and rows
                    and (rows[-1]['status'] == 'running' or not rows[-1].get('cleanup_confirmed', False))):
                raise ValueError('resolve incomplete command before continuing: ' + name)
        history = self.state['operations'].setdefault(key, [])
        directory = self.path / 'commands' / key / ('try-%03d' % len(history))
        directory.mkdir(parents=True, exist_ok=False)
        argv = make_argv(directory)
        row = dict(status='running', directory=str(directory), outputs=[], cleanup_confirmed=False,
                   identity_check_s=identity_check_s, execution_commit=self.execution_commit)
        if history:
            row['execution_role'] = ('unsupported-recovery' if history[-1].get('retry_requested')
                                     else 'infrastructure-recovery')
            row['recovers'] = history[-1]['directory']
        else:
            row['execution_role'] = 'initial-execution'
        if scheduling:
            row['scheduling'] = scheduling
        history.append(row)
        self.flush()
        print('[%s] %s -> %s' % (time.strftime('%H:%M:%S'), key, directory), flush=True)
        return directory, argv

    def finish_command(self, key, directory, result, expected=(), error=None):
        row = self.state['operations'][key][-1]
        if row['directory'] != str(directory):
            raise ValueError('completion does not match the active attempt: ' + key)
        try:
            if result is None:
                raise error or ValueError('worker exited without a receipt')
            if result.get('status') == 'running':
                raise ValueError('worker exited without a terminal receipt')
            row.update(status=result['status'], cleanup_confirmed=result['cleanup_confirmed'], wall_s=result['wall_s'])
            row['reason'] = result.get('reason')
            evidence = [directory / p for p in ('command.json', 'stdout.log', 'stderr.log', 'resources.jsonl')]
            evidence += list((directory / 'adapter/attempts').glob('*/result.json'))
            evidence += list((directory / 'adapter/attempts').glob('*/request.json'))
            row['evidence'] = [ref(p) for p in evidence if p.is_file()]
            if error is not None:
                raise error
            if row['status'] == 'success':
                outputs = list(expected(directory)) if callable(expected) else [directory / p for p in expected]
                if not outputs:
                    raise ValueError('command produced no registered output')
                row['outputs'] = [ref(p) for p in outputs] + row['evidence']
        except Exception as exc:
            # Result readers can raise RuntimeError after execute has already
            # cleaned up. Keep that receipt/cost, but never publish the Result
            # or leave the checkpoint at its provisional running status.
            row.update(status='failed', reason='%s: %s' % (type(exc).__name__, exc), outputs=[])
        finally:
            self.flush()
        if row['status'] != 'success':
            raise RuntimeError('%s: %s (%s); see %s' % (key, row['status'], row.get('reason') or 'command failed', directory / 'command.json'))
        return directory

    def operation_path(self, key):
        reused = self.manifest.get('generation_reuse', {}).get('operations', {}).get(key)
        if reused:
            directory = Path(reused['directory'])
            if not directory.is_dir():
                raise ValueError('reused generation missing: ' + str(directory))
            return directory
        row = self.previous(key)
        if not row:
            raise ValueError('run the prerequisite first: ' + key)
        return Path(row['directory'])


def sync_database(run):
    """Native SQL owns measurement rows; JSON is the current engine exchange."""
    store = Path(run.manifest['environment'].get('CONSFLOW_EXPERIMENT_STORE', str(BUILD / 'consflow_experiment_store')))
    if not store.is_file():
        raise ValueError('build consflow_experiment_store before running experiments')
    db = Path(run.manifest['environment'].get('CONSFLOW_RESULT_DB', str(run.path / 'results.sqlite')))
    if not db.exists():
        subprocess.run([str(store), 'init', '--db', str(db), '--name', run.path.name,
                        '--origin', 'fresh', '--commit', run.manifest['commit']], check=True,
                       env=run.manifest['environment'])
    subprocess.run([str(store), 'import-run', '--db', str(db), '--run', str(run.path),
                    '--origin', 'fresh'], check=True, env=run.manifest['environment'])
    if (run.path / 'summary').is_dir():
        subprocess.run([str(store), 'report', '--db', str(db),
                        '--out', str(run.path / 'summary/sql')], check=True, env=run.manifest['environment'])


@contextmanager
def locked(path):
    with (Path(path) / '.runner.lock').open('a') as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError('another command owns this run directory')
        yield


def py(script, *args):
    return [sys.executable, str(ROOT / 'scripts' / script), *map(str, args)]


def job_args(design, out, log, jobs, config, budget=None):
    argv = py('consflow_jobs.py', '--out', out, '--log', log, '--jobs', jobs,
              '--whole-design', design['root_instance'], '--whole-design-policy', 'keep')
    for p in design['design']:
        argv += ['--design', p]
    for p in design['includes']:
        argv += ['--include', p]
    for p in design['include_files']:
        argv += ['--include-file', p]
    for k, v in design['defines'].items():
        argv += ['--define', k + ('=' + str(v) if v is not None else '')]
    if not design['systemverilog']:
        argv += ['--verilog']
    e = config['engine']
    b = budget or config['budgets']['local']
    return argv + ['--engine', e['name'], '--method', e['method'], '--solver', e['solver'] or 'none',
                   '--timeout', str(b['timeout_s']), '--memory', str(b['memory_gb']), '--ladder', json.dumps(e['ladder'])]


def prepare(run):
    if run.manifest.get('generation_reuse'):
        for key in run.manifest['generation_reuse']['operations']:
            run.operation_path(key)
        print('Generation and preselected queues are reused; no new generation measurement.')
        return
    for design in run.config['designs']:
        for side in SIDES:
            prefix = design['name'] + '/' + side

            def transport(dest):
                g = run.config['generation']
                cfg = dest / 'generation.toml'
                cfg.write_text('symeval = %s\nsymeval_cone_cap = %d\nsymeval_timeout = %s\nenvironment_profile = "%s"\n' %
                               ('false' if side == 'ports-only' else 'true', g['symeval_cone_cap'],
                                g['symeval_timeout'], 'isolation' if side == 'isolation' else 'full'))
                argv = [str(BUILD / 'veval'), 'transport', *design['sources'], '--top', design['top'],
                        '--out', str(dest / 'products'), '--log', str(dest / 'log'), '--config', str(cfg)]
                for p in design['includes']:
                    argv += ['-I', p]
                for k, v in design['defines'].items():
                    argv += ['-D', k + ('=' + str(v) if v is not None else '')]
                if not design['systemverilog']:
                    argv += ['--verilog']
                return argv

            generation = run.command(prefix + '/transport', transport, design['generation'],
                                     lambda d: [d / 'generation.toml', *sorted(p for p in (d / 'products').rglob('*') if p.is_file()),
                                                *sorted((d / 'log').rglob('*.json'))])
            jobs = run.command(prefix + '/jobs', lambda d: job_args(design, generation / 'products',
                               generation / 'log', d / 'jobs', run.config), run.config['budgets']['prepare'],
                               lambda d: sorted((d / 'jobs').glob('*.json')))

            def inventory(dest):
                save(dest / 'source.json', design['source_inventory'])
                point = dict(log=str(generation / 'log'), jobs=str(jobs / 'jobs'),
                             source_inventory=str(dest / 'source.json'), design=design)
                save(dest / 'point.json', point)
                return py('run_evaluation.py', '_inventory', '--point', dest / 'point.json', '--out', dest)

            run.command(prefix + '/inventory', inventory, run.config['budgets']['prepare'],
                        ('inventory.json', 'placements.json', 'coverage-opportunities.json', 'printed-entry-inventory.json'))
        queue_dir = run.command(design['name'] + '/queue',
                                lambda dest: py('run_evaluation.py', '_queue', '--run', run.path,
                                                '--design', design['name'], '--out', dest / 'queue'),
                                run.config['budgets']['prepare'],
                                lambda dest: sorted((dest / 'queue').glob('*.json')))
        run.state.setdefault('queues', {})[design['name']] = ref(queue_dir / 'queue/index.json')
        run.flush()


def retune(job_path, budget, destination):
    job = load(job_path)
    job['engine'].update({k: budget[k] for k in ('timeout_s', 'memory_gb')})
    job['job_id'] = contract.job_id(job)
    issues = contract.validate_job(job)
    if issues:
        raise ValueError('invalid retuned Job: ' + str(issues))
    save(destination, job)
    return destination


def freeze_queue(run, design, base):
    """Freeze eligibility/placement before reading any solver result."""
    base = Path(base)
    base.mkdir(parents=True, exist_ok=True)
    prefix = design['name']
    placements = load(run.operation_path(prefix + '/full/inventory') / 'placements.json')
    empty = run.operation_path(prefix + '/isolation/jobs') / 'jobs'
    empty_index = load(empty / 'index.json')
    empty_lookup = {(r['source_entry'], r['instance'], r['label']): empty / r['file'] for r in empty_index['jobs']}
    queue = []
    refs = []
    for p in placements:
        source = p['source']['entry']
        by_depth = {}
        for c in p['all_candidates']:
            by_depth.setdefault(c['relative_depth'], c)
        choices = [('local', p['selected']), ('direct', by_depth.get(0))]
        choices += [('all-depth', c) for _, c in sorted(by_depth.items(), reverse=True)]
        for arm, candidate in choices:
            token = digest([arm, source, candidate['relative_depth'] if candidate else None])[:24]
            row = dict(id=token, arm=arm, source_entry=source, candidate=candidate,
                       status='ready' if candidate and candidate['job'] else 'unavailable',
                       reason=None if candidate and candidate['job'] else 'no selected complete executable assertion; see E1 placements',
                       attempts=[])
            if row['status'] == 'ready':
                budget = run.config['budgets']['direct' if arm == 'direct' else 'local']
                path = retune(candidate['job_path'], budget, base / (token + '.json'))
                row['job'] = ref(path)
                refs.append(row['job'])
                if arm != 'direct' and run.config['budgets'].get('retry'):
                    retry = retune(path, run.config['budgets']['retry'], base / (token + '-retry.json'))
                    row['retry_job'] = ref(retry)
                    refs.append(row['retry_job'])
            queue.append(row)
            if arm != 'local':
                continue
            ablation = dict(id=digest(['ablation', source])[:24], arm='ablation', source_entry=source,
                            candidate=candidate, status='ineligible', reason='no local Job', attempts=[])
            if row['status'] == 'ready':
                from experiments.evaluation_pair_audit import checked_job, audit
                job, _, _ = checked_job(row['job']['path'])
                am = [a for a in job['premises'] if a['kind'] == 'transported-assume']
                ablation['transported_Am_count'] = len(am)
                ablation['reason'] = 'empty transported Am (excluded from E3 effects)' if not am else 'no matching isolation Job'
                match = empty_lookup.get((candidate['printed_source_entry'], candidate['instance'], candidate['label']))
                if am and match:
                    target = base / (ablation['id'] + '.json')
                    retune(match, run.config['budgets']['local'], target)
                    placement = dict(candidate, kind='field' if candidate['route_evidence']['validated_full_field'] else 'native')
                    placement_path = base / (ablation['id'] + '-placement.json')
                    save(placement_path, placement)
                    try:
                        receipt = audit(row['job']['path'], str(target),
                                        str(run.operation_path(prefix + '/full/transport') / 'log'),
                                        str(run.operation_path(prefix + '/isolation/transport') / 'log'),
                                        str(placement_path), sha(placement_path))
                    except (ValueError, OSError) as exc:
                        receipt = dict(passed=False, reason=str(exc))
                    audit_path = base / (ablation['id'] + '-pair.json')
                    save(audit_path, receipt)
                    refs += [ref(audit_path), ref(placement_path), ref(target)]
                    ablation['pair_audit'] = ref(audit_path)
                    if receipt['passed']:
                        ablation.update(status='ready', reason=None, job=ref(target), control_id=token)
                    else:
                        ablation['reason'] = 'pair audit failed; see receipt'
            queue.append(ablation)
    save(base / 'index.json', dict(schema='consflow-experiment-queue/1',
                                 selection='complete printed assertion before Job readiness; deepest then lexical; one per depth for all-depth',
                                 source_P_denominator=len(placements), rows=queue, refs=refs))


def queues(run, arm):
    for d in run.config['designs']:
        registered = run.state.get('queues', {}).get(d['name'])
        if not registered:
            raise ValueError('prepare has not finished: ' + d['name'])
        check_refs([registered])
        q = load(registered['path'])
        check_refs(q['refs'])
        for row in q['rows']:
            if row['arm'] == arm:
                yield d, row


def result_in(directory, job_ref, tools=None):
    files = list((directory / 'adapter/attempts').glob('*/result.json'))
    if len(files) != 1:
        raise ValueError('expected exactly one Result, found %d in %s' % (len(files), directory))
    r = load(files[0])
    if r.get('identity', {}).get('attempt_id') != files[0].parent.name:
        raise ValueError('Result attempt ID differs from its saved attempt directory')
    job = load(job_ref['path'])
    errors = contract.validate_result(r)
    if errors or r['identity']['job_id'] != job['job_id'] or r['target'] != job['target']:
        raise ValueError('Result does not match the saved Job: ' + str(errors))
    if r['config']['requested'] != job['engine']:
        raise ValueError('Result engine configuration differs from Job')
    if tools is not None:
        actual = (r['config'].get('effective') or {}).get('tool_paths') or {}
        if not actual and r['verdict'] in ('proved', 'refuted', 'bounded-clean'):
            raise ValueError('decided Result has no effective tool identity')
        for name, path in actual.items():
            if name not in tools or path != tools[name]['path']:
                raise ValueError('Result effective tool differs from manifest: ' + name)
    from consflow_lift import require_finished_cleanup
    try:
        require_finished_cleanup(r)
    except RuntimeError as exc:
        raise IncompleteResultCleanup(str(exc)) from exc
    return files[0], r


def adapter_command(directory, job_ref, cleanup_s):
    # The runner already reserves this margin outside the Job's solve budget.
    # Pass it into the adapter too, instead of silently using its 2s default.
    return py('engine_adapter.py', 'run', '--job', job_ref['path'],
              '--out', directory / 'adapter', '--cleanup-margin', cleanup_s)


def finished_command(directory, job_ref, cleanup_s):
    """Bind a final, clean outer receipt to this Job; never signal saved PIDs."""
    command = load(directory / 'command.json')
    expected = py('engine_adapter.py', 'run', '--job', job_ref['path'], '--out', directory / 'adapter')
    # Read old receipts written before the explicit margin was wired through.
    if (command.get('argv') not in (expected, adapter_command(directory, job_ref, cleanup_s))
            or command.get('cwd') != str(ROOT)
            or command.get('status') not in ('success', 'failed', 'interrupted')
            or command.get('cleanup_confirmed') is not True
            or command.get('survivors') != []
            or command.get('cleanup_error') or command.get('ownership_error')):
        raise ValueError('outer receipt does not bind this exact Job and complete cleanup')
    positive(command.get('wall_s'), 'completed command wall time', zero=True)
    requests = list((directory / 'adapter/attempts').glob('*/request.json'))
    job = load(job_ref['path'])
    if len(requests) != 1 or load(requests[0]).get('job_id') != job['job_id']:
        raise ValueError('saved request differs from the selected Job')
    return command


def check_existing_result_retry(run, key, job_ref):
    history = run.state['operations'].get(key, [])
    if not history or history[-1]['status'] == 'success':
        return
    directory = Path(history[-1]['directory'])
    if not list((directory / 'adapter/attempts').glob('*/result.json')):
        return
    try:
        _, answer = result_in(directory, job_ref, run.manifest['tools'])
    except IncompleteResultCleanup:
        if not run.retry_failed:
            raise ValueError('Result cleanup is quarantined for %s; inspect its outer receipt and use --retry-failed' % key)
        run.previous(key)  # Requires a finalized failed row and confirmed cleanup.
        finished_command(directory, job_ref, run.config['cleanup_s'])
        return  # Retain the old Result; Run.command creates a new try directory.
    if answer.get('verdict') == 'unknown' and (answer.get('reason') or {}).get('code') == 'cancelled':
        if not run.retry_failed:
            raise ValueError('cancelled attempt for %s; use --retry-failed after inspecting its command receipt' % key)
        run.previous(key)
        command = finished_command(directory, job_ref, run.config['cleanup_s'])
        if command['status'] not in ('failed', 'interrupted'):
            raise ValueError('cancelled Result requires a failed/interrupted outer command before retry: ' + key)
        return  # Preserve cancellation and spent time; the new attempt gets a new directory.
    raise ValueError('a finalized Result already exists for %s; use reconcile rather than duplicate a valid solve' % key)


def hit_budget(result):
    # A completed prefix survives an attempt timeout as bounded-clean. Only
    # explicit total-budget evidence qualifies: generic helper TIMEOUT can
    # mean that individual rung caps expired while attempt time remained.
    return (result['outcome'] == 'completed'
            and result['verdict'] in ('unknown', 'bounded-clean')
            and ((result.get('reason') or {}).get('code') == 'budget-exhausted'
                 or (result.get('evidence') or {}).get('status_token') == 'adapter-timeout'))


def solve(run, arm, max_jobs=None, designs=None):
    count = 0
    for design, row in queues(run, arm):
        if designs and design['name'] not in designs:
            continue
        if row['status'] != 'ready':
            continue
        for which in ('first', 'retry'):
            if which == 'retry':
                if not row.get('retry_job'):
                    break
                first = run.operation_path(design['name'] + '/' + arm + '/' + row['id'] + '/first')
                _, answer = result_in(first, row['job'], run.manifest['tools'])
                if not hit_budget(answer):
                    break
            job_ref = row['job'] if which == 'first' else row['retry_job']
            check_refs([job_ref])
            job = load(job_ref['path'])
            key = design['name'] + '/' + arm + '/' + row['id'] + '/' + which
            check_existing_result_retry(run, key, job_ref)
            if not run.previous(key) and max_jobs is not None and count >= max_jobs:
                print('Stopped at --max-jobs; remaining work stays not-run.')
                return
            existed = run.previous(key) is not None

            def outputs(dest):
                path, answer = result_in(dest, job_ref, run.manifest['tools'])
                return [path, path.parent / 'request.json']

            run.command(key, lambda dest: adapter_command(dest, job_ref, run.config['cleanup_s']),
                        job['engine'], outputs, extra_s=run.config['cleanup_s'] + 5)
            if not existed:
                count += 1


def reconcile(run):
    """Explicitly adopt valid existing Results; no new engine execution."""
    adopted = []
    refused = []
    for arm in ARMS:
        for d, row in queues(run, arm):
            for which in ('first', 'retry'):
                key = d['name'] + '/' + arm + '/' + row['id'] + '/' + which
                history = run.state['operations'].get(key, [])
                if not history or history[-1]['status'] == 'success':
                    continue
                prior = history[-1]
                directory = Path(prior['directory'])
                if not list((directory / 'adapter/attempts').glob('*/result.json')):
                    continue
                try:
                    job_ref = row['job' if which == 'first' else 'retry_job']
                    check_refs([job_ref])
                    command = finished_command(directory, job_ref, run.config['cleanup_s'])
                    if prior['status'] == 'running' or not prior.get('cleanup_confirmed'):
                        # A crashed output reader may leave a running checkpoint
                        # after the outer supervisor finalized its clean receipt.
                        # Recover the cost and failure state, not a solver verdict.
                        evidence = [directory / p for p in ('command.json', 'stdout.log', 'stderr.log', 'resources.jsonl')]
                        evidence += list((directory / 'adapter/attempts').glob('*/result.json'))
                        evidence += list((directory / 'adapter/attempts').glob('*/request.json'))
                        prior.update(status='failed', cleanup_confirmed=True, wall_s=command['wall_s'],
                                     reason='recovered interrupted checkpoint from completed outer receipt',
                                     evidence=[ref(p) for p in evidence if p.is_file()], outputs=[])
                        run.flush()
                    check_refs(prior['evidence'])
                    path, result = result_in(directory, job_ref, run.manifest['tools'])
                    request = path.parent / 'request.json'
                    if load(request)['job_id'] != load(job_ref['path'])['job_id']:
                        raise ValueError('saved request differs')
                    history.append(dict(status='success', directory=str(directory),
                                        outputs=[ref(path), ref(request), *prior['evidence']], evidence=prior['evidence'],
                                        cleanup_confirmed=True, execution_role='reconciled-existing-result',
                                        recovers=directory.as_posix(), wall_s=0,
                                        note='Explicit reconcile; original command status/cost retained in prior history; no solve'))
                    adopted.append(key)
                except (KeyError, ValueError, OSError, RuntimeError) as exc:
                    refused.append(dict(operation=key, reason=str(exc)))
    run.flush()
    save(run.path / 'reconciliation.json', dict(adopted=adopted, refused=refused))
    print(json.dumps(dict(adopted=adopted, refused=refused)))
    if refused:
        raise ValueError('some Results remain quarantined; see reconciliation.json')


def attempt_roots(run, design, arm):
    roots = []
    for d, row in queues(run, arm):
        if d['name'] != design['name'] or row['status'] != 'ready':
            continue
        for which in ('first', 'retry'):
            key = d['name'] + '/' + arm + '/' + row['id'] + '/' + which
            history = run.state['operations'].get(key, [])
            if not history or history[-1]['status'] != 'success':
                continue
            check_refs(history[-1]['outputs'])
            directory = Path(history[-1]['directory'])
            path, r = result_in(directory, row['job' if which == 'first' else 'retry_job'], run.manifest['tools'])
            roots.append(dict(path=str(directory / 'adapter'), result=ref(path),
                              row=row['id'], source_entry=row['source_entry'], raw=r))
    return roots


def working_database(run, design, side, log):
    """Prepare one writable SQLite snapshot; generation remains read-only."""
    source = (Path(log) / 'consflow.sqlite').resolve()
    key = design + '/' + side
    copies = run.state.setdefault('database_copies', {})
    if key in copies:
        saved = copies[key]
        if saved['source'] != str(source) or not Path(saved['path']).is_file():
            raise ValueError('missing or mismatched qualification database: ' + key)
        return Path(saved['path'])
    if not source.is_file():
        raise ValueError('generation database missing: ' + str(source))
    target = run.path / 'context-databases' / design / side / 'consflow.sqlite'
    target.parent.mkdir(parents=True, exist_ok=True)
    pending = target.with_suffix('.pending')
    for path in (pending, Path(str(pending) + '-wal'), Path(str(pending) + '-shm')):
        path.unlink(missing_ok=True)
    started = time.monotonic()
    wal = Path(str(source) + '-wal')
    # A frozen, checkpointed WAL database may lack its SHM file. Immutable
    # read access avoids trying to create one on the read-only mount. If WAL
    # contains transactions, use SQLite's normal read path and backup API so
    # committed WAL data is included, never silently ignored.
    uri = source.as_uri() + '?mode=ro'
    if not wal.exists() or wal.stat().st_size == 0:
        uri += '&immutable=1'
    try:
        with closing(sqlite3.connect(uri, uri=True)) as original, \
                closing(sqlite3.connect(pending)) as snapshot:
            original.backup(snapshot)
            snapshot.execute('PRAGMA journal_mode=DELETE')
        os.replace(pending, target)
    finally:
        for path in (pending, Path(str(pending) + '-wal'), Path(str(pending) + '-shm')):
            path.unlink(missing_ok=True)
    copies[key] = dict(source=str(source), path=str(target),
                       prepared_wall_s=time.monotonic() - started,
                       execution_commit=run.execution_commit)
    run.flush()
    return target


def qualify(run, arm, designs=None):
    for d in run.config['designs']:
        if designs and d['name'] not in designs:
            continue
        roots = attempt_roots(run, d, arm)
        if not roots:
            print('%s/%s: no completed adapter commands to qualify' % (d['name'], arm))
            continue
        version = digest([r['result'] for r in roots])[:24]
        key = d['name'] + '/' + arm + '/qualify/' + version
        if run.previous(key):
            continue
        side = 'isolation' if arm == 'ablation' else 'full'
        log = run.operation_path(d['name'] + '/' + side + '/transport') / 'log'
        database = working_database(run, d['name'], side, log)
        b = run.config['budgets']['qualification']

        def command(dest):
            save(dest / 'inputs.json', [r['result'] for r in roots])
            return [str(BUILD / 'consflow_qualify'), '--database', str(database),
                    '--log', str(log), '--arm', arm,
                    '--role', 'direct' if arm == 'direct' else 'workflow', '--out', str(dest / 'lift.json'),
                    '--inputs', str(dest / 'inputs.json'), '--qualification-budget-s', str(b['timeout_s']),
                    '--qualification-read-cap-s', str(b['read_cap_s']), '--memory-gb', str(b['memory_gb'])]

        run.command(key, command, b, ('lift.json', 'lift.json.qualification.json', 'inputs.json'), extra_s=30)


def replay(run, arm):
    if arm not in ('local', 'all-depth'):
        raise ValueError('replay starts from local or all-depth, preserving that arm\'s environment')
    for d in run.config['designs']:
        roots = attempt_roots(run, d, arm)
        if not any(r['raw']['outcome'] == 'completed' and r['raw']['verdict'] == 'refuted' for r in roots):
            print('%s/%s: no raw refutation to replay' % (d['name'], arm))
            continue
        version = digest([r['result'] for r in roots])[:24]
        key = d['name'] + '/' + arm + '/replay/' + version
        if run.previous(key):
            continue
        side = 'isolation' if arm == 'ablation' else 'full'
        generation = run.operation_path(d['name'] + '/' + side + '/transport')
        database = working_database(run, d['name'], side, generation / 'log')
        qualification_key = d['name'] + '/' + arm + '/qualify/' + version
        qualification_history = run.state['operations'].get(qualification_key, [])
        if not qualification_history or qualification_history[-1]['status'] != 'success':
            raise ValueError('native replay requires successful qualification for exact input population: ' + qualification_key)
        qualification_dir = Path(qualification_history[-1]['directory'])
        check_refs(qualification_history[-1]['outputs'])
        b = run.config['budgets']['replay']
        jobs_key = d['name'] + '/' + arm + '/replay-jobs/' + version

        def generate_jobs(dest):
            return job_args(d, generation / 'products', generation / 'log', dest / 'jobs', run.config, budget=b)

        jobs_dir = run.command(jobs_key, generate_jobs, run.config['budgets']['prepare'],
                               lambda dest: [dest / 'jobs/index.json', *sorted((dest / 'jobs').glob('*.json'))])
        session = run.path / 'replay-work' / d['name'] / arm / version

        def command(dest):
            save(dest / 'inputs.json', [r['result'] for r in roots])
            return [str(BUILD / 'consflow_replay'), '--database', str(database),
                    '--jobs', str(jobs_dir / 'jobs'), '--work', str(session), '--arm', arm,
                    '--initial-ledger', str(qualification_dir / 'lift.json'), '--runtime', str(ROOT),
                    '--manifest', str(run.path / 'manifest.json'), '--qualifier', str(BUILD / 'consflow_qualify'),
                    '--process-helper', str(ROOT / 'scripts/experiments/replay_process.py')]

        run.command(key, command, dict(timeout_s=b.get('stage_timeout_s'), memory_gb=b['memory_gb']),
                    lambda dest: [session / 'replay.json', dest / 'inputs.json'])


def report(run):
    rows = []
    audits = []
    for arm in ARMS:
        for d, row in queues(run, arm):
            execution_commits = set()
            execution_modes = set()
            output = dict(design=d['name'], arm=arm, source_entry=row['source_entry'], work_id=row['id'],
                          instance=(row.get('candidate') or {}).get('instance'), depth=(row.get('candidate') or {}).get('relative_depth'),
                          eligibility=row['status'], reason=row['reason'], command_status='not-run',
                          outcome=None, verdict=None, attempts=[], wall_s=0, infrastructure_recoveries=0,
                          present_unadopted_results=[])
            for which in ('first', 'retry'):
                key = d['name'] + '/' + arm + '/' + row['id'] + '/' + which
                history = run.state['operations'].get(key, [])
                output['wall_s'] += sum(h.get('wall_s', 0) for h in history)
                output['infrastructure_recoveries'] += sum(h.get('execution_role') == 'infrastructure-recovery' for h in history)
                if not history:
                    continue
                for h in history:
                    check_refs(h.get('evidence', []))
                    execution_commits.add(h.get('execution_commit', run.manifest['commit']))
                    execution_modes.add(h.get('scheduling', {}).get('mode', 'serial'))
                output['command_status'] = history[-1]['status']
                output['command_reason'] = history[-1].get('reason')
                if history[-1]['status'] != 'success':
                    output['present_unadopted_results'] += [ref(p) for p in (Path(history[-1]['directory']) / 'adapter/attempts').glob('*/result.json')]
                if history[-1]['status'] == 'success':
                    check_refs(history[-1]['outputs'])
                    path, r = result_in(Path(history[-1]['directory']), row['job' if which == 'first' else 'retry_job'], run.manifest['tools'])
                    output.update(outcome=r['outcome'], verdict=r['verdict'], verdict_reason=r.get('verdict_reason'))
                    output['attempts'].append(dict(which=which, result=ref(path), outcome=r['outcome'], verdict=r['verdict'],
                                                   elapsed_s=r['timing']['elapsed_s'], budget_s=r['timing']['budget_s'],
                                                   execution_commit=history[-1].get('execution_commit', run.manifest['commit'])))
                    if r['verdict'] == 'refuted':
                        audits.append(dict(design=d['name'], arm=arm, source_entry=row['source_entry'], result=ref(path),
                                           classification='unconfirmed', root_cause=None,
                                           note='Raw local refutation; inspect replay/context before claiming a source bug.'))
            output['execution_commits'] = ','.join(sorted(execution_commits))
            output['execution_modes'] = ','.join(sorted(execution_modes))
            rows.append(output)
    # Qualification and replay are separate snapshots. Do not merge across
    # per-depth placements, arms or input populations into a made-up verdict.
    qualified = []
    replays = []
    source_rows = []
    for key, history in run.state['operations'].items():
        if history[-1]['status'] != 'success':
            continue
        directory = Path(history[-1]['directory'])
        if '/qualify/' in key or '/replay/' in key:
            check_refs(history[-1]['outputs'])
            dest = qualified if '/qualify/' in key else replays
            artifact_path = directory / 'lift.json' if dest is qualified else next(
                Path(row['path']) for row in history[-1]['outputs'] if Path(row['path']).name == 'replay.json')
            dest.append(dict(operation=key, inputs=load(directory / 'inputs.json'), artifact=ref(artifact_path)))
    for design in run.config['designs']:
        for arm in ARMS:
            roots = attempt_roots(run, design, arm)
            version = digest([r['result'] for r in roots])[:24]
            key = design['name'] + '/' + arm + '/qualify/' + version
            current = next((x for x in qualified if x['operation'] == key), None)
            claims = {}
            if current:
                ledger = load(current['artifact']['path'])
                for prop in ledger['properties']:
                    matching = [a for a in prop['arms'] if a['arm_id'] == arm]
                    if len(matching) == 1:
                        claims[prop['entry']] = matching[0]['source']
            for source in design['source_inventory']['entries']:
                if source['kind'] == 'P':
                    source_rows.append(dict(design=design['name'], arm=arm, source_entry=source['entry'],
                                            status=claims.get(source['entry'], {}).get('status', 'missing'),
                                            qualification=claims.get(source['entry']),
                                            evidence=current['artifact'] if current else None,
                                            note=None if current else 'No fold for this exact current Result population.'))
    target = run.path / 'summary'
    target.mkdir(exist_ok=True)
    save(target / 'raw-results.json', rows)
    save(target / 'qualification-index.json', qualified)
    save(target / 'source-results.json', source_rows)
    save(target / 'replay-index.json', replays)
    save(target / 'audit-queue.json', audits)
    columns = ['design', 'arm', 'source_entry', 'instance', 'depth', 'eligibility', 'command_status', 'outcome', 'verdict', 'reason', 'wall_s', 'execution_commits', 'execution_modes']
    with (target / 'raw-results.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(rows)
    with (target / 'source-results.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=['design', 'arm', 'source_entry', 'status', 'note'], extrasaction='ignore')
        writer.writeheader()
        writer.writerows(source_rows)
    e1 = []
    for design in run.config['designs']:
        for side in SIDES:
            directory = run.operation_path(design['name'] + '/' + side + '/inventory')
            key = design['name'] + '/' + side + '/transport'
            original = run.manifest.get('generation_reuse', {}).get('operations', {}).get(key)
            measured = original or run.state['operations'][key][-1]
            e1.append(dict(design=design['name'], side=side, artifact=ref(directory / 'inventory.json'),
                           generation_measurement=dict(reused=bool(original), wall_s=measured.get('wall_s'),
                               execution_commit=measured.get('execution_commit', run.manifest['commit']))))
    save(target / 'generation.json', e1)
    # E3 compares first attempts at the same budget, not a larger retry with
    # the empty-Am arm. Incomplete pairs remain visible without an effect claim.
    lookup = {(r['design'], r['arm'], r['source_entry']): r for r in rows if r['arm'] != 'all-depth'}
    pairs = []
    for d, candidate in queues(run, 'ablation'):
        full = lookup[(d['name'], 'local', candidate['source_entry'])]
        empty = lookup[(d['name'], 'ablation', candidate['source_entry'])]
        first = lambda r: next((a for a in r['attempts'] if a['which'] == 'first'), None)
        pairs.append(dict(design=d['name'], source_entry=candidate['source_entry'],
                          eligibility=candidate['status'], reason=candidate['reason'],
                          pair_audit=candidate.get('pair_audit'), full=first(full), empty=first(empty)))
    save(target / 'ablation-pairs.json', pairs)
    status = dict(Counter(r['command_status'] for r in rows))
    total = sum(r.get('wall_s', 0) for history in run.state['operations'].values() for r in history)
    save(target / 'status.json', dict(work_items=len(rows), command_status=status,
                                    measured_command_wall_s=total,
                                    database_copy_wall_s=sum(r['prepared_wall_s'] for r in run.state.get('database_copies', {}).values()),
                                    generation_reused_from=run.manifest.get('generation_reuse', {}).get('run'),
                                    precommand_identity_check_s=sum(r.get('identity_check_s', 0) for h in run.state['operations'].values() for r in h),
                                    infrastructure_recoveries=sum(r['infrastructure_recoveries'] for r in rows),
                                    wall_basis='all recorded command executions including prior failed/interrupted tries; excludes user pauses',
                                    limitations=['Raw verdicts are conditional local results.',
                                                 'Qualification/replay snapshots identify their exact input population.',
                                                 'E5 root-cause classification is a manual audit, not inferred here.']))
    print(json.dumps(dict(work_items=len(rows), command_status=status, summary=str(target)), ensure_ascii=False))


def seal(run):
    """Relative checksums for archival inspection, including raw engine files."""
    for key, history in run.state['operations'].items():
        if history[-1]['status'] == 'running' or not history[-1].get('cleanup_confirmed', False):
            raise ValueError('cannot seal unverified live work: ' + key)
    report(run)
    lines = []
    for path in sorted(run.path.rglob('*')):
        if path.name in ('.runner.lock', 'SHA256SUMS') or re.search(r'\.tmp\.[A-Za-z0-9_-]+$', path.name):
            continue
        if path.is_symlink() and not path.resolve().is_relative_to(run.path):
            raise ValueError('external symlink cannot be archived self-contained: ' + str(path))
        if path.is_file():
            lines.append('%s  %s\n' % (sha(path), path.relative_to(run.path)))
    (run.path / 'SHA256SUMS').write_text(''.join(lines))
    print('Sealed %d files; verify inside the archived run with: sha256sum -c SHA256SUMS' % len(lines))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='command', required=True)
    worker = sub.add_parser('_parallel-worker', help=argparse.SUPPRESS)
    worker.add_argument('--run', required=True)
    worker.add_argument('--job', required=True)
    worker.add_argument('--directory', required=True)
    pilot = sub.add_parser('pilot', help='small sourced-unit SQLite/retention feasibility run; not the main campaign')
    pilot.add_argument('--out', required=True)
    pilot.add_argument('--native-bin', required=True, help='directory of the recorded native ConsFlow executables')
    pilot.add_argument('--store-bin', required=True, help='native consflow_experiment_store executable')
    pilot.add_argument('--oss-cad-bin', default='~/.local/oss-cad-suite/bin')
    pilot.add_argument('--tool-dir', default='/usr/local/bin')
    pilot.add_argument('--stop-after', help='finish this phase then return; a later invocation resumes')
    pilot.add_argument('--compact', action='store_true', help='remove allowlisted scratch after every consumer finishes')
    adapt = sub.add_parser('adapt', help='adapt an idle relocated campaign; no solver execution')
    adapt.add_argument('--run', required=True)
    adapt.add_argument('--build', required=True)
    adapt.add_argument('--map-path', action='append', default=[], metavar='OLD=NEW')
    adapt.add_argument('--allow-dirty', action='store_true', help='development tests only')
    upgrade = sub.add_parser('upgrade-runtime', help='record a new runtime without redoing existing measurements')
    upgrade.add_argument('--run', required=True)
    upgrade.add_argument('--allow-dirty', action='store_true', help='development tests only')
    retry = sub.add_parser('retry-unsupported', help='schedule only refusals matching a fixed cause')
    retry.add_argument('--run', required=True)
    retry.add_argument('--reason', required=True)
    compact = sub.add_parser('compact', help='release completed attempts\' waveforms and bound logs; run must be idle')
    compact.add_argument('--run', required=True)
    remeasure = sub.add_parser('remeasure', help='reuse generation with frozen inputs and an empty measurement ledger; no engines')
    remeasure.add_argument('--run', required=True, help='previous prepared run')
    remeasure.add_argument('--out', required=True, help='new measurement directory')
    remeasure.add_argument('--build', required=True)
    remeasure.add_argument('--allow-dirty', action='store_true', help='development tests only')
    init = sub.add_parser('init', help='freeze config, inputs and tools; no formal runs')
    init.add_argument('--out', required=True, help='new run directory, e.g. experiment/<run-id> inside the checkout')
    init.add_argument('--config', default=str(ROOT / 'config/evaluation-isca.json'))
    init.add_argument('--design', action='append')
    init.add_argument('--oss-cad-bin')
    init.add_argument('--tool-dir', action='append', default=[], help='prepend executable directory (e.g. pinned cvc5)')
    init.add_argument('--dependency-dir', action='append', default=[], help='record additional installed tool/package paths')
    init.add_argument('--allow-dirty', action='store_true', help='mark as development, not a clean artifact run')
    for name in ('prepare', 'run', 'qualify', 'replay', 'report', 'status', 'check', 'reconcile', 'seal'):
        cmd = sub.add_parser(name)
        cmd.add_argument('--run', required=True, help='existing run directory, e.g. experiment/<run-id>')
        if name in ('prepare', 'run', 'qualify', 'replay'):
            cmd.add_argument('--retry-failed', action='store_true', help='new execution after a safely finalized failure/interruption; retains old evidence')
        if name in ('run', 'qualify', 'replay'):
            cmd.add_argument('--arm', choices=ARMS, required=True)
        if name in ('run', 'qualify'):
            cmd.add_argument('--design', action='append', help='select designs from the frozen queue')
        if name == 'run':
            cmd.add_argument('--max-jobs', type=int, help='stop cleanly after this many new attempts')
            cmd.add_argument('--workers', type=int, default=1, help='direct-only parallel worker slots')
            cmd.add_argument('--pool-memory-gb', type=float, default=192, help='required aggregate cgroup memory ceiling')
            cmd.add_argument('--admission-gb', type=float, default=24, help='startup memory estimate per worker, not an attempt limit')
    inv = sub.add_parser('_inventory', help='internal inventory worker')
    inv.add_argument('--point', required=True)
    inv.add_argument('--out', required=True)
    queue = sub.add_parser('_queue', help='internal queue and pair-audit worker')
    queue.add_argument('--run', required=True)
    queue.add_argument('--design', required=True)
    queue.add_argument('--out', required=True)
    args = p.parse_args()
    if args.command == '_parallel-worker':
        from experiments.parallel_solve import worker
        return worker(sys.modules[__name__], args)
    if args.command == 'upgrade-runtime':
        from experiments.runtime_update import upgrade
        with locked(args.run):
            upgrade(sys.modules[__name__], args)
        return 0
    if args.command == 'remeasure':
        from experiments.remeasure import remeasure
        with locked(args.run):
            remeasure(sys.modules[__name__], args)
        return 0
    if args.command == 'adapt':
        from experiments.continuation import adapt
        with locked(args.run):
            adapt(sys.modules[__name__], args)
        return 0
    if args.command == 'pilot':
        from experiments.sqlite_pilot import run_pilot
        return run_pilot(args)
    if args.command == 'init':
        initialize(args)
        return 0
    if args.command == '_inventory':
        point = load(args.point)
        measurement.inventory(point, Path(args.out))
        return 0
    if args.command == '_queue':
        run = Run(args.run)
        design = next(d for d in run.config['designs'] if d['name'] == args.design)
        freeze_queue(run, design, args.out)
        return 0
    with locked(args.run):
        run = Run(args.run, verify=args.command not in ('report', 'status', 'seal'), retry_failed=getattr(args, 'retry_failed', False))
        if getattr(args, 'design', None):
            names = {d['name'] for d in run.config['designs']}
            if not set(args.design) <= names:
                raise ValueError('unknown selected design: ' + ', '.join(sorted(set(args.design) - names)))
        if args.command == 'retry-unsupported':
            from experiments.runtime_update import retry_unsupported
            if not args.reason.strip():
                raise ValueError('a nonempty refusal reason is required')
            retry_unsupported(sys.modules[__name__], run, args.reason)
        elif args.command == 'compact':
            from experiments.runtime_update import compact
            compact(sys.modules[__name__], run)
        elif args.command == 'check':
            from experiments.continuation import check
            check(sys.modules[__name__], run)
        elif args.command == 'status':
            states = Counter(rows[-1]['status'] for rows in run.state['operations'].values())
            print(json.dumps(dict(operations=dict(states), prepared_designs=list(run.state.get('queues', {}))), indent=2))
        elif args.command == 'prepare':
            prepare(run)
        elif args.command == 'run':
            if args.max_jobs is not None and args.max_jobs <= 0:
                raise ValueError('--max-jobs must be positive')
            if args.workers < 1:
                raise ValueError('--workers must be positive')
            if args.workers > 1:
                from experiments.parallel_solve import solve as parallel_solve
                positive(args.pool_memory_gb, '--pool-memory-gb')
                positive(args.admission_gb, '--admission-gb')
                parallel_solve(sys.modules[__name__], run, args.arm, args.workers,
                               args.pool_memory_gb, args.admission_gb, args.design, args.max_jobs)
            else:
                solve(run, args.arm, args.max_jobs, args.design)
        elif args.command == 'qualify':
            qualify(run, args.arm, args.design)
        elif args.command == 'replay':
            replay(run, args.arm)
        elif args.command == 'reconcile':
            reconcile(run)
        elif args.command == 'seal':
            seal(run)
        else:
            report(run)
        if args.command not in ('status', 'check', 'seal'):
            sync_database(run)
    return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, KeyError, subprocess.CalledProcessError) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        sys.exit(2)
    except KeyboardInterrupt:
        print('Interrupted; no new work will be started.', file=sys.stderr)
        sys.exit(130)
