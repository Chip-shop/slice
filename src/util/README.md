# Shared infrastructure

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
