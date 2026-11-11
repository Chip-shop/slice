import pathlib,re
def header_ports(text):
 m=re.search(r'^module\s+\w+\s*\(',text,re.M); assert m
 h=text[m.start():text.index(');',m.start())]
 return {n:(di,int(w[1:].split(':')[0])+1 if w else 1) for di,w,n in re.findall(r'\b(input|output|inout)\s+(?:(?:logic|wire|reg)\s+)?(\[[0-9]+:0\])?\s*([A-Za-z_][A-Za-z_0-9]*)',h)}

def actual_ports(path):
 result={}; active=False
 with open(path) as f:
  for line in f:
   if not active:
    if re.match(r'^module\s+plena\s*\(',line): active=True
    continue
   if re.match(r'^endmodule\b',line): break
   m=re.match(r'\s*(input|output|inout)\s+(?:(wire|reg|logic)\s+)?(\[[0-9]+:0\])?\s*([A-Za-z_][A-Za-z_0-9]*)\s*;',line)
   if m:
    di,_,w,n=m.groups(); result[n]=(di,int(w[1:].split(':')[0])+1 if w else 1)
 assert active and len(result)>50,(path,len(result))
 return result

def build(actual):
 assert set(actual)==set(original)
 text=base; ties=[]
 for name,(direction,width) in actual.items():
  assert direction==original[name][0]
  # Generated interface only: use the current DUT's exact native widths.
  pat=r'(?m)^(\s*'+direction+r'\s+logic\s+)(?:\[[0-9]+:0\]\s+)?'+re.escape(name)+r'(?=\s*[,\)])'
  text,count=re.subn(pat,lambda m:m[1]+(f'[{width-1}:0] ' if width>1 else '')+name,text)
  assert count==1,(name,count)
  old=original[name][1]
  if direction=='input' and width>old:
   ties.append(f"{name}[{width-1}:{old}] == {width-old}'b"+'0'*(width-old))
 block='\n'.join(f"  sigma_tie_{i}: assume property (@(posedge clk) {body});" for i,body in enumerate(ties))+'\n\n'
 text=text.replace('  // ---- properties',block+'  // ---- properties',1)
 return text,set(ties)

def assumes(text):
 vals=re.findall(r'\bsigma_tie_[0-9]+:\s*assume\s+property\s*\(@\(posedge clk\)\s*(.*?)\);',text,re.S)
 return {re.sub(r'\s+','',x).strip('()') for x in vals}

def assertion(text):
 return re.sub(r'\s+','',re.search(r'\bm_mm__read_orientation:\s*assert\s+property\s*\((.*?)\);',text,re.S)[1])
