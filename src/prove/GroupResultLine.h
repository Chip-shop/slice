#pragma once

#include <cerrno>
#include <charconv>
#include <cmath>
#include <cstdlib>
#include <optional>
#include <limits>
#include <istream>
#include <functional>
#include <set>
#include <stdexcept>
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
        if (++pos == text.size() || (text[pos] != '\\' && text[pos] != 't' && text[pos] != 'n' && text[pos] != 'r')) return false;
    }
    return true;
}
// Receipt framing is LF-only; encode CR too, including at the end of details.
inline std::string escapeGroupReceipt(const std::string& text) {
    std::string out;
    for (char ch : text) {
        if (ch == '\\') out += "\\\\";
        else if (ch == '\t') out += "\\t";
        else if (ch == '\n') out += "\\n";
        else if (ch == '\r') out += "\\r";
        else out += ch;
    }
    return out;
}
inline std::string unescapeGroupReceipt(const std::string& text) {
    if (!groupEscaped(text)) throw std::invalid_argument("invalid group receipt escape");
    std::string out;
    for (std::size_t i = 0; i < text.size(); ++i) {
        if (text[i] != '\\') { out += text[i]; continue; }
        const char next = text[++i];
        out += next == 't' ? '\t' : next == 'n' ? '\n' : next == 'r' ? '\r' : next;
    }
    return out;
}
// Only observed deadline/timeout evidence can establish a wall-cap stop.
inline bool groupWallCapReached(bool deadline, bool timedOut, bool wallLimited) {
    return deadline || (timedOut && wallLimited);
}
// One newline-terminated local receipt, not a general serialization parser.
// Retain escaped detail here; the caller owns its existing tab protocol decode.
inline std::optional<GroupResultLine> parseGroupResultLine(
    const std::string& line, bool terminated,
    const std::set<std::size_t>& members, std::size_t resultFields = 4) {
    if (!terminated || line.find('\n') != std::string::npos || (!line.empty() && line.back() == '\r')) return std::nullopt;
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
// Production readback shared by PV's final read and Redemption's incremental
// relay. Newline is the commit marker; a final partial record is never accepted.
struct GroupReceiptReader {
    std::set<std::size_t> members, completed;
    std::size_t fields;
    std::string partial, escapedGroupFailure, receiptFailure;
    bool sawGroupFailure = false, sawDeadline = false, sawElaboration = false, terminal = false;
    explicit GroupReceiptReader(std::set<std::size_t> own, std::size_t width = 4)
        : members(std::move(own)), fields(width) {}
    void read(std::istream& input, bool final,
              const std::function<void(const GroupResultLine&)>& accept) {
        if (input.bad() || (input.fail() && !input.eof())) { receiptFailure = "context group receipt read failed"; return; }
        input.clear();
        std::string chunk;
        while (std::getline(input, chunk)) {
            if (input.eof()) { partial += chunk; break; }
            const auto line = partial + chunk; partial.clear();
            const auto parsed = parseGroupResultLine(line, true, members, fields);
            if (!parsed) {
                if (receiptFailure.empty()) receiptFailure = "invalid context group receipt";
                continue;
            }
            if (terminal) {
                if (receiptFailure.empty()) receiptFailure = "context group record after terminal control";
                continue;
            }
            if (parsed->elaboration) {
                if (sawElaboration || !completed.empty()) {
                    if (receiptFailure.empty()) receiptFailure = "duplicate or late context ELAB record";
                    continue;
                }
                sawElaboration = true;
            } else if (parsed->groupFailure) {
                escapedGroupFailure = parsed->escapedDetail;
                sawGroupFailure = true; terminal = true;
            } else if (parsed->deadline) {
                if (completed.count(parsed->index)) {
                    if (receiptFailure.empty()) receiptFailure = "context DEADLINE names completed member";
                    continue;
                }
                sawDeadline = true; terminal = true;
            } else if (!completed.insert(parsed->index).second) {
                if (receiptFailure.empty()) receiptFailure = "duplicate context group receipt";
                continue;
            }
            accept(*parsed);
        }
        if (input.bad() || (input.fail() && !input.eof()))
            receiptFailure = "context group receipt read failed";
        if (final && !partial.empty() && receiptFailure.empty())
            receiptFailure = "truncated context group receipt";
    }
};
// Receipt truncation from budget termination is secondary to the budget. An
// actual child GROUPFAIL always outranks reader/watchdog cleanup diagnostics.
inline std::string groupReceiptDiagnostic(const std::string& actualFailure,
    const std::string& budget, const std::string& fallback,
    const std::string& receiptFailure, const std::string& cleanupFailure) {
    auto result = !actualFailure.empty() ? actualFailure : !budget.empty() ? budget :
                  !receiptFailure.empty() ? receiptFailure : fallback;
    if (!receiptFailure.empty() && result != receiptFailure)
        result += "; receipt: " + receiptFailure;
    if (!receiptFailure.empty() && result == receiptFailure && !fallback.empty())
        result += "; exit: " + fallback;
    if (!cleanupFailure.empty()) result += "; cleanup: " + cleanupFailure;
    return result;
}
} // namespace veval::prove
