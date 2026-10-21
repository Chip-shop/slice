#include "SExpr.h"

#include <algorithm>
#include <cctype>
#include <stdexcept>
#include <utility>

namespace veval::fast_refute {

Expr Expr::symbol(std::string text) { return {false, std::move(text), {}}; }
Expr Expr::sequence(std::vector<Expr> children) { return {true, {}, std::move(children)}; }
bool Expr::operator==(const Expr& other) const {
    return list == other.list && atom == other.atom && items == other.items;
}

std::vector<Expr> parseSmt(std::string_view text, const std::function<void()>& checkpoint,
                           std::vector<SourceRange>* ranges) {
    std::vector<std::vector<Expr>> stack(1);
    std::size_t pos = 0;
    std::size_t formStart = 0;
    if (ranges) ranges->clear();
    std::size_t nextCheckpoint = 0;
    while (pos < text.size()) {
        if (pos >= nextCheckpoint) {
            if (checkpoint) checkpoint();
            nextCheckpoint = pos + 4096;
        }
        const auto ch = text[pos];
        if (std::isspace(static_cast<unsigned char>(ch))) { ++pos; continue; }
        if (ch == ';') {
            const auto end = text.find('\n', pos);
            pos = end == text.npos ? text.size() : end + 1;
            continue;
        }
        if (ch == '(') {
            if (stack.size() >= 1024) throw std::runtime_error("SMT nesting exceeds supported limit (1023)");
            if (stack.size() == 1) formStart = pos;
            stack.emplace_back(); ++pos; continue;
        }
        if (ch == ')') {
            if (stack.size() == 1) throw std::runtime_error("Unbalanced SMT closing parenthesis");
            auto item = Expr::sequence(std::move(stack.back()));
            stack.pop_back(); stack.back().push_back(std::move(item)); ++pos;
            if (ranges && stack.size() == 1) ranges->emplace_back(formStart, pos);
            continue;
        }
        const auto begin = pos++;
        if (ch == '|' || ch == '"') {
            bool closed = false;
            while (pos < text.size()) {
                if ((pos & 4095) == 0 && checkpoint) checkpoint();
                if (text[pos++] != ch) continue;
                if (ch == '"' && pos < text.size() && text[pos] == '"') { ++pos; continue; }
                closed = true; break;
            }
            if (!closed) throw std::runtime_error("Unterminated quoted SMT token");
        } else {
            while (pos < text.size() && !std::isspace(static_cast<unsigned char>(text[pos])) &&
                   text[pos] != '(' && text[pos] != ')' && text[pos] != ';') {
                if ((pos & 4095) == 0 && checkpoint) checkpoint();
                if (text[pos] == '|' || text[pos] == '"')
                    throw std::runtime_error("Quoted SMT token lacks a delimiter");
                ++pos;
            }
        }
        stack.back().push_back(Expr::symbol(std::string(text.substr(begin, pos - begin))));
        if (ranges && stack.size() == 1) ranges->emplace_back(begin, pos);
    }
    if (stack.size() != 1) throw std::runtime_error("Unterminated SMT expression");
    return std::move(stack.front());
}

Expr parseOne(std::string_view text, const std::function<void()>& checkpoint) {
    auto forms = parseSmt(text, checkpoint);
    if (forms.size() != 1) throw std::runtime_error("Expected exactly one SMT expression");
    return std::move(forms.front());
}

std::string emit(const Expr& expr) {
    std::string result;
    struct Item { const Expr* expr; std::size_t next; };
    std::vector<Item> stack{{&expr, 0}};
    while (!stack.empty()) {
        auto& item = stack.back();
        if (!item.expr->list) { result += item.expr->atom; stack.pop_back(); continue; }
        if (item.next == 0) result += '(';
        if (item.next == item.expr->items.size()) {
            result += ')'; stack.pop_back(); continue;
        }
        if (item.next) result += ' ';
        const auto* child = &item.expr->items[item.next++];
        stack.push_back({child, 0});
    }
    return result;
}

std::string bitString(const Expr& value) {
    if (!value.list) {
        if (value.atom == "true") return "1";
        if (value.atom == "false") return "0";
        if (value.atom.size() > 2 && value.atom.compare(0, 2, "#b") == 0) {
            const auto bits = value.atom.substr(2);
            if (bits.find_first_not_of("01") == bits.npos) return bits;
        }
        if (value.atom.size() > 2 && value.atom.compare(0, 2, "#x") == 0) {
            std::string result;
            for (std::size_t i = 2; i < value.atom.size(); ++i) {
                const auto ch = static_cast<char>(std::tolower(static_cast<unsigned char>(value.atom[i])));
                const auto digit = std::string_view("0123456789abcdef").find(ch);
                if (digit == std::string_view::npos) throw std::runtime_error("Invalid hexadecimal SMT value");
                for (int bit = 3; bit >= 0; --bit) result += ((digit >> bit) & 1) ? '1' : '0';
            }
            return result;
        }
    }
    // Yosys/Z3/cvc5 use Boolean, binary or hexadecimal values in the supported
    // path. Reject other representations until their conversion is checked.
    throw std::runtime_error("Expected a concrete Boolean, binary or hexadecimal SMT value");
}

} // namespace veval::fast_refute
