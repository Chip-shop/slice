# Source guide

Start with `main.cpp`, then `workflow/` for `veval lower` and `veval check`.
The low-level generator is in `cli/LoweringCommand.cpp` and `lowering/`; shared assertion compilation is in `sva/`.
No directory here implements the removed embedded EBMC solver.

File names describe responsibility. Familiar terms such as SVA, SMT, SBY and Yosys are retained.
Existing command names, `consflow_*` executable names, JSON/SQLite schemas and reason codes are compatibility interfaces; they are not renamed with C++ files.

`main.cpp` dispatches commands. `GenerationConfig.h/.cpp` read generation settings.
Unit tests live in `test/`; standalone developer probes live in `tools/`.

## cli

Command-line parsing and dispatch.

| Files | Responsibility |
|---|---|
| [Arguments.cpp](cli/Arguments.cpp) / [Arguments.h](cli/Arguments.h) | Parse generator/inspection arguments; reject retired embedded-solver options. |
| [CommandSupport.cpp](cli/CommandSupport.cpp) / [CommandSupport.h](cli/CommandSupport.h) | Share elaboration, naming and output helpers between commands. |
| [Commands.h](cli/Commands.h) | Declare command entry points. |
| [Help.cpp](cli/Help.cpp) | Print CLI help. |
| [InspectionCommands.cpp](cli/InspectionCommands.cpp) | Inspect connections, reachable signals and SVA; normalize undriven values. |
| [LoweringCommand.cpp](cli/LoweringCommand.cpp) | Run elaboration, property lowering and output generation. |
| [LoweringOutput.cpp](cli/LoweringOutput.cpp) / [LoweringOutput.h](cli/LoweringOutput.h) | Write lowering summaries, generated specifications and manifests. |
| [RunMetadata.cpp](cli/RunMetadata.cpp) / [RunMetadata.h](cli/RunMetadata.h) | Record effective settings and input identities. |
| [SymbolicCommands.cpp](cli/SymbolicCommands.cpp) | Expose symbolic-expression diagnostics. |
| [SymbolicProvenance.cpp](cli/SymbolicProvenance.cpp) / [SymbolicProvenance.h](cli/SymbolicProvenance.h) | Record checked relations used for symbolic lowering. |

## frontend

RTL elaboration and expression printing.

| Files | Responsibility |
|---|---|
| [CompileSvaMonitor.cpp](frontend/CompileSvaMonitor.cpp) | CLI that compiles generated assertions and assumptions into Verilog monitors for SBY. |
| [ElaboratedDesign.cpp](frontend/ElaboratedDesign.cpp) / [ElaboratedDesign.h](frontend/ElaboratedDesign.h) | Read SystemVerilog with the patched hw-cbmc frontend and expose the elaborated hierarchy. |
| [ExpressionPrinter.cpp](frontend/ExpressionPrinter.cpp) / [ExpressionPrinter.h](frontend/ExpressionPrinter.h) | Print typed expressions while preserving signedness and width. |
| [ModuleHarness.cpp](frontend/ModuleHarness.cpp) / [ModuleHarness.h](frontend/ModuleHarness.h) | Extract an instance interface and its elaborated design context. |
| [UndrivenSignals.cpp](frontend/UndrivenSignals.cpp) / [UndrivenSignals.h](frontend/UndrivenSignals.h) | Replace explicit unknown/don't-care constants with independent inputs. |

## sva

Shared assertion compilation.

| Files | Responsibility |
|---|---|
| [ClockSampling.cpp](sva/ClockSampling.cpp) / [ClockSampling.h](sva/ClockSampling.h) | Check clock events and identify their sampling ports. |
| [LocalVariableMonitor.cpp](sva/LocalVariableMonitor.cpp) / [LocalVariableMonitor.h](sva/LocalVariableMonitor.h) | Compile assertions that capture values in property-local variables. |
| [PropertyMonitor.cpp](sva/PropertyMonitor.cpp) / [PropertyMonitor.h](sva/PropertyMonitor.h) | Represent source properties and compile their violation monitors, including the Spot translation. |
| [SafetyMonitor.cpp](sva/SafetyMonitor.cpp) / [SafetyMonitor.h](sva/SafetyMonitor.h) | Determinize supported safety monitors so assumptions cannot evade violations. |

## lowering

Property and assumption propagation.

