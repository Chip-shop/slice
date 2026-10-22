#include "Invocation.h"
#include <stdexcept>
namespace veval::cli {

// Hand-rolled rather than reusing the frontend's option parser, so that
// veval's own interface does not drift with hw-cbmc's.
Invocation parseArgs(int argc, const char* const* argv) {
    Invocation invocation;
    if (argc < 2) throw std::runtime_error("expected a command");

    invocation.command = argv[1];
    // How this binary was invoked, kept for one purpose: finding
    // scripts/sby_engine.py beside it when `--escalate sby' asks for it and
    // no path was given. A tool that guessed a compiled-in path would be
    // right on one checkout and quietly wrong on the next.
    invocation.program = argv[0];
    for (int i = 0; i < argc; i++) invocation.argv.push_back(argv[i]);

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
            // `--engine sby' IS REFUSED, and the refusal is the design.
            //
            // `--engine' names the engine of the in-process attempt, and its
            // value is handed to the vendored solver as a mode. sby is not
            // one of those: it is a different encoding, a different algorithm
            // and a different solver, reached by a different code path, and
            // it can only answer AFTER an in-process attempt has left the row
            // unknown -- there is nothing for it to be the first answer to.
            // Accepting the name here would let a run ask for sby and get the
            // bounded engine, which is the kind of silent substitution the
            // proof table cannot survive.
            if (invocation.engine == "sby")
                throw std::runtime_error(
                    "--engine names the in-process engine (k-induction, bdd, "
                    "ic3, bounded); sby is an escalation engine and is asked "
                    "for with `--escalate sby', which runs it only on a "
                    "landing the in-process attempt left unknown");
            // The bounded engine is the empty name internally, and `bounded'
            // is what every message in this tool calls it. Without this there
            // is no way to ASK for it -- only to omit the option -- and
            // `transport --prove' reads an omitted engine as k-induction,
            // which would leave the bounded path unreachable from the CLI.
            if (invocation.engine == "bounded") invocation.engine.clear();
            invocation.engineChosen = true;
        } else if (arg == "--bound") {
            invocation.bound = std::stoul(next());
        } else if (arg == "--property") {
            invocation.propertyFilters.push_back(next());
        } else if (arg == "--environment-profile") {
            invocation.environmentProfile = next();
        } else if (arg == "--placement") {
            invocation.placement = next();
            if (invocation.placement != "single-path" && invocation.placement != "split")
                throw std::runtime_error("--placement must be single-path or split");
        } else if (arg == "--environment-allowlist") {
            invocation.environmentAllowlist = next();
        } else if (arg == "--config") {
            invocation.configPath = next();
        } else if (arg == "--memory") {
            invocation.memoryLimitGb = std::stod(next());
        } else if (arg == "--timeout") {
            invocation.timeoutSeconds = std::stod(next());
        } else if (arg == "--boundary") {
            invocation.boundary = next();
        } else if (arg == "--boundary-depth") {
            invocation.boundaryDepth = std::stoul(next());
        } else if (arg == "--min-signals") {
            invocation.minSignals = std::stoul(next());
        } else if (arg == "--internal") {
            invocation.internalBoundary = true;
        } else if (arg == "--to") {
            invocation.reachTo = next();
        } else if (arg == "--min-depth") {
            invocation.minDepth = std::stoul(next());
        } else if (arg == "--no-monolithic") {
            invocation.skipMonolithic = true;
        } else if (arg == "--list") {
            invocation.freeXList = next();
        } else if (arg == "--tainted") {
            invocation.taintList = next();
        } else if (arg == "--certificate") {
            invocation.certificate = next();
        } else if (arg == "--certificate-hops") {
            invocation.certificateHops = std::stoul(next());
            if (invocation.certificateHops == 0)
                throw std::invalid_argument("--certificate-hops must be positive");
        } else if (arg == "--json-out") {
            invocation.jsonOut = next();
        } else if (arg == "--hops") {
            // Diagnostic only. Published runs use the frozen bound; this
            // exists so "no path within 4" and "no path at all" can be told
            // apart, which is a measurement nobody can make otherwise.
            invocation.sequentialHops = std::stoul(next());
        } else if (arg == "--prove") {
            invocation.prove = true;
        } else if (arg == "--validate-premises") {
            invocation.validatePremises = true;
        } else if (arg == "--prove-timeout") {
            invocation.proveTimeoutSeconds = std::stod(next());
        } else if (arg == "--prove-memory") {
            invocation.proveMemoryGb = std::stod(next());
        } else if (arg == "--redeem") {
            invocation.redeemTargets = next();
        } else if (arg == "--redeem-shared-memory") {
            invocation.redeemSharedMemoryGb = std::stod(next());
        } else if (arg == "--redeem-deadline") {
            invocation.redeemDeadlineEpoch = std::stod(next());
        } else if (arg == "--cover-antecedent") {
            invocation.coverAntecedent = true;
        } else if (arg == "--cover-bound") {
            invocation.coverBound = std::stoul(next());
        } else if (arg == "--scout-bound") {
            invocation.scoutBound = std::stoul(next());
        } else if (arg == "--scout-timeout") {
            invocation.scoutTimeoutSeconds = std::stod(next());
        } else if (arg == "--escalate") {
            invocation.escalate = next();
        } else if (arg == "--escalate-timeout") {
            invocation.escalateTimeoutSeconds = std::stod(next());
        } else if (arg == "--escalate-memory") {
            invocation.escalateMemoryGb = std::stod(next());
        } else if (arg == "--escalate-ladder") {
            invocation.escalateLadder = next();
        } else if (arg == "--escalate-work") {
            invocation.escalateWork = next();
        } else if (arg == "--escalate-adapter") {
            invocation.escalateAdapter = next();
        } else if (arg == "--escalate-oss-cad") {
            invocation.escalateOssCad = next();
        } else if (arg == "--trace-signals") {
            invocation.traceSignals = std::stoul(next());
        } else if (arg == "--out") {
            invocation.outPath = next();
        } else if (arg == "--result-layout") {
            invocation.unifiedResultLayout = true;
        } else if (arg == "--generation-profile") {
            invocation.generationProfile = next();
        } else if (arg == "--symeval") {
            invocation.symEval = true;
        } else if (arg == "--no-symeval") {
            invocation.symEval = false;
        } else if (arg == "--symeval-cone-cap") {
            invocation.symEvalConeCap = std::stoul(next());
        } else if (arg == "--symeval-timeout") {
            invocation.symEvalTimeoutSeconds = std::stod(next());
        } else if (arg == "--symeval-crosscheck") {
            invocation.symEvalCrosscheck = true;
        } else if (arg == "--constraints") {
            invocation.symEvalConstraints = next();
        } else if (arg == "--log") {
            invocation.logDir = next();
        } else if (arg == "--blind") {
            invocation.blind = true;
        } else if (arg == "--show-trans") {
            invocation.showTrans = true;
        } else if (arg == "--entailment") {
            invocation.entailment = true;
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
        } else if (invocation.command == "explain" &&
                   invocation.explainProperty.empty()) {
            invocation.explainProperty = arg;
        } else {
            invocation.options.files.push_back(arg);
        }
    }

    return invocation;
}

