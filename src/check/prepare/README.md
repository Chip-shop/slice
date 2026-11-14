# Check preparation

Create and validate Jobs from lowering products, including their assumptions,
clock/reset context and design constants. Running them is handled by [../run/](../run/).

| Files | Responsibility |
|---|---|
| [ResolveEnumConstants.cpp](ResolveEnumConstants.cpp) | Resolve compilation-unit enum constants using the same frontend and source context as lowering. |
| [GenerateJobs.cpp](GenerateJobs.cpp) | Create individual check descriptions from lowering products. |
| [AuditJobEnvironment.cpp](AuditJobEnvironment.cpp) / [AuditJobEnvironment.h](AuditJobEnvironment.h) | Annotate missing local environment dependencies after Job preparation; do not change products or verdicts. |
| [JobSchema.cpp](JobSchema.cpp) / [JobSchema.h](JobSchema.h) / [JobSchema.inc](JobSchema.inc) | Define and validate the Job/Result interchange contracts. |
| [ReadLocalSpec.cpp](ReadLocalSpec.cpp) / [ReadLocalSpec.h](ReadLocalSpec.h) | Read generated assertions, assumptions and reset metadata for a local check. |
| [ResolveSourcePaths.h](ResolveSourcePaths.h) | Resolve the original input paths used by enum-constant extraction. |
