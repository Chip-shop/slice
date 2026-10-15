"""Optional, subprocess-only typed compilation-unit enum bridge.

This reads the original recorded source context. It does not parse SV itself,
evaluate declarations by hand, or authorize an arbitrary include inventory.
"""
import argparse
import hashlib
import importlib.metadata
import json
from pathlib import Path
import re
import time
from relocated_paths import relocate


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def resolve(request):
    # Imported only in this bounded child, only for an actual $unit request.
    import pyslang
    import source_sigma
    job = request['job']
    ref = job['provenance']['effective_config']
    if digest(ref['path']) != ref['sha256']:
        raise ValueError('original frontend configuration changed')
    cfg = relocate(json.loads(Path(ref['path']).read_text()))
    frontend = cfg['frontend']
    declared = job['frontend']
    defines = dict(item.split('=', 1) if '=' in item else (item, '')
                   for item in frontend.get('defines', []))
    if (declared['defines'] != defines or declared['include_order'] != frontend.get('include_paths', []) or
            declared['systemverilog'] != frontend.get('system_verilog', True)):
        raise ValueError('actual Job frontend differs from original constant context')
    link = source_sigma.bind_job(frontend, cfg, job)
    source = Path(link['boundary_source'])
    inventory = {row['path']: row['sha256'] for row in frontend['input_identities']}
    paths = set(frontend['file_order'])
    for directory in frontend.get('include_paths', []):
        paths.update(str(p.resolve()) for p in Path(directory).rglob('*') if p.is_file())
    def verify_bytes():
        if {p: digest(p) for p in paths} != inventory:
            raise ValueError('original constant source/include bytes changed')
    verify_bytes()
    names = request['names']
    if not names or any(not re.fullmatch(r'\$unit::[A-Za-z_]\w*', n) for n in names) or len(names) != len(set(names)):
        raise ValueError('invalid compilation-unit constant request')
    prior = frontend['file_order'][:frontend['file_order'].index(str(source))]

    def manager():
        sm = pyslang.SourceManager()
        for directory in frontend.get('include_paths', []):
            sm.addUserDirectories(directory)
        options = pyslang.PreprocessorOptions()
        options.predefines = frontend.get('defines', [])
        return sm, pyslang.Bag([options])

    sm, options = manager()
    original = pyslang.SyntaxTree.fromFiles(prior + [str(source)], sm, options)
    if original.diagnostics:
        raise ValueError(pyslang.DiagnosticEngine.reportAll(sm, original.diagnostics))
    modules = [m for m in original.root.members if m.kind == pyslang.SyntaxKind.ModuleDeclaration]
    if not modules or str(modules[0].header.name).strip() != frontend['top']:
        raise ValueError('original constant boundary module is absent or ambiguous')
    token = modules[0].header.moduleKeyword
    location = sm.getFullyOriginalLoc(token.location)
    if location != token.location or Path(sm.getFileName(location)).resolve() != source:
        raise ValueError('constant source module keyword is not a direct original-source token')
    raw = source.read_bytes()
    end = location.offset
    if not 0 <= end < len(raw) or raw[end:end+6] != b'module':
        raise ValueError('original module keyword byte boundary is invalid')
    prefix = raw[:end].decode('utf-8', errors='strict')
    sm, options = manager()
    # Virtual buffers keep their original paths, including quoted-relative
    # include resolution and original declaration SourceLocations.
    buffers = [sm.assignText(p, Path(p).read_text()) for p in prior]
    buffers.append(sm.assignText(str(source), prefix))
    tree = pyslang.SyntaxTree.fromBuffers(buffers, sm, options)
    compilation = pyslang.Compilation()
    compilation.addSyntaxTree(tree)
    compilation.getRoot()
    diagnostics = compilation.getAllDiagnostics()
    if diagnostics:
        raise ValueError(pyslang.DiagnosticEngine.reportAll(sm, diagnostics))
    opened = []
    for buffer in sm.getAllBuffers():
        path = Path(sm.getFileName(pyslang.SourceLocation(buffer, 0))).resolve()
        if str(path) not in inventory or digest(path) != inventory[str(path)]:
            raise ValueError('compiler opened a source outside recorded original inputs: ' + str(path))
        opened.append({'path': str(path), 'sha256': inventory[str(path)]})
    unit = compilation.getCompilationUnit(tree.root)
    rows = []
    for name in names:
        symbol = unit.lookupName(name)
        if not isinstance(symbol, pyslang.EnumValueSymbol):
            raise ValueError('unknown or unsupported compilation-unit enum: ' + name)
        value = symbol.value
        bits = value.value
        if not isinstance(bits, pyslang.SVInt) or bits.hasUnknown or value.hasUnknown():
            raise ValueError('unknown/nonintegral compilation-unit enum: ' + name)
        width, signed = symbol.type.bitWidth, symbol.type.isSigned
        if not 1 <= width <= 64 or bits.bitWidth != width or bits.isSigned != signed:
            raise ValueError('unsupported compilation-unit enum type: ' + name)
        declaration = Path(sm.getFileName(symbol.location)).resolve()
        if str(declaration) not in inventory or digest(declaration) != inventory[str(declaration)]:
            raise ValueError('enum declaration is outside recorded original inputs: ' + name)
        rows.append({'name': name, 'literal': bits.toString(pyslang.LiteralBase.Hex, True),
                     'width': width, 'signed': signed, 'type': str(symbol.type),
                     'declaration': str(declaration), 'declaration_sha256': digest(declaration),
                     'line': sm.getLineNumber(symbol.location), 'syntax': str(symbol.syntax)})
    verify_bytes()
    if digest(ref['path']) != ref['sha256'] or source_sigma.bind_job(frontend, cfg, job) != link:
        raise ValueError('constant Job/Product/config binding changed during compiler read')
    return {'bindings': rows, 'job_input_binding': link, 'effective_config': ref,
            'frontend': frontend, 'source': str(source), 'source_sha256': digest(source),
            'prefix_end_exclusive_byte_offset': end,
            'prefix_sha256': hashlib.sha256(raw[:end]).hexdigest(),
            'prior_files': [{'path': p, 'sha256': digest(p)} for p in prior],
            'compiler_opened_files': opened,
            'compiler': {'version': importlib.metadata.version('pyslang'),
                         'module': pyslang.__file__, 'module_sha256': digest(pyslang.__file__),
                         'extension': pyslang.pyslang.__file__,
                         'extension_sha256': digest(pyslang.pyslang.__file__)}}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--request', required=True)
    parser.add_argument('--out', required=True)
    args = parser.parse_args()
    started = time.monotonic()
    try:
        result = dict(resolve(json.loads(Path(args.request).read_text())), status='checked')
    except (ImportError, OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
        result = {'status': 'unsupported', 'reason': str(exc)}
    result.update(wall_s=time.monotonic()-started, helper_sha256=digest(__file__))
    Path(args.out).write_text(json.dumps(result, indent=2) + '\n')
    return 0 if result['status'] == 'checked' else 2


if __name__ == '__main__':
    raise SystemExit(main())
