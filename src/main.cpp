// Process setup, command dispatch and the top-level error boundary.
#include "cli/Commands.h"
#include "cli/Invocation.h"
#include "check/Check.h"
#include "check/Lowering.h"
#include "util/AtomicOutput.h"
#include "util/ChildProcess.h"
#include <cstring>
#include <iostream>
#include <stdexcept>

using namespace veval::cli;

int main(int argc, char** argv) {
    if (argc < 2 || std::strcmp(argv[1], "-h") == 0 ||
        std::strcmp(argv[1], "--help") == 0) {
        usage();
        return argc < 2 ? 1 : 0;
    }

    try {
        veval::util::atomicOutputCreationMode();
        std::string childError;
        if (!veval::util::ensureWaitableChildren(childError))
            throw std::runtime_error(childError);
        if (std::strcmp(argv[1], "check") == 0) return veval::check::main(argc, argv);
        if (std::strcmp(argv[1], "lower") == 0) return veval::check::lowerMain(argc, argv);
        if (std::strcmp(argv[1], "__check-source") == 0) return veval::check::prepareSources(argc, argv);
        if (std::strcmp(argv[1], "__check-reuse-frontend") == 0) return veval::check::reuseFrontend(argc, argv);
        if (std::strcmp(argv[1], "__check-exec") == 0) return veval::check::executeOwned(argc, argv);
        if (std::strcmp(argv[1], "__check-command") == 0) return veval::check::superviseCommand(argc, argv);
        auto invocation = parseArgs(argc, argv);
        applyConfig(invocation);
#ifdef __APPLE__
        if (((invocation.prove || invocation.validatePremises) && invocation.proveMemoryGb != 0) ||
            invocation.redeemSharedMemoryGb != 0 ||
            (!invocation.escalate.empty() && invocation.escalateMemoryGb != 0) ||
            (invocation.command == "evaluate" && invocation.memoryLimitGb != 0))
            throw std::runtime_error("memory-limited proofs are not yet supported on macOS; explicitly use --prove-memory 0, --escalate-memory 0 or --memory 0");
#endif
        validateInvocation(invocation);
        applyRuntimePolicy(invocation);

        if (invocation.command == "freex") return runFreeX(invocation);
        if (invocation.command == "sigma") return runSigma(invocation);
        if (invocation.command == "contracts") return runContracts(invocation);
        if (invocation.command == "automaton") return runAutomaton(invocation);
        if (invocation.command == "symeval") return runSymEval(invocation);
        if (invocation.command == "explain") return runExplain(invocation);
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
