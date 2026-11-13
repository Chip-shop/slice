# RTL elaboration and expression printing

| Files | Responsibility |
|---|---|
| [CompileSvaMonitor.cpp](CompileSvaMonitor.cpp) | CLI that compiles generated assertions and assumptions into Verilog monitors for SBY. |
| [ElaboratedDesign.cpp](ElaboratedDesign.cpp) / [ElaboratedDesign.h](ElaboratedDesign.h) | Read SystemVerilog with the patched hw-cbmc frontend and expose the elaborated hierarchy. |
| [ExpressionPrinter.cpp](ExpressionPrinter.cpp) / [ExpressionPrinter.h](ExpressionPrinter.h) | Print typed expressions while preserving signedness and width. |
| [ModuleHarness.cpp](ModuleHarness.cpp) / [ModuleHarness.h](ModuleHarness.h) | Extract an instance interface and its elaborated design context. |
| [UndrivenSignals.cpp](UndrivenSignals.cpp) / [UndrivenSignals.h](UndrivenSignals.h) | Replace explicit unknown/don't-care constants with independent inputs. |
