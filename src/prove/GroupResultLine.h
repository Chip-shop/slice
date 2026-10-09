#pragma once

#include <cerrno>
#include <charconv>
#include <cmath>
#include <cstdlib>
#include <optional>
#include <limits>
#include <set>
#include <string>
#include <vector>

namespace veval::prove {
struct GroupResultLine {
    bool groupFailure = false;
    std::size_t index = 0;
    std::string verdict, escapedDetail;
    double seconds = 0;
    long peakRssKb = 0;
    std::string escapedInForce, escapedDropped;
    bool elaboration = false, deadline = false;
};
inline bool groupUnsigned(const std::string& text, std::size_t& value) {
    if (text.empty()) return false;
    for (char c : text) if (c < '0' || c > '9') return false;
    const auto parsed = std::from_chars(text.data(), text.data() + text.size(), value);
    return parsed.ec == std::errc{} && parsed.ptr == text.data() + text.size();
}
inline bool groupSeconds(const std::string& text, double& value) {
    std::size_t pos = 0, digits = 0;
    while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') {++pos; ++digits;}
    if (pos < text.size() && text[pos] == '.') {
        ++pos;
        while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') {++pos; ++digits;}
    }
    if (!digits) return false;
    if (pos < text.size() && (text[pos] == 'e' || text[pos] == 'E')) {
        ++pos;
        if (pos < text.size() && (text[pos] == '+' || text[pos] == '-')) ++pos;
        const auto begin = pos;
        while (pos < text.size() && text[pos] >= '0' && text[pos] <= '9') ++pos;
        if (pos == begin) return false;
    }
    if (pos != text.size()) return false;
    char* end = nullptr; errno = 0;
    value = std::strtod(text.c_str(), &end);
    return errno != ERANGE && end == text.c_str() + text.size() && std::isfinite(value) && value >= 0;
}
inline bool groupRss(const std::string& text, long& value) {
    std::size_t number = 0;
    if (!groupUnsigned(text, number) || number > static_cast<std::size_t>(std::numeric_limits<long>::max())) return false;
    value = static_cast<long>(number); return true;
}
inline bool groupEscaped(const std::string& text) {
    for (std::size_t pos = 0; pos < text.size(); ++pos) {
        if (text[pos] == '\n' || text[pos] == '\t') return false;
        if (text[pos] != '\\') continue;
        if (++pos == text.size() || (text[pos] != '\\' && text[pos] != 't' && text[pos] != 'n')) return false;
    }
    return true;
}
// One newline-terminated local receipt, not a general serialization parser.
// Retain escaped detail here; the caller owns its existing tab protocol decode.
inline std::optional<GroupResultLine> parseGroupResultLine(
    const std::string& line, bool terminated,
    const std::set<std::size_t>& members, std::size_t resultFields = 4) {
    if (!terminated || line.find('\n') != std::string::npos) return std::nullopt;
    std::vector<std::string> fields;
    std::size_t start = 0;
    for (;;) {
        const auto tab = line.find('\t', start);
        fields.push_back(line.substr(start, tab == std::string::npos ? tab : tab - start));
        if (tab == std::string::npos) break;
        start = tab + 1;
    }
    if (resultFields != 4 && resultFields != 7) return std::nullopt;
    if (fields.size() == 2 && fields[0] == "GROUPFAIL") {
        if (!groupEscaped(fields[1])) return std::nullopt;
        GroupResultLine result; result.groupFailure = true; result.escapedDetail = fields[1];
        return result;
    }
    if (resultFields == 7 && fields.size() == 3 && fields[0] == "ELAB") {
        GroupResultLine result; result.elaboration = true;
        if (!groupSeconds(fields[1], result.seconds) || !groupRss(fields[2], result.peakRssKb)) return std::nullopt;
        return result;
    }
    if (resultFields == 7 && fields.size() == 2 && fields[0] == "DEADLINE") {
        GroupResultLine result; result.deadline = true;
        if (!groupUnsigned(fields[1], result.index) || !members.count(result.index)) return std::nullopt;
        return result;
    }
    if (fields.size() != resultFields) return std::nullopt;
    GroupResultLine result;
    if (!groupUnsigned(fields[0], result.index) || !members.count(result.index)) return std::nullopt;
    if (fields[1] != "proved" && fields[1] != "refuted" && fields[1] != "unknown" &&
        !(resultFields == 7 && (fields[1] == "bounded-clean" || fields[1] == "unsupported"))) return std::nullopt;
    if (!groupSeconds(fields[3], result.seconds) || !groupEscaped(fields[2])) return std::nullopt;
    result.verdict = fields[1]; result.escapedDetail = fields[2];
    if (resultFields == 7) {
        if (!groupRss(fields[4], result.peakRssKb) || !groupEscaped(fields[5]) || !groupEscaped(fields[6])) return std::nullopt;
        result.escapedInForce = fields[5]; result.escapedDropped = fields[6];
    }
    return result;
}
} // namespace veval::prove
