// Contract tests use unchanged, sourced RTL/property corpora. Controlled
// metadata edits below test admission of a received record, not hardware.
#include "automaton/BuechiMonitor.h"
#include "frontend/ElaboratedDesign.h"
#include "qualify/Json.h"
#include "transport/ConnectionMap.h"
#include "transport/Landing.h"
#include "transport/ModuleSpec.h"
#include "transport/PropertyTransport.h"
#include <cerrno>
#include <fcntl.h>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <sys/wait.h>
#include <unistd.h>

namespace fs = std::filesystem;
using namespace veval::transport;
using namespace veval::qualify;

static unsigned checks = 0;
static void check(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
    ++checks;
}
static std::string read(const fs::path& path) {
    std::ifstream in(path);
    if (!in) throw std::runtime_error("cannot read " + path.string());
    return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}
static std::vector<Transport> landings(const fs::path& file, const std::string& top) {
    veval::frontend::ElaborateOptions options;
    options.files = {file.string()};
    options.top = top;
    options.verbosity = 0;
    auto design = veval::frontend::ElaboratedDesign::elaborate(options);
    auto monitors = veval::automaton::monitors(design.transitionSystem(), design.messageHandler());
    check(!monitors.monitors.empty(), "no monitors: check Spot's ltl2tgba dependency");
    return transportAll(monitors, connectionMap(design.transitionSystem()),
                        signalAliases(design.transitionSystem()));
}
static const Transport& find(const std::vector<Transport>& rows, const std::string& property,
                             const std::string& instance) {
    for (const auto& row : rows)
        if (row.property == property && row.instance == instance) return row;
    throw std::runtime_error("missing landing: " + property + " at " + instance);
}

static void admissionTests(const fs::path& corpus) {
    singlePathPlacement = false;
    const auto rows = landings(corpus / "roundtrip_gate_unit.sv", "top");
    const auto& narrowed = find(rows, "top.p_observed", "top.u_port");
    check(narrowed.result == TransportResult::Full && narrowed.certified && !narrowed.roundTrips,
          "the narrowing reproducer must reach the failed round-trip gate");
    for (auto use : {LandingUse::Exact, LandingUse::Obligation,
                     LandingUse::Assumption, LandingUse::SelfAssumption}) {
        auto admission = admitLanding(narrowed, use);
        check(!admission && admission.refusal() == LandingRefusal::RoundTripFailed,
              "a changed sentence must be refused for every use");
        bool rejected = false;
        try { admission.forChild("harness.u_dut"); }
        catch (const std::logic_error&) { rejected = true; }
        check(rejected, "a refused landing cannot construct a child monitor");
    }
    check(!isTier1(narrowed), "the product must refuse the same narrowing");

    const auto signedRows = landings(corpus / "signed_layout_unit.sv", "signed_layout_unit");
    const auto& unprintable = find(signedRows, "signed_layout_unit.p_cast",
                                   "signed_layout_unit.u_exp");
    check(bool(admitLanding(unprintable, LandingUse::Exact)) && isTier1(unprintable),
          "an exact signed-select monitor is printable with the explicit typed printer");
    check(usableAsAssumption(unprintable), "an exact input constraint remains usable natively");

    auto absent = unprintable;
    absent.placed = false;
    check(!admitLanding(absent, LandingUse::Exact) && !usableAsAssumption(absent),
          "unplaced landings must not return through the assumption path");
    absent = unprintable;
    absent.certified = false;
    check(!admitLanding(absent, LandingUse::Exact) && !usableAsAssumption(absent),
          "Full coverage without a built monitor admits neither proofs nor assumptions");
    absent = unprintable;
    absent.isResetContract = true;
    check(!admitLanding(absent, LandingUse::Obligation) && !usableAsAssumption(absent) &&
              !admitLanding(absent, LandingUse::SelfAssumption),
          "initial-state contracts cannot become always-assumptions or obligations");

    const auto partialRows = landings(corpus / "class_transaction.sv", "class_transaction");
    const auto& partial = find(partialRows, "class_transaction.p_tx", "class_transaction.u_port");
    check(!admitLanding(partial, LandingUse::Exact) && !usableAsAssumption(partial),
          "a missing source observation is neither an obligation nor a premise");

    const auto weakRows = landings(corpus / "partial_reach_unit.sv", "partial_reach_unit");
    const auto& weaker = find(weakRows, "partial_reach_unit.a_high_bits", "partial_reach_unit.u_lane");
    check(weaker.result == TransportResult::Partial && usableAsAssumption(weaker) &&
              !admitLanding(weaker, LandingUse::Exact),
          "a certified weaker constraint remains usable without becoming a proof obligation");

    // Placement consumes metadata, so vary the role and sibling identities of
    // these real arrival records without inventing RTL or property sentences.
    auto partialReader = weaker;
    partialReader.isAssumption = false;
    auto producer = unprintable;
    producer.property = partialReader.property;
    producer.instance = "top.producer";
    producer.isAssumptionHere = false;
    auto wholeReader = producer;
    wholeReader.instance = "top.reader";
    wholeReader.isAssumptionHere = true;
    std::vector<Transport> siblings{producer, wholeReader, partialReader};
    std::vector<StoppedAbove> stopped;
    placeSinglePath(siblings, &stopped);
    check(stopped.size() == 3 && !siblings[2].placed &&
              siblings[2].result == TransportResult::Partial &&
              siblings[2].stopReason == "shared-by-siblings" &&
              siblings[2].stoppedAt.empty() && !usableAsAssumption(siblings[2]),
          "a partial reader cannot survive beside two complete sibling arrivals");
    std::vector<Transport> soleProducer{producer, partialReader};
    placeSinglePath(soleProducer);
    check(soleProducer[0].placed && !soleProducer[1].placed &&
              soleProducer[1].stopReason == "off-path",
          "a partial reader cannot choose or branch the sole complete producer path");
    std::vector<Transport> loneReader{partialReader};
    placeSinglePath(loneReader);
    check(!loneReader[0].placed && loneReader[0].stopReason == "not-established-here",
          "a partial reader alone still cannot establish the source property");
    auto partialProducer = partialReader;
    partialProducer.isAssumptionHere = false;
    auto reset = partialReader;
    reset.isResetContract = true;
    std::vector<Transport> exempt{weaker, reset, partialProducer};
    placeSinglePath(exempt);
    check(exempt[0].placed && usableAsAssumption(exempt[0]) && exempt[1].placed && exempt[2].placed,
          "authored assumptions, reset contracts and other partial records retain their roles");

    singlePathPlacement = true;
    const auto placed = landings(corpus / "assume_unit.sv", "assume_unit");
    const auto& reader = find(placed, "assume_unit.p_clear_not_streaming", "assume_unit.u_pe");
    check(reader.isAssumptionHere && !reader.placed && !usableAsAssumption(reader),
          "single-path placement cannot leak a directional premise from an unplaced reader");
}

