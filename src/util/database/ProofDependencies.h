#pragma once
#include "Json.h"
#include "GeneratedProperty.h"
#include <functional>
#include <map>
#include <memory>

namespace veval::result_validation {
struct Node {
    J result, job, errors = list(), support = list(), dispositions = list(), rootReport, sourceCorrespondence,
                   environment, history, guaranteeTiers = list();
    std::string arm, entry, instance, label, attempt, jobId, proof, outcome, verdict, method,
        tier = "unconditional";
    fs::path path;
    std::shared_ptr<Product> product;
    bool local = false, eligible = false, checked = false, resolved = false;
};
void resolve(std::vector<Node> &nodes, Budget &budget);
using SourceHistory = std::map<std::pair<std::string, std::string>, J>;
using HistoryEvidence = std::function<J(const Node &)>;
// History checks precede dependency resolution. All renderers read the final
// Node state; there is no independently mutable JSON eligibility cache.
void qualify(std::vector<Node> &, Budget &, const SourceHistory &, const HistoryEvidence &);
void refuseQualification(std::vector<Node> &, const std::string &reason);
J qualificationDecision(const Node &);
} // namespace veval::result_validation
