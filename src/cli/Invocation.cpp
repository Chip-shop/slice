#include "Invocation.h"
#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <map>
#include <regex>
#include <stdexcept>
#include <vector>
namespace veval::cli {

namespace {

// Numbers are read whole or refused, naming the option. stoul/stod alone
// read `3abc' as 3, wrap `-1' to 2^64-1 and accept `nan', and each of
// those quietly changed the question a run asked.
std::size_t count(const std::string& option, const std::string& text, std::size_t least) {
    if (text.empty() || text.find_first_not_of("0123456789") != std::string::npos)
        throw std::runtime_error(option + " needs a whole number, not `" + text + "'");
    errno = 0;
    char* end = nullptr;
    const auto value = std::strtoull(text.c_str(), &end, 10);
    if (errno != 0 || *end != '\0')
        throw std::runtime_error(option + ": `" + text + "' is out of range");
    if (value < least)
        throw std::runtime_error(option + " must be at least " + std::to_string(least));
    return static_cast<std::size_t>(value);
}

// A non-negative finite amount (seconds, GiB, an epoch); 0 keeps its
// documented meaning of "no limit".
double amount(const std::string& option, const std::string& text) {
    std::size_t used = 0;
    double value = 0;
    try {
        value = std::stod(text, &used);
    } catch (const std::exception&) {
        used = 0;
    }
    if (used == 0 || used != text.size() || !std::isfinite(value) || value < 0 ||
        text.find_first_of("xX") != std::string::npos)
        throw std::runtime_error(option + " needs a finite non-negative number, not `" +
                                 text + "'");
    return value;
}

}  // namespace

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
        if (arg.size() > 1 && arg[0] == '-') invocation.given.insert(arg);
        auto next = [&]() -> std::string {
            if (i + 1 >= argc)
                throw std::runtime_error("option " + arg + " needs a value");
            return argv[++i];
        };

