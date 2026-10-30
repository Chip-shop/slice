Differential harness for veval's SVA-to-monitor compilation (agent C, 2026-10-27).

ref.cpp     reference SVA evaluator on lasso traces (Annex F reading, TOP/BOTTOM
            cuts for accept_on/reject_on/disable iff/not); also prints SVA from
            an s-expression and generates random properties.
              g++ -O2 -std=c++17 -o ref ref.cpp
              ./ref print '(|-> a (##r 1 2 b))'
              ./ref eval  SEXPR traces.txt 12
              ./ref gen SEED DEPTH [live]
diff3.sh    one property on N forced traces: EBMC (vendored ebmc, bound sweep),
            P1 = `veval evaluate' (BuechiMonitor path), P2 = consflow_sva_monitor
            output simulated with iverilog. Environment: VEVAL, SVAMON, SPARSE_R=1.
fuzz1.sh    diff3.sh + ref verdicts; classifies each trace per path:
            OK / FALSEFAIL / MISSED / LATE / EARLY / UNDET / ERR / REFUSED.
            EARLY alone is not a bug (Spot flags a bad prefix as soon as every
            extension fails, possibly across overlapping attempts); triage by hand.
sxsweep.sh  fuzz1.sh over a file of s-expressions, 8 in parallel.
show.sh     prints one trace's letters.
targeted.sx the hand-written operator sweep.

Known limits of ref: reject_on under a TOP suffix (determination bound only)
is reported as det=-1; EBMC is informational only (it is wrong for unbounded
weak sequences and at bound edges, see FINDINGS.md).
