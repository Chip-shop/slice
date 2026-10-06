#!/usr/bin/env bash
# Saved-input acceptance only. The RTL is unchanged; four assertion bodies
# in a product COPY are deliberately corrupted, never used as solver inputs.
set -euo pipefail
helper=$1
job=$2
product=$3
baseline=$4
work=$5
test ! -e "$work"
mkdir -p "$work"
targets="'pay_instr_a','pay_m_ele_a','pay_m_scl_a','pay_v_ele_a','fetch_is_read','wf_m_scl_a_putfull_mask','wf_m_ele_a_aligned','wf_m_scl_a_aligned','wf_v_ele_a_aligned','wf_instr_a_size_legal','wf_m_ele_a_size_legal','wf_m_scl_a_size_legal','wf_v_ele_a_size_legal','wf_v_scl_a_size_legal'"
bad="'fetch_is_read','pay_instr_a','wf_instr_a_size_legal','wf_m_scl_a_putfull_mask'"
test "$(sqlite3 "$baseline" "SELECT count(*) FROM root_readback WHERE label IN ($targets) AND checked=1;")" = 14
sed -e '/^  fetch_is_read:/{n;s/\[180:178\]/[179:177]/;}' \
    -e '/^  pay_instr_a:/{n;s/, 1)/, 2)/;}' \
    -e '/^  wf_instr_a_size_legal:/{n;s/0010/0001/;}' \
    -e '/^  wf_m_scl_a_putfull_mask:/{n;s/16 + 16 \/ 8 - 1/16 + 16 \/ 8/;}' \
    "$product" > "$work/controlled-product.sv"
diff -u "$product" "$work/controlled-product.sv" > "$work/controlled.diff" || test "$?" = 1
"$helper" --job "$job" --product "$work/controlled-product.sv" --out "$work/readback.sqlite" \
    > "$work/stdout.txt" 2> "$work/stderr.txt"
test "$(sqlite3 "$work/readback.sqlite" "SELECT count(*) FROM root_readback WHERE label IN ($bad) AND checked=0 AND reason!='';")" = 4
test "$(sqlite3 "$work/readback.sqlite" "SELECT count(*) FROM root_readback WHERE label IN ($targets) AND label NOT IN ($bad) AND checked=1;")" = 10
printf 'PLENA: 14 baseline matches, 4 corrupted targets rejected, 10 unchanged targets still match\n'
