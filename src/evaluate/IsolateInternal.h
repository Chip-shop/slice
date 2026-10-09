#ifndef VEVAL_EVALUATE_ISOLATEINTERNAL_H
#define VEVAL_EVALUATE_ISOLATEINTERNAL_H
namespace veval::evaluate::detail {
// Deadlines are end-exclusive: an observation at equality is already late.
inline bool deadlineReached(double elapsedSeconds, double timeoutSeconds) noexcept {
    return elapsedSeconds >= timeoutSeconds;
}
}
#endif
