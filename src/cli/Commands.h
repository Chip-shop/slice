#pragma once

namespace veval::cli {
struct Invocation;
int runContracts(const Invocation&);
int runSigma(const Invocation&);
int runInspectSva(const Invocation&);
int runReach(const Invocation&);
int runFreeX(const Invocation&);
int runSymEval(const Invocation&);
int runExplain(const Invocation&);
int runTransport(const Invocation&);
} // namespace veval::cli
