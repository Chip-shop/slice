#!/usr/bin/env python3
"""Narrow independent correspondence/environment checks over elaborated invar.

No claimed substitution/rebase is an oracle here. Port equality, extract and
concat bits are recovered from certificate.evidence.equalities. The frontend
and serializer remain trusted. No design transition relation is consulted.
Expression grammar: named bits/vectors, fixed selects, sized constants, fixed
concatenations, same-width $signed/$unsigned, same-width relational compares,
not/and/or, !/~, &&/||/&/|, ==/!= and unsigned reduction |. Temporal grammar:
unbounded always, fixed-point always[k:k], source |->/|=>, and head disable iff.
Everything else is explicitly unsupported rather than approximated.
"""
import itertools
import json
import re
import time
from pathlib import Path
import sby_engine as sva
import consflow_product as product


class Unsupported(ValueError):
    pass


def named(tree, key):
    return tree.get('namedSub', {}).get(key, {}).get('id')


def typename(tree):
    return tree.get('namedSub', {}).get('type', {})


def width(tree):
    ty = typename(tree)
    if ty.get('id') == 'bool':
        return 1
    if ty.get('id') in ('unsignedbv', 'signedbv'):
        return int(named(ty, 'width'))
    raise Unsupported('not a bit type: %s' % ty.get('id'))


def identifier(tree):
    return named(tree, 'identifier')


class Relations:
    def __init__(self, certificate):
        if certificate.get('format') != 'veval-transport-certificate/1':
            raise Unsupported('unknown certificate format')
        self.equalities = certificate['evidence']['equalities']
        self.parents, self.types = {}, {}
        def collect(t):
            if t['id'] == 'symbol':
                name = identifier(t)
                ty = typename(t)
                if name in self.types and self.types[name] != ty:
                    raise Unsupported('inconsistent symbol type: '+name)
                self.types[name] = ty
            for op in t.get('sub', []):
                collect(op)
        for t in self.equalities:
            collect(t)
        # Index is linear in the exported relation size; no signal/all-edge
        # nested search. Only wiring syntax participates in bit union.
        for t in self.equalities:
            if t['id'] != '=' or len(t.get('sub', [])) != 2:
                continue
            try:
                left, right = [self.bits(v) for v in t['sub']]
            except Unsupported:
                continue
            if len(left) != len(right):
                raise Unsupported('unequal port equality widths')
            for a, b in zip(left, right):
                self.union(a, b)

    def root(self, x):
        p = self.parents.get(x, x)
        if p != x:
            p = self.root(p); self.parents[x] = p
        return p

    def union(self, a, b):
        a, b = self.root(a), self.root(b)
        if a != b:
            self.parents[max(a, b)] = min(a, b)

    def index(self, t):
        if t.get('id') != 'constant':
            raise Unsupported('nonconstant wiring index')
        ty = typename(t).get('id'); value = named(t, 'value')
        if ty in ('integer', 'natural'):
            return int(value)
        if ty in ('signedbv', 'unsignedbv'):
            n = width(t); v = int(value, 16)
            return v-(1<<n) if ty=='signedbv' and v&(1<<(n-1)) else v
        raise Unsupported('unsupported wiring index type: '+str(ty))

    def bits(self, t):
        kind, ops = t['id'], t.get('sub', [])
        if kind == 'symbol':
            return tuple((identifier(t), i) for i in range(width(t)))
        if kind == 'constant':
            n = width(t); val = named(t, 'value')
            if val in ('true', 'false'):
                v = int(val == 'true')
            else:
                # CBMC json_irep BV values are hexadecimal, not decimal.
                v = int(val, 16)
            return tuple(('$constant', (v >> i) & 1) for i in range(n))
        if kind in ('extractbit', 'extractbits'):
            low = self.index(ops[1])
            if low < 0: raise Unsupported('negative wiring index')
            result = self.bits(ops[0])[low:low + width(t)]
            if len(result) != width(t):
                raise Unsupported('out-of-range select')
            return result
        if kind == 'concatenation':
            return tuple(bit for op in reversed(ops) for bit in self.bits(op))
        if kind == 'typecast' and width(t) == width(ops[0]):
            return self.bits(ops[0])
        raise Unsupported('not a wiring expression: '+kind)

    def env(self, scope):
        prefix = 'Verilog::$root.'+scope+'.'
        out = {}
        for name, ty in self.types.items():
            if name.startswith(prefix) and '.' not in name[len(prefix):]:
                n = 1 if ty['id'] == 'bool' else int(named(ty, 'width'))
                out[name[len(prefix):]] = (tuple(self.root((name, i)) for i in range(n)), ty['id'] == 'signedbv')
        return out


