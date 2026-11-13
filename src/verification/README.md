# External checking, jobs and budgets

| Files | Responsibility |
|---|---|
| [CheckBundle.cpp](CheckBundle.cpp) | Select and run checks from an existing lowering bundle. |
| [DesignConstants.cpp](DesignConstants.cpp) | Extract constant connection information for prepared checks. |
| [GenerateJobs.cpp](GenerateJobs.cpp) | Create individual check descriptions from lowering products. |
| [JobEnvironment.cpp](JobEnvironment.cpp) / [JobEnvironment.h](JobEnvironment.h) | Read the assumptions and reset/clock context of a Job. |
| [JobSchema.cpp](JobSchema.cpp) / [JobSchema.h](JobSchema.h) / [JobSchema.inc](JobSchema.inc) | Define and validate the Job/Result interchange contracts. |
| [ProcessCommand.cpp](ProcessCommand.cpp) | Expose process supervision as a standalone command. |
| [ProcessRunner.cpp](ProcessRunner.cpp) / [ProcessRunner.h](ProcessRunner.h) | Supervise subprocesses, time/memory limits, cancellation and cleanup. |
| [ResourcePool.cpp](ResourcePool.cpp) / [ResourcePool.h](ResourcePool.h) | Coordinate machine memory admission between batch workers. |
| [ResultTables.cpp](ResultTables.cpp) | Export result tables from stored measurements. |
| [RunBatch.cpp](RunBatch.cpp) | Run a collection of independent Jobs. |
| [RunJob.cpp](RunJob.cpp) | Dispatch one Job to a supported external engine and normalize its Result. |
| [RunnerSupport.cpp](RunnerSupport.cpp) / [RunnerSupport.h](RunnerSupport.h) | Share argument, file, identity and serialization helpers. |
| [SbyCommand.cpp](SbyCommand.cpp) | Expose the SBY adapter command. |
| [SbyHarness.cpp](SbyHarness.cpp) / [SbyHarness.h](SbyHarness.h) | Prepare SBY-compatible RTL and monitor harnesses. |
| [SbyRunner.cpp](SbyRunner.cpp) / [SbyRunner.h](SbyRunner.h) | Run SBY stages and distinguish proof, base-case counterexample and unclosed induction. |
