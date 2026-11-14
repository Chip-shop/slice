#pragma once
#include "Json.h"
#include <map>
namespace veval::result_validation {
bool replayCandidate(const J &result);
bool replayDeadlineRetryable(const J &receipt, double attemptSeconds);
std::string replayStop(const J &result, const J &d2);
std::string replayEffect(const std::string &stop, bool rootConfirmed);
std::string mergeReplayState(const std::string &a, const std::string &b);
std::map<std::string, std::string> sourceEntries(const J &ledger);
} // namespace veval::result_validation
