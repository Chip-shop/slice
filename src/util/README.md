# Shared infrastructure

Subdirectories: [cli/](cli/) for command interfaces,
[database/](database/) for persisted records and source-result validation,
[experiments/](experiments/) for campaign helpers, and [yosys/](yosys/) for
Yosys integration and [verification/](yosys/verification/) for external checks.
The application flow remains in [workflow/](../workflow/).

| Files | Responsibility |
|---|---|
| [AtomicOutput.h](AtomicOutput.h) | Write output files atomically and check write/rename failures. |
| [ChildProcess.h](ChildProcess.h) | Own and reap child processes. |
| [Executable.h](Executable.h) | Find executables relative to the installation/build. |
| [GeneratedSva.h](GeneratedSva.h) | Recognize generated SVA names and wrappers. |
| [GenerationProfile.h](GenerationProfile.h) | Measure generation phases and counters. |
| [JsonEscape.h](JsonEscape.h) | Escape strings written to JSON records. |
| [Platform.h](Platform.h) | Provide platform-specific process/resource operations. |
| [ProcessGroup.h](ProcessGroup.h) | Own and clean process groups. |
| [ProcessSession.h](ProcessSession.h) | Own and clean process sessions. |
| [ProcessSessionMac.h](ProcessSessionMac.h) | Implement process-session inspection and cleanup on macOS. |
| [Sha256.h](Sha256.h) | Hash input content used by reusable artifacts. |
| [CommandRunner.cpp](CommandRunner.cpp) / [CommandRunner.h](CommandRunner.h) | Launch external commands, capture output, and handle cancellation. |
