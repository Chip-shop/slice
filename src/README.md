# Source guide

The directory layout groups lowering by responsibility and keeps the lower/check
application workflow separate from utility and backend integration code.

Start with `main.cpp`, then `workflow/` for `veval lower` and `veval check`.
The low-level generator is in `util/cli/LoweringCommand.cpp` and `core/`; shared assertion compilation is in `frontend/sva/`.
No directory here implements the removed embedded EBMC solver.

File names describe responsibility. Familiar terms such as SVA, SMT, SBY and Yosys are retained.
Existing command names, `consflow_*` executable names, JSON/SQLite schemas and reason codes are compatibility interfaces; they are not renamed with C++ files.

`main.cpp` dispatches commands. `GenerationConfig.h/.cpp` read generation settings.
Unit tests live in `test/`. Separate research prototypes and developer probes are no longer in this build.

## Correspondence with the paper

Aligned to the Methodology in Overleaf `origin/main` at `a6d68b2` (read on
2026-11-13). Source paths describe the current implementation; this directory
change does not add algorithms described in the paper.

| Paper step | Source location |
|---|---|
| Inferring a connectivity relation | `core/connectivity/ConnectionMap.*` |
| Symbolic dependency map | RTL assignment synthesis in `third_party/hw-cbmc/src/verilog/verilog_synthesis.cpp`; supported relations and expression rewrites in `core/Symbolic/` |
| Symbolic dependency graph | Elaborated hierarchy, `InstanceEdge`, signal aliases and propagation indexes; `core/output/HierarchyGraph.*` exports the view |
| Lowering along the graph | `core/propagation/PropertyLowering.*` |
| Module-level assumptions | `core/envionment/` |
| Order of checks and module-level verification | `workflow/VerificationWorkflow.cpp` and `util/yosys/verification/` |
| Lifting results and confirming counterexamples | `util/database/SourceCorrespondence.*`, `ProvenGuarantee.*`, `Replay.*` and `ReplayRules.cpp` |

The graph is represented by these existing structures, not a new standalone
`SymbolicDependencyGraph` class. `HierarchyGraph.cpp` is an exporter, not the
symbolic evaluator.

## util/cli

Command-line parsing and dispatch.

| Files | Responsibility |
|---|---|
| [Arguments.cpp](util/cli/Arguments.cpp) / [Arguments.h](util/cli/Arguments.h) | Parse generator/inspection arguments; reject retired embedded-solver options. |
| [CommandSupport.cpp](util/cli/CommandSupport.cpp) / [CommandSupport.h](util/cli/CommandSupport.h) | Share elaboration, naming and output helpers between commands. |
| [Commands.h](util/cli/Commands.h) | Declare command entry points. |
| [Help.cpp](util/cli/Help.cpp) | Print CLI help. |
| [InspectionCommands.cpp](util/cli/InspectionCommands.cpp) | Inspect connections, reachable signals and SVA; normalize undriven values. |
| [LoweringCommand.cpp](util/cli/LoweringCommand.cpp) | Run elaboration, property lowering and output generation. |
| [LoweringOutput.cpp](util/cli/LoweringOutput.cpp) / [LoweringOutput.h](util/cli/LoweringOutput.h) | Write lowering summaries, generated specifications and manifests. |
| [RunMetadata.cpp](util/cli/RunMetadata.cpp) / [RunMetadata.h](util/cli/RunMetadata.h) | Record effective settings and input identities. |

## frontend

RTL elaboration and expression printing. The SVA language frontend is grouped below.

| Files | Responsibility |
|---|---|
| [ElaboratedDesign.cpp](frontend/ElaboratedDesign.cpp) / [ElaboratedDesign.h](frontend/ElaboratedDesign.h) | Read SystemVerilog with the patched hw-cbmc frontend and expose the elaborated hierarchy. |
| [ExpressionPrinter.cpp](frontend/ExpressionPrinter.cpp) / [ExpressionPrinter.h](frontend/ExpressionPrinter.h) | Print typed expressions while preserving signedness and width. |
| [ModuleHarness.cpp](frontend/ModuleHarness.cpp) / [ModuleHarness.h](frontend/ModuleHarness.h) | Extract an instance interface and its elaborated design context. |
| [UndrivenSignals.cpp](frontend/UndrivenSignals.cpp) / [UndrivenSignals.h](frontend/UndrivenSignals.h) | Replace explicit unknown/don't-care constants with independent inputs. |

