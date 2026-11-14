#include "ResultLedger.h"
#include <algorithm>
#include <set>

namespace veval::result_validation {
namespace {
static const std::vector<std::string> events{"t_first_local",     "t_first_proof_lift",
                                             "t_first_guarantee", "t_first_replay",
                                             "t_source",          "t_direct"};
static J emptyEvents() {
    J j = object();
    for (auto &e : events)
        put(j, e, J());
    return j;
}
} // namespace

J makeLedger(const std::vector<Node> &nodes, const LedgerContext &context) {
    const auto &arm = context.arm, &role = context.role, &scope = context.scope;
    const auto &failure = context.failure, &root = context.root;
    const auto &log = context.log;
    J attempts = list(), proofs = list(), properties = list();
    std::map<std::string, std::vector<const Node *>> groups;
    for (auto &n : nodes) {
        if (!n.entry.empty()) {
            auto entry = n.entry;
            if (n.sourceCorrespondence["checked"].is_true() &&
                text(n.sourceCorrespondence["entry"]) == n.entry &&
                !text(n.sourceCorrespondence["original_entry"]).empty())
                entry = text(n.sourceCorrespondence["original_entry"]);
            groups[entry].push_back(&n);
        }
        J hashes = list(), ps = list();
        std::set<std::string> unique;
        for (auto &v : items(n.result["verified_inputs"]))
            unique.insert(text(v["role"]) + ":" + text(v["sha256"]));
        for (auto &v : unique)
            append(hashes, str(v));
        for (auto &v : items(n.result["premises"]))
            append(ps,
                   object({{"label", v["label"]}, {"kind", v["kind"]}, {"scope", v["scope"]}}));
        append(attempts, object({{"attempt_id", str(n.attempt)},
                                 {"arm_id", str(arm)},
                                 {"job_id", str(n.jobId)},
                                 {"result_ref", str(n.path.string())},
                                 {"outcome", n.result["outcome"]},
                                 {"verdict", n.result["verdict"]},
                                 {"method", n.result["evidence"]["method_token"]},
                                 {"engine", n.result["config"]["requested"]["name"]},
                                 {"input_hashes", hashes},
                                 {"premises", ps},
                                 {"work_id", J()},
                                 {"elapsed_s", J()},
                                 {"wall_s", J()},
                                 {"epoch", J()}}));
        append(proofs, object({{"proof_id", str(n.proof)},
                               {"arm_id", str(arm)},
                               {"attempt_ref", str(n.attempt)},
                               {"source", n.result["target"]["source_entry"]},
                               {"instance", n.result["target"]["instance"]},
                               {"d2", qualificationDecision(n)}}));
    }
    for (auto &group : groups) {
        auto sorted = group.second;
        std::stable_sort(sorted.begin(), sorted.end(),
                         [](auto a, auto b) { return a->attempt < b->attempt; });
        J landings = list();
        std::vector<const Node *> good;
        bool refuted = false, below = false;
        for (auto n : sorted) {
            const J judgement = qualificationDecision(*n);
            J hist = n->history.is_null()
                         ? object({{"history_tier", J()}, {"now", J()}, {"kind", str("not-evaluated")}})
                         : n->history;
            if (judgement["eligible"].is_true())
                good.push_back(n);
            if (n->verdict == "refuted") {
                below = true;
                if (n->rootReport["confirmed"].is_true())
                    refuted = true;
            }
            append(landings, object({{"instance", str(n->instance)}, {"entry", str(n->entry)},
                                     {"attempt", str(n->attempt)},
                                     {"job_id", str(n->jobId)},
                                     {"outcome", n->result["outcome"]},
                                     {"verdict", n->result["verdict"]},
                                     {"method", n->result["evidence"]["method_token"]},
                                     {"result_ref", str(n->path.string())},
                                     {"d2", judgement},
                                     {"checked_source_correspondence", n->sourceCorrespondence},
                                     {"history", hist},
                                     {"root_context", n->rootReport}}));
        }
        std::string status = !failure.empty()           ? "unknown"
                             : !good.empty() && refuted ? "conflict"
                             : !good.empty()            ? "verified"
                             : refuted                  ? "refuted"
                             : below                    ? "refuted-below"
                                                        : "unknown";
        J why =
            status == "unknown"
                ? str(failure.empty() ? "generated, and nothing qualifying came back" : failure)
            : status == "refuted-below"
                ? str("a local counterexample, with no qualifying source proof yet")
            : status == "conflict" ? str("a qualifying proof and a source-level counterexample "
                                         "in the same context")
                                   : J();
        auto landing = [](const Node *n) {
            return object({{"instance", str(n->instance)}, {"attempt", str(n->attempt)}});
        };
        const Node *representative = nullptr;
        for (auto n : good)
            if (!representative || std::count(n->instance.begin(), n->instance.end(), '.') <
                                       std::count(representative->instance.begin(),
                                                  representative->instance.end(), '.'))
                representative = n;
        J extra = list();
        for (size_t i = 1; i < good.size(); ++i)
            append(extra, str(good[i]->instance));
        J sourceRow =
            object({{"status", str(status)},
                    {"reason", why},
                    {"tier", good.empty() ? J() : str(good.front()->tier)},
                    {"landings", landings},
                    {"used_landing", good.empty() ? J() : landing(good.front())},
                    {"representative_landing", representative ? landing(representative) : J()},
                    {"extra_contracts", extra}});
        append(properties, object({{"entry", str(group.first)},
                                   {"origin", object({{"kind", str("authored")}})},
                                   {"arms", list({object({{"arm_id", str(arm)},
                                                          {"source", sourceRow},
                                                          {"events", emptyEvents()}})})}}));
    }
    J armRow = object({{"arm_id", str(arm)},
                       {"role", str(role)},
                       {"measurement_scope", str(scope)},
                       {"epochs", list()},
                       {"totals", object()},
                       {"input_ready", J()},
                       {"input_ready_monotonic", J()},
                       {"policy", object()},
                       {"stages", object()},
                       {"guarantees", list()},
                       {"replay", J()},
                       {"events", emptyEvents()}});
    return object(
        {{"schema", str("consflow-lift/1")},
         {"run", object({{"id", str(arm)},
                         {"manifest", J()},
                         {"design_under_study", str(root)},
                         {"output_root", J()},
                         {"versions", object({{"qualification", str("native-sqlite/1")},
                                              {"hash_validation", boolean(false)}})},
                         {"log", str(log.string())}})},
         {"arms", list({armRow})},
         {"attempts", attempts},
         {"proof_nodes", proofs},
         {"guarantee_records", list()},
         {"work_items", list()},
         {"events", object()},
         {"properties", properties},
         {"history", object({{"recount_view", J()},
                             {"recovered_evidence", list()},
                             {"missing_evidence", list()}})},
         {"totals",
          object({{"attempts", num(nodes.size())}, {"properties", num(groups.size())}})}});
}
} // namespace veval::result_validation
