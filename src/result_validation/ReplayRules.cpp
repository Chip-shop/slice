#include "Replay.h"
#include "ProvenGuarantee.h"
#include <cmath>
namespace veval::result_validation {
std::map<std::string, std::string> sourceEntries(const J &ledger) {
    std::map<std::string, std::string> out;
    for (const auto &p : items(ledger["properties"]))
        for (const auto &arm : items(p["arms"]))
            for (const auto &landing : items(arm["source"]["landings"])) {
                const auto entry = text(p["entry"]), actual = text(landing["entry"], entry);
                if (actual != entry) {
                    const auto &c = landing["checked_source_correspondence"];
                    if (!c["checked"].is_true() || text(c["entry"]) != actual ||
                        text(c["original_entry"]) != entry ||
                        !equal(c["instance"], landing["instance"]) || !truth(c["record"]))
                        throw std::runtime_error("source entry mapping lacks checked correspondence");
                }
                auto found = out.emplace(text(landing["attempt"]), entry);
                if (!found.second && found.first->second != entry)
                    throw std::runtime_error("attempt belongs to conflicting source entries");
            }
    return out;
}
bool replayDeadlineRetryable(const J &r, double attemptSeconds) {
    if (text(r["status"]) != "failed" ||
        text(r["reason"]) != "outer command deadline (not a solver verdict)" ||
        !r["cleanup_confirmed"].is_true() || !r["survivors"].is_array() ||
        !items(r["survivors"]).empty() || !r["cleanup_error"].is_null() ||
        !r["ownership_error"].is_null() || !r["wall_s"].is_number() ||
        !r["timeout_s"].is_number())
        return false;
    auto wall = std::stod(r["wall_s"].value), timeout = std::stod(r["timeout_s"].value);
    // Only recover commands shortened by the retired stage deadline.
    return std::isfinite(wall) && wall >= 0 && std::isfinite(timeout) && timeout > 0 &&
           timeout < attemptSeconds + 30;
}
bool replayCandidate(const J &r) {
    return !hasGuarantee(r) && text(r["outcome"]) == "completed" && text(r["verdict"]) == "refuted" &&
           text(r["evidence"]["status_token"]) != "refuted-unaudited" &&
           (truth(r["trace"]["normalized"]) ||
            text(r["trace"]["status"]) == "audited-not-retained");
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
} // namespace veval::result_validation
