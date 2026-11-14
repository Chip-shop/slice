// Crosscheck unchanged, hand-annotated SVA corpora through two independent
// encodings. Bounds are measurements of each encoding, not assertion ticks.
#include "util/database/Json.h"
#include "../../src/util/process/RunWithResourceLimits.h"
#include "frontend/rtl/ElaboratedDesign.h"
#include "frontend/sva/PropertyMonitor.h"
#include <trans-word-level/next_symbol.h>
#include <util/arith_tools.h>
#include <util/replace_expr.h>
#include <util/namespace.h>
#include <util/symbol_table.h>
#include <solvers/flattening/bv_pointers.h>
#include <solvers/sat/satcheck.h>
#include <algorithm>
#include <cerrno>
#include <cstdlib>
#include <fcntl.h>
#include <fstream>
#include <iostream>
#include <optional>
#include <regex>
#include <sstream>
#include <sys/wait.h>
#include <unistd.h>

namespace fs = std::filesystem;
using namespace veval::result_validation;
namespace {
using States = std::map<std::string, std::string>;
struct Expected {
    std::string verdict;
    std::optional<unsigned> completion;
};

void need(bool condition, const std::string& message) {
    if (!condition) throw std::runtime_error(message);
}
std::string read(const fs::path& path) {
    std::ifstream in(path);
    need(bool(in), "cannot read " + path.string());
    return {std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>()};
}

std::map<std::string, Expected> expectations(const fs::path& path) {
    std::istringstream in(read(path));
    std::map<std::string, Expected> result;
    const std::regex row(R"(^//\s+(\w+)\s+(hold|refuted at t=(\d+))\s*$)");
    bool inside = false;
    for (std::string line; std::getline(in, line);) {
        if (line.find(":hand-verdicts:") != std::string::npos) { inside = true; continue; }
        if (inside && line.find(":end:") != std::string::npos) break;
        std::smatch match;
        if (!inside || !std::regex_match(line, match, row)) continue;
        Expected expected{match[2] == "hold" ? "bounded-clean" : "refuted", {}};
        if (match[3].matched) expected.completion = std::stoul(match[3]);
        need(result.emplace(match[1], expected).second, "duplicate hand verdict");
    }
    need(!result.empty(), "no hand verdicts in " + path.string());
    return result;
}

int run(std::vector<std::string> args, const fs::path& output) {
    save(output.string() + ".command.json", [&] {
        auto command = list();
        for (const auto& arg : args) append(command, str(arg));
        return command;
    }());
    const auto result = veval::verification::execute(args, output.string() + ".stdout",
        fs::current_path(), monotonic() + 30, 0, 2, false, output.string() + ".stderr");
    need(result.cleanupComplete && !result.stopped && !result.timedOut,
         "command cleanup or deadline failure: " + output.string());
    return result.exitCode;
}

States ebmcStates(const fs::path& path, unsigned bound) {
    States result;
    const auto data = parse(read(path));
    for (const auto& property : items(data["properties"])) {
        const auto name = text(property["identifier"]);
        const auto status = text(property["status"]);
        const auto label = name.substr(name.rfind('.') + 1);
        const auto state = status == "REFUTED" ? "refuted" :
            status == "PROVED up to bound " + std::to_string(bound) ? "bounded-clean" : "unknown";
        need(result.emplace(label, state).second, "duplicate EBMC property " + label);
    }
    return result;
}

// Check the shared SVA encoding against each corpus's explicit four-cycle
// input trace. This is a test-only monitor query, not a production solver.
// The external EBMC side checks the unchanged RTL independently; hand verdicts
// remain the oracle for both encodings, including their first failing bound.
States monitorStates(const veval::sva::MonitorSet& monitors, unsigned bound,
                     message_handlert& handler) {
    States result;
    for (const auto& m : monitors.monitors) {
        symbol_tablet symbols;
        namespacet ns{symbols};
        satcheckt sat{handler};
        bv_pointerst solver{ns, sat, handler};
        auto frame = [&](exprt expression, unsigned tick) {
            replace_mapt replacements;
            replacements.insert({m.stateSymbol, symbol_exprt{"state" + std::to_string(tick), m.stateSymbol.type()}});
            replacements.insert({next_symbol_exprt{m.stateSymbol.get_identifier(), m.stateSymbol.type()},
                                 symbol_exprt{"state" + std::to_string(tick + 1), m.stateSymbol.type()}});
            const std::map<std::string, bool> inputs{{"a", tick % 4 == 0}, {"b", tick % 4 == 2},
                {"hold", tick % 4 != 3}, {"rst_n", tick % 4 != 0}, {"one", true}, {"never", false}};
            for (const auto& atom : m.atomSymbols()) {
                const auto name = id2string(atom.get_identifier());
                const auto leaf = name.substr(name.find_last_of('.') + 1);
                need(inputs.count(leaf), "unknown corpus input " + name);
                replacements.insert({atom, from_integer(inputs.at(leaf) ? 1 : 0, atom.type())});
            }
            replace_expr(replacements, expression);
            return expression;
        };
        solver.set_to_true(frame(m.init, 0));
        std::vector<exprt> errors;
        for (unsigned tick = 0; tick <= bound; ++tick) {
            solver.set_to_true(frame(m.trans, tick));
            errors.push_back(frame(m.errorSignal, tick));
        }
        solver.set_to_true(disjunction(errors));
        const auto answer = solver();
        need(answer != decision_proceduret::resultt::D_ERROR, "monitor trace query failed");
        const auto label = m.property.substr(m.property.rfind('.') + 1);
        need(result.emplace(label, answer == decision_proceduret::resultt::D_SATISFIABLE
            ? "refuted" : "bounded-clean").second, "duplicate monitor " + label);
    }
    return result;
}

std::optional<unsigned> firstRefutation(const std::vector<States>& trail, const std::string& label) {
    for (unsigned bound = 0; bound < trail.size(); ++bound)
        if (trail[bound].at(label) == "refuted") return bound;
    return {};
}
J number(const std::optional<unsigned>& value) { return value ? num(*value) : J{}; }
J states(const std::vector<States>& trail, const std::string& label) {
    auto result = list();
    for (const auto& step : trail) append(result, str(step.at(label)));
    return result;
}
} // namespace

