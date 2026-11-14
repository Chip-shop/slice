#!/usr/bin/env python3
"""Stream a generated Verilog netlist; copy a module and its transitive children.

Uses Claude's module/instance grammar, but keeps byte offsets instead of the
whole chip text. Output preserves source bytes and module order from DFS.
"""
import argparse, hashlib, json, os, re, time
from pathlib import Path

MODULE = re.compile(rb'^module\s+(\\?\S+?)\s*\(')
INSTANCE = re.compile(rb'^\s+(\\?\S+)\s+(\\?\S+)\s*\($')

def extract(source, top, output):
    source, output = Path(source).resolve(), Path(output).resolve()
    if source == output: raise ValueError('source and output must differ')
    started=time.perf_counter();source_stat=source.stat();source_digest=hashlib.sha256()
    modules = {}; current = None; line_no = 0
    with source.open('rb') as f:
        while True:
            offset = f.tell(); line = f.readline()
            if not line: break
            source_digest.update(line)
            line_no += 1
            m = MODULE.match(line)
            if m:
                if current is not None: raise ValueError('nested module')
                current = m[1].decode().lstrip('\\')
                if current in modules: raise ValueError('duplicate module '+current)
                modules[current] = dict(start=offset, first_line=line_no, children=[])
            if current is not None:
                m = INSTANCE.match(line.rstrip())
                if m:
                    child=m[1].decode().lstrip('\\')
                    if child not in modules[current]['children']:modules[current]['children'].append(child)
                if line.startswith(b'endmodule'):
                    modules[current].update(end=f.tell(), lines=line_no-modules[current]['first_line']+1)
                    current=None
    if current is not None: raise ValueError('unterminated module '+current)
    if top not in modules: raise ValueError('missing top '+top)
    order=[]; visiting=set()
    def visit(name):
        if name in visiting: raise ValueError('recursive module hierarchy '+name)
        if name in order:return
        visiting.add(name);order.append(name)
        for child in modules[name]['children']:
            if child in modules:visit(child)
        visiting.remove(name)
    visit(top)
    output.parent.mkdir(parents=True,exist_ok=True)
    digest=hashlib.sha256()
    with source.open('rb') as src, output.open('wb') as dst:
        for name in order:
            info=modules[name];src.seek(info['start']);remaining=info['end']-info['start']
            while remaining:
                data=src.read(min(1048576,remaining))
                if not data:raise ValueError('source truncated while copying')
                dst.write(data);digest.update(data);remaining-=len(data)
            dst.write(b'\n');digest.update(b'\n')
    result=dict(source=str(source),top=top,output=str(output),modules=order,module_count=len(order),
                module_lines=sum(modules[n]['lines'] for n in order),
                output_lines=sum(modules[n]['lines']+1 for n in order),sha256=digest.hexdigest(),
                source_sha256=source_digest.hexdigest(),source_bytes=source_stat.st_size,
                source_mtime_ns=source_stat.st_mtime_ns,extraction_s=time.perf_counter()-started)
    assert source.stat().st_size==source_stat.st_size and source.stat().st_mtime_ns==source_stat.st_mtime_ns,'source changed during extraction'
    output.with_suffix(output.suffix+'.json').write_text(json.dumps(result,indent=2)+'\n')
    return result

if __name__=='__main__':
    os.nice(max(0,10-os.getpriority(os.PRIO_PROCESS,0)))
    ap=argparse.ArgumentParser();ap.add_argument('source');ap.add_argument('top');ap.add_argument('output')
    a=ap.parse_args();print(json.dumps(extract(a.source,a.top,a.output)))
