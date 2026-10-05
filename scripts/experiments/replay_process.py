#!/usr/bin/env python3
"""Process supervision only; replay decisions and qualification live in C++."""
import argparse
import json
import os
from pathlib import Path
import sys

parser = argparse.ArgumentParser()
parser.add_argument('--runtime', required=True)
parser.add_argument('--manifest', required=True)
parser.add_argument('--directory', required=True)
parser.add_argument('--timeout', type=float, required=True)
parser.add_argument('--memory', type=float, required=True)
parser.add_argument('command', nargs=argparse.REMAINDER)
args = parser.parse_args()
sys.path.insert(0, str(Path(args.runtime) / 'scripts'))
from experiments import artifact_process

manifest = json.loads(Path(args.manifest).read_text())
directory = Path(args.directory)
directory.mkdir(parents=True, exist_ok=False)

def save(path, value):
    temporary = Path(str(path) + '.pending')
    temporary.write_text(json.dumps(value, indent=2) + '\n')
    os.replace(temporary, path)

command = args.command[1:] if args.command[:1] == ['--'] else args.command
result = artifact_process.execute(
    command, directory, Path(args.runtime), manifest['environment'],
    args.timeout, args.memory, manifest['config']['reserve_gb'],
    manifest['config']['cleanup_s'], save)
sys.exit(0 if result['status'] == 'success' and result['cleanup_confirmed'] else 2)
