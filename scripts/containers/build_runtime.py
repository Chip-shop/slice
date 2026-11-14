#!/usr/bin/env python3
"""Package an installed campaign runtime without rebuilding its executables."""
import argparse
import hashlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from container_store import engine_command

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', required=True)
    parser.add_argument('--out', required=True)
    parser.add_argument('--tag', required=True)
    parser.add_argument('--engine', default='podman')
    args = parser.parse_args()
    engine, is_podman = engine_command(args.engine)
    if not is_podman:
        parser.error('this local runtime packager uses Podman to produce a Docker-format image')
    run, out = Path(args.run).resolve(), Path(args.out).resolve()
    if not out.is_relative_to(ROOT / 'experiment'):
        parser.error('--out must be under this checkout\'s experiment/')
    manifest = json.loads((run / 'manifest.json').read_text())
    state = json.loads((run / 'state.json').read_text())
    if any(rows[-1]['status'] == 'running' or not rows[-1].get('cleanup_confirmed')
           for rows in state['operations'].values()):
        parser.error('finish or clean up the active campaign attempt first')
    runtime = json.loads((run / 'operator/runtime.json').read_text())
    if sys.executable != manifest['environment']['PYTHON'] or sys.version != manifest['python']:
        parser.error('use the campaign\'s exact Python interpreter')
    for item in [*runtime['refs'], *manifest['tools'].values()]:
        if sha(item['path']) != item['sha256']:
            raise ValueError('installed runtime changed: ' + item['path'])
    if str(ROOT) != manifest['root']:
        parser.error('package at the campaign\'s recorded repository path')
    out.mkdir(parents=True, exist_ok=False)
    context = out / 'context'
    rootfs = context / 'rootfs'
    rootfs.mkdir(parents=True)
    elf_inputs = set()

    def target(path):
        return rootfs / str(path).lstrip('/')

    def copy_file(source, destination=None, inspect=True):
        source = Path(source)
        destination = target(destination or source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        if destination.is_symlink():
            destination.unlink()
        shutil.copy2(source, destination, follow_symlinks=True)
        if inspect:
            with source.open('rb') as stream:
                if stream.read(4) == b'\x7fELF':
                    elf_inputs.add(source)

    def text_file(path, text, mode=0o644):
        dest = target(path)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(text)
        dest.chmod(mode)

    for directory in ('usr/bin', 'usr/lib', 'usr/lib64', 'tmp', 'run', 'proc', 'sys', 'dev'):
        target(directory).mkdir(parents=True, exist_ok=True)
    for name, dest in (('bin', 'usr/bin'), ('lib', 'usr/lib'), ('lib64', 'usr/lib64')):
        target(name).symlink_to(dest)
    target('tmp').chmod(0o1777)

    # A small, fixed source snapshot gives legacy git-based identity reads their
    # own repository. It is never a mount of the developer's checkout.
    image_repo = target(ROOT)
    image_repo.mkdir(parents=True)
    archive = subprocess.Popen(['git', '-C', str(ROOT), 'archive', runtime['commit']], stdout=subprocess.PIPE)
    unpack = subprocess.run(['tar', '-x', '-C', str(image_repo)], stdin=archive.stdout)
    archive.stdout.close()
    if archive.wait() or unpack.returncode:
        raise RuntimeError('source snapshot failed')
    tags = runtime.get('tags') or []
    if not tags:
        raise ValueError('a tagged runtime is required for the shallow image snapshot')
    subprocess.run(['git', 'clone', '--bare', '--no-local', '--depth=1', '--single-branch',
                    '--branch', tags[0], ROOT.as_uri(), str(image_repo / '.git')], check=True)
    git = ['git', '--git-dir=' + str(image_repo / '.git'), '--work-tree=' + str(image_repo)]
    subprocess.run([*git, 'remote', 'remove', 'origin'], check=True)
    subprocess.run([*git, 'config', 'core.bare', 'false'], check=True)
    subprocess.run([*git, 'read-tree', 'HEAD'], check=True)
    if subprocess.check_output([*git, 'rev-parse', 'HEAD'], text=True).strip() != runtime['commit']:
        raise ValueError('release tag moved')

    for item in runtime['refs']:
        copy_file(item['path'])
    ebmc = manifest['environment'].get('EBMC_BINARY')
    if ebmc and Path(ebmc).is_file():
        copy_file(Path(ebmc))
    build = Path(manifest['environment']['CONSFLOW_BUILD_DIR'])
    # Several existing small tests use ROOT/build. Both names resolve inside
    # the image; the launcher must never mount the host's build over them.
    target(ROOT / 'build').symlink_to(str(build))

    commands = ('bash env dirname readlink realpath uname date tee mkdir cat cp mv rm '
                'head tail sha256sum timeout sleep ps kill chmod touch printf whoami '
                'true false getconf which find sort sed grep awk ls du id git time ldd').split()
    for name in commands:
        copy_file('/usr/bin/' + name)
    target('/usr/bin/sh').symlink_to('bash')
    copy_file('/usr/bin/python3.9')
    target('/usr/bin/python3').unlink(missing_ok=True)
    target('/usr/bin/python3').symlink_to('python3.9')
    for directory in ('/usr/lib/python3.9', '/usr/lib64/python3.9'):
        shutil.copytree(directory, target(directory), dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('site-packages', '__pycache__', '*.pyc'))
        elf_inputs.update(p for p in Path(directory, 'lib-dynload').glob('*.so'))

    import pyslang
    package = Path(pyslang.__file__).parent
    shutil.copytree(package, target(package), ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    elf_inputs.update(package.rglob('*.so'))
    metadata = Path(importlib.metadata.distribution('pyslang')._path)
    shutil.copytree(metadata, target(metadata))

    oss = Path(manifest['environment']['OSS_CAD_BIN']).parent
    shutil.copytree(oss, target(oss), symlinks=True,
                    ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
    for name in ('cvc5', 'ltl2tgba'):
        path = Path(manifest['tools'][name]['path'])
        copy_file(path)

    # ldd is used only on the already installed, trusted executable set. The
    # compiler/solver suite carries its own loader and libraries unchanged.
    libraries = {}
    for path in sorted(elf_inputs):
        result = subprocess.run(['/usr/bin/ldd', str(path)], text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if 'not found' in result.stdout:
            raise ValueError('unresolved runtime dependency: ' + str(path) + '\n' + result.stdout)
        for line in result.stdout.splitlines():
            match = re.search(r'(?:(\S+)\s+=>\s+)?(/\S+)\s+\(', line)
            if not match:
                continue
            soname, source = match.groups()
            # Spot was installed with a temporary RPATH. Its exact resolved
            # bytes belong in the image's normal loader path, not that temp tree.
            dest = '/usr/lib64/' + soname if soname and source.startswith('/home/') else source
            if dest in libraries and sha(libraries[dest]) != sha(source):
                raise ValueError('conflicting loader dependency: ' + dest)
            libraries[dest] = source
    for destination, source in sorted(libraries.items()):
        copy_file(source, destination, inspect=False)
    for name in ('libnss_files.so.2', 'libnss_dns.so.2'):
        copy_file('/usr/lib64/' + name, inspect=False)
    for path in ('/etc/os-release', '/etc/localtime'):
        copy_file(path, inspect=False)
    for name in ('bash', 'coreutils', 'glibc', 'python3', 'python3-libs', 'git-core', 'sqlite-libs'):
        folder = Path('/usr/share/licenses') / name
        if folder.is_dir():
            shutil.copytree(folder, target(folder), symlinks=True)
    text_file('/etc/passwd', 'root:x:0:0:root:/root:/bin/bash\nmagna:x:1000:1000:runtime:/home/magna:/bin/bash\n')
    text_file('/etc/group', 'root:x:0:\nmagna:x:1000:\n')
    text_file('/etc/nsswitch.conf', 'passwd: files\ngroup: files\nhosts: files dns\n')
    text_file('/etc/gitconfig', '[safe]\n\tdirectory = ' + str(ROOT) + '\n')
    text_file('/opt/consflow/runtime.json', json.dumps(runtime, indent=2) + '\n')
    text_file('/opt/consflow/runtime-files.tsv', ''.join(
        item['sha256'] + '\t' + item['path'] + '\n'
        for item in [*runtime['refs'], *manifest['tools'].values()]))

    native_env = {key: value for key, value in manifest['environment'].items()
                  if key.startswith('CONSFLOW_') and key not in ('CONSFLOW_PATH_MAP', 'CONSFLOW_RESULT_DB')}
    env = dict(HOME='/home/magna', USER='magna', LOGNAME='magna', LC_ALL='C', LANG='C',
               PATH='/usr/local/bin:/usr/bin:/bin:/home/magna/.local/bin:' + str(oss / 'bin'),
               PYTHON='/usr/bin/python3', PYTHONDONTWRITEBYTECODE='1', TMPDIR='/tmp',
               OSS_CAD_BIN=str(oss / 'bin'), EBMC_BINARY=manifest['environment']['EBMC_BINARY'], **native_env)
    dockerfile = ['FROM scratch', 'COPY --chown=1000:1000 rootfs/ /']
    dockerfile += ['ENV ' + key + '=' + json.dumps(value) for key, value in env.items()]
    dockerfile += ['LABEL org.opencontainers.image.revision=' + json.dumps(runtime['commit']),
                   'LABEL io.consflow.root=' + json.dumps(str(ROOT)),
                   'LABEL io.consflow.build=' + json.dumps(str(build)),
                   'WORKDIR ' + str(ROOT), 'USER 1000:1000',
                   'CMD ["/usr/bin/bash", "--noprofile", "--norc"]']
    (context / 'Dockerfile').write_text('\n'.join(dockerfile) + '\n')
    (out / 'Dockerfile').write_text('\n'.join(dockerfile) + '\n')
    (out / 'packaged-files.tsv').write_text(target('/opt/consflow/runtime-files.tsv').read_text())
    (out / 'libraries.tsv').write_text(''.join(a + '\t' + b + '\n' for a, b in sorted(libraries.items())))
    command = [*engine, 'build', '--format=docker', '--layers=false', '--network=none',
               '--pull=never', '--tag', args.tag, '--iidfile', str(out / 'image.id'), str(context)]
    print('Building image:', args.tag, flush=True)
    with (out / 'build.log').open('w') as log:
        subprocess.run(command, check=True, stdout=log, stderr=subprocess.STDOUT,
                       env=dict(os.environ, TMPDIR=str(out)))
    (out / 'image.txt').write_text(args.tag + '\n' + (out / 'image.id').read_text())
    # The immutable image now owns the snapshot. Keep small receipts, not a
    # second multi-gigabyte root filesystem beside the image.
    shutil.rmtree(context)
    print('Built', args.tag, (out / 'image.id').read_text().strip(), flush=True)


if __name__ == '__main__':
    main()
