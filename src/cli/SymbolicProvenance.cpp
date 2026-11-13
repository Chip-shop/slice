#include "SymbolicProvenance.h"
#include <sstream>
namespace veval::cli {

SymEvalRecordIndex symEvalRecordIndex(
    const std::vector<veval::symbolic::Record>& records) {
    SymEvalRecordIndex byId;
    for (const auto& record : records) byId.emplace(record.id, &record);
    return byId;
}

std::string symEvalAntecedents(
    const veval::lowering::PropertyLanding& transport,
    const SymEvalRecordIndex& byId,
    const std::string& landingTier) {
    std::ostringstream out;
    bool first = true;
    for (const auto& edge : transport.flowEdges) {
        if (edge.kind != "symeval") continue;
        auto record = byId.find(edge.record);
        if (record == byId.end()) continue;
        if (!first) out << '\n';
        first = false;
        const auto& antecedent = record->second->antecedent;
        out << antecedent.status << "/" << antecedent.tier << " -> tier "
            << (landingTier.empty() ? "n/a" : landingTier) << " ("
            << edge.record << ")";
    }
    return out.str();
}

void attachSymEvalProvenance(
    const std::vector<veval::lowering::PropertyLanding>& transports,
    veval::artifacts::VerdictMap& verdicts,
    const std::vector<veval::symbolic::Record>& records) {
    const auto byId = symEvalRecordIndex(records);
    for (const auto& transport : transports) {
        if (transport.flowEdges.empty()) continue;
        const auto key = veval::lowering::proofKey(
            transport.instance, transport.property);
        auto found = verdicts.find(key);
        if (found == verdicts.end()) continue;
        found->second.route = veval::lowering::symEvalRoute(transport);
        found->second.evidenceOrigin = transport.evidenceOrigin;
        for (auto edge = transport.flowEdges.rbegin();
             edge != transport.flowEdges.rend(); ++edge)
            if (edge->kind == "symeval") {
                found->second.symEvalRecord = edge->record;
                break;
            }
        const auto antecedents = symEvalAntecedents(
            transport, byId, found->second.premiseTier);
        if (!antecedents.empty()) found->second.symEvalAntecedent = antecedents;
    }
}

void attachSymEvalProvenance(
    const veval::lowering::PropertyLanding& transport,
    veval::lowering::ProofLine& line,
    const SymEvalRecordIndex& byId) {
    if (transport.flowEdges.empty()) return;
    line.route = veval::lowering::symEvalRoute(transport);
    line.evidenceOrigin = transport.evidenceOrigin;
    for (auto edge = transport.flowEdges.rbegin();
         edge != transport.flowEdges.rend(); ++edge)
        if (edge->kind == "symeval") {
            line.symEvalRecord = edge->record;
            break;
        }
    const auto antecedents = symEvalAntecedents(transport, byId,
                                                line.premiseTier);
    if (!antecedents.empty()) line.symEvalAntecedent = antecedents;
}


} // namespace veval::cli
