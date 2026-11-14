#!/usr/bin/env python3
"""Hierarchical AIG AND/NOT counts plus explicitly width-weighted FF/memory bits.

No flatten, synthesis/abc, or techmap is added to the requested pass sequence.
Unsupported combinational cells remain visible in residual_cells.
"""
import argparse, collections, hashlib, json, os, re, resource, shutil, subprocess, time
from pathlib import Path

def available_gib():
    return next(int(s.split()[1])/2**20 for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:'))

def wait_memory(minimum):
    while available_gib()<minimum:
        print(f'waiting: MemAvailable={available_gib():.1f} GiB < {minimum:g} GiB',flush=True)
        time.sleep(30)

def integer(token):
    if "'" in token:
        width,bits=token.split("'",1)
        if not re.fullmatch('[01]+',bits):raise ValueError('nonconstant width/size: '+token)
        return int(bits,2)
    return int(token)

def ff(kind):return kind.startswith('$') and ('dff' in kind.lower() or kind=='$ff')
def memory(kind):return kind in ('$mem','$mem_v2')
def norm(name):return name.lstrip('\\')

def counting_child_limits():
    # Preserve stack limits. In particular, do not mask proc_dlatch feedback
    # recursion by enabling an unbounded stack on a shared machine.
    resource.setrlimit(resource.RLIMIT_CORE,(0,0))

def read_state(path):
    modules=collections.defaultdict(list);module=None;cell=None
    for raw in Path(path).read_text().splitlines():
        line=raw.strip()
        if line.startswith('module '):module=norm(line.split(maxsplit=1)[1])
        elif line.startswith('cell '):
            parts=line.split(maxsplit=2);cell={'type':norm(parts[1]),'parameters':{}}
        elif cell is not None and line.startswith('parameter '):
            parts=line.split();name=next(i for i,p in enumerate(parts) if p.startswith('\\'))
            cell['parameters'][norm(parts[name])]=parts[name+1]
        elif line=='end' and cell is not None:
            modules[module].append(cell);cell=None
    return modules

def summarize(stat, state, top):
    raw=json.loads(Path(stat).read_text());mods={norm(k):v for k,v in raw['modules'].items()}
    states=read_state(state);visiting=set();memo={}
    def walk(name):
        if name in memo:return memo[name].copy()
        if name in visiting:raise ValueError('recursive hierarchy')
        visiting.add(name);tot=collections.Counter()
        for kind,n in mods[name]['num_cells_by_type'].items():
            child=norm(kind)
            if child in mods:
                for k,v in walk(child).items():tot[k]+=n*v
            else:tot['cell:'+child]+=n
        direct=collections.Counter()
        for c in states.get(name,[]):
            kind=c['type'];p=c['parameters']
            if ff(kind):
                width=integer(p['WIDTH']) if 'WIDTH' in p else (1 if kind.startswith('$_') else None)
                if width is None:raise ValueError('missing FF WIDTH '+kind)
                tot['ff_bits']+=width;direct[kind]+=1
            elif memory(kind):
                tot['memory_bits']+=integer(p['WIDTH'])*integer(p['SIZE']);direct[kind]+=1
        for kind,n in mods[name]['num_cells_by_type'].items():
            if ff(norm(kind)) or memory(norm(kind)):
                assert direct[norm(kind)]==n,(name,kind,'state dump/stat cell-count mismatch')
        visiting.remove(name);memo[name]=tot.copy();return tot
    totals=walk(norm(top))
    if 'design' in raw:
        for k,n in raw['design']['num_cells_by_type'].items():
            assert totals['cell:'+norm(k)]==n,('hierarchy/stat aggregate mismatch',k)
    cells={k[5:]:v for k,v in totals.items() if k.startswith('cell:')}
    residual={k:v for k,v in cells.items() if k not in ('$_AND_','$_NOT_') and not ff(k) and not memory(k)}
    return dict(AND=cells.get('$_AND_',0),NOT=cells.get('$_NOT_',0),
                flipflop_bits=totals['ff_bits'],memory_bits=totals['memory_bits'],
                ff_cells={k:v for k,v in cells.items() if ff(k)},
                memory_cells={k:v for k,v in cells.items() if memory(k)},residual_cells=residual)

def count(designs,top,out,yosys,minimum=40,relations_plugin=None):
    out=Path(out).resolve();out.mkdir(parents=True,exist_ok=True)
    paths=[Path(p).resolve() for p in designs]
    fingerprints=[{'path':str(p),'bytes':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns} for p in paths]
    process_pass='consflow_proc + opt_expr' if relations_plugin else 'proc'
    result=out/'result.json'
    if result.exists():
        cached=json.loads(result.read_text())
        assert cached['top']==top and cached['design_files']==[str(p) for p in paths]
        assert cached.get('process_lowering','proc')==process_pass
        assert cached.get('input_fingerprints',fingerprints)==fingerprints,'input changed; use a new output directory'
        return cached
    wait_memory(minimum)
    q=lambda s:json.dumps(str(s))
    script=''.join('read_verilog -sv '+q(Path(p).resolve())+'\n' for p in designs)
    script+=f'hierarchy -top {top}\n'
    if relations_plugin:
        script+='plugin -i '+q(Path(relations_plugin).resolve())+'\nconsflow_proc\nopt_expr\n'
    else:script+='proc\n'
    script+='opt_clean\nmemory_collect\n'
    script+='aigmap\nopt_clean\n'
    # The narrow selection excludes AND/NOT cells. Export after the final clean.
    script+='dump -m -o '+q(out/'state.rtlil')+' t:$*dff* t:$ff t:$mem* t:$_*DFF*\n'
    script+='tee -o '+q(out/'stat.json')+f' stat -json -top {top}\n'
    (out/'count.ys').write_text(script)
    version=subprocess.check_output([yosys,'--version'],text=True).strip()
    cmd=['/usr/bin/time','-f','{"wall_s":%e,"maxrss_kb":%M}','-o',str(out/'resources.json'),
         'nice','-n',str(max(0,10-os.getpriority(os.PRIO_PROCESS,0))),yosys,'-Q','-T','-l',str(out/'yosys.log'),'-s',str(out/'count.ys')]
    (out/'command.json').write_text(json.dumps(cmd,indent=2)+'\n')
    with (out/'stdout.log').open('w') as f:
        subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,check=True,preexec_fn=counting_child_limits)
    data=summarize(out/'stat.json',out/'state.rtlil',top)
    assert fingerprints==[{'path':str(p),'bytes':p.stat().st_size,'mtime_ns':p.stat().st_mtime_ns} for p in paths],'input changed during counting'
    data.update(top=top,design_files=[str(Path(p).resolve()) for p in designs],yosys_version=version,
                input_fingerprints=fingerprints,process_lowering=process_pass,
                relations_plugin_sha256=hashlib.sha256(Path(relations_plugin).read_bytes()).hexdigest() if relations_plugin else None,
                resources=json.loads((out/'resources.json').read_text()))
    result.write_text(json.dumps(data,indent=2)+'\n');return data

if __name__=='__main__':
    os.nice(max(0,10-os.getpriority(os.PRIO_PROCESS,0)))
    ap=argparse.ArgumentParser();ap.add_argument('--design',action='append',required=True);ap.add_argument('--top',required=True)
    ap.add_argument('--out',required=True);ap.add_argument('--yosys',default=shutil.which('yosys'))
    ap.add_argument('--min-free-gib',type=float,default=40)
    ap.add_argument('--relations-plugin',help='frozen consflow_relations.so; opt-in compatibility for PLENA mux feedback')
    a=ap.parse_args();print(json.dumps(count(a.design,a.top,a.out,a.yosys,a.min_free_gib,a.relations_plugin),indent=2))
