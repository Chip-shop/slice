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
    check(bool(admitLanding(unprintable, LandingUse::Exact)) && !isTier1(unprintable),
          "an exact native monitor need not have a printable SVA form");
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
                           "--prove", "--engine", "k-induction", "--bound", "4"}, "product");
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
        for (const auto& source : items(evaluation["properties"])) {
            if (text(source["property"]) != "assume_unit.p_accumulate") continue;
            for (const auto& landing : items(source["properties"]))
                if (text(landing["instance"]) == "assume_unit.u_pe")
                    found = text(landing["transported"]["verdict"]) == (split ? "proved" : "refuted");
        }
        check(found, "evaluate applies the requested placement policy: " + mode);
    }
}

int main(int argc, char** argv) {
    try {
        if (argc != 4) throw std::runtime_error("usage: check VEVAL CORPUS EXPERIMENT_DIR");
        const auto out = fs::path(argv[3]) / ("landing-admission-" + std::to_string(getpid()));
        fs::create_directories(out);
        admissionTests(argv[2]);
        cliTests(fs::absolute(argv[1]), fs::absolute(argv[2]), out);
        std::cout << checks << " landing admission checks passed; evidence: " << out << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
