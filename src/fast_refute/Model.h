#pragma once

#include "SExpr.h"

#include <array>
#include <map>
#include <set>
#include <string>
#include <unordered_map>
#include <vector>

namespace veval::fast_refute {

using Path = std::vector<std::string>;
enum Predicate { initial = 0, assumptions = 1, transition = 2, hierarchy = 3 };
struct Module {
    std::map<std::string, std::string> cells;
    std::map<std::string, unsigned> widths;
    std::set<std::string> inputs, outputs, registers;
    std::set<std::string> clocks;
    std::vector<std::string> assertions;
};
struct Fragment { Path path; Expr expression; };
using Fragments = std::array<std::vector<Fragment>, 4>;
struct Group { Path owner; Fragments fragments; std::string guard; };
struct Net { Path path; std::string name; unsigned width; };

std::string quote(const std::string& name);
std::string pathName(const Path& path);
bool below(const Path& path, const Path& scope);
Expr call(const std::string& symbol, std::vector<Expr> arguments);
Expr conjunction(std::vector<Expr> parts);
Expr substitute(const Expr& expr, const std::map<std::string, Expr>& bindings);

// Checked adapter for default Yosys write_smt2 state sorts and one assertion.
// M1's initial scope is Boolean/bit-vector single-clock safety models. Arrays,
// quantified state and alternative state encodings are rejected explicitly.
class Model {
public:
    explicit Model(const std::string& text, std::function<void()> checkpoint = {});
    std::vector<SourceRange> formRanges;
    std::vector<Expr> forms;
    std::unordered_map<std::string, std::size_t> symbols;
    std::map<std::string, Module> modules;
    std::map<Path, std::string> instances;
    std::map<std::string, Group> groups;
    std::map<std::string, Path> outputBindings;
    Fragments mandatory;
    std::string top, property;
    Path propertyPath;
    std::string logic = "QF_UFBV";

    Expr state(const Path& path, unsigned frame) const;
    Expr at(const Fragments& fragments, unsigned frame) const;
    Expr original(unsigned frame) const;
    Expr bad(unsigned frame) const;
    Expr net(const Net& net, unsigned frame) const;
    std::vector<Net> nets(const std::set<Path>& paths) const;
    std::set<std::string> activeFor(const Path& scope) const;

private:
    std::function<void()> checkpoint_;
    struct Binding { std::string role, cell, port; };
    std::map<std::pair<std::string, Predicate>, std::vector<Expr>> locals_;
    std::map<std::string, std::map<std::string, Binding>> bindings_;
    const Expr& definition(const std::string& name) const;
    void visit(const Path& path, const std::string& module, std::set<std::string> ancestors);
    const std::vector<Expr>& local(const std::string& module, Predicate kind);
    void partition();
    void add(const std::string& key, const Path& owner, Predicate kind,
             const Path& path, std::vector<Expr> expressions);
};

} // namespace veval::fast_refute
