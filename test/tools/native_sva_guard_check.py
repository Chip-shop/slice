#!/usr/bin/env python3
"""Tiny rejection controls over the sourced PE sampled-register hold interface.

Calls the native helper only; no DUT generation, chip run or solver campaign.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', required=True)
    parser.add_argument('--helper', default=str(ROOT / 'build/consflow_sva_monitor'))
    args = parser.parse_args()
    out = Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='run-', dir=out))
    # PE hold/abort shape: test/corpora/nested-observation/nested_range_spec.sv.
    cases = [
        ('ordinary_past', '!en |=> q == $past(q)', None),
        ('constant_depth', 'always ($past(q, 2) == 0)', None),
        ('ordinary_sampled', 'always ($stable(q) || $rose(en) || $fell(en) || $changed(q))', None),
        ('comment_control', 'always ($past(q) == 0) /* $past(q,1,en) */', None),
        ('gated_past', 'always ($past(q,1,en) == 0)', 'gated/explicit-clock $past'),
        ('explicit_clock_past', 'always ($past(q,1,en,clk) == 0)', 'gated/explicit-clock $past'),
        ('nested_clock', 'always ($past($rose(en,clk),1) == 0)', 'explicit-clock sampled-value function'),
        ('stable_clock', 'always $stable(q,clk)', 'explicit-clock sampled-value function'),
        ('rose_clock', 'always $rose(en,clk)', 'explicit-clock sampled-value function'),
        ('fell_clock', 'always $fell(en,clk)', 'explicit-clock sampled-value function'),
        ('changed_clock', 'always $changed(q,clk)', 'explicit-clock sampled-value function'),
        ('sampled_clock', 'always ($sampled(q,clk) == 0)', 'explicit-clock sampled-value function'),
        ('abort_case_equality', "disable iff (rst === 1'b0) !en |=> q == $past(q)", 'four-state-sensitive SVA unsupported'),
        ('abort_unknown', "disable iff (rst === 1'bx) !en |=> q == $past(q)", 'four-state-sensitive SVA unsupported'),
        ('body_case_equality', "always (q === 4'b0000)", 'four-state-sensitive SVA unsupported'),
        ('macro_gate', 'always (`GATED(q) == 0)', 'gated/explicit-clock $past'),
    ]
    receipts = []
    for name, body, refusal in cases:
        lane = out / name
        lane.mkdir()
        source = lane / 'input.sv'
        source.write_text('// Sourced sampled PE hold interface; semantic guard variant only.\n'
                          + ('`define GATED(x) $past(x,1,en)\n' if name == 'macro_gate' else '')
                          + 'module sva_input(input clk,rst,en,input [3:0] q);\n'
                          + ' p: assert property (@(posedge clk) ' + body + ');\nendmodule\n')
        command = [args.helper, str(source), '--top', 'sva_input', '--prefix', 'guard', '--out', str(lane/'compiled')]
        begin = time.monotonic()
        done = subprocess.run(command, capture_output=True, text=True, timeout=20)
        (lane/'stdout.txt').write_text(done.stdout)
        (lane/'stderr.txt').write_text(done.stderr)
        receipts.append(dict(case=name, argv=command, exit_code=done.returncode,
                             wall_s=time.monotonic()-begin, expected_refusal=refusal))
        (out/'receipts.json').write_text(json.dumps(receipts, indent=2)+'\n')
        if refusal:
            assert done.returncode != 0 and refusal in done.stderr, (name, done.stderr)
            assert not (lane/'compiled/monitor.v').exists(), name
        else:
            assert done.returncode == 0 and (lane/'compiled/monitor.v').exists(), (name, done.stderr)
    print('native SVA pre-synthesis sampled-call and abort guards: %d/%d PASS' % (len(cases), len(cases)))


if __name__ == '__main__':
    main()
