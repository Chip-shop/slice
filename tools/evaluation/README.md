# Evaluation utilities

Native campaign measurement, CPU affinity and adaptive admission helpers.
These are separate executables used by experiment scripts; moving their source
here does not remove their build targets or change running campaigns. Generated
measurements still belong in the repository's `experiment/` directory.

| Files | Responsibility |
|---|---|
| [AdjustConcurrency.cpp](AdjustConcurrency.cpp) / [AdjustConcurrency.h](AdjustConcurrency.h) | Adjust concurrent admission from current resource availability. |
| [CpuAffinityExec.cpp](CpuAffinityExec.cpp) | Launch a command on an assigned CPU set. |
| [StoreExperimentMeasurements.cpp](StoreExperimentMeasurements.cpp) | Store Job attempts, resources and result references in SQLite. |
