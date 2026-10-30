#!/usr/bin/env bash
# Foreign-version Result accepted by consflow_qualify.
# Shape: test/tools/discharge_unit.sv (handshake driver/consumer, copied off
# coral d_rdy / PLENA decoded-bundle shapes, see its header). v2 differs from
# v1 by one line in `drv' (v2.patch): gnt no longer depends on req, so
# p_gnt_needs_req is FALSE in v2.
# Usage: run.sh WORKDIR   (needs build/ and ~/.local/oss-cad-suite/bin)
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../../../.." && pwd)
w=${1:?workdir}; mkdir -p "$w/v1" "$w/v2"
export PATH=$HOME/.local/oss-cad-suite/bin:$PATH
cp "$repo/test/tools/discharge_unit.sv" "$w/v1/"; cp "$here/d.sby" "$w/v1/"
cp "$w/v1/discharge_unit.sv" "$w/v2/"; patch -s "$w/v2/discharge_unit.sv" < "$here/v2.patch"; cp "$here/d.sby" "$w/v2/"
for v in v1 v2; do for p in single-path split; do
  (cd "$w/$v" && ulimit -v 16000000 && timeout 300 "$repo/build/veval" check d.sby --out "$w/$v/$p" --reuse off --placement $p > "$w/$v/$p.log" 2>&1)
done; done
pick(){ jq -r --arg e "$3" --arg i "$4" 'select(.target.source_entry==$e and .target.instance==$i) | input_filename' $(find "$w/$1/$2/attempts" -name result.json); }
q(){ local d=$1; shift; rm -rf "$w/$d"; mkdir "$w/$d"; cp "$w/v2/$PLACE/check.sqlite" "$w/$d/db.sqlite"
     printf '%s\n' "$@" | jq -R . | jq -s . > "$w/$d/inputs.json"
     "$repo/build/consflow_qualify" --database "$w/$d/db.sqlite" --inputs "$w/$d/inputs.json" --arm "$d" \
       --role workflow --scope full --out "$w/$d/lift.json" --qualification-budget-s 0 \
       --qualification-read-cap-s 0 --memory-gb 0 >/dev/null
     echo "== $d"; jq -c '.properties[]|{entry,status:.arms[0].source.status,landings:[.arms[0].source.landings[]|{instance,verdict,eligible:.d2.eligible,tier:.d2.tier}]}' "$w/$d/lift.json"; }
E=discharge_unit
# A: v2 lowering, v1 proof of p_gnt_needs_req at the root -> reported verified (false in v2).
PLACE=single-path
q A-mixed "$(pick v1 single-path $E.p_gnt_needs_req $E.u_dut)"
q A-control "$(pick v2 single-path $E.p_gnt_needs_req $E.u_dut)"
# B: split placement; v1 proof and v2 refutation of p_gnt_needs_req at u_drv
# with identical premises (Qualify hazard 4), plus the v2 consumer at u_rcv.
PLACE=split
q B-mixed "$(pick v1 split $E.p_gnt_needs_req $E.u_dut.u_drv)" "$(pick v2 split $E.p_gnt_needs_req $E.u_dut.u_drv)" \
          "$(pick v2 split $E.p_done_needs_gnt $E.u_dut.u_rcv)" "$(pick v2 split $E.p_gnt_holds $E.u_dut.u_drv)"
q B-control "$(pick v2 split $E.p_gnt_needs_req $E.u_dut.u_drv)" \
          "$(pick v2 split $E.p_done_needs_gnt $E.u_dut.u_rcv)" "$(pick v2 split $E.p_gnt_holds $E.u_dut.u_drv)"