| Files | Responsibility |
|---|---|
| [AssumptionDependencies.cpp](lowering/AssumptionDependencies.cpp) / [AssumptionDependencies.h](lowering/AssumptionDependencies.h) | Associate assumed copies with their asserting producers and saved results. |
| [ConnectionMap.cpp](lowering/ConnectionMap.cpp) / [ConnectionMap.h](lowering/ConnectionMap.h) | Extract instance ports, parent expressions and constant input connections. |
| [CorrespondenceReport.cpp](lowering/CorrespondenceReport.cpp) / [CorrespondenceReport.h](lowering/CorrespondenceReport.h) | Write reports explaining source-to-local correspondence. |
| [EnvironmentProfile.h](lowering/EnvironmentProfile.h) | Define which propagated premises a generated check receives. |
| [GeneratedSpecs.cpp](lowering/GeneratedSpecs.cpp) / [GeneratedSpecs.h](lowering/GeneratedSpecs.h) | Print module-local SVA wrappers, environment comments and optional explanation files. |
| [HierarchyGraph.cpp](lowering/HierarchyGraph.cpp) / [HierarchyGraph.h](lowering/HierarchyGraph.h) | Export the hierarchy and its property routes. |
| [LandingEligibility.cpp](lowering/LandingEligibility.cpp) / [LandingEligibility.h](lowering/LandingEligibility.h) | Decide whether a landing can be used as an obligation or assumption. |
| [LogicPropagation.cpp](lowering/LogicPropagation.cpp) / [LogicPropagation.h](lowering/LogicPropagation.h) | Use checked combinational relations to extend port-only lowering. |
| [PackedBits.h](lowering/PackedBits.h) | Describe packed bit ranges used by connection and expression mapping. |
| [PropertyLowering.cpp](lowering/PropertyLowering.cpp) / [PropertyLowering.h](lowering/PropertyLowering.h) | Map source observations across hierarchy edges and select legal landing locations. |
| [ReachabilityReport.cpp](lowering/ReachabilityReport.cpp) / [ReachabilityReport.h](lowering/ReachabilityReport.h) | Format reachability explanations and coverage summaries. |
| [SignalReachability.cpp](lowering/SignalReachability.cpp) / [SignalReachability.h](lowering/SignalReachability.h) | Determine which boundary signals can be represented at each instance. |

## symbolic

Combinational expression and bit-field reasoning.

| Files | Responsibility |
|---|---|
| [BitFieldLowering.cpp](symbolic/BitFieldLowering.cpp) / [BitFieldLowering.h](symbolic/BitFieldLowering.h) | Rewrite selected bit fields, preserve temporal structure and check mapping obligations. |
| [SymbolicEvaluator.cpp](symbolic/SymbolicEvaluator.cpp) / [SymbolicEvaluator.h](symbolic/SymbolicEvaluator.h) | Recover and validate combinational signal relations. |

## artifacts

Generated environment and saved annotations.

| Files | Responsibility |
|---|---|
| [LocalEnvironment.cpp](artifacts/LocalEnvironment.cpp) / [LocalEnvironment.h](artifacts/LocalEnvironment.h) | Collect reset contracts, constant connections and recognized clamps for a local check. |
| [SavedVerdicts.cpp](artifacts/SavedVerdicts.cpp) / [SavedVerdicts.h](artifacts/SavedVerdicts.h) | Read/write saved verdict annotations; never invoke a solver. |
| [VerdictReport.cpp](artifacts/VerdictReport.cpp) / [VerdictReport.h](artifacts/VerdictReport.h) | Write result views grouped by verdict from existing records. |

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

## verification

External checking, jobs and budgets.

