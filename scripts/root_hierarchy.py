"""Conservative root correspondence for literal, unsigned hierarchical registers.

Only identity-bound, nonparameterized source declarations supply vector types.
This is not an SV elaborator and never evaluates design transition relations.
"""
import hashlib
import json
from pathlib import Path
import re
import sby_engine as sva

class Unsupported(ValueError):
    pass

NAME = r'[A-Za-z_][A-Za-z_0-9$]*'
MODULE = r'(?:\\[^\s]+(?=\s)|'+NAME+r')'
PATH = NAME+r'(?:\.'+NAME+r')+'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def code(text):
    """Preserve offsets while removing comments; strings are unsupported."""
    out, at = [], 0
    while at < len(text):
        if text.startswith('//', at):
            end = text.find('\n', at)
            end = len(text) if end < 0 else end
            out.append(' '*(end-at)); at = end
        elif text.startswith('/*', at):
            end = text.find('*/', at+2)
            if end < 0:
                raise Unsupported('unterminated source comment')
            end += 2
            out.append(''.join('\n' if c=='\n' else ' ' for c in text[at:end])); at = end
        elif text[at] in ('"', '`'):
            raise Unsupported('strings/preprocessing/macros need verified expanded types')
        else:
            out.append(text[at]); at += 1
    return ''.join(out)

def modules(inputs):
    index = {}
    for path, raw in inputs.items():
        clean = code(raw.decode())
        markers = list(re.finditer(r'(?m)^\s*(module|endmodule)\b', clean))
        tokens=[m[0] for m in re.finditer(MODULE,clean) if m[0] in ('module','endmodule')]
        if len(tokens)!=len(markers):
            raise Unsupported('module boundaries outside supported lexical layout')
        if len(markers)%2:
            raise Unsupported('module boundaries unavailable')
        for start, finish in zip(markers[::2], markers[1::2]):
            if start[1]!='module' or finish[1]!='endmodule':
                raise Unsupported('nested/ambiguous module boundaries')
            header = re.match(r'\s*module\s+('+MODULE+r')\s*\(', clean[start.start():finish.start()])
            if header is None:
                raise Unsupported('parameterized/unsupported module header')
            name = header[1].removeprefix('\\')
            if name in index:
                raise Unsupported('duplicate module: '+name)
            open_at = start.start()+header.end()-1
            close_at = sva.balanced_end(clean, open_at)
            if close_at >= finish.start() or not re.match(r'\s*;', clean[close_at+1:finish.start()]):
                raise Unsupported('unsupported module header ending')
            index[name] = dict(path=path, sha256=digest(raw), start=start.start(),
                               end=finish.end(), header=clean[open_at+1:close_at],
                               body=clean[close_at+1:finish.start()],
                               body_offset=close_at+1)
    return index

def supported_module(module):
    if re.search(r'\b(parameter|localparam|generate|genvar|task|class|package)\b|#\s*\(', module['body']):
        raise Unsupported('parameters/generate/nested declaration scopes unsupported')

def resolve(index, sigma, scope, path, audit):
    parts = path.split('.')
    module_name, absolute = scope, scope
    steps = []
    evidence = dict(path=path, steps=steps, status='incomplete')
    audit.append(evidence)
    for instance_name in parts[:-1]:
        parent = index.get(module_name)
        if parent is None:
            raise Unsupported('missing exact module: '+module_name)
        supported_module(parent)
        declarations = [(m[1].removeprefix('\\'), m.start()) for m in
                        re.finditer(r'('+MODULE+r')\s+('+NAME+r')\s*\(', parent['body'])
                        if m[2]==instance_name]
        if len(declarations)!=1:
            raise Unsupported('missing/ambiguous instance declaration: '+absolute+'.'+instance_name)
        declared, position = declarations[0]
        module_scope(parent['body'],position)
        statement_boundary(parent['body'],position)
        absolute += '.'+instance_name
        edges = [e for e in sigma['edges'] if e.get('instance')==absolute]
        if len(edges)!=1:
            raise Unsupported('missing/ambiguous sigma path: '+absolute)
        if edges[0].get('module')!=declared:
            raise Unsupported('sigma/declaration module mismatch: '+absolute)
        steps.append(dict(instance=absolute, parent_module=module_name, module=declared,
                          declaration_path=parent['path'], declaration_sha256=parent['sha256'],
                          declaration_offset=parent['body_offset']+position))
        module_name = declared
    leaf = index.get(module_name)
    if leaf is None:
        raise Unsupported('missing leaf module')
    supported_module(leaf)
    name = parts[-1]
    if re.search(r'\b'+re.escape(name)+r'\b', leaf['header']):
        raise Unsupported('hierarchical leaf must be an internal declared register')
    declarations = [m for m in re.finditer(r'(?m)^\s*(?:reg|wire|logic|input|output|inout)\b[^;]*;', leaf['body'])
                    if re.search(r'\b'+re.escape(name)+r'\b', m[0])]
    if len(declarations)!=1:
        raise Unsupported('missing/ambiguous register declaration: '+absolute+'.'+name)
    declaration = declarations[0]
    module_scope(leaf['body'], declaration.start())
    statement_boundary(leaf['body'], declaration.start())
    match = re.fullmatch(r'\s*reg\s*\[\s*(\d+)\s*:\s*0\s*\]\s*'+re.escape(name)+r'\s*;', declaration[0])
    if match is None or not 1 <= int(match[1])+1 <= 32:
        raise Unsupported('register range/sign/layout outside literal unsigned [N:0]')
    width = int(match[1])+1
    identity = absolute+'.'+name
    evidence.update(identity=identity, module=module_name, status='resolved',
                      declaration_path=leaf['path'], declaration_sha256=leaf['sha256'],
                      declaration_offset=leaf['body_offset']+declaration.start(),
                      declaration=declaration[0].strip(), range=[width-1,0],
                      width=width, signed=False, bits=[(identity,bit) for bit in range(width)])
    return identity, width

