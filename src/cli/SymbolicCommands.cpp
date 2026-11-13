#include "Commands.h"
#include "RunMetadata.h"
#include "symbolic/SymbolicEvaluator.h"
#include "util/AtomicOutput.h"
#include <ebmc/transition_system.h>
#include <util/json.h>
#include <util/message.h>
#include <json/json_parser.h>
#include <algorithm>
#include <fstream>
#include <iostream>
#include <regex>
#include <sstream>

namespace veval::cli {

std::filesystem::path publicSymEvalCorpus(const CommandLineOptions& invocation) {
    const std::vector<std::filesystem::path> candidates = {
        std::filesystem::current_path() / "test/corpora/symeval/public_demo.sv",
        std::filesystem::absolute(invocation.program).parent_path().parent_path() /
            "test/corpora/symeval/public_demo.sv"};
    for (const auto& candidate : candidates)
        if (std::filesystem::exists(candidate)) return candidate;
    throw std::runtime_error(
        "cannot find test/corpora/symeval/public_demo.sv from this checkout");
}

int runSymbolicEvaluation(const CommandLineOptions& invocation) {
    const auto output = invocation.outPath.empty()
                            ? std::filesystem::path("symeval.json")
                            : std::filesystem::path(invocation.outPath);
    auto options = invocation.options;
    std::filesystem::path constraints = invocation.symEvalConstraints;
    if (options.files.empty()) {
        const auto corpus = publicSymEvalCorpus(invocation);
        options.files = {corpus.string()};
        options.top = "demo_decode";
        if (constraints.empty())
            constraints = corpus.parent_path() / "public_demo.constraints";
    }
    if (options.files.size() != 1 || options.top.empty())
        throw std::runtime_error(
            "veval symeval needs exactly one decoder file and --top MODULE");

    auto design = veval::frontend::ElaboratedDesign::elaborate(options);
    veval::symbolic::Options symbolicOptions;
    symbolicOptions.coneCap = invocation.symEvalConeCap;
    symbolicOptions.timeoutSeconds = invocation.symEvalTimeoutSeconds;
    symbolicOptions.crosscheck = invocation.symEvalCrosscheck;
    symbolicOptions.evidenceDirectory = output.parent_path() /
                                      "symeval-obligations";
    const auto constraintsToRun = veval::symbolic::readConstraints(constraints);
    std::vector<veval::symbolic::Record> records;
    for (const auto& constraint : constraintsToRun)
        records.push_back(veval::symbolic::standalone(
            design.transitionSystem(), options.top, constraint, symbolicOptions));
    std::filesystem::create_directories(output.parent_path().empty()
                                            ? std::filesystem::path(".")
                                            : output.parent_path());
    veval::util::writeAtomic(output.string(), [&](std::ostream& recordFile) {
        recordFile << veval::symbolic::writeRecords(records);
    });
    const auto full = std::count_if(records.begin(), records.end(),
                                    [](const auto& record) {
                                        return record.status == "full";
                                    });
    std::cerr << "symeval: standalone " << records.size() << " candidate edge(s) -- "
              << full << " full (obligations proved)\n";
    return 0;
}

int runExplain(const CommandLineOptions& invocation) {
    if (invocation.logDir.empty())
        throw std::runtime_error("veval explain needs --log DIR");
    if (invocation.explainProperty.empty())
        throw std::runtime_error("veval explain needs a property name");

    const auto log = std::filesystem::path(invocation.logDir);
    const auto records = readText(log / "symeval.json");
    std::cout << "source: " << invocation.explainProperty << "\n";
    if (records.empty()) {
        std::cout << "no symeval records under " << log.string() << "\n";
        return 0;
    }

    const auto quoted = jsonEscape(invocation.explainProperty);
    const auto needle = "\"source_property\": \"" + quoted + "\"";
    const auto field = [](const std::string& object, const std::string& name) {
        const std::regex expression("\\\"" + name +
                                    "\\\": \\\"([^\\\"]*)\\\"");
        std::smatch match;
        return std::regex_search(object, match, expression)
                   ? match[1].str()
                   : std::string();
    };
    jsont parsed;
    std::istringstream input(records);
    stream_message_handlert messages(std::cerr);
    if (parse_json(input, (log / "symeval.json").string(), messages, parsed) ||
        !parsed.is_array())
        throw std::runtime_error("invalid symeval JSON array");
    std::size_t found = 0;
    const auto value = [](const jsont& object, const std::string& key) {
        const auto& fields = to_json_object(object);
        const auto it = fields.find(key);
        return it == fields.end() ? std::string() : it->second.value;
    };
    for (const auto& object : to_json_array(parsed)) {
        const auto schema = value(object, "schema");
        if (schema != "consflow-symeval/2" && schema != "consflow-symeval/3")
            throw std::runtime_error("unsupported symeval schema: " + schema);
        if (value(object, "source_property") != invocation.explainProperty) continue;
        const auto& proof = object["obligation"];
        const auto& antecedent = object["antecedent"];
        std::cout << "  binding -> symeval(" << value(object, "id") << " @ "
                  << value(object, "instance") << " : " << value(object, "module")
                  << ", cvc5 " << value(proof, "status") << " "
                  << value(proof, "time_s") << " s) -> binding\n"
                  << "    antecedent: " << value(antecedent, "property") << " @ "
                  << value(antecedent, "instance") << " (" << value(antecedent, "role")
                  << ", " << value(antecedent, "status") << "/"
                  << value(antecedent, "tier") << ")\n";
        if (schema == "consflow-symeval/3")
            std::cout << "    field AP equivalence: " << value(object, "status")
                      << "; source proof remains " << value(antecedent, "status") << "\n";
        ++found;
    }
    if (found == 0) std::cout << "no checked symeval edge for this source\n";

    const auto recordNeedle = "\"evidence_origin\": \"" + quoted + "\"";
    std::ifstream transportRows(log / "transport.json");
    std::string row;
    std::size_t landings = 0;
    while (std::getline(transportRows, row)) {
        if (row.find(recordNeedle) == std::string::npos) continue;
        const auto property = field(row, "property");
        const auto instance = field(row, "instance");
        const auto module = field(row, "module");
        std::cout << "  landing: " << property << " @ " << instance
                  << " : " << module << " (role: "
                  << (row.find("\"assume_here\": true") == std::string::npos
                          ? "assert"
                          : "assume")
                  << ")\n";
        landings++;
    }
    if (landings == 0)
        std::cout << "  landing: no recovered transport record\n";

    std::ifstream verdictRows(log / "verdicts.json");
    std::size_t verdictCount = 0;
    while (std::getline(verdictRows, row)) {
        if (row.find(recordNeedle) == std::string::npos) continue;
        const auto property = field(row, "property");
        const auto instance = field(row, "instance");
        std::cout << "  verdict: " << property << " @ " << instance
                  << " = " << field(row, "status") << "\n"
                  << "    premises: " << field(row, "premise_tier") << "\n"
                  << "    detail: " << field(row, "detail") << "\n";
        const auto trace = field(row, "trace");
        std::cout << "    trace: "
                  << (trace.empty() ? "none recorded" : trace) << "\n";
        verdictCount++;
    }
    if (verdictCount == 0)
        std::cout << "  verdict: no matching proof record\n";
    return 0;
}


} // namespace veval::cli
