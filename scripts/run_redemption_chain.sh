#!/usr/bin/env bash
# Redemption campaign (ruling, Leiqi, 2026-08-13): re-decide the frozen E4
# ledgers' unknowns at the big budget -- context cap min(200G, MemAvailable-30G),
# 600 s per obligation, batched per instance context, whole-design landings
# attempted in-process. Serial chain, ruling order. Every phase reads and
# writes ONLY log/redemption-20260813/<bench>/ -- the frozen ledgers are never
# opened for writing (verdicts.json is COPIED in as the merge seed).
#
# Wall discipline: one global 24 h cap, allotted cumulatively per phase so that
# every death-cause class gets measured time (a class with zero attempts has no
# measurable redemption rate). Whatever a deadline cuts is recorded
# "not attempted in redemption: wall cap" -- a disclosed scope cut, never a
# silent skip.
set -u
cd /home/magna/Projects/research/veval
BIN=./build/veval
R=log/redemption-20260813
CONS=log/console
START=$(date +%s)
# Cumulative phase deadlines (epoch seconds). Slack rolls forward: a phase
# that finishes early hands its remainder to the next.
D_A=$((START + 7  * 3600))   # PLENA memory-capped 56
D_B=$((START + 10 * 3600))   # tiny-tpu all 28
D_C=$((START + 21 * 3600))   # coral timeout-214 then whole-design-218
D_D=$((START + 24 * 3600))   # PLENA timeout-101 + policy-108

banner() { echo; echo "==================== $* ===================="; date; free -g | sed -n 2p; }

mkdir -p "$R/PLENA_full" "$R/tiny-tpu" "$R/coral-npu" "$CONS"
# Merge seeds: the frozen record, copied (read-only on the source). Only the
# targeted rows are overwritten by the redemption pass.
[ -f "$R/PLENA_full/verdicts.json" ] || cp log/PLENA_full/verdicts.json "$R/PLENA_full/"
[ -f "$R/tiny-tpu/verdicts.json" ]   || cp log/tiny-tpu/verdicts.json   "$R/tiny-tpu/"
[ -f "$R/coral-npu/verdicts.json" ]  || cp log/coral-npu/verdicts.json  "$R/coral-npu/"

BUDGET="--prove --prove-timeout 600 --scout-bound 20 --scout-timeout 120"

banner "REDEMPTION CHAIN START  deadline_A=$D_A B=$D_B C=$D_C D=$D_D"

# ---- Phase A: PLENA memory-capped (56; hbm subtree) -------------------------
banner "PHASE A: PLENA_full memory-capped"
$BIN transport benchmark/PLENA_full/netlist/tl_pkg.sv \
    benchmark/PLENA_full/spec/plena_spec.sv \
    benchmark/PLENA_full/netlist/design.v --top plena_spec --verilog \
    -Ibenchmark/PLENA_full/rtl/src/include \
    -Ibenchmark/PLENA_full/rtl/src/src/definitions \
    -Ibenchmark/PLENA_full/rtl/src/src/memory/HBM/TileLink_Lib \
    --out "$R/PLENA_full/product" --log "$R/PLENA_full" $BUDGET \
    --redeem "$R/targets-A-PLENA-memcap.tsv" --redeem-deadline "$D_A" \
    > "$CONS/redemption-PLENA_full-20260813.out" 2>&1
echo "PHASE A DONE-EXIT=$?"
grep -E "redemption summary" "$CONS/redemption-PLENA_full-20260813.out" | tail -1

# ---- Phase B: tiny-tpu, all 28 ----------------------------------------------
banner "PHASE B: tiny-tpu all unknowns"
$BIN transport benchmark/tiny-tpu/spec/tpu_spec.sv \
    benchmark/tiny-tpu/netlist/design.v --top tpu_spec --verilog \
    --out "$R/tiny-tpu/product" --log "$R/tiny-tpu" $BUDGET \
    --redeem "$R/targets-B-tpu.tsv" --redeem-deadline "$D_B" \
    > "$CONS/redemption-tiny-tpu-20260813.out" 2>&1
echo "PHASE B DONE-EXIT=$?"
grep -E "redemption summary" "$CONS/redemption-tiny-tpu-20260813.out" | tail -1

# ---- Phase C: coral timeout-214 then whole-design-218 -----------------------
banner "PHASE C: coral-npu timeouts then whole-design"
$BIN transport benchmark/coral-npu/spec/rvvcore_spec.sv \
    benchmark/coral-npu/netlist/design.v --top rvvcore_spec --verilog \
    --out "$R/coral-npu/product" --log "$R/coral-npu" $BUDGET \
    --redeem "$R/targets-C-coral.tsv" --redeem-deadline "$D_C" \
    > "$CONS/redemption-coral-npu-20260813.out" 2>&1
echo "PHASE C DONE-EXIT=$?"
grep -E "redemption summary" "$CONS/redemption-coral-npu-20260813.out" | tail -1

# ---- Phase D: PLENA timeout + policy (209) ----------------------------------
banner "PHASE D: PLENA_full timeout + whole-design policy"
$BIN transport benchmark/PLENA_full/netlist/tl_pkg.sv \
    benchmark/PLENA_full/spec/plena_spec.sv \
    benchmark/PLENA_full/netlist/design.v --top plena_spec --verilog \
    -Ibenchmark/PLENA_full/rtl/src/include \
    -Ibenchmark/PLENA_full/rtl/src/src/definitions \
    -Ibenchmark/PLENA_full/rtl/src/src/memory/HBM/TileLink_Lib \
    --out "$R/PLENA_full/product" --log "$R/PLENA_full" $BUDGET \
    --redeem "$R/targets-D-PLENA-rest.tsv" --redeem-deadline "$D_D" \
    >> "$CONS/redemption-PLENA_full-20260813.out" 2>&1
echo "PHASE D DONE-EXIT=$?"
grep -E "redemption summary" "$CONS/redemption-PLENA_full-20260813.out" | tail -1

banner "REDEMPTION CHAIN COMPLETE"
echo "Ledgers: $R/{PLENA_full,tiny-tpu,coral-npu}/redemption.jsonl (+ merged verdicts.json)"
