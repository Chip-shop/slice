# NVDLA nv_full

This benchmark uses NVIDIA's public `nvdla/hw` **nvdlav1**, pinned to
`8e06b1b9d85aab65b40d43d08eec5ea4681ff715`. The root is `NV_nvdla` and the
boundary specification is `spec/nvdla_spec.sv` (`nvdla_spec`). It includes
INT8/INT16/FP16, both memory interfaces, and the vendor functional RAM arrays.

The source suite now contains **200 assertions**, plus eight host/software
assumptions and one initial reset contract. The original 45 assertions and
nine assumptions are unchanged. Like the PLENA and Coral specifications,
the suite separates interface promises, configuration/state requirements,
reset behavior, and software obligations.

| Assertion family | Count |
|---|---:|
| DBB/CVSRAM request persistence and address alignment | 10 |
| Enabled-bank configuration protection | 24 |
| Enable persistence until completion | 24 |
| Reset returns both banks and consumer to idle | 12 |
| Completion/consumer transitions and bank release | 48 |
| Status, producer/consumer pointer, operation-enable readback | 36 |
| Configuration-register readback | 46 |
| **Total source assertions** | **200** |

The register contracts cover CDMA, CSC, CMAC A/B, CACC, SDP and SDP RDMA,
PDP and PDP RDMA, CDP and CDP RDMA, and RUBIK. Common contracts are instantiated
on independent register interfaces; these are not 200 different templates.
Each readback obligation covers one whole register and its documented readable
fields, including producer-bank selection. Reserved bits are masked out.
No per-bit assertions or renamed copies are added to reach the count.

Behavioral promises come from NVIDIA's architectural specification and
programming guide. Detailed register offsets, masks, bit positions and status
enumerations come from the pinned upstream `cmod/include/arnvdla.h`.
Readback entries therefore carry `design-declaration` provenance and
`evidence_independence: false`; they are representation checks, not independent
algorithmic specifications. RTL declarations supply the concrete names and
widths only. The source file carries each family's references and bindings.
This suite is not complete AXI transaction checking or a specification of
the whole neural computation. Its size does not imply a harder solver problem.

The 200-assertion study is separate from the earlier 45-assertion examples:
`experiment/nvdla-200-20261030/`. See
`docs/archive/closed-20261103/report/REPORT-nvdla-200-20261030.md` for validation and generation status.

## Model choices

- NVIDIA's `EMULATION` RAM branch retains storage, read and write behavior;
  it omits MBIST, scan and redundancy circuitry. The detailed physical model
  uses latch-array writes unsupported by the current frontend.
- `DESIGNWARE_NOEXIST` selects NVIDIA's supplied arithmetic implementations.
  The bounded-loop compatibility patch changes the spelling of its
  leading-sign detector, with original-versus-patched tests retained.
- The declared platform connects CSB and core to one external clock. DFT
  controls and RAM power controls are inactive; normal clock gates remain.
  Asynchronous CDC between different external clocks is outside this setup.
- Negative-edge flops, gated clocks and RAM latches are real. Verification
  uses **`smtbmc-multiclock`**, which retains their event semantics through
  SBY's `clk2fflogic`. Source formal statements and witnesses are edge-sampled.
  There is no assumed fixed number of global steps between clock events.
  BMC/induction bounds therefore count global steps, not full core cycles.
- The checked point-window encoder tracks asynchronous `disable iff` pulses
  between samples. Other multiclock abort shapes and liveness are refused;
  they must not be silently checked with single-clock semantics.
- No RAM or computation module is blackboxed. Existing vendor assertions
  and simulation timing annotations are not included in the generated RTL.

## Reproduce

Run from the veval root. All outputs, including the upstream checkout, stay
under `experiment/nvdla-20261029/`.

```sh
benchmark/NVDLA/rtl/netlist.sh
benchmark/NVDLA/rtl/check_compat.sh
CONSFLOW_BUILD_DIR=experiment/nvdla-20261029/build \
  benchmark/NVDLA/rtl/check_clocks.sh
```

The earlier 45-assertion input snapshots are not refreshed by editing the
source suite. The expanded suite has a source-validation entry. It elaborates
the complete chip and converts all 200 source assertions and nine assumptions.
It does not run propagation, solvers, or the Deepest/All depth matrix.

