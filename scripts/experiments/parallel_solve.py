"""Memory-aware process orchestration; workers never write the campaign ledger."""
from collections import deque
from pathlib import Path
import signal
import subprocess
import time

from experiments.evaluation_measurement import memory

GIB = 1024 ** 3


def hard_limit(snapshot, requested_gb):
    limits = [int(row['memory.max']) for row in snapshot['cgroups'].values()
              if row.get('memory.max', 'max') != 'max']
    if snapshot.get('controller_gap') or not limits or min(limits) > requested_gb * GIB:
        raise ValueError('parallel execution needs an aggregate cgroup memory.max at or below --pool-memory-gb')
    return min(limits)


def admission(snapshot, live_rss, estimate_gb, reserve_gb, margin_gb=8):
    """Reserve startup headroom while tasks have not reached their working set."""
    estimate = estimate_gb * GIB
    startup_reserve = sum(max(0, estimate - rss) for rss in live_rss)
    available = min(snapshot['effective_available_bytes'] - margin_gb * GIB,
                    snapshot['MemAvailable'] - reserve_gb * GIB)
    return available >= startup_reserve + estimate


def worker(runner, args):
    run = runner.Run(args.run)
    directory = Path(args.directory).resolve()
    if not directory.is_relative_to(run.path / 'commands'):
        raise ValueError('worker directory must be inside the campaign commands')
    job_ref = runner.ref(args.job)
    job = runner.load(args.job)
    timeout = job['engine']['timeout_s']
    if timeout is not None:
        timeout += run.config['cleanup_s'] + 5
    result = runner.artifact_process.execute(
        runner.adapter_command(directory, job_ref, run.config['cleanup_s']),
        directory, runner.ROOT, run.manifest['environment'], timeout,
        job['engine']['memory_gb'], run.config['reserve_gb'],
        run.config['cleanup_s'], runner.save, shared_memory=True)
    return 0 if result['status'] == 'success' else 2


