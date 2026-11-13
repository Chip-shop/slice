#!/usr/bin/env python3
"""Native supervisor lifecycle tests; no hardware or experiment campaign."""
import argparse
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',required=True);ap.add_argument('--build',default=str(ROOT/'build'));a=ap.parse_args()
    out=Path(a.out).resolve();assert out.is_relative_to(ROOT/'experiment');out.mkdir(parents=True,exist_ok=True)
    if any(out.iterdir()):
        out=Path(tempfile.mkdtemp(prefix='run-', dir=out))
    checks=0
    cases=[('large-output','head -c 131072 /dev/zero',0,False),
           ('failure','exit 7',0,False),
           ('timeout','sleep 30',0.15,False),
           ('left-child','sleep 30 & echo $!; exit 0',0,True),
           ('new-session',"setsid bash -c 'echo $$; sleep 30' & wait",0.2,True),
           ('new-group',"python3 -c 'import os,time; os.setpgid(0,0); print(os.getpid(),flush=True); time.sleep(30)' & wait",0.2,True)]
    if sys.platform == 'darwin':
        cases = [case for case in cases if case[0] != 'new-session']
    for name,body,cap,child in cases:
        folder=out/name
        done=subprocess.run([str(Path(a.build)/'consflow_process'),'--directory',str(folder),'--timeout',str(cap),'--','bash','-c',body],capture_output=True,text=True,timeout=5)
        receipt=json.loads((folder/'command.json').read_text())
        assert receipt['cleanup_confirmed'],receipt
        assert receipt['status']==('timeout' if cap else 'failed' if name=='failure' else 'success'),receipt
        if child:
            pid=int((folder/'stdout.log').read_text().strip())
            if sys.platform == 'darwin':
                try:
                    os.getsid(pid)
                except ProcessLookupError:
                    pass
                else:
                    raise AssertionError(f'child {pid} survived cleanup')
            else:
                stat=Path('/proc/%d/stat'%pid)
                assert not stat.exists() or stat.read_text().split(')')[-1].split()[0]=='Z',pid
        if name=='large-output':assert (folder/'stdout.log').stat().st_size==131072
        checks+=1
    # Closed standard descriptors must not alias the supervisor's pipe/log.
    folder=out/'closed-stdout'
    subprocess.run(['bash','-c','exec 1>&-; exec "$@"','test',
                    str(Path(a.build)/'consflow_process'),'--directory',str(folder),
                    '--','bash','-c','echo survives'],check=True,timeout=5)
    assert (folder/'stdout.log').read_text().strip()=='survives'
    checks+=1
    folder=out/'cancel'
    process=subprocess.Popen([str(Path(a.build)/'consflow_process'),'--directory',str(folder),'--','bash','-c','echo ready; sleep 30'])
    for _ in range(100):
        if (folder/'stdout.log').exists() and (folder/'stdout.log').stat().st_size:break
        time.sleep(.01)
    process.send_signal(signal.SIGTERM);process.wait(timeout=5)
    receipt=json.loads((folder/'command.json').read_text())
    assert receipt['status']=='cancelled' and receipt['cleanup_confirmed'],receipt
    print('%d native process lifecycle cases passed'%(checks+1))


if __name__=='__main__':main()
