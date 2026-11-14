# Imported hw-cbmc symbolic evaluation

These files are third-party code, including the already recorded Veval frontend
patches. Moving them into `src/` does not make the upstream implementation an
original contribution of Veval.

| Current file | Original file in hw-cbmc |
|---|---|
| `HwCbmcVerilogSynthesis.cpp` | `src/verilog/verilog_synthesis.cpp` |
| `HwCbmcVerilogSynthesis.h` | `src/verilog/verilog_synthesis.h` |
| `HwCbmcVerilogSynthesisClass.h` | `src/verilog/verilog_synthesis_class.h` |

Upstream: [diffblue/hw-cbmc](https://github.com/diffblue/hw-cbmc), commit
`1a4ffdbffae877b7a7c1bf908de82ed07eafc858`.
The existing local patches are listed in
[the vendor provenance](../../../third_party/hw-cbmc/PROVENANCE.md).

The original author headers are retained. The applicable hw-cbmc licence is
BSD-3-Clause, reproduced without changes in [LICENSE.hw-cbmc](LICENSE.hw-cbmc).
Source redistributions retain the copyright notice, conditions and disclaimer;
binary redistributions reproduce them in accompanying documentation/materials.
The copyright holders' and contributors' names cannot be used for endorsement
without permission. A filename attribution alone does not replace these terms.

## Build arrangement

The old three vendor paths now forward to these files. The existing vendor Make
build still creates `verilog.a`, and Veval links that archive as before: there
is one implementation, with no new solver or second compilation of this code.
`make build` rebuilds the archive. CMake also checks the relocated files for
staleness so that changing them cannot silently reuse an old archive.

The 2026-11-14 relocation changes file locations, notices and include paths
only. It preserves all existing algorithm code, public function names and
frontend behaviour. Parser, type checker and shared IR dependencies remain in
`third_party/`; this is a relocation of the synthesis unit, not removal of the
frontend dependency.

## Separate CBMC dependency

The bundled CBMC revision `7483d0de40b2f39850f4f5ba5dd9c6e38f959e31`
has a [four-clause BSD licence](../../../third_party/hw-cbmc/lib/cbmc/LICENSE),
including its advertising acknowledgement clause. Its licence is not the same
as hw-cbmc's three-clause licence. Both original licence files remain intact.

This product includes software developed by Daniel Kroening,
Edmund Clarke,
Computer Science Department, University of Oxford
Computer Science Department, Carnegie Mellon University
