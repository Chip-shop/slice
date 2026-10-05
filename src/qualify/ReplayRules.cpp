#include "Replay.h"
namespace veval::qualify {
bool replayCandidate(const J &r) {
    return text(r["outcome"]) == "completed" && text(r["verdict"]) == "refuted" &&
           text(r["evidence"]["status_token"]) != "refuted-unaudited" &&
           truth(r["trace"]["normalized"]);
}
std::string replayStop(const J &r, const J &d2) {
    if (text(r["outcome"]) != "completed")
        return "not-decided-at";
    auto verdict = text(r["verdict"]);
    if (verdict == "refuted")
        return replayCandidate(r) ? "" : "not-decided-at";
    if (verdict == "proved")
        return d2["eligible"].is_true() ? "excluded-at" : "conditional-proof-at";
    if (verdict == "unknown" || verdict == "bounded-clean")
        return "undecided-at";
    return "not-decided-at";
}
std::string replayEffect(const std::string &stop, bool rootConfirmed) {
    if (stop == "excluded-at")
        return "verified";
    if (stop == "root-reached" && rootConfirmed)
        return "refuted";
    return "refuted-below";
}
std::string mergeReplayState(const std::string &a, const std::string &b) {
    if (a == "conflict" || b == "conflict" || (a == "verified" && b == "refuted") ||
        (a == "refuted" && b == "verified"))
        return "conflict";
    for (auto state : {"refuted", "verified", "refuted-below"})
        if (a == state || b == state)
            return state;
    return b.empty() ? a : b;
}
} // namespace veval::qualify
