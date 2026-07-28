// veval — transport formal properties across a SystemVerilog hierarchy.
//
// Subcommands are kept deliberately thin: they parse options, call into
// frontend/ and transport/, and print. Anything worth testing lives in those
// directories, not here.

#include "automaton/BuechiMonitor.h"
#include "frontend/ElaboratedDesign.h"
#include "frontend/InstanceHarness.h"
#include "transport/ConnectionMap.h"
#include "prove/MonitorProof.h"
#include "evaluate/Evaluation.h"
#include "transport/PropertyTransport.h"
#include "transport/Reach.h"

#include <cstring>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace {

void usage() {
    std::cout
        << "veval — property transport across a SystemVerilog hierarchy\n"
           "\n"
           "Usage: veval sigma --top MODULE [options] FILE...\n"
           "\n"
           "Commands:\n"
           "  sigma            print the connection map of the top module\n"
           "  automaton        print each property as a monitor automaton\n"
           "  transport        push each property down each instantiation edge\n"
           "  reach            which modules a specification at this boundary\n"
           "                   could ever touch, before any is written\n"
           "  prove            transport, then prove each obligation on the\n"
           "                   child alone\n"
           "  evaluate         decide every property twice -- monolithically\n"
           "                   at the top and transported to each child --\n"
           "                   and report the difference\n"
           "\n"
           "Options:\n"
           "  --top MODULE     top module (required)\n"
           "  --json           emit JSON instead of text\n"
           "  -I PATH          Verilog include path (repeatable)\n"
           "  -D NAME[=VALUE]  preprocessor define (repeatable)\n"
           "  --verilog        parse as Verilog rather than SystemVerilog\n"
           "  --engine NAME    k-induction, bdd or ic3; default is bounded\n"
           "  --bound N        bound for bounded model checking (default 10)\n"
           "  -v N             frontend verbosity, 0 (silent) to 10\n"
           "  --property SUBSTR keep only properties whose name contains\n"
           "                   SUBSTR (repeatable); the default is all of\n"
           "                   them, including the design's own assertions\n"
           "  --timeout S      evaluate: kill an attempt after S seconds and\n"
           "                   record it as a timeout (default: no limit)\n"
           "  --boundary INST  reach: start from this instance rather than the\n"
           "                   top module\n"
           "  --to INST        reach: list the boundary signals that arrive at\n"
           "                   INST, which is what a property may be built of\n"
           "  --min-depth N    evaluate: only decide obligations that landed\n"
           "                   at least N levels down (1 = a direct child)\n"
           "  --no-monolithic  evaluate: skip the whole-design baseline\n";
}

struct Invocation {
    std::string command;
    veval::frontend::ElaborateOptions options;
    bool json = false;
    std::string engine;
    std::size_t bound = 10;
    bool skipMonolithic = false;
    double timeoutSeconds = 0;
    std::size_t minDepth = 1;
    std::string boundary;
    std::string reachTo;
    std::vector<std::string> propertyFilters;
};

// Hand-rolled rather than reusing the frontend's option parser, so that
// veval's own interface does not drift with hw-cbmc's.
Invocation parseArgs(int argc, char** argv) {
    Invocation invocation;
    if (argc < 2) throw std::runtime_error("expected a command");

    invocation.command = argv[1];

    for (int i = 2; i < argc; i++) {
        std::string arg = argv[i];
        auto next = [&]() -> std::string {
            if (i + 1 >= argc)
                throw std::runtime_error("option " + arg + " needs a value");
            return argv[++i];
        };

        if (arg == "--top" || arg == "--module") {
            invocation.options.top = next();
        } else if (arg == "--json") {
            invocation.json = true;
        } else if (arg == "-I") {
            invocation.options.includePaths.push_back(next());
        } else if (arg == "-D") {
            invocation.options.defines.push_back(next());
        } else if (arg == "--engine") {
            invocation.engine = next();
        } else if (arg == "--bound") {
            invocation.bound = std::stoul(next());
        } else if (arg == "--property") {
            invocation.propertyFilters.push_back(next());
        } else if (arg == "--timeout") {
            invocation.timeoutSeconds = std::stod(next());
        } else if (arg == "--boundary") {
            invocation.boundary = next();
        } else if (arg == "--to") {
            invocation.reachTo = next();
        } else if (arg == "--min-depth") {
            invocation.minDepth = std::stoul(next());
        } else if (arg == "--no-monolithic") {
            invocation.skipMonolithic = true;
        } else if (arg == "--verilog") {
            invocation.options.systemVerilog = false;
        } else if (arg == "--systemverilog") {
            // Already the default. Accepted so that a script driving ebmc
            // and veval alike does not need to know which it is talking to.
            invocation.options.systemVerilog = true;
        } else if (arg == "-v") {
            invocation.options.verbosity =
                static_cast<unsigned>(std::stoul(next()));
        } else if (arg.rfind("-I", 0) == 0 && arg.size() > 2) {
            invocation.options.includePaths.push_back(arg.substr(2));
        } else if (arg.rfind("-D", 0) == 0 && arg.size() > 2) {
            invocation.options.defines.push_back(arg.substr(2));
        } else if (!arg.empty() && arg[0] == '-') {
            throw std::runtime_error("unknown option " + arg);
        } else {
            invocation.options.files.push_back(arg);
        }
    }

    return invocation;
}

int runSigma(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto edges = veval::transport::connectionMap(design.transitionSystem());

    if (invocation.json)
        veval::transport::writeJson(edges, std::cout);
    else
        veval::transport::writeText(edges, std::cout);

    return 0;
}

