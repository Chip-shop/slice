#include "Model.h"

#include <algorithm>
#include <charconv>
#include <sstream>
#include <stdexcept>
#include <utility>

namespace veval::fast_refute {
namespace {
constexpr char kinds[] = {'i', 'u', 't', 'h'};
const std::string& atom(const Expr& expr) {
    if (expr.list) throw std::runtime_error("Expected an SMT symbol");
    return expr.atom;
}
std::vector<Expr> conjuncts(const Expr& expr) {
    std::vector<Expr> result;
    std::vector<const Expr*> pending{&expr};
    while (!pending.empty()) {
        const auto* part = pending.back(); pending.pop_back();
        if (part->list && !part->items.empty() && part->items[0].atom == "and") {
            for (std::size_t i = part->items.size(); i > 1; --i) pending.push_back(&part->items[i - 1]);
        } else if (part->list || part->atom != "true") result.push_back(*part);
    }
    return result;
}
std::string unquote(const std::string& name) {
    return name.size() >= 2 && name.front() == '|' && name.back() == '|' ? name.substr(1, name.size() - 2) : name;
}
unsigned width(const std::string& text) {
    unsigned value = 0;
    const auto parsed = std::from_chars(text.data(), text.data() + text.size(), value);
    if (parsed.ec != std::errc() || parsed.ptr != text.data() + text.size() || !value)
        throw std::runtime_error("Invalid Yosys signal width");
    return value;
}
}

std::string quote(const std::string& name) {
    if (name.find('|') != name.npos) throw std::runtime_error("Unsupported '|' in SMT symbol");
    return "|" + name + "|";
}
std::string pathName(const Path& path) {
    if (path.empty()) return ".";
    std::string result;
    for (const auto& cell : path) { if (!result.empty()) result += '/'; result += cell; }
    return result;
}
bool below(const Path& path, const Path& scope) {
    return path.size() >= scope.size() && std::equal(scope.begin(), scope.end(), path.begin());
}
Expr call(const std::string& symbol, std::vector<Expr> arguments) {
    arguments.insert(arguments.begin(), Expr::symbol(symbol));
    return Expr::sequence(std::move(arguments));
}
Expr conjunction(std::vector<Expr> parts) {
    if (parts.empty()) return Expr::symbol("true");
    if (parts.size() == 1) return std::move(parts.front());
    return call("and", std::move(parts));
}
Expr substitute(const Expr& expr, const std::map<std::string, Expr>& bindings) {
    if (!expr.list) {
        const auto found = bindings.find(expr.atom);
        return found == bindings.end() ? expr : found->second;
    }
    std::vector<Expr> items;
    for (const auto& item : expr.items) items.push_back(substitute(item, bindings));
    return Expr::sequence(std::move(items));
}

Model::Model(const std::string& text, std::function<void()> checkpoint)
    : forms(parseSmt(text, checkpoint, &formRanges)), checkpoint_(std::move(checkpoint)) {
    std::set<std::string> identities;
    for (std::size_t index = 0; index < forms.size(); ++index) {
        if (checkpoint_) checkpoint_();
        const auto& form = forms[index];
        if (!form.list || form.items.size() < 3) throw std::runtime_error("Expected a Yosys SMT declaration");
        const auto& kind = atom(form.items[0]);
        if ((kind != "define-fun" || form.items.size() != 5) &&
            (kind != "declare-fun" || form.items.size() != 4) &&
            (kind != "declare-sort" || form.items.size() != 3))
            throw std::runtime_error("Only unmodified Yosys write_smt2 declarations are supported");
        const auto& name = atom(form.items[1]);
        const auto identity = unquote(name);
        if (!identities.insert(identity).second) throw std::runtime_error("Duplicate SMT symbol: " + name);
        if (identity.rfind("veval$fr$", 0) == 0 || identity.rfind("fr_context_", 0) == 0 ||
            (identity.rfind("fr_s", 0) == 0 && identity.size() > 4 &&
             identity.find_first_not_of("0123456789", 4) == identity.npos))
            throw std::runtime_error("SMT symbol collides with internal namespace: " + name);
        symbols.emplace(name, index);
        std::vector<const Expr*> pending{&form};
        while (!pending.empty()) {
            const auto* expr = pending.back(); pending.pop_back();
            if (!expr->list) {
                if (expr->atom == "forall" || expr->atom == "exists" || expr->atom == "Array")
                    throw std::runtime_error("Quantifiers and arrays are outside the native M1 scope");
            } else for (const auto& item : expr->items) pending.push_back(&item);
        }
    }
    std::istringstream input(text);
    std::string line, current;
    bool seenTop = false;
    while (std::getline(input, line)) {
        if (checkpoint_) checkpoint_();
        std::istringstream fields(line);
        std::string comment, tag;
        if (!(fields >> comment >> tag) || comment != ";" || tag.rfind("yosys-smt2-", 0) != 0) continue;
        std::vector<std::string> args;
        std::string arg;
        while (fields >> arg) args.push_back(arg);
        const auto require = [&](std::size_t count) {
            if (args.size() < count) throw std::runtime_error("Truncated " + tag + " metadata");
        };
        if (tag == "yosys-smt2-forall" || tag == "yosys-smt2-stdt" || tag == "yosys-smt2-stbv" ||
            tag == "yosys-smt2-memory" || tag == "yosys-smt2-solver-option")
            throw std::runtime_error("Unsupported native model metadata: " + tag);
        if (tag == "yosys-smt2-nobv") logic = "QF_UF";
        if (tag == "yosys-smt2-module") {
            require(1); current = args[0];
            if (!modules.emplace(current, Module{}).second) throw std::runtime_error("Duplicate module metadata");
        } else if (tag == "yosys-smt2-topmod") {
            require(1);
            if (seenTop) throw std::runtime_error("Duplicate top-module metadata");
            top = args[0]; seenTop = true;
        } else if (tag == "yosys-smt2-cell") {
            require(2);
            if (args[1] == "." || args[1].find_first_of("/:") != args[1].npos)
                throw std::runtime_error("Unsupported ambiguous instance path component: " + args[1]);
            if (!modules.at(current).cells.emplace(args[1], args[0]).second)
                throw std::runtime_error("Duplicate cell metadata");
        } else if (tag == "yosys-smt2-assert") {
            require(1); modules.at(current).assertions.push_back(current + "_a " + args[0]);
        } else if (tag == "yosys-smt2-clock") {
            require(2); modules.at(current).clocks.insert(args[0]);
        } else if (tag == "yosys-smt2-input" || tag == "yosys-smt2-output" || tag == "yosys-smt2-register") {
            require(2);
            auto& module = modules.at(current);
            auto& names = tag == "yosys-smt2-input" ? module.inputs :
                          tag == "yosys-smt2-output" ? module.outputs : module.registers;
            if (!names.insert(args[0]).second) throw std::runtime_error("Duplicate signal metadata");
            const auto size = width(args[1]);
            const auto old = module.widths.emplace(args[0], size);
            if (!old.second && old.first->second != size) throw std::runtime_error("Inconsistent signal width metadata");
        }
    }
    if (!seenTop || !modules.count(top)) throw std::runtime_error("Missing top-module metadata");
    if (modules.at(top).clocks.size() > 1)
        throw std::runtime_error("Multiple declared top-level clocks are outside the native M1 scope");
    visit({}, top, {});
    unsigned assertions = 0;
    for (const auto& [path, module] : instances) {
        for (const auto& name : modules.at(module).assertions) {
            ++assertions; propertyPath = path; property = name;
            (void)definition(quote(name));
        }
        for (const auto& [name, size] : modules.at(module).widths) {
            const auto& accessor = definition(quote(module + "_n " + name));
            const auto& sort = accessor.items[3];
            if (!(size == 1 && !sort.list && sort.atom == "Bool") &&
                sort != parseOne("(_ BitVec " + std::to_string(size) + ")"))
                throw std::runtime_error("Signal accessor width differs from metadata: " + name);
        }
    }
    if (assertions != 1) throw std::runtime_error("Expected exactly one elaborated assertion, found " + std::to_string(assertions));
    partition();
    unsigned index = 0;
    for (auto& [key, group] : groups) group.guard = quote("veval$fr$g" + std::to_string(index++));
}

const Expr& Model::definition(const std::string& name) const {
    const auto found = symbols.find(name);
    if (found == symbols.end()) throw std::runtime_error("Missing model definition: " + name);
    const auto& form = forms[found->second];
    if (form.items[0].atom != "define-fun") throw std::runtime_error("Expected a function definition: " + name);
    return form;
}
void Model::visit(const Path& path, const std::string& module, std::set<std::string> ancestors) {
    if (checkpoint_) checkpoint_();
    if (path.size() >= 256 || !ancestors.insert(module).second) throw std::runtime_error("Recursive or excessive module hierarchy");
    if (!modules.count(module)) throw std::runtime_error("Missing child-module metadata: " + module);
    const auto found = symbols.find(quote(module + "_s"));
    if (found == symbols.end() || emit(forms[found->second]) != "(declare-sort " + quote(module + "_s") + " 0)")
        throw std::runtime_error("Use Yosys default uninterpreted state sorts");
    instances.emplace(path, module);
    for (const auto& [cell, child] : modules.at(module).cells) {
        auto next = path; next.push_back(cell); visit(next, child, ancestors);
    }
}
Expr Model::state(const Path& path, unsigned frame) const {
    auto result = Expr::symbol("fr_s" + std::to_string(frame));
    Path current;
    for (const auto& cell : path) {
        result = call(quote(instances.at(current) + "_h " + cell), {std::move(result)});
        current.push_back(cell);
    }
    return result;
}
const std::vector<Expr>& Model::local(const std::string& module, Predicate kind) {
    const auto key = std::make_pair(module, kind);
    const auto cached = locals_.find(key);
    if (cached != locals_.end()) return cached->second;
    const auto& form = definition(quote(module + "_" + kinds[kind]));
    const std::vector<std::string> arguments = kind == transition ?
        std::vector<std::string>{"state", "next_state"} : std::vector<std::string>{"state"};
    std::vector<Expr> expected;
    for (const auto& arg : arguments) expected.push_back(Expr::sequence({Expr::symbol(arg), Expr::symbol(quote(module + "_s"))}));
    if (form.items[2] != Expr::sequence(expected) || form.items[3] != Expr::symbol("Bool"))
        throw std::runtime_error("Unsupported aggregate predicate signature");
    auto terms = conjuncts(form.items[4]);
    std::set<std::string> childCalls, present;
    for (const auto& [cell, child] : modules.at(module).cells) {
        std::vector<Expr> args;
        for (const auto& arg : arguments) args.push_back(call(quote(module + "_h " + cell), {Expr::symbol(arg)}));
        childCalls.insert(emit(call(quote(child + "_" + kinds[kind]), std::move(args))));
    }
    for (const auto& term : terms) present.insert(emit(term));
    for (const auto& child : childCalls) if (!present.count(child))
        throw std::runtime_error("Child predicates must be positive conjuncts in " + module + "_" + kinds[kind]);
    std::vector<Expr> result;
    for (auto& term : terms) if (!childCalls.count(emit(term))) result.push_back(std::move(term));
    return locals_.emplace(key, std::move(result)).first->second;
}
void Model::add(const std::string& key, const Path& owner, Predicate kind, const Path& path, std::vector<Expr> expressions) {
    if (expressions.empty()) return;
    auto& group = groups[key]; group.owner = owner;
    group.fragments[kind].push_back({path, conjunction(std::move(expressions))});
}
void Model::partition() {
    for (const auto& [path, module] : instances) {
        if (checkpoint_) checkpoint_();
        for (const auto kind : {initial, assumptions, transition})
            add("body:" + pathName(path), path, kind, path, local(module, kind));
        if (!bindings_.count(module)) {
            auto& bindings = bindings_[module];
            for (const auto& [cell, child] : modules.at(module).cells) {
                const auto& info = modules.at(child);
                for (const auto& role : {std::string("in"), std::string("out")}) {
                    const auto& ports = role == "in" ? info.inputs : info.outputs;
                    const auto& opposite = role == "in" ? info.outputs : info.inputs;
                    for (const auto& port : ports) if (!opposite.count(port)) {
                        const auto endpoint = call(quote(child + "_n " + port),
                            {call(quote(module + "_h " + cell), {Expr::symbol("state")})});
                        bindings.emplace(emit(endpoint), Binding{role, cell, port});
                    }
                }
            }
        }
        for (const auto& term : local(module, hierarchy)) {
            const Binding* binding = nullptr;
            if (term.list && term.items.size() == 3 && term.items[0].atom == "=") {
                for (std::size_t side = 1; side <= 2; ++side) {
                    const auto found = bindings_.at(module).find(emit(term.items[side]));
                    if (found != bindings_.at(module).end()) { binding = &found->second; break; }
                }
            }
            if (!binding) mandatory[hierarchy].push_back({path, term});
            else {
                auto child = path; child.push_back(binding->cell);
                const auto key = "bind" + binding->role + ":" + pathName(child) + ":" + binding->port;
                add(key, path, hierarchy, path, {term});
                if (binding->role == "out") outputBindings.emplace(key, child);
            }
        }
    }
}
Expr Model::at(const Fragments& fragments, unsigned frame) const {
    std::vector<Expr> parts;
    for (const auto kind : {hierarchy, assumptions, frame == 0 ? initial : transition}) {
        for (const auto& fragment : fragments[kind]) {
            const auto current = kind == transition ? frame - 1 : frame;
            parts.push_back(substitute(fragment.expression, {{"state", state(fragment.path, current)},
                                                             {"next_state", state(fragment.path, frame)}}));
        }
    }
    return conjunction(std::move(parts));
}
Expr Model::original(unsigned frame) const {
    std::vector<Expr> parts{call(quote(top + "_h"), {state({}, frame)}),
                            call(quote(top + "_u"), {state({}, frame)})};
    parts.push_back(frame == 0 ? call(quote(top + "_i"), {state({}, 0)}) :
                    call(quote(top + "_t"), {state({}, frame - 1), state({}, frame)}));
    return conjunction(std::move(parts));
}
Expr Model::bad(unsigned frame) const { return call("not", {call(quote(property), {state(propertyPath, frame)})}); }
Expr Model::net(const Net& value, unsigned frame) const {
    return call(quote(instances.at(value.path) + "_n " + value.name), {state(value.path, frame)});
}
std::vector<Net> Model::nets(const std::set<Path>& paths) const {
    std::vector<Net> result;
    for (const auto& path : paths) for (const auto& [name, width] : modules.at(instances.at(path)).widths)
        result.push_back({path, name, width});
    return result;
}
std::set<std::string> Model::activeFor(const Path& scope) const {
    std::set<std::string> result;
    for (const auto& [key, group] : groups) if (below(group.owner, scope)) result.insert(key);
    for (const auto& [key, child] : outputBindings) if (below(scope, child)) result.insert(key);
    for (const auto& path : {Path{}, propertyPath}) {
        const auto key = "body:" + pathName(path);
        if (groups.count(key)) result.insert(key);
    }
    return result;
}

} // namespace veval::fast_refute