TOKEN = re.compile(r"\s*(\d+'[sS]?[bBhHdD][0-9a-fA-F_]+|[A-Za-z_$][\w$]*|&&|\|\||==|!=|<=|>=|[<>{},!~&|():\[\]]|\d+)")


class Expr:
    precedence = {'||': 1, 'or': 1, '&&': 2, 'and': 2, '|': 3, '&': 4, '==': 5, '!=': 5, '<': 5, '<=': 5, '>': 5, '>=': 5}
    def __init__(self, text, env):
        self.env, self.tokens, self.at = env, [], 0
        pos = 0
        while pos < len(text):
            m = TOKEN.match(text, pos)
            if not m:
                if text[pos:].strip():
                    raise Unsupported('expression token: '+text[pos:])
                break
            self.tokens.append(m.group(1)); pos = m.end()

    def take(self):
        if self.at >= len(self.tokens):
            raise Unsupported('incomplete expression')
        t = self.tokens[self.at]; self.at += 1; return t

    def expression(self, minimum=0):
        t = self.take()
        if t == '(':
            left = self.expression()
            if self.take() != ')':
                raise Unsupported('unbalanced expression')
        elif t == '{':
            members = [self.expression()]
            while self.at < len(self.tokens) and self.tokens[self.at] == ',':
                self.take(); members.append(self.expression())
            if self.take() != '}' or any(v[0] != 'bits' for v in members):
                raise Unsupported('concat requires fixed bit-vector members')
            left = ('bits', False, tuple(b for v in reversed(members) for b in v[2]))
        elif t in ('$signed', '$unsigned'):
            if self.take() != '(':
                raise Unsupported('signing cast requires parentheses')
            value = self.expression()
            if self.take() != ')' or value[0] != 'bits':
                raise Unsupported('signing cast requires fixed bit-vector operand')
            left = ('bits', t == '$signed', value[2])
        elif t in ('!', '~', 'not', '|'):
            left = (t if t == '~' else 'not' if t in ('!', 'not') else 'reduce-or', self.expression(6))
        elif t in self.env:
            bits, signed = self.env[t]
            if self.at < len(self.tokens) and self.tokens[self.at] == '[':
                self.take(); hi = int(self.take()); lo = hi
                if self.tokens[self.at] == ':':
                    self.take(); lo = int(self.take())
                if self.take() != ']' or hi < lo or hi >= len(bits):
                    raise Unsupported('invalid select')
                bits, signed = bits[lo:hi+1], False
            left = ('bits', signed, bits)
        elif "'" in t:
            m = re.fullmatch(r"(\d+)'([sS]?)([bBhHdD])([0-9a-fA-F_]+)", t)
            n, signed, base, v = m.groups(); n = int(n)
            v = int(v.replace('_', ''), {'b':2,'h':16,'d':10}[base.lower()])
            left = ('bits', bool(signed), tuple(('$constant', (v >> i) & 1) for i in range(n)))
        else:
            raise Unsupported('unresolved expression name/constant: '+t)
        while self.at < len(self.tokens):
            op = self.tokens[self.at]; precedence = self.precedence.get(op, -1)
            if precedence < minimum:
                break
            self.take(); right = self.expression(precedence+1)
            op = {'&&':'and', '||':'or', '==':'equal', '!=':'notequal'}.get(op, op)
            left = (op, left, right)
        return left

    def parse(self):
        result = self.expression()
        if self.at != len(self.tokens):
            raise Unsupported('trailing expression tokens')
        return simplify(result)


def simplify(x):
    if not isinstance(x, tuple):
        return x
    if x[0] == 'bits':
        # Boolean and unsigned one-bit reads are semantically identical.
        return x
    y = (x[0],) + tuple(simplify(v) for v in x[1:])
    if y[0] in ('and', 'or'):
        args = []
        for v in y[1:]:
            args.extend(v[1:] if v[0] == y[0] else [v])
        return (y[0],)+tuple(args)
    if y[0] == '~' and y[1][0] == 'bits' and len(y[1][2]) == 1:
        return ('not', y[1])
    return y


