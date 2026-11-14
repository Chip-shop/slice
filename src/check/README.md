# Module checking

Both entry points report the engine verdict at the checked module. They do not
lift a local proof or counterexample to a source-level conclusion.

| Directory | Responsibility |
|---|---|
| [prepare/](prepare/) | Read generated specifications, prepare Jobs and annotate missing environment dependencies. |
| [run/](run/) | Select checks, execute them, resume saved attempts and enforce resource limits. |
| [results/](results/) | Report per-module Results and check progress. |

| Files | Responsibility |
|---|---|
| [CheckSpecCommand.cpp](CheckSpecCommand.cpp) | Parse `veval check DESIGN.sby` and start lowering/checking. |
| [CheckSavedLowering.cpp](CheckSavedLowering.cpp) | Check an existing lowering bundle without generating it again. |

`auto` selects the deepest available landing per source, including Top-only
cases. `deepest` and `all-depth` exclude Top; `top` selects the starting DUT.
Every selected check runs independently of the results at other modules.

The former correspondence, proof-reuse and ancestor-replay implementation has
been removed, together with its executable targets. Shared local-specification
reading is in `prepare/`. SBY input generation, external engine calls and trace
readers live in [util/sby](../util/sby/).
