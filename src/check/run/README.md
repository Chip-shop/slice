# Check execution and scheduling

Run individual or batched Jobs, coordinate resources and sequence the complete
verification flow. The external SBY adapter is in [util/sby](../../util/sby/), while
OS process supervision is in [../../util/process/](../../util/process/).

| Files | Responsibility |
|---|---|
| [RunPropertyChecks.cpp](RunPropertyChecks.cpp) / [RunPropertyChecks.h](RunPropertyChecks.h) | Select and sequence local/root checks and collect their outcomes. |
| [CheckMemoryAdmission.cpp](CheckMemoryAdmission.cpp) / [CheckMemoryAdmission.h](CheckMemoryAdmission.h) | Admit batch checks using the shared memory budget, worker count and observed usage. |
| [RunBatch.cpp](RunBatch.cpp) | Run a collection of independent Jobs. |
| [RunJob.cpp](RunJob.cpp) | Dispatch one Job to a supported external engine and normalize its Result. |
