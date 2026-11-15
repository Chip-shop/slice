#!/usr/bin/env python3
"""Retarget only plugin C library headers; leave the repository sources unchanged."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import hashlib
import json
import shlex
import subprocess

OUT = Path(__file__).resolve().parent
CODE = Path('/home/leiqi/Veval-lower512-20261115')
BUILD = CODE / 'build-gcc12'
SYSROOT = OUT / 'plugin-compat/sysroot'
assert (SYSROOT / 'usr/include/features.h').is_file()
plugins = sorted(BUILD.glob('*.so'))
assert plugins


def rebuild(plugin):
    text = subprocess.check_output(['/usr/bin/ninja', '-t', 'commands', plugin.name], cwd=BUILD, text=True)
    commands = []
    for line in text.splitlines():
        if line.startswith(': && '):
            line = line[len(': && '):]
        if line.endswith(' && :'):
            line = line[:-len(' && :')]
        assert '&&' not in line and ';' not in line, line
        command = shlex.split(line)
        assert command[0] == '/usr/bin/g++-12', command
        if '-c' in command:
            command.insert(1, '--sysroot=' + str(SYSROOT))
        commands.append(command)
    assert len(commands) == 2
    with (OUT / ('plugin-compat/' + plugin.name + '.log')).open('w') as log:
        for command in commands:
            subprocess.run(command, cwd=BUILD, stdout=log, stderr=subprocess.STDOUT, check=True)
    versions = subprocess.check_output(['readelf', '--dyn-syms', '--wide', str(plugin)], text=True)
    assert 'GLIBC_2.38' not in versions and '__isoc23_' not in versions, plugin
    with plugin.open('rb') as stream:
        sha = hashlib.file_digest(stream, 'sha256').hexdigest()
    return {'plugin': str(plugin), 'sha256': sha, 'commands': commands,
            'glibc_2_38_required': False, 'repository_source_edited': False}


with ThreadPoolExecutor(max_workers=5) as workers:
    results = list(workers.map(rebuild, plugins))
(OUT / 'plugin-compat/build-receipt.json').write_text(json.dumps(results, indent=2) + '\n')
command = ['/home/leiqi/.local/oss-cad-suite/bin/yosys', '-Q', '-T']
for plugin in plugins:
    command += ['-m', str(plugin)]
command += ['-p', 'help']
process = subprocess.run(command, capture_output=True, text=True)
(OUT / 'plugin-load-compatible.log').write_text(process.stdout + process.stderr)
(OUT / 'plugin-load-compatible.json').write_text(json.dumps({'command': command, 'returncode': process.returncode}, indent=2) + '\n')
assert process.returncode == 0, process.stderr[-2000:]
subprocess.run(['git', 'diff', '--quiet', 'HEAD', '--'], cwd=CODE, check=True)
print('All unchanged-source plugins rebuilt against glibc 2.35 headers and loaded by the pinned Yosys.')
