// Exercise the CLI boundary independently of elaboration and solver startup.
// No hardware/property fixtures are created or changed by this test.
#include "../../src/util/cli/ParseArguments.h"
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <unistd.h>

namespace fs = std::filesystem;
using namespace veval;
namespace {
unsigned checks = 0;
void check(bool value, const std::string& why) {
    if (!value) throw std::runtime_error(why);
    ++checks;
}
cli::CommandLineOptions parse(std::initializer_list<const char*> args) {
    return cli::parseArgs(static_cast<int>(args.size()), args.begin());
}
template<class Action>
void refused(Action action, const std::string& reason) {
    try { action(); }
    catch (const std::runtime_error& error) {
        check(std::string(error.what()).find(reason) != std::string::npos,
              "wrong refusal: " + std::string(error.what()));
        return;
    }
    throw std::runtime_error("expected refusal: " + reason);
}
}

int main(int argc, char** argv) {
    try {
        check(argc == 2, "expected experiment output prefix");
        const fs::path out = std::string(argv[1]) + '-' + std::to_string(getpid());
        check(fs::create_directories(out), "fresh test directory required");
        const auto originalHops = lowering::sequentialHops;
        const auto originalPlacement = lowering::singlePathPlacement;
        auto parsed = parse({"veval", "transport", "--hops", "7", "--placement", "split",
                             "-Iinclude directory", "-D", "FLAG=1",
                             "--property", "one", "--property", "two", "design.sv"});
        check(lowering::sequentialHops == originalHops &&
                  lowering::singlePathPlacement == originalPlacement,
              "parsing must not mutate runtime policy");
        check(parsed.sequentialHops == 7 && parsed.placement == "split",
              "parse retains requested transport policy");
        check(parsed.options.includePaths == std::vector<std::string>{"include directory"} &&
                  parsed.options.defines == std::vector<std::string>{"FLAG=1"} &&
                  parsed.options.files == std::vector<std::string>{"design.sv"} &&
                  parsed.propertyFilters == std::vector<std::string>{"one", "two"},
              "argv boundaries and repeated selections survive parsing");
        cli::validateInvocation(parsed);
        cli::applyRuntimePolicy(parsed);
        check(lowering::sequentialHops == 7 && !lowering::singlePathPlacement,
              "validated settings reach the transport policy");

        auto fresh = parse({"veval", "transport"});
        check(fresh.logFormat == "both", "legacy JSON reports remain the transport default");
        const auto databaseOnly = parse({"veval", "transport", "--log", "records",
                                         "--log-format", "sqlite"});
        cli::validateInvocation(databaseOnly);
        check(databaseOnly.logFormat == "sqlite", "native-only log selection survives parsing");
        refused([] { parse({"veval", "transport", "--log-format", "json"}); }, "--log-format");
        refused([] {
            cli::validateInvocation(parse({"veval", "transport", "--log-format", "sqlite"}));
        }, "requires --log");
        refused([] {
            cli::validateInvocation(parse({"veval", "sigma", "--log", "records",
                                            "--log-format", "both"}));
        }, "belongs to transport");
        check(!fresh.generationThreads, "dependency workers default to the serial path");
        const auto threaded = parse({"veval", "transport", "--generation-threads", "8"});
        cli::validateInvocation(threaded);
        check(threaded.generationThreads == 8, "explicit dependency worker count survives parsing");
        check(parse({"veval", "transport", "-j16"}).generationThreads == 16 &&
                  parse({"veval", "transport", "-j", "16"}).generationThreads == 16,
              "short worker options accept joined and separate values");
        for (const auto* invalid : {"-j0", "-j-1", "-j2.5", "-j3x", "-j9999999999999999999999"})
            refused([&] { parse({"veval", "transport", invalid}); }, "-j");
        refused([] { parse({"veval", "transport", "-j"}); }, "needs a value");
        refused([] { cli::validateInvocation(parse({"veval", "sigma", "-j16"})); },
                "belongs to transport");
        for (const auto* invalid : {"0", "-1", "2.5", "3x"})
            refused([&] { parse({"veval", "transport", "--generation-threads", invalid}); },
                    "--generation-threads");
        refused([] {
            cli::validateInvocation(parse({"veval", "sigma", "--generation-threads", "1"}));
        }, "belongs to transport");
        check(!fresh.tier2Notes && parse({"veval", "transport", "--tier2-notes"}).tier2Notes,
              "Tier-2 explanations are opt-in");
        check(!fresh.sequentialHops,
              "a subsequent parse cannot inherit earlier explicit options");
        const auto config = out / "settings.toml";
        { std::ofstream file(config); file << "placement = \"single-path\"\n"; }
        parsed.configPath = config.string();
        cli::applyConfig(parsed);
        check(parsed.placement == "single-path" && parsed.sequentialHops == 7,
              "config overrides only fields it states");
        check(!lowering::singlePathPlacement, "config merge must not apply runtime policy early");
        cli::applyRuntimePolicy(parsed);
        check(lowering::singlePathPlacement, "merged placement wins at dispatch");
        for (const auto* command : {"transport"}) {
            auto invocation = parse({"veval", command, "--placement", "split"});
            cli::validateInvocation(invocation);
            cli::applyRuntimePolicy(invocation);
            check(!lowering::singlePathPlacement, "transport entry must apply placement");
            invocation.placement = "single-path";
            cli::applyRuntimePolicy(invocation);
            check(lowering::singlePathPlacement, "transport entry must restore requested placement");
        }
        refused([] { parse({"veval", "transport", "--top"}); }, "needs a value");
        refused([] { parse({"veval", "transport", "--placement", "invalid"}); }, "--placement");
        refused([] { parse({"veval", "sigma", "--engine", "sby"}); }, "built-in EBMC solver has been removed");
        refused([&] {
            auto invocation = parse({"veval", "sigma"});
            invocation.configPath = config.string();
            cli::applyConfig(invocation);
        }, "--config belongs to");
        for (const auto* flag : {"--result-layout", "--tier2-notes"})
            refused([&] { cli::validateInvocation(parse({"veval", "sigma", flag})); }, "belongs to");
        refused([] { cli::validateInvocation(parse({"veval", "sigma", "--escalate", "sby"})); }, "built-in EBMC solver has been removed");
        refused([] { cli::validateInvocation(parse({"veval", "sigma", "--generation-profile", "timing.json"})); }, "belongs to");
        check(parse({"veval", "inspect-sva"}).command == "inspect-sva" &&
              parse({"veval", "automaton"}).command == "inspect-sva",
              "SVA inspection keeps the historical diagnostic alias");
        for (const auto* command : {"prove", "evaluate"})
            refused([&] { parse({"veval", command}); }, "built-in EBMC solver has been removed");
        for (const auto* flag : {"--prove", "--validate-premises", "--redeem", "--cover-antecedent",
                                 "--engine", "--bound", "--scout-bound", "--escalate", "--prove-memory"})
            refused([&] { parse({"veval", "transport", flag}); }, "built-in EBMC solver has been removed");
        for (const auto* command : {"infer-mappings", "symeval", "explain"})
            refused([&] { parse({"veval", command}); }, "archived");
        for (const auto* flag : {"--infer-mappings", "--symeval", "--mapping-crosscheck"})
            refused([&] { cli::validateInvocation(parse({"veval", "transport", flag})); }, "archived");
        for (const auto* flag : {"--certificate", "--certificate-hops"})
            refused([&] { parse({"veval", "transport", flag}); }, "archived");
        for (const auto* flag : {"--no-infer-mappings", "--no-symeval"})
            cli::validateInvocation(parse({"veval", "transport", flag}));
        { std::ofstream file(config); file << "infer_mappings = true\n"; }
        refused([&] {
            auto invocation = parse({"veval", "transport"});
            invocation.configPath = config.string();
            cli::applyConfig(invocation);
            cli::validateInvocation(invocation);
        }, "archived");
        lowering::sequentialHops = originalHops;
        lowering::singlePathPlacement = originalPlacement;
        std::cout << checks << " CLI invocation checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