## frontend/sva

The SVA frontend: temporal semantics, sampling and monitor compilation.

The command entry point is [CompileSvaMonitor.cpp](frontend/sva/CompileSvaMonitor.cpp).

| Files | Responsibility |
|---|---|
| [ClockSampling.cpp](frontend/sva/ClockSampling.cpp) / [ClockSampling.h](frontend/sva/ClockSampling.h) | Check clock events and identify their sampling ports. |
| [LocalVariableMonitor.cpp](frontend/sva/LocalVariableMonitor.cpp) / [LocalVariableMonitor.h](frontend/sva/LocalVariableMonitor.h) | Compile assertions that capture values in property-local variables. |
| [PropertyMonitor.cpp](frontend/sva/PropertyMonitor.cpp) / [PropertyMonitor.h](frontend/sva/PropertyMonitor.h) | Represent source properties and compile their violation monitors, including the Spot translation. |
| [SafetyMonitor.cpp](frontend/sva/SafetyMonitor.cpp) / [SafetyMonitor.h](frontend/sva/SafetyMonitor.h) | Determinize supported safety monitors so assumptions cannot evade violations. |

## core

Property and assumption propagation, grouped into `connectivity/`, `Symbolic/`,
`propagation/`, `envionment/` and `output/`. See [the lowering guide](core/README.md).

| Files | Responsibility |
|---|---|
| [AssumptionDependencies.cpp](core/envionment/AssumptionDependencies.cpp) / [AssumptionDependencies.h](core/envionment/AssumptionDependencies.h) | Associate assumed copies with their asserting producers and saved results. |
| [ConnectionMap.cpp](core/connectivity/ConnectionMap.cpp) / [ConnectionMap.h](core/connectivity/ConnectionMap.h) | Extract instance ports, parent expressions and constant input connections. |
| [EnvironmentProfile.h](core/envionment/EnvironmentProfile.h) | Define which propagated premises a generated check receives. |
| [GeneratedSpecs.cpp](core/output/GeneratedSpecs.cpp) / [GeneratedSpecs.h](core/output/GeneratedSpecs.h) | Print module-local SVA wrappers, environment comments and optional explanation files. |
| [HierarchyGraph.cpp](core/output/HierarchyGraph.cpp) / [HierarchyGraph.h](core/output/HierarchyGraph.h) | Export the hierarchy and its property routes. |
| [LandingEligibility.cpp](core/propagation/LandingEligibility.cpp) / [LandingEligibility.h](core/propagation/LandingEligibility.h) | Decide whether a landing can be used as an obligation or assumption. |
| [PropertyLowering.cpp](core/propagation/PropertyLowering.cpp) / [PropertyLowering.h](core/propagation/PropertyLowering.h) | Map source observations across hierarchy edges and select legal landing locations. |
| [ReachabilityReport.cpp](core/output/ReachabilityReport.cpp) / [ReachabilityReport.h](core/output/ReachabilityReport.h) | Format reachability explanations and coverage summaries. |
| [SignalReachability.cpp](core/connectivity/SignalReachability.cpp) / [SignalReachability.h](core/connectivity/SignalReachability.h) | Determine which boundary signals can be represented at each instance. |

## core/Symbolic

Symbolic relations and expression rewriting, separated from propagation policy.
RTL assignment synthesis itself belongs to the patched hw-cbmc frontend;
these files consume its typed expressions. This is not the retired CVC5
mapping-inference prototype.

