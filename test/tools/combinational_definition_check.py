#!/usr/bin/env python3
"""Proof-transfer regressions against the original, unlowered top property.

The Top oracle goes straight to SBY/Yosys, bypassing Veval lowering and its
monitor compiler. The one delayed property has a hand-written $past encoding.
These known-answer examples test the paper's implication, not its converse.
"""
import json
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[2]
VEVAL = Path(os.environ.get('VEVAL', ROOT / 'build/veval')).resolve()
BUILD = VEVAL.parent
ENV = dict(os.environ, CONSFLOW_BUILD_DIR=str(BUILD))
ENV['PATH'] = str(Path.home()/'.local/oss-cad-suite/bin') + ':' + ENV['PATH']


def run(args, directory, codes=(0,)):
    done = subprocess.run(list(map(str, args)), cwd=ROOT, env=ENV,
                          capture_output=True, text=True, timeout=60)
    with (directory / 'command.log').open('a') as log:
        log.write(done.stdout + done.stderr)
    assert done.returncode in codes, (args, done.stdout[-2000:], done.stderr[-2000:])
    return done.stdout


def arithmetic_cases():
    for name, width, signed, calculation, expected in [
            ('add', 4, '', "a + 4'd1", 'proved'),
            ('bad-add', 4, '', "a + 4'd2", 'refuted'),
            ('truncated', 8, '', "a + 8'd1", 'proved'),
            ('bad-truncated', 8, '', "a + 8'd2", 'refuted'),
            ('signed', 8, 'signed', "a + 8'sd1", 'proved'),
            ('assumption', 4, '', "a + 4'd1", 'proved'),
            ('bad-assumption', 4, '', "a + 4'd2", 'refuted'),
            ('partial', 8, '', '0', 'proved'),
            ('bad-partial', 8, '', '1', 'refuted'),
            ('temporal', 4, '', "a + 4'd1", 'proved'),
            ('bad-temporal', 4, '', "a + 4'd2", 'refuted'),
        ]:
            literal = "8'sd1" if signed else f"{width}'d1"
            text = f'''
module c(input {signed} [{width-1}:0] a, output [3:0] o);
  assign o = {calculation};
endmodule
module m(input {signed} [{width-1}:0] x, output [3:0] y,o);
  assign y=x+{literal}; c u_c(x,o);
endmodule
module spec(input {signed} [{width-1}:0] x, output [3:0] y,o);
  m u_dut(x,y,o); p: assert property(y==o);
endmodule
'''
            if name.endswith('assumption'):
                text = text.replace('p: assert property(y==o);',
                    "env: assume property(y==4'd0); p: assert property(o==4'd0);")
            if name.endswith('partial'):
                text = f'''
module c(input [7:0] a,b, input sel, output reg [3:0] o);
  wire [7:0] sum=a+b;
  always_comb begin o=4'd0; if(sel) o[1:0]=sum[1:0] ^ 2'd{calculation}; end
endmodule
module m(input [7:0] x,z, input sel, output reg [3:0] y, output [3:0] o);
  wire [7:0] sum=x+z;
  always_comb begin y=4'd0; if(sel) y[1:0]=sum[1:0]; end
  c u_c(x,z,sel,o);
endmodule
module spec(input [7:0] x,z, input sel, output [3:0] y,o);
  m u_dut(x,z,sel,y,o); p: assert property(y==o);
endmodule
'''
            if name.endswith('temporal'):
                text = f'''
module c(input clk, input [3:0] a, output reg [3:0] o);
  always @(posedge clk) o <= {calculation};
endmodule
module m(input clk, input [3:0] x, output [3:0] y,o);
  assign y=x+4'd1; c u_c(clk,x,o);
endmodule
module spec(input clk, input [3:0] x, output [3:0] y,o);
  m u_dut(clk,x,y,o); p: assert property(@(posedge clk) 1'b1 |=> o==$past(y));
endmodule
'''
            yield name, text, expected, expected, 'spec.u_dut.u_c'


