// Diagnostic check of actual printed APs against a freshly elaborated R.
#include "../src/symbolic/BitFieldLowering.h"
#include "frontend/ElaboratedDesign.h"
#include "lowering/ConnectionMap.h"
#include <ebmc/transition_system.h>
#include <util/cmdline.h>
#include <util/std_expr.h>
#include <fstream>
#include <functional>
#include <iostream>
#include <sstream>

int main(int argc, const char** argv) {
    cmdlinet args;
    if (args.parse(argc, argv, "(top):(entry):(instance):(body-file):(relations):(out):(timeout):(active-context)(all-relations)") ||
        args.args.empty() || !args.isset("top") || !args.isset("out")) {
        std::cerr << "field_query_probe FILE... --top TOP --entry ENTRY --instance INSTANCE "
                     "--body-file FILE (--relations I,J | --all-relations) --out DIR [--timeout S]\n";
        return 2;
    }
    try {
        veval::frontend::ElaborateOptions input;
        input.files = args.args; input.top = args.get_value("top");
        auto design = veval::frontend::ElaboratedDesign::elaborate(input);
        const auto& system = design.transitionSystem();
        auto set = veval::sva::monitors(system, design.messageHandler());
        auto edges = veval::lowering::connectionMap(system);
        const veval::sva::Monitor* source = nullptr;
        const veval::lowering::InstanceEdge* edge = nullptr;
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
        if (args.isset("all-relations")) {
            if (!indices.empty()) throw std::runtime_error("choose explicit indices or all combinational relations");
            std::size_t index = 0;
            std::function<void(const exprt&)> collect = [&](const exprt& expr) {
                if (expr.id() == ID_and) {
                    for (const auto& operand : expr.operands()) collect(operand);
                    return;
                }
                const auto current = index++;
                if (expr.id() != ID_equal || expr.operands().size() != 2 || expr.operands()[0].id() != ID_symbol) return;
                const auto* symbol = system.symbol_table.lookup(to_symbol_expr(expr.operands()[0]).get_identifier());
                if (symbol && !symbol->is_property && !symbol->is_state_var) indices.push_back(current);
            };
            collect(system.trans_expr.invar());
        }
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