| Files | Responsibility |
|---|---|
| [CheckBundle.cpp](verification/CheckBundle.cpp) | Select and run checks from an existing lowering bundle. |
| [DesignConstants.cpp](verification/DesignConstants.cpp) | Extract constant connection information for prepared checks. |
| [GenerateJobs.cpp](verification/GenerateJobs.cpp) | Create individual check descriptions from lowering products. |
| [JobEnvironment.cpp](verification/JobEnvironment.cpp) / [JobEnvironment.h](verification/JobEnvironment.h) | Read the assumptions and reset/clock context of a Job. |
| [JobSchema.cpp](verification/JobSchema.cpp) / [JobSchema.h](verification/JobSchema.h) / [JobSchema.inc](verification/JobSchema.inc) | Define and validate the Job/Result interchange contracts. |
| [ProcessCommand.cpp](verification/ProcessCommand.cpp) | Expose process supervision as a standalone command. |
| [ProcessRunner.cpp](verification/ProcessRunner.cpp) / [ProcessRunner.h](verification/ProcessRunner.h) | Supervise subprocesses, time/memory limits, cancellation and cleanup. |
| [ResourcePool.cpp](verification/ResourcePool.cpp) / [ResourcePool.h](verification/ResourcePool.h) | Coordinate machine memory admission between batch workers. |
| [ResultTables.cpp](verification/ResultTables.cpp) | Export result tables from stored measurements. |
| [RunBatch.cpp](verification/RunBatch.cpp) | Run a collection of independent Jobs. |
| [RunJob.cpp](verification/RunJob.cpp) | Dispatch one Job to a supported external engine and normalize its Result. |
| [RunnerSupport.cpp](verification/RunnerSupport.cpp) / [RunnerSupport.h](verification/RunnerSupport.h) | Share argument, file, identity and serialization helpers. |
| [SbyCommand.cpp](verification/SbyCommand.cpp) | Expose the SBY adapter command. |
| [SbyHarness.cpp](verification/SbyHarness.cpp) / [SbyHarness.h](verification/SbyHarness.h) | Prepare SBY-compatible RTL and monitor harnesses. |
| [SbyRunner.cpp](verification/SbyRunner.cpp) / [SbyRunner.h](verification/SbyRunner.h) | Run SBY stages and distinguish proof, base-case counterexample and unclosed induction. |

## result_validation

Relate local results to their source property.

| Files | Responsibility |
|---|---|
| [ArrayObservation.cpp](result_validation/ArrayObservation.cpp) | Recover array observations from saved engine traces. |
| [FieldCorrespondence.cpp](result_validation/FieldCorrespondence.cpp) | Validate bit-field symbolic correspondence records. |
| [GeneratedProperty.cpp](result_validation/GeneratedProperty.cpp) / [GeneratedProperty.h](result_validation/GeneratedProperty.h) | Read generated property products and their declared premises. |
| [Json.cpp](result_validation/Json.cpp) / [Json.h](result_validation/Json.h) | Shared JSON primitives for existing interchange records; persistent generation data use SQLite. |
| [LegacySourceMatch.cpp](result_validation/LegacySourceMatch.cpp) | Read older source correspondence records where supported. |
| [LivenessTrace.cpp](result_validation/LivenessTrace.cpp) | Read liveness/cycle trace information. |
| [LoweringDatabase.cpp](result_validation/LoweringDatabase.cpp) / [LoweringDatabase.h](result_validation/LoweringDatabase.h) | Read/query the SQLite lowering record. |
| [LoweringDatabaseWriter.cpp](result_validation/LoweringDatabaseWriter.cpp) / [LoweringDatabaseWriter.h](result_validation/LoweringDatabaseWriter.h) | Write lowering observations, routes and environment records to SQLite. |
| [ProofDependencies.cpp](result_validation/ProofDependencies.cpp) / [ProofDependencies.h](result_validation/ProofDependencies.h) | Represent dependencies between proofs, assumptions and source claims. |
| [ProvenGuarantee.cpp](result_validation/ProvenGuarantee.cpp) / [ProvenGuarantee.h](result_validation/ProvenGuarantee.h) | Validate a proved child statement before using it at an ancestor. |
| [RefreshResults.cpp](result_validation/RefreshResults.cpp) | Refresh saved qualification/replay views. |
| [Replay.cpp](result_validation/Replay.cpp) / [Replay.h](result_validation/Replay.h) | Check whether a local counterexample survives at ancestors. |
| [ReplayRules.cpp](result_validation/ReplayRules.cpp) | Validate replay direction, context and stopping conditions. |
| [ResultLedger.cpp](result_validation/ResultLedger.cpp) / [ResultLedger.h](result_validation/ResultLedger.h) | Read saved Results and associate them with their Jobs. |
| [RootSourceReader.cpp](result_validation/RootSourceReader.cpp) | Recover original root-level interfaces and source assertions. |
| [SourceCorrespondence.cpp](result_validation/SourceCorrespondence.cpp) / [SourceCorrespondence.h](result_validation/SourceCorrespondence.h) | Match a check to its source property and context. |
| [SourcePaths.h](result_validation/SourcePaths.h) | Resolve stored source/input paths. |
| [ValidateResults.cpp](result_validation/ValidateResults.cpp) | Validate correspondence and environment before reporting a source-level result. |
| [YosysIdentifier.cpp](result_validation/YosysIdentifier.cpp) | Encode/decode Yosys identifier spellings. |

