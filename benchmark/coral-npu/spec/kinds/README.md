# Coral lowering kinds

The same Coral requirements written at several tops and in two forms, so that
each kind of lowering has its own cases. `author.sh` writes every `.sv` file,
`cases.tsv` and `kinds.csv` from the existing component rules
(`../propagation/coral_ari_spec.sv`, `../propagation/coral_lsu_spec.sv`) and
from the MUL_RS_t / PU2ROB_t layouts. Rerun it after changing it:

```bash
bash benchmark/coral-npu/spec/kinds/author.sh
```

Source A/P use only the selected top's ports and wires declared in that top
(`u_dut.x`). No source names a path below the top (Leiqi, 2026-11-03).

## Levels

| Level | Top | Decoder rules | MAC rules |
| --- | --- | --- | --- |
| L2 | `RvvCore.backend` | wires `inst_valid_cq2de`, `inst_cq2de`, `lcmd_*_de2lcq` (slot 0) | wires `fifo_almost_empty_rs2mul`, `uop_rs2mul`, `res_*_mul` |
| L3 | `backend.u_decode_de1` / `backend.u_mulmac` | ports, slots 0 and 1 | ports (`p`) or MULMAC wires `mac_valid`, `mac_uop`, `mac_pipe_*_en` (`w`) |
| L4 | `u_decode_de1.DECODE_UNIT[0].u_decode_unit` | ports (`p`) or decode-unit wires `valid_<u>`, `lcmd_valid_<u>`, `lcmd_<u>` (`w`) | — |

## Kinds (column `kind` of `kinds.csv`)

| Kind | Meaning | Example |
| --- | --- | --- |
| rename | the signal reaches a child port unchanged | `u_dut.valid_ari` is `u_ari_decode.inst_valid` |
| slice | a child port is a bit range of the signal | decode stage `inst[177:89]` is unit 1's `inst` |
| select | the child sees the signal only under a condition, or the output is chosen between children | decode unit: `u_ari_decode.inst_valid = inst_valid & (opcode == RVV)`; `lcmd_valid` selected between the two units. MULMAC: lane 0 takes uop 0 only when `mac_ready[0]` |
| field | the consequent compares packed-struct fields or arithmetic on them | `lcmd[41:39] == inst[8:6] + 2`; `w_data[7:0] == vs2[7:0] * vs1[7:0]` |
| env | a source assumption is needed and must reach the child | legal-workload profile (vill = 0, VL = 1, vstart = 0, LMUL = 1) in `*-env` cases |
| parent-env | the child check needs a relation that only the parent logic provides | `mac_valid[0] |=> res_valid[0]` at `u_mac` needs `mac_pipe_vld_en = mac_valid | ...` |
| hard | e16 multiply: provable but expensive | `mac_vmul_e16_e0` |

Kinds combine with `+`, e.g. `rename+slice+select+field` for a mapping rule
written at the backend.

## Cases

| Case | Top | Form | Rules | Assumptions |
| --- | --- | --- | ---: | ---: |
| coral-kinds-dec-l4p | decode unit | ports | 18 | 0 |
| coral-kinds-dec-l4w | decode unit | own wires | 18 | 0 |
| coral-kinds-dec-l4p-env | decode unit | ports, profile as A | 11 | 8 |
| coral-kinds-dec-l3p | decode stage | ports, 2 slots | 36 | 0 |
| coral-kinds-dec-l3p-env | decode stage | ports, profile as A, 2 slots | 22 | 16 |
| coral-kinds-dec-l2 | backend | own wires, slot 0 | 18 | 0 |
| coral-kinds-mac-l3p | MULMAC | ports | 10 | 0 |
| coral-kinds-mac-l3w | MULMAC | own wires | 10 | 0 |
| coral-kinds-mac-l2 | backend | own wires | 6 | 0 |

The decoder requirements are 9 arithmetic acceptance rules, 2 load/store
acceptance rules, 3 rejection rules and 4 EEW mapping rules, taken verbatim
from the component specs. The only text change is that `zve32x_no_fp_decode`
gains the arithmetic-opcode term, since above the ari unit non-RVV commands
also arrive. The `*-env` cases drop the four profile terms from the
acceptance antecedents and state them as assumptions guarded by the opcode.

Known effects that are not properties of these rules:

- `u_lsu_decode` holds a Yosys ROM; under the current product script its
  contents are free in the induction step, so load/store rules end
  "induction not closed" (see `docs/review/REVIEW-coral-assumption-propagation-20261103.md` §4).
- `vill_rejects_arithmetic` is refuted by the design at every level, as in the
  earlier Coral data.

Runs: `experiment/kinds-20261103/` (`prepare-all.sh`, `measure-all.sh`).

## Provenance: not an evaluation set

This set was written with knowledge of tool output, so its lowering rates are
not paper results (Leiqi, 2026-11-03). Before writing it, I ran generation on
seven probe rules (`experiment/kinds-probe-20261103/`). I then wrote the MAC
numeric rules in plain SV, without `16'(...)`, knowing that the cast style does
not print. I also designed the port / own-wire pair knowing which one lowers.
The 18 decoder rules were picked verbatim from the component specs before any
result. No rule changed after solver results. Use this set only as an internal
diagnosis of which kinds the tool handles.