def sentence(text, env, source=False):
    text = sva.strip_outer_parens(text.strip())
    if source:
        if text.startswith('disable iff'):
            m = re.match(r'disable\s+iff\s*\(', text)
            end = sva.balanced_end(text, m.end()-1)
            body = sentence(text[end+1:], env, True)
            # A concurrent source check starts one abortable attempt per
            # sample. Its implicit sampling G is outside the disable body.
            return ('always', ('disable', Expr(text[m.end():end], env).parse(), body[1]))
        # Source has implicit every-cycle sampling. Delays are represented
        # explicitly; no alternate guard location is folded away.
        for op, k in (('|=>',1), ('|->',0)):
            if op in text:
                a,b = text.split(op,1)
                rhs = Expr(sva.strip_outer_parens(b.strip()),env).parse()
                if k: rhs = ('delay',k,rhs)
                return ('always', simplify(('or',('not',Expr(a.strip(),env).parse()),rhs)))
        return ('always', Expr(text,env).parse())
    if text.startswith('disable iff'):
        m = re.match(r'disable\s+iff\s*\(', text)
        end = sva.balanced_end(text,m.end()-1)
        return ('disable',Expr(text[m.end():end],env).parse(),sentence(text[end+1:],env))
    m = re.match(r'always\s*\[\s*(\d+)\s*:\s*(\d+)\s*\]\s*(.*)',text,re.S)
    if m:
        a,b,rest=m.groups()
        if a != b: raise Unsupported('non-point window')
        return ('delay',int(a),sentence(rest,env))
    if text.startswith('always '):
        return ('always',sentence(text[7:],env))
    spans=sva.top_level_keyword_spans(text)
    if any(t == 'implies' for _,_,t in spans):
        a,b=sva.split_on(text,spans,'implies')
        return simplify(('or',('not',sentence(a,env)),sentence(b,env)))
    for op in ('or','and'):
        if any(t == op for _,_,t in spans):
            return simplify((op,)+tuple(sentence(p,env) for p in sva.split_on(text,spans,op)))
    return Expr(text,env).parse()


def sampled_target(text, env):
    # The property statement supplies implicit per-sample checking. Only
    # adjacent root G(G(P)) is idempotent; never cross an abort or delay.
    body = sentence(text, env)
    return body if body[0] == 'always' else ('always', body)


def source_entries(path):
    raw=Path(path).read_text()
    raw=re.sub(r'/\*.*?\*/|//[^\n]*','',raw,flags=re.S)
    out={}
    for m in re.finditer(r'(\w+)\s*:\s*(assert|assume)\s+property\s*\(',raw):
        end=sva.balanced_end(raw,m.end()-1)
        body=raw[m.end():end].strip()
        clock=re.match(r'@\(\s*(posedge|negedge)\s+(\w+)\s*\)\s*(.*)',body,re.S)
        if clock:
            edge,name,text=clock.groups()
            out[m.group(1)]={'keyword':m.group(2),'clock':name,'clock_edge':edge,'text':' '.join(text.split())}
    return out


def check(certificate, source, entry, instance, target, sigma=None, weakening=False):
    started=time.monotonic()
    row={'status':'unsupported','source_entry':entry,'instance':instance,
         'source_sentence':None,'target_sentence':target['body'],
         'target_clock':target['clock'],'target_edge':target['clock_edge'],
         'basis':'elaborated-invariant-bit-equalities; independent sentence AST',
         'conditions': 'same declared sampling; preserved temporal/guard skeleton',
         'sampling_basis': 'structural whole-port ties from real sigma; connectionMap extraction trusted'}
    try:
        if not certificate.get('evidence',{}).get('complete'):
            raise Unsupported('certificate closure incomplete or capped')
        r=Relations(certificate); src=source_entries(source)[entry.split('.')[-1]]
        row['source_sentence']=src['text']
        srcenv=r.env(entry.rsplit('.',1)[0]); dstenv=r.env(instance)
        for name, actual in target.get('_ports', {}).items():
            if name in dstenv:
                bits,signed=dstenv[name]
                if len(bits)!=actual['width'] or signed!=actual['signed']:
                    raise Unsupported('actual product port type differs from elaborated type: '+name)
        a=sentence(src['text'],srcenv,True); b=sampled_target(target['body'],dstenv)
        if '_initial_reset' in target:
            initial=target['_initial_reset']; authored=[(label,e) for label,e in source_entries(source).items() if label.startswith('reset_contract') and e['keyword']=='assume']
            if authored:
                if len(authored)!=1 or not initial or initial.get('source_entry')!=entry.rsplit('.',1)[0]+'.'+authored[0][0]:
                    raise Unsupported('original initial reset contract is not preserved')
                source_reset=Expr(authored[0][1]['text'],srcenv).parse()
                target_reset=Expr(initial['predicate'],dstenv).parse()
                row['initial_reset']={'source':authored[0][1]['text'],'target':initial['predicate'],'source_entry':initial['source_entry'],'initial_state':'reset-asserted-at-0'}
                if source_reset!=target_reset:
                    row['reset_equivalence_query']=expression_equivalence(('always',source_reset),('always',target_reset))
                    if row['reset_equivalence_query']['status']!='checked':
                        row['status']=row['reset_equivalence_query']['status']
                        row['reason']='initial reset predicate correspondence failed'
                        row['wall_s']=time.monotonic()-started
                        return row
            elif initial:
                raise Unsupported('product introduces an initial reset contract absent at source')
        row['source_ast']=a;row['target_ast']=b
        clock=(sigma is not None and sampling_equal(sigma,entry.rsplit('.',1)[0],src['clock'],instance,target['clock']) and src['clock_edge']==target['clock_edge'])
        if weakening and src['keyword']=='assume' and target['keyword']=='assume' and clock:
            result=implication(a,b);row['implication']=result
            row['status']='checked-weakening' if result['status']=='checked' else result['status']
            row['direction']='source-assumption-implies-consumed-constraint'
        elif not clock:
            row['status']='sampling-mismatch'
        elif a==b:
            row['status']='checked'
        else:
            query=expression_equivalence(a,b);row['equivalence_query']=query
            row['status']=query['status']
        row['reason']=None if row['status'] in ('checked','checked-weakening') else 'AP counterexample or unsupported/mismatched sampling'
    except (Unsupported,KeyError,ValueError,sva.Unsupported) as e:
        row['reason']=str(e)
    row['wall_s']=time.monotonic()-started
    return row


