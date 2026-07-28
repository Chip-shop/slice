// Isolate: run one proof attempt in a child process.
//
// Three things force this, and any one of them alone would.
//
// A timeout. The monolithic baseline is expected to lose, and "lost" has to
// be a recorded outcome rather than a run that never comes back. There is no
// way to interrupt the engine from inside its own process: it is deep in a
// SAT solver, it does not poll, and a signal handler cannot unwind it.
//
// Peak memory. On a large design the monolithic attempt does not merely take
// longer, it takes gigabytes; time alone understates the difference. A child
// gives it for free through wait4's rusage.
//
// Survival. An invariant violation inside the frontend calls abort(). In one
// process that ends the whole measurement and loses every result already
// collected; in a child it is one row that says so.
//
// What crosses back is deliberately tiny -- a verdict, two durations and a
// short message -- because everything else about the child's work is
// unreachable once it has exited, and pretending otherwise would mean
// serialising a symbol table.

#ifndef VEVAL_EVALUATE_ISOLATE_H
#define VEVAL_EVALUATE_ISOLATE_H

#include <functional>
#include <string>

#include "../prove/MonitorProof.h"

namespace veval {
namespace evaluate {

struct IsolatedResult {
    prove::Verdict verdict = prove::Verdict::Error;
    std::string detail;
    double seconds = 0;
    double elaborationSeconds = 0;
    // Peak resident set of the child, in kilobytes. Zero when the platform
    // did not report it.
    long peakRssKb = 0;
    bool timedOut = false;
};

// What the child computes. It reports elaboration time separately because
// that is the part transport is expected to shrink most.
struct Work {
    prove::Verdict verdict = prove::Verdict::Error;
    std::string detail;
    double elaborationSeconds = 0;
};

// Run `work' in a forked child, killing it after `timeoutSeconds' (0 or less
// means no limit). The child's own wall time is measured by the parent, so a
// killed child still reports how long it ran.
IsolatedResult isolate(const std::function<Work()>& work, double timeoutSeconds);

}  // namespace evaluate
}  // namespace veval

#endif  // VEVAL_EVALUATE_ISOLATE_H