        if (arg == "--top" || arg == "--module") {
            invocation.options.top = next();
        } else if (arg == "--clock") {
            invocation.clockPort = next();
            if (!std::regex_match(invocation.clockPort,
                                 std::regex("[A-Za-z_][A-Za-z_0-9$]*")))
                throw std::runtime_error("--clock needs a local port identifier");
        } else if (arg == "--multiclock") {
            invocation.multiclock = true;
        } else if (arg == "--tier2-notes") {
            invocation.tier2Notes = true;
        } else if (arg == "--product-instance") {
            invocation.productInstance = next();
            if (invocation.productInstance.empty())
                throw std::runtime_error("--product-instance needs an instance path");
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
            // Any other name is refused too: the vendored frontend ignores an
            // option it does not know, so `--engine k_induction' ran the
            // bounded engine under the typo's name.
            else if (invocation.engine != "k-induction" && invocation.engine != "bdd" &&
                     invocation.engine != "ic3" && invocation.engine != "new-ic3")
                throw std::runtime_error(
                    "--engine must be k-induction, bdd, ic3, new-ic3 or bounded, not `" +
                    invocation.engine + "'");
            invocation.engineChosen = true;
        } else if (arg == "--bound") {
            invocation.bound = count(arg, next(), 0);
        } else if (arg == "--property") {
            invocation.propertyFilters.push_back(next());
        } else if (arg == "--assertion") {
            invocation.assertionLabels.push_back(next());
            if (!std::regex_match(invocation.assertionLabels.back(), std::regex("[A-Za-z_][A-Za-z_0-9$]*")))
                throw std::runtime_error("--assertion needs a bare source label");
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
            invocation.memoryLimitGb = amount(arg, next());
        } else if (arg == "--timeout") {
            invocation.timeoutSeconds = amount(arg, next());
        } else if (arg == "--boundary") {
            invocation.boundary = next();
        } else if (arg == "--boundary-depth") {
            invocation.boundaryDepth = count(arg, next(), 0);
        } else if (arg == "--min-signals") {
            invocation.minSignals = count(arg, next(), 0);
        } else if (arg == "--internal") {
            invocation.internalBoundary = true;
        } else if (arg == "--to") {
            invocation.reachTo = next();
        } else if (arg == "--min-depth") {
            invocation.minDepth = count(arg, next(), 0);
        } else if (arg == "--no-monolithic") {
            invocation.skipMonolithic = true;
        } else if (arg == "--list") {
            invocation.freeXList = next();
        } else if (arg == "--tainted") {
            invocation.taintList = next();
        } else if (arg == "--certificate") {
            invocation.certificate = next();
        } else if (arg == "--certificate-hops") {
            invocation.certificateHops = count(arg, next(), 1);
            if (invocation.certificateHops == 0)
                throw std::invalid_argument("--certificate-hops must be positive");
        } else if (arg == "--json-out") {
            invocation.jsonOut = next();
        } else if (arg == "--hops") {
            // Diagnostic only. Published runs use the frozen bound; this
            // exists so "no path within 4" and "no path at all" can be told
            // apart, which is a measurement nobody can make otherwise.
            invocation.sequentialHops = count(arg, next(), 0);
        } else if (arg == "--prove") {
            invocation.prove = true;
        } else if (arg == "--validate-premises") {
            invocation.validatePremises = true;
        } else if (arg == "--prove-timeout") {
            invocation.proveTimeoutSeconds = amount(arg, next());
        } else if (arg == "--prove-memory") {
            invocation.proveMemoryGb = amount(arg, next());
        } else if (arg == "--redeem") {
            invocation.redeemTargets = next();
        } else if (arg == "--redeem-shared-memory") {
            invocation.redeemSharedMemoryGb = amount(arg, next());
        } else if (arg == "--redeem-deadline") {
            invocation.redeemDeadlineEpoch = amount(arg, next());
        } else if (arg == "--cover-antecedent") {
            invocation.coverAntecedent = true;
        } else if (arg == "--cover-bound") {
            invocation.coverBound = count(arg, next(), 1);
        } else if (arg == "--scout-bound") {
            invocation.scoutBound = count(arg, next(), 0);
        } else if (arg == "--scout-timeout") {
            invocation.scoutTimeoutSeconds = amount(arg, next());
        } else if (arg == "--escalate") {
            invocation.escalate = next();
        } else if (arg == "--escalate-timeout") {
            invocation.escalateTimeoutSeconds = amount(arg, next());
        } else if (arg == "--escalate-memory") {
            invocation.escalateMemoryGb = amount(arg, next());
        } else if (arg == "--escalate-ladder") {
            invocation.escalateLadder = next();
        } else if (arg == "--escalate-work") {
            invocation.escalateWork = next();
        } else if (arg == "--escalate-adapter") {
            invocation.escalateAdapter = next();
        } else if (arg == "--escalate-oss-cad") {
            invocation.escalateOssCad = next();
        } else if (arg == "--trace-signals") {
            invocation.traceSignals = count(arg, next(), 0);
        } else if (arg == "--out") {
            invocation.outPath = next();
        } else if (arg == "--result-layout") {
            invocation.unifiedResultLayout = true;
        } else if (arg == "--generation-profile") {
            invocation.generationProfile = next();
        } else if (arg == "--generation-threads") {
            invocation.generationThreads = count(arg, next(), 1);
        } else if (arg == "--symeval") {
            invocation.symEval = true;
        } else if (arg == "--no-symeval") {
            invocation.symEval = false;
        } else if (arg == "--symeval-cone-cap") {
            invocation.symEvalConeCap = count(arg, next(), 1);
        } else if (arg == "--symeval-timeout") {
            invocation.symEvalTimeoutSeconds = amount(arg, next());
        } else if (arg == "--symeval-crosscheck") {
            invocation.symEvalCrosscheck = true;
        } else if (arg == "--constraints") {
            invocation.symEvalConstraints = next();
        } else if (arg == "--log") {
            invocation.logDir = next();
        } else if (arg == "--log-format") {
            invocation.logFormat = next();
            if (invocation.logFormat != "both" && invocation.logFormat != "sqlite")
                throw std::runtime_error("--log-format needs both or sqlite");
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
                static_cast<unsigned>(count(arg, next(), 0));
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
    if (invocation.given.count("--log-format")) {
        if (invocation.command != "transport")
            throw std::runtime_error("--log-format belongs to transport");
        if (invocation.logDir.empty())
            throw std::runtime_error("--log-format requires --log DIR");
    }
    if (invocation.generationThreads && invocation.command != "transport")
        throw std::runtime_error("--generation-threads belongs to transport");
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

    if (!invocation.clockPort.empty() && invocation.command != "transport")
        throw std::runtime_error("--clock belongs to `transport'");
    if (!invocation.assertionLabels.empty() && invocation.command != "transport")
        throw std::runtime_error("--assertion belongs to `transport'");
    if (invocation.multiclock && invocation.command != "transport")
        throw std::runtime_error("--multiclock belongs to `transport'");
    if (invocation.tier2Notes && invocation.command != "transport")
        throw std::runtime_error("--tier2-notes belongs to `transport'");
    if (!invocation.productInstance.empty() && invocation.command != "transport")
        throw std::runtime_error("--product-instance belongs to `transport'");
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

    // The antecedent rewriting exists only in the redemption pass. Without
    // --redeem the PROPERTIES' own proofs were written to cover.json as
    // "antecedent-cover results", where `refuted' reads "reached".
    if ((invocation.given.count("--cover-antecedent") || invocation.given.count("--cover-bound")) &&
        (invocation.command != "transport" || invocation.redeemTargets.empty()))
        throw std::runtime_error(
            "--cover-antecedent and --cover-bound belong to `transport --redeem'");

    // Options a command reads nothing from: refused, because a flag silently
    // ignored is a flag a reader believes took effect.
    const std::map<std::string, std::vector<std::string>> ignored{
        {"evaluate", {"--out", "--log", "--certificate", "--json-out"}},
        {"prove", {"--json", "--out", "--log", "--certificate", "--json-out"}},
        {"transport",
         {"--timeout", "--memory", "--min-depth", "--tainted", "--entailment", "--no-monolithic"}},
    };
    if (auto found = ignored.find(invocation.command); found != ignored.end())
        for (const auto& option : found->second)
            if (invocation.given.count(option))
                throw std::runtime_error(option + " has no effect on `" + invocation.command +
                                         "' and is refused rather than ignored");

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