def sampling_equal(sigma, source_scope, source_clock, instance, target_clock):
    parents={}
    def root(a):
        while a in parents: a=parents[a]
        return a
    for edge in sigma.get('edges',[]):
        for binding in edge.get('bindings',[]):
            if binding.get('kind') != 'whole': continue
            a,b=binding['port'],binding['parent_expr']
            if not re.fullmatch(r'[\w.]+',b): continue
            a,b=root(a),root(b)
            if a!=b: parents[max(a,b)]=min(a,b)
    return root(source_scope+'.'+source_clock)==root(instance+'.'+target_clock)


def annotate(log_dir, products, certificate, sigma, source):
    """Checked-run opt-in; historical graph records keep their old grade."""
    graph_path=Path(log_dir)/'graph.json'; graph=json.loads(graph_path.read_text())
    targets={}
    for path in Path(products).rglob('*_spec.sv'):
        head, entries=product.parse_product(path)
        manifest=product.manifest(path)
        reset=sva.detect_reset(sva.parse_product(path))
        initial=None
        if manifest['reset']['kind']=='reset-contract':
            if not reset:raise Unsupported('actual reset contract has no backend encoding')
            initial={'source_entry':manifest['reset']['source_entry'],'predicate':reset['assume'].split('||',1)[1].strip()}
        for target in entries:
            if target.get('source_entry'):
                target['_ports']=port_types(path)
                target['_initial_reset']=initial
                targets[(target['source_entry'],head['instance'])]=target
    rows=[]
    for route in graph['records']:
        target=targets.get((route['entry'],route['instance']))
        if route['result'] not in ('full','partial') or target is None: continue
        if route['result']=='partial' and target['keyword']!='assume': continue
        row=check(certificate,source,route['entry'],route['instance'],target,sigma,weakening=route['result']=='partial')
        route['correspondence']=row; rows.append(row)
    graph['correspondence_workflow']='local-contracts/1'
    graph_path.write_text(json.dumps(graph,indent=2)+'\n')
    return rows


def legacy_root_target(source, scope, instance, target, design=(), sigma=None, job=None, audit_out=None):
    """Legacy root checks still bind the actual original sentence and port map.

    A cached raw sigma export suffices for plain whole-wire roots. Unsupported
    layouts require the opt-in typed certificate workflow instead.
    """
    return _legacy_root(source,scope,instance,target['source_entry'],target['body'],target['clock'],target['clock_edge'],tuple(design),sigma,job,audit_out)


