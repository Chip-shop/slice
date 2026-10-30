#!/bin/bash
# sxsweep.sh SXFILE RUNDIR N L H SEED [KIND]
F=$1; R=$2; N=${3:-16}; L=${4:-12}; H=${5:-40}; SEED=${6:-1}; KIND=${7:-assert}
D=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$R"
grep -v '^\s*$' "$F" | grep -v '^#' | awk '{printf "%d\t%s\n", NR-1, $0}' > "$R/index.tsv"
cut -f1 "$R/index.tsv" | xargs -P 8 -I{} bash -c 'sx=$(awk -F"\t" -v k={} "\$1==k{print \$2}" '"$R"'/index.tsv); '"$D"'/fuzz1.sh '"$R"'/c{} "$sx" '"$N $L $H $SEED $KIND"' > /dev/null 2>&1'
for f in $(cut -f1 "$R/index.tsv"); do
  echo -e "c$f\t$(cat $R/c$f/verdict.txt 2>/dev/null)\t$(sed -n 1p $R/c$f/cmp.tsv | cut -f2)\t$(grep '^#p2' $R/c$f/cmp.tsv | cut -f2 | cut -c1-80)"
done > "$R/summary.tsv"