int runAutomaton(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto set = veval::automaton::filter(
        veval::automaton::monitors(design.transitionSystem(),
                                   design.messageHandler()),
        invocation.propertyFilters);

    if (invocation.json)
        veval::automaton::writeJson(set, std::cout);
    else
        veval::automaton::writeText(set, std::cout);

    return set.monitors.empty() && !set.unsupported.empty() ? 1 : 0;
}

int runReach(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    // Default boundary is the top module; --boundary names any instance.
    auto boundary = invocation.boundary.empty()
                        ? veval::frontend::displayName(design.topInstance())
                        : invocation.boundary;

    auto result = veval::transport::reach(design.transitionSystem(), boundary,
                                          edges, aliases);

    if (!invocation.reachTo.empty())
        veval::transport::writeTo(result, invocation.reachTo, std::cout);
    else if (invocation.json)
        veval::transport::writeJson(result, std::cout);
    else
        veval::transport::writeText(result, std::cout);

    return 0;
}

int runTransport(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto set = veval::automaton::filter(
        veval::automaton::monitors(design.transitionSystem(),
                                   design.messageHandler()),
        invocation.propertyFilters);
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports = veval::transport::transportAll(set, edges, aliases);

    if (invocation.json)
        veval::transport::writeJson(transports, std::cout);
    else
        veval::transport::writeText(transports, std::cout);

    return 0;
}

// Transport every property down every edge, then decide the ones that
// arrived -- each against the child on its own, elaborated fresh.
int runProve(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto monitors = veval::automaton::filter(
        veval::automaton::monitors(design.transitionSystem(),
                                   design.messageHandler()),
        invocation.propertyFilters);
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto aliases = veval::transport::signalAliases(design.transitionSystem());
    auto transports = veval::transport::transportAll(monitors, edges, aliases);

    std::size_t decided = 0, held = 0;

    for (const auto& transport : transports) {
        if (transport.result == veval::transport::TransportResult::Blocked)
            continue;

        // The child, on its own. This is the claim being tested: that the
        // obligation can be discharged without the parent in the picture.
        // Not `top = transport.module': a module elaborated on its own takes
        // its DEFAULT parameters, which is usually not the module the design
        // instantiated. The harness gives it the instance's own.
        auto built = veval::frontend::harness(
            invocation.options, transport.module, transport.edge.parameters,
            "/tmp");

        veval::prove::ProveOptions proveOptions;
        proveOptions.bound = invocation.bound;
        proveOptions.engine = invocation.engine;
        proveOptions.verbosity = invocation.options.verbosity;

        std::cout << transport.property << "  ->  " << transport.instance
                  << " : " << transport.module << "   ";

        try {
            auto child =
                veval::frontend::ElaboratedDesign::elaborate(built.options);
            auto childScope = child.top() + '.' + built.instancePath;

            auto mismatch = veval::transport::elaborationMismatch(
                design.transitionSystem(), transport.edge,
                child.transitionSystem(), childScope);
            if (!mismatch.empty()) {
                std::cout << "unsupported  " << mismatch << "\n";
                continue;
            }

            auto rerooted =
                veval::transport::rerootToChild(transport, childScope);
            auto result = veval::prove::prove(child, rerooted, proveOptions);

            decided++;
            if (result.verdict == veval::prove::Verdict::Proved ||
                result.verdict == veval::prove::Verdict::ProvedWithBound)
                held++;

            std::cout << veval::prove::toString(result.verdict);
            if (result.bound != 0) std::cout << " (bound " << result.bound << ")";
            std::cout << "  " << result.seconds << "s";
            if (!result.detail.empty()) std::cout << "  " << result.detail;
        } catch (const std::exception& error) {
            std::cout << "child did not elaborate: " << error.what();
        }

        std::cout << "\n";
    }

    std::cout << "\n" << held << " of " << decided << " decided obligations hold\n";
    return 0;
}

// The measurement the project exists to make: every property decided twice,
// once against the whole design and once against each child it reaches.
int runEvaluate(const Invocation& invocation) {
    veval::evaluate::EvaluateOptions options;
    options.design = invocation.options;
    options.prove.bound = invocation.bound;
    options.prove.engine = invocation.engine;
    options.prove.verbosity = invocation.options.verbosity;
    options.skipMonolithic = invocation.skipMonolithic;
    options.timeoutSeconds = invocation.timeoutSeconds;
    options.minDepth = invocation.minDepth;
    options.propertyFilters = invocation.propertyFilters;

    auto evaluation = veval::evaluate::evaluate(options);

    if (invocation.json)
        veval::evaluate::writeJson(evaluation, std::cout);
    else
        veval::evaluate::writeText(evaluation, std::cout);

    return evaluation.topElaborationError.empty() ? 0 : 1;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2 || std::strcmp(argv[1], "-h") == 0 ||
        std::strcmp(argv[1], "--help") == 0) {
        usage();
        return argc < 2 ? 1 : 0;
    }

    try {
        auto invocation = parseArgs(argc, argv);

        if (invocation.command == "sigma") return runSigma(invocation);
        if (invocation.command == "automaton") return runAutomaton(invocation);
        if (invocation.command == "transport") return runTransport(invocation);
        if (invocation.command == "reach") return runReach(invocation);
        if (invocation.command == "prove") return runProve(invocation);
        if (invocation.command == "evaluate") return runEvaluate(invocation);

        std::cerr << "veval: unknown command '" << invocation.command << "'\n";
        usage();
        return 1;
    } catch (const std::exception& error) {
        std::cerr << "veval: " << error.what() << '\n';
        return 1;
    }
}
