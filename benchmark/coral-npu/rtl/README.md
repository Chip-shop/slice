# Fixes to coral-npu, for the RVV integer subset

coral-npu is public (Google Research, Apache-2.0) but not tracked here; the
edits live as patches so they are visible and reproducible. Put a checkout —
or just its `hdl/verilog/rvv` subtree, under the same relative path — at
`src/` beside this file, and apply the patches with `patch -p1` from the
checkout root.

| patch | what |
|---|---|
| `0001-rvv_backend_mul_unit.patch` | Two reads that no conforming elaborator accepts. `rs2mul_uop_data.rs1_data` names a member `MUL_RS_t` does not have — the dispatch stage packs the scalar operand into `vs1_data` (`rvv_backend_dispatch.sv:404`) and `MUL_RS_t` carries only `rs1_data_valid`; the read is stale. And `rs2mul_uop_data.uop_index[0]` indexes a field the same struct declares as plain `logic`; 1800-2017 forbids indexing a scalar. Neither changes behaviour: the first reads the field the way dispatch wrote it, the second drops a no-op index. |

## What is excluded, and why

The netlist recipe (`netlist.sh` beside this file) drops these. Each is stated
because an exclusion that is not stated is an abstraction in disguise.

- **Floating-point units** — `rvv_backend_fma*`, `rvv_backend_fdiv*`,
  `freduction`, `sqrt7_rec7`. They instantiate `fpnew_pkg` from the vendored
  third-party CVFPU tree, which is a separate design. Excluding them is what
  makes this the **integer subset**, and the subset is what the paper must
  declare. `ZVE32F_ON` is correspondingly off, so the `EXE_UNIT_e`
  enumeration has no FMA/FCVT/FCMP/FDIV members at all.
- **`openFifo*`, `fifo_flopped*`** — parameter-as-type and `edff` port
  mismatches. Outside the instantiation closure of `RvvCore`: none appears
  in the netlist under any name, and nothing that does appear instantiates
  them. Dead code, not abstraction.

Configuration: `VLEN_128`. The design gates VLEN through `VLEN_128/256/512`
and defines nothing without one, so a build with no VLEN macro does not
elaborate at all.