from functools import lru_cache
def _legacy_root(source, scope, instance, entry, body, clock, edge, design, sigma=None, job=None, audit_out=None):
    import subprocess
    executable=Path(__file__).resolve().parents[1]/'build/veval'
    # The frontend reads the source as supplied, including elaborated ports.
    def modules(path):
        text=re.sub(r'/\*.*?\*/|//[^\n]*','',Path(path).read_text(),flags=re.S)
        return set(re.findall(r'\bmodule\s+(\w+)',text))
    if sigma is None:
        present=modules(source)
        inputs=[source]+[p for p in design if not modules(p).issubset(present)]
        import source_sigma
        sigma, audit = source_sigma.read({'file_order':inputs,'top':scope})
        if sigma is None:return False,audit['reason']
    try:
        src=source_entries(source)[entry.split('.')[-1]]
        if re.search(r'[A-Za-z_]\w*\.[A-Za-z_]', src['text']+' '+body):
            import root_hierarchy
            report = audit_out if audit_out is not None else {}
            if job is None:
                raise Unsupported('hierarchical correspondence requires an identity-verified actual Job')
            try:
                root_hierarchy.shape(src['text'])
                root_hierarchy.shape(body)
                return root_hierarchy.check(source,scope,instance,entry,body,clock,edge,
                                            job,sigma,sampling_equal,report)
            except (ValueError,KeyError,OSError,TypeError) as exc:
                report.update(status='unsupported',reason=str(exc))
                raise Unsupported('hierarchical correspondence unavailable: '+str(exc))
        pairs={}
        for e in sigma['edges']:
            if e['instance'] != instance: continue
            for b in e['bindings']:
                if b['kind']=='whole' and b['parent_expr'].startswith(scope+'.') and b['parent_expr'].count('.')==1:
                    pairs[b['parent_expr'].split('.')[-1]]=b['port'].split('.')[-1]
        # This legacy lane accepts only whole single-bit source atoms. Typed
        # layouts and arithmetic are deferred to the checked workflow.
        srcenv={n:((('port:'+p,0),),False) for n,p in pairs.items()}
        dstenv={p:((('port:'+p,0),),False) for p in pairs.values()}
        ok=(sentence(src['text'],srcenv,True)==sampled_target(body,dstenv) and src['clock_edge']==edge and sampling_equal(sigma,scope,src['clock'],instance,clock))
        return ok, None if ok else 'actual target does not check the original source sentence'
    except (ValueError,KeyError,sva.Unsupported) as e:
        return False,'original source correspondence unavailable: '+str(e)


def port_types(path):
    text=Path(path).read_text();head=text.split(');',1)[0]
    out={}
    for m in re.finditer(r'\b(input|output|inout)\s+(?:logic|wire|reg)?\s*(signed\s+)?(?:\[(\d+):(\d+)\])?\s*(\w+)',head):
        direction,signed,high,low,name=m.groups()
        if low not in (None,'0'): raise Unsupported('nonzero declaration lower bound')
        out[name]={'width':int(high)+1 if high else 1,'signed':bool(signed),'direction':direction}
    return out


def peripheral(certificate, sigma, instance):
    """Cut the whole child body, including its combinational invariants."""
    parent=instance.rsplit('.',1)[0];prefix='Verilog::$root.'
    edge=next(e for e in sigma['edges'] if e['instance']==instance)
    # Sigma also exports aliases WITHIN a specialized child. Only actual
    # cross-boundary ties to its immediate parent establish cut ports; an
    # internal alias of e/c/rst_n is not a child output or a port binding.
    boundary=[b for b in edge['bindings'] if b.get('kind')=='whole'
              and b['port'].startswith(instance+'.')
              and b['parent_expr'].startswith(parent+'.')
              and '.' not in b['parent_expr'][len(parent)+1:]]
    ports={prefix+b['port'] for b in boundary}
    outputs={prefix+b['port'] for b in boundary if b['direction']=='out'}
    ancestors=[];scope=parent
    while scope:
        ancestors.append(prefix+scope+'.');scope=scope.rsplit('.',1)[0] if '.' in scope else ''
    def allowed(t):
        if t['id']=='symbol':
            name=identifier(t)
            if name in ports:return True
            return any(name.startswith(scope) and '.' not in name[len(scope):] for scope in ancestors)
        return all(allowed(op) for op in t.get('sub',[]))
    if not certificate['evidence'].get('complete'):raise Unsupported('certificate closure incomplete/capped')
    boundary_pairs={frozenset((prefix+b['port'],prefix+b['parent_expr'])) for b in boundary}
    def peripheral_equation(t):
        if not allowed(t):return False
        ops=t.get('sub',[])
        if t['id']!='=' or len(ops)!=2:return False
        left,right=ops
        # No child-owned driver is admitted merely because its output port
        # happens to be visible. Only the actual sigma port equality crosses
        # this cut; a child q=constant or q=body relation is excluded.
        if left['id']=='symbol' and identifier(left).startswith(prefix+instance+'.'):
            return right['id']=='symbol' and frozenset((identifier(left),identifier(right))) in boundary_pairs
        return True
    equalities=[t for t in certificate['evidence']['equalities'] if peripheral_equation(t)]
    r=Relations({'format':certificate['format'],'evidence':{'equalities':equalities}})
    definitions={}
    for t in equalities:
        if t['id']!='=': raise Unsupported('non-equation peripheral relation')
        left,right=t['sub']
        if left['id']!='symbol': raise Unsupported('non-symbol peripheral driver')
        try:r.bits(right);continue
        except Unsupported:pass
        if width(left)!=1:raise Unsupported('environment is not one bit')
        key=r.root((identifier(left),0))
        if any(key==r.root((name,0)) for name in outputs):
            raise Unsupported('peripheral query constrains a cut child output')
        if key in definitions:raise Unsupported('multiple peripheral drivers')
        definitions[key]=right
    return r,definitions,outputs,equalities


