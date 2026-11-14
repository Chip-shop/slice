# Symbolic relations and expression rewriting

| Files | Responsibility |
|---|---|
| `SignalAliases.*` | Read typed same-net equalities and definitions, including width-preserving views. |
| `BitRewriting.*` | Rebuild reads through fixed bit layouts, handle complements and signedness, and reverse rebases. |
| `PackedBits.h` | Pack selected bits into ordered slices and concatenations. |
| `PropertySubstitution.*` | Substitute design signals in both source SVA and its monitor, and compare a reversed substitution with the original. |

These are the existing rewriting operations extracted from `PropertyLowering.cpp`
and `PropertyMonitor.cpp`; signal aliases came from `ConnectionMap.cpp`.
Propagation location and stopping policy remain in `propagation/`.
SVA language semantics and monitor construction remain in `frontend/sva/`.

## Relation to the paper

The paper's symbolic dependency analysis spans frontend synthesis and the
relations consumed here. RTL assignment evaluation, conditional merges and
register boundaries are handled by the imported
[HwCbmcVerilogSynthesis.cpp](../../frontend/rtl/HwCbmcVerilogSynthesis.cpp)
through [ElaboratedDesign.cpp](../../frontend/rtl/ElaboratedDesign.cpp).
The implementation and headers were relocated without algorithm changes;
[provenance and licence](../../frontend/rtl/HwCbmcProvenance.md) identify the source.
This directory does not introduce a new general dependency-map algorithm.

The separate CVC5 mapping-inference prototype remains in the ignored
`research-extras/` archive and is not enabled by this reorganization.
