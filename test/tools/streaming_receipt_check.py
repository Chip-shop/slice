#!/usr/bin/env python3
"""Actual final JSONL consumers must refuse a syntactically complete uncommitted tail."""
import json
import contextlib
import io
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import audit_campaign_completion as audit
import finalize_campaign_report as report
import consflow


def require(ok, reason):
    if not ok:
        raise RuntimeError(reason)


def main():
    with tempfile.TemporaryDirectory(prefix='veval-streaming-receipts-') as directory:
        base = Path(directory)
        ledger = base / 'redemption.jsonl'
        row = dict(instance='top', property='p', status='proved', timeout_s=1, cap_gb=1)
        encoded = json.dumps(row)
        consumers = [lambda: audit.jsonl_count(ledger), lambda: report.rows(ledger),
                     lambda: consflow.load_baseline_log(base, 'top', {})]
        for consume in consumers:
            ledger.write_text(encoded + '\n')
            require(bool(consume()), 'committed receipt was refused')
            for payload in [encoded, encoded + '\n' + encoded, encoded + '\n' + '{"status":',
                            encoded + '\r', encoded + '\n' + encoded + '\r']:
                ledger.write_text(payload)
                rejected = False
                try:
                    consume()
                except (ValueError, SystemExit):
                    rejected = True
                require(rejected, 'uncommitted final JSONL tail was accepted')
        # Exercise the actual audit entry with controlled bookkeeping, not a
        # real historical campaign. One incomplete ledger must leave the
        # remaining audit entries visible and make the overall audit fail.
        runs = base / 'log/runs'
        def save(relative, value):
            p = base / relative
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(value) + '\n')
        resources = {'exit_code': 0, 'limit_exceeded': False, 'peak_rss_kb': 1}
        mtimes = {'checked': True, 'changed': [], 'missing': [], 'added': []}
        for name in ('N6', 'N7', 'N8', 'N9'):
            save(f'log/runs/{name}-20260830/reference-input-mtimes-after.json', mtimes)
        for name, bench in [('N6', 'coral-npu'), ('N6', 'PLENA_full'), ('N9', 'tiny-tpu')]:
            folder = runs / f'{name}-20260830/{bench}-baseline'
            folder.mkdir()
            (folder / 'redemption.jsonl').write_text(encoded + ('\r' if bench == 'coral-npu' else '\n'))
            (folder / 'targets.tsv').write_text('target\n')
            (folder / 'resource-summary.json').write_text(json.dumps(resources))
        for name in ('N7', 'N8'):
            for marker in ('campaign.ok', 'preflight.ok'):
                (runs / f'{name}-20260830' / marker).touch()
        save('log/runs/N7-20260830/n7-summary.json', [])
        save('log/runs/N7-20260830/n7-population.json', {})
        save('log/runs/N7-20260830/resource-summary.json', resources)
        save('log/runs/N8-20260830/n8-summary.json', {'benches': {
            name: {'population': [None] * count, 'results': [None] * count}
            for name, count in [('coral-npu', 6), ('PLENA_full', 76), ('tiny-tpu', 0)]}})
        save('log/runs/N8-20260830/resource-summary.json', {'limit_exceeded': True})
        save('log/runs/N8-20260830/resource-resume-control-summary.json', resources)
        doc = base / 'docs/REPORT-campaigns-N6-N9.md'
        doc.parent.mkdir()
        doc.write_text('\n'.join([
            '## N6 — direct top baseline (complete)',
            '## N9 — tiny-tpu top long-budget baseline (complete)',
            '## N7 — runtime assumption isolation and antecedent cover (complete)',
            '## N8 — ancestor replay of module-level refutations (complete)']))
        original_root = audit.ROOT
        try:
            audit.ROOT = base
            with contextlib.redirect_stdout(io.StringIO()):
                try:
                    audit.main()
                except SystemExit as error:
                    require(error.code == 1, 'incomplete audit returned the wrong status')
                else:
                    raise RuntimeError('incomplete audit returned success')
        finally:
            audit.ROOT = original_root
        result = json.loads((runs / 'N6-N9-completion-audit.json').read_text())
        failed = [name for name, passed in result['checks'].items() if not passed]
        require(failed == ['N6:coral-npu:complete-ledger'], 'unrelated audit checks were lost or failed')
        require('uncommitted' in result['errors'][failed[0]], 'audit discarded the ledger error')
        require('redemption.jsonl' in result['errors'][failed[0]], 'audit discarded the ledger path')
    print('three actual JSONL consumers: committed row and 15 tail refusals; full audit preserves unrelated checks: PASS')


if __name__ == '__main__':
    main()
