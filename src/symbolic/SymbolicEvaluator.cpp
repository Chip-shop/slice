#include "SymbolicEvaluator.h"
#include "../profile/GenerationProfile.h"

#include "../frontend/ElaboratedDesign.h"
#include "../transport/ConnectionMap.h"

#include <ebmc/transition_system.h>
#include <util/arith_tools.h>
#include <util/bitvector_expr.h>
#include <util/bitvector_types.h>
#include <util/format_expr.h>
#include <util/std_expr.h>

#include <algorithm>
#include <array>
#include <cctype>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <functional>
#include <iomanip>
#include <optional>
#include <regex>
#include <set>
#include <sstream>
#include <stdexcept>
#include <string>
#include <utility>

namespace veval {
namespace symbolic {

namespace {

std::string display(const irep_idt& name) {
    return frontend::displayName(id2string(name));
}

std::string rendered(const exprt& expression) {
    std::ostringstream out;
    out << format(expression);
    return frontend::displayName(out.str());
}

std::size_t widthOf(const typet& type) {
    if (type.id() == ID_bool) return 1;
    if (!can_cast_type<bitvector_typet>(type)) return 0;
    return to_bitvector_type(type).get_width();
}

std::string trim(const std::string& text) {
    const auto first = text.find_first_not_of(" \t\r\n");
    if (first == std::string::npos) return {};
    const auto last = text.find_last_not_of(" \t\r\n");
    return text.substr(first, last - first + 1);
}

std::string jsonEscape(const std::string& text) {
    std::string escaped;
    for (char ch : text) {
        if (ch == '\\' || ch == '"') escaped += '\\';
        if (ch == '\n') escaped += "\\n";
        else if (ch == '\r') escaped += "\\r";
        else if (ch == '\t') escaped += "\\t";
        else escaped += ch;
    }
    return escaped;
}

std::string shellQuote(const std::string& text) {
    std::string quoted = "'";
    for (char ch : text)
        quoted += ch == '\'' ? "'\\''" : std::string(1, ch);
    return quoted + "'";
}

// A compact SHA-256 implementation keeps record IDs and cone digests stable
// without depending on a host utility or a runtime language.
std::string sha256(const std::string& text) {
    static constexpr std::array<std::uint32_t, 64> constants = {
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b,
        0x59f111f1, 0x923f82a4, 0xab1c5ed5, 0xd807aa98, 0x12835b01,
        0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7,
        0xc19bf174, 0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc,
        0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da, 0x983e5152,
        0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147,
        0x06ca6351, 0x14292967, 0x27b70a85, 0x2e1b2138, 0x4d2c6dfc,
        0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819,
        0xd6990624, 0xf40e3585, 0x106aa070, 0x19a4c116, 0x1e376c08,
        0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f,
        0x682e6ff3, 0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208,
        0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
    auto right = [](std::uint32_t value, unsigned amount) {
        return (value >> amount) | (value << (32 - amount));
    };
    std::vector<std::uint8_t> bytes(text.begin(), text.end());
    const auto bits = static_cast<std::uint64_t>(bytes.size()) * 8;
    bytes.push_back(0x80);
    while (bytes.size() % 64 != 56) bytes.push_back(0);
    for (int shift = 56; shift >= 0; shift -= 8)
        bytes.push_back(static_cast<std::uint8_t>(bits >> shift));

    std::array<std::uint32_t, 8> hash = {
        0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
        0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    for (std::size_t block = 0; block < bytes.size(); block += 64) {
        std::array<std::uint32_t, 64> words{};
        for (std::size_t i = 0; i < 16; i++)
            words[i] = (static_cast<std::uint32_t>(bytes[block + 4 * i]) << 24) |
                       (static_cast<std::uint32_t>(bytes[block + 4 * i + 1]) << 16) |
                       (static_cast<std::uint32_t>(bytes[block + 4 * i + 2]) << 8) |
                       static_cast<std::uint32_t>(bytes[block + 4 * i + 3]);
        for (std::size_t i = 16; i < words.size(); i++) {
            const auto s0 = right(words[i - 15], 7) ^ right(words[i - 15], 18) ^
                            (words[i - 15] >> 3);
            const auto s1 = right(words[i - 2], 17) ^ right(words[i - 2], 19) ^
                            (words[i - 2] >> 10);
            words[i] = words[i - 16] + s0 + words[i - 7] + s1;
        }
        auto a = hash[0], b = hash[1], c = hash[2], d = hash[3];
        auto e = hash[4], f = hash[5], g = hash[6], h = hash[7];
        for (std::size_t i = 0; i < words.size(); i++) {
            const auto s1 = right(e, 6) ^ right(e, 11) ^ right(e, 25);
            const auto choose = (e & f) ^ (~e & g);
            const auto t1 = h + s1 + choose + constants[i] + words[i];
            const auto s0 = right(a, 2) ^ right(a, 13) ^ right(a, 22);
            const auto majority = (a & b) ^ (a & c) ^ (b & c);
            const auto t2 = s0 + majority;
            h = g;
            g = f;
            f = e;
            e = d + t1;
            d = c;
            c = b;
            b = a;
            a = t1 + t2;
        }
        hash[0] += a;
        hash[1] += b;
        hash[2] += c;
        hash[3] += d;
        hash[4] += e;
        hash[5] += f;
        hash[6] += g;
        hash[7] += h;
    }
    std::ostringstream out;
    for (const auto word : hash)
        out << std::hex << std::setfill('0') << std::setw(8) << word;
    return out.str();
}

void forEachConjunct(const exprt& expression,
                     const std::function<void(const exprt&)>& visit) {
    if (expression.id() == ID_and) {
        for (const auto& operand : expression.operands())
            forEachConjunct(operand, visit);
        return;
    }
    visit(expression);
}

bool containsNextSymbol(const exprt& expression, const irep_idt& identifier) {
    if (expression.id() == ID_next_symbol &&
        expression.get(ID_identifier) == identifier)
        return true;
    return std::any_of(expression.operands().begin(), expression.operands().end(),
                       [&](const exprt& operand) {
                           return containsNextSymbol(operand, identifier);
                       });
}

bool isSymbol(const exprt& expression, const irep_idt& identifier) {
    return expression.id() == ID_symbol &&
           to_symbol_expr(expression).get_identifier() == identifier;
}

const exprt& withoutCasts(const exprt& expression) {
    if (expression.id() == ID_typecast && expression.operands().size() == 1)
        return withoutCasts(expression.operands().front());
    return expression;
}

bool constantIs(const exprt& expression, unsigned value) {
    const auto& plain = withoutCasts(expression);
    if (plain.id() != ID_constant) return false;
    const auto renderedValue = id2string(to_constant_expr(plain).get_value());
    if (value == 0)
        return renderedValue == "0" || renderedValue == "false" ||
               renderedValue == "0000";
    return renderedValue == "1" || renderedValue == "true" ||
           renderedValue == "0001";
}

bool localSymbol(const exprt& expression, const std::string& prefix) {
    if (expression.id() != ID_symbol) return false;
    const auto shown = display(to_symbol_expr(expression).get_identifier());
    return shown.compare(0, prefix.size(), prefix) == 0;
}

bool containsLocalSymbol(const exprt& expression, const std::string& prefix) {
    if (localSymbol(expression, prefix)) return true;
    return std::any_of(expression.operands().begin(), expression.operands().end(),
                       [&](const exprt& operand) {
                           return containsLocalSymbol(operand, prefix);
                       });
}

std::optional<std::size_t> constantIndex(const exprt& expression) {
    const auto value = numeric_cast<mp_integer>(withoutCasts(expression));
    if (!value.has_value() || *value < 0) return std::nullopt;
    try {
        return static_cast<std::size_t>(std::stoull(integer2string(*value)));
    } catch (const std::exception&) {
        return std::nullopt;
    }
}

struct Cone {
    std::optional<exprt> definition;
    std::size_t cells = 0;
    std::string digest;
    bool sequential = false;
};

class ConeExtractor {
public:
    explicit ConeExtractor(const transition_systemt& system) : system(system) {}

    Cone fromEdge(const transport::InstanceEdge& edge,
                  const Request& request) const {
        Cone cone;
        const auto prefix = edge.instance + '.';
        std::set<std::string> cells;
        for (const auto& binding : edge.bindings) {
            if (binding.port.get_identifier() == request.coneOutput &&
                binding.kind == transport::BindingKind::Computed)
                cone.definition = binding.parentExpr;
            if (!containsLocalSymbol(binding.parentExpr, prefix)) continue;
            if (binding.parentExpr.id() == ID_symbol &&
                localSymbol(binding.parentExpr, prefix)) {
                const auto left = display(binding.port.get_identifier());
                const auto right = display(
                    to_symbol_expr(binding.parentExpr).get_identifier());
                cells.insert(left < right ? left + "=" + right
                                          : right + "=" + left);
            } else {
                cells.insert(display(binding.port.get_identifier()) + "=" +
                             rendered(binding.parentExpr));
            }
        }
        cone.cells = cells.size();
        profile::Measure transTimer("legacy.trans-classification");
        cone.sequential = containsNextSymbol(system.trans_expr.trans(), request.coneOutput);
        transTimer.stop();
        std::ostringstream material;
        material << edge.module << '\n';
        for (const auto& cell : cells) material << cell << '\n';
        cone.digest = sha256(material.str());
        return cone;
    }

    Cone standalone(const irep_idt& input, const irep_idt& output,
                    const std::string& module) const {
        Cone cone;
        forEachConjunct(system.trans_expr.invar(), [&](const exprt& conjunct) {
            if (conjunct.id() != ID_equal || conjunct.operands().size() != 2)
                return;
            const auto& left = conjunct.operands()[0];
            const auto& right = conjunct.operands()[1];
            if (isSymbol(left, output)) cone.definition = right;
            if (isSymbol(right, output)) cone.definition = left;
        });
        if (!cone.definition.has_value()) {
            const auto* symbol = system.symbol_table.lookup(output);
            if (symbol != nullptr && !symbol->value.is_nil())
                cone.definition = symbol->value;
        }
        cone.cells = cone.definition.has_value() ? 1 : 0;
        cone.sequential = containsNextSymbol(system.trans_expr.trans(), output);
        const auto material = module + '\n' +
            (cone.definition.has_value() ? rendered(*cone.definition) : "");
        cone.digest = sha256(material);
        (void)input;
        return cone;
    }

private:
    const transition_systemt& system;
};

struct Evaluation {
    bool complete = false;
    std::string reason;
    std::string relation;
    BitRange source;
    BitRange target;
    std::vector<Mapping> mappings;
};

std::string bv(unsigned value, std::size_t width) {
    return "(_ bv" + std::to_string(value) + " " + std::to_string(width) + ")";
}

class ConeEvaluator {
public:
    explicit ConeEvaluator(const Request& request) : request(request) {}

    Evaluation evaluate(const Cone& cone) const {
        Evaluation result;
        if (!cone.definition.has_value()) {
            result.reason = "symeval: no combinational output relation";
            return result;
        }
        const auto source = request.sourceRange.value_or(
            BitRange{request.inputWidth - 1, 0});
        auto relation = term(*cone.definition);
        if (!relation.has_value()) {
            result.reason = "symeval: unsupported combinational expression";
            return result;
        }
        auto mappings = maps(*cone.definition,
                             BitRange{request.outputWidth - 1, 0});
        auto selected = select(mappings, source);
        if (!selected.has_value()) {
            result.reason = "symeval: non-invertible mapping";
            return result;
        }
        if (request.expectedTargetRange.has_value() &&
            (selected->target.high != request.expectedTargetRange->high ||
             selected->target.low != request.expectedTargetRange->low)) {
            result.reason = "symeval: constraint target disagrees with mapping";
            return result;
        }
        result.complete = true;
        result.relation = *relation;
        result.source = source;
        result.target = selected->target;
        result.mappings.push_back(*selected);
        result.mappings.push_back(
            {selected->source, selected->target, "reverse", true});
        return result;
    }

private:
    const Request& request;

    std::optional<std::string> term(const exprt& expression) const {
        const auto& plain = withoutCasts(expression);
        if (isSymbol(plain, request.coneInput)) return "x";
        if (plain.id() == ID_constant) {
            const auto width = widthOf(plain.type());
            if (width == 0) return std::nullopt;
            if (constantIs(plain, 0)) return bv(0, width);
            if (constantIs(plain, 1)) return bv(1, width);
            return std::nullopt;
        }
        if (plain.id() == ID_extractbits) {
            const auto& extract = to_extractbits_expr(plain);
            const auto index = constantIndex(extract.index());
            const auto width = widthOf(plain.type());
            if (!index.has_value() || width == 0 ||
                !isSymbol(withoutCasts(extract.src()), request.coneInput))
                return std::nullopt;
            return "((_ extract " + std::to_string(*index + width - 1) +
                   " " + std::to_string(*index) + ") x)";
        }
        if (plain.id() == ID_concatenation) {
            if (plain.operands().empty()) return std::nullopt;
            auto result = term(plain.operands().front());
            if (!result.has_value()) return std::nullopt;
            for (std::size_t i = 1; i < plain.operands().size(); i++) {
                const auto part = term(plain.operands()[i]);
                if (!part.has_value()) return std::nullopt;
                result = "(concat " + *result + " " + *part + ")";
            }
            return result;
        }
        if (plain.id() == ID_if && plain.operands().size() == 3 &&
            request.inputWidth == 1 && request.outputWidth == 1) {
            const auto condition = withoutCasts(plain.operands()[0]);
            const auto yes = term(plain.operands()[1]);
            const auto no = term(plain.operands()[2]);
            if (!isSymbol(condition, request.coneInput) || !yes.has_value() ||
                !no.has_value())
                return std::nullopt;
            return "(ite (= x " + bv(1, 1) + ") " + *yes + " " + *no + ")";
        }
        return std::nullopt;
    }

    std::vector<Mapping> maps(const exprt& expression,
                              const BitRange& target) const {
        const auto& plain = withoutCasts(expression);
        if (isSymbol(plain, request.coneInput)) {
            const auto width = target.high - target.low + 1;
            if (width == request.inputWidth)
                return {{{request.inputWidth - 1, 0}, target, "forward", true}};
            return {};
        }
        if (plain.id() == ID_extractbits) {
            const auto& extract = to_extractbits_expr(plain);
            const auto index = constantIndex(extract.index());
            if (!index.has_value() ||
                !isSymbol(withoutCasts(extract.src()), request.coneInput))
                return {};
            const auto width = target.high - target.low + 1;
            return {{{*index + width - 1, *index}, target, "forward", true}};
        }
        if (plain.id() == ID_if && request.inputWidth == 1 &&
            request.outputWidth == 1 && plain.operands().size() == 3 &&
            isSymbol(withoutCasts(plain.operands()[0]), request.coneInput) &&
            constantIs(plain.operands()[1], 1) &&
            constantIs(plain.operands()[2], 0))
            return {{{0, 0}, target, "forward", true}};
        if (plain.id() != ID_concatenation) return {};

        std::vector<Mapping> result;
        auto high = target.high;
        for (const auto& operand : plain.operands()) {
            const auto width = widthOf(operand.type());
            if (width == 0 || width > high - target.low + 1) return {};
            const BitRange part{high, high - width + 1};
            auto nested = maps(operand, part);
            result.insert(result.end(), nested.begin(), nested.end());
            high -= width;
        }
        return high + 1 == target.low ? result : std::vector<Mapping>{};
    }

    static std::optional<Mapping> select(const std::vector<Mapping>& mappings,
                                         const BitRange& source) {
        for (const auto& mapping : mappings) {
            if (mapping.source.high < source.high || mapping.source.low > source.low)
                continue;
            const auto highOffset = mapping.source.high - source.high;
            const auto lowOffset = source.low - mapping.source.low;
            return Mapping{source,
                           {mapping.target.high - highOffset,
                            mapping.target.low + lowOffset},
                           "forward", mapping.invertible};
        }
        return std::nullopt;
    }
};

Record baseRecord(const Request& request, const Cone& cone) {
    Record record;
    record.id = "low:" + sha256(request.module + '\n' + request.y + '\n' +
                                 request.sourceText).substr(0, 16);
    record.sourceProperty = request.sourceProperty;
    record.module = request.module;
    record.instance = request.instance;
    record.x = {request.x};
    record.y = {request.y};
    record.cells = cone.cells;
    record.coneSha256 = cone.digest;
    record.coneKind = cone.sequential ? "sequential" : "combinational";
    record.sourceText = request.sourceText;
    record.targetText = request.targetText;
    record.antecedent.property = request.antecedentProperty.empty()
                                     ? request.sourceProperty
                                     : request.antecedentProperty;
    record.antecedent.instance = request.antecedentInstance.empty()
                                     ? request.instance
                                     : request.antecedentInstance;
    return record;
}

class ObligationChecker {
public:
    ObligationChecker(const Request& request, const Options& options)
        : request(request), options(options) {}

    void check(Record& record, const Evaluation& evaluation) const {
        if (std::system("command -v cvc5 >/dev/null 2>&1") != 0) {
            record.reason = "symeval: cvc5 unavailable";
            return;
        }
        auto directory = options.evidenceDirectory;
        if (directory.empty()) directory = std::filesystem::temp_directory_path() /
                                           "veval-symeval-obligations";
        std::filesystem::create_directories(directory);
        const auto stem = record.id;
        const auto smt = directory / (stem + ".smt2");
        const auto answer = directory / (stem + ".result.txt");
        {
            profile::Measure encodeTimer("legacy.query-encode");
            std::ofstream out(smt);
            if (!out) throw std::runtime_error("cannot write symeval obligation " +
                                               smt.string());
            out << "(set-logic QF_BV)\n"
                << "(declare-fun x () (_ BitVec " << request.inputWidth << "))\n"
                << "(declare-fun y () (_ BitVec " << request.outputWidth << "))\n"
                << "(assert (= y " << evaluation.relation << "))\n";
            if (request.falseTarget) {
                const auto width = evaluation.source.high - evaluation.source.low + 1;
                out << "(assert (= ((_ extract " << evaluation.source.high << ' '
                    << evaluation.source.low << ") x) " << bv(1, width) << "))\n"
                    << "(assert (not false))\n";
            } else {
                out << "(assert (not (= ((_ extract " << evaluation.target.high << ' '
                    << evaluation.target.low << ") y) ((_ extract "
                    << evaluation.source.high << ' ' << evaluation.source.low
                    << ") x))))\n";
            }
            out << "(check-sat)\n(get-model)\n";
        }
        const auto milliseconds = static_cast<std::size_t>(
            std::max(1.0, options.timeoutSeconds) * 1000.0);
        const auto command = "cvc5 --lang smt2 --tlimit=" +
            std::to_string(milliseconds) + " " + shellQuote(smt.string()) +
            " > " + shellQuote(answer.string()) + " 2>&1";
        profile::Measure solverTimer("legacy.query-solver");
        std::system(command.c_str());
        solverTimer.stop();
        std::ifstream result(answer);
        std::string line;
        std::string verdict;
        while (std::getline(result, line)) {
            line = trim(line);
            if (line == "sat" || line == "unsat" || line == "unknown") {
                verdict = line;
                break;
            }
        }
        // The record is deliberately deterministic. Wall time is useful in
        // campaign summaries but incompatible with byte-stable evidence.
        record.obligation.timeSeconds = 0.0;
        if (options.crosscheck) {
            const auto expected = request.falseTarget ? "sat" : "unsat";
            if (!verdict.empty() && verdict != expected) {
                record.reason = "symeval: cvc5/in-process disagreement";
                return;
            }
        }
        if (verdict == "unsat") {
            record.obligation.status = "proved";
            record.status = "full";
            record.reason.clear();
            return;
        }
        if (verdict == "sat") {
            record.obligation.status = "refuted";
            record.obligation.witness = answer.string();
            record.reason = "symeval: obligation refuted";
            return;
        }
        record.reason = "symeval: cvc5 returned " +
            (verdict.empty() ? "no result" : verdict);
    }

private:
    const Request& request;
    const Options& options;
};

Record evaluate(const Cone& cone, const Request& request, const Options& options) {
    auto record = baseRecord(request, cone);
    if (cone.sequential) {
        record.reason = "symeval: sequential cone";
        return record;
    }
    if (cone.cells > options.coneCap) {
        record.reason = "symeval: cone over cap";
        return record;
    }
    profile::Measure evaluationTimer("legacy.cone-evaluate");
    const auto result = ConeEvaluator(request).evaluate(cone);
    evaluationTimer.stop();
    if (!result.complete) {
        record.status = "partial";
        record.reason = result.reason;
        return record;
    }
    record.mappings = result.mappings;
    ObligationChecker(request, options).check(record, result);
    return record;
}

std::string baseName(const std::string& name) {
    const auto dot = name.rfind('.');
    return dot == std::string::npos ? name : name.substr(dot + 1);
}

struct Endpoint {
    irep_idt identifier;
    std::string name;
    std::size_t width = 0;
};

std::optional<Endpoint> endpoint(const transition_systemt& system,
                                 const std::string& module, bool input) {
    const auto prefix = module + '.';
    for (const auto& identifier : system.symbol_table.sorted_symbol_names()) {
        const auto& symbol = system.symbol_table.lookup_ref(identifier);
        const auto shown = display(identifier);
        if (shown.compare(0, prefix.size(), prefix) != 0) continue;
        if (shown.find('.', prefix.size()) != std::string::npos) continue;
        if ((input && !symbol.is_input) || (!input && !symbol.is_output))
            continue;
        const auto width = widthOf(symbol.type);
        if (width == 0) continue;
        return Endpoint{identifier, baseName(shown), width};
    }
    return std::nullopt;
}

std::optional<BitRange> rangeFrom(const std::smatch& match,
                                  std::size_t highIndex,
                                  std::size_t lowIndex) {
    if (!match[highIndex].matched) return std::nullopt;
    const auto high = static_cast<std::size_t>(std::stoul(match[highIndex].str()));
    const auto low = static_cast<std::size_t>(std::stoul(match[lowIndex].str()));
    if (high < low) throw std::runtime_error("symeval constraints need hi:lo");
    return BitRange{high, low};
}

void writeRange(std::ostream& out, const BitRange& range) {
    out << '[' << range.high << ',' << range.low << ']';
}

void writeMapping(std::ostream& out, const Mapping& mapping) {
    out << "{\"invertible\":" << (mapping.invertible ? "true" : "false")
        << ",\"kind\":\"" << jsonEscape(mapping.kind)
        << "\",\"src_bits\":";
    writeRange(out, mapping.source);
    out << ",\"tgt_bits\":";
    writeRange(out, mapping.target);
    out << '}';
}

}  // namespace

Record evaluateEdge(const transition_systemt& system, const transport::InstanceEdge& edge,
                    const Request& request, const Options& options) {
    profile::Measure extraction("legacy.cone-extract");
    const auto cone = ConeExtractor(system).fromEdge(edge, request);
    extraction.stop();
    return evaluate(cone, request, options);
}

Record standalone(const transition_systemt& system, const std::string& module,
                  const StandaloneConstraint& constraint, const Options& options) {
    const auto input = endpoint(system, module, true);
    const auto output = endpoint(system, module, false);
    if (!input.has_value() || !output.has_value()) {
        Request missing;
        missing.module = module;
        missing.sourceProperty = "standalone:" + module;
        missing.sourceText = constraint.sourceText;
        missing.targetText = constraint.targetText;
        auto record = baseRecord(missing, Cone{});
        record.reason = "symeval: standalone cone needs one simple input and output";
        return record;
    }
    Request request;
    request.sourceProperty = "standalone:" + module;
    request.module = module;
    request.x = input->name;
    request.y = output->name;
    request.coneInput = input->identifier;
    request.coneOutput = output->identifier;
    request.inputWidth = input->width;
    request.outputWidth = output->width;
    request.sourceText = constraint.sourceText.empty() ? input->name
                                                        : constraint.sourceText;
    request.targetText = constraint.targetText.empty() ? output->name
                                                        : constraint.targetText;
    request.sourceRange = constraint.sourceRange;
    request.expectedTargetRange = constraint.expectedTargetRange;
    request.falseTarget = constraint.falseTarget;
    if ((!constraint.sourceName.empty() &&
         constraint.sourceName != input->name) ||
        (!constraint.targetName.empty() &&
         constraint.targetName != output->name)) {
        auto record = baseRecord(request, Cone{});
        record.reason = "symeval: constraint names do not match decoder ports";
        return record;
    }
    return evaluate(ConeExtractor(system).standalone(input->identifier,
                                                      output->identifier, module),
                    request, options);
}

std::vector<StandaloneConstraint> readConstraints(
    const std::filesystem::path& path) {
    if (path.empty()) return {StandaloneConstraint{}};
    std::ifstream file(path);
    if (!file) throw std::runtime_error("cannot read symeval constraints " +
                                        path.string());
    const std::regex relation(
        R"(^\s*([A-Za-z_]\w*)(?:\[(\d+):(\d+)\])?\s*->\s*(false|([A-Za-z_]\w*)(?:\[(\d+):(\d+)\])?)\s*$)");
    const std::regex field(R"(([A-Za-z_]\w*)\[(\d+):(\d+)\])");
    std::vector<StandaloneConstraint> result;
    std::string line;
    while (std::getline(file, line)) {
        const auto clean = trim(line);
        if (clean.empty() || clean[0] == '#') continue;
        const auto arrow = clean.find("=>");
        if (arrow != std::string::npos) {
            const auto source = trim(clean.substr(0, arrow));
            const auto target = trim(clean.substr(arrow + 2));
            std::smatch sourceField, targetField;
            if (!std::regex_search(source, sourceField, field) ||
                !std::regex_search(target, targetField, field))
                throw std::runtime_error(
                    "predicate constraint needs one source and target bit range");
            StandaloneConstraint constraint;
            constraint.sourceName = sourceField[1].str();
            constraint.targetName = targetField[1].str();
            constraint.sourceText = source;
            constraint.targetText = target;
            constraint.sourceRange = BitRange{
                static_cast<std::size_t>(std::stoul(sourceField[2].str())),
                static_cast<std::size_t>(std::stoul(sourceField[3].str()))};
            constraint.expectedTargetRange = BitRange{
                static_cast<std::size_t>(std::stoul(targetField[2].str())),
                static_cast<std::size_t>(std::stoul(targetField[3].str()))};
            if (constraint.sourceRange->high < constraint.sourceRange->low ||
                constraint.expectedTargetRange->high <
                    constraint.expectedTargetRange->low)
                throw std::runtime_error("symeval constraints need hi:lo");
            result.push_back(std::move(constraint));
            continue;
        }
        std::smatch match;
        if (!std::regex_match(clean, match, relation))
            throw std::runtime_error("invalid symeval constraint `" + clean + "'");
        StandaloneConstraint constraint;
        constraint.sourceName = match[1].str();
        constraint.sourceText = match[1].str() +
            (match[2].matched ? "[" + match[2].str() + ":" + match[3].str() + "]"
                              : "");
        constraint.sourceRange = match[2].matched
            ? rangeFrom(match, 2, 3)
            : std::nullopt;
        constraint.targetText = match[4].str();
        constraint.falseTarget = match[4].str() == "false";
        if (!constraint.falseTarget) {
            constraint.targetName = match[5].str();
            constraint.targetText = match[5].str() +
                (match[6].matched ? "[" + match[6].str() + ":" + match[7].str() + "]"
                                  : "");
            constraint.expectedTargetRange = match[6].matched
                ? rangeFrom(match, 6, 7)
                : std::nullopt;
        }
        result.push_back(std::move(constraint));
    }
    if (result.empty()) throw std::runtime_error("symeval constraints are empty");
    return result;
}

// Schema /2 adds the settled source predicate that licenses each symeval
// edge. Its verdict and tier are populated by the discharge pass.
std::string writeRecords(const std::vector<Record>& records) {
    std::ostringstream out;
    out << "[\n";
    for (std::size_t i = 0; i < records.size(); i++) {
        const auto& record = records[i];
        out << "  {\n"
            << "    \"antecedent\": {\"instance\": ";
        if (record.antecedent.instance.empty()) out << "null";
        else out << "\"" << jsonEscape(record.antecedent.instance) << "\"";
        out << ", \"property\": \"" << jsonEscape(record.antecedent.property)
            << "\", \"role\": \"" << jsonEscape(record.antecedent.role)
            << "\", \"status\": \"" << jsonEscape(record.antecedent.status)
            << "\", \"tier\": \"" << jsonEscape(record.antecedent.tier)
            << "\"},\n"
            << "    \"cone\": {\"cells\": " << record.cells
            << ", \"kind\": \"" << jsonEscape(record.coneKind)
            << "\", \"sha256\": \"" << jsonEscape(record.coneSha256)
            << "\"},\n"
            << "    \"id\": \"" << jsonEscape(record.id) << "\",\n"
            << "    \"instance\": ";
        if (record.instance.empty()) out << "null";
        else out << "\"" << jsonEscape(record.instance) << "\"";
        out << ",\n    \"mapping\": [";
        for (std::size_t m = 0; m < record.mappings.size(); m++) {
            if (m != 0) out << ", ";
            writeMapping(out, record.mappings[m]);
        }
        out << "],\n"
            << "    \"module\": \"" << jsonEscape(record.module) << "\",\n"
            << "    \"obligation\": {\"engine\": \""
            << jsonEscape(record.obligation.engine) << "\", \"status\": \""
            << jsonEscape(record.obligation.status) << "\", \"time_s\": "
            << std::fixed << std::setprecision(1) << record.obligation.timeSeconds
            << ", \"witness\": ";
        if (record.obligation.witness.empty()) out << "null";
        else out << "\"" << jsonEscape(record.obligation.witness) << "\"";
        out << "},\n"
            << "    \"reason\": \"" << jsonEscape(record.reason) << "\",\n"
            << "    \"schema\": \"" << jsonEscape(record.schema) << "\",\n"
            << "    \"source_property\": \""
            << jsonEscape(record.sourceProperty) << "\",\n"
            << "    \"source_text\": \"" << jsonEscape(record.sourceText)
            << "\",\n"
            << "    \"status\": \"" << jsonEscape(record.status) << "\",\n"
            << "    \"strengthened\": [";
        for (std::size_t s = 0; s < record.strengthened.size(); s++) {
            if (s != 0) out << ", ";
            out << "\"" << jsonEscape(record.strengthened[s]) << "\"";
        }
        out << "],\n"
            << "    \"target_text\": \"" << jsonEscape(record.targetText)
            << "\",\n"
            << "    \"x\": [";
        for (std::size_t x = 0; x < record.x.size(); x++) {
            if (x != 0) out << ", ";
            out << "\"" << jsonEscape(record.x[x]) << "\"";
        }
        out << "],\n    \"y\": [";
        for (std::size_t y = 0; y < record.y.size(); y++) {
            if (y != 0) out << ", ";
            out << "\"" << jsonEscape(record.y[y]) << "\"";
        }
        out << "]";
        if (!record.fieldEvidence.empty())
            out << ",\n    \"field\": " << record.fieldEvidence;
        out << "\n  }" << (i + 1 == records.size() ? "\n" : ",\n");
    }
    out << "]\n";
    return out.str();
}

std::string evidenceDigest(const std::string& text) { return sha256(text); }

}  // namespace symbolic
}  // namespace veval
