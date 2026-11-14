#!/usr/bin/env python3
"""Publish only completed checks and compact evidence to the results branch."""
import csv
import datetime
import fcntl
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = Path('/home/leiqi/Veval-results')
REL = Path('benchmark/plena-scaling/true-local-gala/checks-20261114')
DEST = REPO / REL


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def copy(source, destination):
    destination.parent.mkdir(parents=True, exist_ok=True)
    if source.suffix in ('.log', '.stdout', '.txt') and source.stat().st_size > 256 * 1024:
        compressed = destination.with_name(destination.name + '.zst')
        with compressed.open('wb') as stream:
            subprocess.run(['zstd', '-q', '-3', '-T1', '-c', str(source)], stdout=stream, check=True)
        process = subprocess.Popen(['zstd', '-qdc', str(compressed)], stdout=subprocess.PIPE)
        restored = hashlib.file_digest(process.stdout, 'sha256').hexdigest()
        assert process.wait() == 0 and restored == digest(source), source
        witness = {'source': str(source), 'source_bytes': source.stat().st_size,
                   'source_sha256': restored, 'retained_zstd': compressed.name,
                   'compressed_bytes': compressed.stat().st_size, 'roundtrip_hash_verified': True}
        destination.with_name(destination.name + '.archive.json').write_text(json.dumps(witness, indent=2) + '\n')
    else:
        assert source.stat().st_size < 5 * 1024 * 1024, source
        shutil.copy2(source, destination)


def main():
    with Path('/home/leiqi/plena-experiment/results-publish.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert subprocess.check_output(['git', 'branch', '--show-current'], cwd=REPO, text=True).strip() == 'plena-scaling-results'
        status = json.loads((ROOT / 'status.json').read_text())
        assert status['status'] == 'finished', status
        rows = list(csv.DictReader((ROOT / 'results.csv').open()))
        assert len(rows) == 12
        assert sum(r['trial'] == 'median' for r in rows) == 3
        assert all(r['verdict'] == 'proved-by-induction' for r in rows)
        assert not DEST.exists(), 'Do not overwrite a published experiment'
        DEST.mkdir(parents=True)
        for name in ['manifest.json', 'status.json', 'input-status.json', 'generation-kit-inputs.json', 'results.csv', 'REPORT.txt']:
            copy(ROOT / name, DEST / name)
        for name in ['existing-size512-input.json', 'model-stage-diagnostics.json', 'generation-log-retention.json']:
            if (ROOT / name).exists():
                copy(ROOT / name, DEST / name)
        for path in (ROOT / 'scripts').glob('*'):
            if path.is_file():
                copy(path, DEST / 'task-scripts' / path.name)
        for name in ['run_experiment.py', 'record_cgroup.py', 'prepare_inputs.py', 'publish.py', 'diagnose.py', 'finalize.py']:
            copy(ROOT / name, DEST / 'measurement-scripts' / name)
        for n in [128, 256, 512]:
            copy(ROOT / f'size{n}-complete.json', DEST / f'size{n}-complete.json')
            generation = Path('/var/tmp/plena-recovery-20261112-leiqi/kit') / f'work/size{n}/netlist'
            for name in ['stats.csv', 'time.txt', 'read.ys']:
                if (generation / name).exists():
                    copy(generation / name, DEST / f'input-evidence/size{n}' / name)
            for trial in [1, 2, 3]:
                source = ROOT / f'runs/trial-{trial}/size{n}'
                target = DEST / f'trial-{trial}/size{n}'
                result = json.loads((source / 'trial-result.json').read_text())
                metrics = json.loads((source / 'check/metrics.json').read_text())
                assert result['engine_sha256'] == metrics['engine_sha256']
                assert result['local_spec_sha256'] == metrics['local_spec_sha256']
                assert digest(source / 'subtree/design.v') == result['subtree_sha256']
                for path in source.glob('*'):
                    if path.is_file() and path.suffix in ('.json', '.txt'):
                        copy(path, target / path.name)
                copy(source / 'subtree/design.v.json', target / 'subtree/design.v.json')
                allowed = ['reference-request.json', 'request.json', 'request-diff.json', 'metrics.json',
                           'resources.json', 'command.json', 'cell.json', 'engine.log', 'identifier.json',
                           'identifier.log', 'prove_d5.sby', 'prove_d5.stdout', 'smtbmc-output.sh']
                for name in allowed:
                    path = source / 'check' / name
                    if path.is_file():
                        copy(path, target / 'check' / name)
                engine_work = source / 'check/prove_d5.work'
                for path in engine_work.rglob('*'):
                    if not path.is_file():
                        continue
                    relative = path.relative_to(engine_work)
                    if path.suffix in ('.log', '.ys', '.txt') or path.name in ('status', 'config.sby'):
                        copy(path, target / 'check/prove_d5.work' / relative)
        files = sorted(p for p in DEST.rglob('*') if p.is_file())
        assert sum(p.stat().st_size for p in files) < 25 * 1024 * 1024
        (DEST / 'SHA256SUMS').write_text(''.join(digest(p) + '  ' + str(p.relative_to(DEST)) + '\n' for p in files))
        for line in (DEST / 'SHA256SUMS').read_text().splitlines():
            expected, relative = line.split('  ', 1)
            assert digest(DEST / relative) == expected
        paths = [str(p.relative_to(REPO)) for p in DEST.rglob('*') if p.is_file()]
        subprocess.run(['git', 'add', '-f', '--', *paths], cwd=REPO, check=True)
        staged = subprocess.check_output(['git', 'diff', '--cached', '--name-only'], cwd=REPO, text=True).splitlines()
        assert staged and all(name.startswith(str(REL) + '/') for name in staged)
        subprocess.run(['git', 'diff', '--cached', '--check', '--', str(REL / 'REPORT.txt'), str(REL / 'measurement-scripts')], cwd=REPO, check=True)
        subprocess.run(['git', '-c', 'user.name=Codex', '-c', 'user.email=codex@openai.com', 'commit', '--quiet',
                        '-m', 'Measure subtree-only PLENA local proofs at 128, 256 and 512 with three trials'], cwd=REPO, check=True)
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
        subprocess.run(['git', 'push', 'origin', 'HEAD:plena-scaling-results'], cwd=REPO, check=True)
        remote = subprocess.check_output(['git', 'ls-remote', 'origin', 'refs/heads/plena-scaling-results'], cwd=REPO, text=True).split()[0]
        assert remote == commit
        receipt = {'status': 'pushed', 'commit': commit, 'remote_verified': True,
                   'utc': datetime.datetime.now(datetime.timezone.utc).isoformat(), 'path': str(REL),
                   'files': len(paths), 'bytes': sum(p.stat().st_size for p in DEST.rglob('*') if p.is_file())}
        (ROOT / 'publish-status.json').write_text(json.dumps(receipt, indent=2) + '\n')
        print(json.dumps(receipt, indent=2), flush=True)


if __name__ == '__main__':
    main()
