#!/usr/bin/env python3
"""Development-only rebinding of named fields after fixing the SV frontend.

Layouts are measured by reading each named field with both frontends. Only
selections wholly inside one field are moved; no temporal expression, constant,
role or assumption changes. The old source is retained for review.
"""
import argparse
import csv
import json
import re
from pathlib import Path


def layouts(path):
    ports = json.loads(path.read_text())['modules']['layout_probe']['ports']
    fields = {}
    for name, value in ports.items():
        if '__' not in name:
            continue
        typ, field = name.split('__')
        base = ports[typ + '_value']['bits']
        indices = [base.index(bit) for bit in value['bits']]
        assert indices == list(range(min(indices), max(indices) + 1))
        fields[typ, field] = min(indices), max(indices)
    return fields


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('old_layout', type=Path)
    ap.add_argument('new_layout', type=Path)
    ap.add_argument('evidence', type=Path)
    ap.add_argument('files', type=Path, nargs='+')
    args = ap.parse_args()
    old, new = layouts(args.old_layout), layouts(args.new_layout)
    assert old.keys() == new.keys()
    assert all(oh-ol == new[key][1]-new[key][0] for key, (ol, oh) in old.items())
    args.evidence.mkdir(parents=True, exist_ok=True)
    with (args.evidence/'bindings.csv').open('w') as f:
        w = csv.writer(f)
        w.writerow(['type','field','old_lsb','old_msb','new_lsb','new_msb'])
        for key, previous in old.items():
            w.writerow([*key, *previous, *new[key]])
    pattern = re.compile(r'\b((?:\w+\.)*(?:decode_stage_op|exe_stage_op|mem_stage_op|decode_instr_info|skid_instr_info))\[(\d+)(?::(\d+))?\]')
    marker = '// Struct fields rebound using the corrected unpacked-struct frontend.\n'
    changes = []
    for path in args.files:
        text = path.read_text()
        if text.startswith(marker):
            continue
        original = args.evidence/'old-specs'/path.name
        assert not original.exists(), original
        original.parent.mkdir(exist_ok=True)
        original.write_text(text)
        def replace(m):
            signal, high, low = m[1], int(m[2]), int(m[3] or m[2])
            typ = 'INSTR_INFO' if signal.endswith('instr_info') else 'OP_BUNDLE'
            matching = [(key, bounds) for key, bounds in old.items()
                        if key[0] == typ and bounds[0] <= low <= high <= bounds[1]]
            assert len(matching) == 1, (path, m[0], matching)
            key, (ol, _) = matching[0]
            nl = new[key][0]
            new_high, new_low = high-ol+nl, low-ol+nl
            selection = str(new_high) if m[3] is None else f'{new_high}:{new_low}'
            replacement = signal+'['+selection+']'
            changes.append((str(path), signal, key[1], m[0], replacement))
            return replacement
        updated = pattern.sub(replace, text)
        # Independently mask the allowed selections and compare all other text.
        assert pattern.sub('<FIELD>', text) == pattern.sub('<FIELD>', updated)
        path.write_text(marker + updated)
    with (args.evidence/'source-changes.csv').open('w') as f:
        w=csv.writer(f); w.writerow(['file','signal','field','old','new']); w.writerows(changes)
    print(f'Rebound {len(changes)} named-field selections; all other source text preserved.')


if __name__ == '__main__':
    main()