static std::string run(const fs::path& binary, const std::vector<std::string>& args,
                       const fs::path& output) {
    const pid_t child = fork();
    if (child < 0) throw std::runtime_error("fork failed");
    if (child == 0) {
        const int out = open((output.string() + ".stdout").c_str(), O_CREAT | O_WRONLY | O_TRUNC, 0600);
        const int err = open((output.string() + ".stderr").c_str(), O_CREAT | O_WRONLY | O_TRUNC, 0600);
        if (out < 0 || err < 0 || dup2(out, STDOUT_FILENO) < 0 || dup2(err, STDERR_FILENO) < 0)
            _exit(126);
        close(out);
        close(err);
        std::vector<std::string> owned{binary.string()};
        owned.insert(owned.end(), args.begin(), args.end());
        std::vector<char*> argv;
        for (auto& arg : owned) argv.push_back(arg.data());
        argv.push_back(nullptr);
        execv(argv.front(), argv.data());
        _exit(127);
    }
    int status = 0;
    pid_t waited;
    do { waited = waitpid(child, &status, 0); } while (waited < 0 && errno == EINTR);
    check(waited == child && WIFEXITED(status) && WEXITSTATUS(status) == 0,
          "CLI failed: " + output.string() + " (see retained stdout/stderr)");
    return read(output.string() + ".stdout");
}

