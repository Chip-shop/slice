#pragma once

#include <string>
#include <functional>
#include <string_view>
#include <utility>
#include <vector>

namespace veval::fast_refute {

struct Expr {
    bool list = false;
    std::string atom;
    std::vector<Expr> items;

    static Expr symbol(std::string text);
    static Expr sequence(std::vector<Expr> children);
    bool operator==(const Expr& other) const;
    bool operator!=(const Expr& other) const { return !(*this == other); }
};

// Strict tokenization: malformed quoted tokens must never be skipped.
using SourceRange = std::pair<std::size_t, std::size_t>;
std::vector<Expr> parseSmt(std::string_view text, const std::function<void()>& checkpoint = {},
                           std::vector<SourceRange>* ranges = nullptr);
Expr parseOne(std::string_view text, const std::function<void()>& checkpoint = {});
std::string emit(const Expr& expr);
std::string bitString(const Expr& value);

} // namespace veval::fast_refute
