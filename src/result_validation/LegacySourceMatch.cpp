#include "SourceCorrespondence.h"
#include <algorithm>
#include <regex>
#include <set>
#include <sstream>
#include <util/mp_arith.h>

namespace veval::result_validation {
static void need(bool b, const std::string &why) {
    if (!b)
        throw std::runtime_error("original source correspondence unavailable: " + why);
}
static J ast(const std::string &op, J args) {
    return object({{"op", str(op)}, {"args", args}});
}
static J unary(const std::string &op, J a) {
    return ast(op, list({a}));
}
static J binary(const std::string &op, J a, J b) {
    if (op == "and" || op == "or") {
        J args = list();
        for (auto *v : {&a, &b})
            if (text((*v)["op"]) == op) {
                for (auto &x : items((*v)["args"]))
                    append(args, x);
            } else
                append(args, *v);
        return ast(op, args);
    }
    return ast(op, list({a, b}));
}
static J bits(J values, bool isSigned = false) {
    return object({{"op", str("bits")}, {"signed", boolean(isSigned)}, {"bits", values}});
}
class Expression {
    std::vector<std::string> tokens;
    size_t pos = 0;
    const std::map<std::string, std::string> &env;
    std::string take() {
        need(pos < tokens.size(), "incomplete expression");
        return tokens[pos++];
    }
    std::string peek() const {
        return pos < tokens.size() ? tokens[pos] : "";
    }
    void want(const std::string &s) {
        need(take() == s, "unbalanced expression");
    }
    J expression(int minimum = 0) {
        auto t = take();
        J left;
        if (t == "(") {
            left = expression();
            want(")");
        } else if (t == "always") {
            if (peek() == "[") {
                take();
                auto first = take();
                want(":");
                need(take() == first, "non-point temporal window");
                want("]");
                left = object({{"op", str("delay")},
                               {"step", num(std::stoul(first))},
                               {"args", list({expression()})}});
            } else
                left = unary("always", expression());
        } else if (t == "disable") {
            want("iff");
            want("(");
            auto guard = expression();
            want(")");
            left = binary("disable", guard, expression());
        } else if (t == "!" || t == "~" || t == "not" || t == "|") {
            auto value = expression(6);
            auto op =
                t == "|" ? "reduce-or"
                : t == "~" && !(text(value["op"]) == "bits" && items(value["bits"]).size() == 1)
                    ? "~"
                    : "not";
            left = unary(op, value);
        } else if (t == "{") {
            std::vector<J> vs{expression()};
            while (peek() == ",") {
                take();
                vs.push_back(expression());
            }
            want("}");
            J out = list();
            for (auto i = vs.rbegin(); i != vs.rend(); ++i) {
                need(text((*i)["op"]) == "bits", "concat of nonbit operands");
                for (auto &v : items((*i)["bits"]))
                    append(out, v);
            }
            left = bits(out);
        } else if (t == "$signed" || t == "$unsigned") {
            want("(");
            left = expression();
            want(")");
            need(text(left["op"]) == "bits", "nonbit signing cast");
            put(left, "signed", boolean(t == "$signed"));
        } else if (env.count(t)) {
            left = bits(list({str("port:" + env.at(t) + ":0")}));
            if (peek() == "[") {
                take();
                auto high = take();
                std::string low = high;
                if (peek() == ":") {
                    take();
                    low = take();
                }
                want("]");
                need(high == "0" && low == "0", "legacy lane supports single-bit atoms only");
            }
        } else {
            std::smatch m;
            need(std::regex_match(t, m, std::regex(R"((\d+)'([sS]?)([bBhHdD])([0-9a-fA-F_]+))")),
                 "unresolved expression name: " + t);
            size_t n = std::stoul(m[1]);
            need(n > 0 && n <= 1000000, "invalid literal width");
            auto value = m[4].str();
            value.erase(std::remove(value.begin(), value.end(), '_'), value.end());
            char radix = char(std::tolower(m[3].str()[0]));
            auto v = string2integer(value, radix == 'b' ? 2 : radix == 'h' ? 16 : 10);
            J out = list();
            for (size_t i = 0; i < n; ++i)
                append(out, str((bitwise_and(v, 1) != 0) ? "constant:1" : "constant:0")),
                    v = v >> 1;
            left = bits(out, !m[2].str().empty());
        }
        static const std::map<std::string, int> precedence{
            {"implies", 0}, {"|->", 0}, {"|=>", 0}, {"||", 1}, {"or", 1},
            {"&&", 2},      {"and", 2}, {"|", 3},   {"&", 4},  {"==", 5},
            {"!=", 5},      {"<", 5},   {"<=", 5},  {">", 5},  {">=", 5}};
        while (precedence.count(peek()) && precedence.at(peek()) >= minimum) {
            auto op = take();
            auto rhs = expression(precedence.at(op) + 1);
            if (op == "implies" || op == "|->" || op == "|=>") {
                if (op == "|=>")
                    rhs = object({{"op", str("delay")}, {"step", num(1)}, {"args", list({rhs})}});
                left = binary("or", unary("not", left), rhs);
            } else {
                if (op == "&&")
                    op = "and";
                if (op == "||")
                    op = "or";
                if (op == "==")
                    op = "equal";
                if (op == "!=")
                    op = "notequal";
                left = binary(op, left, rhs);
            }
        }
        return left;
    }

