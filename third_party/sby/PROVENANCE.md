# Editable SBY source

This copy is the starting point for experimenting with ConsFlow's hierarchical
fast-refute method inside the SBY flow. It is vendored source, like hw-cbmc;
changes are tracked by the enclosing veval repository. It is not installed over
the experiment runtime.

- Upstream: <https://github.com/YosysHQ/sby>
- Commit: `b47d2829f9b23e658d03b109f0118476bc78df1b`
- Version: `v0.53-1-gb47d282`, matching the installed OSS CAD Suite SBY.
- Upstream commit subject: `work around pypy bug` (2025-05-14).
- Imported on: 2026-10-19.
- License: ISC; the original [COPYING](COPYING) and file notices are retained.
- Import: `git archive` of the commit above; 210 upstream files.
- Archive SHA-256:
  `2f4165b0d4f52d63e8b0d4b9ab0f49a4c9ec23fa2dd469441fe7fc909c999889`.

The archive's `.gittag` is empty because the shallow import has no tag objects.
The explicit commit above is the source identity. The initial import changed
only the development version string in `sbysrc/sby.py`. Subsequent changes on
`sby-fast-refute` add `sbysrc/sby_fast_refute.py`, its engine adapter, and a
dispatch entry in `sby_mode_bmc.py`. The new veval files are original BSD-3-Clause
work; existing upstream files retain their ISC notices.

## Run directly from source

From the veval root:

```bash
bash scripts/sby_dev.sh --version
bash scripts/sby_dev.sh -d experiment/sby-dev/my-case path/to/case.sby
```

The launcher reads these Python sources directly, so edits take effect without
installing or rebuilding SBY. It uses the existing OSS CAD Suite's Python,
Yosys, SMTBMC and solvers. `OSS_CAD_BIN` selects another suite;
`SBY_DEV_PYTHON` selects a Python interpreter with the `click` package installed.
Use an explicit `-d experiment/...` for generated results. Temporary files also
go under `experiment/`.

## Places to change

- `sbysrc/sby_core.py`: `SbyTask.make_model` prepares RTLIL and exports the SMT
  model. This is the entry point for preparing a selected module/cone.
- `sbysrc/sby_mode_bmc.py`: selects and starts engines for a bounded check.
- `sbysrc/sby_engine_smtbmc.py`: constructs the SMTBMC command and interprets
  its status and counterexample output.
- `../../scripts/sby_engine.py`: veval's existing product-to-SBY adapter. It
  is separate from SBY's own engine adapter above.

The incremental BMC query loop is in **Yosys**,
`backends/smt2/smtbmc.py`, and its solver interface is
`backends/smt2/smtio.py`. They are not part of this SBY import. The development
launcher currently uses the installed versions. A future custom query driver
can be selected through SBY's `--smtbmc` option or `SMTBMC` environment variable.

The import itself contained no new algorithm. The subsequent experimental
`fast_refute` BMC engine implements guarded module/port constraints, candidate
trace completion, core/ancestor refinement, and lazy definition loading. See
[FAST_REFUTE.md](FAST_REFUTE.md) for commands, measured comparisons and limits.

## Initial check

The imported source was run through `scripts/sby_dev.sh` on the unchanged
`test/tools/sby_unit_design.v` hardware corpus. A small immediate-assertion
harness encoded the existing `p_clear_zeroes`, `p_stream_sets` and
`a_no_reset` statements from `test/tools/prove_verdicts_unit.sv`.

- BMC of `p_clear_zeroes`, depth 8: PASS (bounded clean only).
- BMC of `p_stream_sets`, depth 8: FAIL, with VCD/Yosys witness/testbench output.
- Induction of `p_clear_zeroes`, depth 8: PASS, base case and induction passed.

These are startup/behavior checks, not performance measurements. Inputs,
commands, logs and SMT exports are in
`experiment/sby-development-20261019/smoke/`. The run used `prep -top smoke`
without flattening; the SMT export contains separate `sby_acc_pe` and `smoke`
state sorts and initial/hierarchy/transition predicates. This provides a small
starting case for module-level SMT selection, without yet implementing it.