static void cliTests(const fs::path& binary, const fs::path& corpus, const fs::path& out) {
    const auto fixture = (corpus / "roundtrip_gate_unit.sv").string();
    const std::vector<std::string> common{fixture, "--top", "top", "--placement", "split", "-v", "0"};
    auto invoke = [&](const std::string& command, const std::vector<std::string>& extra,
                       const std::string& name) {
        std::vector<std::string> args{command};
        args.insert(args.end(), common.begin(), common.end());
        args.insert(args.end(), extra.begin(), extra.end());
        return run(binary, args, out / name);
    };
    const auto transported = parse(invoke("transport", {"--json", "--log", (out / "transport-log").string()}, "transport"));
    check(items(transported["transports"]).size() == 1 &&
              !(*items(transported["transports"]).begin())["round_trip"].is_true(),
          "public transport reports the failed check");
    const auto proved = invoke("prove", {"--engine", "k-induction", "--bound", "4"}, "prove");
    check(proved.find("not attempted: round trip failed") != std::string::npos &&
              proved.find("   proved") == std::string::npos,
          "legacy prove refuses the narrowed sentence");
    const auto evaluated = parse(invoke("evaluate", {"--engine", "k-induction", "--bound", "4",
                                                       "--timeout", "5", "--json"}, "evaluate"));
    check(items(evaluated["properties"]).size() == 1, "evaluate retains the source property");
    const auto& row = *items(evaluated["properties"]).begin();
    check(text(row["monolithic"]["verdict"]) == "refuted" && items(row["properties"]).empty() &&
              equal(row["round_trip_failed"], num(1)),
          "evaluate preserves the real refutation and withholds the invalid local attempt");
    invoke("transport", {"--out", (out / "products").string(), "--log", (out / "product-log").string(),
                           "--prove", "--engine", "k-induction", "--bound", "4"
#ifdef __APPLE__
                           , "--prove-memory", "0"
#endif
                           }, "product");
    const auto verdicts = parse(read(out / "product-log" / "verdicts.json"));
    check(items(verdicts["verdicts"]).empty(), "product proof also attempts no invalid obligation");

    const auto positive = run(binary, {"prove", (corpus / "dropped_assumption_unit.sv").string(),
                                       "--top", "dropped_assumption_unit", "--placement", "split",
                                       "--engine", "k-induction", "--bound", "4", "-v", "0"}, out / "positive");
    check(positive.find("p_lockstep") != std::string::npos && positive.find("   proved") != std::string::npos &&
              positive.find("[assuming 1]") != std::string::npos,
          "a valid multi-cycle assumption still supports its native proof");

    for (const std::string mode : {"single-path", "split"}) {
        const bool split = mode == "split";
        std::vector<std::string> args{"prove", (corpus / "assume_unit.sv").string(),
                                      "--top", "assume_unit", "--placement", mode,
                                      "--engine", "k-induction", "--bound", "4", "-v", "0"};
        const auto proof = run(binary, args, out / ("placement-prove-" + mode));
        check(proof.find(split ? "   proved" : "   refuted") != std::string::npos &&
                  proof.find(split ? "[assuming 2]" : "[assuming 1]") != std::string::npos,
              "prove applies the requested placement policy: " + mode);
        args[0] = "evaluate";
        args.insert(args.end(), {"--json", "--timeout", "5"});
        const auto evaluation = parse(run(binary, args, out / ("placement-evaluate-" + mode)));
        bool found = false;
        bool authoredAssume = false, directionalAssume = false;
        for (const auto& source : items(evaluation["properties"])) {
            if (text(source["property"]) == "assume_unit.a_no_reset")
                authoredAssume = source["assume_only"].is_true() && source["monolithic"].is_null() &&
                                 items(source["properties"]).empty() &&
                                 equal(source["assume_only_landings"], num(1));
            if (text(source["property"]) == "assume_unit.p_clear_not_streaming")
                directionalAssume = !source["assume_only"].is_true() &&
                                    !source["monolithic"].is_null() &&
                                    items(source["properties"]).empty() &&
                                    equal(source["assume_only_landings"], num(split ? 1 : 0));
            if (text(source["property"]) != "assume_unit.p_accumulate") continue;
            for (const auto& landing : items(source["properties"]))
                if (text(landing["instance"]) == "assume_unit.u_pe")
                    found = text(landing["transported"]["verdict"]) == (split ? "proved" : "refuted");
        }
        check(found, "evaluate applies the requested placement policy: " + mode);
        check(authoredAssume && directionalAssume,
              "evaluate reports assumptions separately from attempted targets: " + mode);
        args.erase(args.end() - 3); // --json; keep the timeout for the text report.
        const auto report = run(binary, args, out / ("placement-evaluate-text-" + mode));
        const auto summary = report.substr(report.find("----\n"));
        check(summary.find(split ? "transported   1 proved, 0 refuted" : "transported   0 proved, 1 refuted")
                  != std::string::npos &&
                  summary.find(split ? "2 assume-only;" : "1 assume-only;") != std::string::npos,
              "evaluate's held count excludes both kinds of assumption: " + mode);
    }
}

