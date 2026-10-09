#!/usr/bin/env python3
"""Actual final JSONL consumers must refuse a syntactically complete uncommitted tail."""
import json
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
            for payload in [encoded, encoded + '\n' + encoded, encoded + '\n' + '{"status":']:
                ledger.write_text(payload)
                rejected = False
                try:
                    consume()
                except (ValueError, SystemExit):
                    rejected = True
                require(rejected, 'uncommitted final JSONL tail was accepted')
    print('three actual JSONL consumers: committed row and nine tail refusals PASS')


if __name__ == '__main__':
    main()
