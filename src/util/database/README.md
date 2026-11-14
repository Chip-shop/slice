# Relate local results to their source property

| Files | Responsibility |
|---|---|
| [ArrayObservation.cpp](ArrayObservation.cpp) | Recover array observations from saved engine traces. |
| [FieldCorrespondence.cpp](FieldCorrespondence.cpp) | Validate bit-field symbolic correspondence records. |
| [GeneratedProperty.cpp](GeneratedProperty.cpp) / [GeneratedProperty.h](GeneratedProperty.h) | Read generated property products and their declared premises. |
| [Json.cpp](Json.cpp) / [Json.h](Json.h) | Shared JSON primitives for existing interchange records; persistent generation data use SQLite. |
| [LegacySourceMatch.cpp](LegacySourceMatch.cpp) | Read older source correspondence records where supported. |
| [LivenessTrace.cpp](LivenessTrace.cpp) | Read liveness/cycle trace information. |
| [LoweringDatabase.cpp](LoweringDatabase.cpp) / [LoweringDatabase.h](LoweringDatabase.h) | Read/query the SQLite lowering record. |
| [LoweringDatabaseWriter.cpp](LoweringDatabaseWriter.cpp) / [LoweringDatabaseWriter.h](LoweringDatabaseWriter.h) | Write lowering observations, routes and environment records to SQLite. |
| [ProofDependencies.cpp](ProofDependencies.cpp) / [ProofDependencies.h](ProofDependencies.h) | Represent dependencies between proofs, assumptions and source claims. |
| [ProvenGuarantee.cpp](ProvenGuarantee.cpp) / [ProvenGuarantee.h](ProvenGuarantee.h) | Validate a proved child statement before using it at an ancestor. |
| [RefreshResults.cpp](RefreshResults.cpp) | Refresh saved qualification/replay views. |
| [Replay.cpp](Replay.cpp) / [Replay.h](Replay.h) | Check whether a local counterexample survives at ancestors. |
| [ReplayRules.cpp](ReplayRules.cpp) | Validate replay direction, context and stopping conditions. |
| [ResultLedger.cpp](ResultLedger.cpp) / [ResultLedger.h](ResultLedger.h) | Read saved Results and associate them with their Jobs. |
| [RootSourceReader.cpp](RootSourceReader.cpp) | Recover original root-level interfaces and source assertions. |
| [SourceCorrespondence.cpp](SourceCorrespondence.cpp) / [SourceCorrespondence.h](SourceCorrespondence.h) | Match a check to its source property and context. |
| [SourcePaths.h](SourcePaths.h) | Resolve stored source/input paths. |
| [ValidateResults.cpp](ValidateResults.cpp) | Validate correspondence and environment before reporting a source-level result. |
| [YosysIdentifier.cpp](YosysIdentifier.cpp) | Encode/decode Yosys identifier spellings. |