int main(int argc, char** argv) {
    try {
        need(argc == 6, "usage: consflow_sva_crosscheck VEVAL EBMC CORPUS OUT BOUND");
        const std::string boundText = argv[5];
        need(std::regex_match(boundText, std::regex("[0-9]+")), "invalid bound");
        const auto ceiling = std::stoul(boundText);
        need(ceiling >= 3 && ceiling <= 20, "crosscheck bound must be in [3,20]");
        auto out = fs::absolute(argv[4]);
        fs::create_directories(out);
        if (!fs::is_empty(out)) {
            std::string pattern = (out / "run-XXXXXX").string();
            need(mkdtemp(pattern.data()) != nullptr, "cannot create fresh output directory");
            out = pattern;
        }
        fs::create_directories(out / "raw");
        std::ofstream identities(out / "identities.stdout");
        for (const auto &path : {fs::path(argv[1]), fs::path(argv[2]),
                 fs::path(argv[3]) / "implication.sv", fs::path(argv[3]) / "sequence_ops.sv"})
            identities << veval::verification::fileDigest(path) << "  " << path.string() << '\n';
        identities.close();
        need(bool(identities), "cannot record input identities");
        auto report = object({{"schema", str("consflow-sva-crosscheck/1")},
                              {"bound", num(ceiling)}, {"checks", list()}});
        auto rows = list();
        unsigned failures = 0, count = 0;
        for (const auto& family : {"implication", "sequence_ops"}) {
            const auto source = fs::absolute(fs::path(argv[3]) / (std::string(family) + ".sv"));
            const auto hand = expectations(source);
            veval::frontend::ElaborateOptions options;
            options.files = {source.string()}; options.top = "top"; options.verbosity = 0;
            auto design = veval::frontend::ElaboratedDesign::elaborate(options);
            auto monitors = veval::sva::monitors(design.transitionSystem(), design.messageHandler());
            std::vector<States> ebmc, veval;
            for (unsigned bound = 0; bound <= ceiling; ++bound) {
                const auto prefix = out / "raw" / (std::string(family) + ".bound" + std::to_string(bound));
                const auto left = prefix.string() + ".ebmc";
                const auto right = prefix.string() + ".veval";
                const auto status = run({argv[2], source.string(), "--top", "top", "--bound",
                                         std::to_string(bound), "--json-result", left + ".json"}, left);
                need(status == 0 || status == 10, "EBMC failed: " + left);
                ebmc.push_back(ebmcStates(left + ".json", bound));
                veval.push_back(monitorStates(monitors, bound, design.messageHandler()));
                auto nativeRows = object();
                for (const auto& [label, verdict] : veval.back()) put(nativeRows, label, str(verdict));
                save(right + ".json", nativeRows);
                for (const auto* side : {&ebmc.back(), &veval.back()}) {
                    need(side->size() == hand.size(), "missing or extra property rows: " + prefix.string());
                    for (const auto& [label, expected] : hand)
                        need(side->count(label) == 1 && side->at(label) != "unknown",
                             "missing/unknown verdict for " + label);
                }
                const bool refuted = std::any_of(ebmc.back().begin(), ebmc.back().end(),
                    [](const auto& entry) { return entry.second == "refuted"; });
                need(status == (refuted ? 10 : 0), "EBMC exit code disagrees with its verdicts");
            }
            for (const auto& [label, expected] : hand) {
                const auto left = firstRefutation(ebmc, label);
                const auto right = firstRefutation(veval, label);
                auto expectedNative = expected.completion;
                const bool within = std::string(family) == "sequence_ops" && label == "bad_within";
                // Spot weak closure rejects an unextendable prefix. After
                // never=0 at t=0 and t=1, neither possible length-two start
                // fits the length-three outer sequence. Its completion is
                // still t=2; these two quantities must remain separate.
                if (within) {
                    need(expected.completion == 2, "within corpus completion changed");
                    expectedNative = 1;
                }
                bool passed = left == expected.completion && right == expectedNative;
                for (unsigned bound = 0; bound <= ceiling; ++bound) {
                    const auto wantLeft = expected.completion && bound >= *expected.completion
                        ? "refuted" : "bounded-clean";
                    const auto wantRight = expectedNative && bound >= *expectedNative
                        ? "refuted" : "bounded-clean";
                    passed &= ebmc[bound].at(label) == wantLeft && veval[bound].at(label) == wantRight;
                }
                passed &= ebmc.back().at(label) == expected.verdict && veval.back().at(label) == expected.verdict;
                ++count;
                if (!passed) ++failures;
                auto row = object({{"family", str(family)}, {"property", str(label)},
                    {"check", str(passed ? "pass" : "fail")}, {"expected_verdict", str(expected.verdict)},
                    {"hand_completion_tick", number(expected.completion)},
                    {"ebmc_first_refuting_bound", number(left)},
                    {"veval_first_refuting_bound", number(right)},
                    {"expected_veval_first_refuting_bound", number(expectedNative)},
                    {"ebmc_states_by_bound", states(ebmc, label)},
                    {"veval_states_by_bound", states(veval, label)}});
                if (within) put(row, "timing_basis", str("weak-closure unextendable prefix; see test/tools/sva/README.md"));
                append(rows, std::move(row));
                std::cout << (passed ? "PASS " : "FAIL ") << family << '.' << label << '\n';
            }
        }
        put(report, "failures", num(failures));
        put(report, "checks", std::move(rows));
        save(out / "crosscheck.json", report);
        std::cout << count - failures << '/' << count << " property contracts passed; "
                  << (out / "crosscheck.json") << '\n';
        return failures == 0 ? 0 : 1;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 2;
    }
}
