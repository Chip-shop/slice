#pragma once
#include "Json.h"
namespace veval::qualify {
bool replayCandidate(const J &result);
bool replayDeadlineRetryable(const J &receipt, double attemptSeconds);
std::string replayStop(const J &result, const J &d2);
std::string replayEffect(const std::string &stop, bool rootConfirmed);
std::string mergeReplayState(const std::string &a, const std::string &b);
} // namespace veval::qualify