def statement_boundary(body, position):
    if body[:position].rsplit(';',1)[-1].strip():
        raise Unsupported('conditional/qualified declaration statement unsupported')

def module_scope(body, position):
    """A procedural/function-local name is not an instance member."""
    depth = 0
    for token in re.findall(MODULE, body[:position]):
        if token in ('begin','case','casex','casez','fork','function'): depth += 1
        elif token in ('end','endcase','join','endfunction'): depth -= 1
        if depth < 0:
            raise Unsupported('unbalanced declaration scope')
    if depth:
        raise Unsupported('block/function-local declaration is not a module member')

def source_property(module, label):
    properties = list(re.finditer(r'\b'+re.escape(label)+r'\s*:\s*assert\s+property\s*\(', module['body']))
    if len(properties)!=1:
        raise Unsupported('property is not unique in exact module scope')
    module_scope(module['body'],properties[0].start())
    statement_boundary(module['body'],properties[0].start())
    start = properties[0].end()-1
    end = sva.balanced_end(module['body'],start)
    statement = module['body'][start+1:end].strip()
    clock = re.fullmatch(r'@\(\s*(posedge|negedge)\s+('+NAME+r')\s*\)\s*(.*)',statement,re.S)
    if clock is None:
        raise Unsupported('unsupported property sampling')
    return clock

def scalar_input(index, scope, name):
    declarations = list(re.finditer(r'\binput\s+(?:logic\s+)?('+NAME+r')\s*(?=,|$)', index[scope]['header']))
    if sum(m[1]==name for m in declarations)!=1:
        raise Unsupported('clock/guard lacks unique scalar input declaration: '+name)

def shape(text):
    text = sva.strip_outer_parens(text.strip())
    guard = re.match(r'^disable\s+iff\s*\(\s*('+NAME+r')\s*\)\s*(.*)$', text, re.S)
    if guard is None:
        raise Unsupported('hierarchical lane requires unchanged simple disable guard')
    compare = re.fullmatch(r'('+PATH+r')\s*<\s*(\d+|\d+\x27[dD]\d+)', sva.strip_outer_parens(guard[2].strip()))
    if compare is None:
        raise Unsupported('hierarchical predicate outside unsigned whole-register < literal')
    return guard, compare

def predicate(text, index, sigma, scope, reads):
    guard, compare = shape(text)
    scalar_input(index,scope,guard[1])
    identity, width = resolve(index, sigma, scope, compare[1], reads)
    literal = compare[2]
    if "'" in literal:
        size, digits = re.fullmatch(r'(\d+)\x27[dD](\d+)', literal).groups()
        literal_width, signed, value = int(size), False, int(digits)
        if not 1 <= literal_width <= 32 or value >= 1 << literal_width:
            raise Unsupported('sized literal truncation/width unsupported')
    else:
        literal_width, signed, value = 32, True, int(literal)
        if value >= 1 << 31:
            raise Unsupported('unsized decimal exceeds signed32 lane')
    if value >= 1 << width:
        raise Unsupported('constant does not fit actual unsigned register')
    context_width = max(width, literal_width)
    reads[-1]['comparison'] = dict(literal=literal, literal_width=literal_width,
                                  literal_signed=signed, value=value,
                                  context_width=context_width, context_signed=False,
                                  signal_extension='zero',
                                  rule='unsigned whole-register < nonnegative fitting literal; zero extension preserves both values')
    return ('always', ('disable', scope+'.'+guard[1], ('unsigned-less', identity, width, value)))

