# Command-line parsing and dispatch

| Files | Responsibility |
|---|---|
| [Arguments.cpp](Arguments.cpp) / [Arguments.h](Arguments.h) | Parse generator/inspection arguments; reject retired embedded-solver options. |
| [CommandSupport.cpp](CommandSupport.cpp) / [CommandSupport.h](CommandSupport.h) | Share elaboration, naming and output helpers between commands. |
| [Commands.h](Commands.h) | Declare command entry points. |
| [Help.cpp](Help.cpp) | Print CLI help. |
| [InspectionCommands.cpp](InspectionCommands.cpp) | Inspect connections, reachable signals and SVA; normalize undriven values. |
| [LoweringCommand.cpp](LoweringCommand.cpp) | Run elaboration, property lowering and output generation. |
| [LoweringOutput.cpp](LoweringOutput.cpp) / [LoweringOutput.h](LoweringOutput.h) | Write lowering summaries, generated specifications and manifests. |
| [RunMetadata.cpp](RunMetadata.cpp) / [RunMetadata.h](RunMetadata.h) | Record effective settings and input identities. |
| [SymbolicCommands.cpp](SymbolicCommands.cpp) | Expose symbolic-expression diagnostics. |
| [SymbolicProvenance.cpp](SymbolicProvenance.cpp) / [SymbolicProvenance.h](SymbolicProvenance.h) | Record checked relations used for symbolic lowering. |
