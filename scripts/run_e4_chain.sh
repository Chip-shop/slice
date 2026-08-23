#!/usr/bin/env bash
# E4 freeze chain: PLENA then coral, on the fixed binary. One benchmark at a
# time -- concurrent campaigns distort wall-clock and can starve a landing into
# a timeout it would not otherwise hit.
set -u
cd /home/magna/Projects/research/veval
BIN_REV=$(git rev-parse --short HEAD)
banner() { echo; echo "==================== $* ===================="; date; echo; }

banner "E4 CHAIN START   binary $BIN_REV"
for B in PLENA_full coral-npu; do
  banner "ARCHIVE $B"
  [ -d "log/$B" ] && mv "log/$B" "log/$B.pre-e4-$(date +%Y%m%d-%H%M)" && echo "archived log/$B"
  [ -d "Result/${B}Spec" ] && mv "Result/${B}Spec" "Result/${B}Spec.pre-e4-$(date +%Y%m%d-%H%M)"

  banner "RUN $B"
  make run BENCH="$B" PROVE=1 PROVE_FLAGS="--prove --escalate sby" \
      > "log/console/${B}-e4-$(date +%Y%m%d).out" 2>&1
  echo "$B DONE-EXIT=$?"
  tail -25 "log/console/${B}-e4-$(date +%Y%m%d).out"
done
banner "E4 CHAIN COMPLETE"
echo "Ledgers: log/PLENA_full  log/coral-npu   (tiny-tpu already done: log/tiny-tpu)"
