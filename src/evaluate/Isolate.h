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
// What crosses back is a verdict, durations, detail and assumption lists.
// The answer is drained while the child runs; everything else about its work is
// unreachable once it has exited, and pretending otherwise would mean
// serialising a symbol table.

#ifndef VEVAL_EVALUATE_ISOLATE_H
#define VEVAL_EVALUATE_ISOLATE_H

#include <cstdint>
#include <functional>
#include <string>
#include <vector>

#include "../prove/MonitorProof.h"

namespace veval {
namespace evaluate {

struct IsolatedResult {
    prove::Verdict verdict = prove::Verdict::Error;
    std::string detail;
    // The bound a bounded answer reached; zero otherwise.
    std::uint64_t bound = 0;
    double seconds = 0;
    double elaborationSeconds = 0;
    // Peak resident set of the child, in kilobytes. Zero when the platform
    // did not report it.
    long peakRssKb = 0;
    bool timedOut = false;
    bool completionIndependent = true;
    std::string completionTaint;
    std::vector<std::string> assumptionsInForce;
    std::vector<std::string> assumptionsDropped;
    bool premisesReported = false;
    std::vector<std::string> environmentInForce;
    std::vector<std::string> environmentDropped;
};

// What the child computes. It reports elaboration time separately because
// that is the part transport is expected to shrink most.
struct Work {
    prove::Verdict verdict = prove::Verdict::Error;
    std::string detail;
    std::uint64_t bound = 0;
    double elaborationSeconds = 0;
    // Could a synthesis don't-care have decided this verdict? Crosses back
    // with it because the check runs in the child, where the design is.
    bool completionIndependent = true;
    std::string completionTaint;
    std::vector<std::string> assumptionsInForce;
    std::vector<std::string> assumptionsDropped;
    bool premisesReported = false;
    std::vector<std::string> environmentInForce;
    std::vector<std::string> environmentDropped;
};

// Run `work' in a forked child, killing it after `timeoutSeconds' (zero means
// no limit; negative and non-finite values are errors). The deadline is
// end-exclusive: elapsed time equal to the limit is timed out. The child's own
// wall time is measured by the parent, so a killed child still reports how long
// it ran. Serialization shares that deadline.
// Answers above 64 MiB, abnormal exits or incomplete/invalid frames are Error,
// never a partially retained proof verdict. The child inherits its process group;
// an enclosing watchdog remains responsible for attempt descendants.
//
// `memoryLimitKb' caps the child's address space through RLIMIT_AS (0 means
// no cap). Without it, "how much memory does an attempt take" is answered by
// whatever machine the experiment happened to run on -- one proof in the
// campaign peaked at 140 GB, which succeeds on a 256 GB host and dies on
// anything smaller, and a result that depends on the host is not a result.
// With the cap, exhaustion becomes a deterministic verdict at a stated
// budget: allocation fails, the engine's bad_alloc is caught, and the row
// says so.
// If inherited mappings already exceed the cap, work is refused before it
// runs; allocator reuse cannot turn that exhausted budget into a verdict.
IsolatedResult isolate(const std::function<Work()>& work, double timeoutSeconds,
                       long memoryLimitKb = 0);

}  // namespace evaluate
}  // namespace veval

#endif  // VEVAL_EVALUATE_ISOLATE_H
