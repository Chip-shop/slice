// Probe: does legacyRoot accept a root target whose sentence differs in
// meaning from the source sentence for a multi-bit signal?
#include "result_validation/SourceCorrespondence.h"
#include <fstream>
#include <iostream>
using namespace veval::qualify;
int main(int argc, char **argv) {
    // argv[1]: spec file, argv[2]: product file, argv[3]: source label entry
    Files files;
    Product product(argv[2], files);
    SourceView view;
    view.good = true;
    // Whole bindings of the root instance, as `veval sigma' prints them.
    J bindings = list();
    for (auto name : {"clk", "x", "y"})
        append(bindings, object({{"port", str(std::string("top.u_dut.") + name)},
                                 {"parent_expr", str(std::string("top.") + name)},
                                 {"direction", str("in")},
                                 {"kind", str("whole")}}));
    view.edges.emplace("top.u_dut", object({{"instance", str("top.u_dut")}, {"bindings", bindings}}));
    for (auto &t : members(product.targets)) {
        std::string reason;
        bool ok = legacyRoot(argv[3], t.second, product, view, files, reason);
        std::cout << t.first << " sentence=[" << text(t.second["sentence"]) << "] accepted=" << ok
                  << (ok ? "" : " reason=" + reason) << "\n";
    }
}
