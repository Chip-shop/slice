#include "BuechiMonitor.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/arith_tools.h>
#include <util/bitvector_types.h>
#include <util/format_expr.h>
#include <util/replace_expr.h>
#include <util/std_expr.h>

#include <ebmc/ebmc_error.h>
#include <ebmc/ebmc_properties.h>
#include <ebmc/transition_system.h>
#include <temporal-logic/ltl_to_buechi.h>
#include <trans-word-level/next_symbol.h>
#include <temporal-logic/temporal_logic.h>

#include <algorithm>
#include <ostream>
#include <set>
#include <sstream>

namespace veval {
namespace automaton {

namespace {

std::string asString(const exprt& expr) {
    std::ostringstream out;
    out << format(expr);
    return frontend::displayName(out.str());
}

std::string escape(const std::string& s) {
    std::string result;
    result.reserve(s.size() + 8);
    for (char ch : s) {
        if (ch == '"' || ch == '\\')
            result += '\\', result += ch;
        else if (ch == '\n')
            result += "\\n";
        else if (static_cast<unsigned char>(ch) >= 0x20)
            result += ch;
    }
    return result;
}

// Collects design symbols, skipping the automaton's own state variable and
// the `next` form of it.
void collectAtomSymbols(const exprt& expr, const irep_idt& stateSymbol,
                        std::vector<symbol_exprt>& dest,
                        std::set<irep_idt>& seen) {
    if (expr.id() == ID_symbol) {
        const auto& symbol = to_symbol_expr(expr);
        if (symbol.get_identifier() != stateSymbol &&
            seen.insert(symbol.get_identifier()).second)
            dest.push_back(symbol);
        return;
    }
    // A next-state reference carries the same identifier as the symbol it
    // refers to; the state variable must not leak in through it.
    if (expr.id() == ID_next_symbol) {
        if (expr.get(ID_identifier) != stateSymbol) {
            symbol_exprt as_symbol{expr.get(ID_identifier), expr.type()};
            if (seen.insert(as_symbol.get_identifier()).second)
                dest.push_back(as_symbol);
        }
        return;
    }
    for (const auto& op : expr.operands())
        collectAtomSymbols(op, stateSymbol, dest, seen);
}

}  // namespace

std::size_t Monitor::stateCount() const {
    // ltl_to_buechi types the state as an unsigned bitvector wide enough for
    // the highest state number, so this is an upper bound rather than the
    // exact count. Good enough to report the automaton's size.
    if (stateSymbol.type().id() == ID_unsignedbv)
        return std::size_t{1} << to_unsignedbv_type(stateSymbol.type())
                                     .get_width();
    return 0;
}

std::vector<symbol_exprt> Monitor::atomSymbols() const {
    std::vector<symbol_exprt> result;
    std::set<irep_idt> seen;
    const auto& state = stateSymbol.get_identifier();
    collectAtomSymbols(trans, state, result, seen);
    collectAtomSymbols(init, state, result, seen);
    collectAtomSymbols(errorSignal, state, result, seen);
    collectAtomSymbols(livenessSignal, state, result, seen);
    std::sort(result.begin(), result.end(),
              [](const symbol_exprt& a, const symbol_exprt& b) {
                  return id2string(a.get_identifier()) <
                         id2string(b.get_identifier());
              });
    return result;
}

MonitorSet monitors(const transition_systemt& transitionSystem,
                    message_handlert& messageHandler) {
    MonitorSet result;

    auto properties = ebmc_propertiest::from_transition_system(
        transitionSystem, messageHandler);

    for (const auto& property : properties.properties) {
        const auto name =
            frontend::displayName(id2string(property.identifier));

        if (!is_LTL(property.normalized_expr) &&
            !is_SVA(property.normalized_expr)) {
            result.unsupported.push_back({name, "not LTL or SVA"});
            continue;
        }

        try {
            // The automaton is built for the negation, so it accepts exactly
            // the violating traces.
            auto buechi = ltl_to_buechi(not_exprt{property.normalized_expr},
                                        messageHandler);

            Monitor monitor;
            monitor.property = name;
            monitor.isAssumption = property.is_assumption();
            monitor.sourceExpr = asString(property.normalized_expr);
            monitor.stateSymbol = buechi.state_symbol;
            monitor.init = buechi.init;
            monitor.trans = buechi.trans;
            monitor.errorSignal = buechi.error_signal;
            monitor.livenessSignal = buechi.liveness_signal;
            result.monitors.push_back(std::move(monitor));
        } catch (const ltl_to_buechi_unsupportedt& error) {
            result.unsupported.push_back(
                {name, error.expr.id_string() + " does not convert"});
        } catch (const ebmc_errort& error) {
            // Most often a missing ltl2tgba. Report it against the property
            // rather than aborting the run: a design will usually have some
            // properties that convert and some that do not, and the caller
            // wants both lists.
            result.unsupported.push_back({name, error.what()});
        } catch (const std::exception& error) {
            result.unsupported.push_back({name, error.what()});
        } catch (const std::string& error) {
            result.unsupported.push_back({name, error});
        } catch (const char* error) {
            result.unsupported.push_back({name, error});
        }
    }

    return result;
}

Monitor substituteAtoms(const Monitor& monitor,
                        const std::map<irep_idt, exprt>& substitution) {
    replace_mapt replaceMap;
    for (const auto& entry : substitution) {
        // Both the current-state and next-state forms of a signal have to be
        // substituted, or a renamed atom would still refer to the parent one
        // timeframe out.
        const auto& replacement = entry.second;
        symbol_exprt current{entry.first, replacement.type()};
        replaceMap.insert({current, replacement});

        next_symbol_exprt next{entry.first, replacement.type()};
        exprt nextReplacement = replacement;
        if (replacement.id() == ID_symbol)
            nextReplacement = next_symbol_exprt{
                to_symbol_expr(replacement).get_identifier(),
                replacement.type()};
        replaceMap.insert({next, nextReplacement});
    }

    Monitor result = monitor;
    replace_expr(replaceMap, result.init);
    replace_expr(replaceMap, result.trans);
    replace_expr(replaceMap, result.errorSignal);
    replace_expr(replaceMap, result.livenessSignal);
    return result;
}

MonitorSet filter(MonitorSet set, const std::vector<std::string>& patterns) {
    if (patterns.empty()) return set;

    auto matches = [&](const std::string& name) {
        for (const auto& pattern : patterns)
            if (name.find(pattern) != std::string::npos) return true;
        return false;
    };

    MonitorSet kept;
    for (auto& monitor : set.monitors)
        if (matches(monitor.property)) kept.monitors.push_back(std::move(monitor));
    for (auto& unsupported : set.unsupported)
        if (matches(unsupported.property))
            kept.unsupported.push_back(std::move(unsupported));
    return kept;
}

void writeText(const MonitorSet& set, std::ostream& out) {
    for (const auto& monitor : set.monitors) {
        out << monitor.property << ": " << monitor.sourceExpr << '\n';
        out << "  kind        "
            << (monitor.isSafetyOnly() ? "safety" : "safety + liveness")
            << '\n';
        out << "  state       "
            << frontend::displayName(
                   id2string(monitor.stateSymbol.get_identifier()))
            << '\n';
        out << "  init        " << asString(monitor.init) << '\n';
        out << "  error       " << asString(monitor.errorSignal) << '\n';
        if (!monitor.isSafetyOnly())
            out << "  liveness    " << asString(monitor.livenessSignal)
                << '\n';
        out << "  atoms over  ";
        auto symbols = monitor.atomSymbols();
        for (std::size_t i = 0; i < symbols.size(); i++) {
            if (i != 0) out << ", ";
            out << frontend::displayName(
                id2string(symbols[i].get_identifier()));
        }
        out << '\n';
        out << "  trans       " << asString(monitor.trans) << '\n';
        out << '\n';
    }

    for (const auto& entry : set.unsupported)
        out << entry.property << ": not converted -- " << entry.reason << '\n';

    out << set.monitors.size() << " converted, " << set.unsupported.size()
        << " not converted\n";
}

void writeJson(const MonitorSet& set, std::ostream& out) {
    out << "{\n \"monitors\": [\n";
    for (std::size_t i = 0; i < set.monitors.size(); i++) {
        const auto& monitor = set.monitors[i];
        out << "  {\"property\": \"" << escape(monitor.property)
            << "\", \"source\": \"" << escape(monitor.sourceExpr)
            << "\", \"safety_only\": "
            << (monitor.isSafetyOnly() ? "true" : "false")
            << ", \"state\": \""
            << escape(frontend::displayName(
                   id2string(monitor.stateSymbol.get_identifier())))
            << "\", \"init\": \"" << escape(asString(monitor.init))
            << "\", \"trans\": \"" << escape(asString(monitor.trans))
            << "\", \"error\": \"" << escape(asString(monitor.errorSignal))
            << "\", \"atoms_over\": [";
        auto symbols = monitor.atomSymbols();
        for (std::size_t s = 0; s < symbols.size(); s++) {
            if (s != 0) out << ", ";
            out << "\""
                << escape(frontend::displayName(
                       id2string(symbols[s].get_identifier())))
                << "\"";
        }
        out << "]}" << (i + 1 == set.monitors.size() ? "\n" : ",\n");
    }
    out << " ],\n \"unsupported\": [\n";
    for (std::size_t i = 0; i < set.unsupported.size(); i++) {
        out << "  {\"property\": \"" << escape(set.unsupported[i].property)
            << "\", \"reason\": \"" << escape(set.unsupported[i].reason)
            << "\"}" << (i + 1 == set.unsupported.size() ? "\n" : ",\n");
    }
    out << " ]\n}\n";
}

}  // namespace automaton
}  // namespace veval
