#!/usr/bin/env python3
"""Real Tiny declaration/predicate shapes; controlled sigma/identity negatives.

No native or solver is executed. Fixture metadata is rebound to temporary
bytes and a nonexecutable placeholder only to exercise consumer checks.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import sys
import tempfile
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import root_hierarchy as hierarchy
import local_contracts
import source_sigma
import consflow_contract as contract
import consflow_lift as lift
CORPUS=ROOT/'test/corpora/root-hierarchical-correspondence'
TEMPLATES=json.loads((CORPUS/'jobs.json').read_text())
checks=[]
def check(ok,name,detail=None):
    assert ok,(name,detail)
    checks.append(dict(name=name,detail=detail))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
sigma={'edges':[dict(instance='tpu_spec.u_dut',module='tpu',bindings=[dict(kind='whole',direction='in',port='tpu_spec.u_dut.clk',parent_expr='tpu_spec.clk',parent_symbols=['tpu_spec.clk'])]),dict(instance='tpu_spec.u_dut.ub_inst',module='unified_buffer$tpu.ub_inst',bindings=[])]}

def controls(directory,which=0,change=None):
    directory.mkdir();(directory/'build').mkdir()
    binary=directory/'build/veval';binary.write_bytes(b'CONTROLLED NONEXECUTABLE: never launched')
    job=copy.deepcopy(TEMPLATES[which]['job'])
    # Adapt the saved fixture to the current schema; source content is unchanged.
    job['provenance'].pop('veval_binary_sha256',None)
    source=(CORPUS/'source.sv').read_text();design=(CORPUS/'design-fragment.v').read_text();product=(CORPUS/'product.sv').read_text()
    state=dict(source=source,design=design,product=product,sigma=copy.deepcopy(sigma),job=job,defines=[],includes=[],target_clock='clk',target_edge='posedge',update_design_identity=True)
    if change:change(state)
    source_path=directory/'source.sv';design_path=directory/'design.v';product_path=directory/'product.sv'
    source_path.write_text(state['source']);design_path.write_text(state['design'])
    old_source=re.search(r'^// boundary:\s+tpu_spec \(([^)]+)\)',state['product'],re.M)[1]
    product=state['product'].replace(old_source,str(source_path))
    product=re.sub(r'^// binary:.*\n','',product,flags=re.M)
    product_path.write_text(product)
    config={'frontend':{'top':'tpu_spec','file_order':[str(source_path),str(design_path)],'input_identities':[dict(path=str(source_path),sha256=sha(source_path)),dict(path=str(design_path),sha256=sha(design_path))], 'include_paths':state['includes'],'defines':state['defines'],'system_verilog':True},'argv':[str(binary),'transport',str(source_path),str(design_path),'--top','tpu_spec']}
    if not state['update_design_identity']:
        config['frontend']['input_identities'][1]['sha256']=hashlib.sha256(design.encode()).hexdigest()
    config_path=directory/'config.json';config_path.write_text(json.dumps(config))
    job['inputs']=[dict(role='design',path=str(design_path),sha256=config['frontend']['input_identities'][1]['sha256'],include_dir_index=None),dict(role='product',path=str(product_path),sha256=sha(product_path),include_dir_index=None)]
    job['provenance']['effective_config']=dict(path=str(config_path),sha256=sha(config_path))
    job['target']['sentence_sha256']=hashlib.sha256(job['target']['sentence'].encode()).hexdigest()
    job['job_id']=contract.job_id(job)
    assert not contract.validate_job(job)
    state.update(source_path=source_path,design_path=design_path,product_path=product_path,config_path=config_path,directory=directory)
    return state

def run(state):
    target=dict(source_entry=state['job']['target']['source_entry'],body=state['job']['target']['sentence'],clock=state['target_clock'],clock_edge=state['target_edge'])
    audit={}
    with patch.object(source_sigma,'ROOT',state['directory']):
        answer=local_contracts.legacy_root_target(str(state['source_path']),'tpu_spec','tpu_spec.u_dut',target,sigma=state['sigma'],job=state['job'],audit_out=audit)
    return answer,audit

def target_edit(state,before,after):
    label=state['job']['target']['label']
    text=state['product']
    match=re.search(r'\b'+label+r'\s*:\s*assert\s+property\s*\(',text)
    start=match.end()-1;end=hierarchy.sva.balanced_end(text,start)
    statement=text[start+1:end].replace(before,after)
    state['product']=text[:start+1]+statement+text[end:]
    state['job']['target']['sentence']=state['job']['target']['sentence'].replace(before,after)

def ub_statement(text):
    return re.search(r'\\unified_buffer\$tpu\.ub_inst\s+ub_inst\s*\(.*?\);',text,re.S)[0]

def sibling(state):
    original=ub_statement(state['design'])
    state['design']=state['design'].replace(original,original+'\n'+original.replace(' ub_inst (',' ub_inst2 ('))
    state['sigma']['edges'].append(dict(instance='tpu_spec.u_dut.ub_inst2',module='unified_buffer$tpu.ub_inst',bindings=[]))
    target_edit(state,'ub_inst.rd_weight_ptr','ub_inst2.rd_weight_ptr')

def function_local(state):
    state['design']=state['design'].replace('  reg [15:0] rd_weight_ptr;','  function [15:0] controlled;\n    reg [15:0] rd_weight_ptr;\n    controlled = rd_weight_ptr;\n  endfunction')

def procedural_property(state):
    match=re.search(r'tpu_weight_read_pointer_in_range:\s*assert property\s*\(.*?\);',state['source'],re.S)
    state['source']=state['source'].replace(match[0],'initial begin\n'+match[0]+'\nend')

with tempfile.TemporaryDirectory(prefix='root-hierarchy-controls-') as temporary,patch.object(hierarchy.sva.subprocess,'run',side_effect=AssertionError('native/solver forbidden')):
    root=Path(temporary)
    for which in (0,1):
        state=controls(root/f'positive{which}',which)
        answer,audit=run(state)
        check(answer[0], 'real predicate/declaration shape '+str(which),answer)
        facts=audit['declarations']
        check(len(facts)==2 and all(f['width']==16 and len(f['bits'])==16 and not f['signed'] and len(f['steps'])==2 for f in facts),'complete typed path and all16bits '+str(which))
        check([f['comparison']['context_width'] for f in facts]==[16,32] and [f['comparison']['literal_signed'] for f in facts]==[False,True] and all(not f['comparison']['context_signed'] for f in facts),'actual SV comparison sizing audit '+str(which))
    negative=[
      ('wrong sibling same basename',sibling),
      ('missing sigma path',lambda s:s['sigma']['edges'].pop()),
      ('ambiguous sigma path',lambda s:s['sigma']['edges'].append(copy.deepcopy(s['sigma']['edges'][1]))),
      ('wrong specialized module',lambda s:s['sigma']['edges'][1].update(module='unrelated')),
      ('missing instance declaration',lambda s:s.update(design=s['design'].replace(ub_statement(s['design']),''))),
      ('duplicate instance declaration',lambda s:s.update(design=s['design'].replace(ub_statement(s['design']),ub_statement(s['design'])+'\n'+ub_statement(s['design'])))),
      ('wrong Job root module',lambda s:s['job']['target'].update(module='unrelated')),
      ('wrong Job frontend',lambda s:s['job']['frontend'].update(systemverilog=False)),
      ('wrong actual Product module',lambda s:s.update(product=s['product'].replace('// module:   tpu','// module:   unrelated'))),
      ('unknown instance module',lambda s:s.update(design=s['design'].replace(ub_statement(s['design']),ub_statement(s['design']).replace('\\unified_buffer$tpu.ub_inst','unrelated')))),
      ('changed width without identity update',lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','reg [14:0] rd_weight_ptr;'),update_design_identity=False)),
      ('signed register',lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','reg signed [15:0] rd_weight_ptr;'))),
      ('nonzero lower bound',lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','reg [15:1] rd_weight_ptr;'))),
      ('ascending range',lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','reg [0:15] rd_weight_ptr;'))),
      ('multi declaration',lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','reg [15:0] rd_weight_ptr, controlled;'))),
      ('duplicate register declaration',lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','reg [15:0] rd_weight_ptr;\n  reg [15:0] rd_weight_ptr;'))),
      ('escaped signal',lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','reg [15:0] \\rd_weight_ptr ;'))),
      ('slice drops high bit',lambda s:target_edit(s,'rd_weight_ptr','rd_weight_ptr[14:0]')),
      ('sized literal truncation',lambda s:s.update(source=s['source'].replace("rd_weight_ptr < 16'd128","rd_weight_ptr < 16'd65536"))),
      ('negative literal',lambda s:target_edit(s,'< 128','< -128')),
      ('signed sized literal',lambda s:s.update(source=s['source'].replace("rd_weight_ptr < 16'd128","rd_weight_ptr < 16'sd128"))),
      ('unsized outside signed32',lambda s:target_edit(s,'< 128','< 2147483648')),
      ('literal outside unsigned16',lambda s:target_edit(s,'< 128','< 65536')),
      ('different target constant',lambda s:target_edit(s,'< 128','< 129')),
      ('different comparison operator',lambda s:target_edit(s,'< 128','<= 128')),
      ('Product clock vector',lambda s:s.update(product=s['product'].replace('input logic clk,','input logic [1:0] clk,'))),
      ('Product reset vector',lambda s:s.update(product=s['product'].replace('input logic rst,','input logic [1:0] rst,'))),
      ('different disable guard',lambda s:target_edit(s,'disable iff (rst)','disable iff (sys_switch_in)')),
      ('source preprocessing',lambda s:s.update(source='`define CONTROLLED 1\n'+s['source'])),
      ('design conditional preprocessing',lambda s:s.update(design='`ifdef CONTROLLED\n'+s['design']+'\n`endif\n')),
      ('frontend macro settings',lambda s:s['defines'].append('CONTROLLED=1')),
      ('frontend include settings',lambda s:s['includes'].append('CONTROLLED')),
      ('parameterized module',lambda s:s.update(design=s['design'].replace('module \\unified_buffer$tpu.ub_inst (','module \\unified_buffer$tpu.ub_inst #(parameter W=16) ('))),
      ('parameterized instance',lambda s:s.update(design=s['design'].replace('\\unified_buffer$tpu.ub_inst  ub_inst (','\\unified_buffer$tpu.ub_inst #(.W(16)) ub_inst ('))),
      ('parameter range',lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','reg [WIDTH-1:0] rd_weight_ptr;'))),
      ('localparam affects declarations',lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','localparam WIDTH=16;\n  reg [15:0] rd_weight_ptr;'))),
      ('function local register',function_local),
      ('procedural source property',procedural_property),
      ('strings not mistaken for declarations',lambda s:s.update(design=s['design']+'\ninitial $display("module fake; reg [15:0] rd_weight_ptr; endmodule");\n')),
      ('unclosed comment',lambda s:s.update(source=s['source']+'\n/*')),
      ('actual target versus Job mismatch',lambda s:s['job']['target'].update(sentence=s['job']['target']['sentence'].replace('< 128','< 129'))),
    ]
    for number,(name,change) in enumerate(negative):
        state=controls(root/f'negative{number}',change=change)
        answer,audit=run(state)
        check(not answer[0],name,dict(reason=answer[1],audit_status=audit.get('status')))
    state=controls(root/'comments',change=lambda s:s.update(design=s['design'].replace('reg [15:0] rd_weight_ptr;','reg [15:0] rd_weight_ptr; /* `define X 0\nreg signed [1:0] rd_weight_ptr; */')))
    check(run(state)[0][0],'comment text never becomes preprocessing or declarations')
    state=controls(root/'during-check')
    actual_predicate=hierarchy.predicate;count=[0]
    def changed_inputs(*args):
        answer=actual_predicate(*args);count[0]+=1
        if count[0]==2:state['design_path'].write_text(state['design_path'].read_text()+'\n')
        return answer
    with patch.object(hierarchy,'predicate',side_effect=changed_inputs):
        check(not run(state)[0][0],'input identity changed during check refuses')
    state=controls(root/'budget')
    class Clock:
        value=100.0
        def __call__(self):return self.value
    clock=Clock();actual_modules=hierarchy.modules;count=[0]
    def exhaust(*args):
        answer=actual_modules(*args);count[0]+=1
        if count[0]==2:clock.value+=2
        return answer
    with patch.object(source_sigma.time,'monotonic',clock),patch.object(hierarchy,'modules',side_effect=exhaust):
        budget=source_sigma.QualificationBudget(1,10)
        with budget.stage('controlled-hierarchical-correspondence'):
            answer,audit=run(state)
        check(not answer[0] and budget.remaining_s==0,'continuous budget exhausted during typed read refuses',answer[1])
    def unsigned_sv_less(value,left_width,constant,right_width):
        # Independent reference for this unsigned-result SV comparison lane.
        left_bits=[(value>>i)&1 for i in range(left_width)]
        right_bits=[(constant>>i)&1 for i in range(right_width)]
        common=max(left_width,right_width)
        left_bits.extend([0]*(common-left_width));right_bits.extend([0]*(common-right_width))
        return sum(bit<<i for i,bit in enumerate(left_bits))<sum(bit<<i for i,bit in enumerate(right_bits))
    check(all(unsigned_sv_less(x,16,128,16)==unsigned_sv_less(x,16,128,32) for x in range(65536)),'exhaustive65536 unsigned16 versus zeroextended unsigned32 rule')
    check(unsigned_sv_less(128,16,128,16)!=unsigned_sv_less(128,16,129,32),'constant128 versus129 counterexample at128')
    check(unsigned_sv_less(0,16,65536,16)!=unsigned_sv_less(0,16,65536,32),'truncating16bit literal cannot be silently normalized')
    check(not unsigned_sv_less(65535,16,128,16) and -1<128,'signedness flip counterexample at high bit pattern')

parser=argparse.ArgumentParser();parser.add_argument('--actual-evidence',type=Path);args=parser.parse_args()
if args.actual_evidence:
    # Saved original Results are consumed with a controlled source-sigma boundary.
    q=args.actual_evidence
    replay=json.loads((q/'E4-tiny-paths-v1/first-replay.json').read_text())
    generation=q.parent/'nine-fresh-points-v3/tiny-tpu/full/log'
    graph=json.loads((generation/'graph.json').read_text())
    graph['nodes']=[n for n in graph['nodes'] if n['instance']=='tpu_spec.u_dut']
    graph['records']=[n for n in graph['records'] if n['instance']=='tpu_spec.u_dut']
    transport={'transports':[dict(property='tpu_spec.reset_contract_power_on',instance='tpu_spec.u_dut',arrived=['tpu_spec.rst'])]}
    # The tiny reset arrival is copied from each saved replay root-context audit.
    static=lift.StaticMap(graph,json.loads((generation/'discharge.json').read_text()),transport)
    with patch.object(hierarchy.sva.subprocess,'run',side_effect=AssertionError('native/solver forbidden')),patch.object(source_sigma,'ROOT',Path('/home/magna/Projects/research/veval-isca-eval-20261003-v1')),patch.object(source_sigma,'from_job',return_value=(copy.deepcopy(sigma),{'reason':'CONTROLLED sigma boundary, no native'})):
        for chain in replay['chains']:
            path=Path(chain['ladder'][-1]['result_ref']);before=sha(path)
            node=lift.ProofNode('controlled',json.loads(path.read_text()),str(path))
            context=lift.root_context(node,static)
            check(context['confirmed'],'saved Result public root_context with controlled sigma '+node.label,context['reasons'])
            for name,change in [('clock',lambda n:setattr(n,'setup_clock','wrong')),('reset',lambda n:n.setup_reset.update(initial_state='unconstrained')),('premise',lambda n:setattr(n,'premises',n.premises[:-1])),('source identity',lambda n:setattr(n,'entry','tpu_spec.unrelated'))]:
                changed=copy.deepcopy(node);change(changed)
                check(not lift.root_context(changed,static)['confirmed'],'saved Result refuses controlled '+name+' '+node.label)
            with patch.object(source_sigma,'from_job',return_value=(None,{'reason':'controlled source read identity refusal'})):
                check(not lift.root_context(node,static)['confirmed'],'saved Result source-read failure never promotes '+node.label)
            check(sha(path)==before,'saved Result bytes untouched '+node.label)
print(json.dumps(dict(passed=len(checks),checks=checks,scope='actual saved shapes; source-sigma/placeholder identity/clock mutations controlled; no native or solver'),indent=2))
