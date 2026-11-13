#!/usr/bin/env python3
"""Public-path regressions for partial input ties and sampled function arguments."""
import sys
import argparse
import json
import os
from pathlib import Path
import re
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
    build = Path(args.build).resolve()
    parent = Path(args.out).resolve(); parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix='run-', dir=parent))
    env = dict(os.environ, CONSFLOW_BUILD_DIR=str(build))
    env['PATH'] = str(Path.home()/'.local/oss-cad-suite/bin')+':'+str(Path.home()/'.local/bin')+':'+env['PATH']
    count = 0

    def run(argv, folder, tag, ok=True):
        p = subprocess.run(list(map(str, argv)), cwd=ROOT, env=env,
                           text=True, capture_output=True, timeout=90)
        (folder/(tag+'.log')).write_text(p.stdout+p.stderr)
        assert (p.returncode == 0) == ok, (tag, p.returncode, p.stdout[-1000:], p.stderr[-1500:])
        return p

    def solve(folder, label, expected):
        nonlocal count
        index=json.loads((folder/'jobs/index.json').read_text())['jobs']
        row=next(j for j in index if j['instance']=='sample.u_dut.u_leaf' and j['label']==label)
        proc=run([build/'consflow_engine','run','--job',folder/'jobs'/row['file'],
             '--out',folder/('solve-'+label)], folder, 'solve-'+label)
        result=json.loads(Path(proc.stdout.strip().splitlines()[-1].split(' ',1)[1]).read_text())
        assert result['outcome']=='completed' and result['verdict']==expected, result
        count+=1
        return row

    def prepare(folder, prove=False):
        command=[build/'veval','transport',folder/'spec.sv',folder/'rtl.sv',
                 '--top','sample','--out',folder/'products','--log',folder/'log']
        if prove:
            command+=['--prove','--prove-timeout','10']
            if sys.platform == 'darwin': command+=['--prove-memory','0']
        run(command,folder,'transport')
        run([build/'consflow_jobs','--out',folder/'products','--log',folder/'log',
             '--jobs',folder/'jobs','--design',folder/'rtl.sv','--timeout','30',*JOB_MEMORY],folder,'jobs')

    # Fixed answers for typed wiring: split ranges, replication, signed and
    # unsigned extension, and truncation. No arithmetic facts are inferred.
    wiring=out/'wiring'; wiring.mkdir()
    (wiring/'source.sv').write_text('''module probe #(parameter W=8)(input [W-1:0] v); endmodule
module sample(input [3:0] a, input signed [3:0] s);
probe u_multi(.v({2'b10,a,2'b01}));
probe u_repeat(.v({{2{2'b10}},a}));
probe u_unsigned(.v(a));
probe u_signed(.v(s));
probe u_known_sign(.v($signed({1'b1,a})));
probe #(.W(6)) u_narrow(.v({4'b1010,a}));
probe u_computed(.v(a+s));
endmodule
''')
    run([build/'veval','sigma',wiring/'source.sv','--top','sample','--json'],wiring,'sigma')
    edges=json.loads((wiring/'sigma.log').read_text())['edges']
    expected={'u_multi':[(0,2,1),(6,2,2)],'u_repeat':[(4,4,10)],
              'u_unsigned':[(4,4,0)],'u_signed':[],
              'u_known_sign':[(4,4,15)],'u_narrow':[(4,2,2)]}
    for instance,wanted in expected.items():
        edge=next(e for e in edges if e['instance']=='sample.'+instance)
        facts=[f for b in edge['bindings'] if b['port']=='sample.'+instance+'.v'
               for f in b.get('constant_facts',[])]
        actual=[]
        for fact in facts:
            lhs,rhs=fact['sub']; index=lhs['sub'][1]
            base=10 if index['namedSub']['type']['id']=='integer' else 16
            actual.append((int(index['namedSub']['value']['id'],base),
                           int(lhs['namedSub']['type']['namedSub']['width']['id']),
                           int(rhs['namedSub']['value']['id'],16)))
        assert actual==wanted,(instance,actual,wanted)
        count+=1

    # The high ten bits are wiring, not an authored assumption. A bad low
    # result remains refutable, so extracting the tie does not pin free bits.
    for bad in (False,True):
        folder=out/('tie-bad' if bad else 'tie-good'); folder.mkdir()
        (folder/'rtl.sv').write_text('''module leaf(input clk,input [31:0] imm_value,output [31:0] result);
assign result=imm_value'''+(" ^ 32'b1" if bad else '')+'''; endmodule
module mid(input clk,input [21:0] imm,output [31:0] result);
leaf u_leaf(.clk(clk),.imm_value({10'b0,imm}),.result(result)); endmodule
''')
        (folder/'spec.sv').write_text('''module sample(input clk,input [21:0] imm,output [31:0] result);
mid u_dut(.*);
p: assert property (@(posedge clk) result=={10'b0,imm}); endmodule
''')
        prepare(folder, prove=True)
        product=folder/'products/leaf_spec.sv'; text=product.read_text()
        assert "imm_value[31:22] == 10'b0000000000" in text, text
        assert text.count('sigma_tie_0:')==1 and 'sigma_tie_1:' not in text
        assert ('proof: refuted' if bad else 'proof: proved') in text, text
        count+=2
        row=solve(folder,'p','refuted' if bad else 'proved')
        # Check the same source equality used by the native qualifier, with
        # the original typed sigma and the graph's saved bit-range fact.
        run([build/'veval','sigma',folder/'spec.sv',folder/'rtl.sv','--top','sample','--json'],folder,'sigma')
        sigma=json.loads((folder/'sigma.log').read_text())
        edge=next(e for e in sigma['edges'] if e['instance']=='sample.u_dut.u_leaf')
        binding=next(b for b in edge['bindings'] if b['port'].endswith('.imm_value') and b['direction']=='in')
        assert len(binding['constant_facts'])==1, binding
        count+=1

    # One pure function is shared in the printed expression. History must be
    # outside its body, including mixed current/past values of the same net.
    fn='''function automatic [7:0] calc(input [7:0] a,b);
reg [7:0] t; t=a;
for(integer i=0;i<8;i=i+1) begin
 if(b[i]) t=(t+3) ^ (t<<1); else t=(t-1) ^ (t>>1);
end calc=t; endfunction
'''
    for bad in (False,True):
        folder=out/('past-bad' if bad else 'past-good'); folder.mkdir()
        (folder/'rtl.sv').write_text('''module leaf(input clk,input [7:0] a,b,output [7:0] y,mix,edge_value);
reg [7:0] old_a,old_b; always @(posedge clk) begin old_a<=a; old_b<=b; end
'''+fn+'''
assign y=calc(old_a,old_b)'''+(" ^ 8'b1" if bad else '')+''';
assign mix=calc(old_a,a);
assign edge_value=calc(old_a,{7'b0,b[0]&&!old_b[0]});
endmodule
module mid(input clk,input [7:0] a,b,output [7:0] y,mix,edge_value); leaf u_leaf(.*); endmodule
''')
        (folder/'spec.sv').write_text('''module sample(input clk,input [7:0] a,b,output [7:0] y,mix,edge_value);
mid u_dut(.*);
'''+fn+'''
p: assert property (@(posedge clk) 1'b1 |=> y==calc($past(a),$past(b)));
p_mix: assert property (@(posedge clk) 1'b1 |=> mix==calc($past(a),a));
p_edge: assert property (@(posedge clk) 1'b1 |=> edge_value==calc($past(a),{7'b0,$rose(b[0])}));
endmodule
''')
        prepare(folder)
        product=(folder/'products/leaf_spec.sv').read_text()
        helpers=re.findall(r'function automatic.*?endfunction', product, re.S)
        assert helpers and all('$past' not in f and '$rose' not in f for f in helpers), product
        assert '$past' in product
        count+=1
        solve(folder,'p','refuted' if bad else 'proved')
        if not bad:
            solve(folder,'p_mix','proved'); solve(folder,'p_edge','proved')
        for monitor in (folder/'solve-p').rglob('monitor.v'):
            assert all('$past' not in f for f in re.findall(r'function automatic.*?endfunction',monitor.read_text(),re.S))
    print(f'{count} partial-tie / sampled-function checks passed; {out}')


if __name__=='__main__':
    main()
