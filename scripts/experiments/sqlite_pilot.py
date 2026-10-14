"""Small real pipeline for measuring SQLite persistence and file retention.

Python only assembles commands and manages their work directories. The native
store owns result interpretation, SQLite writes, status queries and reports.
Legacy engine JSON is temporary interchange; this is not a production runner.
"""
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

from experiments import artifact_process

ROOT = Path(__file__).resolve().parents[2]
PHASES = (
    ('prepare', ('prepare',)),
    ('local', ('run', '--arm', 'local')),
    ('ablation', ('run', '--arm', 'ablation')),
    ('qualify-local', ('qualify', '--arm', 'local')),
    ('replay-local', ('replay', '--arm', 'local')),
    ('all-depth', ('run', '--arm', 'all-depth')),
    ('qualify-all-depth', ('qualify', '--arm', 'all-depth')),
    ('replay-all-depth', ('replay', '--arm', 'all-depth')),
    ('direct', ('run', '--arm', 'direct')),
    ('qualify-direct', ('qualify', '--arm', 'direct')),
    ('report', ('report',)),
)


def _save(path, value):
    # This writer serves only the existing process helper's exchange receipts.
    Path(path).write_text(json.dumps(value, indent=2) + '\n')


def _inputs(out):
    """Reuse the existing sourced-corpus extractor without changing properties."""
    inputs = out / 'inputs'
    config_path = inputs / 'config.json'
    if config_path.exists():
        return config_path
    inputs.mkdir(exist_ok=True)
    sys.path.insert(0, str(ROOT / 'test/tools'))
    from lift_run_check import extract_design
    rtl = extract_design(str(inputs))
    boundary = str(inputs / 'discharge_boundary.sv')
    config = json.loads((ROOT / 'config/evaluation-isca.json').read_text())
    config['designs'] = [dict(name='discharge', top='discharge_unit',
                              root_instance='discharge_unit.u_dut', spec=boundary,
                              sources=[boundary, rtl], design=[rtl], includes=[],
                              generation=dict(timeout_s=30, memory_gb=2))]
    config['budgets']['retry'] = None
    for name in ('local', 'direct', 'replay', 'prepare', 'qualification'):
        config['budgets'][name].update(timeout_s=30, memory_gb=2)
    config['budgets']['replay']['stage_timeout_s'] = None
    config['budgets']['qualification']['read_cap_s'] = 10
    config['reserve_gb'] = 30
    _save(config_path, config)
    return config_path