def boundary_cases():
    # The paper's shared-driver figure, including its range assumption.
    yield 'figure4-doubler', '''
module c(input [3:0] a,b, output [3:0] o); assign o=a+b; endmodule
module m(input [3:0] x, output [3:0] y); c u_c(x,x,y); endmodule
module spec(input [3:0] x, output [3:0] y);
  m u_dut(x,y);
  env: assume property(x<4'd8);
  p: assert property(y[0]==1'b0);
endmodule
''', 'refuted', 'proved', 'spec.u_dut.u_c'

    # Both range copies are necessary for the local proof. Temporal copies
    # must be compiled as separate assumptions, not share monitor memory.
    for temporal in (False, True):
        for bad in (False, True):
            guard = "@(posedge clk) 1'b1 |=> " if temporal else ''
            yield f'assumption-fanout-{temporal}-{bad}', f'''
module c(input clk, input [3:0] a,b, output [1:0] o);
  assign o={{a[3],b[3]}} ^ 2'd{int(bad)};
endmodule
module m(input clk, input [3:0] x, output [1:0] y); c u_c(clk,x,x,y); endmodule
module spec(input clk, input [3:0] x, output [1:0] y);
  m u_dut(clk,x,y);
  env: assume property({guard}x<4'd8);
  p: assert property({guard}y==2'd0);
endmodule
''', 'refuted' if bad else 'proved', 'refuted' if bad else 'proved', 'spec.u_dut.u_c'

    # The two local inputs may trigger at different times. Copying an
    # assumption must neither share their histories nor equate the inputs.
    yield 'assumption-fanout-independent-history', '''
module c(input clk, input [3:0] a,b, output [1:0] o); assign o={a[3],b[3]}; endmodule
module m(input clk, input [3:0] x, output [1:0] y); c u_c(clk,x,x,y); endmodule
module spec(input clk, input [3:0] x, output [1:0] y);
  m u_dut(clk,x,y);
  env: assume property(@(posedge clk) x[0] |=> x<4'd8);
  p: assert property(@(posedge clk) x[0] |=> y==2'd0);
endmodule
''', 'refuted', 'proved', 'spec.u_dut.u_c'

    for bad in (False, True):
        # Registers and child outputs are free symbols of the parent's map.
        # They can be carried as values without expanding their producers.
        for kind in ('register-input', 'sibling-output-input'):
            producer = ('reg [3:0] r; always @(posedge clk) r<=x;' if kind == 'register-input' else
                        'wire [3:0] r; producer u_other(x,r);')
            yield kind + ('-bad' if bad else ''), f'''
module producer(input [3:0] a, output [3:0] o); assign o=a^4'd3; endmodule
module c(input [3:0] a, output [3:0] o); assign o=a+4'd{2 if bad else 1}; endmodule
module m(input clk, input [3:0] x, output [3:0] y,o);
  {producer}
  assign y=r+4'd1; c u_c(r,o);
endmodule
module spec(input clk, input [3:0] x, output [3:0] y,o);
  m u_dut(clk,x,y,o); p: assert property(y==o);
endmodule
''', 'refuted' if bad else 'proved', 'refuted' if bad else 'proved', 'spec.u_dut.u_c'
    # A second hierarchy edge must retain the same arithmetic requirement.
    for bad in (False, True):
        yield 'multi-hop-' + str(bad), f'''
module c(input [3:0] a, output [3:0] o); assign o=a+4'd{2 if bad else 1}; endmodule
module middle(input [3:0] x, output [3:0] o); c u_c(x,o); endmodule
module m(input [3:0] x, output [3:0] y,o);
  wire [3:0] twice=x<<1;
  assign y=twice+4'd1; middle u_mid(twice,o);
endmodule
module spec(input [3:0] x, output [3:0] y,o);
  m u_dut(x,y,o); p: assert property(y==o);
endmodule
''', 'refuted' if bad else 'proved', 'refuted' if bad else 'proved', 'spec.u_dut.u_mid.u_c'

    # Figure 4 / the soundness theorem: cutting an implementation relation
    # enlarges the child's environment, so a child CE need not be a Top CE.
    yield 'missing-parent-relation', '''
module c(input [3:0] a,b, output [3:0] o); assign o=a^b; endmodule
module m(input [3:0] x, output [3:0] o); c u_c(x,x,o); endmodule
module spec(input [3:0] x, output [3:0] o);
  m u_dut(x,o); p: assert property(o==4'd0);
endmodule
''', 'refuted', 'proved', 'spec.u_dut.u_c'

    # An assumption that mentions an unavailable observation cannot be used
    # as a stronger, invented child environment. Its absence is conservative.
    yield 'missing-source-assumption', '''
module c(input [3:0] a, output [3:0] o); assign o=4'd1; endmodule
module m(input [3:0] x, input enable, output [3:0] y,o);
  assign y=x+4'd1; c u_c(x,o);
endmodule
module spec(input [3:0] x, input enable, output [3:0] y,o);
  m u_dut(x,enable,y,o);
  env: assume property(enable && x==4'd0);
  p: assert property(y==o);
endmodule
''', 'refuted', 'proved', 'spec.u_dut.u_c'

    # Reset is not a child port. Removing disable iff strengthens only the
    # assertion; the source reset state must not be silently assumed locally.
    for good in (False, True):
        yield 'missing-abort-' + str(good), f'''
module c(input clk, input [3:0] a, output [3:0] o);
  assign o={"4'd0" if good else "a"};
endmodule
module m(input clk,rst, input [3:0] x, output [3:0] o); c u_c(clk,x,o); endmodule
module spec(input clk,rst, input [3:0] x, output [3:0] o);
  m u_dut(clk,rst,x,o);
  env: assume property(@(posedge clk) rst || x==4'd0);
  p: assert property(@(posedge clk) disable iff(rst) o==4'd0);
endmodule
''', 'proved' if good else 'refuted', 'proved', 'spec.u_dut.u_c'


