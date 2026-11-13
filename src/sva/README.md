# Shared assertion compilation

| Files | Responsibility |
|---|---|
| [ClockSampling.cpp](ClockSampling.cpp) / [ClockSampling.h](ClockSampling.h) | Check clock events and identify their sampling ports. |
| [LocalVariableMonitor.cpp](LocalVariableMonitor.cpp) / [LocalVariableMonitor.h](LocalVariableMonitor.h) | Compile assertions that capture values in property-local variables. |
| [PropertyMonitor.cpp](PropertyMonitor.cpp) / [PropertyMonitor.h](PropertyMonitor.h) | Represent source properties and compile their violation monitors, including the Spot translation. |
| [SafetyMonitor.cpp](SafetyMonitor.cpp) / [SafetyMonitor.h](SafetyMonitor.h) | Determinize supported safety monitors so assumptions cannot evade violations. |
