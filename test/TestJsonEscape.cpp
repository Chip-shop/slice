// Pure text-encoding tests, not a hardware corpus or solver test.
#include "../src/util/database/JsonEscape.h"
#include "../src/util/MeasureGeneration.h"
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

static void require(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}
static std::string hexBytes(const std::string& text) {
    constexpr char hex[] = "0123456789abcdef";
    std::string out;
    for (unsigned char c : text) {
        out += hex[c >> 4];
        out += hex[c & 15];
    }
    return out;
}
int main() {
    using veval::util::jsonEscape;
    require(jsonEscape("plain / text") == "plain / text", "ordinary bytes changed");
    require(jsonEscape("\"\\") == "\\\"\\\\", "quote/backslash not escaped");
    require(jsonEscape("\b\f\n\r\t") == "\\b\\f\\n\\r\\t", "short controls differ");
    const std::string utf8 = u8"中文 é 日本語 🙂";
    require(jsonEscape(utf8) == utf8, "UTF-8 bytes changed");
    for (unsigned c = 0x20; c < 0x80; ++c) {
        const std::string input(1, static_cast<char>(c));
        std::string expected = input;
        if (c == '"' || c == '\\') expected.insert(expected.begin(), '\\');
        require(jsonEscape(input) == expected, "ordinary ASCII bytes changed");
    }
    std::vector<std::string> cases;
    for (unsigned c = 0; c < 32; ++c)
        cases.emplace_back(1, static_cast<char>(c));
    std::string combined;
    for (unsigned c = 0; c < 128; ++c) combined += static_cast<char>(c);
    cases.push_back(combined);
    cases.push_back("\"\\");
    cases.push_back(utf8);
    cases.push_back(std::string("before\0after", 12));
    cases.emplace_back();
    for (const auto& input : cases) {
        std::cout << "{\"input_hex\":\"" << hexBytes(input)
                  << "\",\"text\":\"" << jsonEscape(input)
                  << "\",\"quoted\":" << veval::profile::quoted(input) << "}\n";
    }
}
