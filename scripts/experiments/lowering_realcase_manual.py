#!/usr/bin/env python3
"""Manual map + reusable definition-DAG expansion; never automatic recovery.

The independent checker is shared, but all names, equations and constants
used to prepare this candidate are supplied in the saved manual assets.
"""
import json
import re
import sys
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import consflow_local_contracts as dev
import consflow_product as product
import local_contracts as relations
import sby_engine


def prepare(source,certificate,sigma,entry,instance,original,assets_path,work):
    started=time.monotonic();work=Path(work);work.mkdir(parents=True,exist_ok=True)
    assets=json.loads(Path(assets_path).read_text());mapping=assets['source_to_leaf']
    definitions=assets['parent_definitions'];constants=assets['source_scenario_constants']
    visiting=set()
    def expand(tree):
        op=tree[0]
        if op=='var':
            name=tree[1]
            if name in constants:return ('const',constants[name])
            if name in mapping:return ('named',mapping[name])
            if name in visiting:raise ValueError('manual definition cycle')
            if name not in definitions:raise ValueError('unresolved manual name: '+name)
            visiting.add(name);out=expand(definitions[name]);visiting.remove(name);return out
        if op not in ('not','and','or'):raise ValueError('unsupported manual operator')
        args=[expand(t) for t in tree[1:]]
        if op=='not':return ('const',not args[0][1]) if args[0][0]=='const' else ('not',args[0])
        annihilator=op=='or';identity=not annihilator
        if any(a==('const',annihilator) for a in args):return ('const',annihilator)
        args=[a for a in args if a!=('const',identity)]
        return ('const',identity) if not args else args[0] if len(args)==1 else (op,*args)
    interface,parent_name=next(iter(assets['child_interface'].items()))
    named_tree=expand(('var',parent_name))
    def render(t):
        if t[0]=='named':return t[1]
        if t[0]=='const':return "1'b1" if t[1] else "1'b0"
        if t[0]=='not':return '!('+render(t[1])+')'
        return '('+(' && ' if t[0]=='and' else ' || ').join(render(a) for a in t[1:])+')'
    # Candidate construction above reads only authored assets. The independent
    # validation below reads original raw relations, including the real cut.
    r,_,_,_=relations.peripheral(certificate,sigma,instance)
    prefix='Verilog::$root.'+instance+'.'
    def raw_tree(t):
        if t[0]=='named':return ('var',r.root((prefix+t[1],0)))
        return t if t[0]=='const' else (t[0],)+tuple(raw_tree(a) for a in t[1:])
    candidate=raw_tree(named_tree);origin=r.root((prefix+interface,0))
    check=relations.validate_environment(certificate,sigma,source,instance,origin,candidate)
    if check['status']!='checked':raise ValueError('manual relation was not independently checked')
    text=relations.source_entries(source)[entry.split('.')[-1]]['text']
    mapped=re.sub(r'\b[A-Za-z_]\w*\b',lambda m:mapping.get(m.group(),m.group()),text)
    prelude=sby_engine.parse_product(Path(original))['prelude']
    prelude=re.sub(r'\bmodule\s+\w+\s*\(', 'module manual_source(',prelude,count=1)
    manual_source=work/'source.sv'
    manual_source.write_text(prelude+'\n  manual_target: assert property (@(posedge clk) '+mapped+');\nendmodule\n')
    # Reuse the normal frontend solely to print the supplied manual sentence.
    # It is not used to derive its mapping or environment candidate.
    record={'origin':'manual-map-and-definition-script','candidate':interface+' == '+render(named_tree),
            'candidate_tree':candidate,'check':check,'manual_assets':str(assets_path),
            'manual_source':str(manual_source),'mapped_source_sentence':mapped,
            'construction_wall_s':time.monotonic()-started}
    dev.save(work/'manual-environment.json',record)
    return record,manual_source


def normalize_target(manual_source,design,work):
    work=Path(work);out=work/'out';log=work/'log'
    dev.run([dev.VEVAL,'transport',manual_source,*design,'--top','manual_source','--out',out,'--log',log,'--no-symeval'],work,'normalize-manual')
    targets=[e for p in out.rglob('*_spec.sv') for e in product.parse_product(p)[1] if e['label']=='manual_target']
    if len(targets)!=1:raise ValueError('manual normalization did not select one full target')
    return targets[0]['body']


def replace_target(original,destination,label,body):
    text=Path(original).read_text();m=re.search(r'^  '+re.escape(label)+r':\s*assert\s+property\s*\(',text,re.M)
    if not m:raise ValueError('missing original target')
    end=sby_engine.balanced_end(text,m.end()-1)
    text=text[:m.end()]+'@(posedge clk)\n      '+body+text[end:]
    Path(destination).parent.mkdir(parents=True,exist_ok=True);Path(destination).write_text(text)
