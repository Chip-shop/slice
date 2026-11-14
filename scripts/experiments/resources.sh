#!/usr/bin/env bash
# Job limits and machine scheduling are independent experiment settings.
# Source this file; it does not start an experiment.
HWMCC_WALL_S=3600
HWMCC_MEMORY_BYTES=120000000000
HWMCC_PHYSICAL_CORES=16

gib_bytes() {
  awk -v n="$1" 'BEGIN {if(n !~ /^[0-9]+([.][0-9]+)?$/ || n<=0)exit 2; printf "%.0f",n*1073741824}'
}

# Select physical cores, including available SMT siblings. Slots rotate over
# the machine; sharing a core across concurrent slots is recorded, not hidden.
job_cpu_list() {
  local count=$1 slot=${2:-0} allowed
  allowed=$(awk '/^Cpus_allowed_list:/ {print $2}' /proc/self/status)
  lscpu -p=CPU,CORE,SOCKET | awk -F, -v allowed="$allowed" -v count="$count" -v slot="$slot" '
    BEGIN {
      cores=0;ncpu=0;
      if(count !~ /^[1-9][0-9]*$/ || slot !~ /^[0-9]+$/)exit 2;
      n=split(allowed,ranges,",");
      for(i=1;i<=n;i++){split(ranges[i],r,"-");end=r[2]==""?r[1]:r[2];for(j=r[1];j<=end;j++)ok[j]=1;}
    }
    !/^#/ && ok[$1] {
      key=$3 ":" $2;if(!(key in index_of)){index_of[key]=cores;core[cores++]=key;}
      cpu[ncpu]=$1;owner[ncpu++]=key;
    }
    END {
      if(cores<count){print "Not enough available physical cores" > "/dev/stderr";exit 2;}
      for(i=0;i<count;i++)chosen[core[(slot*count+i)%cores]]=1;
      sep="";for(i=0;i<ncpu;i++)if(chosen[owner[i]]){printf "%s%s",sep,cpu[i];sep=",";}print "";
    }'
}

build_affinity_exec() {
  local repo=$1 destination=$2
  mkdir -p -- "$(dirname -- "$destination")"
  "${CXX:-c++}" -O2 -s -Wl,--as-needed "$repo/src/util/experiments/CpuAffinityExec.cpp" -o "$destination"
}

# A user slice contains all job containers. Each container has its own,
# separately enforced memory.max; this parent is only the machine-wide pool.
start_memory_pool() {
  local slice=$1 bytes=$2
  systemd-run --user --scope --quiet --slice="$slice" /usr/bin/true
  systemctl --user set-property --runtime "$slice" MemoryMax="$bytes" MemorySwapMax=0
  local path
  path=$(systemctl --user show "$slice" --value --property=ControlGroup)
  [[ -n $path && $(cat "/sys/fs/cgroup$path/memory.max") == "$bytes" ]]
  printf '/sys/fs/cgroup%s\n' "$path"
}