  public:
    Expression(const std::string &body, const std::map<std::string, std::string> &e) : env(e) {
        static std::regex token(
            R"(\s*(\d+'[sS]?[bBhHdD][0-9a-fA-F_]+|[A-Za-z_$][A-Za-z_0-9$]*|\|->|\|=>|&&|\|\||==|!=|<=|>=|[<>{},!~&|():\[\]]|\d+))");
        size_t at = 0;
        while (at < body.size()) {
            std::smatch m;
            auto part = body.substr(at);
            if (!std::regex_search(part, m, token, std::regex_constants::match_continuous)) {
                need(trim(part).empty(), "unsupported expression token: " + part);
                break;
            }
            tokens.push_back(m[1]);
            at += m.length();
        }
    }
    J parse() {
        auto result = expression();
        need(pos == tokens.size(), "trailing expression tokens");
        return result;
    }
};
static std::string strip(std::string s) {
    return std::regex_replace(s, std::regex(R"(/\*[\s\S]*?\*/|//[^\n]*)"), " ");
}
static size_t close(const std::string &s, size_t start) {
    int depth = 0;
    for (size_t i = start; i < s.size(); ++i) {
        if (s[i] == '(')
            ++depth;
        else if (s[i] == ')' && !--depth)
            return i;
    }
    throw std::runtime_error("unterminated source assertion");
}
bool legacyRoot(const std::string &entry, const J &target, const Product &product,
                const SourceView &source, Files &files, std::string &reason) {
    try {
        auto raw = strip(files.read(text(product.head["boundary_spec"])));
        auto label = entry.substr(entry.rfind('.') + 1);
        std::regex statement(R"((\w+)\s*:\s*(assert|assume)\s+property\s*\()");
        J src;
        for (std::sregex_iterator it(raw.begin(), raw.end(), statement), end; it != end; ++it) {
            if ((*it)[1].str() != label)
                continue;
            size_t start = it->position() + it->length() - 1, finish = close(raw, start);
            auto body = trim(raw.substr(start + 1, finish - start - 1));
            std::smatch m;
            need(std::regex_match(
                     body, m, std::regex(R"(@\(\s*(posedge|negedge)\s+(\w+)\s*\)\s*([\s\S]*))")),
                 "unsupported source clock");
            need(src.is_null(), "duplicate source label");
            src = object({{"clock", str(m[2])}, {"edge", str(m[1])}, {"text", str(spaces(m[3]))}});
        }
        need(!src.is_null(), "source label unavailable");
        std::map<std::string, std::string> srcenv, dstenv, parent;
        auto instance = text(product.head["instance"]), scope = text(product.head["boundary"]);
        auto root = [&](std::string a) {
            while (parent.count(a))
                a = parent.at(a);
            return a;
        };
        for (auto &pair : source.edges)
            for (auto &b : items(pair.second["bindings"])) {
                if (text(b["kind"]) != "whole")
                    continue;
                auto p = text(b["parent_expr"]), port = text(b["port"]);
                if (!source.clocksEqual && !p.empty() &&
                    p.find_first_not_of(
                        "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz_0123456789.") ==
                        p.npos) {
                    auto a = root(p), c = root(port);
                    if (a != c)
                        parent[std::max(a, c)] = std::min(a, c);
                }
                if (pair.first == instance && p.rfind(scope + ".", 0) == 0 &&
                    std::count(p.begin(), p.end(), '.') == 1) {
                    auto local = port.substr(port.rfind('.') + 1);
                    srcenv[p.substr(p.rfind('.') + 1)] = local;
                    dstenv[local] = local;
                }
            }
        // The legacy lane reads every bare name as ONE bit (`port:x:0'), so
        // with an 8-bit x it accepted `~x |-> y' as checking `!x |-> y'. A
        // name declared wider in the product is left out here, and the
        // typed reader, which knows widths, decides the pair instead.
        {
            std::istringstream declarations(files.read(product.path));
            const std::regex port(R"(^\s*(input|output|inout)\b[^;]*\[\s*(\d+)\s*:\s*(\d+)\s*\][^;]*?\b(\w+)\s*[,;)]?\s*(//.*)?$)");
            for (std::string line; std::getline(declarations, line);) {
                std::smatch m;
                if (!std::regex_match(line, m, port) || m[2] == m[3]) continue;
                const auto wide = m[4].str();
                dstenv.erase(wide);
                for (auto it = srcenv.begin(); it != srcenv.end();)
                    it = it->second == wide ? srcenv.erase(it) : std::next(it);
            }
        }
        auto srcClock = scope + "." + text(src["clock"]),
             dstClock = instance + "." + text(target["clock"]);
        need((source.clocksEqual ? source.clocksEqual(srcClock, dstClock)
                                 : root(srcClock) == root(dstClock)) &&
                 equal(src["edge"], target["clock_edge"]),
             "sampling does not match original source");
        auto a = unary("always", Expression(text(src["text"]), srcenv).parse());
        auto b = Expression(text(target["sentence"]), dstenv).parse();
        if (text(b["op"]) != "always")
            b = unary("always", b);
        while (text(b["op"]) == "always" && items(b["args"]).size() == 1 &&
               text(items(b["args"]).begin()->operator[]("op")) == "always") {
            J inner = *items(b["args"]).begin();
            b = std::move(inner);
        }
        need(equal(a, b), "actual target does not check original source sentence");
        return true;
    } catch (const Expired &) {
        throw;
    } catch (const std::exception &e) {
        reason = e.what();
        return false;
    }
}
} // namespace veval::result_validation