def solve(runner, run, arm, workers, pool_memory_gb, admission_gb,
          designs=None, max_jobs=None):
    if arm != 'direct':
        raise ValueError('parallel scheduling currently supports the direct arm only')
    snapshot = memory()
    limit = hard_limit(snapshot, pool_memory_gb)
    pending = deque()
    for design, row in runner.queues(run, arm):
        if designs and design['name'] not in designs:
            continue
        if row['status'] != 'ready':
            continue
        key = '/'.join((design['name'], arm, row['id'], 'first'))
        job_ref = row['job']
        if row.get('retry_job'):
            raise ValueError('parallel direct requires one full-budget attempt per task')
        runner.check_refs([job_ref])
        runner.check_existing_result_retry(run, key, job_ref)
        if run.previous(key):
            continue
        pending.append((key, job_ref))
    if max_jobs is not None:
        pending = deque(list(pending)[:max_jobs])
    if not pending:
        print('No pending selected direct tasks.', flush=True)
        return
    for key, history in run.state['operations'].items():
        if history and (history[-1]['status'] == 'running' or not history[-1].get('cleanup_confirmed')):
            raise ValueError('resolve unfinished operation before starting the pool: ' + key)

    policy = dict(mode='parallel', max_workers=workers, pool_memory_bytes=limit,
                  admission_estimate_gb=admission_gb, host_reserve_gb=run.config['reserve_gb'])
    session = dict(policy, arm=arm, designs=list(designs or []), started_utc=time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime()),
                   execution_commit=run.execution_commit, tasks=len(pending), started=0, completed=0,
                   max_observed_concurrency=0, status='running', memory_before=snapshot,
                   sampled_pool_peak_bytes=0)
    run.state.setdefault('scheduling_runs', []).append(session)
    run.flush()
    active = {}
    errors = []
    signals = []
    sent_cancel = False
    old_handlers = {sig: signal.getsignal(sig) for sig in (signal.SIGINT, signal.SIGTERM)}
    for sig in old_handlers:
        signal.signal(sig, lambda sig, _: signals.append(sig))
    started = time.monotonic()
    next_launch = 0
    next_wait_note = 0
    try:
        while pending or active:
            if signals and not sent_cancel:
                for item in active.values():
                    if item['process'].poll() is None:
                        item['process'].send_signal(signal.SIGINT)
                sent_cancel = True
            for key, item in list(active.items()):
                process = item['process']
                if process.poll() is None:
                    continue
                process.wait()
                item['log'].close()
                directory = item['directory']
                result, error = None, None
                try:
                    result = runner.load(directory / 'command.json')
                    if process.returncode != 0 and result.get('status') == 'success':
                        raise ValueError('worker exit contradicts its successful receipt')
                except Exception as exc:
                    error = exc

                def outputs(dest, job_ref=item['job']):
                    path, _ = runner.result_in(dest, job_ref, run.manifest['tools'])
                    return [path, path.parent / 'request.json']

                try:
                    run.finish_command(key, directory, result, outputs, error)
                    session['completed'] += 1
                except Exception as exc:
                    errors.append(str(exc))
                del active[key]
                print('[%s] pool finished %s; active=%d, pending=%d' %
                      (time.strftime('%H:%M:%S'), key, len(active), len(pending)), flush=True)
                run.flush()
            if (errors or signals) and not active:
                break
            snapshot = memory()
            pool_used = max((int(row.get('memory.current', 0)) for row in snapshot['cgroups'].values()
                             if row.get('memory.max') == str(limit)), default=0)
            session['sampled_pool_peak_bytes'] = max(session['sampled_pool_peak_bytes'], pool_used)
            session['memory_last'] = snapshot
            live = []
            for item in active.values():
                receipt = item['directory'] / 'command.json'
                live.append(runner.load(receipt).get('live_rss_sum_bytes', 0) if receipt.is_file() else 0)
            now = time.monotonic()
            can_start = (not errors and not signals and pending and len(active) < workers
                         and now >= next_launch
                         and admission(snapshot, live, admission_gb, run.config['reserve_gb']))
            if can_start:
                key, job_ref = pending.popleft()
                scheduling = dict(policy, concurrent_at_start=len(active) + 1,
                                  max_observed_concurrency=len(active) + 1)
                directory, _ = run.begin_command(
                    key, lambda dest: runner.adapter_command(dest, job_ref, run.config['cleanup_s']),
                    concurrent_keys=active, scheduling=scheduling)
                log = (directory / 'worker.log').open('w')
                try:
                    process = subprocess.Popen(
                        runner.py('run_evaluation.py', '_parallel-worker', '--run', run.path,
                                  '--job', job_ref['path'], '--directory', directory),
                        cwd=runner.ROOT, env=run.manifest['environment'],
                        stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                        start_new_session=True)
                except Exception as exc:
                    log.close()
                    try:
                        # Popen did not create a worker, so there is no process tree.
                        result = dict(status='failed', cleanup_confirmed=True, wall_s=0,
                                      reason=str(exc), survivors=[])
                        runner.save(directory / 'command.json', result)
                        run.finish_command(key, directory, result, error=exc)
                    except Exception as failure:
                        errors.append(str(failure))
                    continue
                active[key] = dict(process=process, log=log, directory=directory, job=job_ref)
                session['started'] += 1
                session['max_observed_concurrency'] = max(session['max_observed_concurrency'], len(active))
                for running in active:
                    row = run.state['operations'][running][-1]
                    row['scheduling']['max_observed_concurrency'] = max(
                        row['scheduling']['max_observed_concurrency'], len(active))
                run.flush()
                print('pool active=%d/%d; effective headroom=%.1f GiB; pending=%d' %
                      (len(active), workers, snapshot['effective_available_bytes'] / GIB, len(pending)), flush=True)
                next_launch = now + .5
            elif not active and pending and not errors and not signals and now >= next_wait_note:
                print('Waiting for memory headroom before launching the next task.', flush=True)
                next_wait_note = now + 30
            if active or pending:
                time.sleep(.25)
    except BaseException as exc:
        errors.append('%s: %s' % (type(exc).__name__, exc))
        raise
    finally:
        # On unexpected coordinator errors, let each worker reap only its own tree.
        for item in active.values():
            if item['process'].poll() is None:
                item['process'].send_signal(signal.SIGINT)
        for key, item in active.items():
            item['process'].wait()
            item['log'].close()
            try:
                receipt = runner.load(item['directory'] / 'command.json')
                run.finish_command(key, item['directory'], receipt,
                                   error=RuntimeError('coordinator stopped before accepting this result'))
            except Exception as exc:
                errors.append(str(exc))
        session.update(status='interrupted' if signals else 'failed' if errors else 'completed',
                       wall_s=time.monotonic() - started, pending=len(pending), errors=errors)
        run.flush()
        for sig, handler in old_handlers.items():
            signal.signal(sig, handler)
    if signals:
        raise KeyboardInterrupt
    if errors:
        raise RuntimeError('parallel work stopped after cleanup: ' + errors[0])