def boolean_tree(t, r):
    if width(t)!=1:raise Unsupported('non-one-bit environment expression')
    kind=t['id'];ops=t.get('sub',[])
    if kind=='symbol':
        key=r.root((identifier(t),0))
        return ('const',bool(key[1])) if key[0]=='$constant' else ('var',key)
    if kind=='constant':return ('const',named(t,'value') in ('true','1'))
    if kind not in ('not','and','or'):raise Unsupported('unsupported peripheral operator: '+kind)
    return (kind,)+tuple(boolean_tree(v,r) for v in ops)


def evaluate_bool(tree, values):
    if tree[0]=='var':return values[tree[1]]
    if tree[0]=='const':return tree[1]
    if tree[0]=='not':return not evaluate_bool(tree[1],values)
    if tree[0]=='and':return all(evaluate_bool(t,values) for t in tree[1:])
    if tree[0]=='or':return any(evaluate_bool(t,values) for t in tree[1:])
    raise Unsupported('unknown Boolean tree')


def variables(tree):
    if tree[0]=='var':return {tree[1]}
    if tree[0]=='const':return set()
    return set().union(*(variables(t) for t in tree[1:]))


def reduce_bool(tree):
    kind=tree[0]
    if kind in ('var','const'):return tree
    args=[reduce_bool(t) for t in tree[1:]]
    if kind=='not':
        if args[0][0]=='const':return ('const',not args[0][1])
        return ('not',args[0])
    annihilator=(kind=='or');identity=not annihilator
    if any(t==('const',annihilator) for t in args):return ('const',annihilator)
    args=[t for t in args if t!=('const',identity)]
    if not args:return ('const',identity)
    if len(args)==1:return args[0]
    return (kind,)+tuple(args)


def source_constants(source, r):
    """Only authored permanent assume !bit/bit, never reset-at-zero."""
    constants={};dependencies=[]
    for label,s in source_entries(source).items():
        if s['keyword']!='assume' or label.startswith('reset_contract'):continue
        text=sva.strip_outer_parens(s['text']);m=re.fullmatch(r'(!|~)?\s*(\w+)',text)
        if not m:raise Unsupported('source assume outside constant one-bit fragment: '+label)
        # Source module is fixed by the source entry scopes present in r.
        candidates=[n for n in r.types if n.split('.')[-1]==m.group(2) and n.count('.')==min(v.count('.') for v in r.types)]
        if len(candidates)!=1:raise Unsupported('source constant has unresolved scope')
        name=candidates[0]
        if r.types[name]['id']!='bool':raise Unsupported('source constant is not Boolean')
        key=r.root((name,0));value=not bool(m.group(1))
        if key[0]=='$constant' and bool(key[1])!=value:
            raise Unsupported('source assumption contradicts an actual tie constant')
        if key in constants and constants[key]!=value:raise Unsupported('inconsistent source assumptions')
        constants[key]=value;dependencies.append({'source_entry':name.rsplit('.',1)[0].replace('Verilog::$root.','')+'.'+label,'clock':s['clock'],'clock_edge':s['clock_edge'],'text':s['text']})
    return constants,dependencies


