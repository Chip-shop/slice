#pragma once

#include <cerrno>
#include <charconv>
#include <cmath>
#include <cstdlib>
#include <optional>
#include <set>
#include <string>
#include <vector>

namespace veval::prove {
struct GroupResultLine {
    bool groupFailure = false;
    std::size_t index = 0;
    std::string verdict, escapedDetail;
    double seconds = 0;
};
// One newline-terminated local receipt, not a general serialization parser.
// Retain escaped detail here; the caller owns its existing tab protocol decode.
inline std::optional<GroupResultLine> parseGroupResultLine(
    const std::string& line, bool terminated,
    const std::set<std::size_t>& members) {
    if (!terminated) return std::nullopt;
    std::vector<std::string> fields;
    std::size_t start = 0;
    for (;;) {
        const auto tab = line.find('\t', start);
        fields.push_back(line.substr(start, tab == std::string::npos ? tab : tab - start));
        if (tab == std::string::npos) break;
        start = tab + 1;
    }
    if (fields.size() == 2 && fields[0] == "GROUPFAIL")
        return GroupResultLine{true, 0, {}, fields[1], 0};
    if (fields.size() != 4 || fields[0].empty() || fields[3].empty())
        return std::nullopt;
    for (char ch : fields[0]) if (ch < '0' || ch > '9') return std::nullopt;
    std::size_t index = 0;
    const auto parsed = std::from_chars(fields[0].data(),
                                       fields[0].data() + fields[0].size(), index);
    if (parsed.ec != std::errc{} || parsed.ptr != fields[0].data() + fields[0].size() ||
        !members.count(index)) return std::nullopt;
    if (fields[1] != "proved" && fields[1] != "refuted" && fields[1] != "unknown")
        return std::nullopt;
    char* end = nullptr;
    errno = 0;
    const auto seconds = std::strtod(fields[3].c_str(), &end);
    if (errno == ERANGE || end != fields[3].c_str() + fields[3].size() ||
        !std::isfinite(seconds) || seconds < 0) return std::nullopt;
    return GroupResultLine{false, index, fields[1], fields[2], seconds};
}
} // namespace veval::prove
