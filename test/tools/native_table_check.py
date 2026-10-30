#!/usr/bin/env python3
"""Check native table counts against the retained reference on sourced logs."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'scripts'))
import table as reference

p=argparse.ArgumentParser();p.add_argument('--jobs-work',required=True);p.add_argument('--out',required=True);p.add_argument('--build',default=str(ROOT/'build'));a=p.parse_args()
out=Path(a.out).resolve();assert out.is_relative_to(ROOT/'experiment');out.mkdir(parents=True,exist_ok=True)
for corpus in ['sby_unit','discharge_unit','handshake_valid_unit']:
    lane=out/corpus;lane.mkdir(exist_ok=True)
    spec=lane/'spec.sv'
    # Add inventory metadata to a test copy; every property statement is exact.
    spec.write_text('// semantic_class: sourced-unit\n'+(ROOT/'test/tools'/(corpus+'.sv')).read_text())
    shutil.copyfile(Path(a.jobs_work)/corpus/'log/transport.json',lane/'transport.json')
    reference.LOG_ROOT=str(out)
    reference.boundary=lambda bench: (bench,str(out/bench/'spec.sv'))
    expected=reference.table(corpus)
    done=subprocess.run([str(Path(a.build)/'consflow_table'),'--spec',str(spec),'--top',corpus,'--log',str(lane),'--name',corpus],capture_output=True,text=True,check=True)
    rows=lambda text:[line for line in text.splitlines() if line.startswith('|')]
    assert rows(expected)==rows(done.stdout),(corpus,expected,done.stdout)
print('3 native tables match reference counts and denominators')