| Files | Responsibility |
|---|---|
| [SignalAliases.cpp](core/Symbolic/SignalAliases.cpp) / [SignalAliases.h](core/Symbolic/SignalAliases.h) | Recover exact same-net relations from elaborated equalities and signal definitions. |
| [BitRewriting.cpp](core/Symbolic/BitRewriting.cpp) / [BitRewriting.h](core/Symbolic/BitRewriting.h) | Rewrite fixed bit layouts, preserve signedness, and reverse recorded substitutions. |
| [PackedBits.h](core/Symbolic/PackedBits.h) | Reconstruct bit selections and concatenations in their original order. |
| [PropertySubstitution.cpp](core/Symbolic/PropertySubstitution.cpp) / [PropertySubstitution.h](core/Symbolic/PropertySubstitution.h) | Apply the same signal substitution to SVA and its monitor, then perform the round-trip comparison. |

## core/envionment

Generated environment and saved annotations.

| Files | Responsibility |
|---|---|
| [LocalEnvironment.cpp](core/envionment/LocalEnvironment.cpp) / [LocalEnvironment.h](core/envionment/LocalEnvironment.h) | Collect reset contracts, constant connections and recognized clamps for a local check. |
| [SavedVerdicts.cpp](core/envionment/SavedVerdicts.cpp) / [SavedVerdicts.h](core/envionment/SavedVerdicts.h) | Read/write saved verdict annotations; never invoke a solver. |
| [VerdictReport.cpp](core/envionment/VerdictReport.cpp) / [VerdictReport.h](core/envionment/VerdictReport.h) | Write result views grouped by verdict from existing records. |

## workflow

User-facing lower/check workflows.

| Files | Responsibility |
|---|---|
| [CheckCommand.cpp](workflow/CheckCommand.cpp) | Parse and start the user-facing verification command. |
| [CheckReport.cpp](workflow/CheckReport.cpp) / [CheckReport.h](workflow/CheckReport.h) | Summarize results, timing and check status. |
| [CommandProcess.cpp](workflow/CommandProcess.cpp) | Launch workflow stages with cancellation and resource ownership. |
| [Commands.h](workflow/Commands.h) | Declare the lower/check command interfaces. |
| [LoweringBundle.cpp](workflow/LoweringBundle.cpp) / [LoweringBundle.h](workflow/LoweringBundle.h) | Create and reopen reusable lowering bundles without regenerating for each check. |
| [ModelReuse.cpp](workflow/ModelReuse.cpp) / [ModelReuse.h](workflow/ModelReuse.h) | Reuse compatible prepared models and checking context. |
| [PrepareSources.cpp](workflow/PrepareSources.cpp) | Prepare typed source properties and source-context metadata. |
| [ProvenAssumptions.cpp](workflow/ProvenAssumptions.cpp) / [ProvenAssumptions.h](workflow/ProvenAssumptions.h) | Track previously proved statements available as assumptions. |
| [ReuseReport.cpp](workflow/ReuseReport.cpp) / [ReuseReport.h](workflow/ReuseReport.h) | Explain which prepared models can be reused and why. |
| [RunJournal.cpp](workflow/RunJournal.cpp) / [RunJournal.h](workflow/RunJournal.h) | Persist completed steps and restart state. |
| [SbyInput.cpp](workflow/SbyInput.cpp) | Read task options, file lists and properties from SBY input. |
| [VerificationWorkflow.cpp](workflow/VerificationWorkflow.cpp) / [VerificationWorkflow.h](workflow/VerificationWorkflow.h) | Select and sequence local/root checks and collect their outcomes. |
| [WorkflowSupport.cpp](workflow/WorkflowSupport.cpp) / [WorkflowSupport.h](workflow/WorkflowSupport.h) | Share workflow options, paths and execution helpers. |

## util/yosys/verification

External checking, jobs and budgets.

