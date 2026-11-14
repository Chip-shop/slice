#!/usr/bin/env python3
"""Compatibility launcher for the native generated-netlist subtree extractor."""
import argparse, json, os, shutil, subprocess
from pathlib import Path

def extract(source, top, output):
    binary = os.environ.get('VEVAL_EXTRACT_SUBTREE')
    if not binary:
        directory = Path(os.environ.get('CONSFLOW_BUILD_DIR', Path(__file__).resolve().parents[3] / 'build'))
        candidate = directory / 'veval_extract_subtree'
        binary = str(candidate) if candidate.is_file() else shutil.which('veval_extract_subtree')
    if not binary:
        raise RuntimeError('build veval_extract_subtree or set VEVAL_EXTRACT_SUBTREE to its executable')
    result = subprocess.run([binary, str(source), top, str(output)], capture_output=True, text=True)
    if result.returncode:
        raise ValueError(result.stderr.strip())
    return json.loads(result.stdout)

if __name__=='__main__':
    os.nice(max(0,10-os.getpriority(os.PRIO_PROCESS,0)))
    ap=argparse.ArgumentParser();ap.add_argument('source');ap.add_argument('top');ap.add_argument('output')
    a=ap.parse_args();print(json.dumps(extract(a.source,a.top,a.output)))
