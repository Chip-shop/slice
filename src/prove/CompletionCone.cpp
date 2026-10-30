#include "CompletionCone.h"

#include "../frontend/ElaboratedDesign.h"

#include <ebmc/transition_system.h>
#include <util/std_expr.h>

#include <deque>
#include <map>

namespace veval {
namespace prove {

namespace {

// signal -> the signals its defining constraints mention.
//
// Built from init, trans and invar together, because a value can be decided
// in any of them and a cone that ignored one would report clean when it is
// not. `next(q) == e' contributes q <- symbols(e) exactly like a wire
// assignment does: the point of the cone is reachability of influence, and
// influence through a register is still influence.
using Feeds = std::map<irep_idt, std::set<irep_idt>>;

// The identifier of a symbol or a next-state symbol, or empty.
//
// `to_symbol_expr' asserts on a next_symbol -- it is a different class with
// the same field -- so the identifier is read directly. Getting this wrong
// aborts the run rather than misreporting, which is at least loud.
irep_idt named(const exprt& expr) {
    if (expr.id() == ID_symbol || expr.id() == ID_next_symbol)
        return expr.get(ID_identifier);
    return irep_idt{};
}

void collect(const exprt& expr, std::set<irep_idt>& into) {
    auto name = named(expr);
    if (!name.empty()) into.insert(name);
    for (const auto& op : expr.operands()) collect(op, into);
}

// One side names a signal; the other names what decides it.
void record(const exprt& conjunct, Feeds& feeds) {
    if (conjunct.id() != ID_equal) return;
    const auto& equality = to_equal_expr(conjunct);

    auto oneSided = [&](const exprt& lhs, const exprt& rhs) {
        auto target = named(lhs);
        if (target.empty()) return;
        std::set<irep_idt> sources;
        collect(rhs, sources);
        feeds[target].insert(sources.begin(), sources.end());
    };

    // Both directions, always: synthesis writes `port := value' for an input
    // and `value := port' for an output, and either side may be the bare
    // symbol. Recording both is what makes the cone a reachability question
    // rather than a question about which way the equality happens to be
    // written.
    oneSided(equality.lhs(), equality.rhs());
    oneSided(equality.rhs(), equality.lhs());
}

void walk(const exprt& expr, Feeds& feeds) {
    if (expr.id() == ID_and) {
        for (const auto& op : expr.operands()) walk(op, feeds);
        return;
    }
    record(expr, feeds);
}

}  // namespace

ConeResult completionCone(const transition_systemt& system,
                          const automaton::Monitor& monitor,
                          const std::set<std::string>& taintedSignals,
                          const std::vector<automaton::Monitor>& assumptions,
                          const std::vector<exprt>& constraints) {
    ConeResult result;

    Feeds feeds;
    walk(system.trans_expr.invar(), feeds);
    walk(system.trans_expr.trans(), feeds);
    walk(system.trans_expr.init(), feeds);

    std::deque<irep_idt> queue;
    std::set<irep_idt> seen;
    for (const auto& atom : monitor.atomSymbols()) {
        auto name = atom.get_identifier();
        if (seen.insert(name).second) queue.push_back(name);
    }
    for (const auto& assumption : assumptions)
        for (const auto& atom : assumption.atomSymbols()) {
            auto name = atom.get_identifier();
            if (seen.insert(name).second) queue.push_back(name);
        }
    for (const auto& constraint : constraints) {
        std::set<irep_idt> names;
        collect(constraint, names);
        for (const auto& name : names)
            if (seen.insert(name).second) queue.push_back(name);
    }

    while (!queue.empty()) {
        auto name = queue.front();
        queue.pop_front();
        result.coneSize++;

        // Matched on the trailing component as well as the whole name.
        // The tainted list holds bare wire names as `freex --list' wrote
        // them, while a signal in an elaborated child carries its whole
        // scope -- `veval_dut.u_dut.veval_dc_17'. Comparing only whole names
        // would silently match nothing, which is the failure mode that looks
        // exactly like a clean cone.
        auto shown = frontend::displayName(id2string(name));
        auto lastDot = shown.rfind('.');
        auto base = lastDot == std::string::npos ? shown
                                                 : shown.substr(lastDot + 1);
        if (taintedSignals.count(shown) || taintedSignals.count(base) ||
            taintedSignals.count(id2string(name))) {
            result.completionIndependent = false;
            result.tainted.insert(shown);
        }

        auto sources = feeds.find(name);
        if (sources == feeds.end()) continue;
        for (const auto& source : sources->second)
            if (seen.insert(source).second) queue.push_back(source);
    }

    return result;
}

}  // namespace prove
}  // namespace veval
