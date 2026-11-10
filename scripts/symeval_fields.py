"""Validate bounded consflow-symeval/3 field certificates before semantic use.

This binds frontend AP evidence to its actual generated product. It does not
turn AP equivalence into a source assertion proof or authorize reverse lift.
"""
import copy
import hashlib
import json
import re
from pathlib import Path

import sby_engine


def digest(value):
    return hashlib.sha256(value.encode() if isinstance(value, str) else value).hexdigest()


def require(ok, reason):
    if not ok:
        raise ValueError('consflow-symeval/3: '+reason)


def checked_text(text, sha, what):
    require(isinstance(text, str) and digest(text)==sha, what+' hash mismatch')
    return text


def expanded_text(stream):
    inline = 'expanded_text' in stream
    reference = 'expanded_text_ref' in stream
    require(inline != reference, 'expanded input needs exactly one text or file reference')
    if reference:
        path = Path(stream['expanded_text_ref'])
        require(path.is_absolute(), 'relative expanded frontend input')
        value = path.read_bytes().decode('utf-8')
    else:
        value = stream['expanded_text']
    return checked_text(value, stream['sha256'], 'expanded frontend input')


def tree_at(tree, path):
    require(path.startswith('root'), 'bad AP path')
    for part in path.split('/')[1:]:
        tree=tree['sub'][int(part)]
    return tree


def temporal(tree):
    return tree.get('id','').startswith(('sva_', 'LTL_')) or any(temporal(x) for x in tree.get('sub',[]))


def occurrences(tree, path='root'):
    if not temporal(tree) and tree.get('namedSub',{}).get('type',{}).get('id')=='bool':
        return [path]
    result=[]
    for i,child in enumerate(tree.get('sub',[])):
        if child.get('namedSub',{}).get('type',{}).get('id')!='integer':
            result+=occurrences(child,path+'/'+str(i))
    return result


def collapsed(tree):
    tree=copy.deepcopy(tree);count=0
    children=[]
    for child in tree.get('sub',[]):
        value,n=collapsed(child);children.append(value);count+=n
    if 'sub' in tree:tree['sub']=children
    while tree.get('id')=='sva_always' and len(tree.get('sub',[]))==1 and tree['sub'][0].get('id')=='sva_always':
        tree=tree['sub'][0];count+=1
    return tree,count


def query(record, verdict):
    require(record.get('encoder')=='smt2_convt', 'unsupported encoder')
    require(record.get('status')==verdict and record.get('exit')==0, 'query is not '+verdict)
    text=checked_text(Path(record['smt2']).read_text(),record['sha256'],'SMT query')
    require('(check-sat)' in text, 'query has no check-sat')
    answer=Path(record['answer']).read_text()
    require(answer.split() and answer.split()[0]==verdict,'actual solver answer disagrees')
    checked_text(answer,record['answer_sha256'],'solver answer')


