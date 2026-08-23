#include "Lowering.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <util/format_expr.h>
#include <util/std_expr.h>

#include <algorithm>
#include <cctype>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <map>
#include <optional>
#include <regex>
#include <set>
#include <sstream>
#include <stdexcept>
#include <utility>

namespace veval {
namespace transport {

namespace {

struct WorkItem {
    automaton::Monitor monitor;
    std::string origin;
    std::vector<Transport::FlowEdge> flow;
    bool needsBlockedRoute = true;
};

struct Candidate {
    WorkItem source;
    const InstanceEdge* edge = nullptr;
    std::map<irep_idt, exprt> substitution;
    std::string input;
    std::string output;
    std::string cone;
    std::string id;
    std::string targetText;
    std::size_t width = 1;
};

std::string read(const std::filesystem::path& path) {
    std::ifstream file(path);
    if (!file) return {};
    return {std::istreambuf_iterator<char>(file),
            std::istreambuf_iterator<char>()};
}

std::string trim(const std::string& text) {
    const auto first = text.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return {};
    const auto last = text.find_last_not_of(" \t\r\n");
    return text.substr(first, last - first + 1);
}

std::string driverFailure(const std::string& stderrText) {
    auto line = trim(stderrText);
    const auto newline = line.find('\n');
    if (newline != std::string::npos) line.resize(newline);
    return line.empty() ? "lowering driver failed"
                        : "lowering driver failed: " + line;
}

std::string jsonEscape(const std::string& value) {
    std::string escaped;
    for (char ch : value) {
        if (ch == '\\' || ch == '"') escaped += '\\';
        if (ch == '\n') escaped += "\\n";
        else escaped += ch;
    }
    return escaped;
}

std::string shellQuote(const std::string& value) {
    std::string quoted = "'";
    for (char ch : value)
        quoted += ch == '\'' ? "'\\''" : std::string(1, ch);
    return quoted + "'";
}

std::string display(const irep_idt& name) {
    return frontend::displayName(id2string(name));
}

std::string portName(const PortBinding& binding) {
    const auto shown = display(binding.port.get_identifier());
    const auto dot = shown.rfind('.');
    return dot == std::string::npos ? shown : shown.substr(dot + 1);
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

std::string coneFor(const std::vector<std::string>& files,
                    const std::string& module) {
    const std::regex moduleStart("\\bmodule\\s+" + module + "\\b");
    for (const auto& file : files) {
        const auto text = read(file);
        if (std::regex_search(text, moduleStart)) return file;
    }
    return {};
}

bool onlyInput(const automaton::Monitor& monitor, const irep_idt& input) {
    const auto atoms = monitor.atomSymbols();
    if (atoms.empty()) return false;
    for (const auto& atom : atoms)
        if (atom.get_identifier() != input) return false;
    return true;
}

std::string writeBatch(const std::vector<Candidate>& candidates,
                       const std::filesystem::path& request) {
    std::ofstream out(request);
    if (!out) throw std::runtime_error("cannot write lowering request " +
                                       request.string());
    out << "[\n";
    for (std::size_t i = 0; i < candidates.size(); i++) {
        const auto& candidate = candidates[i];
        out << "  {\"id\":\"" << jsonEscape(candidate.id)
            << "\",\"source_property\":\""
            << jsonEscape(candidate.source.origin)
            << "\",\"module\":\"" << jsonEscape(candidate.edge->module)
            << "\",\"instance\":\"" << jsonEscape(candidate.edge->instance)
            << "\",\"x\":[\"" << jsonEscape(candidate.input)
            << "\"],\"y\":[\"" << jsonEscape(candidate.output)
            << "\"],\"width\":" << candidate.width
            << ",\"cone\":\"" << jsonEscape(candidate.cone)
            << "\",\"source_text\":\""
            << jsonEscape(candidate.source.monitor.sourceExpr)
            << "\",\"target_text\":\"" << jsonEscape(candidate.targetText)
            << "\"}" << (i + 1 == candidates.size() ? "\n" : ",\n");
    }
    out << "]\n";
    return request.string();
}

std::vector<std::string> topFields(const std::string& text,
                                   const std::string& field) {
    const std::regex pattern("\\n    \\\"" + field +
                             "\\\": \\\"([^\\\"]*)\\\"");
    std::vector<std::string> values;
    for (std::sregex_iterator found(text.begin(), text.end(), pattern), end;
         found != end; ++found)
        values.push_back((*found)[1].str());
    return values;
}

std::vector<std::string> numericFields(const std::string& text,
                                       const std::string& field) {
    const std::regex pattern("\\\"" + field + "\\\": ([0-9.]+)");
    std::vector<std::string> values;
    for (std::sregex_iterator found(text.begin(), text.end(), pattern), end;
         found != end; ++found)
        values.push_back((*found)[1].str());
    return values;
}

void annotateBlocked(std::vector<Transport>& transports,
                     const std::string& property,
                     const std::string& reason) {
    for (auto& transport : transports) {
        if (transport.property != property ||
            transport.result != TransportResult::Blocked)
            continue;
        for (auto& fate : transport.fates)
            if (!fate.reached && fate.blockedBy.find("lowering failed") ==
                                   std::string::npos)
                fate.blockedBy += "; lowering failed — " + reason;
    }
}

bool hasBlockedConsumer(const std::vector<Transport>& transports,
                        const std::string& property,
                        const irep_idt& output) {
    for (const auto& transport : transports) {
        if (transport.property != property ||
            transport.result != TransportResult::Blocked)
            continue;
        for (const auto& binding : transport.edge.bindings) {
            const auto parent = simpleSymbol(binding.parentExpr);
            if (parent && parent->get_identifier() == output) return true;
        }
    }
    return false;
}

bool wasBlocked(const std::vector<Transport>& transports,
                const std::string& property, const std::string& instance) {
    return std::any_of(transports.begin(), transports.end(),
                       [&](const Transport& transport) {
                           return transport.property == property &&
                                  transport.instance == instance &&
                                  transport.result == TransportResult::Blocked;
                       });
}

}  // namespace

std::string loweringRoute(const Transport& transport) {
    if (transport.flowEdges.empty()) return {};
    std::ostringstream out;
    out << "binding";
    for (const auto& edge : transport.flowEdges) {
        if (edge.kind != "lowered") continue;
        out << " \xE2\x86\x92 lowered(" << edge.record;
        if (!edge.detail.empty()) out << " @ " << edge.detail;
        else out << ", cvc5 proved";
        out << ")";
    }
    out << " \xE2\x86\x92 binding";
    return out.str();
}

LoweringSummary fuseLowering(
    const automaton::MonitorSet& set, std::vector<Transport>& transports,
    const std::vector<InstanceEdge>& edges,
    const std::map<irep_idt, irep_idt>& aliases, const Attribution& attribution,
    const BlackboxSet& blackboxes, const LoweringOptions& options) {
    LoweringSummary summary;
    if (!options.enabled) return summary;

    std::vector<WorkItem> frontier;
    for (const auto& monitor : set.monitors)
        frontier.push_back({monitor, monitor.property, {}, true});

    std::set<std::string> seen;
    std::set<std::string> recovered;
    std::vector<std::string> recordChunks;
    std::size_t nextId = 1;
    for (std::size_t pass = 0; pass != 3 && !frontier.empty(); pass++) {
        std::vector<Candidate> candidates;
        for (const auto& item : frontier) {
            for (const auto& edge : edges) {
                for (const auto& inputBinding : edge.bindings) {
                    if (inputBinding.isOutput ||
                        inputBinding.kind != BindingKind::Whole)
                        continue;
                    const auto input = simpleSymbol(inputBinding.parentExpr);
                    if (!input || !onlyInput(item.monitor,
                                             input->get_identifier()))
                        continue;
                    const auto width = widthOf(inputBinding.port.type());
                    if (width == 0) continue;
                    for (const auto& outputBinding : edge.bindings) {
                        if (!outputBinding.isOutput ||
                            outputBinding.kind != BindingKind::Whole)
                            continue;
                        const auto output = simpleSymbol(outputBinding.parentExpr);
                        if (!output || output->type() != input->type())
                            continue;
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
                        candidate.input = portName(inputBinding);
                        candidate.output = portName(outputBinding);
                        candidate.cone = coneFor(options.inputFiles, edge.module);
                        candidate.width = width;
                        candidate.id = "low:" + std::to_string(nextId++);
                        candidate.substitution.emplace(input->get_identifier(),
                                                       *output);
                        auto target = automaton::substituteAtoms(
                            item.monitor, candidate.substitution);
                        candidate.targetText = rendered(target.sourceProperty);
                        candidates.push_back(std::move(candidate));
                    }
                }
            }
        }
        if (candidates.empty()) break;
        summary.candidates += candidates.size();

        std::map<std::string, std::vector<Candidate>> batches;
        for (auto& candidate : candidates)
            batches[candidate.edge->module].push_back(std::move(candidate));

        const auto recordPath = std::filesystem::path(options.recordPath);
        const auto workDir = recordPath.parent_path() / ".lowering-work";
        std::filesystem::create_directories(workDir);
        std::vector<WorkItem> next;
        std::size_t batch = 0;
        for (auto& entry : batches) {
            const auto suffix = std::to_string(pass) + "-" +
                                std::to_string(batch++);
            const auto request = workDir / ("lowering-request-" + suffix + ".json");
            const auto response = workDir / ("lowering-response-" + suffix + ".json");
            const auto stderrPath = workDir / ("lowering-stderr-" + suffix + ".txt");
            const auto& moduleCandidates = entry.second;
            writeBatch(moduleCandidates, request);
            const auto command = shellQuote(options.driverPath) + " --batch " +
                                 shellQuote(request.string()) + " --out " +
                                 shellQuote(response.string()) + " --cone-cap " +
                                 std::to_string(options.coneCap) + " --timeout " +
                                 std::to_string(options.timeoutSeconds) + " 2> " +
                                 shellQuote(stderrPath.string());
            const int status = std::system(command.c_str());
            const auto records = read(response);
            if (status != 0 || records.empty()) {
                const auto reason = driverFailure(read(stderrPath));
                for (const auto& candidate : moduleCandidates) {
                    summary.failed++;
                    summary.reasons[reason]++;
                    annotateBlocked(transports, candidate.source.origin, reason);
                }
                continue;
            }
            recordChunks.push_back(records);
            const auto states = topFields(records, "status");
            const auto reasons = topFields(records, "reason");
            const auto times = numericFields(records, "time_s");
            for (std::size_t i = 0; i < moduleCandidates.size(); i++) {
                const auto state = i < states.size() ? states[i] : "failed";
                const auto reason = i < reasons.size()
                                        ? reasons[i]
                                        : "driver output malformed";
                const auto& candidate = moduleCandidates[i];
                if (state != "full") {
                    if (state == "partial") summary.partial++;
                    else summary.failed++;
                    summary.reasons[reason]++;
                    annotateBlocked(transports, candidate.source.origin, reason);
                    continue;
                }
                summary.full++;
                std::string detail = candidate.edge->instance;
                if (i < times.size())
                    detail += ", cvc5 proved " + times[i] + " s";
                auto lowered = automaton::substituteAtoms(
                    candidate.source.monitor, candidate.substitution);
                lowered.property = "lowered__" + safeLabel(candidate.source.origin) +
                                   "__" + std::to_string(nextId);
                lowered.sourceExpr = candidate.targetText;

                automaton::MonitorSet one;
                one.monitors.push_back(lowered);
                auto added = transportAll(one, edges, aliases, attribution,
                                          blackboxes);
                for (auto& transport : added) {
                    if (transport.result == TransportResult::Blocked) continue;
                    transport.flowEdges = candidate.source.flow;
                    transport.flowEdges.push_back(
                        {"lowered", candidate.id, detail});
                    transport.evidenceOrigin = candidate.source.origin;
                    if (wasBlocked(transports, candidate.source.origin,
                                   transport.instance) &&
                        recovered.insert(candidate.source.origin + '\0' +
                                         transport.instance).second)
                        summary.recovered++;
                    transports.push_back(std::move(transport));
                }
                auto flow = candidate.source.flow;
                flow.push_back({"lowered", candidate.id, detail});
                next.push_back(
                    {std::move(lowered), candidate.source.origin, std::move(flow),
                     false});
            }
        }
        frontier = std::move(next);
    }

    std::stable_sort(transports.begin(), transports.end(),
                     [](const Transport& left, const Transport& right) {
                         if (left.property != right.property)
                             return left.property < right.property;
                         if (left.depth != right.depth)
                             return left.depth < right.depth;
                         return left.instance < right.instance;
                     });
    if (!recordChunks.empty()) {
        std::ostringstream combined;
        combined << "[";
        bool first = true;
        for (auto chunk : recordChunks) {
            const auto begin = chunk.find('[');
            const auto end = chunk.rfind(']');
            if (begin == std::string::npos || end == std::string::npos ||
                end <= begin + 1)
                continue;
            const auto body = chunk.substr(begin + 1, end - begin - 1);
            if (!first) combined << ",";
            combined << body;
            first = false;
        }
        combined << "]\n";
        summary.recordsJson = combined.str();
    }
    return summary;
}

}  // namespace transport
}  // namespace veval
