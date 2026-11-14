#include "frontend/rtl/ElaboratedDesign.h"
#include <ebmc/transition_system.h>
#include <iostream>
#include <stdexcept>

int main(int argc, char **argv) {
    if (argc < 3) return 2;
    veval::frontend::ElaborateOptions options;
    options.top = argv[1];
    for (int i = 2; i < argc; ++i) options.files.emplace_back(argv[i]);
    options.verbosity = 0;
    const auto serial = veval::frontend::ElaboratedDesign::elaborate(options);
    for (const auto workers : {4u, 16u}) {
        options.threads = workers;
        const auto parallel = veval::frontend::ElaboratedDesign::elaborate(options);
        const auto& a = serial.transitionSystem();
        const auto& b = parallel.transitionSystem();
        if (a.trans_expr != b.trans_expr)
            throw std::runtime_error("parallel initial/invariant/transition expressions differ");
        if (!(a.symbol_table == b.symbol_table)) {
            for (const auto& [name, symbol] : a.symbol_table.symbols) {
                const auto* found = b.symbol_table.lookup(name);
                if (!found || !(symbol == *found))
                    std::cerr << "different symbol: " << name << '\n';
            }
            throw std::runtime_error("parallel typed symbol tables differ");
        }
    }
    std::cout << "serial/parallel typed symbols and complete transition system agree\n";
}