| Files | Responsibility |
|---|---|
| [CheckBundle.cpp](util/yosys/verification/CheckBundle.cpp) | Select and run checks from an existing lowering bundle. |
| [DesignConstants.cpp](util/yosys/verification/DesignConstants.cpp) | Extract constant connection information for prepared checks. |
| [GenerateJobs.cpp](util/yosys/verification/GenerateJobs.cpp) | Create individual check descriptions from lowering products. |
| [JobEnvironment.cpp](util/yosys/verification/JobEnvironment.cpp) / [JobEnvironment.h](util/yosys/verification/JobEnvironment.h) | Read the assumptions and reset/clock context of a Job. |
| [JobSchema.cpp](util/yosys/verification/JobSchema.cpp) / [JobSchema.h](util/yosys/verification/JobSchema.h) / [JobSchema.inc](util/yosys/verification/JobSchema.inc) | Define and validate the Job/Result interchange contracts. |
| [ProcessCommand.cpp](util/yosys/verification/ProcessCommand.cpp) | Expose process supervision as a standalone command. |
| [ProcessRunner.cpp](util/yosys/verification/ProcessRunner.cpp) / [ProcessRunner.h](util/yosys/verification/ProcessRunner.h) | Supervise subprocesses, time/memory limits, cancellation and cleanup. |
| [ResourcePool.cpp](util/yosys/verification/ResourcePool.cpp) / [ResourcePool.h](util/yosys/verification/ResourcePool.h) | Coordinate machine memory admission between batch workers. |
| [ResultTables.cpp](util/yosys/verification/ResultTables.cpp) | Export result tables from stored measurements. |
| [RunBatch.cpp](util/yosys/verification/RunBatch.cpp) | Run a collection of independent Jobs. |
| [RunJob.cpp](util/yosys/verification/RunJob.cpp) | Dispatch one Job to a supported external engine and normalize its Result. |
| [RunnerSupport.cpp](util/yosys/verification/RunnerSupport.cpp) / [RunnerSupport.h](util/yosys/verification/RunnerSupport.h) | Share argument, file, identity and serialization helpers. |
| [SbyCommand.cpp](util/yosys/verification/SbyCommand.cpp) | Expose the SBY adapter command. |
| [SbyHarness.cpp](util/yosys/verification/SbyHarness.cpp) / [SbyHarness.h](util/yosys/verification/SbyHarness.h) | Prepare SBY-compatible RTL and monitor harnesses. |
| [SbyRunner.cpp](util/yosys/verification/SbyRunner.cpp) / [SbyRunner.h](util/yosys/verification/SbyRunner.h) | Run SBY stages and distinguish proof, base-case counterexample and unclosed induction. |

## util/database

Relate local results to their source property.

| Files | Responsibility |
|---|---|
| [ArrayObservation.cpp](util/database/ArrayObservation.cpp) | Recover array observations from saved engine traces. |
| [FieldCorrespondence.cpp](util/database/FieldCorrespondence.cpp) | Validate bit-field symbolic correspondence records. |
| [GeneratedProperty.cpp](util/database/GeneratedProperty.cpp) / [GeneratedProperty.h](util/database/GeneratedProperty.h) | Read generated property products and their declared premises. |
| [Json.cpp](util/database/Json.cpp) / [Json.h](util/database/Json.h) | Shared JSON primitives for existing interchange records; persistent generation data use SQLite. |
| [LegacySourceMatch.cpp](util/database/LegacySourceMatch.cpp) | Read older source correspondence records where supported. |
| [LivenessTrace.cpp](util/database/LivenessTrace.cpp) | Read liveness/cycle trace information. |
| [LoweringDatabase.cpp](util/database/LoweringDatabase.cpp) / [LoweringDatabase.h](util/database/LoweringDatabase.h) | Read/query the SQLite lowering record. |
| [LoweringDatabaseWriter.cpp](util/database/LoweringDatabaseWriter.cpp) / [LoweringDatabaseWriter.h](util/database/LoweringDatabaseWriter.h) | Write lowering observations, routes and environment records to SQLite. |
| [ProofDependencies.cpp](util/database/ProofDependencies.cpp) / [ProofDependencies.h](util/database/ProofDependencies.h) | Represent dependencies between proofs, assumptions and source claims. |
| [ProvenGuarantee.cpp](util/database/ProvenGuarantee.cpp) / [ProvenGuarantee.h](util/database/ProvenGuarantee.h) | Validate a proved child statement before using it at an ancestor. |
| [RefreshResults.cpp](util/database/RefreshResults.cpp) | Refresh saved qualification/replay views. |
| [Replay.cpp](util/database/Replay.cpp) / [Replay.h](util/database/Replay.h) | Check whether a local counterexample survives at ancestors. |
| [ReplayRules.cpp](util/database/ReplayRules.cpp) | Validate replay direction, context and stopping conditions. |
| [ResultLedger.cpp](util/database/ResultLedger.cpp) / [ResultLedger.h](util/database/ResultLedger.h) | Read saved Results and associate them with their Jobs. |
| [RootSourceReader.cpp](util/database/RootSourceReader.cpp) | Recover original root-level interfaces and source assertions. |
| [SourceCorrespondence.cpp](util/database/SourceCorrespondence.cpp) / [SourceCorrespondence.h](util/database/SourceCorrespondence.h) | Match a check to its source property and context. |
| [SourcePaths.h](util/database/SourcePaths.h) | Resolve stored source/input paths. |
| [ValidateResults.cpp](util/database/ValidateResults.cpp) | Validate correspondence and environment before reporting a source-level result. |
| [YosysIdentifier.cpp](util/database/YosysIdentifier.cpp) | Encode/decode Yosys identifier spellings. |

