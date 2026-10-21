#include "Context.h"
#include "util/AtomicOutput.h"
#include "util/JsonEscape.h"

#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <unistd.h>

namespace veval::fast_refute {
namespace {
namespace fs = std::filesystem;
void need(bool okay, const std::string& why) { if (!okay) throw std::runtime_error(why); }
std::string read(const fs::path& path) {
    std::ifstream in(path); need(bool(in), "Cannot read " + path.string());
    return {(std::istreambuf_iterator<char>(in)), {}};
}
void save(const fs::path& path, const std::string& text) {
    util::writeAtomic(path.string(), [&](std::ostream& out) { out << text; });
}
std::string json(const std::string& text) { return "\"" + util::jsonEscape(text) + "\""; }
Expr predicate(const Model& model, Predicate kind, const std::set<std::string>& active) {
    std::vector<Expr> parts;
    auto add = [&](const Fragments& fragments) {
        for (const auto& fragment : fragments[kind])
            parts.push_back(substitute(fragment.expression, {{"state", model.state(fragment.path, 0)},
                {"next_state", model.state(fragment.path, 1)}}));
    };
    add(model.mandatory);
    for (const auto& key : active) add(model.groups.at(key).fragments);
    return conjunction(std::move(parts));
}
}

Path contextPath(const std::string& text) {
    if (text == ".") return {};
    need(!text.empty() && text.back() != '/', "Invalid module context path");
    Path path; std::istringstream input(text); std::string cell;
    while (std::getline(input, cell, '/')) {
        need(!cell.empty() && cell != "." && cell != "..", "Invalid module context component");
        path.push_back(cell);
    }
    need(path.size() <= 256, "Module context exceeds 256 levels");
    return path;
}

ContextObligation checkedContext(const std::string& original, const Path& scope, SolverOptions options) {
    const auto cancelled = options.cancelled;
    auto checkpoint = [&] {
        if (cancelled && cancelled()) throw std::runtime_error("Context construction cancelled");
    };
    Model model(original, checkpoint);
    need(model.instances.count(scope), "Module context is absent from the elaborated model: " + pathName(scope));
    const auto active = model.activeFor(scope);
    const std::array<std::string, 4> suffix{"_i", "_u", "_t", "_h"};
    std::set<std::string> aggregates;
    for (const auto& tail : suffix) aggregates.insert(quote(model.top + tail));
    // Yosys top aggregates are terminal wrappers. Retained definitions must
    // not acquire new meanings through calls to the four replaced functions.
    for (const auto& form : model.forms) {
        std::vector<const Expr*> pending;
        for (size_t i = 2; i < form.items.size(); ++i) pending.push_back(&form.items[i]);
        while (!pending.empty()) {
            const auto* expr = pending.back(); pending.pop_back();
            if (!expr->list) need(!aggregates.count(expr->atom), "Top aggregate is referenced by another SMT definition");
            else for (const auto& item : expr->items) pending.push_back(&item);
        }
    }
    std::set<std::string> all;
    for (const auto& [key, group] : model.groups) { (void)group; all.insert(key); }
    ContextObligation result;
    result.property = model.property; result.propertyPath = model.propertyPath;
    result.activeGroups = active.size(); result.totalGroups = all.size();
    SolverSession solver(std::move(options));
    solver.write("(set-logic " + model.logic + ")");
    for (const auto& form : model.forms) solver.write(emit(form));
    for (unsigned frame = 0; frame < 2; ++frame)
        solver.write("(declare-fun fr_s" + std::to_string(frame) + " () " + quote(model.top + "_s") + ")");
    std::map<std::size_t, Expr> replacements;
    for (const auto kind : {initial, assumptions, transition, hierarchy}) {
        checkpoint();
        const auto symbol = quote(model.top + suffix[kind]);
        std::vector<Expr> arguments{model.state({}, 0)};
        if (kind == transition) arguments.push_back(model.state({}, 1));
        const auto source = call(symbol, std::move(arguments));
        const auto abstract = predicate(model, kind, active);
        const auto reconstructed = predicate(model, kind, all);
        // Check both the decomposition and the direction used for proof
        // transfer. UNKNOWN is never treated as evidence of implication.
        for (const auto& bad : {call("not", {call("=", {source, reconstructed})}),
                               conjunction({source, call("not", {abstract})})}) {
            solver.write("(push 1)"); solver.write("(assert " + emit(bad) + ")");
            need(solver.checkSat() == SatResult::unsat, "Context relation could not be proved for " + symbol);
            solver.write("(pop 1)"); ++result.relationChecks;
        }
        const auto index = model.symbols.at(symbol);
        auto form = model.forms[index];
        form.items[4] = substitute(abstract, {{"fr_s0", Expr::symbol("state")}, {"fr_s1", Expr::symbol("next_state")}});
        replacements.emplace(index, std::move(form));
    }
    solver.finish();
    std::size_t copied = 0;
    for (const auto& [index, form] : replacements) {
        const auto [begin, end] = model.formRanges.at(index);
        result.smt.append(original, copied, begin - copied);
        result.smt += emit(form); copied = end;
    }
    result.smt.append(original, copied, original.size() - copied);
    return result;
}

int contextSmtbmcMain(int argc, char** argv) {
    try {
        need(argc >= 7, "Invalid internal SMTBMC context invocation");
        const auto* token = std::getenv("VEVAL_TASK_UNIT");
        need(token && *token && read("/proc/self/cgroup").find(token) != std::string::npos,
             "Context adapter requires the task resource cgroup");
        const auto scope = contextPath(argv[2]);
        bool induction = false;
        for (int i = 5; i < argc - 1; ++i) induction |= std::string(argv[i]) == "-i";
        const fs::path directory = fs::path(argv[3]) / (induction ? "induction" : "basecase");
        fs::create_directories(directory);
        const auto original = fs::absolute(argv[argc - 1]);
        std::ofstream checks(directory / "relation.smt2"); need(bool(checks), "Cannot save context relation checks");
        SolverOptions options; options.command = {"z3", "-smt2", "-in"}; options.dump = &checks;
        const auto obligation = checkedContext(read(original), scope, options);
        const auto model = directory / "model.smt2";
        save(model, obligation.smt);
        save(directory / "relation.json", "{\"checked\":true,\"unsat_checks\":" + std::to_string(obligation.relationChecks) +
            ",\"scope\":" + json(pathName(scope)) + ",\"original_model\":" + json(original.string()) +
            ",\"property\":" + json(obligation.property) + ",\"property_instance\":" + json(pathName(obligation.propertyPath)) +
            ",\"active_groups\":" + std::to_string(obligation.activeGroups) +
            ",\"total_groups\":" + std::to_string(obligation.totalGroups) + "}\n");
        std::cout << "## Context " << pathName(scope) << " groups=" << obligation.activeGroups << '/' << obligation.totalGroups
                  << " relation=checked\n" << std::flush;
        checks.close();
        std::vector<std::string> args{argv[4]};
        for (int i = 5; i < argc - 1; ++i) args.emplace_back(argv[i]);
        args.push_back(model.string());
        std::vector<char*> command;
        for (auto& arg : args) command.push_back(arg.data());
        command.push_back(nullptr);
        ::execvp(command[0], command.data());
        throw std::runtime_error("Cannot launch the original SMTBMC executable");
    } catch (const std::exception& error) {
        std::cerr << "Context adapter error: " << error.what() << '\n'; return 1;
    }
}
} // namespace veval::fast_refute