def run_pilot(args):
    out = Path(args.out).resolve()
    native = Path(args.native_bin).expanduser().resolve()
    store = Path(args.store_bin).expanduser().resolve()
    if not store.is_file() or not (native / 'veval').is_file():
        raise ValueError('build the native store and supply recorded native executables first')
    if args.stop_after and args.stop_after not in {name for name, _ in PHASES}:
        raise ValueError('unknown pilot phase: ' + args.stop_after)
    out.mkdir(parents=True, exist_ok=True)
    db = out / 'results.sqlite'
    if not db.exists() and any(out.iterdir()):
        raise ValueError('missing results.sqlite in a nonempty pilot directory; choose a fresh output')
    env = os.environ.copy()
    env.update(CONSFLOW_BUILD_DIR=str(native), PYTHONDONTWRITEBYTECODE='1',
               TMPDIR=str(out / 'tmp'))
    (out / 'tmp').mkdir(exist_ok=True)
    log = out / 'workflow.txt'

    def invoke(argv, capture=False):
        argv = list(map(str, argv))
        with log.open('a') as transcript:
            transcript.write('COMMAND ' + shlex.join(argv) + '\n')
            transcript.flush()
            if capture:
                return subprocess.check_output(argv, cwd=ROOT, env=env, text=True).strip()
            subprocess.run(argv, cwd=ROOT, env=env, stdout=transcript,
                           stderr=subprocess.STDOUT, check=True)

    def sql(command, *flags, capture=False):
        return invoke([store, command, '--db', db, *flags], capture=capture)

    def completed(stage):
        return sql('stage-status', '--stage', stage, capture=True) == 'completed'

    def mark(stage):
        sql('mark-stage', '--stage', stage, '--status', 'completed')

    if not db.exists():
        commit = subprocess.check_output(['git', '-C', ROOT, 'rev-parse', 'HEAD'], text=True).strip()
        sql('init', '--name', 'discharge-sqlite-pilot', '--origin', 'fresh', '--commit', commit)

    scratch = out / 'scratch'
    if not completed('pipeline-complete'):
        if scratch.exists() and not all((scratch / name).is_file()
                                       for name in ('manifest.json', 'state.json')):
            raise ValueError('incomplete pilot lost its scratch manifest/state; refusing reinitialization')
        config = _inputs(out)
        runner = [sys.executable, '-B', str(ROOT / 'scripts/run_evaluation.py')]
        if not (scratch / 'manifest.json').exists():
            invoke([*runner, 'init', '--out', scratch, '--config', config,
                    '--allow-dirty', '--oss-cad-bin', Path(args.oss_cad_bin).expanduser(),
                    '--tool-dir', Path(args.tool_dir).expanduser()])
        for name, command in PHASES:
            if completed(name):
                print('pilot: reuse completed phase ' + name, flush=True)
            else:
                print('pilot: ' + name, flush=True)
                receipts = out / 'phase-work' / name
                receipts.mkdir(parents=True, exist_ok=True)
                prior = sorted(receipts.glob('try-*'))
                if prior:
                    prior_receipt = prior[-1] / 'command.json'
                    if not prior_receipt.is_file():
                        raise ValueError('previous phase has no ownership/cleanup receipt: ' + str(prior[-1]))
                    status = json.loads(prior_receipt.read_text())
                    if status['status'] == 'running' or not status.get('cleanup_confirmed'):
                        raise ValueError('previous phase cleanup is unconfirmed: ' + str(prior[-1]))
                    if name != 'prepare':
                        # A completed engine Result may survive a failed outer
                        # wrapper. Existing reconciliation adopts it without
                        # launching a duplicate solve, or refuses ambiguity.
                        invoke([*runner, 'reconcile', '--run', scratch])
                # Retry receipts never overwrite a previous execution's files.
                attempt = len(prior)
                receipt = receipts / ('try-%03d' % attempt)
                receipt.mkdir()
                argv = [*runner, *command, '--run', str(scratch)]
                with log.open('a') as transcript:
                    transcript.write('PHASE ' + name + ': ' + shlex.join(argv) + '\n')
                # Serial unit work: each inner attempt has 2 GiB/30 s, while
                # this outer envelope bounds the combined phase process tree.
                result = artifact_process.execute(argv, receipt, ROOT, env,
                                                  None, 8, 30, 10, _save)
                if result['status'] != 'success' or not result.get('cleanup_confirmed'):
                    raise RuntimeError('pilot phase ' + name + ' stopped; inspect ' + str(receipt))
                if name != 'prepare':
                    sql('import-run', '--run', scratch, '--origin', 'fresh')
                mark(name)
            if args.stop_after == name:
                print('pilot: stopped at completed phase boundary ' + name, flush=True)
                return 0
        sql('import-run', '--run', scratch, '--origin', 'fresh')
        sql('report', '--out', out / 'report-before-cleanup')
        mark('pipeline-complete')

    if args.compact and not completed('compacted'):
        # Every actual consumer, including qualification/replay, has finished.
        # Keep canonical input Jobs/configs, product SV, traces and small logs.
        # Only this newly generated pilot tree is eligible; historical runs
        # are never passed to this function or altered by it.
        names = {'result.json', 'state.json',
                 'observation-before.json', 'observation-after.json', 'observation-routed.json',
                 'observation-before.il', 'observation-after.il', 'observation-routed.il'}
        model_names = {'design.json', 'design.il', 'design_prep.il', 'design_smt2.smt2'}
        removed = out / 'pruned.tsv'
        with removed.open('a') as handle:
            for path in sorted(scratch.rglob('*')):
                if not path.is_file() or path.is_symlink():
                    continue
                # These are SBY-generated model files, never input netlists.
                generated_model = (path.name in model_names and path.parent.name == 'model'
                                   and path.parents[1].name.endswith('.work')
                                   and path.parents[2].name == 'engine'
                                   and path.parents[4].name == 'attempts')
                if (path.name not in names and not generated_model) or not path.resolve().is_relative_to(scratch):
                    continue
                if path.name == 'state.json' and path != scratch / 'state.json':
                    continue
                if path.name == 'result.json' and path.parent.parent.name != 'attempts':
                    continue
                relative = path.relative_to(scratch).as_posix()
                size = path.stat().st_size
                # Mark before unlink: a process interruption can leave a
                # harmless redundant file, never an undeclared missing one.
                sql('mark-pruned', '--path', relative)
                handle.write('%s\t%d\n' % (relative, size))
                handle.flush()
                path.unlink()
        mark('compacted')
    sql('report', '--out', out / 'report')
    print('pilot: completed; SQLite report at ' + str(out / 'report'), flush=True)
    return 0
