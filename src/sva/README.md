# Shared SVA conversion

This directory converts temporal assertions into monitors used by property
lowering and the SBY frontend. It contains no model-checking engine.

- `BuechiMonitor`: property representation, Spot conversion and abort handling.
- `LocalMonitor`: assertion-local variables and violation-monitor encoding.
- `SafetyMonitor`: safety-monitor determinization.
- `Sampling`: clock-event checks and sampling-port identification.

The C++ namespace is `veval::sva`; the CMake library is `veval_sva`.
`src/frontend/SvaMonitor.cpp` uses these components to produce the Verilog
monitors consumed by SBY. `veval inspect-sva` displays the encoding for
diagnostics; the former `automaton` spelling remains an unadvertised alias
for existing scripts. Neither command runs a solver.
