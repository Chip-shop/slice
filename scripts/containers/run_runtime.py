#!/usr/bin/env python3
"""Run a frozen image with data mounts only; never mount host source or builds."""
import argparse
import json
import os
from pathlib import Path
import subprocess
from container_store import engine_command

ROOT = Path(__file__).resolve().parents[2]

RESUME = '''
import datetime, os, pathlib, sys
sys.path.insert(0, "scripts")
import run_evaluation as runner
from experiments.continuation import check
path, image = sys.argv[1:]
with runner.locked(path):
    run = runner.Run(path)
    check(runner, run)
    note = run.path / "operator/pause-after-coral-20261019.txt"
    if note.is_file():
        gates = [line.split(": ", 1)[1] for line in note.read_text().splitlines()
                 if line.startswith("Gate path: ")]
        if len(gates) != 1:
            raise ValueError("pause receipt must name exactly one gate")
        gate = pathlib.Path(gates[0])
        if not gate.resolve().is_relative_to(run.path / "commands"):
            raise ValueError("pause gate is outside this campaign")
        if gate.is_file():
            if not gate.read_text().startswith("OPERATOR PAUSE "):
                raise ValueError("unexpected contents at pause gate")
            gate.unlink()
            print("Released scheduled pause gate:", gate, flush=True)
    with (run.path / "operator/container-execution.tsv").open("a") as log:
        log.write(datetime.datetime.now(datetime.timezone.utc).isoformat() + "\\t" +
                  image + "\\t" + run.execution_commit + "\\tcontainer continuation\\n")
os.execv("/usr/bin/bash", ["/usr/bin/bash", "scripts/experiments/continue_evaluation.sh", path])
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', default='podman')
    parser.add_argument('--image', required=True)
    parser.add_argument('--run', help='campaign to mount (read-only with --check)')
    parser.add_argument('--check', action='store_true', help='read-only continuation check; no solver')
    parser.add_argument('--resume', action='store_true', help='explicitly release the scheduled gate and continue')
    parser.add_argument('--out', help='writable directory for unit tests or other explicit commands')
    parser.add_argument('--memory-gb', type=float, help='hard aggregate container memory limit; disables swap')
    parser.add_argument('command', nargs=argparse.REMAINDER)
    args = parser.parse_args()
    command = args.command[1:] if args.command[:1] == ['--'] else args.command
    if args.resume and (args.check or command or not args.run):
        parser.error('--resume requires --run and cannot be combined with --check or a command')
    engine, is_podman = engine_command(args.engine)
    inspected = json.loads(subprocess.check_output([*engine, 'image', 'inspect', args.image], text=True))[0]
    labels = inspected['Config']['Labels']
    image_root = Path(labels['io.consflow.root'])
    image_build = Path(labels['io.consflow.build'])
    image_id = inspected['Id']
    argv = [*engine, 'run', '--rm', '--read-only', '--network=none', '--cgroupns=host',
            '--security-opt=label=disable', '--pids-limit=-1']
    if args.memory_gb is not None:
        if not 0 < args.memory_gb <= 1048576:
            parser.error('--memory-gb must be finite and positive')
        limit = str(int(args.memory_gb * 1024 ** 3))
        argv += ['--memory', limit, '--memory-swap', limit]
    # Detect the compatibility wrapper too; both spellings use the same store
    # and UID mapping on this host.
    if is_podman:
        argv += ['--userns=keep-id']
    argv += ['--user', '%d:%d' % (os.getuid(), os.getgid()),
             '--tmpfs', '/tmp:rw,nosuid,nodev,size=64m,mode=1777']
    destinations = set()

    def mount(source, destination, writable=False):
        source, destination = Path(source).resolve(), Path(destination)
        if not source.is_relative_to(ROOT / 'experiment') or not source.is_dir():
            parser.error('data mounts must be existing directories below experiment/: ' + str(source))
        if not destination.is_relative_to(image_root / 'experiment'):
            parser.error('image mount is outside experiment/: ' + str(destination))
        if (destination == image_build or destination in image_build.parents
                or image_build in destination.parents or destination == image_root / 'experiment'):
            parser.error('a data mount would hide the fixed image build')
        if destination in destinations:
            return
        destinations.add(destination)
        argv.extend(['--mount', 'type=bind,src=%s,dst=%s,%s' %
                     (source, destination, 'rw' if writable else 'ro')])

    if args.run:
        run = Path(args.run).resolve()
        manifest = json.loads((run / 'manifest.json').read_text())
        if manifest['root'] != str(image_root):
            parser.error('campaign root differs from image; explicitly adapt it before running')
        mount(run, manifest['output'], not args.check)
        reused = manifest.get('generation_reuse', {}).get('run')
        if reused:
            relative = Path(reused).relative_to(image_root)
            mount(ROOT / relative, reused)
        if args.check:
            if command:
                parser.error('--check supplies its own read-only command')
            # A read-only check does not create/open the runner's write lock.
            # The command itself validates the saved operations before return.
            command = ['/usr/bin/python3', '-B', '-c',
                       'import sys; sys.path.insert(0,"scripts"); '
                       'import run_evaluation as r; from experiments.continuation import check; '
                       'check(r,r.Run(sys.argv[1]))', manifest['output']]
        elif args.resume:
            command = ['/usr/bin/python3', '-B', '-c', RESUME, manifest['output'], image_id]
    elif args.check:
        parser.error('--check requires --run')
    if args.out:
        out = Path(args.out).resolve()
        if not out.is_relative_to(ROOT / 'experiment'):
            parser.error('--out must be under experiment/')
        out.mkdir(parents=True, exist_ok=True)
        destination = image_root / out.relative_to(ROOT)
        mount(out, destination, True)
        (out / 'tmp').mkdir(exist_ok=True)
        argv += ['--env', 'TMPDIR=' + str(destination / 'tmp')]
    if not command:
        parser.error('provide an explicit command or --check')
    # Resolve the tag once and execute that exact local image ID.
    argv += [image_id, *command]
    print('Container image:', image_id, flush=True)
    print('Command:', ' '.join(command), flush=True)
    # Let the container engine own terminal signals directly. A Python wait
    # wrapper must not kill the client while the adapter is cleaning up.
    os.execvp(argv[0], argv)


if __name__ == '__main__':
    raise SystemExit(main())
