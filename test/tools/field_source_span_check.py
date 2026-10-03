#!/usr/bin/env python3
"""Sourced T17 Coral packing shape with UTF-8 comments before real properties.

The temporary copy changes only comments; ordinary transport produces the
certificate. Byte coordinates are checked through the public semantic reader.
"""
import argparse,copy,json,pathlib,subprocess,sys,shutil
ROOT=pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/'scripts'))
import consflow_lift as lift
import symeval_fields as fields

def main():
 p=argparse.ArgumentParser();p.add_argument('--out',required=True);args=p.parse_args();out=pathlib.Path(args.out).resolve();out.mkdir(parents=True,exist_ok=False)
 source=out/'coral_field_case.sv'
 prefix=next(line for line in (ROOT/'benchmark/coral-npu/spec/rvvcore_spec.sv').read_text().splitlines() if '§' in line and line.lstrip().startswith('//'))
 source.write_text('// TEST ONLY comment prefix copied from the original Coral RVV specification.\n'+prefix+'\n'+(ROOT/'test/corpora/generation-field/coral_field_case.sv').read_text())
 design=out/'coral_modules.v';shutil.copy2(ROOT/'test/corpora/generation-field/coral_modules.v',design)
 argv=[str(ROOT/'build/veval'),'transport',str(source),str(design),'--top','coral_field_case','--out',str(out/'products'),'--log',str(out/'log'),'--symeval']
 (out/'argv.json').write_text(json.dumps(argv,indent=2)+'\n');done=subprocess.run(argv,capture_output=True,text=True,timeout=30,cwd=ROOT);(out/'transport.stdout').write_text(done.stdout);(out/'transport.stderr').write_text(done.stderr);assert done.returncode==0,done.stderr
 records=lift.symeval_records(out/'log');full=[r for r in records if r['schema']=='consflow-symeval/3' and r['status']=='full'];assert full
 manifest=json.loads((out/'log/symeval-products.json').read_text());checks=[]
 def check(value,label):
  checks.append({'passed':bool(value),'label':label});print(('ok ' if value else 'FAIL ')+label);assert value,label
 for record in full:
  check(record['_field_validation']['checked'],'actual public /3 reader accepts '+record['source_property'])
  s=record['field']['sampling'];raw=source.read_bytes();text=source.read_text();sentence=record['field']['source_sva']
  check(raw[s['source_begin']:s['source_end']].decode()==sentence,'actual producer byte span matches')
  check(text[s['source_begin']:s['source_end']]!=sentence,'Unicode character slicing discriminates old defect')
  for name,change in [('negative',lambda r:r['field']['sampling'].update(source_begin=-1)),('out-of-bounds',lambda r:r['field']['sampling'].update(source_end=len(raw)+1)),('wrong-span',lambda r:r['field']['sampling'].update(source_begin=s['source_begin']+1)),('wrong-hash',lambda r:r['field']['sampling'].update(source_file_sha256='0'*64))]:
   altered=copy.deepcopy(record);change(altered)
   try:fields.validate(altered,out/'log/symeval.json',manifest)
   except ValueError as exc:check(True,name+' refuses: '+str(exc))
   else:check(False,name+' unexpectedly accepted')
 (out/'summary.json').write_text(json.dumps({'checks':checks,'passed':len(checks),'source':'T17 original Coral specialized packing corpus; only test comment prefix added','native_sha256':fields.digest((ROOT/'build/veval').read_bytes()),'reader_sha256':fields.digest((ROOT/'scripts/symeval_fields.py').read_bytes())},indent=2)+'\n');return 0
if __name__=='__main__':raise SystemExit(main())
