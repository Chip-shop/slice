#!/bin/bash
# fuzz1.sh OUTDIR SEXPR [N] [L] [H] [SEED] [KIND]
# Runs diff3.sh on the printed property, then the reference evaluator, and
# classifies each trace for P1 (veval evaluate) and P2 (consflow_sva_monitor).
OUT=$1; SX=$2; N=${3:-12}; L=${4:-12}; H=${5:-40}; SEED=${6:-1}; KIND=${7:-assert}
D=$(cd "$(dirname "$0")" && pwd)
[ -x "$D/ref" ] || g++ -O2 -std=c++17 -o "$D/ref" "$D/ref.cpp"
SVA=$($D/ref print "$SX") || { mkdir -p $OUT; echo "PRINTFAIL" > $OUT/verdict.txt; exit 0; }
$D/diff3.sh "$OUT" "$SVA" $N $L $H $SEED $KIND > /dev/null 2>&1
cd "$OUT"
echo "$SX" > sexpr.txt
$D/ref eval "$SX" traces.txt $L > ref.tsv 2> ref.err
classify() { # verdict t0 det F
  local v=$1 t0=$2 det=$3 F=$4
  if [ "$F" = err ]; then echo ERR; return; fi
  if [ "$F" = refused ]; then echo REFUSED; return; fi
  if [ "$F" = live ]; then [ "$v" = fails ] && echo OK || echo FALSEFAIL; return; fi
  if [ "$v" = holds ]; then [ "$F" = -1 ] && echo OK || echo FALSEFAIL; return; fi
  if [ "$F" = -1 ]; then
    if [ "$det" = -1 ] || [ "$det" -gt "$H" ]; then echo UNDET; else echo MISSED; fi; return; fi
  if [ "$F" -lt "$t0" ]; then echo EARLY; return; fi
  if [ "$det" != -1 ] && [ "$F" -gt "$det" ]; then echo LATE; return; fi
  echo OK
}
{
echo -e "#sva\t$SVA"
grep '^#' table.tsv | tail -n +2
paste ref.tsv <(grep -v '^#' table.tsv | cut -f2-4 | sed "s/  MISMATCH//") | while IFS=$'\t' read -r t v t0 det e p1 p2; do
  c1=$(classify $v $t0 $det $p1); c2=$(classify $v $t0 $det $p2)
  echo -e "$t\t$v\tt0=$t0\tdet=$det\tebmc=$e\tp1=$p1 $c1\tp2=$p2 $c2"
done
} > cmp.tsv
if [ -s ref.err ]; then echo "REFERR $(cat ref.err)" > verdict.txt
else
  bad=$(grep -cE "FALSEFAIL|MISSED|LATE|EARLY" cmp.tsv)
  echo "bad=$bad $(grep -oE '(p1|p2)=[-0-9a-z]+ (FALSEFAIL|MISSED|LATE|EARLY|UNDET|ERR|REFUSED)' cmp.tsv | awk '{print $1~/^p1/?"p1:"$2:"p2:"$2}' | sort | uniq -c | tr '\n' ' ')" > verdict.txt
fi
cat verdict.txt
