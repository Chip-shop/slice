#!/usr/bin/env python3
"""Pure path mechanics only: no frontend, Yosys, formal engine, or source proof."""
import copy
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]/'scripts'))
import observation_binding as binding
import sby_engine as sby
checks=[]
def check(value,name):
    checks.append({'name':name,'pass':bool(value)})
def cell(kind):
    return {'type':kind,'parameters':{},'connections':{}}
def module(cells=None,wires=None):
    return {'cells':cells or {},'netnames':wires or {}}
mods={'root':module({'DECODE_UNIT[0].u_decode_unit':cell('leaf')}),
      'leaf':module(wires={'inst':{'bits':list(range(2,91))}})}
route=binding.resolve_path(mods,'root','DECODE_UNIT[0].u_decode_unit.inst')
check(route[0]=='leaf' and route[1]=='inst' and [x['cell'] for x in route[2]]==['DECODE_UNIT[0].u_decode_unit'],'single actual escaped cell key, not split')
other=copy.deepcopy(mods);other['root']['cells']['DECODE_UNIT[0]']=cell('mid');other['mid']=module({'u_decode_unit':cell('other')});other['other']=module(wires={'different':{'bits':[2]}})
check(binding.resolve_path(other,'root','DECODE_UNIT[0].u_decode_unit.inst')[0]=='leaf','tempting segmented prefix without full leaf is not a solution')
other['other']['netnames']['inst']={'bits':[2]}
def refuses(m,path):
    try:binding.resolve_path(m,'root',path)
    except binding.BindingError:return True
    return False
check(refuses(other,'DECODE_UNIT[0].u_decode_unit.inst'),'two complete actual-key routes refuse ambiguity')
check(refuses(mods,'DECODE_UNIT[0].u_decode_unit.missing'),'missing terminal leaf refuses')
check(refuses(mods,'DECODE_UNIT.u_decode_unit.inst'),'truncated index refuses')
check(refuses(mods,'DECODE_UNIT[i].u_decode_unit.inst'),'dynamic index refuses')
check(refuses(mods,'DECODE_UNIT[1].u_decode_unit.inst'),'wrong sibling refuses')
ref='u_dut.DECODE_UNIT[0].u_decode_unit.inst'
body='always ('+ref+'[80] && '+ref+'[88:87] == 2\'b10)'
check(sby.needed_observation_references(body)=={ref},'whole-object identity separates terminal bit/part selects')
rewritten=sby.replace_observation_reference(body,ref,'veval_observe_0')
check(rewritten=="always (veval_observe_0[80] && veval_observe_0[88:87] == 2'b10)",'actual replacement helper retains terminal selects')
encoded=sby.Encoder({'veval_observe_0':89}).encode('@(posedge clk) '+rewritten)
check('[80]' in encoded['expr'] and '[88:87]' in encoded['expr'],'actual AP encoder retains bit/part selects')
try:sby.needed_observation_references('always u_dut.DECODE_UNIT[i].u_decode_unit.inst[80]')
except sby.Unsupported:check(True,'dynamic hierarchy rejects before binding')
else:check(False,'dynamic hierarchy rejects before binding')
print(json.dumps({'scope':'pure synthetic cell-key mechanism fixtures; no hardware proof','checks':checks,'passed':sum(x['pass'] for x in checks),'total':len(checks)},indent=2))
sys.exit(0 if all(x['pass'] for x in checks) else 1)
