"""Development-only helpers for authoring source contracts on frozen netlists.

No synthesis, solver calls, transport decisions, or runtime result processing.
The netlist reader is deliberately restricted to the checked-in Yosys format;
the subsequent slang audit checks the actual elaborated scopes independently.
"""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def properties(path):
    text = re.sub(r'/\*.*?\*/|//[^\n]*', '', Path(path).read_text(), flags=re.S)
    found = re.findall(r'\b(\w+)\s*:\s*(assert|assume)\s+property\s*\((.*?)\);', text, re.S)
    assert len({x[0] for x in found}) == len(found), path
    return [(label, role, ' '.join(body.split())) for label, role, body in found]


def identifiers(text, replacements):
    """One simultaneous substitution, so introduced parent names are not remapped."""
    pattern = '|'.join(re.escape(k) for k in sorted(replacements, key=len, reverse=True))
    return re.sub(r'(?<![\w$])(?:' + pattern + r')(?![\w$])',
                  lambda m: replacements[m[0]], text)


class Netlist:
    def __init__(self, path):
        self.path = Path(path)
        self.text = self.path.read_text()
        self.modules = {}
        for m in re.finditer(r'^module\s+(\\[^\s]+|\w+)\s*\(([^;]+)\);', self.text, re.M):
            end = self.text.index('\nendmodule', m.end())
            self.modules[m[1].removeprefix('\\')] = (m.start(), m.end(), end, m[2])

    def body(self, name):
        _, begin, end, _ = self.modules[name]
        return self.text[begin:end]

    def declarations(self, name):
        decl = {}
        for kind, width, n in re.findall(
                r'^\s*(input|output|inout|wire|reg)\s+(\[[^]\n]+\]\s+)?(\\[^\s]+|\w+)\s*(?:;|=)',
                self.body(name), re.M):
            n = n.removeprefix('\\')
            if n not in decl or kind in ('input', 'output', 'inout'):
                decl[n] = (kind, width.strip() if width else '')
        return decl

    def ports(self, name):
        ports = [p.strip().removeprefix('\\') for p in self.modules[name][3].split(',')]
        decl = self.declarations(name)
        assert all(p in decl and decl[p][0] in ('input', 'output', 'inout') for p in ports), name
        return {p: decl[p] for p in ports}

    def width(self, name, port):
        width = self.declarations(name)[port][1]
        if not width:
            return 1
        m = re.fullmatch(r'\[(\d+):(\d+)\]', width)
        assert m, (name, port, width)
        return abs(int(m[1]) - int(m[2])) + 1

    def wrapper(self, top, name):
        ports = self.ports(name)
        args = [] if 'clk' in ports else ['input logic clk']
        for port, (direction, width) in ports.items():
            args.append(f'{direction} logic {width} {port}'.replace('  ', ' '))
        return [f'module {top}(' + ', '.join(args) + ');',
                f'  \\{name}  u_dut (',
                ',\n'.join(f'    .{p}({p})' for p in ports) + ');']

    def instances(self, name):
        body = self.body(name)
        out = []
        for m in re.finditer(r'^\s{2}(\\[^\s]+|\w+)\s+(\\[^\s]+|\w+)\s*\(', body, re.M):
            mod = m[1].removeprefix('\\')
            if mod not in self.modules:
                continue
            end = body.index(');', m.end())
            text = body[m.end():end]
            bindings = {}
            for p in re.finditer(r'\.([\w$]+)\s*\(', text):
                depth, i = 1, p.end()
                while depth:
                    assert i < len(text), (name, m[2], p[1])
                    if text[i] == '(':
                        depth += 1
                    elif text[i] == ')':
                        depth -= 1
                    i += 1
                bindings[p[1]] = text[p.end():i-1].strip()
            assert set(bindings) <= set(self.ports(mod)), (name, m[2], set(bindings) - set(self.ports(mod)))
            for port in self.ports(mod):
                bindings.setdefault(port, '')
            out.append((mod, m[2].removeprefix('\\'), bindings))
        return out

    def parent_expression(self, name, expr):
        """Use only nets declared in the selected parent, including bit/concat binds."""
        ports, decl = self.ports(name), self.declarations(name)
        tokens = re.compile(r'\\[^\s]+|(?<![\w\'])\b[A-Za-z_$][\w$]*\b')
        def replace(m):
            token = m[0].removeprefix('\\')
            if token in ports:
                return m[0]
            if token in decl:
                return 'u_dut.' + m[0] + (' ' if m[0].startswith('\\') else '')
            # Sized literals are consumed as part of their numeric token, not nets.
            if re.fullmatch('[bdhoBDHO][0-9a-fA-FxXzZ_]+', token):
                return m[0]
            raise AssertionError((name, expr, token))
        return tokens.sub(replace, expr)


class Corpus:
    def __init__(self, directory, netlist, prelude='-', includes='-'):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self.net = netlist
        self.prelude, self.includes = prelude, includes
        self.cases, self.rows = [], []

    def begin(self, case, module, scope='subsystem', form='shared', environment='none'):
        self.case, self.module, self.scope = case, module, scope
        self.form, self.environment = form, environment
        self.top = case.replace('-', '_') + '_spec'
        self.path = self.directory / (self.top + '.sv')
        self.lines = ['// Development-authored complete rule catalog; see rules.csv and README.md.',
                      '// References stop at the selected DUT own ports/shared wires.']
        self.lines += self.net.wrapper(self.top, module)
        self.seen, self.labels = {}, set()
        self.counts = dict(asserts=0, assumes=0)

    def emit(self, label, body, requirement, family, origin, role='assert', instance='-', note=''):
        assert re.fullmatch(r'\w+', label) and label not in self.labels, (self.case, label)
        self.labels.add(label)
        body = ' '.join(body.split())
        key = (role, body)
        alias = self.seen.get(key, '')
        self.rows.append(dict(case_id=self.case, label=label, role=role, requirement=requirement,
                             family=family, origin=origin, dut=self.module, instance=instance,
                             form=self.form, environment=self.environment,
                             included=int(not alias), alias_of=alias, note=note))
        if alias:
            return
        self.seen[key] = label
        self.lines += [f'  // {family}; {requirement}; {origin}',
                       f'  {label}: {role} property ({body});']
        self.counts[role + 's'] += 1

    def finish(self):
        self.path.write_text('\n'.join(self.lines + ['endmodule', '']))
        self.cases.append(dict(case_id=self.case, top=self.top, spec=str(self.path.relative_to(ROOT)),
                               design=str(self.net.path.relative_to(ROOT)), prelude=self.prelude,
                               includes=self.includes, scope=self.scope, **self.counts))
        print(f'{self.case}: {self.counts["asserts"]} P / {self.counts["assumes"]} A')

    def save(self):
        for filename, rows, delimiter in [('cases.tsv', self.cases, '\t'), ('rules.csv', self.rows, ',')]:
            with (self.directory / filename).open('w', newline='') as stream:
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]), delimiter=delimiter, lineterminator='\n')
                writer.writeheader()
                writer.writerows(rows)