def validate(record, records_file, manifest):
    """Check an exact property-level record and every AP occurrence."""
    require(record.get('schema')=='consflow-symeval/3','wrong version')
    require(record.get('status')=='full' and record.get('obligation',{}).get('status')=='proved','incomplete field relation')
    field=record['field']
    require(field.get('relation_complete') is True and field.get('candidate_layout_is_assumed') is False,'incomplete or assumed candidate relation')
    require(field.get('conditions')==[],'conditional field projection is unsupported by this reader')
    require(field.get('original_source_entry')==record['source_property'],'wrong source identity')
    require(field.get('reverse_function')=='not authorized','unsupported reverse authorization')
    require(field.get('source_role') in ('assert','assume') and field.get('target_role') in ('assert','assume'),'missing roles')
    original=json.loads(checked_text(field['original_source_typed_ir'],field['original_source_typed_sha256'],'original author IR'))
    json.loads(checked_text(field['candidate_original_typed_ir'],field['candidate_original_typed_sha256'],'rewritten original author IR'))
    require(field.get('emission_rule')=='implicit sampling G is supplied by concurrent assertion; explicit source G is retained at abort head','unknown emission provenance')
    source=json.loads(checked_text(field['source_typed_ir'],field['source_typed_sha256'],'source IR'))
    target=json.loads(checked_text(field['target_typed_ir'],field['target_typed_sha256'],'target IR'))
    raw_source=json.loads(checked_text(field['raw_source_typed_ir'],field['raw_source_typed_sha256'],'raw source normalized IR'))
    canonical,n=collapsed(raw_source)
    require(canonical==source and n==field['source_adjacent_G_collapses'],'source canonicalization changes more than adjacent unbounded G')
    body=checked_text(field['printed_body'],field['printed_body_sha256'],'printed body')
    require(record['target_text']==body,'target sentence changed')
    sample=field['sampling']
    inputs=field.get('frontend_inputs')
    require(isinstance(inputs,list) and bool(inputs),'missing frontend input identity')
    identity_text=checked_text(Path(field['frontend_identity_ref']).read_text(),field['frontend_identity_sha256'],'frontend identity')
    identity=json.loads(identity_text)
    require(identity.get('inputs')==inputs and identity.get('configuration')==field.get('frontend_configuration'),'frontend configuration differs from frozen input identity')
    config=identity['configuration']
    effective_file=Path(manifest['effective_config_file'])
    require(effective_file.resolve()==Path(records_file).with_name('effective_config.json').resolve(),'effective config names another run')
    effective=json.loads(checked_text(effective_file.read_text(),manifest['effective_config_sha256'],'actual effective config'))
    require(effective.get('schema')=='consflow-config/1','unknown actual invocation configuration')
    actual_frontend=effective.get('frontend') or {}
    keys=('top','system_verilog','file_order','include_paths','defines')
    require(set(actual_frontend).issubset(set(keys)|{'input_identities','input_identity_scope'}),'unknown actual frontend configuration field')
    require({key:actual_frontend.get(key) for key in keys}=={key:config[key] for key in keys},'field compiler configuration disagrees with actual invocation')
    require(config.get('top')==record['source_property'].split('.')[0] and config.get('system_verilog') is True,'frontend top/language differs')
    require(isinstance(config.get('include_paths'),list) and all(isinstance(x,str) for x in config['include_paths']) and isinstance(config.get('defines'),list) and all(isinstance(x,str) for x in config['defines']),'frontend configuration incomplete')
    require(config.get('preprocessor')=='verilog_preprocessort, same ordered inputs/include paths/defines; opened-file line directives','unknown compilation identity basis')
    require(isinstance(config.get('file_order'),list) and bool(config['file_order']),'missing compilation file order')
    streams=config.get('expanded_inputs')
    require(isinstance(streams,list) and [x.get('file') for x in streams]==config['file_order'],'expanded input order mismatch')
    expanded = [expanded_text(stream) for stream in streams]
    paths=[]
    for item in inputs:
        path=Path(item['path'])
        require(path.is_absolute(),'frontend input path is not absolute')
        require(digest(path.read_bytes())==item['sha256'],'frontend input bytes changed')
        paths.append(str(path.resolve()))
    require(len(set(paths))==len(paths),'duplicate frontend input identity')
    require(str(Path(sample['source_file']).resolve()) in paths,'source file absent from frontend inputs')
    require(all(str(Path(x).resolve()) in paths for x in config['file_order']),'explicit compilation file absent from identity')
    for value in expanded:
        for name in re.findall(r'(?:^|\n)`line [0-9]+ \"([^\"]+)\" [0-9]+',value):
            require(str(Path(name).resolve()) in paths,'opened include absent from identity')
    require(sample.get('source_edge')=='posedge' and sample.get('target_edge')=='posedge','unsupported sampling edge')
    require(sample.get('source_disable_skeleton')==sample.get('target_disable_skeleton')==field['temporal_skeleton'],'sampling/skeleton mismatch')
    # The trusted C++ locator records std::string (UTF-8 byte) offsets,
    # not Python Unicode character offsets. Hash and bounds remain exact.
    raw_source=Path(sample['source_file']).read_bytes()
    require(digest(raw_source)==sample['source_file_sha256'],'source file hash mismatch')
    begin,end=sample['source_begin'],sample['source_end']
    require(type(begin) is int and type(end) is int and 0<=begin<end<=len(raw_source),
            'source byte span out of bounds')
    try:
        actual_source_sva=raw_source[begin:end].decode('utf-8',errors='strict')
    except UnicodeDecodeError:
        raise ValueError('consflow-symeval/3: source byte span splits UTF-8 encoding')
    source_sva=checked_text(field['source_sva'],field['source_sva_sha256'],'source sentence')
    require(actual_source_sva==source_sva,'source span changed')
    require(record['source_property'].rsplit('.',1)[-1]+':' in source_sva.replace(' ',''),'source label mismatch')
    # Independent structural event readback. AP transformation remains typed.
    masked=re.sub(r'/\*.*?\*/|//[^\n]*',lambda m:''.join('\n' if x=='\n' else ' ' for x in m.group()),source_sva,flags=re.S)
    event=re.search(r':\s*(?:assert|assume)\s+property\s*\(\s*@\s*\(\s*posedge\s+([A-Za-z_][A-Za-z_0-9]*)\s*\)',masked)
    require(event is not None and masked.count('@')==1 and '`' not in masked,'unsupported actual source event')
    require(record['source_property'].rsplit('.',1)[0]+'.'+event.group(1)==sample['source_clock'],'source clock disagrees with actual source span')
    require((': '+field['source_role']+' property') in ' '.join(source_sva.replace(':', ': ').split()),'source role differs from actual authored sentence')
    relations=field['relation'];require(bool(relations),'empty original relation')
    path=Path(field['context']['smt2']).parent
    raw=(path/'original-relations.json').read_text().rstrip()
    checked_text(raw,field['relation_sha256'],'original relation')
    require(json.loads(raw)==relations,'original relation file differs')
    require(len({r['invar_conjunct'] for r in relations})==len(relations),'duplicate relation index')
    ties={}
    def signal(tree):
        if tree.get('id')!='symbol':return None
        named=tree.get('namedSub',{})
        return named.get('identifier',{}).get('id','').replace('Verilog::$root.','')
    def bit_width(tree):
        type_=tree.get('namedSub',{}).get('type',{})
        if type_.get('id')=='bool':return 1
        if type_.get('id') in ('signedbv','unsignedbv'):
            return int(type_.get('namedSub',{}).get('width',{}).get('id','0'))
        return 0
    for relation in relations:
        tree=json.loads(checked_text(relation['typed_ir'],relation['sha256'],'original typed equation'))
        if tree.get('id')=='=' and len(tree.get('sub',[]))==2:
            left,right=tree['sub'];a,b=signal(left),signal(right)
            if a and b and bit_width(left)==bit_width(right)!=0:
                ties.setdefault(a,set()).add(b);ties.setdefault(b,set()).add(a)
    reached={sample['source_clock']};todo=list(reached)
    while todo:
        for name in ties.get(todo.pop(),set())-reached:reached.add(name);todo.append(name)
    require(sample['target_clock'] in reached,'actual source-to-target clock whole tie absent from original R')
    query(field['context'],'sat')
    pairs=field['ap_pairs'];coverage=field['coverage'];ids=[];paths=[]
    require(bool(pairs) and coverage.get('complete') is True,'missing AP coverage')
    for pair in pairs:
        src=json.loads(checked_text(pair['source_typed_ir'],pair['source_sha256'],'source AP'))
        printed=json.loads(checked_text(pair['printed_typed_ir'],pair['printed_sha256'],'printed AP'))
        candidate=json.loads(checked_text(pair['candidate_typed_ir'],pair['candidate_sha256'],'candidate AP'))
        require(tree_at(source,pair['source_path'])==src,'source AP path does not identify actual source predicate')
        require(tree_at(target,pair['target_path'])==printed,'printed AP path does not identify actual target predicate')
        ident=record['source_property']+':'+pair['source_path']+':'+pair['source_sha256']
        require(pair['source_atom_id']==ident,'unstable source AP identity')
        ids.append(ident);paths.append(pair['target_path']);query(pair['equivalence'],'unsat')
    require(len(set(ids))==len(ids) and len(set(paths))==len(paths),'duplicate AP occurrence')
    require(coverage['required_source_atom_ids']==coverage['covered_source_atom_ids']==ids,'source AP coverage mismatch')
    require(coverage['required_target_occurrences']==len(pairs),'target AP coverage mismatch')
    require(occurrences(source)==[p['source_path'] for p in pairs] and occurrences(target)==paths,'actual tree AP occurrences are not fully covered')
    normalization=json.loads(Path(field['normalization_ref']).read_text())
    raw=Path(field['raw_printed_ir_ref']).read_text().rstrip()
    checked_text(raw,normalization['before_sha256'],'raw printed tree')
    require(normalization['after_sha256']==field['target_typed_sha256'],'normalization target changed')
    require(normalization['rule']=='adjacent unbounded G(G(P)) = G(P), same recovered sample','unsupported normalization')
    post,count=collapsed(json.loads(raw))
    require(post==target and count==normalization['count'],'normalization changes more than adjacent unbounded G')
    rows=[r for r in manifest['targets'] if r.get('record_id')==record['id']]
    omissions=[r for r in manifest.get('omitted_targets',[]) if r.get('record_id')==record['id']]
    require(len(rows)+len(omissions)==1,'product manifest adoption is not unique')
    if omissions:
        row=omissions[0]
        require(field['target_role']=='assume' and row.get('role')=='assume','assert cannot be environment omitted')
        require(row.get('disposition')=='omitted-environment-assumption' and
                row.get('reason')=='actual product writer environment-profile decision','unknown omission decision')
        require(row.get('profile') in ('isolation','allowlist') and
                row['profile']==effective.get('effective',{}).get('environment_profile'),'omission profile differs from actual invocation')
        require(row.get('frontend_identity_sha256')==field['frontend_identity_sha256'],'omission compiler identity differs')
        require(row.get('source_entry')==record['source_property'] and row.get('instance')==record['instance'] and
                row.get('label')==field['derived_entry'],'wrong omission identity')
        product=Path(row['product_file'])
        require(digest(product.read_bytes())==row['product_sha256'],'omitted product bytes changed')
        parsed=sby_engine.parse_product(product)
        require(parsed.get('instance')==record['instance'],'omission actual product instance differs')
        marker='  // omitted environment assumption from: '+field['derived_entry']+'\n'
        require(marker in product.read_text() and not any(b['label']==row['label'] for b in parsed['blocks']),
                'omission actual product contains target or lacks writer marker')
        return row
    row=rows[0]
    require(row.get('frontend_identity_sha256')==field['frontend_identity_sha256'],'product compiler identity differs')
    require(row.get('target_parameters')==field.get('target_parameters') and isinstance(field.get('target_parameters'),list),'actual instantiated parameter identity differs')
    require(row.get('target_interface')==field.get('target_interface') and isinstance(field.get('target_interface'),list),'actual instantiated interface identity differs')
    require(row['source_entry']==record['source_property'] and row['instance']==record['instance'] and row['label']==field['derived_entry'],'wrong product identity')
    require(row['role']==field['target_role'] and row['body']==body and row['edge']==sample['target_edge'],'wrong actual target/role')
    require(record['instance']+'.'+row['clock']==sample['target_clock'] and sample['actual_target_event']=='@('+row['edge']+' '+row['clock']+')','wrong actual clock')
    product=Path(row['product_file']);require(digest(product.read_bytes())==row['product_sha256'],'product bytes changed')
    parsed=sby_engine.parse_product(product)
    block=[b for b in parsed['blocks'] if b['label']==row['label']]
    wanted=sample['actual_target_event']+' '+body
    require(len(block)==1 and block[0]['kind']==row['role'] and block[0]['body']==wanted,'actual product sentence differs')
    return row


def validate_run(records, records_file):
    """Version-aware; old /2 records are preserved, unknown versions refuse."""
    path=Path(records_file);manifest=None
    for record in records:
        schema=record.get('schema','consflow-symeval/2')
        require(schema in ('consflow-symeval/2','consflow-symeval/3'),'unknown version '+str(schema))
        if schema!='consflow-symeval/3':continue
        if record.get('status')!='full':
            record['_field_validation']={'checked':False,'reason':'unverified/incomplete /3 record'}
            continue
        if manifest is None:
            manifest=json.loads(path.with_name('symeval-products.json').read_text())
            require(manifest.get('schema')=='consflow-symeval-products/1','wrong external manifest schema')
            require(Path(manifest['records_file']).resolve()==path.resolve(),'manifest names another record file')
            require(digest(path.read_bytes())==manifest['records_sha256'],'record bytes changed')
        row=validate(record,path,manifest)
        if row.get('disposition')=='omitted-environment-assumption':
            record['_field_validation']={'checked':False,'emitted':False,'relation_checked':True,
                'records_file':str(path.resolve()),'omission':row,'reason':'environment-profile omission; no compiled target'}
        else:
            record['_field_validation']={'checked':True,'records_file':str(path.resolve()),'product':row}
    return records
