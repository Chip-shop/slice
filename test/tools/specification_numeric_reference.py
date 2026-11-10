#!/usr/bin/env python3
"""Check the RVV specification oracle with independent integer arithmetic.

This tests reference equations, not a hardware design or proof result.
Outputs are kept beneath experiment/.
"""
from pathlib import Path
import random
import re
import subprocess

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'experiment/specification-coverage-20261101/reference-check'
OUT.mkdir(parents=True,exist_ok=True)
source=(ROOT/'benchmark/coral-npu/spec/rvvcore_spec.sv').read_text()
functions='\n'.join(re.findall(r'  function automatic.*?  endfunction', source, re.S))
assert functions.count('function automatic')==4


def signed(x,w):
    return x-(1<<w) if x&(1<<(w-1)) else x


def rounded(x,shift,mode):
    if shift==0:return x
    q,r=divmod(x,1<<shift)
    half=1<<(shift-1)
    return q + (r>=half if mode==0 else (r>half or (r==half and q%2==1)) if mode==1
                else False if mode==2 else (r!=0 and q%2==0))


def value(w,op,form,a,b,d,rm):
    mask=(1<<w)-1;s,t=signed(a,w),signed(b,w)
    clip=lambda x:max(-(1<<(w-1)),min((1<<(w-1))-1,x))
    if form in (0,3,4):
        if op==0:r=a+b
        elif op==2:r=a-b
        elif op==3:r=b-a
        elif op==4:r=min(a,b)
        elif op==5:r=min(s,t)
        elif op==6:r=max(a,b)
        elif op==7:r=max(s,t)
        elif op==9:r=a&b
        elif op==10:r=a|b
        elif op==11:r=a^b
        elif op==32:r=min(mask,a+b)
        elif op==33:r=clip(s+t)
        elif op==34:r=max(0,a-b)
        elif op==35:r=clip(s-t)
        elif op==37:r=a<<(b%(w))
        elif op==39:r=clip(rounded(s*t,w-1,rm))
        elif op==40:r=a>>(b%w)
        elif op==41:r=s>>(b%w)
        elif op==42:r=rounded(a,b%w,rm)
        elif op==43:r=rounded(s,b%w,rm)
        else:raise ValueError(op)
    else:
        if op==8:r=rounded(a+b,1,rm)
        elif op==9:r=rounded(s+t,1,rm)
        elif op==10:r=rounded(a-b,1,rm)
        elif op==11:r=rounded(s-t,1,rm)
        elif op==32:r=mask if b==0 else a//b
        elif op==33:r=mask if b==0 else (abs(s)//abs(t))*(-1 if (s<0)!=(t<0) else 1)
        elif op==34:r=a if b==0 else a%b
        elif op==35:r=a if b==0 else s-((abs(s)//abs(t))*(-1 if (s<0)!=(t<0) else 1))*t
        elif op==36:r=(a*b)>>w
        elif op==37:r=a*b
        elif op==38:r=(s*b)>>w
        elif op==39:r=(s*t)>>w
        elif op==41:r=b*d+a
        elif op==43:r=a-b*d
        elif op==45:r=a*b+d
        elif op==47:r=d-a*b
        else:raise ValueError(op)
    return r&mask


# Explicit answers for tie breaking, saturation, divide-by-zero and overflow.
assert [rounded(5,1,m) for m in range(4)]==[3,2,2,3]
assert [rounded(-5,1,m) for m in range(4)]==[-2,-2,-3,-3]
assert value(8,33,0,127,1,0,0)==127
assert value(8,35,0,128,1,0,0)==128
assert value(8,39,0,128,128,0,0)==127
assert value(32,33,2,0x80000000,0xffffffff,0,0)==0x80000000
assert value(32,35,2,0x80000000,0xffffffff,0,0)==0
assert value(32,32,2,123,0,0,0)==0xffffffff
assert value(32,34,2,123,0,0,0)==123
rng=random.Random(20261101)
count=0
with (OUT/'vectors.txt').open('w') as f:
    for w in (8,16,32):
        m=(1<<w)-1
        for form,ops in [(0,[0,2,4,5,6,7,9,10,11,32,33,34,35,37,39,40,41,42,43]),
                         (3,[0,3,9,10,11,32,33,37,40,41,42,43]),
                         (4,[0,2,3,4,5,6,7,9,10,11,32,33,34,35,37,39,40,41,42,43]),
                         (2,[8,9,10,11,32,33,34,35,36,37,38,39,41,43,45,47]),
                         (6,[8,9,10,11,32,33,34,35,36,37,38,39,41,43,45,47])]:
            for op in ops:
                for rm in range(4):
                    for trial in range(20):
                        if trial<8:
                            a=[0,1,m,m>>1,1<<(w-1),1<<(w-1),m,7][trial]
                            b=[0,m,1,1,m,1<<(w-1),m,2][trial]
                            av=sum(a<<(i*w) for i in range(128//w))
                            bv=sum(b<<(i*w) for i in range(128//w))
                        else:av=rng.getrandbits(128);bv=rng.getrandbits(128)
                        dv=rng.getrandbits(128);expected=0
                        for lane in range(128//w):
                            a=(av>>(lane*w))&m
                            b=((bv>>(lane*w)) if form in (0,2) else signed(bv&31,5) if form==3 else bv&0xffffffff)&m
                            d=(dv>>(lane*w))&m
                            expected|=value(w,op,form,a,b,d,rm)<<(lane*w)
                        f.write(f'{w} {op} {form} {rm} {av:032x} {bv:032x} {dv:032x} {expected:032x}\n');count+=1
tb='''module tb;
'''+functions+'''
integer fd, n, w, op, form, rm, count;
reg [127:0] a,b,d,expected,actual;
initial begin
  fd=$fopen("vectors.txt","r"); count=0;
  while (!$feof(fd)) begin
    n=$fscanf(fd,"%d %d %d %d %h %h %h %h\\n",w,op,form,rm,a,b,d,expected);
    if(n==8) begin
      case(w)
        8:actual=cf_rvv_result8(op,form,a,b,d,rm);
        16:actual=cf_rvv_result16(op,form,a,b,d,rm);
        32:actual=cf_rvv_result32(op,form,a,b,d,rm);
      endcase
      if(actual!==expected) $fatal(1,"w=%0d op=%0d form=%0d rm=%0d actual=%h expected=%h",w,op,form,rm,actual,expected);
      count=count+1;
    end
  end
  $display("PASS %0d reference vectors",count);$finish;
end
endmodule
'''
(OUT/'tb.sv').write_text(tb)
binpath=Path.home()/'.local/oss-cad-suite/bin'
subprocess.run([str(binpath/'iverilog'),'-g2012','-s','tb','-o','reference.vvp','tb.sv'],cwd=OUT,check=True)
run=subprocess.run([str(binpath/'vvp'),'reference.vvp'],cwd=OUT,check=True,text=True,capture_output=True)
(OUT/'result.txt').write_text(run.stdout)
assert f'PASS {count} reference vectors' in run.stdout
print(run.stdout,end='')
