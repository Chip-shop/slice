#include "FreeDontCare.h"

#include <cctype>
#include <istream>
#include <ostream>
#include <sstream>
#include <vector>

namespace veval {
namespace frontend {

namespace {

// A sized literal every one of whose digits is a don't-care: `1'hx',
// `32'hxxxxxxxx', `8'bxx'.
//
// A literal mixing defined digits with x -- `4'b1x0x' -- is deliberately left
// alone. Rewriting it would have to preserve the defined bits, and Yosys does
// not emit such things for the case it is being used for here; leaving them
// means the rewrite can never change a bit that had a value.
struct Literal {
    std::size_t begin = 0;   // index of the first digit of the width
    std::size_t end = 0;     // one past the last x
    std::size_t width = 0;
};

bool literalAt(const std::string& line, std::size_t tick, Literal& found) {
    // Walk back over the width digits.
    std::size_t start = tick;
    while (start > 0 && std::isdigit(static_cast<unsigned char>(line[start - 1])))
        start--;
    if (start == tick) return false;   // no width: not the form we rewrite

    // A width must not be glued to an identifier -- `abc12'h...' is not a
    // literal, and identifiers may contain digits.
    if (start > 0) {
        char before = line[start - 1];
        if (std::isalnum(static_cast<unsigned char>(before)) || before == '_' ||
            before == '$' || before == '\\')
            return false;
    }

    std::size_t base = tick + 1;
    if (base >= line.size()) return false;
    char radix = static_cast<char>(
        std::tolower(static_cast<unsigned char>(line[base])));
    if (radix != 'b' && radix != 'h' && radix != 'd' && radix != 'o')
        return false;

    std::size_t digits = base + 1;
    std::size_t scan = digits;
    while (scan < line.size() &&
           (std::tolower(static_cast<unsigned char>(line[scan])) == 'x' ||
            line[scan] == '_'))
        scan++;
    if (scan == digits) return false;   // no x at all

    // Anything following must not be another digit: `4'hx0' has a defined
    // nibble and is not a pure don't-care.
    if (scan < line.size() &&
        (std::isalnum(static_cast<unsigned char>(line[scan])) ||
         line[scan] == '_'))
        return false;

    found.begin = start;
    found.end = scan;
    found.width = static_cast<std::size_t>(
        std::stoul(line.substr(start, tick - start)));
    return found.width > 0;
}

// Does this line close the module header -- the `);' that ends the port list?
bool closesHeader(const std::string& line) {
    for (std::size_t i = 0; i + 1 < line.size(); i++)
        if (line[i] == ')' && line[i + 1] == ';') return true;
    return false;
}

}  // namespace

FreeDontCareResult freeDontCares(std::istream& in, std::ostream& out,
                                 const std::string& prefix) {
    FreeDontCareResult result;
    std::size_t counter = 0;

    // The whole module is buffered before being written, because the
    // declarations belong after its header and the literals needing them are
    // found while reading the body.
    std::vector<std::string> body;
    std::vector<std::string> declare;
    std::size_t headerEnd = 0;      // index in `body' just past the header
    bool inModule = false, headerOpen = false;

    std::string line;
    auto flush = [&]() {
        for (std::size_t i = 0; i < body.size(); i++) {
            if (i == headerEnd && !declare.empty()) {
                out << "  // Free values standing in for synthesis "
                       "don't-cares; see FreeDontCare.h. Undriven, so free "
                       "every cycle.\n";
                for (const auto& name : declare) out << "  wire " << name << ";\n";
                result.modules++;
            }
            out << body[i] << "\n";
        }
        body.clear();
        declare.clear();
        headerEnd = 0;
    };

    while (std::getline(in, line)) {
        if (!inModule && line.compare(0, 7, "module ") == 0) {
            inModule = true;
            headerOpen = true;
            body.push_back(line);
            if (closesHeader(line)) {
                headerOpen = false;
                headerEnd = body.size();
            }
            continue;
        }

        if (!inModule) {
            out << line << "\n";
            continue;
        }

        if (headerOpen) {
            body.push_back(line);
            if (closesHeader(line)) {
                headerOpen = false;
                headerEnd = body.size();
            }
            continue;
        }

        // Body: rewrite every pure don't-care in it.
        std::string rewritten;
        rewritten.reserve(line.size());
        std::size_t at = 0;
        while (at < line.size()) {
            auto tick = line.find('\'', at);
            Literal found;
            if (tick == std::string::npos || !literalAt(line, tick, found)) {
                rewritten.append(line, at, tick == std::string::npos
                                               ? std::string::npos
                                               : tick + 1 - at);
                if (tick == std::string::npos) break;
                at = tick + 1;
                continue;
            }

            rewritten.append(line, at, found.begin - at);

            std::vector<std::string> bits;
            for (std::size_t i = 0; i < found.width; i++)
                bits.push_back(prefix + "_" + std::to_string(counter++));
            declare.insert(declare.end(), bits.begin(), bits.end());
            result.names.insert(result.names.end(), bits.begin(), bits.end());
            result.literals++;
            result.wires += bits.size();

            if (bits.size() == 1) {
                rewritten += bits.front();
            } else {
                // Most significant first, as Verilog concatenation reads.
                rewritten += "{";
                for (std::size_t i = 0; i < bits.size(); i++) {
                    if (i) rewritten += ", ";
                    rewritten += bits[i];
                }
                rewritten += "}";
            }
            at = found.end;
        }
        body.push_back(rewritten);

        if (line.compare(0, 9, "endmodule") == 0) {
            flush();
            inModule = false;
        }
    }

    if (inModule) flush();
    return result;
}

}  // namespace frontend
}  // namespace veval