def operator_cases():
    # Independent small examples of the expression families implemented by
    # Consflow's evaluator, written here without importing its source code.
    bodies = [
        ('subtract', '', "assign r=a-(b-4'd1);"),
        ('multiply', '', "assign r=a*b+8'd3;"),
        ('divide-modulo', '', "assign r=(b!=0) ? (a/b)*b+(a%b) : 8'd0;"),
        ('signed-shift', 'signed', "assign r=($signed(a) >>> 1)+$signed(b);"),
        ('logic-precedence', '', 'wire t=(a==0 || b==1); assign r=t && sel;'),
        ('bitwise', '', 'assign r=(~(a | b) ^ (a & b)) + (a ~^ b);'),
        ('reductions', '', 'assign r={2\'b00, &a, ~&a, |b, ~|b, ^a, ~^b};'),
        ('concat-repeat', '', "wire [7:0] joined={a,b}; assign r={2{joined[5:2]}};"),
        ('priority', '', "always_comb begin r=a+8'd1; if(sel) r=b+8'd2; if(a==3) r=8'd7; end"),
        ('case', '', "always_comb case(a[1:0]) 0:r=b+8'd1; 1:r=b-8'd1; default:r=a+b; endcase"),
        ('static-loop', '', "integer i; always_comb begin r=0; for(i=0;i<4;i=i+1) r[i]=a[i]^b[3-i]; end"),
        ('pure-function', '', "function automatic [7:0] f(input [3:0] v); begin f={v,4'b0000}+v; end endfunction assign r=f(a);"),
        ('packed-field-alias', '', "typedef struct packed {logic [7:0] hi,lo;} pair_t; pair_t t; assign t.hi=a+8'd1; assign t.lo=b; assign r=t.hi;"),
        ('packed-field', '', "typedef struct packed {logic [3:0] hi,lo;} pair_t; pair_t t; assign t.hi=a+b; assign t.lo=a^b; assign r={t.lo,t.hi};"),
        # Boundary values include signed overflow, -8/-1, negative remainders,
        # shifts at/beyond the word width, and conditional signedness changes.
        ('signed-product-truncation', 'signed', "wire signed [3:0] low=a*b; assign r={{4{low[3]}},low};"),
        ('signed-divide-remainder', 'signed', "wire signed [3:0] q=(b==0)?4'sd0:a/b; wire signed [3:0] rem=(b==0)?4'sd0:a%b; assign r={q,rem};"),
        ('signed-comparisons', 'signed', "assign r={2'b00,a<b,a<=b,a>b,a>=b,a==b,a!=b};"),
        ('shift-width-boundary', '', "wire [7:0] wide={a,4'b0011}; assign r=(wide << b) ^ (wide >> b);"),
        ('mixed-sign-conditional', '', "wire signed [7:0] extended={{4{a[3]}},a}; wire [7:0] unsigned_value={4'b0,b}; assign r=sel ? -extended : unsigned_value;"),
        ('nested-packed-fields', '', "typedef struct packed {logic [3:0] sum,mask;} lane_t; typedef struct packed {lane_t lane; logic [3:0] pad;} packet_t; packet_t t; assign t.lane.sum=a+b; assign t.lane.mask=a^b; assign t.pad=0; assign r={t.lane.mask,t.lane.sum};"),
    ]
    for name, signed, body in bodies:
        for bad in (False, True):
            yield 'operator-' + name + ('-bad' if bad else ''), f'''
module c(input {signed} [3:0] a,b, input sel, output [7:0] o);
  logic [7:0] r; {body}
  assign o=r ^ 8'd{int(bad)};
endmodule
module m(input {signed} [3:0] a,b, input sel, output [7:0] y,o);
  logic [7:0] r; {body}
  assign y=r; c u_c(a,b,sel,o);
endmodule
module spec(input {signed} [3:0] a,b, input sel, output [7:0] y,o);
  m u_dut(a,b,sel,y,o); p: assert property(y==o);
endmodule
''', 'refuted' if bad else 'proved', 'refuted' if bad else 'proved', 'spec.u_dut.u_c'


