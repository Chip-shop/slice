#ifndef VEVAL_EVALUATE_ISOLATEINTERNAL_H
#define VEVAL_EVALUATE_ISOLATEINTERNAL_H
namespace veval::evaluate {
struct Work;
namespace detail {
enum class WriteStatus { Complete, Oversized, Failed };
// Oversized receipts are rejected before any byte is written.
WriteStatus writeResult(int fd, const Work& work);

// Deadlines are end-exclusive: an observation at equality is already late.
inline bool deadlineReached(double elapsedSeconds, double timeoutSeconds) noexcept {
    return elapsedSeconds >= timeoutSeconds;
}
}
}
#endif
