// Safety-monitor semantics on unchanged sourced property corpora. Inputs are
// constrained to explicit traces; no RTL or property statement is invented.
#include "automaton/BuechiMonitor.h"
#include "frontend/ElaboratedDesign.h"
#include "prove/MonitorProof.h"
#include <ebmc/transition_system.h>
#include <trans-word-level/next_symbol.h>
#include <util/arith_tools.h>
#include <util/run.h>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <unistd.h>

namespace fs = std::filesystem;
using veval::automaton::Monitor;
using veval::frontend::ElaboratedDesign;
using veval::prove::Verdict;
namespace {
unsigned checks = 0;
void check(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
    ++checks;
}
std::string read(const fs::path& path) {
    std::ifstream input(path);
    check(bool(input), "cannot read " + path.string());
    return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
}
ElaboratedDesign design(const fs::path& path, const std::string& top) {
    veval::frontend::ElaborateOptions options;
    options.files = {path.string()};
    options.top = top;
    options.verbosity = 0;
    return ElaboratedDesign::elaborate(options);
}
Monitor monitor(ElaboratedDesign& source, const std::string& name) {
    auto set = veval::automaton::monitors(source.transitionSystem(), source.messageHandler());
    for (auto& candidate : set.monitors)
        if (candidate.property == name) return candidate;
    throw std::runtime_error("missing monitor " + name + "; check Spot and the source property");
}
void rangedAlways(const fs::path& corpus, const fs::path& helper, const fs::path& out) {
    const auto input = corpus / "sva/property_ops.sv";
    for (const std::string trace : {"true", "false", "alternating"}) {
        auto source = design(input, "property_ops");
        const auto target = monitor(source, "property_ops.p_always_rng");
        const auto atoms = target.atomSymbols();
        check(atoms.size() == 1, "the ranged-always source has exactly the observed input a");
        const auto& a = atoms.front();
        const next_symbol_exprt next{a.get_identifier(), a.type()};
        auto& system = source.transitionSystem();
        system.trans_expr.init() = and_exprt{system.trans_expr.init(),
            equal_exprt{a, from_integer(trace == "false" ? 0 : 1, a.type())}};
        system.trans_expr.trans() = and_exprt{system.trans_expr.trans(),
            trace == "alternating" ? exprt(notequal_exprt{next, a}) : exprt(equal_exprt{next, a})};
        veval::prove::ProveOptions options;
        options.bound = 6;
        options.verbosity = 0;
        const auto result = veval::prove::prove(source, target, options);
        std::cout << "always [1:3], " << trace << ": " << veval::prove::toString(result.verdict) << '\n';
        // A false sample at tick 1 violates G[1:3]. Alternation still has a
        // true sample in every three-tick window, so the old F encoding holds.
        check(result.verdict == (trace == "true" ? Verdict::ProvedWithBound : Verdict::Refuted),
              "ranged always must inspect every sample: " + trace);
    }

    // The SBY helper consumes one selected assertion. Copy its declaration and
    // the existing assertion verbatim, preserving the source statement.
    const auto text = read(input);
    const auto module = text.find("module property_ops(");
    const auto declarationEnd = text.find(';', module);
    const auto property = text.find("  p_always_rng:");
    const auto propertyEnd = text.find(';', property);
    check(module != text.npos && declarationEnd != text.npos && property != text.npos &&
              propertyEnd != text.npos, "cannot select the unchanged ranged-always source");
    const auto selected = out / "ranged-always.sv";
    {
        std::ofstream copy(selected);
        copy << "// Copied verbatim from test/tools/sva/property_ops.sv.\n"
             << text.substr(module, declarationEnd - module + 1) << '\n'
             << text.substr(property, propertyEnd - property + 1) << "\nendmodule\n";
        check(bool(copy), "cannot write selected source");
    }
    const auto compiled = out / "sby-ranged-always";
    check(run(helper.string(), {helper.string(), selected.string(), "--top", "property_ops",
                               "--prefix", "range", "--out", compiled.string()}) == 0,
          "SBY monitor helper accepts the selected source");
    const auto formula = read(compiled / "formula.txt");
    check(formula.find("G[1:3]") != formula.npos && formula.find("F[1:3]") == formula.npos,
          "SBY monitor generation preserves universal range semantics");
}
}
int main(int argc, char** argv) {
    try {
        check(argc == 4, "usage: test_safety_monitors CORPUS SVA_HELPER EXPERIMENT_DIR");
        const auto out = fs::path(argv[3]) / ("safety-monitors-" + std::to_string(getpid()));
        check(fs::create_directory(out), "fresh output directory required");
        rangedAlways(fs::absolute(argv[1]), fs::absolute(argv[2]), out);
        std::cout << checks << " safety monitor checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
