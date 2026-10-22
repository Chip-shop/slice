#pragma once

namespace veval::cli {
struct Invocation;
int runContracts(const Invocation&);
int runSigma(const Invocation&);
int runAutomaton(const Invocation&);
int runReach(const Invocation&);
int runFreeX(const Invocation&);
int runSymEval(const Invocation&);
int runExplain(const Invocation&);
int runTransport(const Invocation&);
int runProve(const Invocation&);
int runEvaluate(const Invocation&);
} // namespace veval::cli
