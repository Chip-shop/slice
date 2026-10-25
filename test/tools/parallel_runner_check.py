#!/usr/bin/env python3
"""Check process ownership and admission, without fabricating solver evidence."""
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import run_evaluation as runner
from experiments import parallel_solve as pool


def fixture(path):
    run = object.__new__(runner.Run)
    run.path = Path(path)
    run.state = {'operations': {}}
    run.manifest = {'environment': dict(os.environ), 'tools': {}}
    run.execution_commit = 'controlled-orchestration-only'
    run.config = {'reserve_gb': 0, 'cleanup_s': 2}
    run.retry_failed = False
    return run


class ParallelChecks(unittest.TestCase):
    def test_hard_shared_cap_required(self):
        with self.assertRaises(ValueError):
            pool.hard_limit({'cgroups': {'leaf': {'memory.max': 'max'}}}, 192)
        with self.assertRaises(ValueError):
            pool.hard_limit({'cgroups': {'leaf': {'memory.max': str(256 * pool.GIB)}}}, 192)
        self.assertEqual(pool.hard_limit({'cgroups': {
            'leaf': {'memory.max': 'max'}, 'parent': {'memory.max': str(192 * pool.GIB)}}}, 192),
            192 * pool.GIB)

    def test_admission_reserves_young_workers_and_host(self):
        snapshot = dict(effective_available_bytes=192 * pool.GIB, MemAvailable=230 * pool.GIB)
        self.assertTrue(pool.admission(snapshot, [0] * 6, 24, 30))
        self.assertFalse(pool.admission(snapshot, [0] * 7, 24, 30))
        snapshot['effective_available_bytes'] = 12 * pool.GIB
        self.assertFalse(pool.admission(snapshot, [24 * pool.GIB], 24, 30))
        snapshot.update(effective_available_bytes=192 * pool.GIB, MemAvailable=40 * pool.GIB)
        self.assertFalse(pool.admission(snapshot, [], 24, 30))

    def test_only_coordinator_known_workers_may_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = fixture(tmp)
            first, _ = run.begin_command('a', lambda _: ['true'])
            with self.assertRaises(ValueError):
                run.begin_command('b', lambda _: ['true'])
            second, _ = run.begin_command('b', lambda _: ['true'], concurrent_keys={'a'})
            for key, dest in (('a', first), ('b', second)):
                (dest / 'answer').write_text('controlled process output')
                run.finish_command(key, dest, dict(status='success', cleanup_confirmed=True, wall_s=1), ['answer'])
            self.assertEqual(len(run.state['operations']), 2)
            self.assertIsNotNone(run.previous('a'))

    def test_error_preserves_completed_cleanup_and_cost(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = fixture(tmp)
            dest, _ = run.begin_command('a', lambda _: ['true'])
            with self.assertRaises(RuntimeError):
                run.finish_command('a', dest, dict(status='failed', cleanup_confirmed=True, wall_s=1.5),
                                   error=ValueError('controlled coordinator failure'))
            row = run.state['operations']['a'][-1]
            self.assertTrue(row['cleanup_confirmed'])
            self.assertEqual(row['wall_s'], 1.5)
            self.assertEqual(row['status'], 'failed')

    def test_selection_does_not_start_plena_or_completed_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = fixture(tmp)
            rows = [({'name': name}, dict(id=name, status='ready', job={'path': 'unused'}))
                    for name in ('coral-npu', 'PLENA_full')]
            snapshot = dict(cgroups={'leaf': {'memory.max': str(192 * pool.GIB)}})
            with patch.object(pool, 'memory', return_value=snapshot), \
                 patch.object(runner, 'queues', return_value=rows), \
                 patch.object(runner, 'check_refs'), \
                 patch.object(runner, 'check_existing_result_retry') as retry, \
                 patch.object(run, 'previous', return_value={'status': 'success'}), \
                 patch.object(run, 'begin_command') as begin:
                pool.solve(runner, run, 'direct', 16, 192, 24, ['coral-npu'])
                begin.assert_not_called()
                self.assertEqual(retry.call_count, 1)
                self.assertIn('coral-npu', retry.call_args.args[1])

    def test_coordinator_exception_cannot_claim_completion(self):
        with tempfile.TemporaryDirectory() as tmp:
            run = fixture(tmp)
            snapshot = dict(cgroups={'leaf': {'memory.max': str(192 * pool.GIB)}})
            rows = [({'name': 'unit'}, dict(id='a', status='ready', job={'path': 'unused'}))]
            with patch.object(pool, 'memory', side_effect=[snapshot, ValueError('controlled scan failure')]), \
                 patch.object(runner, 'queues', return_value=rows), \
                 patch.object(runner, 'check_refs'), \
                 patch.object(runner, 'check_existing_result_retry'):
                with self.assertRaisesRegex(ValueError, 'controlled scan failure'):
                    pool.solve(runner, run, 'direct', 2, 192, 24)
            self.assertEqual(run.state['scheduling_runs'][-1]['status'], 'failed')

    def isolation(self, cancel):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            owners = []
            victim = ('import subprocess,sys,time; from pathlib import Path; '
                      'p=subprocess.Popen([sys.executable,"-c","import time; time.sleep(30)"],start_new_session=True); '
                      f'Path({str(root / "grandchild")!r}).write_text(str(p.pid)); time.sleep(30)')
            peer = f'import time; from pathlib import Path; time.sleep(1.2); Path({str(root / "peer-done")!r}).write_text("done")'
            for name, body, limit in (('victim', victim, 30 if cancel else .5), ('peer', peer, 10)):
                dest = root / name
                code = ('import sys; from pathlib import Path; '
                        f'sys.path.insert(0,{str(ROOT / "scripts")!r}); '
                        'import run_evaluation as r; from experiments.artifact_process import execute; '
                        f'execute([sys.executable,"-c",{body!r}],Path({str(dest)!r}),r.ROOT,dict(__import__("os").environ),'
                        f'{limit},1,0,2,r.save,shared_memory=True)')
                owners.append(subprocess.Popen([sys.executable, '-B', '-c', code], start_new_session=True))
            try:
                deadline = time.monotonic() + 5
                while not (root / 'grandchild').exists():
                    if time.monotonic() > deadline:
                        self.fail('controlled grandchild did not start')
                    time.sleep(.02)
                if cancel:
                    owners[0].send_signal(signal.SIGINT)
                for owner in owners:
                    self.assertEqual(owner.wait(timeout=10), 0)
                a = json.loads((root / 'victim/command.json').read_text())
                b = json.loads((root / 'peer/command.json').read_text())
                self.assertEqual(a['status'], 'interrupted' if cancel else 'failed')
                self.assertTrue(a['cleanup_confirmed'])
                self.assertEqual(b['status'], 'success')
                self.assertTrue(b['cleanup_confirmed'])
                self.assertTrue((root / 'peer-done').exists())
                self.assertFalse(Path('/proc/' + (root / 'grandchild').read_text()).exists())
                self.assertFalse({p['pid'] for p in a['owned']} & {p['pid'] for p in b['owned']})
            finally:
                for owner in owners:
                    if owner.poll() is None:
                        owner.send_signal(signal.SIGINT)
                        owner.wait(timeout=10)

    def test_timed_out_worker_does_not_kill_peer(self):
        self.isolation(False)

    def test_cancelled_worker_does_not_kill_peer(self):
        self.isolation(True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
