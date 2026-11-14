#include "../../src/core/envionment/SavedVerdicts.h"
#include "../../src/core/envionment/VerdictReport.h"

#include <filesystem>
#include <fstream>
#include <iostream>
#include <iterator>
#include <stdexcept>

int main(int argc, char** argv) {
    if (argc != 3) {
        std::cerr << "usage: test_result_writer BENCH OUTPUT_DIR\n";
        return 2;
    }

    const auto root = std::filesystem::current_path();
    const auto output = std::filesystem::absolute(argv[2]);
    const auto allowed = root / "build" / "native-result-check";
    if (output.string().rfind(allowed.string(), 0) != 0) {
        std::cerr << "refusing output outside " << allowed.string() << "\n";
        return 2;
    }

    const std::string bench = argv[1];
    const auto ledger = root / "log" / bench / "verdicts.json";
    std::ifstream input(ledger);
    if (!input) {
        std::cerr << "cannot read " << ledger.string() << "\n";
        return 2;
    }

    const auto verdicts = veval::environment::readVerdicts(input);
    veval::environment::ResultWriterOptions options;
    options.resultDir = output.string();
    options.productsDir =
        (root / "Result" / (bench + "Spec")).string();
    options.repositoryRoot = root.string();
    options.benchmark = bench;
    options.legacyLayout = true;
    try {
        veval::environment::writeByVerdict(verdicts, options);
    } catch (const std::exception& error) {
        std::cerr << error.what() << "\n";
        return 1;
    }
    return 0;
}
