#include "ProofGraph.h"
#include <deque>
#include <unordered_map>

namespace veval::qualify {
static void reason(J &errors, const std::string &s) {
    append(errors, str(s));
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
        n.d2 = object({{"eligible", boolean(n.eligible)},
                       {"tier", str(n.tier)},
                       {"reasons", n.errors},
                       {"support", n.support},
                       {"support_qualification", n.dispositions}});
    }
}

} // namespace veval::qualify
