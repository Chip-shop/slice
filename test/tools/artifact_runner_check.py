#!/usr/bin/env python3
"""Public runner checks. --integration runs only the real discharge unit corpus."""
import argparse
from collections import Counter
import copy
import errno
import json
import os
from pathlib import Path
import signal
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import run_evaluation as runner
from experiments import artifact_process as process


class RunnerChecks(unittest.TestCase):
    def test_writable_snapshot_from_readonly_checkpointed_wal_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.recovery_run(tmp)
            log = Path(tmp) / 'generation/log'
            log.mkdir(parents=True)
            source = log / 'consflow.sqlite'
            db = sqlite3.connect(source)
            db.execute('PRAGMA journal_mode=WAL')
            db.execute('CREATE TABLE content(value INTEGER)')
            db.execute('INSERT INTO content VALUES(17)')
            db.commit()
            db.close()
            original = source.read_bytes()
            self.assertFalse(Path(str(source) + '-shm').exists())
            source.chmod(0o444)
            log.chmod(0o555)
            try:
                target = runner.working_database(run, 'unit', 'full', log)
                db = sqlite3.connect(target)
                self.assertEqual(db.execute('SELECT value FROM content').fetchall(), [(17,)])
                db.execute('INSERT INTO content VALUES(23)')
                db.commit()
                db.close()
                saved = copy.deepcopy(run.state['database_copies'])
                self.assertEqual(runner.working_database(run, 'unit', 'full', log), target)
                self.assertEqual(saved, run.state['database_copies'])
                db = sqlite3.connect(target)
                self.assertEqual(db.execute('SELECT count(*) FROM content').fetchone()[0], 2)
                db.close()
                self.assertEqual(source.read_bytes(), original)
                self.assertFalse(Path(str(source) + '-shm').exists())
                self.assertFalse(Path(str(source) + '-wal').exists())
            finally:
                log.chmod(0o755)
                source.chmod(0o644)

    def test_database_snapshot_includes_committed_wal_transactions(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.recovery_run(tmp)
            log = Path(tmp) / 'generation/log'
            log.mkdir(parents=True)
            source = log / 'consflow.sqlite'
            db = sqlite3.connect(source)
            try:
                db.execute('PRAGMA journal_mode=WAL')
                db.execute('PRAGMA wal_autocheckpoint=0')
                db.execute('CREATE TABLE content(value TEXT)')
                db.execute("INSERT INTO content VALUES('committed-in-wal')")
                db.commit()
                self.assertGreater(Path(str(source) + '-wal').stat().st_size, 0)
                target = runner.working_database(run, 'unit', 'full', log)
                snapshot = sqlite3.connect(target)
                try:
                    self.assertEqual(snapshot.execute('SELECT value FROM content').fetchall(),
                                     [('committed-in-wal',)])
                finally:
                    snapshot.close()
                self.assertEqual(db.execute('SELECT count(*) FROM content').fetchone()[0], 1)
            finally:
                db.close()

    def recovery_run(self, directory):
        run = object.__new__(runner.Run)
        run.path = Path(directory)
        run.state = {'operations': {}}
        run.manifest = {'environment': dict(os.environ), 'tools': {}}
        run.execution_commit = 'controlled-recovery-test'
        run.config = {'reserve_gb': 0, 'cleanup_s': 2}
        run.retry_failed = True
        return run

    def recovery_fixture(self, directory):
        # Controlled orchestration receipts, not hardware or solver evidence.
        run = self.recovery_run(directory)
        key = 'unit/local/selected/first'
        dest = run.path / 'commands' / key / 'try-000'
        result = dest / 'adapter/attempts/controlled/result.json'
        result.parent.mkdir(parents=True)
        result.write_text('{"controlled": "quarantined cleanup snapshot"}\n')
        job_path = run.path / 'job.json'
        runner.save(job_path, {'job_id': 'controlled-job'})
        job_ref = runner.ref(job_path)
        runner.save(result.parent / 'request.json', {'job_id': 'controlled-job'})
        command = dict(status='success', cleanup_confirmed=True, survivors=[],
                       cleanup_error=None, ownership_error=None, wall_s=3.25,
                       cwd=str(ROOT), argv=runner.py('engine_adapter.py', 'run', '--job',
                           str(job_path), '--out', dest / 'adapter'))
        runner.save(dest / 'command.json', command)
        run.state['operations'][key] = [dict(status='failed', directory=str(dest),
            cleanup_confirmed=True, outputs=[], evidence=[runner.ref(result)], wall_s=3.25)]
        return run, key, job_ref, dest, result, command

    def test_result_reader_runtime_error_finalizes_checkpoint(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.recovery_run(tmp)
            def rejected(_):
                raise RuntimeError('controlled output reader rejection')
            with self.assertRaisesRegex(RuntimeError, 'controlled output reader rejection'):
                run.command('output', lambda _: [sys.executable, '-c', 'pass'],
                            {'timeout_s': 5, 'memory_gb': 1}, rejected)
            row = runner.load(run.path / 'state.json')['operations']['output'][-1]
            self.assertEqual(row['status'], 'failed')
            self.assertTrue(row['cleanup_confirmed'])
            self.assertGreater(row['wall_s'], 0)
            self.assertEqual(row['outputs'], [])
            self.assertTrue(row['evidence'])

    def test_execution_exception_does_not_claim_cleanup(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = self.recovery_run(tmp)
            with patch.object(process, 'execute', side_effect=RuntimeError('controlled launch failure')):
                with self.assertRaisesRegex(RuntimeError, 'controlled launch failure'):
                    run.command('launch', lambda _: ['unused'], {'timeout_s': 5, 'memory_gb': 1})
            row = runner.load(run.path / 'state.json')['operations']['launch'][-1]
            self.assertEqual(row['status'], 'failed')
            self.assertFalse(row['cleanup_confirmed'])
            with self.assertRaisesRegex(ValueError, 'ownership'):
                run.previous('launch')

    def test_quarantined_result_can_be_retried_without_rewriting(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, key, job, dest, result, _ = self.recovery_fixture(tmp)
            old = {p: p.read_bytes() for p in (result, result.parent/'request.json', dest/'command.json')}
            with patch.object(runner, 'result_in', side_effect=runner.IncompleteResultCleanup('controlled inner snapshot')):
                run.retry_failed = False
                with self.assertRaisesRegex(ValueError, '--retry-failed'):
                    runner.check_existing_result_retry(run, key, job)
                run.retry_failed = True
                runner.check_existing_result_retry(run, key, job)
            new = run.command(key, lambda p: [sys.executable, '-c',
                'from pathlib import Path; Path(__import__("sys").argv[1]).write_text("done")', str(p/'done')],
                {'timeout_s': 5, 'memory_gb': 1}, ['done'])
            history = run.state['operations'][key]
            self.assertEqual(new.name, 'try-001')
            self.assertEqual(history[-1]['execution_role'], 'infrastructure-recovery')
            self.assertEqual(history[-1]['recovers'], str(dest))
            self.assertGreater(sum(r['wall_s'] for r in history), 3.25)
            self.assertTrue(all(p.read_bytes() == b for p, b in old.items()))

    def test_retry_requires_clean_exact_outer_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, key, job, dest, result, original = self.recovery_fixture(tmp)
            cases = [dict(cleanup_confirmed=False), dict(survivors=[{'pid': 123}]),
                     dict(status='running'), dict(cleanup_error='unreadable'),
                     dict(ownership_error='unreadable'), dict(argv=['another-job']),
                     dict(cwd='/another-root'), dict(wall_s=None)]
            with patch.object(runner, 'result_in', side_effect=runner.IncompleteResultCleanup('controlled')):
                for edits in cases:
                    with self.subTest(edits=edits):
                        runner.save(dest/'command.json', dict(original, **edits))
                        with self.assertRaises(ValueError):
                            runner.check_existing_result_retry(run, key, job)
                runner.save(dest/'command.json', original)
                runner.save(result.parent/'request.json', {'job_id': 'another-job'})
                with self.assertRaisesRegex(ValueError, 'saved request'):
                    runner.check_existing_result_retry(run, key, job)
            self.assertEqual(len(run.state['operations'][key]), 1)

    def test_valid_and_mismatched_results_are_not_retried(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, key, job, _, result, _ = self.recovery_fixture(tmp)
            with patch.object(runner, 'result_in', return_value=(result, {'verdict': 'proved'})):
                with self.assertRaisesRegex(ValueError, 'reconcile'):
                    runner.check_existing_result_retry(run, key, job)
            with patch.object(runner, 'result_in', side_effect=ValueError('mismatched Job')):
                with self.assertRaisesRegex(ValueError, 'mismatched Job'):
                    runner.check_existing_result_retry(run, key, job)
            self.assertEqual(len(run.state['operations'][key]), 1)

    def test_cancelled_result_retry_preserves_prior_receipt_and_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, key, job, dest, result, command = self.recovery_fixture(tmp)
            runner.save(dest/'command.json', dict(command, status='failed', reason='available memory fell below reserve'))
            before = {p: p.read_bytes() for p in (result, result.parent/'request.json', dest/'command.json')}
            cancelled = {'verdict': 'unknown', 'reason': {'code': 'cancelled'}}
            with patch.object(runner, 'result_in', return_value=(result, cancelled)):
                run.retry_failed = False
                with self.assertRaisesRegex(ValueError, '--retry-failed'):
                    runner.check_existing_result_retry(run, key, job)
                run.retry_failed = True
                runner.check_existing_result_retry(run, key, job)
            new = run.command(key, lambda p: [sys.executable, '-c',
                'from pathlib import Path; Path(__import__("sys").argv[1]).write_text("done")', str(p/'done')],
                {'timeout_s': 5, 'memory_gb': 1}, ['done'])
            self.assertEqual(new.name, 'try-001')
            self.assertEqual(run.state['operations'][key][-1]['recovers'], str(dest))
            self.assertGreater(sum(row['wall_s'] for row in run.state['operations'][key]), 3.25)
            self.assertTrue(all(p.read_bytes() == data for p, data in before.items()))

    def test_cancelled_retry_requires_clean_failed_outer_and_matching_job(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, key, job, dest, result, original = self.recovery_fixture(tmp)
            cancelled = {'verdict': 'unknown', 'reason': {'code': 'cancelled'}}
            bad = [dict(status='success'), dict(cleanup_confirmed=False), dict(survivors=[{'pid': 123}]),
                   dict(cleanup_error='unreadable'), dict(ownership_error='unreadable'), dict(argv=['another-job'])]
            with patch.object(runner, 'result_in', return_value=(result, cancelled)):
                for edits in bad:
                    with self.subTest(edits=edits):
                        command = dict(original, status='failed')
                        command.update(edits)
                        runner.save(dest/'command.json', command)
                        with self.assertRaises(ValueError):
                            runner.check_existing_result_retry(run, key, job)
                runner.save(dest/'command.json', dict(original, status='failed'))
                runner.save(result.parent/'request.json', {'job_id': 'another-job'})
                with self.assertRaisesRegex(ValueError, 'saved request'):
                    runner.check_existing_result_retry(run, key, job)

    def test_cancelled_exception_does_not_retry_decisions_or_budget_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, key, job, _, result, _ = self.recovery_fixture(tmp)
            for answer in ({'verdict': v, 'reason': {'code': 'cancelled'}}
                           for v in ('proved', 'refuted', 'bounded-clean')):
                with patch.object(runner, 'result_in', return_value=(result, answer)):
                    with self.assertRaisesRegex(ValueError, 'reconcile'):
                        runner.check_existing_result_retry(run, key, job)
            with patch.object(runner, 'result_in', return_value=(result, {'verdict': 'unknown', 'reason': {'code': 'budget-exhausted'}})):
                with self.assertRaisesRegex(ValueError, 'reconcile'):
                    runner.check_existing_result_retry(run, key, job)

    def test_explicit_cleanup_margin_matches_runner_allowance(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, _, job, dest, _, original = self.recovery_fixture(tmp)
            run.config['cleanup_s'] = 10
            runner.finished_command(dest, job, run.config['cleanup_s'])
            command = dict(original, argv=runner.adapter_command(dest, job, 10))
            runner.save(dest/'command.json', command)
            runner.finished_command(dest, job, run.config['cleanup_s'])
            command['argv'][-1] = '60'
            runner.save(dest/'command.json', command)
            with self.assertRaisesRegex(ValueError, 'outer receipt'):
                runner.finished_command(dest, job, run.config['cleanup_s'])

    def test_reconcile_stale_running_snapshot_retains_cost_and_quarantine(self):
        with tempfile.TemporaryDirectory() as tmp:
            run, key, job, dest, result, _ = self.recovery_fixture(tmp)
            run.state['operations'][key][-1].update(status='running', cleanup_confirmed=False, wall_s=0)
            before = result.read_bytes()
            row = {'id': 'selected', 'job': job, 'retry_job': None}
            with patch.object(runner, 'queues', side_effect=lambda _run, arm:
                              [({'name': 'unit'}, row)] if arm == 'local' else []), \
                 patch.object(runner, 'result_in', side_effect=runner.IncompleteResultCleanup('controlled inner snapshot')):
                with self.assertRaisesRegex(ValueError, 'quarantined'):
                    runner.reconcile(run)
            saved = runner.load(run.path/'state.json')['operations'][key][-1]
            self.assertEqual(saved['status'], 'failed')
            self.assertTrue(saved['cleanup_confirmed'])
            self.assertEqual(saved['wall_s'], 3.25)
            self.assertEqual(result.read_bytes(), before)
            self.assertEqual(runner.load(run.path/'reconciliation.json')['adopted'], [])

    def test_original_source_denominators(self):
        config = runner.load(ROOT / 'config/evaluation-isca.json')
        for design in config['designs']:
            design['spec'] = str(ROOT / design['spec'])
        self.assertEqual([runner.source_inventory(d)['counts']['P'] for d in config['designs']], [21, 277, 203])
        self.assertEqual([runner.source_inventory(d)['counts']['A'] for d in config['designs']], [12, 49, 23])

    def test_only_budget_timeout_retries(self):
        for verdict in ('proved', 'refuted', 'bounded-clean', 'unknown', None):
            for outcome in ('completed', 'error', 'unsupported', 'not-run'):
                for marker in (dict(reason={'code': 'budget-exhausted'}),
                               dict(evidence={'status_token': 'adapter-timeout'})):
                    r = dict(outcome=outcome, verdict=verdict, **marker)
                    self.assertEqual(runner.hit_budget(r), outcome == 'completed'
                                     and verdict in ('unknown', 'bounded-clean'))
                # An unqualified timeout message alone is not total-budget evidence.
                r = dict(outcome=outcome, verdict=verdict, verdict_reason='timeout')
                self.assertFalse(runner.hit_budget(r))
        self.assertFalse(runner.hit_budget(dict(outcome='completed', verdict='unknown', verdict_reason='inconclusive')))

    def test_adapter_prefix_timeout_and_stage_cap_are_distinct(self):
        from engines.raw import RawOutcome
        from engines.verdict import decide_sby
        # Controlled backend records exercise the public verdict mapper; these
        # are not hardware results or experiment evidence.
        for prefix in (False, True):
            stages = [dict(stage='prove_d5', mode='prove', depth=5, status='TIMEOUT',
                           engine_detail={'basecase_completed': prefix})]
            for token in ('timeout', 'adapter-timeout', 'unknown-after-escalation'):
                decision = decide_sby(RawOutcome(status=token, extra={'stage_records': stages}), 'sby')
                result = dict(outcome=decision.outcome, verdict=decision.verdict,
                              verdict_reason=decision.verdict_reason,
                              evidence={'status_token': decision.status_token})
                before = copy.deepcopy(result)
                self.assertEqual(decision.verdict, 'bounded-clean' if prefix else 'unknown')
                self.assertEqual(runner.hit_budget(result), token == 'adapter-timeout')
                self.assertEqual(result, before, 'retry eligibility changed the original verdict')

    def test_unsafe_native_paths_rejected(self):
        for path in ('/tmp/space here', '/tmp/a;id', '/tmp/$(id)', '/tmp/`id`'):
            with self.assertRaises(ValueError):
                runner.tool_path(path)

    def test_unbounded_outer_timeout_is_a_valid_batch_policy(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'unit.sv'
            source.write_text('module unit; endmodule\n')
            config = runner.load(ROOT / 'config/evaluation-isca.json')
            config['designs'] = [dict(name='unit', top='unit', root_instance='unit.u_dut',
                                      spec=str(source), sources=[str(source)], design=[str(source)],
                                      includes=[], generation=dict(timeout_s=1, memory_gb=1))]
            normalized = runner.normalize_config(config, [])
        self.assertIsNone(normalized['budgets']['replay']['stage_timeout_s'])

    def test_seal_excludes_atomic_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = object.__new__(runner.Run)
            run.path = Path(tmp)
            run.state = {'operations': {}}
            (run.path / 'artifact').write_text('published')
            (run.path / 'artifact.tmp.A1b2C3').write_text('partial')
            (run.path / '.veval.tmp.D4e5F6').write_text('partial')
            with patch.object(runner, 'report'):
                runner.seal(run)
            sums = (run.path / 'SHA256SUMS').read_text()
            self.assertIn('artifact\n', sums)
            self.assertNotIn('artifact.tmp.A1b2C3', sums)
            self.assertNotIn('.veval.tmp.D4e5F6', sums)

    def test_pid_exit_race_not_permission_error(self):
        for err in (FileNotFoundError(errno.ENOENT, 'gone'), ProcessLookupError(errno.ESRCH, 'gone')):
            with patch.object(Path, 'read_text', side_effect=err):
                self.assertIsNone(process.identity(123))
        with patch.object(Path, 'read_text', side_effect=PermissionError(errno.EACCES, 'no')):
            with self.assertRaises(PermissionError):
                process.identity(123)

    def execute(self, code, work, timeout=5):
        return process.execute([sys.executable, '-c', code], Path(work), ROOT,
                               os.environ.copy(), timeout, 1, 0, 2, runner.save)

    def test_nonzero_exit_is_not_success(self):
        with tempfile.TemporaryDirectory() as work:
            r = self.execute('raise SystemExit(7)', work)
            self.assertEqual(r['returncode'], 7)
            self.assertEqual(r['status'], 'failed')
            self.assertTrue(r['cleanup_confirmed'])

    def test_detached_grandchild_reaped(self):
        with tempfile.TemporaryDirectory() as work:
            code = "import os,time; p=os.fork(); (os.setsid(),time.sleep(30)) if p==0 else time.sleep(.2)"
            r = self.execute(code, work)
            self.assertEqual(r['status'], 'failed')
            self.assertTrue(r['cleanup_confirmed'])
            self.assertGreaterEqual(len(r['owned']), 2)
            self.assertTrue(all(process.identity(p['pid']) is None for p in r['owned']))

    def test_deadline_is_not_solver_timeout(self):
        with tempfile.TemporaryDirectory() as work:
            r = self.execute('import time; time.sleep(30)', work, timeout=.2)
            self.assertEqual(r['status'], 'failed')
            self.assertIn('not a solver verdict', r['reason'])
            self.assertTrue(r['cleanup_confirmed'])

    def test_sigint_is_cancellation(self):
        with tempfile.TemporaryDirectory() as work:
            r = self.execute('import os,signal,time; os.kill(os.getppid(),signal.SIGINT); time.sleep(30)', work)
            self.assertEqual(r['status'], 'interrupted')
            self.assertTrue(r['cleanup_confirmed'])
            self.assertEqual(r['interrupted_signals'], [signal.SIGINT])

    def test_resume_requires_output_and_finished_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = object.__new__(runner.Run)
            path = Path(tmp) / 'result'
            path.write_text('before')
            run.state = {'operations': {'a': [dict(status='success', outputs=[runner.ref(path)])]}}
            run.retry_failed = False
            self.assertIsNotNone(run.previous('a'))
            path.write_text('after')
            self.assertIsNotNone(run.previous('a'), 'logs are not content-addressed evidence')
            path.unlink()
            with self.assertRaises(ValueError):
                run.previous('a')
            run.state['operations']['b'] = [dict(status='running', cleanup_confirmed=False)]
            run.retry_failed = True
            with self.assertRaises(ValueError):
                run.previous('b')

    def test_only_matching_unsupported_attempt_is_retried(self):
        # Controlled process receipts test scheduling, not hardware behavior.
        from experiments.runtime_update import retry_unsupported
        with tempfile.TemporaryDirectory() as tmp:
            run = object.__new__(runner.Run)
            run.path = Path(tmp)
            run.manifest = {'commit': 'old', 'environment': dict(os.environ)}
            run.execution_commit = 'new'
            run.config = {'reserve_gb': 0, 'cleanup_s': 2}
            run.retry_failed = False
            run.state = {'operations': {}}
            snapshots = {}
            for key, outcome in (('refusal', 'unsupported'), ('proof', 'completed')):
                directory = run.path / 'commands' / key / 'try-000'
                result = directory / 'adapter/attempts/example/result.json'
                result.parent.mkdir(parents=True)
                runner.save(result, {'outcome': outcome, 'reason': {'text': 'fixed relocation cause'}})
                snapshots[result] = result.read_bytes()
                run.state['operations'][key] = [dict(status='success', directory=str(directory),
                    outputs=[runner.ref(result)], cleanup_confirmed=True, execution_commit='old')]
            retry_unsupported(runner, run, 'fixed relocation cause')
            self.assertIsNone(run.previous('refusal'))
            self.assertIsNotNone(run.previous('proof'))
            dest = run.command('refusal', lambda p: [sys.executable, '-c',
                'from pathlib import Path; Path(__import__("sys").argv[1]).write_text("done")', str(p/'done')],
                {'timeout_s': 5, 'memory_gb': 1}, ['done'])
            self.assertEqual(dest.name, 'try-001')
            self.assertEqual(run.state['operations']['refusal'][-1]['execution_commit'], 'new')
            self.assertEqual(run.state['operations']['refusal'][-1]['execution_role'], 'unsupported-recovery')
            self.assertIsNotNone(run.previous('refusal'))
            self.assertTrue(all(p.read_bytes() == data for p, data in snapshots.items()))


def integration():
    # Preserve RTL provenance: use the existing corpus extractor verbatim.
    sys.path.insert(0, str(ROOT / 'test/tools'))
    from lift_run_check import extract_design
    with tempfile.TemporaryDirectory(prefix='consflow_artifact_check_') as tmp:
        work = Path(tmp)
        rtl = extract_design(str(work))
        config = runner.load(ROOT / 'config/evaluation-isca.json')
        config['designs'] = [dict(name='discharge', top='discharge_unit', root_instance='discharge_unit.u_dut',
                                  spec=str(work / 'discharge_boundary.sv'),
                                  sources=[str(work / 'discharge_boundary.sv'), rtl], design=[rtl], includes=[],
                                  generation=dict(timeout_s=30, memory_gb=2))]
        config['reserve_gb'] = 0
        config['budgets']['retry'] = None
        for k in ('local', 'direct', 'replay', 'prepare', 'qualification'):
            config['budgets'][k].update(timeout_s=30, memory_gb=2)
        config['budgets']['replay']['stage_timeout_s'] = None
        config['budgets']['qualification']['read_cap_s'] = 10
        path = work / 'config.json'
        runner.save(path, config)
        out = work / 'run'

        def cli(*args, ok=True):
            cmd = [sys.executable, str(ROOT / 'scripts/run_evaluation.py'), *map(str, args)]
            result = subprocess.run(cmd, cwd='/tmp', capture_output=True, text=True, timeout=180)
            print(result.stdout, end='', flush=True)
            if ok and result.returncode:
                logs = '\n'.join(str(p) + '\n' + p.read_text()[-4000:] for p in out.glob('commands/**/*')
                                 if p.is_file() and p.name in ('stderr.log', 'command.json'))
                raise AssertionError('command failed: %s\n%s\n%s' % (cmd, result.stderr, logs))
            return result

        oss = Path(os.environ.get('OSS_CAD_BIN', '~/.local/oss-cad-suite/bin')).expanduser()
        cvc5 = Path(os.environ.get('CONSFLOW_CVC5_BIN', '/usr/local/bin')).expanduser()
        cli('init', '--config', path, '--out', out, '--allow-dirty',
            '--oss-cad-bin', oss, '--tool-dir', cvc5)
        cli('prepare', '--run', out)
        # Model interruption before the CLI's final SQL import. Never rewrite
        # an already imported successful measurement to manufacture a failure.
        live = runner.Run(out)
        runner.solve(live, 'local', max_jobs=2)
        first = runner.load(out / 'state.json')
        design, selected = next((d, r) for d, r in runner.queues(live, 'local') if r['status'] == 'ready')
        key = design['name'] + '/local/' + selected['id'] + '/first'
        directory = Path(first['operations'][key][-1]['directory'])
        result_path, actual = runner.result_in(directory, selected['job'], live.manifest['tools'])
        control = runner.load(result_path.parent/'control.json')
        receipt = runner.load(directory/'command.json')
        assert control['cleanup_margin_s'] == config['cleanup_s']
        assert receipt['argv'][-2:] == ['--cleanup-margin', str(config['cleanup_s'])]
        assert actual['timing']['budget_s'] == config['budgets']['local']['timeout_s']
        original = result_path.read_bytes()
        for mutation in ('attempt', 'tool'):
            tampered = copy.deepcopy(actual)
            if mutation == 'attempt':
                tampered['identity']['attempt_id'] = 'different-attempt-same-job'
            else:
                tampered['config']['effective']['tool_paths']['yosys'] = '/different/tool/yosys'
            runner.save(result_path, tampered)
            try:
                runner.result_in(directory, selected['job'], live.manifest['tools'])
            except ValueError:
                pass
            else:
                raise AssertionError('accepted wrong ' + mutation)
            finally:
                result_path.write_bytes(original)
        # Controlled wrapper-failure state over a real, unchanged Result:
        # quarantine before explicit reconciliation, without another solve.
        history = first['operations'][key]
        history[-1].update(status='failed', reason='controlled post-Result wrapper failure for runner test')
        # Inject only a controlled cleanup snapshot into this sourced unit's
        # saved Result. The subsequent recovery runs its real, unchanged Job.
        recovered_key = key
        design, selected = next((d, r) for d, r in runner.queues(live, 'local')
                                if r['status'] == 'ready' and
                                d['name'] + '/local/' + r['id'] + '/first' != recovered_key)
        key = design['name'] + '/local/' + selected['id'] + '/first'
        interrupted = first
        directory = Path(interrupted['operations'][key][-1]['directory'])
        result_path, _ = runner.result_in(directory, selected['job'], live.manifest['tools'])
        original_cost = interrupted['operations'][key][-1]['wall_s']
        controlled = runner.load(result_path)
        controlled['timing']['cleanup'] = {'s': 0, 'status': 'incomplete: controlled historical snapshot', 'reaped': []}
        runner.save(result_path, controlled)
        preserved = result_path.read_bytes()
        interrupted['operations'][key][-1].update(status='running', cleanup_confirmed=False, outputs=[], wall_s=0)
        runner.save(out/'state.json', interrupted)
        count = len(list(out.rglob('result.json')))
        refused = cli('run', '--run', out, '--arm', 'local', '--retry-failed', ok=False)
        assert refused.returncode and 'reconcile' in refused.stderr
        assert len(list(out.rglob('result.json'))) == count
        refused = cli('reconcile', '--run', out, ok=False)
        assert refused.returncode and 'quarantined' in refused.stderr
        reconciled = runner.load(out/'reconciliation.json')
        assert recovered_key in reconciled['adopted']
        assert len(list(out.rglob('result.json'))) == count, 'reconcile launched a duplicate solve'
        prior = runner.load(out/'state.json')['operations'][key][-1]
        assert prior['status'] == 'failed' and prior['cleanup_confirmed']
        assert prior['wall_s'] == original_cost
        cli('report', '--run', out)
        quarantined = runner.load(out / 'summary/raw-results.json')
        assert any(r['present_unadopted_results'] for r in quarantined)
        cli('run', '--run', out, '--arm', 'local', '--retry-failed', '--max-jobs', 1)
        repaired = runner.load(out/'state.json')
        new = repaired['operations'][key][-1]
        assert new['status'] == 'success' and new['execution_role'] == 'infrastructure-recovery'
        assert len(repaired['operations'][key]) == 2
        assert repaired['operations'][key][0]['wall_s'] == original_cost
        assert Path(new['directory']) != directory and result_path.read_bytes() == preserved
        assert len(list(out.rglob('result.json'))) == count + 1
        for arm in ('local', 'all-depth', 'ablation', 'direct'):
            cli('run', '--run', out, '--arm', arm)
        finished = runner.load(out/'state.json')
        cli('run', '--run', out, '--arm', 'local')
        assert runner.load(out/'state.json') == finished, 'resume changed completed work'
        cli('qualify', '--run', out, '--arm', 'local')
        cli('replay', '--run', out, '--arm', 'local')
        cli('report', '--run', out)
        rows = runner.load(out / 'summary/raw-results.json')
        if not any(r['verdict'] == 'proved' for r in rows):
            raise AssertionError('no real proof observed: ' + json.dumps(rows)[:5000])
        assert any(r['verdict'] == 'refuted' for r in rows), 'no real refutation observed'
        assert runner.load(out / 'summary/qualification-index.json'), 'missing qualification artifact'
        assert runner.load(out / 'summary/replay-index.json'), 'missing replay artifact'
        assert any(r['arm'] == 'ablation' and r['command_status'] == 'success' for r in rows), 'no nonempty-Am pair executed'
        print('Observed raw results:', dict(Counter((r['outcome'], r['verdict']) for r in rows)))
        print('Observed source states:', dict(Counter(r['status'] for r in runner.load(out / 'summary/source-results.json'))))
        cli('seal', '--run', out)
        assert (out / 'SHA256SUMS').is_file()
        checked = subprocess.run(['sha256sum', '-c', 'SHA256SUMS'], cwd=out, capture_output=True, text=True)
        assert checked.returncode == 0, checked.stderr
        lock = runner.load(out / 'manifest.json')
        lock['config']['budgets']['local']['timeout_s'] += 1
        runner.save(out / 'manifest.json', lock)
        result = cli('run', '--run', out, '--arm', 'local', ok=False)
        assert result.returncode != 0 and 'manifest changed' in result.stderr
        print('Real unit integration: preparation, four arms, resume, fold, replay, report and tamper rejection passed.')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--integration', action='store_true')
    args = p.parse_args()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RunnerChecks)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        sys.exit(1)
    if args.integration:
        integration()
