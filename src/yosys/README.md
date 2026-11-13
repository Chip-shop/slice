# Yosys integration passes

| Files | Responsibility |
|---|---|
| [Compat.h](Compat.h) | Handle Yosys API/version differences. |
| [EnvironmentPass.cpp](EnvironmentPass.cpp) | Analyze which parent-interface facts are absent from a local check. |
| [LivenessToSafetyPass.cpp](LivenessToSafetyPass.cpp) | Encode liveness obligations using the existing liveness-to-safety construction. |
| [ModuleContextPass.cpp](ModuleContextPass.cpp) | Prepare a selected module context for checking. |
| [ObservationPass.cpp](ObservationPass.cpp) | Expose selected design signals without changing their semantics. |
| [RelationsPass.cpp](RelationsPass.cpp) | Check source/target signal relations in an elaborated design. |
