#!/bin/bash
# Differential check of one SVA property on N deterministic lasso traces.
# Usage: diff3.sh OUTDIR "PROPERTY" [N] [L] [H] [SEED] [KIND]
# PROPERTY uses 1-bit signals a b c d r and 3-bit x (sampled under posedge clk).
# Traces: cnt runs 0..L then stays at L (L <= 15), so the infinite trace is a
# prefix of length L followed by the letter at position L forever.
# Columns of table.tsv: trace, EBMC first refuting bound, P1 (veval evaluate,
# BuechiMonitor) first refuting bound, P2 (consflow_sva_monitor, simulated)
# first cycle with ok=0; -1 = none up to H.
set -u
OUT=$1; PROP=$2; N=${3:-12}; L=${4:-12}; H=${5:-30}; SEED=${6:-1}; KIND=${7:-assert}
ROOT=${ROOT:-$(cd "$(dirname "$0")/../../../.." && pwd)}
EBMC=$ROOT/third_party/hw-cbmc/src/ebmc/ebmc
VEVAL=${VEVAL:-$ROOT/build/veval}
SVAMON=${SVAMON:-$ROOT/build/consflow_sva_monitor}
IVL=$HOME/.local/oss-cad-suite/bin/iverilog
VVP=$HOME/.local/oss-cad-suite/bin/vvp
mkdir -p "$OUT"; cd "$OUT" || exit 2
ulimit -v 16000000
RANDOM=$SEED
pat() { local s="" i; for i in 1 2 3 4; do s="$s$(printf %x $((RANDOM % 16)))"; done; echo "$s"; }
if [ ! -f traces.txt ]; then
  rpat() { if [ "${SPARSE_R:-0}" = 1 ]; then printf %04x $(( 16#$(pat) & 16#$(pat) & 16#$(pat) )); else pat; fi; }
  for i in $(seq 0 $((N-1))); do echo "$(pat) $(pat) $(pat) $(pat) $(rpat) $(pat)$(pat)$(pat)"; done > traces.txt
fi
N=$(wc -l < traces.txt)
siglines() { # $1 suffix, then A B C D R X
  local s=$1; shift
  echo "  wire [15:0] PA$s = 16'h$1, PB$s = 16'h$2, PC$s = 16'h$3, PD$s = 16'h$4, PR$s = 16'h$5;"
  echo "  wire [47:0] PX$s = 48'h$6;"
  echo "  wire a$s = PA$s[cnt], b$s = PB$s[cnt], c$s = PC$s[cnt], d$s = PD$s[cnt], r$s = PR$s[cnt];"
  echo "  wire [2:0] x$s = PX$s[3*cnt +: 3];"
}
i=0
while read A B C D R X; do
  {
  echo "module top(input clk);"
  echo "  reg [3:0] cnt = 0;"
  echo "  always @(posedge clk) if (cnt != $L) cnt <= cnt + 1;"
  siglines "" $A $B $C $D $R $X
  echo "  p: assert property (@(posedge clk) $PROP);"
  echo "endmodule"
  } > design_$i.sv
  i=$((i+1))
done < traces.txt
ebmc_ref() { timeout 30 $EBMC design_$1.sv --top top --bound $2 > ebmc_$1.log 2>&1; grep -q "REFUTED" ebmc_$1.log; }
p1_ref() { timeout 300 $VEVAL evaluate --top top design_$1.sv --bound $2 > p1_$1.log 2>&1; grep -qE "monolithic refuted" p1_$1.log; }
first() { # $1 = function, $2 = trace; binary search on a monotone predicate
  local f=$1 t=$2 lo=0 hi=$H mid
  if ! $f $t $H; then echo -1; return; fi
  while [ $lo -lt $hi ]; do mid=$(((lo+hi)/2)); if $f $t $mid; then hi=$mid; else lo=$((mid+1)); fi; done
  echo $lo
}
declare -A EF P1F P2F
for i in $(seq 0 $((N-1))); do
  EF[$i]=$(first ebmc_ref $i); P1F[$i]=$(first p1_ref $i); P2F[$i]=-1
  # a run that printed no verdict line is an error, not a clean bound
  grep -qE '^\[1/1\] top\.p +monolithic' p1_$i.log || P1F[$i]=err
  grep -qE 'monolithic +unsupported' p1_$i.log && P1F[$i]=refused
done
$EBMC design_0.sv --top top --bound 1 2>&1 | grep -iE "error|unsupported|failure|assertion" | head -3 > ebmc.notes
$VEVAL evaluate --top top design_0.sv --bound 1 2>&1 | grep -iE "monolithic (unsupported|unknown|error)|not converted|error" | head -3 > p1.notes
cat > in.sv <<EOT
module consflow_sva_input(input clk, input a, input b, input c, input d, input r, input [2:0] x);
 p: $KIND property (@(posedge clk) $PROP);
endmodule
EOT
rm -rf p2out; timeout 300 $SVAMON in.sv --top consflow_sva_input --prefix veval_sva_0 --out p2out > p2.log 2>&1
P2RC=$?
P2MODE=none
if [ $P2RC = 0 ]; then
  P2MODE=$(awk -F'\t' '$1=="mode"{print $2}' p2out/monitor.tsv)
  EXPR=$(awk -F'\t' '$1=="expr"{print $2}' p2out/monitor.tsv)
  GUARD=$(awk -F'\t' '$1=="guard"{print $2}' p2out/monitor.tsv)
  {
  echo "module mon(input clk, input [0:0] a, input [0:0] b, input [0:0] c, input [0:0] d, input [0:0] r, input [2:0] x, output ok);"
  cat p2out/monitor.v
  echo "  assign ok = !($GUARD) || ($EXPR);"
  echo "endmodule"
  echo "module tb;"
  echo "  reg clk = 0; reg [3:0] cnt = 0;"
  echo "  always @(posedge clk) if (cnt != $L) cnt <= cnt + 1;"
  i=0
  while read A B C D R X; do
    siglines "_$i" $A $B $C $D $R $X
    echo "  wire ok_$i; mon m_$i(.clk(clk), .a(a_$i), .b(b_$i), .c(c_$i), .d(d_$i), .r(r_$i), .x(x_$i), .ok(ok_$i));"
    echo "  integer f_$i = -1;"
    i=$((i+1))
  done < traces.txt
  echo "  integer t;"
  echo "  initial begin"
  echo "    for (t = 0; t <= $H; t = t + 1) begin"
  echo "      #1;"
  for j in $(seq 0 $((N-1))); do echo "      if (ok_$j !== 1'b1 && f_$j == -1) f_$j = t;"; done
  echo "      if (t == $H) begin"
  for j in $(seq 0 $((N-1))); do echo "        \$display(\"P2 $j %0d %b\", f_$j, ok_$j);"; done
  echo "      end"
  echo "      #1 clk = 1; #1 clk = 0;"
  echo "    end"
  echo "    \$finish;"
  echo "  end"
  echo "endmodule"
  } > sim.v
  if $IVL -g2012 -o sim.vvp sim.v > ivl.log 2>&1; then
    timeout 300 $VVP -n sim.vvp > sim.log 2>&1
    while read -r tag j f okH; do
      [ "$tag" = P2 ] || continue
      if [ "$P2MODE" = live ]; then
        if [ "$okH" = 0 ]; then P2F[$j]=live; else P2F[$j]=-1; fi
      else P2F[$j]=$f; fi
    done < sim.log
  else P2MODE=simfail; fi
fi
if [ $P2RC != 0 ]; then for i in $(seq 0 $((N-1))); do P2F[$i]=refused; done; fi
{
echo -e "#prop\t$PROP"
echo -e "#p2\trc=$P2RC mode=$P2MODE $(head -c 300 p2.log | tr '\n' ' ')"
echo -e "#ebmc_notes\t$(tr '\n' ' ' < ebmc.notes)"
echo -e "#p1_notes\t$(tr '\n' ' ' < p1.notes)"
for i in $(seq 0 $((N-1))); do
  m=""; [ "${EF[$i]}" != "${P1F[$i]}" -o "${EF[$i]}" != "${P2F[$i]}" ] && m="  MISMATCH"
  echo -e "$i\t${EF[$i]}\t${P1F[$i]}\t${P2F[$i]}$m"
done
} > table.tsv
cat table.tsv
