# Reusable experiment scheduling and measurement helpers

| Files | Responsibility |
|---|---|
| [AdaptivePool.cpp](AdaptivePool.cpp) / [AdaptivePool.h](AdaptivePool.h) | Adjust concurrent admission from current resource availability. |
| [CpuAffinityExec.cpp](CpuAffinityExec.cpp) | Launch a command on an assigned CPU set. |
| [MeasurementStore.cpp](MeasurementStore.cpp) | Store Job attempts, resources and result references in SQLite. |
