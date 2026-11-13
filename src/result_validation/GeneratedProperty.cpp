#include "GeneratedProperty.h"
#include "util/GeneratedSva.h"
#include <algorithm>
#include <regex>
#include <set>
#include <sstream>
#include <util/mp_arith.h>

namespace veval::result_validation {
using cpp_int = mp_integer;
static cpp_int operator&(const cpp_int &a, const cpp_int &b) {
    return bitwise_and(a, b);
}
static cpp_int operator|(const cpp_int &a, const cpp_int &b) {
    return bitwise_or(a, b);
}
static size_t bitLength(cpp_int n) {
    size_t w = 0;
    while (n != 0) {
        n /= 2;
        ++w;
    }
    return w;
}
static J field(const std::vector<std::string> &comments, const std::string &name) {
    const std::string prefix = "  // " + name + ":";
    for (auto &s : comments)
        if (s.rfind(prefix, 0) == 0)
            return str(trim(s.substr(prefix.size())));
    return {};
}
Product::Product(const fs::path &p, Files &files) : path(p) {
    std::string content = files.read(p);
    const auto definitions = util::generatedProperties(content);
    std::istringstream in(content);
    std::vector<std::string> lines;
    std::vector<size_t> offsets;
    size_t offset = 0;
    for (std::string line; std::getline(in, line);) {
        offsets.push_back(offset);
        offset += line.size() + 1;
        lines.push_back(line);
    }
    std::regex entry(
        R"(^  (\w+):\s+(assert|assume)\s+property\s+\(@\((posedge|negedge)\s+(\w+)\)\s*$)");
    std::regex header(R"(^// (module|instance|boundary|depth):\s+(.*)$)");
    std::regex wrapper(R"(^module\s+(\w+)\s*\()");
    std::smatch match;
    std::vector<std::string> comments;
    reset = object({{"kind", str("not-provided")},
                    {"source_entry", J()},
                    {"initial_state", str("unconstrained")},
                    {"text", J()}});
    for (size_t i = 0; i < lines.size(); ++i) {
        if (files.budget)
            files.budget->check();
        auto &line = lines[i];
        if (std::regex_match(line, match, header)) {
            auto name = match[1].str(), value = trim(match[2]);
            if (name == "boundary") {
                auto at = value.find(" (");
                put(head, name, str(at == value.npos ? value : value.substr(0, at)));
                put(head, "boundary_spec",
                    at == value.npos ? J() : str(relocatedPath(value.substr(at + 2, value.size() - at - 3))));
            } else
                put(head, name, str(value));
        }
        if (std::regex_search(line, match, wrapper))
            put(head, "wrapper", str(match[1]));
        if (line.rfind("  // premise:", 0) == 0) {
            auto value = trim(line.substr(13));
            append(derived, str(value));
            std::regex re(R"(reset asserted at the initial instant, from `(\S+)')");
            if (text(reset["kind"]) == "not-provided" && std::regex_search(value, match, re))
                reset = object({{"kind", str("reset-contract")},
                                {"source_entry", str(match[1])},
                                {"initial_state", str("reset-asserted-at-0")},
                                {"text", str(value)}});
        }
        if (trim(line).rfind("//", 0) == 0) {
            comments.push_back(line);
            continue;
        }
        if (!std::regex_match(line, match, entry)) {
            if (!trim(line).empty())
                comments.clear();
            continue;
        }
        std::string label = match[1], kind = match[2], edge = match[3], clock = match[4], body;
        const auto begin = offsets[i];
        bool ended = false;
        while (++i < lines.size()) {
            if (files.budget)
                files.budget->check();
            body += ' ' + lines[i];
            auto t = trim(lines[i]);
            if (t.size() >= 2 && t.substr(t.size() - 2) == ");") {
                ended = true;
                break;
            }
        }
        if (!ended)
            throw std::runtime_error("unterminated product property: " + label);
        propertyRanges.push_back({begin, std::min(content.size(), offsets[i] + lines[i].size() + 1),
                                  label, kind == "assert"});
        body = spaces(body);
        body = trim(body.substr(0, body.size() - 2));
        if (auto definition = definitions.find(body); definition != definitions.end()) {
            if (kind != "assert") throw std::runtime_error("local variables in assumption: " + label);
            body = util::svaSentence(definition->second.declarations,definition->second.body);
        }
        J row = object({{"label", str(label)},
                        {"source_entry", field(comments, "from")},
                        {"clock", str(clock)},
                        {"clock_edge", str(edge)}});
        if (kind == "assert") {
            if (!targets[label].is_null())
                throw std::runtime_error("duplicate product assertion: " + label);
            put(row, "sentence", str(body));
            J ps = list();
            for (auto &v : words(text(field(comments, "premises"))))
                append(ps, str(v));
            put(row, "premises", ps);
            put(targets, label, row);
        } else {
            if (!assumes[label].is_null())
                throw std::runtime_error("duplicate product assumption: " + label);
            put(row, "text", str(body));
            for (auto &name : {"route", "arrival", "guarantee"})
                put(row, name, field(comments, name));
            put(row, "discharge_status", field(comments, "proof"));
            put(row, "environment_relation", field(comments, "environment-relation"));
            auto binding = field(comments, "design-binding");
            put(row, "design_binding", binding.is_null() ? J() : parse(text(binding)));
            put(assumes, label, row);
            append(order, str(label));
        }
        comments.clear();
    }
    for (auto &v : members(targets)) {
        std::set<std::string> clocks{text(v.second["clock"])};
        for (auto &name : items(v.second["premises"]))
            if (!assumes[text(name)].is_null())
                clocks.insert(text(assumes[text(name)]["clock"]));
        put(targets.make_object()[v.first], "clock_model",
            str(clocks.size() == 1 ? "single-declared-clock" : "multiple-declared-clocks"));
    }
    if (!truth(head["instance"]) || !truth(head["module"]) || !truth(head["wrapper"]))
        throw std::runtime_error("incomplete product header: " + p.string());
}
J Product::premises(const std::string &label) const {
    J out = list();
    std::set<std::string> named;
    for (auto &v : items(targets[label]["premises"]))
        named.insert(text(v));
    for (auto &v : items(derived))
        append(out, object({{"kind", str("derived")},
                            {"label", J()},
                            {"text", v},
                            {"scope", str("derived-from-design")}}));
    for (auto &name : items(order)) {
        J row = assumes[text(name)];
        put(row, "kind", str("transported-assume"));
        put(row, "scope",
            str(named.count(text(name)) ? "named-by-target" : "compiled-with-product"));
        if (truth(row["design_binding"])) {
            put(row, "kind", str("design-binding"));
            put(row, "scope", str("derived-from-design"));
        } else if (truth(row["guarantee"])) {
            put(row, "kind", str("lifted-guarantee"));
            put(row, "scope", str("compiled-with-product"));
            put(row, "evidence_ref", row["guarantee"]);
        } else if (truth(row["environment_relation"])) {
            put(row, "kind", str("environment-relation"));
            put(row, "scope", str("compiled-with-product"));
            put(row, "evidence_ref", row["environment_relation"]);
        }
        append(out, row);
    }
    return out;
}
std::string named(const J &tree, const std::string &name) {
    return text(tree["namedSub"][name]["id"]);
}
static size_t width(const J &tree) {
    auto &t = tree["namedSub"]["type"];
    auto id = text(t["id"]);
    if (id == "bool")
        return 1;
    if (id != "unsignedbv" && id != "signedbv")
        throw std::runtime_error("not a bit type");
    auto n = std::stoul(named(t, "width"));
    if (!n || n > 1000000)
        throw std::runtime_error("invalid bit width");
    return n;
}
static cpp_int integer(std::string value, unsigned base) {
    value.erase(std::remove(value.begin(), value.end(), '_'), value.end());
    cpp_int n = 0;
    bool minus = !value.empty() && value[0] == '-';
    size_t i = minus ? 1 : 0;
    if (i == value.size())
        throw std::runtime_error("empty constant");
    for (; i < value.size(); ++i) {
        char c = char(std::tolower(value[i]));
        unsigned d = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'f' ? c - 'a' + 10 : 99;
        if (d >= base)
            throw std::runtime_error("invalid constant digit");
        n = n * base + d;
    }
    return minus ? -n : n;
}
static cpp_int mask(size_t w) {
    return (cpp_int(1) << w) - 1;
}
static cpp_int bits(const J &tree) {
    auto id = text(tree["id"]);
    auto &sub = items(tree["sub"]);
    auto w = width(tree);
    if (id == "constant") {
        auto v = named(tree, "value");
        if (v == "true")
            return 1;
        if (v == "false")
            return 0;
        return integer(v, 16) & mask(w);
    }
    if (id == "concatenation") {
        cpp_int n = 0;
        for (auto &x : sub)
            n = (n << width(x)) | bits(x);
        return n & mask(w);
    }
    if (id == "typecast" && sub.size() == 1 && w == width(*sub.begin()))
        return bits(*sub.begin());
    // A narrowing cast keeps the low bits; a widening one extends by the
    // operand's signedness (a constant tied to a narrower or wider port).
    if (id == "typecast" && sub.size() == 1) {
        const auto &op = *sub.begin();
        const auto from = width(op);
        cpp_int v = bits(op);
        if (w > from && text(op["namedSub"]["type"]["id"]) == "signedbv" && from > 0 &&
            ((v >> (from - 1)) & 1) != 0)
            v = v + (mask(w) - mask(from));
        return v & mask(w);
    }
    if ((id == "extractbit" || id == "extractbits") && sub.size() >= 2) {
        auto x = sub.begin(), at = std::next(x);
        auto low = integer(named(*at, "value"),
                           text((*at)["namedSub"]["type"]["id"]) == "integer" ? 10 : 16);
        if (low < 0 || low + w > width(*x))
            throw std::runtime_error("invalid constant select");
        return (bits(*x) >> low) & mask(w);
    }
    throw std::runtime_error("constant binding expression unsupported: " + id);
}
bool sourceDesignBinding(const J &premise, const J &landing, const J &binding,
                         std::string &reason) {
    const auto &b = premise["design_binding"];
    if (text(binding["direction"]) != "in" ||
        text(binding["port"]) != text(b["instance"]) + "." + text(b["port"])) {
        reason = "source constant belongs to another port or direction";
        return false;
    }
    if (text(binding["kind"]) != "constant") {
        // The original frontend recomputes these facts from the typed input
        // connection. Never accept a slice merely because its name matches.
        for (const auto& fact : items(binding["constant_facts"]))
            if (equal(fact, b["relation"])) return designBinding(premise, landing, reason);
        reason = "original source connection does not imply this constant bit range";
        return false;
    }
    auto value = trim(text(binding["parent_expr"]));
    // sigma uses the expression pretty-printer, not the SV emitter. Its
    // Boolean casts have a one-bit value; this adapter is for source records
    // only. Generated SVA still goes through the strict literal grammar.
    if (value == "cast(0, 𝔹)") value = "1'b0";
    else if (value == "cast(1, 𝔹)") value = "1'b1";
    // A constant cast to the port's width (`cast(43981, unsignedbv[4])'):
    // the sized literal it denotes, so the strict grammar can compare it.
    else {
        std::smatch m;
        if (std::regex_match(value, m, std::regex(R"(cast\((\d+), (unsigned|signed)bv\[(\d+)\]\))"))) {
            const auto w = std::stoul(m[3]);
            if (w > 0 && w <= 1000000) {
                const cpp_int v = integer(m[1], 10) & mask(w);
                value = std::to_string(w) + (m[2] == "signed" ? "'sh" : "'h") + integer2string(v, 16);
            }
        }
    }
    J actual = premise;
    put(actual, "text", str(text(b["port"]) + " == " + value));
    return designBinding(actual, landing, reason);
}
bool designBinding(const J &premise, const J &landing, std::string &reason) {
    try {
        const auto &b = premise["design_binding"], &eq = b["relation"];
        bool found = false;
        for (auto &e : items(landing["fixed_bindings"]))
            if (equal(e, eq))
                found = true;
        if (text(b["schema"]) != "consflow-design-binding/1" ||
            !equal(b["instance"], landing["instance"]) || !equal(b["module"], landing["module"]) ||
            !found)
            throw std::runtime_error(
                "design binding lacks matching original instance input equality");
        const auto &sub = items(eq["sub"]);
        if (text(eq["id"]) != "=" || sub.size() != 2)
            throw std::runtime_error("design binding is not an equality");
        auto left = sub.begin(), right = std::next(left);
        const J *port = &*left;
        std::string subject = text(b["port"]);
        if (text((*left)["id"]) == "extractbits") {
            const auto &parts = items((*left)["sub"]);
            if (parts.size() != 2) throw std::runtime_error("invalid constant port range");
            port = &*parts.begin();
            const auto &index = *std::next(parts.begin());
            if (text(index["id"]) != "constant") throw std::runtime_error("variable constant port range");
            const auto low = integer(named(index,"value"),
                text(index["namedSub"]["type"]["id"]) == "integer" ? 10 : 16);
            const auto count = width(*left);
            if (low < 0 || low + count > width(*port))
                throw std::runtime_error("constant port range is out of bounds");
            subject += "[" + integer2string(low+count-1,10) + ":" + integer2string(low,10) + "]";
        }
        if (text((*port)["id"]) != "symbol" || named(*port, "identifier") !=
            "Verilog::$root." + text(b["instance"]) + "." + text(b["port"]))
            throw std::runtime_error("design binding names a different port");
        auto body = trim(text(premise["text"]));
        auto at = body.find("==");
        if (at == body.npos || trim(body.substr(0, at)) != subject)
            throw std::runtime_error("design binding outside constant port/range grammar");
        std::string lit = trim(body.substr(at + 2));
        std::smatch m;
        cpp_int rhs;
        size_t rw;
        bool rs;
        if (std::regex_match(lit, m, std::regex(R"((\d+)'([sS]?)([bBhHdD])([0-9a-fA-F_]+))"))) {
            rw = std::stoul(m[1]);
            rs = !m[2].str().empty();
            char base = char(std::tolower(m[3].str()[0]));
            rhs = integer(m[4], base == 'b' ? 2 : base == 'h' ? 16 : 10);
        } else if (std::regex_match(lit, std::regex(R"(-?\d+)"))) {
            rhs = integer(lit, 10);
            cpp_int abs = rhs < 0 ? -rhs : rhs;
            rw = std::max<size_t>(32, bitLength(abs) + 1);
            rs = true;
        } else
            throw std::runtime_error("design binding outside whole-port constant grammar");
        if (!rw || rw > 1000000)
            throw std::runtime_error("unresolved literal width");
        auto lw = width(*right);
        cpp_int lhs = bits(*right);
        rhs = rhs & mask(rw);
        if (text((*left)["namedSub"]["type"]["id"]) == "signedbv" && rs) {
            if ((lhs & (cpp_int(1) << (lw - 1))) != 0)
                lhs -= cpp_int(1) << lw;
            if ((rhs & (cpp_int(1) << (rw - 1))) != 0)
                rhs -= cpp_int(1) << rw;
        }
        if (lhs != rhs)
            throw std::runtime_error("compiled constant contradicts original input equality");
        return true;
    } catch (const std::exception &e) {
        reason = e.what();
        return false;
    }
}
} // namespace veval::result_validation
