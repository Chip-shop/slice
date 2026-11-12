// Exercise the CLI boundary independently of elaboration and solver startup.
// No hardware/property fixtures are created or changed by this test.
#include "cli/Invocation.h"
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
cli::Invocation parse(std::initializer_list<const char*> args) {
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
        const auto originalHops = transport::sequentialHops;
        const auto originalPlacement = transport::singlePathPlacement;
        auto parsed = parse({"veval", "transport", "--hops", "7", "--placement", "split",
                             "--engine", "bounded", "-Iinclude directory", "-D", "FLAG=1",
                             "--property", "one", "--property", "two", "design.sv"});
        check(transport::sequentialHops == originalHops &&
                  transport::singlePathPlacement == originalPlacement,
              "parsing must not mutate runtime policy");
        check(parsed.sequentialHops == 7 && parsed.placement == "split",
              "parse retains requested transport policy");
        check(parsed.engineChosen && parsed.engine.empty(),
              "explicit bounded engine remains distinct from the default");
        check(parsed.options.includePaths == std::vector<std::string>{"include directory"} &&
                  parsed.options.defines == std::vector<std::string>{"FLAG=1"} &&
                  parsed.options.files == std::vector<std::string>{"design.sv"} &&
                  parsed.propertyFilters == std::vector<std::string>{"one", "two"},
              "argv boundaries and repeated selections survive parsing");
        cli::validateInvocation(parsed);
        cli::applyRuntimePolicy(parsed);
        check(transport::sequentialHops == 7 && !transport::singlePathPlacement,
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
            cli::validateInvocation(parse({"veval", "prove", "--log", "records",
                                            "--log-format", "both"}));
        }, "belongs to transport");
        check(!fresh.generationThreads, "dependency workers default to the serial path");
        const auto threaded = parse({"veval", "transport", "--generation-threads", "8"});
        cli::validateInvocation(threaded);
        check(threaded.generationThreads == 8, "explicit dependency worker count survives parsing");
        for (const auto* invalid : {"0", "-1", "2.5", "3x"})
            refused([&] { parse({"veval", "transport", "--generation-threads", invalid}); },
                    "--generation-threads");
        refused([] {
            cli::validateInvocation(parse({"veval", "prove", "--generation-threads", "1"}));
        }, "belongs to transport");
        check(!fresh.tier2Notes && parse({"veval", "transport", "--tier2-notes"}).tier2Notes,
              "Tier-2 explanations are opt-in");
        check(!fresh.engineChosen && fresh.engine.empty() && !fresh.sequentialHops,
              "a subsequent parse cannot inherit earlier explicit options");
        const auto config = out / "settings.toml";
        { std::ofstream file(config); file << "placement = \"single-path\"\n"; }
        parsed.configPath = config.string();
        cli::applyConfig(parsed);
        check(parsed.placement == "single-path" && parsed.sequentialHops == 7,
              "config overrides only fields it states");
        check(!transport::singlePathPlacement, "config merge must not apply runtime policy early");
        cli::applyRuntimePolicy(parsed);
        check(transport::singlePathPlacement, "merged placement wins at dispatch");
        for (const auto* command : {"prove", "evaluate"}) {
            auto invocation = parse({"veval", command, "--placement", "split"});
            cli::validateInvocation(invocation);
            cli::applyRuntimePolicy(invocation);
            check(!transport::singlePathPlacement, "verification entry must apply placement");
            invocation.placement = "single-path";
            cli::applyRuntimePolicy(invocation);
            check(transport::singlePathPlacement, "verification entry must restore requested placement");
        }
        refused([] { parse({"veval", "transport", "--top"}); }, "needs a value");
        refused([] { parse({"veval", "transport", "--placement", "invalid"}); }, "--placement");
        refused([] { parse({"veval", "prove", "--engine", "sby"}); }, "escalation engine");
        refused([&] {
            auto invocation = parse({"veval", "prove"});
            invocation.configPath = config.string();
            cli::applyConfig(invocation);
        }, "--config belongs to");
        for (const auto* flag : {"--validate-premises", "--symeval", "--result-layout", "--tier2-notes"})
            refused([&] { cli::validateInvocation(parse({"veval", "prove", flag})); }, "belongs to");
        refused([] { cli::validateInvocation(parse({"veval", "prove", "--escalate", "sby"})); }, "belongs to");
        refused([] { cli::validateInvocation(parse({"veval", "prove", "--generation-profile", "timing.json"})); }, "belongs to");
        transport::sequentialHops = originalHops;
        transport::singlePathPlacement = originalPlacement;
        std::cout << checks << " CLI invocation checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