// The settings file, applied over the command line.
//
// Config wins. A driver script that still carries a flag the campaign's
// settings file has since changed must not quietly run the old value, and a
// reader who has the settings file must not have to also reconstruct the
// shell line to know what ran. Anything the file does not mention keeps
// whatever the flag, or the tool's own default, put there.
void applyConfig(Invocation& invocation) {
    if (invocation.configPath.empty()) return;

    // `--config' belongs to `transport'. Every field in the file names a
    // valve of the transport pass, and a flag silently ignored is a flag a
    // reader believes took effect.
    if (invocation.command != "transport")
        throw std::runtime_error(
            "--config belongs to `transport', whose valves it sets; `" +
            invocation.command + "' has none of them");

    invocation.config = veval::readConfig(invocation.configPath);
    const auto& config = invocation.config;

    // ONE DEFAULT PER VALVE (checkpoint 3, ruled 2026-09-05). A field the
    // file does not mention keeps whatever the flag, or the tool's own
    // default, put there -- and nothing else.
    //
    // The rejected alternative was a second default for files: `--symeval'
    // off with no file, on with a file that does not mention it. It would
    // surprise anyone writing a minimal config, and worse, the effective
    // record would have to write `config' for a field the file never named,
    // which is a false provenance in the one file whose job is provenance.
    // Production turns symeval on by SAYING SO, in config/production.toml,
    // which states every value anyway.
    if (config.symEval) invocation.symEval = *config.symEval;
    if (config.symEvalConeCap)
        invocation.symEvalConeCap =
            static_cast<std::size_t>(*config.symEvalConeCap);
    if (config.symEvalTimeoutSeconds)
        invocation.symEvalTimeoutSeconds = *config.symEvalTimeoutSeconds;
    if (config.environmentProfile)
        invocation.environmentProfile = *config.environmentProfile;
    if (config.placement) invocation.placement = *config.placement;

    // `engine' is parsed, validated and recorded, and it is NOT applied:
    // the engine adapter is a later spec. Recording it now means a settings
    // file written today survives that spec landing; applying it now would
    // mean the file's engine line decided nothing while looking as though it
    // did.
}

