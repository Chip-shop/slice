#!/usr/bin/env python3
"""Order-insensitive fingerprint of a Yosys netlist: the modules sorted by name, and inside each module its
lines sorted. Yosys may emit the top-level items of a module (assign statements, cells) in a different order
when it runs from another directory; the exact bytes then differ while the netlist is the same. Two files
with the same fingerprint have the same modules, each with the same multiset of lines.
usage: design_fingerprint.py design.v      prints the sha256 of the canonical form"""
import hashlib
import sys

modules, cur, name = {}, None, None
with open(sys.argv[1], 'rb') as f:
    for line in f:
        s = line.rstrip(b'\r\n')
        if s.startswith(b'module '):
            name, cur = s, []
        elif s == b'endmodule':
            modules.setdefault(name, []).append(b'\n'.join(sorted(cur)))
            cur = None
        elif cur is not None:
            cur.append(s)
h = hashlib.sha256()
for name in sorted(modules):
    for body in sorted(modules[name]):
        h.update(name + b'\n' + body + b'\nendmodule\n')
print(h.hexdigest())