def generate_environment(certificate,sigma,source,instance,interface,ports):
    started=time.monotonic()
    r,definitions,outputs,equalities=peripheral(certificate,sigma,instance)
    constants,dependencies=source_constants(source,r)
    if interface not in ports or ports[interface]['direction']!='input' or ports[interface]['width']!=1:
        raise Unsupported('selected interface is not a one-bit child input')
    child_prefix='Verilog::$root.'+instance+'.'
    if child_prefix+interface not in r.types:
        raise Unsupported('selected interface has no peripheral connection evidence')
    names={r.root((child_prefix+n,0)):n for n,ty in ports.items() if ty['width']==1 and n!=interface and child_prefix+n in r.types}
    raw={key:boolean_tree(t,r) for key,t in definitions.items()}
    origin=r.root((child_prefix+interface,0));seen=set()
    def expand(key):
        if key in constants:return ('const',constants[key])
        if key[0]=='$constant':return ('const',bool(key[1]))
        if key in names:return ('var',key)
        if key in seen:raise Unsupported('combinational cycle')
        if key not in raw:raise Unsupported('residual invisible variable: '+str(key))
        seen.add(key)
        def walk(t):
            return expand(t[1]) if t[0]=='var' else t if t[0]=='const' else (t[0],)+tuple(walk(v) for v in t[1:])
        result=walk(raw[key]);seen.remove(key);return reduce_bool(result)
    candidate=expand(origin)
    def render(t):
        if t[0]=='var':return names[t[1]]
        if t[0]=='const':return "1'b1" if t[1] else "1'b0"
        if t[0]=='not':return '!('+render(t[1])+')'
        return '('+(' && ' if t[0]=='and' else ' || ').join(render(v) for v in t[1:])+')'
    # Sampling prerequisites stay explicit; initial reset is not substituted.
    for dep in dependencies:
        if dep['clock_edge']!='posedge' or not sampling_equal(sigma,dep['source_entry'].rsplit('.',1)[0],dep['clock'],instance,'clk'):
            raise Unsupported('source assumption sampling cannot be carried')
    record={'schema':'consflow-environment-relation/1','instance':instance,'interface':interface,'candidate':interface+' == '+render(candidate),'candidate_tree':candidate,'source_dependencies':dependencies,'scope':'one-bit combinational; child outputs arbitrary; source permanent assumptions only','leaf_body_used':False,'original_equalities':equalities,'wall_s':time.monotonic()-started}
    record['check']=validate_environment(certificate,sigma,source,instance,origin,candidate)
    return record


def validate_environment(certificate,sigma,source,instance,origin,candidate):
    """Independent query evaluates ORIGINAL equations, never expanded candidate definitions.

    Enumerate only the finite peripheral cone (including free cut outputs).
    Every satisfying valuation must satisfy the candidate. No leaf property,
    leaf body, leaf proof or next-state relation participates.
    """
    started=time.monotonic()
    r,definitions,outputs,equalities=peripheral(certificate,sigma,instance)
    constants,deps=source_constants(source,r)
    equations=[];needed={origin}|variables(candidate)|set(constants)
    for t in equalities:
        # Keep the full real interface, including data buses. Typed pure
        # wiring is already normalized bit by bit; it needs no Boolean
        # enumeration and is not an unsupported Boolean constraint.
        try:
            a_bits,b_bits=[tuple(r.root(k) for k in r.bits(v)) for v in t['sub']]
            if a_bits==b_bits:continue
        except Unsupported:pass
        if width(t['sub'][0])!=1:raise Unsupported('non-Boolean peripheral equality')
        a,b=[boolean_tree(v,r) for v in t['sub']]
        # Pure wiring has already been normalized; don't enumerate clocks/reset
        # aliases unless they actually appear in a surviving relation.
        if a==b:continue
        equations.append((a,b));needed |= variables(a)|variables(b)
    if len(needed)>16:raise Unsupported('finite environment cone exceeds 16 bits')
    keys=sorted(k for k in needed if k[0]!='$constant');legal=0;counterexample=None
    for bits in itertools.product((False,True),repeat=len(keys)):
        values=dict(zip(keys,bits))
        if any((bool(k[1]) if k[0]=='$constant' else values[k])!=v for k,v in constants.items()):continue
        if not all(evaluate_bool(a,values)==evaluate_bool(b,values) for a,b in equations):continue
        legal+=1
        actual=bool(origin[1]) if origin[0]=='$constant' else values[origin]
        if actual!=evaluate_bool(candidate,values):
            counterexample={str(k):int(v) for k,v in values.items()};break
    return {'status':'checked' if legal and counterexample is None else 'refuted' if counterexample else 'empty-environment','legal_valuations':legal,'dimensions':len(keys),'counterexample':counterexample,'wall_s':time.monotonic()-started,'basis':'exhaustive original peripheral equations, child outputs unconstrained'}


