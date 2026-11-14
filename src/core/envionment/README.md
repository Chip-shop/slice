# Local environment, assumption dependencies and saved annotations

| Files | Responsibility |
|---|---|
| [LocalEnvironment.cpp](LocalEnvironment.cpp) / [LocalEnvironment.h](LocalEnvironment.h) | Collect reset contracts, constant connections and recognized clamps for a local check. |
| [AssumptionDependencies.cpp](AssumptionDependencies.cpp) / [AssumptionDependencies.h](AssumptionDependencies.h) | Associate assumed copies with their asserting producers and saved results. |
| [EnvironmentProfile.h](EnvironmentProfile.h) | Define which propagated premises a generated check receives. |
| [SavedVerdicts.cpp](SavedVerdicts.cpp) / [SavedVerdicts.h](SavedVerdicts.h) | Read/write saved verdict annotations; never invoke a solver. |
| [VerdictReport.cpp](VerdictReport.cpp) / [VerdictReport.h](VerdictReport.h) | Write result views grouped by verdict from existing records. |
