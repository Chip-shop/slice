#!/usr/bin/env bash
# Extract already-specialized modules verbatim from the full chip netlist.
set -Eeuo pipefail
here=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
root=$(cd -- "$here/../../.." && pwd)
study=$(realpath -- "${1:-$root/experiment/nvdla-20261029}")
[[ $study == "$root/experiment/"* ]] || exit 2
out=$study/example/inputs
mkdir -p "$out"
netlist=$study/inputs/design.v
awk -v top=NV_NVDLA_csc -v manifest="$out/modules.txt" '
function module_name(line, parts, name) {
  split(line,parts,/ +/); name=parts[2]; sub(/\(.*/,"",name); sub(/^\\/,"",name); return name;
}
FNR==NR {
  if(/^module /){current=module_name($0); exists[current]=1; order[++n]=current;}
  else if(/^endmodule/){current="";}
  else if(current!="" && /^[[:space:]]+[^[:space:]]+[[:space:]]+[^[:space:]]+[[:space:]]+\([[:space:]]*$/){
    child=$1; sub(/^\\/,"",child); deps[current]=deps[current] " " child;
  }
  next;
}
FNR==1 {
  if(!(top in exists)){print "Missing concrete CSC module" > "/dev/stderr"; exit 2;}
  queue[1]=top; seen[top]=1; end=1;
  for(start=1;start<=end;start++){
    count=split(deps[queue[start]],children,/ +/);
    for(i=1;i<=count;i++)if(children[i] in exists && !(children[i] in seen)){
      seen[children[i]]=1; queue[++end]=children[i];
    }
  }
  for(i=1;i<=n;i++)if(order[i] in seen)print order[i] > manifest;
  print "// Verbatim module closure of NV_NVDLA_csc from the nv_full chip netlist.";
}
/^module / {current=module_name($0);}
current in seen {print;}
/^endmodule/ {current="";}
' "$netlist" "$netlist" > "$out/design.v"

# Expose all functional inputs. Only the documented inactive platform
# controls are tied off; outputs remain observable through the instance.
awk '
/^module NV_NVDLA_csc\(/ {inside=1;next}
inside && /^endmodule/ {inside=0}
inside && /^[[:space:]]+input / {
  declaration=$0; name=$NF; sub(/;$/,"",name);
  names[++n]=name;
  if(name ~ /^(dla_clk_ovr_on_sync|global_clk_ovr_on_sync|tmc2slcg_disable_clock_gating)$/)values[name]="1\047b0";
  else if(name=="pwrbus_ram_pd")values[name]="32\047b0";
  else {sub(/;$/,"",declaration); declarations[++ports]=declaration; values[name]=name;}
}
END {
  if(!n || !ports)exit 2;
  print "// CSC subsystem experiment: all functional boundary inputs remain free.";
  print "module nvdla_csc_example(";
  for(i=1;i<=ports;i++)print declarations[i] (i<ports ? "," : "");
  print ");\n  NV_NVDLA_csc u_dut(";
  for(i=1;i<=n;i++)print "    ." names[i] "(" values[names[i]] ")" (i<n ? "," : "");
  print "  );";
}' "$out/design.v" > "$out/spec.sv"
cat "$root/benchmark/NVDLA/spec/csc_example_properties.svh" >> "$out/spec.sv"
printf '\nendmodule\n' >> "$out/spec.sv"
wc -l "$out/modules.txt" "$out/design.v"
chmod a-w "$out/design.v" "$out/spec.sv"
