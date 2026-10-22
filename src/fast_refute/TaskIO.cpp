#include "TaskIO.h"
#include "util/AtomicOutput.h"
#include "util/JsonEscape.h"
#include <cstdlib>
#include <fstream>
#include <regex>
#include <sstream>

namespace veval::fast_refute::task {

const fs::path& repositoryRoot() {
    static const fs::path root = FAST_REFUTE_ROOT;
    return root;
}

std::string json(const std::string& value) { return "\"" + util::jsonEscape(value) + "\""; }
void need(bool okay, const std::string& why) { if (!okay) throw std::runtime_error(why); }
std::string read(const fs::path& path) {
    std::ifstream in(path); need(bool(in), "Cannot read " + path.string());
    return {(std::istreambuf_iterator<char>(in)), {}};
}
void save(const fs::path& path, const std::string& text) {
    util::writeAtomic(path.string(), [&](std::ostream& out) { out << text; });
}
std::string env(const char* key, const std::string& fallback) {
    const auto* value = std::getenv(key); return value && *value ? value : fallback;
}
double elapsed(Clock::time_point start) { return std::chrono::duration<double>(Clock::now() - start).count(); }
std::string trim(std::string value) {
    const auto first = value.find_first_not_of(" \t\r\n");
    return first == value.npos ? "" : value.substr(first, value.find_last_not_of(" \t\r\n") - first + 1);
}
std::string array(const std::vector<std::string>& values) {
    std::string text = "[";
    for (const auto& value : values) { if (text.size() > 1) text += ','; text += json(value); }
    return text + ']';
}
std::map<std::string, std::string> fields(const std::string& text) {
    std::map<std::string, std::string> result;
    std::istringstream input(text); std::string line;
    while (std::getline(input, line)) {
        const auto split = line.find('=');
        if (split != line.npos) result[line.substr(0, split)] = line.substr(split + 1);
    }
    return result;
}
unsigned durationSeconds(const std::string& text) {
    unsigned total = 0; std::istringstream input(text); std::string part;
    const std::regex component("([0-9]+)(min|s)");
    while (input >> part) {
        std::smatch match; need(std::regex_match(part, match, component), "Unexpected resource duration: " + text);
        total += static_cast<unsigned>(std::stoul(match[1])) * (match[2] == "min" ? 60 : 1);
    }
    return total;
}

unsigned long long number(const std::string& text, unsigned long long minimum, unsigned long long maximum) {
    need(!text.empty() && text.find_first_not_of("0123456789") == text.npos, "Expected an integer: " + text);
    const auto value = std::stoull(text);
    need(value >= minimum && value <= maximum, "Integer outside supported limits: " + text);
    return value;
}

} // namespace veval::fast_refute::task
