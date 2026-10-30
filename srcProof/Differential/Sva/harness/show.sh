#!/bin/bash
# show.sh CASEDIR TRACE [L]: print the letters of one trace, positions 0..L (L = tail)
D=$1; T=$2; L=${3:-12}
line=$(sed -n "$((T+1))p" $D/traces.txt)
set -- $line
names=(a b c d r)
printf "pos "; for p in $(seq 0 $L); do printf "%3d" $p; done; echo " (tail repeats pos $L)"
for k in 0 1 2 3 4; do
  eval "h=\${$((k+1))}"; v=$((16#$h))
  printf "%s   " ${names[$k]}; for p in $(seq 0 $L); do printf "%3d" $(( (v >> p) & 1 )); done; echo
done
eval "h=\${6}"; printf "x   "; for p in $(seq 0 $L); do v=$(( (16#${h:$((12 - 1 - (3*p)/4)):1}) )); done
# x: 48-bit; compute with bc-free arithmetic in two halves
hi=$((16#${h:0:6})); lo=$((16#${h:6:6}))
for p in $(seq 0 $L); do b=$((3*p)); if [ $b -ge 24 ]; then v=$(( (hi >> (b-24)) & 7 )); elif [ $b -ge 22 ]; then v=$(( ((lo >> b) | (hi << (24-b))) & 7 )); else v=$(( (lo >> b) & 7 )); fi; printf "%3d" $v; done; echo
