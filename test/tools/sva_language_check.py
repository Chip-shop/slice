#!/usr/bin/env python3
"""Native compilation and solver cross-checks for SVA functions and locals.

TEST ONLY. Expected values come from arithmetic/launch semantics, independently
of the generated monitor. No benchmark requirement is changed by this suite.
"""
import sys
import argparse
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import tempfile

JOB_MEMORY = ["--no-memory-limit"] if sys.platform == "darwin" else ["--memory", "4"]

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--build', required=True)
    ap.add_argument('--out', required=True)
    args = ap.parse_args()
    build, out = Path(args.build).resolve(), Path(args.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='run-', dir=out))
    env = dict(os.environ)
    env['PATH'] = str(Path.home()/'.local/oss-cad-suite/bin')+':'+env['PATH']
    env['CONSFLOW_BUILD_DIR'] = str(build)
    yosys = shutil.which('yosys', path=env['PATH'])
    assert yosys, 'yosys is required'
    count = 0

    def run(argv, where, ok=True, timeout=60):
        p = subprocess.run(list(map(str, argv)), text=True, capture_output=True,
                           cwd=ROOT, env=env, timeout=timeout)
        (where/'command.log').write_text(p.stdout+p.stderr)
        assert (p.returncode == 0) == ok, (argv, p.stdout[-1000:], p.stderr[-2000:])
        return p

    def compile_case(name, code, top='sample', ok=True):
        path = out/name
        path.mkdir(exist_ok=True)
        source = path/'source.sv'
        source.write_text(code)
        p = run([build/'consflow_sva_monitor', source, '--top', top, '--clock', 'clk',
                 '--prefix', 'cf', '--out', path], path, ok=ok)
        return path, p

    def sat(path, ports, wiring, rows, expected):
        nonlocal count
        receipt = dict(line.split('\t', 1) for line in (path/'monitor.tsv').read_text().splitlines()
                       if not line.startswith('generated\t'))
        source = path/'monitor-check.sv'
        source.write_text('module check('+ports+', output ok);\n'+wiring+'\n'+
                          (path/'monitor.v').read_text()+'\nassign ok='+receipt['expr']+';\nendmodule\n')
        command = f'read_verilog -formal -sv {source}; prep -top check; sat -seq {len(rows)}'
        for frame, row in enumerate(rows, 1):
            for signal, value in row.items():
                command += f' -set-at {frame} {signal} {value}'
        command += ' -prove ok 1'
        p = run([yosys, '-p', command], path)
        assert ('no model found: SUCCESS' in p.stdout) == expected, (path, p.stdout[-2500:])
        assert 'no model found: SUCCESS' in p.stdout or 'model found: FAIL' in p.stdout
        count += 1

    ports = 'input clk, rst, req, input [3:0] data, result'
    local = 'property captured; bit [3:0] v; (req,v=data) |=> result==v; endproperty\n'
    bodies = {'local': local+'p: assert property (@(posedge clk) disable iff(rst) captured);',
              'past': 'p: assert property (@(posedge clk) disable iff(rst) req |=> result==$past(data));'}
    rowsets = [
        ([{'req':1,'data':1},{'req':1,'data':2,'result':1},{'result':2}], True),
        ([{'req':1,'data':1},{'req':1,'data':2,'result':3},{'result':2}], False),
        ([{'req':1,'data':1},{'req':1,'data':2,'result':1},{'result':3}], False),
        ([{'req':1,'data':1},{'rst':1},{'result':3}], True),
        ([{'req':1,'data':1},{'rst':1},{'req':1,'data':2},{'result':3}], False)]
    for kind, body in bodies.items():
        for i, (rows, expected) in enumerate(rowsets):
            path, _ = compile_case(f'{kind}-{i}', f'module sample({ports});\n{body}\nendmodule')
            full = [{**dict(rst=0,req=0,data=0,result=0),**row} for row in rows]
            sat(path, ports, '', full, expected)

    extra_ports = 'input clk,req,accept,a,b,stop,input [3:0] data,result'
    extra = [
        ('branches-one', '(req,v=data) ##1 ((a,v=v+1) or (b,v=v+2)) |=> result==v',
         [{'req':1,'data':3},{'a':1},{'result':4}], True),
        ('branches-both', '(req,v=data) ##1 ((a,v=v+1) or (b,v=v+2)) |=> result==v',
         [{'req':1,'data':3},{'a':1,'b':1},{'result':4}], False),
        ('ranged-late', '(req,v=data) ##[1:$] (accept,v=v+data) |=> result==v',
         [{'req':1,'data':3},{},{'accept':1,'data':2},{'result':5}], True),
        ('ranged-second', '(req,v=data) ##[1:$] (accept,v=v+data) |=> result==v',
         [{'req':1,'data':3},{'accept':1,'data':2},{'accept':1,'data':4,'result':5},{'result':5}], False),
        ('until-open', '(req,v=data) |=> (result==v until stop)',
         [{'req':1,'data':3},{'result':3},{'stop':1}], True),
        ('until-bad', '(req,v=data) |=> (result==v until stop)',
         [{'req':1,'data':3},{'result':2},{'stop':1}], False),
        ('slice-signed', 'req |-> ##1 (1,v[1:0]=data[1:0]) ##1 (1,v[3:2]=-1) ##1 result==v',
         [{'req':1},{'data':1},{},{'result':13}], True),
        ('slice-bad', 'req |-> ##1 (1,v[1:0]=data[1:0]) ##1 (1,v[3:2]=-1) ##1 result==v',
         [{'req':1},{'data':1},{},{'result':15}], False),
    ]
    for name, body, rows, expected in extra:
        path, _ = compile_case(name, f'module sample({extra_ports});\nproperty captured; bit [3:0] v; '+
                               body+'; endproperty\np: assert property (@(posedge clk) captured);\nendmodule')
        rows=[{**dict(req=0,accept=0,a=0,b=0,stop=0,data=0,result=0),**row} for row in rows]
        sat(path, extra_ports, '', rows, expected)

    functions = (ROOT/'test/corpora/sva-language/functions.sv').read_text()
    for bad in (False,True):
        path, _ = compile_case(f'functions-{bad}', functions, 'functions')
        sat(path, 'input clk, input [3:0] a,b',
            "wire [3:0] y = a+3*b"+('+1' if bad else '')+';', [{},{}], not bad)
    path,_=compile_case('function-width', '''module sample(input clk,
      input signed [3:0] a,b, input signed [7:0] y);
      function automatic signed [7:0] calc(input signed [3:0] x,z);
        reg signed [3:0] t;
        t=x+z;
        calc=t*3;
      endfunction
      p: assert property (@(posedge clk) y==calc(a,b));
      endmodule''')
    sat(path,'input clk,input signed [3:0] a,b',
        'wire signed [3:0] t=a+b; wire signed [7:0] y=t*3;', [{},{}],True)
    packed='''function automatic [7:0] pack(input [7:0] a);
      for(integer i=0;i<2;i=i+1) pack[i*4+:4]=a[i*4+:4]+4'h1;
      pack[3:0]=a[3:0]+4'h2;
    endfunction'''
    for bad in (False,True):
        path,_=compile_case(f'function-packed-{bad}',
            'module sample(input clk,input [7:0] a,y);'+packed+'\n'+
            'p: assert property (@(posedge clk) y==pack(a)); endmodule')
        sat(path,'input clk,input [7:0] a',
            "wire [3:0] lo=a[3:0]+4'h2, hi=a[7:4]+4'h1; wire [7:0] y={hi,lo}"+
            (" ^ 8'h01" if bad else '')+';', [{},{}],not bad)
    for name,body in [('partial', 'pack[3:0]=a[3:0];'),
                      ('read-before-write', 'pack[3:0]=pack[3:0]+1; pack[7:4]=a[7:4];')]:
        _,p=compile_case('function-packed-'+name,
            'module sample(input clk,input [7:0] a,y); function automatic [7:0] pack(input [7:0] a);'+
            body+' endfunction p: assert property (@(posedge clk) y==pack(a)); endmodule',ok=False)
        assert 'uninitialized' in p.stderr,p.stderr
        count += 1
    negatives = {
        'global': 'function automatic bit named(input bit x); named=x ^ req; endfunction',
        'static': 'function bit named(input bit x); named=x; endfunction',
        'static-local': 'function automatic bit named(input bit x); static bit y; y=x; named=y; endfunction',
        'loop': 'function automatic bit named(input bit x); bit y; y=0; for(integer i=0;i<x;i=i+1) y=~y; named=y; endfunction',
        'output': 'function automatic bit named(input bit x, output bit y); y=x; named=x; endfunction',
        'history': 'function automatic bit named(input bit x); named=$past(x); endfunction',
    }
    for name, fn in negatives.items():
        call = 'named(req, result)' if name=='output' else 'named(req)'
        _, p = compile_case('refuse-'+name, 'module sample(input clk,req,result);\n'+fn+
                            '\np: assert property (@(posedge clk) '+call+');\nendmodule', ok=False)
        assert 'named' in p.stderr, (name,p.stderr)
        count += 1

    for name, body, kind in [
        ('local-history', '(req,v=data) |=> result==$past(v)', 'assert'),
        ('local-assume', '(req,v=data) |=> result==v', 'assume'),
        ('local-consequent-range', '(req,v=data) |=> ##[1:$] result==v', 'assert'),
    ]:
        _, p = compile_case('refuse-'+name, f'module sample({ports});\n'
                           'property captured; bit [3:0] v; '+body+'; endproperty\n'
                           'p: '+kind+' property (@(posedge clk) captured); endmodule', ok=False)
        assert 'local' in p.stderr.lower() or 'universal failure' in p.stderr.lower(), p.stderr
        count += 1

    _, p = compile_case('refuse-nested-initializer', f'module sample({ports});\n'
                       'sequence inner; bit [3:0] v=data; req ##1 result==v; endsequence\n'
                       'p: assert property (@(posedge clk) req |=> inner); endmodule', ok=False)
    assert 'initializer in a nested' in p.stderr, p.stderr
    count += 1

    # A captured property must travel through real bindings, be printed as
    # standard SVA, and reach the same native runtime used by measurements.
    for label, bad, shadow in [('good',False,False),('bad',True,False),('shadow',False,True),
                               ('qualified-good',False,False),('qualified-bad',True,False)]:
        path=out/f'transport-{label}'; path.mkdir(exist_ok=True)
        rtl=path/'rtl.sv'
        rtl.write_text('module leaf(input clk,req,input [3:0] data,output reg [3:0] result);\n'
                       'always @(posedge clk) if(req) result <= data'+(" ^ 4'h1" if bad else '')+';\nendmodule\n'
                       'module mid(input clk,rst,req,input [3:0] data,output [3:0] result);\n'
                       'leaf u_leaf(.clk(clk),.req(req),.data(data),.result(result));\nendmodule\n')
        spec=path/'spec.sv'
        source_body=bodies['local'] if not shadow else (
            'property captured; bit [3:0] result; (req,result=data) |=> u_dut.result==result; endproperty\n'
            'p: assert property (@(posedge clk) disable iff(rst) captured);')
        if label.startswith('qualified-'):
            # PLENA's named properties read u_dut interface members which
            # do not also exist as bare names in the wrapper's scope.
            source_body=('property captured; bit [3:0] v; '
                         '(u_dut.req,v=u_dut.data[3:0]) |=> u_dut.result==v; endproperty\n'
                         'p: assert property (@(posedge clk) disable iff(rst) captured);')
            spec.write_text('module sample(input clk,rst,request,input [3:0] payload,output [3:0] observed);\n'
                            'mid u_dut(.clk(clk),.rst(rst),.req(request),.data(payload),.result(observed));\n'
                            +source_body+'\nendmodule\n')
        else:
            spec.write_text('module sample(input clk,rst,req,input [3:0] data,output [3:0] result);\n'
                            'mid u_dut(.clk(clk),.rst(rst),.req(req),.data(data),.result(result));\n'+source_body+'\nendmodule\n')
        run([build/'veval','transport',spec,rtl,'--top','sample','--out',path/'products','--log',path/'log'],path)
        products=list((path/'products').glob('*_spec.sv'))
        assert products and any('property __cf_rule_' in p.read_text() for p in products)
        assert any('abort-dropped' in p.read_text() for p in products)
        run([build/'consflow_jobs','--out',path/'products','--log',path/'log','--jobs',path/'jobs',
             '--design',rtl,'--timeout','20',*JOB_MEMORY],path)
        jobs=json.loads((path/'jobs/index.json').read_text())['jobs']
        job=next(row for row in jobs if row['instance']=='sample.u_dut.u_leaf' and row['label']=='p')
        p=run([build/'consflow_engine','run','--job',path/'jobs'/job['file'],'--out',path/'solve'],path)
        result=json.loads(Path(p.stdout.strip().splitlines()[-1].split(' ',1)[1]).read_text())
        assert result['verdict']==('refuted' if bad else 'proved'),result
        assert 'bit [3:0]' in result['target']['sentence'], result['target']
        count+=1
        rootjob=next(row for row in jobs if row['instance']=='sample.u_dut' and row['label']=='p')
        jobfile=path/'jobs'/rootjob['file']
        rootdata=json.loads(jobfile.read_text())
        product=next(row['path'] for row in rootdata['inputs'] if row['role']=='product')
        run([build/'consflow_root_readback','--job',jobfile,'--product',product,'--out',path/'readback.sqlite'],path)
        with sqlite3.connect(path/'readback.sqlite') as db:
            rows=db.execute('select checked,reason from root_readback').fetchall()
        assert rows and all(row[0]==1 for row in rows),rows
        count+=1

    qualified=(ROOT/'test/corpora/sva-language/qualified_name.sv').read_text()
    for missing in (False,True):
        path=out/('qualified-missing' if missing else 'qualified-until')
        path.mkdir()
        source=path/'source.sv'
        source.write_text(qualified.replace('u_dut.inner_addr', 'u_dut.missing_member')
                          if missing else qualified)
        result=run([build/'veval','automaton',source,'--top','spec'],path,ok=not missing)
        if missing: assert 'missing_member' in result.stderr,result.stderr
        else: assert '1 converted, 0 not converted' in result.stdout,result.stdout[-1000:]
        count += 1

    # Function calls must also survive real port transport and typed source
    # comparison. The hardware reference retains the four-bit temporary;
    # the generated assertion contains only the expanded expression.
    for bad in (False, True):
        path=out/f'function-transport-{bad}'; path.mkdir(exist_ok=True)
        rtl=path/'rtl.sv'; spec=path/'spec.sv'
        rtl.write_text('module leaf(input clk,input signed [3:0] a,b,output signed [7:0] y);\n'
                       'wire signed [3:0] t=a+b; assign y=t*3'+('+1' if bad else '')+'; endmodule\n'
                       'module mid(input clk,input signed [3:0] a,b,output signed [7:0] y);\n'
                       'leaf u_leaf(.*); endmodule\n')
        spec.write_text('module sample(input clk,input signed [3:0] a,b,output signed [7:0] y);\n'
                        'mid u_dut(.*);\nfunction automatic signed [7:0] calc(input signed [3:0] x,z);\n'
                        'reg signed [3:0] t; t=x+z; calc=t*3; endfunction\n'
                        'p: assert property (@(posedge clk) y==calc(a,b)); endmodule\n')
        run([build/'veval','transport',spec,rtl,'--top','sample','--out',path/'products','--log',path/'log'],path)
        run([build/'consflow_jobs','--out',path/'products','--log',path/'log','--jobs',path/'jobs',
             '--design',rtl,'--timeout','20',*JOB_MEMORY],path)
        jobs=json.loads((path/'jobs/index.json').read_text())['jobs']
        job=next(row for row in jobs if row['instance']=='sample.u_dut.u_leaf' and row['label']=='p')
        p=run([build/'consflow_engine','run','--job',path/'jobs'/job['file'],'--out',path/'solve'],path)
        result=json.loads(Path(p.stdout.strip().splitlines()[-1].split(' ',1)[1]).read_text())
        assert result['verdict']==('refuted' if bad else 'proved'),result
        count+=1
        job=next(row for row in jobs if row['instance']=='sample.u_dut' and row['label']=='p')
        jobfile=path/'jobs'/job['file']; data=json.loads(jobfile.read_text())
        product=next(row['path'] for row in data['inputs'] if row['role']=='product')
        run([build/'consflow_root_readback','--job',jobfile,'--product',product,'--out',path/'readback.sqlite'],path)
        with sqlite3.connect(path/'readback.sqlite') as db:
            rows=db.execute('select checked,reason from root_readback').fetchall()
        assert rows and all(row[0]==1 for row in rows),rows
        count+=1
    # A loop with reused prefixes exceeds the compact-function threshold.
    # Yosys interprets the original function in the RTL; ConsFlow independently
    # expands it and prints a shared function for the transported assertion.
    compact_fn = '''function automatic [7:0] step(input [7:0] t,input bit b);
      if(b) return (t+3) ^ (t<<1);
      return (t-1) ^ (t>>1);
      endfunction
      function automatic [7:0] calc(input [7:0] a,b);
      reg [7:0] t; t=a;
      for(integer i=0;i<8;i=i+1) begin
        t=step(t,b[i]);
      end
      calc=t; endfunction\n'''
    compact_rtl_fn = compact_fn.replace('if(b) return (t+3) ^ (t<<1);',
        'if(b) step=(t+3) ^ (t<<1); else').replace(
        'return (t-1) ^ (t>>1);', 'step=(t-1) ^ (t>>1);')
    for bad in (False, True):
        path=out/f'compact-transport-{bad}'; path.mkdir(exist_ok=True)
        rtl=path/'rtl.sv'; spec=path/'spec.sv'
        rtl.write_text('module leaf(input clk,input [7:0] a,b,output [7:0] y);\n'+
                       compact_rtl_fn+'assign y=calc(a,b)'+('+1' if bad else '')+'; endmodule\n'+
                       'module mid(input clk,input [7:0] a,b,output [7:0] y); leaf u_leaf(.*); endmodule\n')
        spec.write_text('module sample(input clk,input [7:0] a,b,output [7:0] y); mid u_dut(.*);\n'+
                        compact_fn+'p: assert property (@(posedge clk) y==calc(a,b)); endmodule\n')
        run([build/'veval','transport',spec,rtl,'--top','sample','--out',path/'products','--log',path/'log'],path)
        products=list((path/'products').glob('*_spec.sv'))
        assert products and any('function automatic' in p.read_text() for p in products)
        run([build/'consflow_jobs','--out',path/'products','--log',path/'log','--jobs',path/'jobs',
             '--design',rtl,'--timeout','30',*JOB_MEMORY],path)
        jobs=json.loads((path/'jobs/index.json').read_text())['jobs']
        job=next(row for row in jobs if row['instance']=='sample.u_dut.u_leaf' and row['label']=='p')
        p=run([build/'consflow_engine','run','--job',path/'jobs'/job['file'],'--out',path/'solve'],path)
        result=json.loads(Path(p.stdout.strip().splitlines()[-1].split(' ',1)[1]).read_text())
        assert result['verdict']==('refuted' if bad else 'proved'),result
        count+=1
        job=next(row for row in jobs if row['instance']=='sample.u_dut' and row['label']=='p')
        jobfile=path/'jobs'/job['file']; data=json.loads(jobfile.read_text())
        product=next(row['path'] for row in data['inputs'] if row['role']=='product')
        run([build/'consflow_root_readback','--job',jobfile,'--product',product,'--out',path/'readback.sqlite'],path)
        with sqlite3.connect(path/'readback.sqlite') as db:
            rows=db.execute('select checked,reason from root_readback').fetchall()
        assert rows and all(row[0]==1 for row in rows),rows
        count+=1

    # Real FP12 reference functions (frozen PLENA specification, unchanged).
    # Icarus independently interprets the original functions. The compiled
    # monitor must accept their outputs, including early returns and nested
    # helper calls. This tests the compiler, not numerical correctness of RTL.
    iverilog=shutil.which('iverilog',path=env['PATH'])
    vvp=shutil.which('vvp',path=env['PATH'])
    assert iverilog and vvp, 'Icarus Verilog is required for the FP12 differential check'
    fp=(ROOT/'test/corpora/sva-language/fp12_reference.svh').read_text()
    # The real vector rule nests a delayed implication under until_with.
    # Normalization produces ID_implies; inventory printing must visit the
    # compact function renderer instead of expanding its entire irep DAG.
    path=out/'fp12-property-description'; path.mkdir(exist_ok=True)
    source=path/'source.sv'
    source.write_text('module sample(input clk,rst,req,enable,stop,input [95:0] a,b,y);\n'+fp+
        '\np: assert property (@(posedge clk) disable iff(rst) req |=> '
        '((enable |-> ##8 y==fp12_vector_reference(1,$past(a,8),$past(b,8))) '
        'until_with stop)); endmodule\n')
    p=run([build/'veval','automaton',source,'--top','sample'],path,ok=False)
    assert len(p.stdout)+len(p.stderr)<1024*1024, 'property description expanded its function DAG'
    assert 'DISABLE-IFF-WINDOW' in p.stdout+p.stderr, 'the unsupported window must still be refused'
    count+=1
    numerical_cases=[(12,12,'fp12_op_reference',op) for op in range(1,8)]
    numerical_cases += [(96,96,'fp12_vector_reference',op) for op in (1,3,9)]
    numerical_cases += [(96,12,'fp12_reduce_reference',op) for op in (1,2)]
    for width,result_width,reference,op in numerical_cases:
        call=f'{reference}({op},'+('{a,b[11:0]}' if reference=='fp12_reduce_reference' else 'a,b')+')'
        random_value='$urandom' if width==12 else '{$urandom,$urandom,$urandom}'
        path,_=compile_case(f'{reference}-{op}', f'module sample(input clk,input [{width-1}:0] a,b,input [{result_width-1}:0] y);\n'+fp+
            f'\np: assert property (@(posedge clk) y=={call}); endmodule\n')
        assert (path/'monitor.v').stat().st_size < 4*1024*1024, 'FP12 output expanded into an expression tree'
        testbench=path/'compare.sv'
        testbench.write_text(f'module test; reg clk; reg [{width-1}:0] a,b; reg [{result_width-1}:0] y; integer i;\n'+fp+'\n'+
            (path/'monitor.v').read_text()+f'''
initial begin
 clk=0; a=0; b=0; y={call};
 for(i=0;i<512;i=i+1) begin
   #1; clk=0;
   a=i<128 ? (i*31) : {random_value}; b=i<128 ? (a ^ 12'h800) : {random_value};
   y={call};
   #1; clk=1; #1;
   if(cf_ok !== 1'b1) begin $display("FP12 compiler mismatch op={op} a=%h b=%h y=%h",a,b,y); $fatal(1); end
 end
 $display("512 FP12 evaluations agree"); $finish;
end
endmodule
''')
        run([iverilog,'-g2012','-s','test','-o',path/'compare.vvp',testbench],path)
        p=run([vvp,path/'compare.vvp'],path)
        assert '512 FP12 evaluations agree' in p.stdout,p.stdout
        count+=1
    print(f'{count} SVA language native checks passed')


if __name__ == '__main__': main()
