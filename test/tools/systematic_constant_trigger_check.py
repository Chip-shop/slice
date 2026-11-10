#!/usr/bin/env python3
"""Exclude three inactive interface templates, preserving all other sentences."""
import argparse
import ast
import csv
from pathlib import Path
import re

from spec_authoring import ROOT, properties

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--before', type=Path, required=True)
args = parser.parse_args()
current = ROOT / 'benchmark/PLENA_full/spec/systematic'
removed = {
    'plena_sys_hbm_spec.sv': 'matrix_prefetch_join_backpressure',
    'plena_sys_imem_spec.sv': 'tl_master_inst_hold',
    'plena_sys_imem_env_spec.sv': 'tl_master_inst_hold',
}
for old in args.before.glob('*.sv'):
    before = {label: (role, body) for label, role, body in properties(old)}
    after = {label: (role, body) for label, role, body in properties(current / old.name)}
    label = removed.get(old.name)
    if label:
        role, body = before.pop(label)
        assert role == 'assert' and "!(1'h1)" in body.split('|', 1)[0]
    assert before == after, old.name
entries = list(csv.DictReader((current / 'interfaces.csv').open()))
inactive = [r for r in entries if r['disposition'] == 'inactive-constant-trigger']
assert len(inactive) == 3
assert all('=1 in actual parent' in r['detail'] for r in inactive)

# Exercise the classifier on unchanged/free/zero bindings as well as a tie.
tree = ast.parse((current / 'author.py').read_text())
function = next(n for n in tree.body if isinstance(n, ast.FunctionDef)
                and n.name == 'inactive_ready_trigger')
namespace = {'re': re}
exec(compile(ast.Module(body=[function], type_ignores=[]), 'classifier', 'exec'), namespace)
classify = namespace['inactive_ready_trigger']
assert classify('tl_master$real', 'hold', {'fetch_data_ready': "1'h1"})
assert not classify('tl_master$real', 'hold', {'fetch_data_ready': 'consumer_ready'})
assert not classify('tl_master$real', 'hold', {'fetch_data_ready': "1'b0"})
assert not classify('tl_master$real', 'capture', {'fetch_data_ready': "1'h1"})
print('PASS: exactly three inactive templates omitted; every other A/P preserved.')
