# RTL and SVA frontends

| Files | Responsibility |
|---|---|
| [ElaboratedDesign.cpp](ElaboratedDesign.cpp) / [ElaboratedDesign.h](ElaboratedDesign.h) | Read SystemVerilog with the patched hw-cbmc frontend and expose the elaborated hierarchy. |
| [ExpressionPrinter.cpp](ExpressionPrinter.cpp) / [ExpressionPrinter.h](ExpressionPrinter.h) | Print typed expressions while preserving signedness and width. |
| [ModuleHarness.cpp](ModuleHarness.cpp) / [ModuleHarness.h](ModuleHarness.h) | Extract an instance interface and its elaborated design context. |
| [UndrivenSignals.cpp](UndrivenSignals.cpp) / [UndrivenSignals.h](UndrivenSignals.h) | Replace explicit unknown/don't-care constants with independent inputs. |

[sva/](sva/) handles assertion semantics, sampling, local variables and monitor
compilation. Signal substitutions across module boundaries live in
[core/Symbolic/](../core/Symbolic/).
