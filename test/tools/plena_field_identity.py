"""Compare PLENA sentences by named-field identity across frontend layouts."""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BINDINGS = ROOT/'benchmark/PLENA_full/spec/propagation/struct-bindings.csv'
PATTERN = re.compile(r'\b((?:\w+\.)*(?:decode_stage_op|exe_stage_op|mem_stage_op|decode_instr_info|skid_instr_info))\[(\d+)(?::(\d+))?\]')


def fields(text, side):
    assert side in ('old', 'new')
    rows = list(csv.DictReader(BINDINGS.open()))
    def resolve(match):
        name, high, low = match[1], int(match[2]), int(match[3] or match[2])
        typ = 'INSTR_INFO' if name.endswith('instr_info') else 'OP_BUNDLE'
        candidates = [row for row in rows if row['type'] == typ and
                      int(row[side+'_lsb']) <= low <= high <= int(row[side+'_msb'])]
        assert len(candidates) == 1, (side, match[0])
        row = candidates[0]; base = int(row[side+'_lsb'])
        return f"{name}.{row['field']}[{high-base}:{low-base}]"
    return PATTERN.sub(resolve, text)