void validateInvocation(const Invocation& invocation) {
    if (!invocation.generationProfile.empty() && invocation.command != "transport")
        throw std::runtime_error("--generation-profile belongs to transport");

    // `--escalate' belongs to `transport --prove' and to nothing else.
    // The separate `prove' command writes no record and no product, so an
    // escalated verdict there would have nowhere to land -- and a flag
    // that is silently ignored is a flag a reader believes took effect.
    if (!invocation.escalate.empty() && invocation.command != "transport")
        throw std::runtime_error(
            "--escalate belongs to `transport --prove', which is where the "
            "verdict record and the product it writes into are; `" +
            invocation.command + "' has neither");

    // The same rule for the premise validation: it enumerates the pairs
    // from the transport machinery and writes beside the transport's own
    // record, and a flag silently ignored is a flag a reader believes
    // took effect.
    if (invocation.validatePremises && invocation.command != "transport")
        throw std::runtime_error(
            "--validate-premises belongs to `transport', whose landings "
            "and derived premises are what it validates; `" +
            invocation.command + "' has none");

    if (invocation.symEval && invocation.command != "transport")
        throw std::runtime_error(
            "--symeval belongs to `transport'; use `veval symeval' for the "
            "standalone ConsFlow demo");
    if (!invocation.symEvalConstraints.empty() &&
        invocation.command != "symeval")
        throw std::runtime_error(
            "--constraints belongs to `symeval', whose standalone decoder "
            "mode owns those predicates");
    if (invocation.symEvalCrosscheck && invocation.command != "symeval" &&
        invocation.command != "transport")
        throw std::runtime_error(
            "--symeval-crosscheck belongs to `symeval' or `transport --symeval'");
    if (invocation.unifiedResultLayout &&
        invocation.command != "transport")
        throw std::runtime_error(
            "--result-layout belongs to `transport', which writes the "
            "result tree");

}

// Apply the merged configuration once, after validation and before dispatch.
void applyRuntimePolicy(const Invocation& invocation) {
    if (invocation.sequentialHops)
        transport::sequentialHops = *invocation.sequentialHops;
    if (invocation.command == "transport" || invocation.command == "prove" ||
        invocation.command == "evaluate")
        transport::singlePathPlacement = invocation.placement == "single-path";
}

} // namespace veval::cli
