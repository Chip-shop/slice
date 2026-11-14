# Specification lowering

The directories follow the paper's connectivity, symbolic relations, graph
traversal and local-environment steps. The implementations are relocated;
checking policies and supported expression forms are unchanged by this split.

| Directory | Responsibility | Main files |
|---|---|---|
| [connectivity/](connectivity/) | Extract parent/child port connections and determine signal reachability. | `ConnectionMap.*`, `SignalReachability.*` |
| [Symbolic/](Symbolic/) | Recover signal aliases, rewrite typed expressions and bit layouts, substitute property observations, and reverse substitutions for comparison. | `SignalAliases.*`, `BitRewriting.*`, `PropertySubstitution.*`, `PackedBits.h` |
| [propagation/](propagation/) | Traverse hierarchy edges, choose property locations, and decide whether each landing can be used as an assertion or assumption. | `PropertyLowering.*`, `LandingEligibility.*` |
| [envionment/](envionment/) | Assemble local premises, track assumption dependencies and retain saved verdict annotations. | `LocalEnvironment.*`, `AssumptionDependencies.*`, `EnvironmentProfile.h`, `SavedVerdicts.*`, `VerdictReport.*` |
| [output/](output/) | Write module-local SVA, graph views and propagation reports. | `GeneratedSpecs.*`, `HierarchyGraph.*`, `ReachabilityReport.*` |

Read [connectivity/ConnectionMap.cpp](connectivity/ConnectionMap.cpp), then
[Symbolic/](Symbolic/), then
[propagation/PropertyLowering.cpp](propagation/PropertyLowering.cpp).
The CLI coordinating generation is
[util/cli/LoweringCommand.cpp](../util/cli/LoweringCommand.cpp).

The paper's symbolic dependency graph is represented by the elaborated hierarchy,
connection edges, symbolic relations and traversal indexes. The graph exporter
in `output/` does not construct the RTL's symbolic semantics. RTL assignment
synthesis is performed by the patched hw-cbmc frontend; see the
[Symbolic guide](Symbolic/README.md).
