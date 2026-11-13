# Property and assumption propagation

| Files | Responsibility |
|---|---|
| [AssumptionDependencies.cpp](AssumptionDependencies.cpp) / [AssumptionDependencies.h](AssumptionDependencies.h) | Associate assumed copies with their asserting producers and saved results. |
| [ConnectionMap.cpp](ConnectionMap.cpp) / [ConnectionMap.h](ConnectionMap.h) | Extract instance ports, parent expressions and constant input connections. |
| [CorrespondenceReport.cpp](CorrespondenceReport.cpp) / [CorrespondenceReport.h](CorrespondenceReport.h) | Write reports explaining source-to-local correspondence. |
| [EnvironmentProfile.h](EnvironmentProfile.h) | Define which propagated premises a generated check receives. |
| [GeneratedSpecs.cpp](GeneratedSpecs.cpp) / [GeneratedSpecs.h](GeneratedSpecs.h) | Print module-local SVA wrappers, environment comments and optional explanation files. |
| [HierarchyGraph.cpp](HierarchyGraph.cpp) / [HierarchyGraph.h](HierarchyGraph.h) | Export the hierarchy and its property routes. |
| [LandingEligibility.cpp](LandingEligibility.cpp) / [LandingEligibility.h](LandingEligibility.h) | Decide whether a landing can be used as an obligation or assumption. |
| [LogicPropagation.cpp](LogicPropagation.cpp) / [LogicPropagation.h](LogicPropagation.h) | Use checked combinational relations to extend port-only lowering. |
| [PackedBits.h](PackedBits.h) | Describe packed bit ranges used by connection and expression mapping. |
| [PropertyLowering.cpp](PropertyLowering.cpp) / [PropertyLowering.h](PropertyLowering.h) | Map source observations across hierarchy edges and select legal landing locations. |
| [ReachabilityReport.cpp](ReachabilityReport.cpp) / [ReachabilityReport.h](ReachabilityReport.h) | Format reachability explanations and coverage summaries. |
| [SignalReachability.cpp](SignalReachability.cpp) / [SignalReachability.h](SignalReachability.h) | Determine which boundary signals can be represented at each instance. |
