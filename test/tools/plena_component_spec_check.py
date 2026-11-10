#!/usr/bin/env python3
"""Validate local PLENA case inputs, inherited sentences and real elaboration."""
from pathlib import Path
from collections import Counter
import csv,re,sys,pyslang
from plena_field_identity import fields
R=Path(__file__).resolve().parents[2];O=R/'experiment/propagation-expansion-20261103/plena'
def uncomment(t):return re.sub(r'/\*.*?\*/|//[^\n]*','',t,flags=re.S)
def norm(t):return re.sub(r'\s+','',uncomment(t))
def props(t):return [(m[1],m[2],m[3]) for m in re.finditer(r'\b(\w+)\s*:\s*(assert|assume)\s+property\s*(\(.*?\))\s*;',uncomment(t),re.S)]
src=(R/'benchmark/PLENA_full/spec/plena_current_spec.sv').read_text(); old={x[0]:x for x in props(src)}
cases=list(csv.DictReader((R/'benchmark/PLENA_full/spec/propagation/cases.tsv').open(),delimiter='\t'))
assert len({x['case_id'] for x in cases})==len(cases)
for x in cases:
 assert x['case_id'].startswith('plena-') and x['scope'] in ('system','subsystem','component')
 for k in ('spec','design','prelude'):
  if x[k]!='-':assert (R/x[k]).is_file(),(x['case_id'],k)
 for k in x['includes'].split(';'):
  if k!='-':assert (R/k).is_dir(),k
 text=(R/x['spec']).read_text(); ps=props(text); labels=Counter(p[0] for p in ps); bodies=Counter(norm(p[2]) for p in ps)
 assert max(labels.values(),default=0)==1 and max(bodies.values(),default=0)==1,x['case_id']
 assert Counter(p[1] for p in ps)==Counter({'assert':int(x['asserts']),'assume':int(x['assumes'])}) or (int(x['assumes'])==0 and Counter(p[1] for p in ps)=={'assert':int(x['asserts'])}),x['case_id']
 if x['case_id'] in ('plena-int-alu','plena-fp12-add','plena-fp12-mul','plena-fp12-reciprocal'):
  ports={'plena-decoder':{'decode_stage_op'},'plena-int-alu':{'operation','operand_a','operand_b','imm_value','result','result_valid','computed_address'},'plena-fp12-add':{'rst','data_in_valid','data_a','data_b','data_out','data_out_valid'},'plena-fp12-mul':{'rst','data_in_valid','data_a','data_b','data_out','data_out_valid'},'plena-fp12-reciprocal':{'rst','data_in_valid','data_in','data_out','data_out_valid'}}[x['case_id']]
  for name,extra in re.findall(r'\bu_dut\.([\w$]+)((?:\s*\.[\w$]+)?)',uncomment(text)):
   assert name in ports and not extra,(x['case_id'],name,extra)
 if x['case_id'] in ('plena-reciprocal-core','plena-exp-core','plena-scalar-fp-alu','plena-vector-shift'):
  for label,role,body in ps:
   prior=old[label];scope=re.search(r'disable iff \(rst \|\| (.*?)\.rst\)',prior[2]).group(1)
   expected=prior[2].replace(scope+'.','u_dut.').replace('disable iff (rst || u_dut.rst)','disable iff (rst)')
   assert role==prior[1] and norm(body)==norm(expected),label
   for name,extra in re.findall(r'\bu_dut\.([\w$]+)((?:\s*\.[\w$]+)?)',body):assert not extra,(label,name,extra)
 if x['case_id']=='plena-reduction-max':
  for label,role,body in ps:
   prior=old[label];scope=re.search(r'disable iff \(rst \|\| (.*?)\.rst\)',prior[2]).group(1)
   expected=prior[2].replace(scope+'.','u_dut.').replace('disable iff (rst || u_dut.rst)','disable iff (rst)')
   assert role==prior[1] and norm(body)==norm(expected),label
   for name,extra in re.findall(r'\bu_dut\.([\w$]+)((?:\s*\.[\w$]+)?)',body):assert not extra,(label,name,extra)
 if x['case_id']=='plena-address-mapper':
  for label,role,body in ps:
   prior=old[label];assert role==prior[1] and norm(body)==norm(prior[2].replace('u_plena.hbm_interface_init.address_mapper_inst.','u_dut.')),label
   for name,extra in re.findall(r'\bu_dut\.([\w$]+)((?:\s*\.[\w$]+)?)',body):assert name=='hbm_addr' and not extra,(label,name,extra)
  assert 'HBM_ADDR_WIDTH=128, ON_CHIP_ADDR_WIDTH=32' in text
 if x['case_id']=='plena-pe':
  scope=r'u_plena.matrix_machine_init.\gen_mxint_systolic_mcu.matrix_compute_unit .\g_mini[0].mini .\pe_row[0].pe_col[0].pe '
  for label,role,body in ps:
   prior=old[label];expected=prior[2]
   for child,parent in [('data_in_valid','mac_fire_d'),('clear_accumulator','clear_accumulator'),('data_out','acc_result'),('data_in','mult_result')]:expected=expected.replace(scope+'.acc_adder.'+child,'u_dut.'+parent)
   expected=expected.replace(scope+'.','u_dut.').replace('disable iff (rst || u_dut.rst)','disable iff (rst)')
   assert role==prior[1] and norm(body)==norm(expected),label
   for name,extra in re.findall(r'\bu_dut\.([\w$]+)((?:\s*\.[\w$]+)?)',body):assert not extra,(label,name,extra)
  a='  wire signed [15:0] cf_ext_mv_product_0_0_0 =';b='  // semantic_domain:'
  expected=src[src.index(a):src.index(b,src.index(a))].replace(scope+'.','u_dut.')
  got=text[text.index(a):text.index('  plena_rules_mxint_product:')]
  assert norm(expected)==norm(got),'PE helper mismatch'
 if x['case_id']=='plena-decoder':
  for label,role,body in ps:
   prior=old[label];expected=prior[2].replace('u_plena.decoder_init.','u_dut.').replace('u_plena.decode_stage_op','u_dut.decode_stage_op').replace('u_plena.fetched_instruction','u_dut.instruction_from_imem').replace('OPCODE_WIDTH-1','5');assert role==prior[1] and norm(fields(body,'new'))==norm(fields(expected,'old')),label
   for name,extra in re.findall(r'\bu_dut\.([\w$]+)((?:\s*\.[\w$]+)?)',body):assert not extra,(label,name,extra)
 if x['case_id']=='plena-int-alu':
  for label,role,body in ps:
   prior=old[label];assert role==prior[1] and norm(body)==norm(prior[2].replace('u_plena.scalar_machine_init.int_alu_init.','u_dut.')),label
 if x['case_id'] in ('plena-fp12-mul-04','plena-fp12-add-13'):
  for label,role,body in ps:
   prior=old[label];scope=re.search(r'disable iff \(rst \|\| (.*?)\.rst\)',prior[2]).group(1)
   expected=prior[2].replace(scope+'.','u_dut.').replace('disable iff (rst || u_dut.rst)','disable iff (rst)')
   assert role==prior[1] and norm(body)==norm(expected),label
   for name,extra in re.findall(r'\bu_dut\.([\w$]+)((?:\s*\.[\w$]+)?)',body):assert not extra,(label,name,extra)
  a='  function automatic [63:0] cf_ext_fp_round(';b='  wire [11:0] cf_ext_fp12_add_ref_00'
  assert norm(text[text.index(a):text.index('  wire [11:0] cf_ext_fp12_',text.index(a))])==norm(src[src.index(a):src.index(b)])
  refs={'plena_results_fp12_mul_04':'cf_ext_fp12_mul_ref_04','plena_results_fp12_add_13':'cf_ext_fp12_add_ref_13','plena_rules_vector_fp12_mul_lane3':'cf_vmul_lane3'}
  for label,_,_ in ps:
   name=refs[label];pattern=r'wire\s+\[11:0\]\s+'+name+r'\s*=.*?;'
   prior=old[label];scope=re.search(r'disable iff \(rst \|\| (.*?)\.rst\)',prior[2]).group(1)
   assert norm(re.search(pattern,text,re.S).group())==norm(re.search(pattern,src,re.S).group().replace(scope+'.','u_dut.'))
  if x['case_id']=='plena-fp12-mul-04':
   a='  function automatic [11:0] cf_fp12_pack(';b='  function automatic [11:0] cf_fp12_sqrt('
   assert norm(text[text.index(a):text.index('  wire [11:0] cf_vmul_lane3',text.index(a))])==norm(src[src.index(a):src.index(b,src.index(a))])
 if x['case_id'] in ('plena-fp12-add','plena-fp12-mul','plena-fp12-reciprocal'):
  for label,role,body in ps:
   prior=old[label];scope={'add':'u_plena.scalar_machine_init.fp_alu_init.adder.fp_cp_adder','mul':'u_plena.scalar_machine_init.fp_alu_init.multiplier.fp_cp_mult_inst','reciprocal':'u_plena.scalar_machine_init.fp_sfu_init.scalar_fp_reciprocal_init.fp_cp_reciprocal_inst'}[x['case_id'].removeprefix('plena-fp12-')]
   expected=prior[2].replace(scope+'.','u_dut.').replace('disable iff (rst || u_dut.rst)','disable iff (rst)')
   assert role==prior[1] and norm(body)==norm(expected),label
  a='  function automatic [63:0] cf_ext_fp_round(';b='  wire [11:0] cf_ext_fp12_add_ref_00';assert norm(text[text.index(a):text.index('  wire [11:0] cf_ext_fp12_')])==norm(src[src.index(a):src.index(b)]),x['case_id']
  kind=x['case_id'].removeprefix('plena-fp12-')
  if kind in ('add','mul'):
   a='  function automatic [11:0] cf_fp12_pack(';b='  function automatic [11:0] cf_fp12_sqrt('
   ref='cf_reference_2' if kind=='add' else 'cf_reference_0'
   assert norm(text[text.index(a):text.index('  wire [11:0] '+ref,text.index(a))])==norm(src[src.index(a):src.index(b,src.index(a))])
   pattern=r'wire\s+\[11:0\]\s+'+ref+r'\s*=.*?;'
   assert norm(re.search(pattern,text,re.S).group())==norm(re.search(pattern,src,re.S).group().replace(scope+'.','u_dut.'))
  pattern=r'wire\s+\[11:0\]\s+cf_ext_fp12_'+kind+r'_ref_00\s*=.*?;'
  assert norm(re.search(pattern,text,re.S).group())==norm(re.search(pattern,src,re.S).group().replace(scope+'.','u_dut.')),x['case_id']
 if x['case_id']=='plena-vector':
  allowed={'elem_head_valid','elem_head','prefix_scan_out_valid','prefix_scan_v_out'}
  for _,_,body in ps:
   for name,extra in re.findall(r'\bu_dut\.([\w$]+)((?:\s*\.[\w$]+)?)',body):assert name in allowed and not extra,(name,extra)
 if x['case_id']=='plena-system':continue # covered by plena_system_spec_check.py
 options=f'--top {x["top"]} {R/x["design"]} {R/x["spec"]}'
 d=pyslang.Driver();d.addStandardArgs();assert d.parseCommandLine('--timescale=1ns/1ps --single-unit --allow-use-before-declare --allow-dup-initial-drivers '+options)
 assert d.processOptions() and d.parseAllSources();c=d.createCompilation();errors=[z for z in c.getAllDiagnostics() if z.isError()]
 message=pyslang.DiagnosticEngine.reportAll(d.sourceManager,errors);(O/(x['top']+'-elaboration.txt')).write_text(message or 'No elaboration errors.\n')
 def count(inst):
  children=[z for z in inst.body if isinstance(z,pyslang.InstanceSymbol)]
  return sum(1+count(z) for z in children)
 root=c.getRoot().topInstances[0];dut=next(z for z in root.body if isinstance(z,pyslang.InstanceSymbol))
 descendants=count(dut)
 assert (x['scope']=='subsystem') == (descendants>0),(x['case_id'],x['scope'],descendants)
 print(x['case_id'],len(ps),'properties,',len(errors),'elaboration errors;',descendants,'descendant instances',flush=True)
 if errors:print(message[:6000]);sys.exit(1)

inventory=list(csv.DictReader((O/'internal-rule-inventory.csv').open()))
source_inventory=[z for z in csv.DictReader((R/'experiment/benchmark-adjustment-1103/source-inventory.csv').open()) if z['design']=='PLENA' and z['role']=='assert' and int(z['alias_expanded_max_depth'] or 0)>0]
assert len(inventory)==len(source_inventory)==770 and len({z['label'] for z in inventory})==770
assert {z['label'] for z in inventory}=={z['label'] for z in source_inventory}
assert all(z['status'] in ('migrated','duplicate-template','needs-context') for z in inventory)
byinventory={z['label']:z for z in inventory}
assert all(z['template_representative'] in byinventory and byinventory[z['template_representative']]['status']=='migrated' for z in inventory if z['status']=='duplicate-template')
assert all(z['case']!='-' and (R/'benchmark/PLENA_full/spec/propagation'/z['case']).is_file() for z in inventory if z['status']=='migrated')
print('770 internal rules accounted for:',dict(Counter(z['status'] for z in inventory)))