def check(source, scope, instance, entry, body, clock, edge, job, sigma, sampling, audit):
    """Caller supplies sigma only after its normal from_job identity audit."""
    import source_sigma
    def budget_check():
        stage = source_sigma._ACTIVE_STAGE.get()
        if stage is not None:
            stage.check()
    budget_check()
    shape(body)
    ref = job['provenance']['effective_config']
    config_bytes = Path(ref['path']).read_bytes()
    if digest(config_bytes)!=ref['sha256']:
        raise Unsupported('hierarchical frontend config identity changed')
    config = json.loads(config_bytes)
    frontend = config['frontend']
    if frontend.get('include_paths') or frontend.get('defines') or frontend.get('system_verilog') is not True:
        raise Unsupported('hierarchical typed lane requires no include/defines and SystemVerilog')
    if job['frontend']!={'include_order':[], 'defines':{}, 'systemverilog':True}:
        raise Unsupported('actual Job frontend differs from narrow original context')
    if ' '.join(job['target']['sentence'].split())!=' '.join(body.split()) or job['setup']['clock']!=clock or job['setup']['clock_edge']!=edge:
        raise Unsupported('actual Job predicate/sampling differs from requested target')
    if frontend['top']!=scope or entry.rsplit('.',1)[0]!=scope or job['target']['top']!=scope or job['target']['instance']!=instance or job['target']['source_entry']!=entry:
        raise Unsupported('hierarchical source scope/actual Job identity mismatch')
    # Preserve the existing actual Job/product/design-order binding check.
    root_edges=[e for e in sigma['edges'] if e.get('instance')==instance]
    if len(root_edges)!=1 or root_edges[0].get('module')!=job['target']['module']:
        raise Unsupported('actual Job root module has no unique sigma identity')
    link = source_sigma.bind_job(frontend, config, job)
    expected = {r['path']:r['sha256'] for r in frontend['input_identities']}
    if len(expected)!=len(frontend['input_identities']) or set(expected)!=set(frontend['file_order']):
        raise Unsupported('ambiguous frontend input identities')
    inputs = {path:Path(path).read_bytes() for path in frontend['file_order']}
    if any(digest(raw)!=expected[path] for path,raw in inputs.items()) or link['boundary_source']!=str(Path(source).resolve()):
        raise Unsupported('hierarchical declaration/source input identity mismatch')
    index = modules(inputs)
    if scope not in index or Path(index[scope]['path']).resolve()!=Path(source).resolve():
        raise Unsupported('source module is not uniquely in the recorded boundary file')
    label = entry.rsplit('.',1)[1]
    source_clock = source_property(index[scope],label)
    reads = []
    audit.update(schema='consflow-root-hierarchical/1', declarations=reads,
                 job_input_binding=link, effective_config=ref,
                 inputs=[dict(path=path,sha256=expected[path]) for path in frontend['file_order']])
    a = predicate(source_clock[3],index,sigma,scope,reads)
    products=[r for r in job['inputs'] if r['role']=='product']
    if len(products)!=1:
        raise Unsupported('actual Product identity unavailable')
    product=products[0]
    product_bytes=Path(product['path']).read_bytes()
    if digest(product_bytes)!=product['sha256']:
        raise Unsupported('actual Product bytes changed')
    import consflow_product
    head,_=consflow_product.parse_product(product['path'])
    if head.get('module')!=job['target']['module'] or head.get('instance')!=instance:
        raise Unsupported('actual Product module/instance differs from Job')
    target_inputs={path:raw for path,raw in inputs.items() if str(Path(path).resolve())!=str(Path(source).resolve())}
    target_inputs[product['path']]=product_bytes
    target_index=modules(target_inputs)
    target_clock = source_property(target_index[scope],label)
    if target_clock[1]!=edge or target_clock[2]!=clock or ' '.join(target_clock[3].split())!=' '.join(body.split()):
        raise Unsupported('actual Product predicate/sampling differs from requested target')
    b = predicate(body,target_index,sigma,scope,reads)
    if any(not read['identity'].startswith(instance+'.') for read in reads):
        raise Unsupported('predicate is outside actual Job root instance')
    scalar_input(index,scope,source_clock[2])
    scalar_input(target_index,scope,clock)
    audit.update(schema='consflow-root-hierarchical/1', source_sentence=source_clock[3],
                 target_sentence=body, source_ast=a, target_ast=b, declarations=reads,
                 job_input_binding=link, effective_config=ref,
                 inputs=[dict(path=path,sha256=expected[path]) for path in frontend['file_order']],
                 source_clock=source_clock[2], source_edge=source_clock[1],
                 target_clock=clock,target_edge=edge,actual_product=product)
    valid = a==b and source_clock[1]==edge and sampling(sigma,scope,source_clock[2],instance,clock)
    if any(digest(Path(path).read_bytes())!=expected[path] for path in frontend['file_order']) or digest(Path(ref['path']).read_bytes())!=ref['sha256'] or digest(Path(product['path']).read_bytes())!=product['sha256']:
        raise Unsupported('hierarchical declaration inputs changed during check')
    budget_check()
    audit['status'] = 'checked' if valid else 'mismatch'
    return valid, None if valid else 'actual hierarchical target/source predicate or sampling mismatch'
