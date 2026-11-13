# User-facing lower/check workflows

| Files | Responsibility |
|---|---|
| [CheckCommand.cpp](CheckCommand.cpp) | Parse and start the user-facing verification command. |
| [CheckReport.cpp](CheckReport.cpp) / [CheckReport.h](CheckReport.h) | Summarize results, timing and check status. |
| [CommandProcess.cpp](CommandProcess.cpp) | Launch workflow stages with cancellation and resource ownership. |
| [Commands.h](Commands.h) | Declare the lower/check command interfaces. |
| [LoweringBundle.cpp](LoweringBundle.cpp) / [LoweringBundle.h](LoweringBundle.h) | Create and reopen reusable lowering bundles without regenerating for each check. |
| [ModelReuse.cpp](ModelReuse.cpp) / [ModelReuse.h](ModelReuse.h) | Reuse compatible prepared models and checking context. |
| [PrepareSources.cpp](PrepareSources.cpp) | Prepare typed source properties and source-context metadata. |
| [ProvenAssumptions.cpp](ProvenAssumptions.cpp) / [ProvenAssumptions.h](ProvenAssumptions.h) | Track previously proved statements available as assumptions. |
| [ReuseReport.cpp](ReuseReport.cpp) / [ReuseReport.h](ReuseReport.h) | Explain which prepared models can be reused and why. |
| [RunJournal.cpp](RunJournal.cpp) / [RunJournal.h](RunJournal.h) | Persist completed steps and restart state. |
| [SbyInput.cpp](SbyInput.cpp) | Read task options, file lists and properties from SBY input. |
| [VerificationWorkflow.cpp](VerificationWorkflow.cpp) / [VerificationWorkflow.h](VerificationWorkflow.h) | Select and sequence local/root checks and collect their outcomes. |
| [WorkflowSupport.cpp](WorkflowSupport.cpp) / [WorkflowSupport.h](WorkflowSupport.h) | Share workflow options, paths and execution helpers. |