def implication(source_ast,target_ast):
    """Finite always-Boolean implication, with an explicit required-bit cap.

    Supports only exact-width bit predicates and one-step Boolean formulas;
    a temporal assumption cannot be weakened by this checker.
    """
    if source_ast[0]!='always' or target_ast[0]!='always':raise Unsupported('weakening requires always Boolean sentences')
    def needed(t):
        if t[0]=='bits':return {b for b in t[2] if b[0]!='$constant'}
        if t[0] not in ('not','and','or','equal','notequal','&','|','~','reduce-or'):raise Unsupported('weakening operator: '+t[0])
        return set().union(*(needed(a) for a in t[1:]))
    def val(t,values):
        if t[0]=='bits':
            n=len(t[2]);v=sum((b[1] if b[0]=='$constant' else int(values[b]))<<i for i,b in enumerate(t[2]))
            return v-(1<<n) if t[1] and v&(1<<(n-1)) else v
        args=[val(a,values) for a in t[1:]];op=t[0]
        if op=='not':return not args[0]
        if op=='reduce-or':return args[0]!=0
        if op=='and':return all(args)
        if op=='or':return any(args)
        if op in ('equal','notequal'):
            # Different-width SV signed/unsigned extension is outside this
            # bounded lane. Do not accidentally certify Python semantics.
            a,b=t[1:]
            if a[0]!='bits' or b[0]!='bits' or len(a[2])!=len(b[2]) or a[1]!=b[1]:raise Unsupported('weakening comparison sizing')
            return (args[0]==args[1]) if op=='equal' else (args[0]!=args[1])
        raise Unsupported('weakening bitwise sizing is not implemented')
    keys=sorted(needed(source_ast[1])|needed(target_ast[1]))
    if len(keys)>16:raise Unsupported('weakening cone exceeds 16 required bits')
    legal=0
    for bits in itertools.product((False,True),repeat=len(keys)):
        values=dict(zip(keys,bits))
        if val(source_ast[1],values):
            legal+=1
            if not val(target_ast[1],values):return {'status':'refuted','dimensions':len(keys),'counterexample':{str(k):int(v) for k,v in values.items()}}
    return {'status':'checked' if legal else 'empty-environment','dimensions':len(keys),'legal_valuations':legal,'counterexample':None}


def expression_equivalence(source_ast,target_ast):
    """Finite per-sample AP equivalence under wiring, with fixed delays.

    Global always is reduced to an arbitrary starting sample; a delay reads
    a distinct copy of the required bits. Disable windows and unsupported
    operator/sizing combinations stay unverified. No hardware property is
    assumed to establish this relation.
    """
    def needed(t,cycle=0):
        op=t[0]
        if op=='always':return needed(t[1],cycle)
        if op=='delay':return needed(t[2],cycle+t[1])
        if op=='bits':return {(b,cycle) for b in t[2] if b[0]!='$constant'}
        if op not in ('not','and','or','equal','notequal','reduce-or','<','<=','>','>='):raise Unsupported('AP equivalence operator: '+op)
        return set().union(*(needed(a,cycle) for a in t[1:]))
    def val(t,values,cycle=0):
        op=t[0]
        if op=='always':return val(t[1],values,cycle)
        if op=='delay':return val(t[2],values,cycle+t[1])
        if op=='bits':
            n=len(t[2]);v=sum((b[1] if b[0]=='$constant' else int(values[(b,cycle)]))<<i for i,b in enumerate(t[2]))
            return v-(1<<n) if t[1] and v&(1<<(n-1)) else v
        args=[val(a,values,cycle) for a in t[1:]]
        if op=='not':return not args[0]
        if op=='reduce-or':return args[0]!=0
        if op=='and':return all(args)
        if op=='or':return any(args)
        if op in ('equal','notequal'):
            a,b=t[1:]
            if a[0]!='bits' or b[0]!='bits' or len(a[2])!=len(b[2]) or a[1]!=b[1]:raise Unsupported('AP equivalence comparison sizing')
            return (args[0]==args[1]) if op=='equal' else (args[0]!=args[1])
        if op in ('<','<=','>','>='):
            a,b=t[1:]
            if a[0]!='bits' or b[0]!='bits' or len(a[2])!=len(b[2]):
                raise Unsupported('AP relational comparison width')
            x,y=args
            if not (a[1] and b[1]):
                modulus=1<<len(a[2]);x%=modulus;y%=modulus
            return {'<':x<y,'<=':x<=y,'>':x>y,'>=':x>=y}[op]
        raise Unsupported('AP equivalence evaluation operator: '+op)
    keys=sorted(needed(source_ast)|needed(target_ast))
    if len(keys)>16:raise Unsupported('AP equivalence exceeds 16 required sample bits')
    for bits in itertools.product((False,True),repeat=len(keys)):
        values=dict(zip(keys,bits))
        if bool(val(source_ast,values))!=bool(val(target_ast,values)):
            return {'status':'refuted','dimensions':len(keys),'counterexample':{str(k):int(v) for k,v in values.items()}}
    return {'status':'checked','dimensions':len(keys),'counterexample':None}
