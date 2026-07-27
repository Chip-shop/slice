// veval — transport formal properties across a SystemVerilog hierarchy.
//
// Subcommands are kept deliberately thin: they parse options, call into
// frontend/ and transport/, and print. Anything worth testing lives in those
// directories, not here.

#include "automaton/BuechiMonitor.h"
#include "frontend/ElaboratedDesign.h"
#include "transport/ConnectionMap.h"
#include "transport/PropertyTransport.h"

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
           "\n"
           "Options:\n"
           "  --top MODULE     top module (required)\n"
           "  --json           emit JSON instead of text\n"
           "  -I PATH          Verilog include path (repeatable)\n"
           "  -D NAME[=VALUE]  preprocessor define (repeatable)\n"
           "  --verilog        parse as Verilog rather than SystemVerilog\n"
           "  -v N             frontend verbosity, 0 (silent) to 10\n";
}

struct Invocation {
    std::string command;
    veval::frontend::ElaborateOptions options;
    bool json = false;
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
        } else if (arg == "--verilog") {
            invocation.options.systemVerilog = false;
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
    auto set = veval::automaton::monitors(design.transitionSystem(),
                                          design.messageHandler());

    if (invocation.json)
        veval::automaton::writeJson(set, std::cout);
    else
        veval::automaton::writeText(set, std::cout);

    return set.monitors.empty() && !set.unsupported.empty() ? 1 : 0;
}

int runTransport(const Invocation& invocation) {
    auto design =
        veval::frontend::ElaboratedDesign::elaborate(invocation.options);
    auto set = veval::automaton::monitors(design.transitionSystem(),
                                          design.messageHandler());
    auto edges = veval::transport::connectionMap(design.transitionSystem());
    auto transports = veval::transport::transportAll(set, edges);

    if (invocation.json)
        veval::transport::writeJson(transports, std::cout);
    else
        veval::transport::writeText(transports, std::cout);

    return 0;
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

        std::cerr << "veval: unknown command '" << invocation.command << "'\n";
        usage();
        return 1;
    } catch (const std::exception& error) {
        std::cerr << "veval: " << error.what() << '\n';
        return 1;
    }
}
