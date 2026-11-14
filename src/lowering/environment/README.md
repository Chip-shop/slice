# Local environments

Construct the reset, constant-wiring and propagated premises used at each
landing, and track which asserted copies justify assumptions. Saved annotations
live in [util/database](../../util/database/), and formatted verdict reports in
[reports/](../reports/).

| Files | Responsibility |
|---|---|
| [AssumptionDependencies.cpp](AssumptionDependencies.cpp) / [AssumptionDependencies.h](AssumptionDependencies.h) | Associate assumed copies with their asserting producers and saved results. |
| [AssumptionSelection.h](AssumptionSelection.h) | Define which propagated premises a generated check receives. |
| [LocalEnvironment.cpp](LocalEnvironment.cpp) / [LocalEnvironment.h](LocalEnvironment.h) | Collect reset contracts, constant connections and recognized clamps for a local check. |
