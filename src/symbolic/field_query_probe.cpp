// Diagnostic check of actual printed APs against a freshly elaborated R.
#include "FieldLowering.h"
#include "frontend/ElaboratedDesign.h"
#include "transport/ConnectionMap.h"
#include <util/cmdline.h>
#include <fstream>
#include <iostream>
#include <sstream>

int main(int argc, const char** argv) {
    cmdlinet args;
    if (args.parse(argc, argv, "(top):(entry):(instance):(body-file):(relations):(out):(timeout):(active-context)") ||
        args.args.empty() || !args.isset("top") || !args.isset("out")) {
        std::cerr << "field_query_probe FILE... --top TOP --entry ENTRY --instance INSTANCE "
                     "--body-file FILE --relations I,J --out DIR [--timeout S]\n";
        return 2;
    }
    try {
        veval::frontend::ElaborateOptions input;
        input.files = args.args; input.top = args.get_value("top");
        auto design = veval::frontend::ElaboratedDesign::elaborate(input);
        const auto& system = design.transitionSystem();
        auto set = veval::automaton::monitors(system, design.messageHandler());
        auto edges = veval::transport::connectionMap(system);
        const veval::automaton::Monitor* source = nullptr;
        const veval::transport::InstanceEdge* edge = nullptr;
        for (const auto& monitor : set.monitors)
            if (monitor.property == args.get_value("entry")) source = &monitor;
        for (const auto& item : edges)
            if (item.instance == args.get_value("instance")) edge = &item;
        if (!source || !edge) throw std::runtime_error("exact source entry/instance not found");
        std::ifstream file(args.get_value("body-file"));
        if (!file) throw std::runtime_error("printed body file unavailable");
        std::string body((std::istreambuf_iterator<char>(file)), {});
        std::vector<std::size_t> indices;
        std::istringstream list(args.get_value("relations"));
        std::string token;
        while (std::getline(list, token, ',')) indices.push_back(std::stoull(token));
        veval::symbolic::Options options;
        options.inputFiles = input.files;
        options.top = input.top;
        options.evidenceDirectory = args.get_value("out");
        if (args.isset("timeout")) options.timeoutSeconds = std::stod(args.get_value("timeout"));
        const auto result = veval::symbolic::checkPrintedField(system, *source, *edge, indices, body, options, args.isset("active-context"));
        std::ofstream(options.evidenceDirectory / "check.json") << result << '\n';
        std::cout << result << '\n';
        return 0;
    } catch (const std::exception& failure) {
        std::cerr << failure.what() << '\n'; return 1;
    }
}
