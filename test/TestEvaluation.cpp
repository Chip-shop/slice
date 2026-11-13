// Evaluation contracts on unchanged sourced corpora: query configuration,
// backend premise receipts, and preflight classification under tiny budgets.
#include "qualify/Json.h"
#include "frontend/ElaboratedDesign.h"
#include "prove/Environment.h"
#include <ebmc/transition_system.h>
#include <util/namespace.h>
#include <algorithm>
#include <cerrno>
#include <cstdlib>
#include <fcntl.h>
#include <fstream>
#include <iostream>
#include <stdexcept>
#include <sys/wait.h>
#include <unistd.h>

namespace fs = std::filesystem;
using namespace veval::qualify;
namespace {
unsigned checks = 0;
void check(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
    ++checks;
}
std::string read(const fs::path& file) {
    std::ifstream in(file);
    check(bool(in), "read " + file.string());
    return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}
void write(const fs::path& file, const std::string& contents) {
    std::ofstream out(file);
    out << contents;
    check(bool(out), "write " + file.string());
}
bool contains(const J& values, const std::string& name) {
    for (const auto& value : items(values)) if (text(value) == name) return true;
    return false;
}
const J& property(const J& result, const std::string& name) {
    for (const auto& row : items(result["properties"]))
        if (text(row["property"]) == name) return row;
    throw std::runtime_error("missing property " + name);
}
const J& local(const J& row, const std::string& instance) {
    for (const auto& landing : items(row["properties"]))
        if (text(landing["instance"]) == instance) return landing["transported"];
    throw std::runtime_error("missing landing " + instance);
}
struct Cli {
    fs::path binary, corpus, out;
    std::string run(std::vector<std::string> args, const std::string& name,
                    bool inject = false, int expected = 0) const {
        args.insert(args.begin(), binary.string());
        const auto pid = fork();
        check(pid >= 0, "fork CLI");
        if (pid == 0) {
            const int output = open((out / (name + ".stdout")).c_str(), O_WRONLY | O_CREAT | O_EXCL, 0600);
            const int error = open((out / (name + ".stderr")).c_str(), O_WRONLY | O_CREAT | O_EXCL, 0600);
            if (output < 0 || error < 0 || dup2(output, 1) < 0 || dup2(error, 2) < 0) _exit(126);
            close(output); close(error);
            if (inject) setenv("VEVAL_INJECT_DROPPED_PREMISE", "1", 1);
            std::vector<char*> argv;
            for (auto& arg : args) argv.push_back(arg.data());
            argv.push_back(nullptr);
            execv(argv[0], argv.data());
            _exit(127);
        }
        int status = 0;
        pid_t waited;
        do { waited = waitpid(pid, &status, 0); } while (waited < 0 && errno == EINTR);
        check(waited == pid && WIFEXITED(status) && WEXITSTATUS(status) == expected,
              "CLI exit: " + name + "; inspect retained stdout/stderr");
        return read(out / (name + ".stdout"));
    }
    std::vector<std::string> arguments(const std::string& file, const std::string& top) const {
        return {"evaluate", (corpus / file).string(), "--top", top, "--engine", "k-induction",
                "--bound", "4", "--timeout", "5", "--json", "-v", "0"};
    }
};

void profiles(const Cli& cli) {
    const std::string top = "dropped_assumption_unit";
    const auto target = top + ".p_lockstep", assumption = top + ".asm_next", instance = top + ".u_lock";
    const auto allowLocal = cli.out / "local.tsv", allowTop = cli.out / "top.tsv", wrong = cli.out / "wrong.tsv";
    write(allowLocal, instance + '\t' + assumption + '\n');
    write(allowTop, top + '\t' + assumption + '\n');
    write(wrong, instance + ".sibling\t" + assumption + '\n' + instance + '\t' + assumption + "_copy\n");
    struct Case { std::string name, profile, allowlist; bool atTop, atChild; };
    const std::vector<Case> cases{
        {"full", "full", "", true, true}, {"isolation", "isolation", "", false, false},
        {"local", "allowlist", allowLocal.string(), false, true},
        {"top", "allowlist", allowTop.string(), true, false},
        {"wrong", "allowlist", wrong.string(), false, false}};
    for (bool split : {false, true}) for (const auto& entry : cases) {
        auto args = cli.arguments("dropped_assumption_unit.sv", top);
        if (split) args.insert(args.end(), {"--placement", "split"});
        args.insert(args.end(), {"--environment-profile", entry.profile});
        if (!entry.allowlist.empty()) args.insert(args.end(), {"--environment-allowlist", entry.allowlist});
        const auto name = std::string(split ? "split-" : "default-") + entry.name;
        const auto result = parse(cli.run(args, name));
        const auto& row = property(result, target);
        for (bool atTop : {true, false}) {
            const auto& attempt = atTop ? row["monolithic"] : local(row, instance);
            const bool allowed = atTop ? entry.atTop : entry.atChild;
            check(text(attempt["verdict"]) == (allowed ? "proved" : "refuted"), name + " verdict");
            check(items(attempt["assumptions_requested"]).size() == (allowed ? 1u : 0u) &&
                      contains(attempt["assumptions_requested"], assumption) == allowed,
                  name + " requested premises follow exact instance/property selection");
            check(attempt["premises_reported"].is_true() &&
                      equal(attempt["assumptions_in_force"], attempt["assumptions_requested"]) &&
                      items(attempt["assumptions_dropped"]).empty(), name + " installed receipt");
        }
        args[0] = "prove";
        args.erase(std::find(args.begin(), args.end(), "--json"));
        const auto proof = cli.run(args, "prove-" + name);
        check(proof.find(entry.atChild ? "   proved" : "   refuted") != proof.npos &&
                  proof.find(entry.atChild ? "[assuming 1]" : "[assuming 0]") != proof.npos,
              name + " prove and evaluate agree on the local question");
    }
    auto invalid = cli.arguments("dropped_assumption_unit.sv", top);
    invalid.insert(invalid.end(), {"--environment-profile", "invalid"});
    cli.run(invalid, "invalid-profile", false, 1);
    check(read(cli.out / "invalid-profile.stderr").find("must be full, isolation, or allowlist") != std::string::npos,
          "evaluate validates the profile instead of ignoring it");

    auto entailment = cli.arguments("assume_unit.sv", "assume_unit");
    entailment.insert(entailment.end(), {"--entailment", "--placement", "split", "--environment-profile", "isolation"});
    const auto result = parse(cli.run(entailment, "entailment-isolation"));
    const auto& attempt = local(property(result, "assume_unit.p_accumulate"), "assume_unit.u_pe");
    check(text(attempt["verdict"]) == "unsupported" && items(attempt["assumptions_requested"]).empty() &&
              !attempt["premises_reported"].is_true(), "profile also filters SelfAssumption before entailment admission");
}

void receipts(const Cli& cli) {
    auto args = cli.arguments("dropped_assumption_unit.sv", "dropped_assumption_unit");
    const auto dropped = parse(cli.run(args, "dropped", true));
    const auto& row = property(dropped, "dropped_assumption_unit.p_lockstep");
    for (const auto* attempt : {&row["monolithic"], &local(row, "dropped_assumption_unit.u_lock")}) {
        check(text((*attempt)["verdict"]) == "inconclusive" && (*attempt)["premises_reported"].is_true() &&
                  items((*attempt)["assumptions_in_force"]).empty() &&
                  contains((*attempt)["assumptions_dropped"], "dropped_assumption_unit.asm_next"),
              "both columns carry the backend's withdrawn-premise receipt");
    }
    for (const std::string budget : {"memory", "timeout"}) {
        auto limited = args;
        limited.insert(limited.end(), {"--" + budget, "0.000001"});
#ifdef __APPLE__
        if (budget == "memory") {
            cli.run(limited, "limited-memory", false, 1);
            check(read(cli.out / "limited-memory.stderr").find("memory-limited proofs are not yet supported on macOS") != std::string::npos,
                  "macOS refuses unenforceable memory caps before evaluation");
            continue;
        }
#endif
        const auto result = parse(cli.run(limited, "limited-" + budget));
        const auto& source = property(result, "dropped_assumption_unit.p_lockstep");
        for (const auto* attempt : {&source["monolithic"], &local(source, "dropped_assumption_unit.u_lock")})
            check(text((*attempt)["verdict"]) == (budget == "memory" ? "error" : "timeout") &&
                      !(*attempt)["premises_reported"].is_true() &&
                      (*attempt)["assumptions_in_force"].is_null() && (*attempt)["environment_in_force"].is_null() &&
                      (*attempt)["assumptions_dropped"].is_null() && (*attempt)["environment_dropped"].is_null() &&
                      contains((*attempt)["assumptions_requested"], "dropped_assumption_unit.asm_next"),
                  "an unstarted/interrupted attempt reports unknown installation while retaining the question");
    }
    args.erase(std::find(args.begin(), args.end(), "--json"));
    const auto textReport = cli.run(args, "dropped-text", true);
    check(textReport.find("assumptions dropped: dropped_assumption_unit.asm_next") != textReport.npos,
          "text reports dropped premises too");

    for (const std::string top : {"reset_contract_unit", "derived_premise_unit"}) {
        auto environmentArgs = cli.arguments(top + ".sv", top);
        environmentArgs.insert(environmentArgs.end(), {"--placement", "split"});
        const auto result = parse(cli.run(environmentArgs, top));
        std::size_t seen = 0;
        auto inspect = [&](const J& attempt) {
            if (attempt.is_null()) return;
            for (const auto& condition : items(attempt["environment_requested"])) {
                ++seen;
                const auto name = text(condition);
                check(name.find(top == "reset_contract_unit" ? "initial: " : "always:  ") == 0,
                      "both columns preserve the environment's time scope");
                check(attempt["premises_reported"].is_true() && contains(attempt["environment_in_force"], name),
                      "submitted derived premise appears in the backend receipt");
            }
        };
        for (const auto& source : items(result["properties"])) {
            inspect(source["monolithic"]);
            for (const auto& landing : items(source["properties"])) inspect(landing["transported"]);
        }
        check(seen > 0, top + " exercises derived environment receipts");
    }
    // The existing new-ic3 backend returns no witness for this sourced reset
    // case. Its refutation is withdrawn, including its derived conditions.
    auto lostEnvironment = cli.arguments("reset_contract_unit.sv", "reset_contract_unit");
    lostEnvironment.insert(lostEnvironment.end(), {"--placement", "split", "--engine", "new-ic3"});
    const auto result = parse(cli.run(lostEnvironment, "environment-withdrawn"));
    const auto& source = property(result, "reset_contract_unit.p_reset_no_accept");
    for (const auto* attempt : {&source["monolithic"], &local(source, "reset_contract_unit.u_dut.u_leaf")})
        check(text((*attempt)["verdict"]) == "inconclusive" && (*attempt)["premises_reported"].is_true() &&
                  items((*attempt)["environment_in_force"]).empty() &&
                  !items((*attempt)["environment_dropped"]).empty() &&
                  equal((*attempt)["environment_dropped"], (*attempt)["environment_requested"]),
              "witness-free refutations disclose withdrawn derived premises in both columns");
}

void unsupported(const Cli& cli) {
    for (const std::string memory : {"0", "0.000001"}) {
        auto args = cli.arguments("sby_unit.sv", "sby_unit");
        args.insert(args.begin() + 2, (cli.corpus / "sby_unit_design.v").string());
        args.insert(args.end(), {"--property", "p_stream_eventually", "--placement", "split", "--memory", memory});
#ifdef __APPLE__
        if (memory != "0") {
            cli.run(args, "liveness-" + memory, false, 1);
            continue;
        }
#endif
        const auto result = parse(cli.run(args, "liveness-" + memory));
        const auto& row = property(result, "sby_unit.p_stream_eventually");
        check(text(row["monolithic"]["verdict"]) == "unsupported", "liveness preflight is independent of worker memory");
        check(!items(row["properties"]).empty(), "liveness exercises the local preflight too");
        for (const auto& landing : items(row["properties"]))
            check(text(landing["transported"]["verdict"]) == "unsupported" &&
                      !landing["transported"]["premises_reported"].is_true(),
                  "local liveness remains a non-verdict without starting a worker");
    }
}

void rerootRefusal(const Cli& cli) {
    veval::frontend::ElaborateOptions options;
    options.files = {(cli.corpus / "reset_contract_unit.sv").string()};
    options.top = "reset_contract_unit"; options.verbosity = 0;
    auto source = veval::frontend::ElaboratedDesign::elaborate(options);
    auto& system = source.transitionSystem();
    const auto monitors = veval::automaton::monitors(system, source.messageHandler());
    const auto edges = veval::transport::connectionMap(system);
    const auto rows = veval::transport::transportAll(monitors, edges, veval::transport::signalAliases(system));
    namespacet ns{system.symbol_table};
    const auto environments = veval::prove::environment(rows, edges, system, ns);
    bool tested = false;
    for (const auto& [instance, environment] : environments) {
        if (environment.premises.empty()) continue;
        const auto valid = veval::prove::forChild(environment, instance, instance);
        const auto outside = veval::prove::forChild(environment, instance + ".absent", instance);
        check(!valid.shown.empty() && valid.rejected.empty() && outside.shown.empty() &&
                  outside.rejected == valid.shown && outside.empty(),
              "out-of-scope derived conditions are rejected rather than listed as requested");
        tested = true;
    }
    check(tested, "sourced reset conditions exercise re-rooting refusals");
}
}
int main(int argc, char** argv) {
    try {
        check(argc == 4, "usage: test_evaluation VEVAL CORPUS EXPERIMENT_DIR");
        const auto out = fs::absolute(argv[3]) / ("evaluation-" + std::to_string(getpid()));
        check(fs::create_directory(out), "fresh evidence directory");
        std::cerr << "evaluation evidence: " << out << '\n';
        const Cli cli{fs::absolute(argv[1]), fs::absolute(argv[2]), out};
        profiles(cli); receipts(cli); unsupported(cli); rerootRefusal(cli);
        std::cout << checks << " evaluation checks passed; evidence " << out << '\n';
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