```sh
CONSFLOW_BUILD_DIR=experiment/nvdla-20261029/build \
  bash benchmark/NVDLA/run.sh check-spec experiment/nvdla-200-20261030
```

The generation trial was stopped at about 200 GiB of generator RSS, before
producing complete coverage or Jobs. Three smaller CMAC probes also found
that the source's raw `rstn` does not cross the reset synchronizer as an exact
`disable iff` relation. Their bodies arrive at the register block, but their
reset condition does not; the tool correctly refuses these local properties.
The general `prepare`/`prepare-top` entries report these unresolved issues.
Top additionally uses `dla_core_clk`, while register blocks use
`nvdla_core_clk`; the matrix needs correct per-module clock selection. The
CSC-subsystem example's own reset/clock boundary does not establish full-chip
lowering support. Do not substitute a guessed virtual `clk` or rewrite the
source reset condition merely to increase the number of local Jobs.

`netlist.sh` needs the OSS CAD Suite's Yosys, Icarus Verilog,
`make`, Perl, Git and `patch`. It invokes the vendor's RTL preprocessing
recipes; it does not require the proprietary DesignWare package or build
the unrelated SystemC simulation environment. Override `OSS_CAD_BIN` if
needed. The source and netlist recipes do not install packages system-wide.
The native Verilog frontend elaborates the actual chip parameters before
converting processes; it keeps module hierarchy and array memories. A Slang
preflight exposed duplicate drivers on exported static-function temporaries,
so that rejected netlist is not used for verification.

The native runtime must include `smtbmc-multiclock` support. The integration
study builds it separately under its output directory, leaving other runs'
binaries intact. `check_clocks.sh` uses the actual NVIDIA clock gate and
reset synchronizer, including failing controls with known answers.

An experiment is not complete merely because RTL elaboration succeeds.
Current progress, measured checks and remaining integration work are in
`docs/tasks/TASK-nvdla-benchmark.md`.

The initial integration example was a CSC subsystem check.
`rtl/extract_csc.sh` extracts the concrete
CSC closure verbatim from the full chip netlist and binds the documented
configuration-lock promise in `spec/csc_example_properties.svh`. Its reset
contract is at the CSC input. Results belong to the CSC subsystem scope,
not to a completed whole-chip verification campaign.

The example uses `veval transport --clock nvdla_core_clk`. This explicitly
selects the actual one-bit input port in every product carrying properties;
it does not create a new clock or change the DUT. The native SBY encoder
uses the same port for history registers, monitors and sampled premises.
`example.sh prepare` also checks all three clocks against the source clock
through the saved RTL port bindings. Different names at different modules
currently require separate generation invocations; `--clock` is one local
port name, not a clock-domain or gated-clock equivalence assertion.

```sh
bash benchmark/NVDLA/example.sh generate
# Freeze the updated private runtime image before preparing the run.
bash benchmark/NVDLA/example.sh prepare
bash benchmark/NVDLA/example.sh run
bash benchmark/NVDLA/example.sh report
```

The next authorized example checks the existing property at the **complete
NV_nvdla top**, including its actual reset synchronization and all functional
connections. It reads the unchanged full-chip spec/netlist from `inputs/`,
keeps all nine source assumptions including the initial reset contract,
and selects only `csc_bank0_configuration_locked`. Prepare with
`example.sh top-generate`, package the private runtime in `top-example/image`,
then use `top-prepare`, `top-run`, and `top-report`. Only one solver Job is
selected, at `nvdla_spec.u_dut`; CSC-only results remain separate.

Top generation uses `--clock dla_core_clk --product-instance nvdla_spec.u_dut`.
The export selector changes only which products are written. The benchmark's
`rtl/bind_top_platform.sh` restores the source wrapper's shared core/CSB
clock and ten constant DUT connections before generating the Job. Physical
ties matter between sampling edges, so sampled design-fact assumptions
alone are insufficient. Property and assumption bodies are unchanged;
the unadjusted product is retained as `generator-product.sv`.

The updated native runtime omits diagnostic waveform/witness dumps for
failed induction steps. Base-case counterexample traces still undergo
the normal premise audit. This affects diagnostic overhead, not the proof
formula, solver, induction depths or per-Job budget; earlier measurements
keep their original output policy and wall time.
