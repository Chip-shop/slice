// Contract tests use unchanged, sourced RTL/property corpora. Controlled
// metadata edits below test admission of a received record, not hardware.
#include "frontend/sva/PropertyMonitor.h"
#include "frontend/rtl/ElaboratedDesign.h"
#include "util/database/Json.h"
#include "../../src/lowering/connectivity/ConnectionMap.h"
#include "../../src/lowering/propagation/LandingEligibility.h"
#include "../../src/lowering/output/WriteLocalSpecs.h"
#include "../../src/lowering/propagation/PropertyLowering.h"
#include <cerrno>
#include <fcntl.h>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <sys/wait.h>
#include <unistd.h>

namespace fs = std::filesystem;
using namespace veval::lowering;
using namespace veval::result_validation;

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
static std::vector<PropertyLanding> landings(const fs::path& file, const std::string& top) {
    veval::frontend::ElaborateOptions options;
    options.files = {file.string()};
    options.top = top;
    options.verbosity = 0;
    auto design = veval::frontend::ElaboratedDesign::elaborate(options);
    auto monitors = veval::sva::monitors(design.transitionSystem(), design.messageHandler());
    check(!monitors.monitors.empty(), "no monitors: check Spot's ltl2tgba dependency");
    return lowerProperties(monitors, connectionMap(design.transitionSystem()),
                        signalAliases(design.transitionSystem()));
}
static const PropertyLanding& find(const std::vector<PropertyLanding>& rows, const std::string& property,
                             const std::string& instance) {
    for (const auto& row : rows)
        if (row.property == property && row.instance == instance) return row;
    throw std::runtime_error("missing landing: " + property + " at " + instance);
}

static void admissionTests(const fs::path& corpus) {
    singlePathPlacement = false;
    const auto rows = landings(corpus / "roundtrip_gate_unit.sv", "top");
    const auto& narrowed = find(rows, "top.p_observed", "top.u_port");
    check(narrowed.result == LoweringCoverage::Full && narrowed.certified && !narrowed.roundTrips,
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
    check(weaker.result == LoweringCoverage::Partial && usableAsAssumption(weaker) &&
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
    std::vector<PropertyLanding> siblings{producer, wholeReader, partialReader};
    std::vector<StoppedAbove> stopped;
    placeSinglePath(siblings, &stopped);
    check(stopped.size() == 3 && !siblings[2].placed &&
              siblings[2].result == LoweringCoverage::Partial &&
              siblings[2].stopReason == "shared-by-siblings" &&
              siblings[2].stoppedAt.empty() && !usableAsAssumption(siblings[2]),
          "a partial reader cannot survive beside two complete sibling arrivals");
    std::vector<PropertyLanding> soleProducer{producer, partialReader};
    placeSinglePath(soleProducer);
    check(soleProducer[0].placed && !soleProducer[1].placed &&
              soleProducer[1].stopReason == "off-path",
          "a partial reader cannot choose or branch the sole complete producer path");
    std::vector<PropertyLanding> loneReader{partialReader};
    placeSinglePath(loneReader);
    check(!loneReader[0].placed && loneReader[0].stopReason == "not-established-here",
          "a partial reader alone still cannot establish the source property");
    auto partialProducer = partialReader;
    partialProducer.isAssumptionHere = false;
    auto reset = partialReader;
    reset.isResetContract = true;
    std::vector<PropertyLanding> exempt{weaker, reset, partialProducer};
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
    invoke("transport", {"--out", (out / "products").string(),
                          "--log", (out / "product-log").string()}, "product");
    check(!fs::exists(out / "product-log" / "verdicts.json"),
          "generation does not manufacture a proof result");
    const auto jobs = binary.parent_path() / "consflow_jobs";
    run(jobs, {"--out", (out / "products").string(), "--log", (out / "product-log").string(),
               "--jobs", (out / "jobs").string(), "--design", fixture}, out / "job-generation");
    const auto index = parse(read(out / "jobs" / "index.json"));
    check(items(index["jobs"]).empty(), "failed round trip produces no runnable local obligation");
    for (const auto& job : items(index["jobs"]))
        check(text(job["instance"]) != "top.u_port",
              "invalid narrowed sentence is absent from the external solver queue");
    // Current external-check premise and result semantics are exercised by
    // native_runtime, check, and check_strategies. The removed embedded
    // evaluator's reporting/accounting options are no longer a public API.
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
