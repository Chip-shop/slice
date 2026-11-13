#include "CommandSupport.h"
#include <cctype>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <stdexcept>

namespace veval::cli {

veval::transport::EnvironmentProfile environmentProfile(
    const Invocation& invocation) {
    using Mode = veval::transport::EnvironmentProfileMode;
    veval::transport::EnvironmentProfile profile;
    if (invocation.environmentProfile == "full") {
        profile.mode = Mode::Full;
    } else if (invocation.environmentProfile == "isolation") {
        profile.mode = Mode::Isolation;
    } else if (invocation.environmentProfile == "allowlist") {
        profile.mode = Mode::Allowlist;
        std::ifstream names(invocation.environmentAllowlist);
        if (!names)
            throw std::runtime_error(
                "--environment-profile allowlist needs a readable "
                "--environment-allowlist FILE");
        std::string line;
        while (std::getline(names, line)) {
            if (line.empty() || line.front() == '#') continue;
            const auto separator = line.find('\t');
            if (separator == std::string::npos)
                throw std::runtime_error(
                    "--environment-allowlist lines must be "
                    "instance<TAB>property");
            profile.assumptions.push_back(
                {line.substr(0, separator), line.substr(separator + 1)});
        }
    } else {
        throw std::runtime_error(
            "--environment-profile must be full, isolation, or allowlist");
    }
    return profile;
}

// Say which properties never became monitors, and why.
//
// A refusal that only happens internally is indistinguishable from a
// property that was never written. The X/Z guard makes this concrete: a
// specification using `===' is silently absent from the results unless the
// refusal is printed, and the author has no way to learn that their property
// was dropped rather than transported.
//
// Written to stderr so it cannot corrupt the stdout the analysis scripts
// parse.
void reportRefusals(const veval::automaton::MonitorSet& set) {
    for (const auto& refused : set.unsupported)
        std::cerr << "not converted -- " << refused.property << ": "
                  << refused.reason << "\n";
}

// Refuse to run when an entry claimed the reserved prefix and is an ASSERT.
//
// `reset_contract...' is a label convention, and a convention has no compiler
// behind it. An entry that begins with it and is an ASSERT is swallowed in one
// of two ways depending on which signals it names -- both measured on a
// corpus, both once silent:
//
//   over an output   it is not an obligation (reset contracts are excluded
//                    from the product and from --prove) and not a premise
//                    (its signals are not all inputs), so it disappears
//                    entirely: no verdict, no line in any file, no count.
//   over inputs only it becomes an INITIAL-STATE PREMISE. An assertion the
//                    boundary wrote as an obligation is then granted to the
//                    engine instead of being discharged, which is the one
//                    direction that can make a proof succeed.
//
// RULING 8 (Leiqi, 2026-08-04): this is a HARD ERROR and not a warning. The
// prefix has no legal `assert' use at all, so the false-positive surface is
// zero; the second direction above is the error class that puts a proof
// nobody discharged into a published table; and stderr is a weak channel in a
// run that prints for minutes. The counter-argument on file -- that one
// misspelling then stops a whole campaign -- is answered by where the check
// sits: it runs on the elaborated monitor set, before a single edge is
// transported and before any engine is started, so the run costs an
// elaboration rather than an evening.
//
// The other direction stays a warning and is deliberately not moved here: a
// genuine `assume'-labelled reset contract that feeds no premise at some
// landing (prove/Environment.cpp) is a fact about where it landed, not a
// mislabel, and it has legitimate shapes.
//
// Returns how many offenders were named. The caller stops on non-zero.
std::size_t reportReservedLabels(const veval::automaton::MonitorSet& set) {
    std::size_t offenders = 0;
    for (const auto& monitor : set.monitors) {
        if (!monitor.isResetContract || monitor.isAssumption) continue;
        offenders++;
        std::cerr
            << "error: reserved label -- " << monitor.property
            << ": `reset_contract...' is reserved for a reset-contract "
               "environment fact, which must be written `assume property'. "
               "This entry is an `assert', so it is not an obligation of any "
               "module (reset contracts are never proved) and it carries no "
               "semantic class; over inputs alone it would instead be GRANTED "
               "to the engine as an initial-state premise. Rename it, or "
               "write it as an assumption if a reset contract is what was "
               "meant.\n";
    }
    if (offenders != 0)
        std::cerr << "error: " << offenders << " entr"
                  << (offenders == 1 ? "y claims" : "ies claim")
                  << " the reserved `reset_contract' prefix on an `assert'. "
                     "Nothing was transported and nothing was proved (ruling "
                     "8, 2026-08-04).\n";
    return offenders;
}

// The file that DECLARES the boundary's top module.
//
// That file is the specification the properties were written in, and a Tier-2
// entry is only useful if it can say where to go and read the property in
// full. The rule is scripts/table.py's: the netlist declares the design, the
// specification declares the top the tool was pointed at. First match wins --
// the Makefile passes the specification before the netlist -- and no match is
// not an error: the pointer then names the module and the run goes on.
std::string boundarySpecPath(const veval::frontend::ElaborateOptions& options) {
    for (const auto& file : options.files) {
        std::ifstream in(file);
        if (!in) continue;
        std::string line;
        while (std::getline(in, line)) {
            auto at = line.find_first_not_of(" \t");
            if (at == std::string::npos) continue;
            if (line.compare(at, 6, "module") != 0) continue;
            at = line.find_first_not_of(" \t", at + 6);
            if (at == std::string::npos ||
                line.compare(at, options.top.size(), options.top) != 0)
                continue;
            auto after = at + options.top.size();
            if (after < line.size() &&
                (std::isalnum(static_cast<unsigned char>(line[after])) ||
                 line[after] == '_' || line[after] == '$'))
                continue;
            return file;
        }
    }
    return {};
}

// `--escalate-ladder prove:5,prove:10,bmc:25' as stages.
//
// On the command line rather than compiled in, for exactly the reason the two
// prove valves are: a ladder that cannot be moved from the entry point gets
// moved by editing the tool, and then a run's ladder is whatever the file
// said that day. The stage NAME is derived from the rung so that the cell
// directory a reader opens is labelled with what ran in it.
std::vector<veval::prove::SbyStage> parseLadder(const std::string& text) {
    std::vector<veval::prove::SbyStage> stages;
    std::size_t at = 0;
    while (at <= text.size()) {
        auto comma = text.find(',', at);
        auto rung = text.substr(at, comma == std::string::npos
                                        ? std::string::npos
                                        : comma - at);
        at = comma == std::string::npos ? text.size() + 1 : comma + 1;
        if (rung.empty()) continue;
        auto colon = rung.find(':');
        if (colon == std::string::npos)
            throw std::runtime_error("--escalate-ladder: `" + rung +
                                     "' is not `mode:depth'");
        auto mode = rung.substr(0, colon);
        if (mode != "prove" && mode != "bmc")
            throw std::runtime_error("--escalate-ladder: mode must be `prove' "
                                     "or `bmc', not `" + mode + "'");
        std::size_t depth = 0;
        try {
            depth = std::stoul(rung.substr(colon + 1));
        } catch (const std::exception&) {
            // Named, because `stoul' throws `invalid argument' and a run that
            // stops on those two words leaves a reader guessing which of the
            // rungs on the line was the bad one.
            throw std::runtime_error("--escalate-ladder: rung `" + rung +
                                     "' has no depth -- `" +
                                     rung.substr(colon + 1) +
                                     "' is not a number");
        }
        stages.push_back({mode + "_d" + std::to_string(depth), mode, depth});
    }
    if (stages.empty())
        throw std::runtime_error("--escalate-ladder: no stages");
    return stages;
}

// Everything `--escalate sby' needs, assembled and CHECKED BEFORE the run
// proves anything.
//
// Every failure here is a failure of the invocation, not of a landing, so it
// stops the run: discovering after fifty minutes of proving that the adapter
// was never on disk would waste the fifty minutes and, worse, produce a
// verdict file whose unknown rows read as "sby could not decide them".
veval::prove::SbyOptions sbyOptions(const Invocation& invocation) {
    veval::prove::SbyOptions options;
    if (invocation.escalate.empty()) return options;
    if (invocation.escalate != "sby")
        throw std::runtime_error("--escalate: the only engine is `sby', not `" +
                                 invocation.escalate + "'");
    if (!invocation.prove)
        throw std::runtime_error(
            "--escalate sby escalates what `--prove' left unknown, so it needs "
            "--prove; on its own there is nothing for it to escalate");

    options.enabled = true;
    options.adapter = invocation.escalateAdapter.empty()
                          ? veval::prove::resolveSbyAdapter(invocation.program)
                          : invocation.escalateAdapter;
    if (options.adapter.empty())
        throw std::runtime_error(
            "--escalate sby: consflow_sby was not found beside the "
            "binary; give it with --escalate-adapter or $VEVAL_SBY_ADAPTER");
    {
        std::ifstream probe(options.adapter);
        if (!probe)
            throw std::runtime_error("--escalate sby: cannot read the adapter " +
                                     options.adapter);
    }

    // WHERE THE EVIDENCE GOES. A refuted row points at a counterexample and a
    // proved row at the solver's own transcript; both have to be written
    // somewhere a reader can find them, and inventing a directory under
    // whatever the working directory happened to be is how a run litters.
    options.workDir = invocation.escalateWork;
    if (options.workDir.empty()) {
        if (invocation.logDir.empty())
            throw std::runtime_error(
                "--escalate sby needs somewhere to put the cells: give --log "
                "DIR (they go in <log>/sby/) or --escalate-work DIR");
        options.workDir =
            (std::filesystem::path(invocation.logDir) / "sby").string();
    }
    // ABSOLUTE FROM HERE ON. The adapter changes directory to run sby, and a
    // relative cell path handed across that boundary is interpreted a second
    // time underneath the cell -- on coral every one of the 19 whole-chip
    // stages died with `/usr/bin/time: <path>: No such file or directory' and
    // exit 125 before yosys started. The adapter resolves what it is given as
    // well; both, because the paths also travel into verdicts.json as
    // pointers a reader follows from wherever they happen to be standing.
    options.workDir = std::filesystem::absolute(options.workDir).string();
    options.productDir =
        (std::filesystem::path(options.workDir) / "products").string();

    // THE DESIGN, as stock yosys must read it: this run's own inputs with the
    // boundary specification removed. The boundary file is where the SVA the
    // OSS front end cannot parse lives, and it is not part of the design --
    // the product's own wrapper takes its place.
    // ABSOLUTE, and this is not tidiness. sby copies the wrapper into its own
    // work directory and runs yosys from there, so a design path relative to
    // the directory veval was launched from resolves to nothing and the cell
    // dies with `File not found' -- which the ladder would report as `sby or
    // yosys reported an error', a diagnosis about the solver for a fact about
    // a path. Resolved here, where the run's own working directory is still
    // the right frame of reference.
    const auto boundaryFile = boundarySpecPath(invocation.options);
    for (const auto& file : invocation.options.files)
        if (file != boundaryFile)
            options.designFiles.push_back(
                std::filesystem::absolute(file).string());
    if (options.designFiles.empty())
        throw std::runtime_error(
            "--escalate sby: every input file is the boundary specification, "
            "so there is no design for yosys to read; the design and the "
            "boundary must be separate files");
    for (const auto& path : invocation.options.includePaths)
        options.includePaths.push_back(
            std::filesystem::absolute(path).string());
    options.defines = invocation.options.defines;
    options.systemVerilog = invocation.options.systemVerilog;
    options.wallLimitSeconds = invocation.escalateTimeoutSeconds;
    options.memoryGb = invocation.escalateMemoryGb;
#ifdef __APPLE__
    options.solver = "z3";
#endif
    options.ossCadBin = invocation.escalateOssCad;
    options.stages = parseLadder(invocation.escalateLadder);
    return options;
}


} // namespace veval::cli
