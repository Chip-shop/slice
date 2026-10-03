#!/usr/bin/env python3
"""Opt-in generation diagnostics: sourced semantic comparison and failure checks."""
import argparse
import hashlib
import json
import os
import shutil
import re
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import consflow_lift as lift


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def suite(work, reuse=False, baseline=None):
    work = Path(work).resolve()
    work.mkdir(parents=True, exist_ok=True)
    checks = []
    def check(value, name):
        checks.append({'name': name, 'pass': bool(value)})
        print(('PASS ' if value else 'FAIL ') + name, flush=True)
    def run(argv, lane, name):
        started = time.monotonic()
        done = subprocess.run(list(map(str, argv)), cwd=ROOT, capture_output=True,
                              text=True, timeout=180)
        (lane / (name + '.stdout')).write_text(done.stdout)
        (lane / (name + '.stderr')).write_text(done.stderr)
        (lane / (name + '.command.json')).write_text(json.dumps({
            'argv': list(map(str, argv)), 'exit_code': done.returncode,
            'wall_s': time.monotonic() - started, 'PATH': os.environ['PATH'],
            'binary_sha256': digest(shutil.which(str(argv[0])) or argv[0])}, indent=2) + '\n')
        return done
    def normalized(value, lane):
        # Query wall time is diagnostic. All typed/hash/verdict/role fields stay.
        if isinstance(value, dict):
            return {k: normalized(v, lane) for k, v in value.items() if k != 'wall_s'}
        if isinstance(value, list):
            return [normalized(v, lane) for v in value]
        if isinstance(value, str):
            return value.replace(str(lane), '<LANE>')
        return value

    cases = [('coral', 'coral_field_case', [ROOT/'test/corpora/generation-field/coral_field_case.sv', ROOT/'test/corpora/generation-field/coral_modules.v']),
             ('decoder', 'decoder_reach_unit', [ROOT/'test/tools/decoder_reach_unit.sv'])]
    sides = ['off', 'on'] if baseline is None else ['old', 'off', 'on']
    for name, top, files in cases:
        lanes = []
        for side in sides:
            lane = work/name/side; lane.mkdir(parents=True, exist_ok=True)
            lanes.append(lane)
            if not reuse:
                binary = baseline if side == 'old' else ROOT/'build/veval'
                argv = [binary, 'transport', *files, '--top', top, '--symeval',
                        '--out', lane/'products', '--log', lane/'log']
                if side == 'on': argv += ['--generation-profile', lane/'profile.jsonl']
                check(run(argv, lane, 'transport').returncode == 0, name+'/'+side+' transport')
            records = lift.symeval_records(lane/'log')
            check(all(r.get('_field_validation', {}).get('checked') for r in records
                      if r.get('schema') == 'consflow-symeval/3' and r['status'] == 'full'),
                  name+'/'+side+' actual strict /3 reader')
            check((lane/'profile.jsonl').exists() == (side == 'on'), name+'/'+side+' opt-in sidecar')
        for lane in lanes[1:]:
            reference = lanes[0]
            for file in ['graph.json', 'transport.json', 'discharge.json', 'reach.json', 'symeval.json', 'symeval_summary.json']:
                a = normalized(json.loads((reference/'log'/file).read_text()), reference)
                b = normalized(json.loads((lane/'log'/file).read_text()), lane)
                check(a == b, name+'/'+lane.name+' complete '+file)
            for directory, suffixes in [('products', {'.sv'}), ('log/symeval-obligations', {'.smt2', '.json', '.sv'})]:
                a = {str(p.relative_to(reference/directory)): re.sub(r'^// binary:   [0-9a-f]{64}$', '// binary:   <NATIVE>', p.read_text().replace(str(reference), '<LANE>'), flags=re.M)
                     for p in (reference/directory).rglob('*') if p.is_file() and p.suffix in suffixes}
                b = {str(p.relative_to(lane/directory)): re.sub(r'^// binary:   [0-9a-f]{64}$', '// binary:   <NATIVE>', p.read_text().replace(str(lane), '<LANE>'), flags=re.M)
                     for p in (lane/directory).rglob('*') if p.is_file() and p.suffix in suffixes}
                check(a == b, name+'/'+lane.name+' exact '+directory+' contents')
        rows = [json.loads(x) for x in (work/name/'on/profile.jsonl').read_text().splitlines()]
        opened = {}; ok = True
        for i, row in enumerate(rows, 1):
            ok &= row['seq'] == i and row['schema'] == 'consflow-generation-profile/1'
            if row['event'] == 'begin':
                ok &= row['parent_call_id'] == 0 or row['parent_call_id'] in opened
                opened[row['call_id']] = row
            elif row['event'] == 'end':
                begin = opened.pop(row['call_id'], None)
                ok &= begin is not None and row['status'] == 'returned'
                ok &= row['inclusive_s'] >= row['exclusive_s'] >= 0
        check(ok and not opened, name+' ordered complete nested profile')
        prefix = rows[:-1]
        open_ids = {r['call_id'] for r in prefix if r['event'] == 'begin'} - {r['call_id'] for r in prefix if r['event'] == 'end'}
        check(bool(open_ids), name+' actual truncated prefix retains open call')

    diagnostics = work/('diagnostics-'+str(time.time_ns()))
    diagnostics.mkdir()
    utility = diagnostics/'profile-failure.cpp'
    utility.write_text('''#include "profile/GenerationProfile.h"
#include <iostream>
int main(int argc, char** argv) {
  using namespace veval::profile;
  Sink sink(argv[1]);
  try {
    Phase outer("outer");
    { Phase inner("inner"); }
    sink.file.close(); sink.file.open("/dev/full");
    throw std::runtime_error("original-semantic-exception");
  } catch(const std::runtime_error& e) {
    if(std::string(e.what()) != "original-semantic-exception") return 2;
  }
  return sink.failed && sink.stack.empty() ? 0 : 3;
}
''')
    check(run(['g++', '-std=c++17', '-I', ROOT/'src', utility, '-o', diagnostics/'profile-failure'], work, 'compile-failure-unit').returncode == 0, 'header failure unit compiles')
    failure = run([diagnostics/'profile-failure', diagnostics/'failure-prefix.jsonl'], work, 'failure-unit')
    check(failure.returncode == 0 and failure.stderr.count('generation profile incomplete: write/flush failed') == 1,
          'write failure reported once; original exception and stack preserved')
    base = [ROOT/'build/veval', 'transport', ROOT/'test/tools/decoder_reach_unit.sv', '--top', 'decoder_reach_unit']
    for label, flags, profile in [
        ('existing', [], work/'decoder/on/profile.jsonl'),
        ('out-collision', ['--out', work/'collision-products'], work/'collision-products/profile.jsonl'),
        ('log-collision', ['--log', work/'collision-log'], work/'collision-log/profile.jsonl')]:
        result = run(base+flags+['--generation-profile', profile], work, label)
        check(result.returncode != 0 and 'generation profile' in result.stderr, label+' rejected before hardware')
    missing = run([ROOT/'build/veval', 'transport', work/'missing.sv', '--top', 'missing', '--generation-profile', diagnostics/'frontend-failure.jsonl'], work, 'frontend-failure')
    rows = [json.loads(x) for x in (diagnostics/'frontend-failure.jsonl').read_text().splitlines()]
    check(missing.returncode != 0 and any(r.get('status') == 'unwinding' for r in rows), 'original frontend error retains unwinding records')
    (diagnostics/'checks.json').write_text(json.dumps({'checks': checks, 'passed': sum(x['pass'] for x in checks), 'total': len(checks),
        'normalization': ['absolute lane output prefix', 'JSON wall_s only', 'exact generated // binary: SHA header line'],
        'probe_boundary': 'transport does not invoke the external field_query_probe executable'}, indent=2)+'\n')
    return all(x['pass'] for x in checks)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', required=True)
    parser.add_argument('--reuse', action='store_true')
    parser.add_argument('--baseline', type=Path)
    args = parser.parse_args()
    sys.exit(0 if suite(args.evidence, args.reuse, args.baseline) else 1)