## util/yosys

Yosys integration passes.

| Files | Responsibility |
|---|---|
| [Compat.h](util/yosys/Compat.h) | Handle Yosys API/version differences. |
| [EnvironmentPass.cpp](util/yosys/EnvironmentPass.cpp) | Analyze which parent-interface facts are absent from a local check. |
| [LivenessToSafetyPass.cpp](util/yosys/LivenessToSafetyPass.cpp) | Encode liveness obligations using the existing liveness-to-safety construction. |
| [ObservationPass.cpp](util/yosys/ObservationPass.cpp) | Expose selected design signals without changing their semantics. |
| [RelationsPass.cpp](util/yosys/RelationsPass.cpp) | Check source/target signal relations in an elaborated design. |

## util/experiments

Reusable experiment scheduling and measurement helpers.

| Files | Responsibility |
|---|---|
| [AdaptivePool.cpp](util/experiments/AdaptivePool.cpp) / [AdaptivePool.h](util/experiments/AdaptivePool.h) | Adjust concurrent admission from current resource availability. |
| [CpuAffinityExec.cpp](util/experiments/CpuAffinityExec.cpp) | Launch a command on an assigned CPU set. |
| [MeasurementStore.cpp](util/experiments/MeasurementStore.cpp) | Store Job attempts, resources and result references in SQLite. |

## util

Shared infrastructure.

| Files | Responsibility |
|---|---|
| [AtomicOutput.h](util/AtomicOutput.h) | Write output files atomically and check write/rename failures. |
| [ChildProcess.h](util/ChildProcess.h) | Own and reap child processes. |
| [Executable.h](util/Executable.h) | Find executables relative to the installation/build. |
| [GeneratedSva.h](util/GeneratedSva.h) | Recognize generated SVA names and wrappers. |
| [GenerationProfile.h](util/GenerationProfile.h) | Measure generation phases and counters. |
| [JsonEscape.h](util/JsonEscape.h) | Escape strings written to JSON records. |
| [Platform.h](util/Platform.h) | Provide platform-specific process/resource operations. |
| [ProcessGroup.h](util/ProcessGroup.h) | Own and clean process groups. |
| [ProcessSession.h](util/ProcessSession.h) | Own and clean process sessions. |
| [ProcessSessionMac.h](util/ProcessSessionMac.h) | Implement process-session inspection and cleanup on macOS. |
| [Sha256.h](util/Sha256.h) | Hash input content used by reusable artifacts. |
| [CommandRunner.cpp](util/CommandRunner.cpp) / [CommandRunner.h](util/CommandRunner.h) | Launch external commands and handle cancellation; no solving algorithm. |
