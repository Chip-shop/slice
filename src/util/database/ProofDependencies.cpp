#include "ProofDependencies.h"
#include <deque>
#include <unordered_map>

namespace veval::result_validation {
static void reason(J &errors, const std::string &s) {
    append(errors, str(s));
}
static void applyHistory(std::vector<Node> &nodes, Budget &budget,
                         const SourceHistory &history, const HistoryEvidence &resolvedBy) {
    for (auto &n : nodes) {
        budget.check();
        J hist = object({{"history_tier", J()}, {"now", str(n.tier)}, {"kind", str("no-history")}});
        auto h = history.find({n.entry, n.instance});
        if (h != history.end()) {
            put(hist, "history_tier", h->second);
            const bool agrees = equal(h->second, str(n.tier));
            put(hist, "kind", str(agrees ? "agrees" : "metadata-inconsistent"));
            if (!agrees) {
                J resolved = resolvedBy ? resolvedBy(n) : list();
                if (truth(resolved)) {
                    put(hist, "kind", str("new-evidence-resolved"));
                    put(hist, "resolved_by", resolved);
                } else if (n.local) {
                    n.local = false;
                    reason(n.errors, "source history differs without resolving proof evidence");
                }
            }
        }
        n.history = hist;
    }
}

void qualify(std::vector<Node> &nodes, Budget &budget,
             const SourceHistory &history, const HistoryEvidence &resolvedBy) {
    applyHistory(nodes, budget, history, resolvedBy);
    resolve(nodes, budget);
}

J qualificationDecision(const Node &n) {
    J reasons = n.errors;
    if (!n.resolved) reason(reasons, "qualification incomplete");
    J result = object({{"eligible", boolean(n.resolved && n.eligible)},
                   {"tier", n.resolved ? str(n.tier) : J()},
                   {"reasons", reasons},
                   {"support", n.support},
                   {"support_qualification", n.dispositions}});
    if (!items(n.guaranteeTiers).empty()) put(result, "guarantee_premises", n.guaranteeTiers);
    return result;
}

void refuseQualification(std::vector<Node> &nodes, const std::string &failure) {
    if (failure.empty()) return;
    for (auto &n : nodes) {
        n.local = n.eligible = false;
        reason(n.errors, failure);
        n.dispositions = list();
        for (auto &support : items(n.support))
            append(n.dispositions, object({{"proof_id", support},
                                           {"status", str("not-evaluated")},
                                           {"reason", str(failure)}}));
        if (truth(n.rootReport)) {
            put(n.rootReport, "confirmed", boolean(false));
            J reasons = n.rootReport["reasons"];
            reason(reasons, failure);
            put(n.rootReport, "reasons", reasons);
        }
    }
}
// Qualified proofs form a conjunction of their local checks and actual owner
// proofs. Reverse topological resolution rejects cycles and their dependants;
// it does not enumerate exponentially many root-to-owner paths.
void resolve(std::vector<Node> &nodes, Budget &budget) {
    std::unordered_map<std::string, size_t> ids;
    for (size_t i = 0; i < nodes.size(); ++i) {
        if (!ids.emplace(nodes[i].proof, i).second)
            throw std::runtime_error("duplicate proof identity");
    }
    std::vector<std::vector<size_t>> reverse(nodes.size());
    std::vector<size_t> pending(nodes.size());
    std::vector<bool> ok(nodes.size()), done(nodes.size());
    std::deque<size_t> ready;
    for (size_t i = 0; i < nodes.size(); ++i) {
        budget.check();
        auto &n = nodes[i];
        n.resolved = false;
        n.dispositions = list();
        ok[i] = n.local;
        if (n.outcome == "completed" && n.verdict == "proved")
            for (auto &ref : items(n.support)) {
                auto found = ids.find(text(ref));
                if (found == ids.end()) {
                    ok[i] = false;
                    reason(n.errors, "support does not resolve: " + text(ref));
                } else {
                    ++pending[i];
                    reverse[found->second].push_back(i);
                }
            }
        if (pending[i] == 0)
            ready.push_back(i);
    }
    while (!ready.empty()) {
        budget.check();
        auto i = ready.front();
        ready.pop_front();
        done[i] = true;
        nodes[i].eligible = ok[i];
        for (auto p : reverse[i]) {
            ok[p] = ok[p] && ok[i];
            if (--pending[p] == 0)
                ready.push_back(p);
        }
    }
    for (size_t i = 0; i < nodes.size(); ++i) {
        budget.check();
        auto &n = nodes[i];
        if (!done[i]) {
            n.eligible = false;
            reason(n.errors, "support cycle or dependency on a support cycle");
        }
        if (n.outcome == "completed" && n.verdict == "proved")
            for (auto &r : items(n.support)) {
                auto found = ids.find(text(r));
                bool good = found != ids.end() && nodes[found->second].eligible;
                if (!good && done[i])
                    reason(n.errors, "support is not itself usable: " + text(r));
                append(n.dispositions,
                       object({{"proof_id", r}, {"status", str(good ? "eligible" : "refused")}}));
            }
        else
            for (auto &r : items(n.support))
                append(n.dispositions, object({{"proof_id", r},
                                               {"status", str("not-evaluated")},
                                               {"reason", str("current-attempt-not-proof")}}));
        n.resolved = true;
    }
}

} // namespace veval::result_validation
