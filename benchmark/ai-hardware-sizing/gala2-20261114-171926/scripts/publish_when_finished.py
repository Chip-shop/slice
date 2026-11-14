#!/usr/bin/env python3
"""Publish the small data snapshot after one named experiment ends."""
import csv
import datetime
import fcntl
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPO = Path('/home/leiqi/Veval-results')
RUN, UNIT = sys.argv[1:3]
IMMEDIATE = '--snapshot-now' in sys.argv[3:]
OUTCOME = ROOT / ('publish-' + RUN + ('-intermediate' if IMMEDIATE else '') + '.json')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    while not IMMEDIATE:
        active = subprocess.check_output(['systemctl', '--user', 'show', UNIT, '-p', 'ActiveState', '--value'], text=True).strip()
        if active not in ('active', 'activating', 'deactivating'):
            break
        time.sleep(10)
    with Path('/home/leiqi/plena-experiment/results-publish.lock').open('w') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        assert subprocess.check_output(['git', 'branch', '--show-current'], cwd=REPO, text=True).strip() == 'plena-scaling-results'
        name = datetime.datetime.now(datetime.timezone.utc).strftime('gala2-%Y%m%d-%H%M%S')
        out = REPO / 'benchmark/ai-hardware-sizing' / name
        subprocess.run(['/usr/bin/python3', str(ROOT / 'export_snapshot.py'), '--out', str(out)], check=True)
        rows = list(csv.DictReader((out / 'sizes.csv').open()))
        counts = {'designs_with_size_data': sum(bool(r['and2']) for r in rows),
                  'clean': sum(r['size_status'] == 'complete' for r in rows),
                  'structural_warnings': sum(r['size_status'] == 'structural_issues' for r in rows)}
        plena_row = next((row for row in rows if row['design'] == 'PLENA' and row.get('run')), None)
        source = json.loads((ROOT / 'runs' / plena_row['run'] / 'manifest.json').read_text()) if plena_row else {}
        if source.get('source_variant') and source.get('preexisting_compatibility_edits'):
            note = ('PLENA 本次统计来源：' + source['source_variant'] + '。实际 Veval 来源 commit 为 '
                    + source['commit'] + '，实验包报告的上游快照为 ' + source['upstream_snapshot_commit']
                    + '，包含仓库原有的兼容处理；测量期间未新改 RTL。每行 source_variant/source_repository/commit 明确来源。原公开版 783ee48 编译失败记录保留。\n'
                    + '采用统一的完整 techmap/AIG 统计流程，保留 generic RAM 实现并单列容量。旧 formal-model 生成里的 RAM blackboxing 不用于本次统计。\n')
            if source.get('scaling_dimension') == 64:
                note += '用户指定的主配置为 64×64。8×8 仅作为补充配置保留在 results.csv 和 supplementary-configurations.csv，不作为 sizes.csv 的主结果。\n'
            (out / 'PLENA-SOURCE-VARIANT.txt').write_text(note)
            with (out / 'REPORT.txt').open('a') as stream:
                stream.write('\n' + note)
        files = sorted(p for p in out.rglob('*') if p.is_file() and p.name != 'SHA256SUMS')
        (out / 'SHA256SUMS').write_text(''.join(sha(p) + '  ' + str(p.relative_to(out)) + '\n' for p in files))
        for line in (out / 'SHA256SUMS').read_text().splitlines():
            expected, rel = line.split('  ', 1)
            assert sha(out / rel) == expected
        latest = out.parent / 'LATEST.txt'
        latest.write_text('Latest data snapshot: ' + name + '/\n'
                          + json.dumps(counts) + '\nMain metric: AIG AND2 nodes; retain warning/failure and source-variant labels.\n'
                          + 'PLENA frozen-source variants are labelled explicitly; see source_variant and PLENA-SOURCE-VARIANT.txt.\n'
                          + 'PLENA subtree proofs for all seven sizes: benchmark/plena-scaling/true-local-gala/checks-20261114/.\n')
        if (ROOT / 'CLOSURE.json').exists():
            with latest.open('a') as stream:
                stream.write('Campaign ended at user request; unfinished runs are cancelled_by_user. See CLOSURE.json.\n')
        paths = [str(p.relative_to(REPO)) for p in out.rglob('*') if p.is_file()] + [str(latest.relative_to(REPO))]
        subprocess.run(['git', 'add', '-f', '--', *paths], cwd=REPO, check=True)
        staged = subprocess.check_output(['git', 'diff', '--cached', '--name-only'], cwd=REPO, text=True).splitlines()
        assert staged and all(p.startswith(str(out.relative_to(REPO)) + '/') or p == str(latest.relative_to(REPO)) for p in staged)
        subprocess.run(['git', 'diff', '--cached', '--check', '--', str(latest.relative_to(REPO)), str((out / 'REPORT.txt').relative_to(REPO))], cwd=REPO, check=True)
        title = 'Update hardware sizing snapshot and provenance' if IMMEDIATE else 'Update hardware sizing data after ' + RUN
        if IMMEDIATE and (ROOT / 'CLOSURE.json').exists():
            title = 'Close hardware sizing campaign at user request; retain measured results'
        subprocess.run(['git', '-c', 'user.name=Codex', '-c', 'user.email=codex@openai.com', 'commit', '--quiet',
                        '-m', title], cwd=REPO, check=True)
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip()
        subprocess.run(['git', 'push', 'origin', 'HEAD:plena-scaling-results'], cwd=REPO, check=True)
        remote = subprocess.check_output(['git', 'ls-remote', 'origin', 'refs/heads/plena-scaling-results'], cwd=REPO, text=True).split()[0]
        assert remote == commit
        OUTCOME.write_text(json.dumps({'status': 'pushed', 'commit': commit, 'remote_verified': True,
                                      'snapshot': str(out.relative_to(REPO)), 'counts': counts,
                                      'publication_type': 'intermediate' if IMMEDIATE else 'finished run'}, indent=2) + '\n')


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        OUTCOME.write_text(json.dumps({'status': 'failed', 'error': repr(exc)}, indent=2) + '\n')
        raise