static void premiseTests(const fs::path& binary, const fs::path& corpus, const fs::path& out) {
    auto evaluate = [&](const std::string& file, const std::string& top,
                        const std::string& name, const std::vector<std::string>& extra = {}) {
        std::vector<std::string> args{"evaluate", (corpus / file).string(), "--top", top,
            "--placement", "split", "--engine", "k-induction", "--bound", "4",
            "--timeout", "5", "--json", "-v", "0"};
        args.insert(args.end(), extra.begin(), extra.end());
        return parse(run(binary, args, out / name));
    };
    for (bool withAssumption : {true, false}) {
        const auto result = evaluate("dropped_assumption_unit.sv", "dropped_assumption_unit",
            withAssumption ? "premises-present" : "premises-absent",
            withAssumption ? std::vector<std::string>{} : std::vector<std::string>{"--property", "p_lockstep"});
        bool found = false;
        for (const auto& row : items(result["properties"])) {
            if (text(row["property"]) != "dropped_assumption_unit.p_lockstep") continue;
            const auto verdict = withAssumption ? "proved" : "refuted";
            check(text(row["monolithic"]["verdict"]) == verdict,
                  "monolithic baseline must explicitly receive the selected source assumptions");
            check(items(row["monolithic"]["assumptions_requested"]).size() == (withAssumption ? 1u : 0u),
                  "monolithic premises are disclosed");
            for (const auto& landing : items(row["properties"])) {
                found = true;
                check(text(landing["transported"]["verdict"]) == verdict &&
                          items(landing["transported"]["assumptions_requested"]).size() == (withAssumption ? 1u : 0u),
                      "local and monolithic queries share authored premise semantics");
            }
        }
        check(found, "the premise-dependent property must reach its child");
    }
    const auto driven = evaluate("relabel_unit.sv", "relabel_unit", "premises-driven");
    bool sawDriven = false;
    for (const auto& row : items(driven["properties"])) {
        if (row["assume_only"].is_true()) continue;
        for (const auto& premise : items(row["monolithic"]["assumptions_requested"]))
            sawDriven |= text(premise) == "relabel_unit.a_gnt_holds_copy";
        for (const auto& landing : items(row["properties"]))
            for (const auto& premise : items(landing["transported"]["assumptions_requested"]))
                check(text(premise) != text(row["property"]), "no source property can be its own premise");
    }
    check(sawDriven && read(out / "premises-driven.stderr").find("a_gnt_holds_copy") != std::string::npos,
          "authored assumptions over driven signals remain explicit disclosed conditions");

    const auto reset = evaluate("reset_contract_unit.sv", "reset_contract_driven_unit", "premises-reset");
    bool sawInitial = false, sawLocal = false;
    for (const auto& row : items(reset["properties"])) {
        for (const auto& premise : items(row["monolithic"]["environment_requested"])) {
            sawInitial = true;
            check(text(premise).find("reset_contract_power_on") != std::string::npos,
                  "only the valid input contract constrains the initial state");
        }
        for (const auto& landing : items(row["properties"]))
            sawLocal |= !items(landing["transported"]["environment_requested"]).empty();
    }
    check(sawInitial && sawLocal, "top and local queries preserve reset as an initial-state premise");

    const auto entailment = evaluate("assume_unit.sv", "assume_unit", "premises-entailment", {"--entailment"});
    bool sawEntailment = false;
    for (const auto& row : items(entailment["properties"]))
        for (const auto& landing : items(row["properties"])) {
            sawEntailment = true;
            const auto& premises = items(landing["transported"]["assumptions_requested"]);
            // Clock/reset are excluded from mentionsInput by the existing
            // policy: a_no_reset is self-contained, p_clear_not_streaming is not.
            check(premises.size() == 1 && text(*premises.begin()) == "assume_unit.a_no_reset" &&
                      text(landing["transported"]["verdict"]) == "refuted",
                  "entailment keeps SelfAssumption admission and excludes contextual/self premises");
        }
    check(sawEntailment, "the entailment control must pose a local question");
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("usage: check VEVAL CORPUS EXPERIMENT_DIR");
        const auto out = fs::path(argv[3]) / ("landing-admission-" + std::to_string(getpid()));
        fs::create_directories(out);
        admissionTests(argv[2]);
        cliTests(fs::absolute(argv[1]), fs::absolute(argv[2]), out);
        premiseTests(fs::absolute(argv[1]), fs::absolute(argv[2]), out);
        std::cout << checks << " landing admission checks passed; evidence: " << out << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