## bmc

Optional incremental SMT checking backend.

| Files | Responsibility |
|---|---|
| [BoundedSearch.cpp](bmc/BoundedSearch.cpp) / [BoundedSearch.h](bmc/BoundedSearch.h) | Bounded search with counterexample completion and context refinement. |
| [CMakeLists.txt](bmc/CMakeLists.txt) | Build the backend and its dedicated regression tests. |
| [ModuleContext.cpp](bmc/ModuleContext.cpp) / [ModuleContext.h](bmc/ModuleContext.h) | Construct and validate a relaxed module context. |
| [RunTask.cpp](bmc/RunTask.cpp) / [RunTask.h](bmc/RunTask.h) | Execute a task using the selected backend. |
| [SbyConfig.cpp](bmc/SbyConfig.cpp) / [SbyConfig.h](bmc/SbyConfig.h) | Read SBY settings used by task execution. |
| [SmtDesignModel.cpp](bmc/SmtDesignModel.cpp) / [SmtDesignModel.h](bmc/SmtDesignModel.h) | Read the Yosys SMT model and its hierarchy metadata. |
| [SmtExpression.cpp](bmc/SmtExpression.cpp) / [SmtExpression.h](bmc/SmtExpression.h) | Parse and inspect SMT-LIB expressions. |
| [SolverSession.cpp](bmc/SolverSession.cpp) / [SolverSession.h](bmc/SolverSession.h) | Manage incremental external SMT solver sessions. |
| [TaskBackend.cpp](bmc/TaskBackend.cpp) / [TaskBackend.h](bmc/TaskBackend.h) | Prepare/select the SBY or incremental backend. |
| [TaskContext.cpp](bmc/TaskContext.cpp) / [TaskContext.h](bmc/TaskContext.h) | Select and prepare module contexts. |
| [TaskIO.cpp](bmc/TaskIO.cpp) / [TaskIO.h](bmc/TaskIO.h) | Handle task files and immutable input records. |
| [TaskProcess.cpp](bmc/TaskProcess.cpp) / [TaskProcess.h](bmc/TaskProcess.h) | Launch task subprocesses and record their status. |
| [TaskReport.cpp](bmc/TaskReport.cpp) / [TaskReport.h](bmc/TaskReport.h) | Write the task outcome and measurements. |
| [TaskSpec.cpp](bmc/TaskSpec.cpp) / [TaskSpec.h](bmc/TaskSpec.h) | Read the task's properties and observation set. |
| [TaskSupervisor.cpp](bmc/TaskSupervisor.cpp) | Supervise task workers and their resources. |
| [TaskWorker.cpp](bmc/TaskWorker.cpp) | Run individual checks inside an owned worker. |
| [VerificationTask.cpp](bmc/VerificationTask.cpp) / [VerificationTask.h](bmc/VerificationTask.h) | Define task options, ownership and dispatch. |
| [main.cpp](bmc/main.cpp) | Entry point for the standalone veval-fast-refute helper. |

## yosys

Yosys integration passes.

| Files | Responsibility |
|---|---|
| [Compat.h](yosys/Compat.h) | Handle Yosys API/version differences. |
| [EnvironmentPass.cpp](yosys/EnvironmentPass.cpp) | Analyze which parent-interface facts are absent from a local check. |
| [LivenessToSafetyPass.cpp](yosys/LivenessToSafetyPass.cpp) | Encode liveness obligations using the existing liveness-to-safety construction. |
| [ModuleContextPass.cpp](yosys/ModuleContextPass.cpp) | Prepare a selected module context for checking. |
| [ObservationPass.cpp](yosys/ObservationPass.cpp) | Expose selected design signals without changing their semantics. |
| [RelationsPass.cpp](yosys/RelationsPass.cpp) | Check source/target signal relations in an elaborated design. |

## experiments

Reusable experiment scheduling and measurement helpers.

| Files | Responsibility |
|---|---|
| [AdaptivePool.cpp](experiments/AdaptivePool.cpp) / [AdaptivePool.h](experiments/AdaptivePool.h) | Adjust concurrent admission from current resource availability. |
| [CpuAffinityExec.cpp](experiments/CpuAffinityExec.cpp) | Launch a command on an assigned CPU set. |
| [MeasurementStore.cpp](experiments/MeasurementStore.cpp) | Store Job attempts, resources and result references in SQLite. |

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
