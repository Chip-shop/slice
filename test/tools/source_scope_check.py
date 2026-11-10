#!/usr/bin/env python3
"""Development audit: source specs may use only the selected DUT's own scope.

The wrapper's single DUT binding selects the experimental root. Resolve names
with slang rather than counting dots: escaped identifiers can contain dots.
Inspect all source expressions, including aliases, monitors and functions.
"""
import argparse
import csv
from pathlib import Path

import pyslang

ROOT = Path(__file__).resolve().parents[2]


def check_source_scope(compilation, manager, source, top):
    wrapper = next(i for i in compilation.getRoot().topInstances if i.name == top)
    bindings = [member for member in wrapper.body if type(member).__name__ == 'InstanceSymbol']
    assert len(bindings) == 1, 'expected one selected DUT binding'
    dut = bindings[0]
    permitted = (wrapper.body, dut.body)
    found, rejected = set(), set()

    def inspect(node):
        kind = type(node).__name__
        if kind not in ('HierarchicalValueExpression', 'CallExpression'):
            return
        file = manager.getFileName(node.sourceRange.start)
        if Path(str(file)).resolve() != Path(source).resolve():
            return
        if kind == 'CallExpression':
            if node.isSystemCall:
                return
            symbol = node.subroutine
        else:
            symbol = node.getSymbolReference()
        if symbol is None or symbol.parentScope is None:
            rejected.add(str(node.syntax))
            return
        owner = symbol.parentScope.containingInstance
        if owner not in permitted:
            rejected.add(str(node.syntax).strip())
        elif owner == dut.body:
            found.add(symbol.name)

    wrapper.body.visit(inspect)
    assert not rejected, 'cross-hierarchy source reference(s): ' + ', '.join(sorted(rejected))
    return sorted(found)


def self_test():
    prefix = '''module leaf(input logic x);
      function logic f(); return x; endfunction
    endmodule
    module mid(input logic i);
      wire shared=i; leaf c(shared); leaf \\name.with.dot (shared);
    endmodule
    module scope_test(input logic clk, i); mid u_dut(i);
    '''
    samples = [
        ('ports', 'p: assert property (@(posedge clk) i);', True),
        ('own-shared', 'p: assert property (@(posedge clk) u_dut.shared);', True),
        ('child', 'p: assert property (@(posedge clk) u_dut.c.x);', False),
        ('escaped-child', 'p: assert property (@(posedge clk) u_dut.\\name.with.dot .x);', False),
        ('alias', 'wire alias_x=u_dut.c.x; p: assert property (@(posedge clk) alias_x);', False),
        ('function-body', 'function logic f(); return u_dut.c.x; endfunction p: assert property (@(posedge clk) f());', False),
        ('child-function', 'p: assert property (@(posedge clk) u_dut.c.f());', False),
        ('monitor', 'logic q; always @(posedge clk) q<=u_dut.c.x; p: assert property (@(posedge clk) q);', False),
    ]
    for label, body, expected in samples:
        tree = pyslang.SyntaxTree.fromText(prefix + body + ' endmodule', name='scope-audit.sv')
        compilation = pyslang.Compilation()
        compilation.addSyntaxTree(tree)
        assert not [d for d in compilation.getAllDiagnostics() if d.isError()], label
        try:
            check_source_scope(compilation, tree.sourceManager, 'scope-audit.sv', 'scope_test')
            accepted = True
        except AssertionError:
            accepted = False
        assert accepted == expected, label
    print(f'Scope audit: {len(samples)} positive/negative checks passed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--self-test', action='store_true')
    parser.add_argument('--manifest', action='append', type=Path,
                        help='Audit this cases.tsv instead of the default active manifests; repeatable')
    parser.add_argument('--out', type=Path, default=ROOT/'experiment/coral-source-scope-20261103/source-scope.csv')
    args = parser.parse_args()
    self_test()
    if args.self_test:
        return
    cases = []
    manifests = args.manifest or [ROOT/'benchmark'/path/'cases.tsv' for path in
                                  ('coral-npu/spec/propagation', 'PLENA_full/spec/propagation',
                                   'coral-npu/spec/assumption-propagation')]
    for path in manifests:
        with path.open() as stream:
            cases.extend(csv.DictReader(stream, delimiter='\t'))
    rows = []
    for case in cases:
        driver = pyslang.Driver()
        driver.addStandardArgs()
        command = ['--timescale=1ns/1ps', '--single-unit', '--allow-use-before-declare',
                   '--allow-dup-initial-drivers', '--top', case['top']]
        if case['includes'] != '-':
            command.extend('-I' + str(ROOT/p) for p in case['includes'].split(';'))
        if case['prelude'] != '-':
            command.append(str(ROOT/case['prelude']))
        command.extend((str(ROOT/case['design']), str(ROOT/case['spec'])))
        assert driver.parseCommandLine(' '.join(command)) and driver.processOptions() and driver.parseAllSources()
        compilation = driver.createCompilation()
        errors = [d for d in compilation.getAllDiagnostics() if d.isError()]
        assert not errors, pyslang.DiagnosticEngine.reportAll(driver.sourceManager, errors)
        references = check_source_scope(compilation, driver.sourceManager, ROOT/case['spec'], case['top'])
        rows.append(dict(case=case['case_id'], asserts=case['asserts'], assumes=case['assumes'],
                         status='pass', selected_dut_shared_names=';'.join(references)))
        print(case['case_id'] + ': scope audit passed', flush=True)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(f'{len(rows)} source entries passed; {args.out}')


if __name__ == '__main__':
    main()
