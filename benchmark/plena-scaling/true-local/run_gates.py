#!/usr/bin/env python3
"""Serial gate-count sweep of each full chip and the extracted data-flow subtree."""
import argparse, os, shutil
from pathlib import Path
from count_gates import count
from sweep import SIZES,TOP,design,subtree,collect

def main():
    os.nice(max(0,10-os.getpriority(os.PRIO_PROCESS,0)))
    ap=argparse.ArgumentParser();ap.add_argument('--netlist-root',required=True);ap.add_argument('--out',required=True)
    ap.add_argument('--sizes',nargs='+',type=int,default=SIZES);ap.add_argument('--yosys',default=shutil.which('yosys'))
    ap.add_argument('--relations-plugin',help='frozen plugin: use compatible proc lowering for full chips only')
    ap.add_argument('--min-free-gib',type=float,default=40);a=ap.parse_args()
    for n in a.sizes:
        sub,_=subtree(a.netlist_root,n,a.out)
        for obj,src,top in (('data_flow_init',sub,TOP),('full_chip',design(a.netlist_root,n),'plena')):
            plugin=a.relations_plugin if obj=='full_chip' else None
            count([src],top,Path(a.out)/f'size{n}'/f'gates-{obj}',a.yosys,a.min_free_gib,plugin)
            collect(a.out,a.sizes)
            print(f'size {n} {obj}: gates complete; results.csv updated',flush=True)

if __name__=='__main__':main()