def check_top(directory, text, expected):
    # Yosys accepts the untimed assert/assume forms directly. Translate the
    # two sampled forms by hand, without using any generated local property.
    oracle = text.replace(
        "p: assert property(@(posedge clk) 1'b1 |=> o==$past(y));",
        "reg past_valid=0; always @(posedge clk) begin past_valid<=1; "
        "if(past_valid) assert(o==$past(y)); end")
    oracle = oracle.replace(
        "env: assume property(@(posedge clk) rst || x==4'd0);",
        "always @(posedge clk) assume(rst || x==4'd0);").replace(
        "p: assert property(@(posedge clk) disable iff(rst) o==4'd0);",
        "always @(posedge clk) if(!rst) assert(o==4'd0);")
    oracle = oracle.replace(
        "env: assume property(@(posedge clk) 1'b1 |=> x<4'd8);",
        "reg past_valid=0; always @(posedge clk) begin past_valid<=1; "
        "if(past_valid) assume(x<4'd8); end").replace(
        "p: assert property(@(posedge clk) 1'b1 |=> y==2'd0);",
        "always @(posedge clk) if(past_valid) assert(y==2'd0);")
    oracle = oracle.replace(
        "env: assume property(@(posedge clk) x[0] |=> x<4'd8);",
        "reg past_valid=0; always @(posedge clk) begin past_valid<=1; "
        "if(past_valid && $past(x[0])) assume(x<4'd8); end").replace(
        "p: assert property(@(posedge clk) x[0] |=> y==2'd0);",
        "always @(posedge clk) if(past_valid && $past(x[0])) assert(y==2'd0);")
    (directory/'original-top.sv').write_text(oracle)
    task = directory/'original-top.sby'
    task.write_text('[options]\nmode prove\ndepth 5\ntimeout 30\n'
                    '[engines]\nsmtbmc boolector\n'
                    '[script]\nread_verilog -formal -sv original-top.sv\nprep -top spec\n'
                    f'[files]\noriginal-top.sv {directory/"original-top.sv"}\n')
    run(['sby', '-f', '-d', directory/'top', task], directory, codes=(0, 2))
    status = (directory/'top/status').read_text().strip().split()[0]
    assert status == {'proved': 'PASS', 'refuted': 'FAIL'}[expected], (directory, status, expected)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--case', action='append', default=[])
    selected = parser.parse_args().case
    for tool in ('sby', 'yosys', 'boolector'):
        assert shutil.which(tool, path=ENV['PATH']), f'{tool} is required'
    with tempfile.TemporaryDirectory(prefix='proof-transfer-', dir=ROOT/'experiment') as tmp:
        root = Path(tmp)
        count = 0
        for name, text, expected, top_expected, instance in [*arithmetic_cases(), *boundary_cases(), *operator_cases()]:
            if selected and name not in selected:
                continue
            directory = root / name
            directory.mkdir()
            source = directory / 'source.sv'
            split = text.index('module spec(')
            design = directory / 'design.sv'
            design.write_text(text[:split])
            source.write_text(text[split:])
            run([VEVAL, 'transport', source, design, '--top', 'spec', '--out', directory/'products',
                 '--log', directory/'log', '-j4'], directory)
            run([BUILD/'consflow_jobs', '--out', directory/'products', '--design', design,
                 '--jobs', directory/'jobs', '--instance', instance,
                 '--engine', 'sby', '--method', 'smtbmc', '--solver', 'boolector',
                 '--timeout', '30', '--no-memory-limit'], directory)
            index = json.loads((directory/'jobs/index.json').read_text())
            jobs = [j for j in index['jobs'] if j['label'] == 'p' and j['instance'] == instance]
            assert len(jobs) == 1, index
            if name == 'figure4-doubler' or name.startswith('assumption-fanout-'):
                job = json.loads((directory/'jobs'/jobs[0]['file']).read_text())
                premises = [p for p in job['premises'] if p.get('source_entry') == 'spec.env']
                assert len(premises) == 2, (name, job['premises'])
                assert {p['label'] for p in premises} == {'env', 'env_'}, premises
                assert any('a <' in p['text'] for p in premises), premises
                assert any('b <' in p['text'] for p in premises), premises
            if name == 'assumption-fanout-False-False':
                run([VEVAL, 'transport', source, design, '--top', 'spec',
                     '--out', directory/'isolated-products', '--log', directory/'isolated-log',
                     '--environment-profile', 'isolation'], directory)
                product = (directory/'isolated-products/c_spec.sv').read_text()
                assert 'assume property' not in product, 'isolation retained an assumption copy'
                assert product.count('omitted environment assumption from: spec.env') == 2, product
            output = run([BUILD/'consflow_engine', 'run', '--job', directory/'jobs'/jobs[0]['file'],
                          '--out', directory/'check', '--db', directory/'results.sqlite'], directory)
            result_file = Path(output.strip().splitlines()[-1].split(' ', 1)[1])
            result = json.loads(result_file.read_text())
            if result['outcome'] != 'completed' or result['verdict'] != expected:
                logs = '\n'.join(p.read_text(errors='replace')[-2500:] for p in
                                 Path(result['attempt_dir']).glob('engine/*.stdout'))
                raise AssertionError((name, result['outcome'], result['verdict'], result.get('reason'), logs))
            if expected == 'proved':
                assert result['evidence']['method_token'] in ('temporal-induction', 'k-induction', 'pdr', 'bdd'), result
            check_top(directory, text, top_expected)
            assert expected != 'proved' or top_expected == 'proved', 'proof-transfer implication violated'
            count += 1
            print(f'PASS {name}: child {expected}; original Top {top_expected}', flush=True)
        assert count, 'no selected cases'
        print(f'{count} proof-transfer pairs passed ({2*count} actual solver runs)', flush=True)


if __name__ == '__main__':
    main()
