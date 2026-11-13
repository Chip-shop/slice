#include "LogicPropagation.h"
#include "../util/GenerationProfile.h"

#include "../frontend/ElaboratedDesign.h"
#include "../symbolic/SymbolicEvaluator.h"
#include "../symbolic/BitFieldLowering.h"

#include <ebmc/transition_system.h>
#include <util/bitvector_types.h>
#include <util/format_expr.h>
#include <util/std_expr.h>

#include <algorithm>
#include <cctype>
#include <iomanip>
#include <map>
#include <memory>
#include <optional>
#include <set>
#include <sstream>
#include <utility>

namespace veval {
namespace lowering {

namespace {

struct WorkItem {
    sva::Monitor monitor;
    std::string origin;
    std::vector<PropertyLanding::FlowEdge> flow;
    bool needsBlockedRoute = true;
};

struct Candidate {
    WorkItem source;
    const InstanceEdge* edge = nullptr;
    std::map<irep_idt, exprt> substitution;
    irep_idt coneInput;
    irep_idt coneOutput;
    std::string x;
    std::string y;
    std::string targetText;
    std::size_t inputWidth = 1;
    std::size_t outputWidth = 1;
};

std::string display(const irep_idt& name) {
    return frontend::displayName(id2string(name));
}

std::optional<symbol_exprt> simpleSymbol(const exprt& expression) {
    if (expression.id() != ID_symbol) return std::nullopt;
    return to_symbol_expr(expression);
}

std::size_t widthOf(const typet& type) {
    if (type.id() == ID_bool) return 1;
    if (!can_cast_type<bitvector_typet>(type)) return 0;
    return to_bitvector_type(type).get_width();
}

std::string rendered(const exprt& expression) {
    std::ostringstream out;
    out << format(expression);
    return frontend::displayName(out.str());
}

std::string safeLabel(const std::string& property) {
    std::string label = property;
    const auto dot = label.rfind('.');
    if (dot != std::string::npos) label = label.substr(dot + 1);
    for (char& ch : label)
        if (!std::isalnum(static_cast<unsigned char>(ch)) && ch != '_')
            ch = '_';
    return label.empty() ? "property" : label;
}

bool onlyInput(const sva::Monitor& monitor, const irep_idt& input) {
    const auto atoms = monitor.atomSymbols();
    if (atoms.empty()) return false;
    for (const auto& atom : atoms)
        if (atom.get_identifier() != input) return false;
    return true;
}

void annotateBlocked(std::vector<PropertyLanding>& transports,
                     const std::string& property,
                     const std::string& reason) {
    for (auto& transport : transports) {
        if (transport.property != property ||
            transport.result != LoweringCoverage::Blocked)
            continue;
        for (auto& fate : transport.fates)
            if (!fate.reached && fate.blockedBy.find("symeval failed") ==
                                   std::string::npos)
                fate.blockedBy += "; symeval failed — " + reason;
    }
}

bool hasBlockedConsumer(const std::vector<PropertyLanding>& transports,
                        const std::string& property,
                        const irep_idt& output) {
    profile::Measure scan("legacy.blocked-consumer-scan");
    profile::count("legacy.blocked-consumer-row-upper-bound", transports.size());
    for (const auto& transport : transports) {
        if (transport.property != property ||
            transport.result != LoweringCoverage::Blocked)
            continue;
        for (const auto& binding : transport.edge->bindings) {
            const auto parent = simpleSymbol(binding.parentExpr);
            if (parent && parent->get_identifier() == output) return true;
        }
    }
    return false;
}

bool wasBlocked(const std::vector<PropertyLanding>& transports,
                const std::string& property, const std::string& instance) {
    return std::any_of(transports.begin(), transports.end(),
                       [&](const PropertyLanding& transport) {
                           return transport.property == property &&
                                  transport.instance == instance &&
                                  transport.result == LoweringCoverage::Blocked;
                       });
}

std::string detail(const InstanceEdge& edge, const symbolic::Record& record) {
    std::ostringstream out;
    out << edge.instance << ", " << record.obligation.engine << " proved "
        << std::fixed << std::setprecision(1) << record.obligation.timeSeconds
        << " s";
    return out.str();
}

}  // namespace

std::string symEvalRoute(const PropertyLanding& transport) {
    if (transport.flowEdges.empty()) return {};
    std::ostringstream out;
    out << "binding";
    for (const auto& edge : transport.flowEdges) {
        if (edge.kind != "symeval") continue;
        out << " \xE2\x86\x92 symeval(" << edge.record;
        if (!edge.detail.empty()) out << " @ " << edge.detail;
        else out << ", cvc5 proved";
        out << ")";
    }
    out << " \xE2\x86\x92 binding";
    return out.str();
}

SymEvalSummary propagateThroughLogic(
    const transition_systemt& system, const sva::MonitorSet& set,
    std::vector<PropertyLanding>& transports, const std::vector<InstanceEdge>& edges,
    const std::map<irep_idt, irep_idt>& aliases, const Attribution& attribution,
    const BlackboxSet& blackboxes, const SymEvalOptions& options) {
    SymEvalSummary summary;
    if (!options.enabled) return summary;

    std::vector<WorkItem> frontier;
    for (const auto& monitor : set.monitors)
        frontier.push_back({monitor, monitor.property, {}, true});

    std::set<std::string> seen;
    std::set<std::string> recovered;
    std::set<std::string> fieldRecovered;
    symbolic::Options fieldOptions;
    fieldOptions.inputFiles = options.inputFiles;
    fieldOptions.includePaths = options.includePaths;
    fieldOptions.defines = options.defines;
    fieldOptions.top = options.top;
    fieldOptions.clockPort = options.clockPort;
    fieldOptions.systemVerilog = options.systemVerilog;
    fieldOptions.coneCap = options.coneCap;
    fieldOptions.timeoutSeconds = options.timeoutSeconds;
    fieldOptions.evidenceDirectory = options.evidenceDirectory;
    auto records = symbolic::lowerFields(system, set, transports, edges, fieldOptions);
    for (const auto& record : records) {
        ++summary.candidates;
        if (record.status == "full") {
            ++summary.full;
            ++summary.recovered;
            recovered.insert(record.sourceProperty + '\0' + record.instance);
            fieldRecovered.insert(record.sourceProperty + '\0' + record.instance);
        }
        else { ++summary.failed; ++summary.reasons[record.reason]; }
    }
    profile::Phase legacyPhase("symeval.legacy");
    std::size_t symEvalId = 1;
    for (std::size_t pass = 0; pass != 3 && !frontier.empty(); pass++) {
        std::vector<Candidate> candidates;
        for (const auto& item : frontier) {
            profile::Phase sourcePhase("legacy.source-discovery", item.origin);
            profile::Measure discovery("legacy.discovery");
            profile::count("legacy.edge-scans", edges.size());
            for (const auto& edge : edges) {
                for (const auto& inputBinding : edge.bindings) {
                    profile::count("legacy.input-bindings");
                    if (inputBinding.isOutput ||
                        inputBinding.kind != BindingKind::Whole)
                        continue;
                    const auto input = simpleSymbol(inputBinding.parentExpr);
                    if (!input || !onlyInput(item.monitor,
                                             input->get_identifier()))
                        continue;
                    const auto inputWidth = widthOf(inputBinding.port.type());
                    if (inputWidth == 0) continue;
                    for (const auto& outputBinding : edge.bindings) {
                        profile::count("legacy.output-bindings");
                        if (!outputBinding.isOutput ||
                            outputBinding.kind != BindingKind::Whole)
                            continue;
                        const auto output = simpleSymbol(outputBinding.parentExpr);
                        if (!output || output->type() != input->type()) continue;
                        if (item.needsBlockedRoute &&
                            !hasBlockedConsumer(transports, item.monitor.property,
                                                output->get_identifier()))
                            continue;
                        const auto key = item.origin + '\0' + edge.instance +
                                         '\0' + id2string(input->get_identifier()) +
                                         '\0' + id2string(output->get_identifier());
                        if (!seen.insert(key).second) continue;
                        Candidate candidate;
                        candidate.source = item;
                        candidate.edge = &edge;
                        candidate.coneInput = inputBinding.port.get_identifier();
                        candidate.coneOutput = outputBinding.port.get_identifier();
                        candidate.x = display(input->get_identifier());
                        candidate.y = display(output->get_identifier());
                        candidate.inputWidth = inputWidth;
                        candidate.outputWidth = widthOf(outputBinding.port.type());
                        candidate.substitution.emplace(input->get_identifier(),
                                                       *output);
                        auto target = sva::substituteAtoms(
                            item.monitor, candidate.substitution);
                        candidate.targetText = rendered(target.sourceProperty);
                        candidates.push_back(std::move(candidate));
                    }
                }
                sourcePhase.progress();
            }
        }
        if (candidates.empty()) break;
        profile::count("legacy.candidates", candidates.size());
        summary.candidates += candidates.size();

        std::vector<WorkItem> next;
        std::unique_ptr<profile::Phase> sourceEvaluation;
        std::string sourceEvaluationName;
        for (const auto& candidate : candidates) {
            if (profile::enabled() && candidate.source.origin != sourceEvaluationName) {
                sourceEvaluation.reset();
                sourceEvaluationName = candidate.source.origin;
                sourceEvaluation = std::make_unique<profile::Phase>("legacy.source-evaluation", sourceEvaluationName);
            }
            if (sourceEvaluation) sourceEvaluation->progress();
            symbolic::Request request;
            request.sourceProperty = candidate.source.origin;
            request.antecedentProperty = candidate.source.monitor.property;
            request.antecedentInstance = candidate.edge->instance;
            request.module = candidate.edge->module;
            request.instance = candidate.edge->instance;
            request.x = candidate.x;
            request.y = candidate.y;
            request.coneInput = candidate.coneInput;
            request.coneOutput = candidate.coneOutput;
            request.inputWidth = candidate.inputWidth;
            request.outputWidth = candidate.outputWidth;
            request.sourceText = candidate.source.monitor.sourceExpr;
            request.targetText = candidate.targetText;
            symbolic::Options symbolicOptions;
            symbolicOptions.coneCap = options.coneCap;
            symbolicOptions.timeoutSeconds = options.timeoutSeconds;
            symbolicOptions.crosscheck = options.crosscheck;
            symbolicOptions.evidenceDirectory = options.evidenceDirectory;
            profile::Measure evaluationTimer("legacy.evaluate");
            auto record = symbolic::evaluateEdge(system, *candidate.edge, request, symbolicOptions);
            evaluationTimer.stop();
            records.push_back(record);
            if (record.status != "full") {
                if (record.status == "partial") summary.partial++;
                else summary.failed++;
                summary.reasons[record.reason]++;
                annotateBlocked(transports, candidate.source.origin,
                                record.reason);
                continue;
            }
            summary.full++;
            auto evaluated = sva::substituteAtoms(
                candidate.source.monitor, candidate.substitution);
            evaluated.property = "symeval__" + safeLabel(candidate.source.origin) +
                               "__" + std::to_string(symEvalId++);
            evaluated.sourceExpr = candidate.targetText;
            // T is an obligation of the module that drives y. S may have
            // been authored as an environment assumption, but it remains a
            // recorded antecedent of this derived assertion rather than
            // turning T itself into an assumed copy everywhere downstream.
            evaluated.isAssumption = false;

            sva::MonitorSet one;
            one.monitors.push_back(evaluated);
            auto added = profile::timed("transport.legacy-recovery", [&] {
                return lowerProperties(one, edges, aliases, attribution, blackboxes);
            });
            const auto routeDetail = detail(*candidate.edge, record);
            for (auto& transport : added) {
                if (transport.result == LoweringCoverage::Blocked) continue;
                // A checked field route already supplies this exact source
                // entry at this instance. Preserve the legacy relation record,
                // but do not print or count a second full landing.
                if (fieldRecovered.count(candidate.source.origin + '\0' +
                                    transport.instance))
                    continue;
                transport.flowEdges = candidate.source.flow;
                transport.flowEdges.push_back(
                    {"symeval", record.id, routeDetail});
                transport.evidenceOrigin = candidate.source.origin;
                if (wasBlocked(transports, candidate.source.origin,
                               transport.instance) &&
                    recovered.insert(candidate.source.origin + '\0' +
                                     transport.instance).second)
                    summary.recovered++;
                transports.push_back(std::move(transport));
            }
            auto flow = candidate.source.flow;
            flow.push_back({"symeval", record.id, routeDetail});
            next.push_back({std::move(evaluated), candidate.source.origin,
                            std::move(flow), false});
        }
        frontier = std::move(next);
    }

    std::stable_sort(transports.begin(), transports.end(),
                     [](const PropertyLanding& left, const PropertyLanding& right) {
                         if (left.property != right.property)
                             return left.property < right.property;
                         if (left.depth != right.depth)
                             return left.depth < right.depth;
                         return left.instance < right.instance;
                     });
    summary.records = std::move(records);
    summary.recordsJson = symbolic::writeRecords(summary.records);
    return summary;
}

}  // namespace lowering
}  // namespace veval
