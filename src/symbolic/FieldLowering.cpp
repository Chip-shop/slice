#include "FieldLowering.h"
#include "../util/AtomicOutput.h"
#include "../profile/GenerationProfile.h"

#include "../frontend/ElaboratedDesign.h"
#include "../transport/ModuleSpec.h"
#include "../transport/PackedBits.h"

#include <cstdint>
#include <ebmc/transition_system.h>
#include <verilog/verilog_preprocessor.h>
#include <util/message.h>
#include <json/json_parser.h>
#include <list>
#include <solvers/smt2/smt2_conv.h>
#include <util/arith_tools.h>
#include <util/bitvector_expr.h>
#include <util/bitvector_types.h>
#include <util/json.h>
#include <util/json_irep.h>
#include <util/mathematical_types.h>
#include <util/namespace.h>
#include <util/replace_expr.h>
#include <util/std_expr.h>
#include <util/simplify_expr.h>

#include <algorithm>
#include <chrono>
#include <cstdlib>
#include <deque>
#include <fstream>
#include <functional>
#include <map>
#include <optional>
#include <regex>
#include <set>
#include <sstream>
#include <unistd.h>

namespace veval {
namespace symbolic {
namespace {
using transport::InstanceEdge;
using transport::PortBinding;
using transport::Transport;

std::size_t width(const typet& t) {
    if (t.id() == ID_bool) return 1;
    return can_cast_type<bitvector_typet>(t)
        ? to_bitvector_type(t).get_width() : 0;
}
std::string shown(const irep_idt& name) {
    return frontend::displayName(id2string(name));
}
std::string dump(const irept& e) {
    std::ostringstream out;
    out << json_irept(false).convert_from_irep(e);
    return out.str();
}
std::string json(const jsont& j) {
    std::ostringstream out;
    j.output(out);
    return out.str();
}
Record::ProductProjection productProjection(const json_objectt& field,
                                             const std::string& evidence) {
    json_objectt values;
    for (const auto* key : {"target_parameters", "target_interface", "frontend_identity_sha256"})
        values[key] = field[key];
    return {values, evidenceDigest(evidence), evidenceDigest(json(values))};
}
const jsont& checkedProductProjection(const Record& record) {
    if (!record.productProjection)
        throw std::runtime_error("missing generated field product projection: " + record.id);
    const auto& projected = *record.productProjection;
    profile::Measure hashing("logs.field-projection-hash");
    if (projected.fieldSha256 != evidenceDigest(record.fieldEvidence) ||
        projected.projectionSha256 != evidenceDigest(json(projected.values)))
        throw std::runtime_error("stale generated field product projection: " + record.id);
    hashing.stop();
    const auto& values = projected.values;
    const auto& identity = values["frontend_identity_sha256"];
    if (!values.is_object() || !values["target_parameters"].is_array() ||
        !values["target_interface"].is_array() || !identity.is_string() ||
        identity.value.size() != 64 ||
        identity.value.find_first_not_of("0123456789abcdef") != std::string::npos)
        throw std::runtime_error("invalid generated field product projection types: " + record.id);
    return values;
}
std::string base(const irep_idt& name) {
    auto text = shown(name);
    return text.substr(text.rfind('.') + 1);
}
std::string quote(const std::string& s) {
    std::string result = "'";
    for (char c : s) result += c == '\'' ? "'\\''" : std::string(1, c);
    return result + "'";
}
void conjuncts(const exprt& e, std::vector<exprt>& out) {
    if (e.id() == ID_and)
        for (const auto& op : e.operands()) conjuncts(op, out);
    else out.push_back(e);
}

// A bit origin is explanatory candidate data, never an assumed equality.
struct Bit {
    irep_idt symbol;
    std::size_t index = 0;
};
using Bits = std::vector<std::optional<Bit>>;
struct Projection {
    std::set<std::size_t> equations;
    std::set<irep_idt> active;
    std::size_t visited = 0;
    bool complete = true;
};

std::string maskComments(const std::string& file);

// Construct once per design snapshot. Only original invar conjuncts are read.
class Relations {
public:
    const transition_systemt& system;
    std::vector<exprt> equations;
    json_arrayt frontendInputs;
    json_objectt frontendConfiguration;
    bool inputIdentityComplete = true;
    std::map<irep_idt, std::size_t> definitions;
    std::map<irep_idt, std::vector<std::pair<irep_idt, std::size_t>>> ties;
    std::map<irep_idt, std::size_t> tieComponents;
    struct BoundaryContext {
        std::set<irep_idt> stops;
        std::set<std::size_t> components;
    };
    explicit Relations(const transition_systemt& s, const Options& options) : system(s) {
        profile::Phase phase("field.index");
        frontendConfiguration["top"] = json_stringt(options.top);
        frontendConfiguration["system_verilog"] = jsont::json_boolean(options.systemVerilog);
        json_arrayt includes, defines;
        for (const auto& path : options.includePaths)
            includes.push_back(json_stringt(std::filesystem::absolute(path).lexically_normal().string()));
        for (const auto& define : options.defines) defines.push_back(json_stringt(define));
        frontendConfiguration["include_paths"] = includes;
        frontendConfiguration["defines"] = defines;
        std::set<std::filesystem::path> paths;
        for (const auto& path : options.inputFiles)
            paths.insert(std::filesystem::absolute(path).lexically_normal());
        for (const auto& item : s.symbol_table.symbols) {
            const auto path = id2string(item.second.location.get_file());
            if (!path.empty() && std::filesystem::is_regular_file(path))
                paths.insert(std::filesystem::absolute(path).lexically_normal());
        }
        std::function<void(const exprt&)> inputLocations = [&](const exprt& expression) {
            const auto path = id2string(expression.source_location().get_file());
            if (!path.empty() && std::filesystem::is_regular_file(path))
                paths.insert(std::filesystem::absolute(path).lexically_normal());
            for (const auto& op : expression.operands()) inputLocations(op);
        };
        inputLocations(s.trans_expr.invar());
        profile::Measure preprocessingTimer("field.index-preprocessing");
        // Replay the SAME vendor preprocessor, including active macro/include
        // decisions. Its emitted line directives name every opened include,
        // including headers which contribute only macros and no typed symbol.
        json_arrayt fileOrder, preprocessing;
        const std::list<std::string> search(options.includePaths.begin(), options.includePaths.end());
        const std::list<std::string> macros(options.defines.begin(), options.defines.end());
        null_message_handlert messages;
        verilog_preprocessort::new_compilation_unit();
        try {
            const std::regex line("(?:^|\\n)`line [0-9]+ \"([^\"]+)\" [0-9]+");
            for (const auto& input : options.inputFiles) {
                const auto absolute = std::filesystem::absolute(input).lexically_normal();
                fileOrder.push_back(json_stringt(absolute.string()));
                std::ifstream source(input);
                if (!source) { inputIdentityComplete = false; break; }
                std::ostringstream expanded;
                verilog_preprocessort pp(source, expanded, messages, input, search, macros);
                pp.preprocessor();
                const auto text = expanded.str();
                for (std::sregex_iterator it(text.begin(), text.end(), line), end; it != end; ++it) {
                    const auto path = std::filesystem::absolute((*it)[1].str()).lexically_normal();
                    if (!std::filesystem::is_regular_file(path)) inputIdentityComplete = false;
                    else paths.insert(path);
                }
                json_objectt stream;
                stream["file"] = json_stringt(absolute.string());
                stream["sha256"] = json_stringt(evidenceDigest(text));
                // Every field uses the same frontend inputs. Store the expanded
                // bytes once, not once per field in both JSON and SQLite.
                auto directory = options.evidenceDirectory;
                if (directory.empty())
                    directory = std::filesystem::temp_directory_path() /
                        ("veval-symeval-obligations-" + std::to_string(::getpid()));
                directory = std::filesystem::absolute(directory / "frontend-inputs").lexically_normal();
                std::filesystem::create_directories(directory);
                const auto saved = directory / ("input-" + std::to_string(preprocessing.size()) + ".sv");
                util::writeAtomic(saved.string(), [&](std::ostream& out) { out << text; });
                stream["expanded_text_ref"] = json_stringt(saved.string());
                preprocessing.push_back(stream);
            }
        } catch (...) { inputIdentityComplete = false; }
        verilog_preprocessort::new_compilation_unit();
        preprocessingTimer.stop();
        frontendConfiguration["file_order"] = fileOrder;
        frontendConfiguration["preprocessor"] = json_stringt("verilog_preprocessort, same ordered inputs/include paths/defines; opened-file line directives");
        frontendConfiguration["expanded_inputs"] = preprocessing;
        for (const auto& path : paths) {
            std::ifstream in(path, std::ios::binary);
            if (!in) { inputIdentityComplete = false; continue; }
            const std::string bytes((std::istreambuf_iterator<char>(in)), {});
            json_objectt input;
            input["path"] = json_stringt(path.string());
            input["sha256"] = json_stringt(evidenceDigest(bytes));
            frontendInputs.push_back(input);
        }
        profile::Measure relationIndex("field.index-relations");
        conjuncts(s.trans_expr.invar(), equations);
        for (std::size_t i = 0; i < equations.size(); ++i) {
            const auto& e = equations[i];
            if (e.id() != ID_equal || e.operands().size() != 2) continue;
            const auto& left = e.operands()[0];
            const auto& right = e.operands()[1];
            if (left.id() != ID_symbol) continue;
            const auto id = to_symbol_expr(left).get_identifier();
            const auto* s = system.symbol_table.lookup(id);
            if (!s || s->is_property || s->is_state_var) continue;
            definitions.emplace(id, i);
            if (right.id() == ID_symbol && width(left.type()) == width(right.type())) {
                const auto other = to_symbol_expr(right).get_identifier();
                ties[id].push_back({other, i});
                ties[other].push_back({id, i});
            }
        }
        // ties is the original equal-width bidirectional whole-symbol graph.
        // Build all its components once; only a proven negative is used.
        profile::Measure componentTimer("field.index-tie-components");
        std::size_t component = 0;
        for (const auto& entry : ties) {
            if (tieComponents.count(entry.first)) continue;
            std::deque<irep_idt> pending{entry.first};
            tieComponents.emplace(entry.first, component);
            while (!pending.empty()) {
                const auto id = pending.front(); pending.pop_front();
                const auto adjacent = ties.find(id);
                if (adjacent == ties.end()) continue;
                for (const auto& next : adjacent->second)
                    if (tieComponents.emplace(next.first, component).second)
                        pending.push_back(next.first);
            }
            ++component;
        }
        profile::count("field.tie-components", component);
        profile::count("field.tie-component-nodes", tieComponents.size());
    }
    BoundaryContext boundaryContext(const std::set<irep_idt>& stops) const {
        BoundaryContext context{stops, {}};
        for (const auto& stop : stops) {
            const auto found = tieComponents.find(stop);
            if (found != tieComponents.end()) context.components.insert(found->second);
        }
        return context;
    }
    std::optional<irep_idt> boundary(
        const irep_idt& start, const std::set<irep_idt>& stops,
        Projection& p) const {
        return boundary(start, boundaryContext(stops), p);
    }
    std::optional<irep_idt> boundary(
        const irep_idt& start, const BoundaryContext& context,
        Projection& p) const {
        profile::Measure boundaryTimer("field.boundary-search");
        // An isolated start still matches itself. Any possible component
        // intersection follows the original BFS, including first-found order.
        if (!context.stops.count(start)) {
            const auto component = tieComponents.find(start);
            if (component == tieComponents.end() ||
                    !context.components.count(component->second)) {
                profile::count("field.boundary-negative-component");
                return {};
            }
        }
        std::uint64_t popped = 0;
        std::deque<irep_idt> todo{start};
        std::map<irep_idt, std::pair<irep_idt, std::size_t>> parents;
        std::set<irep_idt> seen{start};
        while (!todo.empty()) {
            const auto id = todo.front(); todo.pop_front();
            ++popped;
            if (context.stops.count(id)) {
                auto at = id;
                while (at != start) {
                    const auto& parent = parents.at(at);
                    p.equations.insert(parent.second); at = parent.first;
                }
                profile::count("field.boundary-popped", popped);
                return id;
            }
            const auto found = ties.find(id);
            if (found == ties.end()) continue;
            for (const auto& next : found->second)
                if (seen.insert(next.first).second) {
                    parents.emplace(next.first, std::make_pair(id, next.second));
                    todo.push_back(next.first);
                }
        }
        profile::count("field.boundary-popped", popped);
        return {};
    }
    Bits expand(const exprt& e, const BoundaryContext& stops,
                Projection& p, std::size_t cap) const {
        const auto w = width(e.type());
        if (!w || w > cap || ++p.visited > cap) {
            p.complete = false; return {};
        }
        Bits unknown(w);
        if (e.id() == ID_symbol) {
            const auto id = to_symbol_expr(e).get_identifier();
            if (auto stopped = boundary(id, stops, p)) {
                for (std::size_t b = 0; b < w; ++b) unknown[b] = Bit{*stopped, b};
                return unknown;
            }
            const auto found = definitions.find(id);
            if (found == definitions.end() || !p.active.insert(id).second)
                return unknown;
            p.equations.insert(found->second);
            namespacet ns(system.symbol_table);
            auto result = expand(simplify_expr(equations[found->second].operands()[1], ns), stops, p, cap);
            p.active.erase(id);
            return result;
        }
        if (e.id() == ID_typecast) {
            const auto& source = e.operands()[0];
            auto result = expand(source, stops, p, cap);
            if (result.empty()) return unknown;
            const auto fill = source.type().id() == ID_signedbv
                ? result.back() : std::optional<Bit>{};
            result.resize(w, fill);
            return result;
        }
        if (e.id() == ID_extractbits || e.id() == ID_extractbit) {
            const auto n = numeric_cast<mp_integer>(e.operands()[1]);
            if (!n || *n < 0) return unknown;
            const auto from = numeric_cast_v<std::size_t>(*n);
            auto source = expand(e.operands()[0], stops, p, cap);
            if (from + w > source.size()) return unknown;
            return Bits(source.begin() + from, source.begin() + from + w);
        }
        if (e.id() == ID_lshr || e.id() == ID_shl) {
            const auto amount = numeric_cast<mp_integer>(e.operands()[1]);
            if (!amount || *amount < 0 || *amount >= w) return unknown;
            const auto shift = numeric_cast_v<std::size_t>(*amount);
            auto source = expand(e.operands()[0], stops, p, cap);
            if (source.size() != w) return unknown;
            for (std::size_t b = 0; b < w; ++b) {
                if (e.id() == ID_lshr && b + shift < w) unknown[b] = source[b + shift];
                if (e.id() == ID_shl && b >= shift) unknown[b] = source[b - shift];
            }
            return unknown;
        }
        if (e.id() == ID_concatenation) {
            Bits result;
            for (auto it = e.operands().rbegin(); it != e.operands().rend(); ++it) {
                auto member = expand(*it, stops, p, cap);
                result.insert(result.end(), member.begin(), member.end());
            }
            return result.size() == w ? result : unknown;
        }
        // Independent or computed bits outside the selected readset need no
        // guessed origin. The original equation still goes into the query.
        return unknown;
    }
};

struct Location {
    symbol_exprt port;
    std::size_t bit;
};
using Layout = std::map<irep_idt, std::map<std::size_t, Location>>;
using Readset = std::map<irep_idt, std::set<std::size_t>>;
// Fixed indexed selects can survive frontend lowering as extract(lshr(x,k),0).
// Normalize only the accessed physical bits, with a known nonnegative shift.
exprt fixedReads(exprt e) {
    for (auto& op : e.operands()) op = fixedReads(std::move(op));
    if ((e.id() == ID_extractbits || e.id() == ID_extractbit) &&
        e.operands()[0].id() == ID_lshr) {
        const auto& shift = e.operands()[0];
        const auto amount = numeric_cast<mp_integer>(shift.operands()[1]);
        const auto low = numeric_cast<mp_integer>(e.operands()[1]);
        if (amount && low && *amount >= 0 && *low >= 0 &&
            *amount + *low + width(e.type()) <= width(shift.operands()[0].type())) {
            e.operands()[1] = from_integer(*amount + *low, e.operands()[1].type());
            e.operands()[0] = shift.operands()[0];
        }
    }
    return e;
}

void reads(const exprt& e, const std::set<irep_idt>& data, Readset& out) {
    if (e.id() == ID_typecast && can_cast_type<bitvector_typet>(e.type()) &&
        width(e.type()) < width(e.operands()[0].type())) {
        const auto& op = e.operands()[0];
        if (op.id() == ID_symbol && data.count(to_symbol_expr(op).get_identifier())) {
            for (std::size_t b = 0; b < width(e.type()); ++b)
                out[to_symbol_expr(op).get_identifier()].insert(b);
            return;
        }
    }
    if ((e.id() == ID_extractbit || e.id() == ID_extractbits) &&
        e.operands()[0].id() == ID_symbol &&
        data.count(to_symbol_expr(e.operands()[0]).get_identifier())) {
        const auto n = numeric_cast<mp_integer>(e.operands()[1]);
        if (n && *n >= 0) {
            const auto id = to_symbol_expr(e.operands()[0]).get_identifier();
            const auto from = numeric_cast_v<std::size_t>(*n);
            for (std::size_t b = 0; b < width(e.type()); ++b) out[id].insert(from + b);
            return;
        }
    }
    if (e.id() == ID_symbol && data.count(to_symbol_expr(e).get_identifier())) {
        for (std::size_t b = 0; b < width(e.type()); ++b)
            out[to_symbol_expr(e).get_identifier()].insert(b);
        return;
    }
    for (const auto& op : e.operands()) reads(op, data, out);
}

bool rewrite(exprt& e, const Layout& layout) {
    if (e.id() == ID_typecast && can_cast_type<bitvector_typet>(e.type()) &&
        width(e.type()) < width(e.operands()[0].type()) &&
        e.operands()[0].id() == ID_symbol &&
        layout.count(to_symbol_expr(e.operands()[0]).get_identifier())) {
        exprt low = extractbits_exprt{e.operands()[0],
            from_integer(0, integer_typet{}), unsignedbv_typet{width(e.type())}};
        if (!rewrite(low, layout)) return false;
        e = typecast_exprt{low, e.type()};
        return true;
    }
    const exprt* source = &e;
    std::size_t first = 0, count = width(e.type());
    if (e.id() == ID_extractbits || e.id() == ID_extractbit) {
        source = &e.operands()[0];
        const auto n = numeric_cast<mp_integer>(e.operands()[1]);
        if (!n || *n < 0) return false;
        first = numeric_cast_v<std::size_t>(*n);
    }
    if (source->id() == ID_symbol &&
        layout.count(to_symbol_expr(*source).get_identifier())) {
        const auto& selected = layout.at(to_symbol_expr(*source).get_identifier());
        if (e.id() == ID_symbol && count == 1 && selected.count(0) &&
            selected.at(0).port.type() == e.type()) { e = selected.at(0).port; return true; }
        std::vector<transport::SelectedBit> bits;
        for (std::size_t b = first; b < first + count; ++b) {
            const auto found = selected.find(b);
            if (found == selected.end()) return false;
            bits.push_back({found->second.port, mp_integer(found->second.bit)});
        }
        auto pieces = transport::packedSlices(bits, integer_typet{}, false);
        if (pieces.empty()) return false;
        exprt result = pieces.size() == 1 ? pieces[0]
            : concatenation_exprt{std::move(pieces), unsignedbv_typet{count}};
        if (e.type().id() == ID_bool)
            result = extractbit_exprt{result, from_integer(0, integer_typet{})};
        else if (result.type() != e.type()) result = typecast_exprt{result, e.type()};
        e = std::move(result); return true;
    }
    for (auto& op : e.operands()) if (!rewrite(op, layout)) return false;
    return true;
}

exprt bare(exprt e, const std::string& instance) {
    if (e.id() == ID_symbol) {
        const auto name = shown(to_symbol_expr(e).get_identifier());
        if (name.compare(0, instance.size() + 1, instance + ".") == 0)
            return symbol_exprt{base(to_symbol_expr(e).get_identifier()), e.type()};
    }
    for (auto& op : e.operands()) op = bare(op, instance);
    return e;
}

bool temporal(const exprt& e) {
    const auto id = id2string(e.id());
    if (id.compare(0, 4, "sva_") == 0 || id.compare(0, 4, "LTL_") == 0) return true;
    for (const auto& op : e.operands()) if (temporal(op)) return true;
    return false;
}
struct Atom { std::string path, role; exprt expression; };
void atoms(const exprt& e, const std::string& path, const std::string& role,
           std::vector<Atom>& into) {
    if (!temporal(e) && e.type().id() == ID_bool) {
        into.push_back({path, role, e}); return;
    }
    for (std::size_t i = 0; i < e.operands().size(); ++i) {
        if (e.operands()[i].type().id() == ID_integer) continue;
        atoms(e.operands()[i], path + "/" + std::to_string(i),
              e.id() == ID_sva_disable_iff && i == 0 ? "abort" : role, into);
    }
}
exprt collapseAlways(exprt e, std::size_t* count = nullptr) {
    for (auto& op : e.operands()) op = collapseAlways(std::move(op), count);
    // Clocked assertions add an outer G while a printed normalized body
    // already contains G. G(G(P)) equals G(P); no delay/abort is removed.
    while (e.id() == ID_sva_always && e.operands().size() == 1 &&
           e.operands()[0].id() == ID_sva_always)
        { e = e.operands()[0]; if (count) ++*count; }
    return e;
}
std::string skeleton(const exprt& e) {
    if (!temporal(e) && e.type().id() == ID_bool) return "AP";
    if (e.type().id() == ID_integer) return id2string(e.get(ID_value));
    std::string out = id2string(e.id()) + "(";
    for (const auto& op : e.operands()) out += skeleton(op) + ",";
    return out + ")";
}

class Converter : public smt2_convt {
public:
    using smt2_convt::smt2_convt;
    void finish() { write_footer(); }
};
void requireSingleFrame(const exprt& expression) {
    const auto id = id2string(expression.id());
    // The correspondence query reads only combinational invar equations.
    // A sampled value is not a current-state input: erasing $past or treating
    // it as its operand could certify a false correspondence. The vendor
    // converter aborts (rather than throwing) on this IR, so reject it before
    // entering the converter and leave the source at its supported landing.
    if (expression.id() == ID_verilog_past ||
        id.compare(0, 4, "sva_") == 0 || id.compare(0, 4, "LTL_") == 0)
        throw std::domain_error("single-frame field query does not encode " + id);
    for (const auto& operand : expression.operands()) requireSingleFrame(operand);
}
json_objectt query(const transition_systemt& system, const std::vector<exprt>& r,
                   const std::optional<exprt>& violation,
                   const std::filesystem::path& dir, const std::string& name,
                   const Options& options) {
    json_objectt result;
    const auto smt = dir / (name + ".smt2");
    const auto answer = dir / (name + ".result.txt");
    profile::count("field.queries");
    const auto started = std::chrono::steady_clock::now();
    try {
        for (const auto& equation : r) requireSingleFrame(equation);
        if (violation) requireSingleFrame(*violation);
        profile::Measure encode("field.query-encode");
        std::ofstream out(smt);
        namespacet ns(system.symbol_table);
        Converter converter(ns, "veval typed field", name, "QF_BV",
                            smt2_convt::solvert::CVC5, out);
        for (const auto& equation : r) converter.set_to(simplify_expr(equation, ns), true);
        if (violation) converter.set_to(simplify_expr(*violation, ns), true);
        converter.finish(); out.close();
        encode.stop();
        const auto milliseconds = static_cast<std::size_t>(
            std::max(1.0, options.timeoutSeconds) * 1000.0);
        const auto command = "cvc5 --lang smt2 --produce-models --tlimit=" +
            std::to_string(milliseconds) + " " + quote(smt.string()) +
            " > " + quote(answer.string()) + " 2>&1";
        profile::Measure solver("field.query-solver");
        const auto exit = std::system(command.c_str());
        solver.stop();
        std::ifstream in(answer);
        std::string text((std::istreambuf_iterator<char>(in)), {});
        const auto verdict = text.compare(0, 6, "unsat\n") == 0 ? "unsat"
            : text.compare(0, 4, "sat\n") == 0 ? "sat"
            : text.compare(0, 7, "unknown") == 0 ? "unknown" : "error";
        result["status"] = json_stringt(verdict);
        result["exit"] = json_numbert(std::to_string(exit));
        result["answer"] = json_stringt(answer.string());
        result["answer_sha256"] = json_stringt(evidenceDigest(text));
    } catch (const std::domain_error& e) {
        result["status"] = json_stringt("unsupported");
        result["reason"] = json_stringt(e.what());
    } catch (const std::exception& e) {
        result["status"] = json_stringt("error");
        result["reason"] = json_stringt(e.what());
    }
    std::ifstream input(smt);
    const std::string content((std::istreambuf_iterator<char>(input)), {});
    result["smt2"] = json_stringt(smt.string());
    result["sha256"] = json_stringt(evidenceDigest(content));
    result["encoder"] = json_stringt("smt2_convt");
    result["timeout_s"] = json_numbert(std::to_string(options.timeoutSeconds));
    result["wall_s"] = json_numbert(std::to_string(
        std::chrono::duration<double>(std::chrono::steady_clock::now() - started).count()));
    return result;
}

// The frontend discards clocking events. Recover only the declared narrow
// single-clock source syntax, and independently relate its net using raw ties.
struct Sampling {
    symbol_exprt source, target;
    std::string text, file, fileHash;
    std::size_t begin, end, line;
};
std::string maskComments(const std::string& file) {
    std::string masked = file;
    enum { code, lineComment, blockComment, stringLiteral } state = code;
    for (std::size_t i = 0; i < file.size(); ++i) {
        if (state == code && i + 1 < file.size() && file[i] == '/' && file[i + 1] == '/') {
            state = lineComment; masked[i] = masked[i + 1] = ' '; ++i;
        } else if (state == code && i + 1 < file.size() && file[i] == '/' && file[i + 1] == '*') {
            state = blockComment; masked[i] = masked[i + 1] = ' '; ++i;
        } else if (state == blockComment && i + 1 < file.size() && file[i] == '*' && file[i + 1] == '/') {
            masked[i] = masked[i + 1] = ' '; ++i; state = code;
        } else if (state == lineComment && file[i] == '\n') state = code;
        else if (state == code && file[i] == '"') state = stringLiteral;
        else if (state == stringLiteral && file[i] == '"' && (i == 0 || file[i - 1] != '\\')) state = code;
        else if (state == lineComment || state == blockComment || state == stringLiteral) {
            if (file[i] != '\n') masked[i] = ' ';
        }
    }
    return masked;
}
std::optional<Sampling> sampling(const transition_systemt& system,
                                const automaton::Monitor& monitor,
                                const InstanceEdge& edge, const Relations& index,
                                Projection& projection, const std::string& clockPort,
                                std::string* failure = nullptr) {
    const auto refuse = [&](const std::string& reason) -> std::optional<Sampling> {
        if (failure) *failure = reason; return {};
    };
    profile::Measure samplingTimer("field.sampling");
    const symbolt* property = nullptr;
    for (const auto& entry : system.symbol_table.symbols)
        if (entry.second.is_property && shown(entry.first) == monitor.property) {
            property = &entry.second; break;
        }
    if (!property) return refuse("original scoped property declaration unavailable");
    const auto sourceFile = id2string(property->location.get_file());
    std::ifstream in(sourceFile);
    const std::string file((std::istreambuf_iterator<char>(in)), {});
    const auto masked = maskComments(file);
    const auto label = monitor.property.substr(monitor.property.rfind('.') + 1);
    if (!std::regex_match(label, std::regex("[a-zA-Z_][a-zA-Z_0-9]*"))) return refuse("unsupported source label syntax");
    const std::regex declaration("\\b" + label + "\\s*:\\s*(assert|assume)\\s+property\\s*\\(");
    std::size_t sourceLine = 0, sourceLastLine = 0;
    // Synthesis may put the property symbol at the module's end. Actual
    // original expression locations identify the source sentence instead.
    std::function<void(const exprt&)> locations = [&](const exprt& e) {
        const auto& location = e.source_location();
        if (id2string(location.get_file()) == sourceFile &&
            !location.get_line().empty()) {
            try {
                const auto line = std::stoull(id2string(location.get_line()));
                if (!sourceLine || line < sourceLine) sourceLine = line;
                sourceLastLine = std::max(sourceLastLine, static_cast<std::size_t>(line));
            } catch (const std::exception&) { }
        }
        for (const auto& op : e.operands()) locations(op);
    };
    locations(monitor.originalProperty);
    if (!sourceLine) return refuse("original expression source location unavailable");
    std::optional<std::pair<std::size_t, std::size_t>> located;
    std::string body;
    for (std::sregex_iterator it(masked.begin(), masked.end(), declaration), end; it != end; ++it) {
        const auto begin = static_cast<std::size_t>(it->position());
        const auto open = begin + it->length() - 1;
        std::size_t close = open + 1, depth = 1;
        for (; close < masked.size() && depth; ++close) {
            if (masked[close] == '(') ++depth;
            if (masked[close] == ')') --depth;
        }
        if (depth) continue;
        auto finish = close;
        while (finish < masked.size() && std::isspace(static_cast<unsigned char>(masked[finish]))) ++finish;
        if (finish == masked.size() || masked[finish] != ';') continue;
        const auto firstLine = 1 + std::count(masked.begin(), masked.begin() + begin, '\n');
        const auto lastLine = 1 + std::count(masked.begin(), masked.begin() + finish, '\n');
        if (sourceLine < static_cast<std::size_t>(firstLine) || sourceLastLine > static_cast<std::size_t>(lastLine)) continue;
        if (located) return refuse("ambiguous source statement span at original location");
        located = std::make_pair(begin, finish + 1);
        body = masked.substr(open + 1, close - open - 2);
    }
    if (!located) return refuse("source statement span could not be uniquely located");
    if (body.find('`') != std::string::npos) return refuse("source macro sampling/statement unsupported");
    const auto eventCount = std::count(body.begin(), body.end(), '@');
    if (eventCount != 1) return refuse(eventCount ? "nested/multiple source sampling unsupported" : "default/implicit source sampling unsupported");
    const std::regex event("^\\s*@\\s*\\(\\s*posedge\\s+([a-zA-Z_][a-zA-Z_0-9]*)\\s*\\)");
    std::smatch clock;
    if (!std::regex_search(body, clock, event)) return refuse("source event is not a single explicit posedge identifier");
    const auto sourceScope = monitor.property.substr(0, monitor.property.rfind('.'));
    const symbolt* source = nullptr;
    for (const auto& entry : system.symbol_table.symbols)
        if (shown(entry.first) == sourceScope + "." + clock[1].str()) source = &entry.second;
    if (!source) return refuse("source event identifier is not a declared scoped net");
    const auto writerClock = transport::productClockPort(edge, clockPort);
    for (const auto& binding : edge.bindings) {
        if (binding.isOutput || base(binding.port.get_identifier()) != writerClock) continue;
        if (!index.boundary(binding.port.get_identifier(), std::set<irep_idt>{source->name}, projection)) return refuse("original source clock has no whole tie to actual writer clock port");
        return Sampling{symbol_exprt{source->name, source->type}, binding.port,
                        file.substr(located->first, located->second - located->first),
                        sourceFile, evidenceDigest(file), located->first,
                        located->second, sourceLine};
    }
    return refuse("source or actual writer clock port declaration unavailable");
}

std::optional<automaton::Monitor> readback(
    const InstanceEdge& edge, const std::string& body,
    const symbol_exprt& clock, const std::filesystem::path& dir,
    const transition_systemt& original) {
    const auto source = dir / "printed-target.sv";
    std::ofstream out(source);
    out << "module veval_field_readback(";
    bool first = true;
    std::map<irep_idt, exprt> restore;
    std::set<irep_idt> declared;
    for (const auto& binding : edge.bindings) {
        const auto* symbol = original.symbol_table.lookup(binding.port.get_identifier());
        if (!symbol || (!symbol->is_input && !symbol->is_output) ||
            !declared.insert(binding.port.get_identifier()).second) continue;
        const auto name = base(binding.port.get_identifier());
        if (!first) out << ","; first = false;
        out << "input logic";
        if (binding.port.type().id() == ID_signedbv) out << " signed";
        const auto w = width(binding.port.type());
        if (w > 1) out << "[" << w - 1 << ":0]";
        out << " " << name;
        restore.emplace("Verilog::$root.veval_field_readback." + name, binding.port);
    }
    out << ");\nchecked_target: assert property (@(posedge "
        << base(clock.get_identifier()) << ") " << body << ");\nendmodule\n";
    out.close();
    frontend::ElaborateOptions options;
    options.files = {source.string()}; options.top = "veval_field_readback";
    auto design = frontend::ElaboratedDesign::elaborate(options);
    auto set = automaton::monitors(design.transitionSystem(), design.messageHandler());
    if (set.monitors.size() != 1) return {};
    auto result = automaton::substituteAtoms(set.monitors[0], restore);
    const auto raw = result.sourceProperty;
    std::ofstream(dir / "raw-printed.typed.json") << dump(raw);
    std::size_t collapses = 0;
    result.sourceProperty = collapseAlways(std::move(result.sourceProperty), &collapses);
    json_objectt normalization;
    normalization["rule"] = json_stringt("adjacent unbounded G(G(P)) = G(P), same recovered sample");
    normalization["count"] = json_numbert(std::to_string(collapses));
    normalization["before_sha256"] = json_stringt(evidenceDigest(dump(raw)));
    normalization["after_sha256"] = json_stringt(evidenceDigest(dump(result.sourceProperty)));
    std::ofstream(dir / "normalization.json") << json(normalization);
    return result;
}

std::optional<Record> lowerOne(
    const Relations& index, const automaton::Monitor& originalSource,
    const InstanceEdge& edge, std::vector<Transport>& transports,
    const Options& options) {
    profile::count("field.lower-one-calls");
    profile::Measure preparation("field.source-prep");
    auto source = originalSource;
    std::size_t sourceCollapses = 0;
    source.sourceProperty = collapseAlways(source.sourceProperty, &sourceCollapses);
    std::set<irep_idt> stops;
    for (const auto& atom : source.atomSymbols()) stops.insert(atom.get_identifier());
    if (stops.empty()) return {};
    Readset needed;
    namespacet sourceNs(index.system.symbol_table);
    reads(fixedReads(simplify_expr(source.sourceProperty, sourceNs)), stops, needed);
    reads(fixedReads(simplify_expr(source.originalProperty, sourceNs)), stops, needed);
    Projection projection;
    Layout layout;
    std::map<irep_idt, typet> sourceTypes;
    for (const auto& atom : source.atomSymbols()) sourceTypes.emplace(atom.get_identifier(), atom.type());
    preparation.stop();
    const auto boundaryScope = index.boundaryContext(stops);
    profile::Measure expansion("field.edge-expand");
    for (const auto& binding : edge.bindings) {
        const auto* declared = index.system.symbol_table.lookup(binding.port.get_identifier());
        if (!declared || (!declared->is_input && !declared->is_output)) continue;
        profile::count("field.expanded-ports");
        auto origins = index.expand(binding.port, boundaryScope, projection, options.coneCap);
        for (std::size_t bit = 0; bit < origins.size(); ++bit) {
            if (!origins[bit]) continue;
            const auto& origin = *origins[bit];
            auto& positions = layout[origin.symbol];
            auto found = positions.find(origin.index);
            // Deterministic duplication policy; no inverse/bijection claim.
            if (found == positions.end() ||
                std::make_pair(shown(binding.port.get_identifier()), bit) <
                std::make_pair(shown(found->second.port.get_identifier()), found->second.bit))
                positions.insert_or_assign(origin.index, Location{binding.port, bit});
        }
    }
    expansion.stop();
    profile::count("field.expansion-visited", projection.visited);
    // Ignore unrelated instances and ordinary direct bindings already handled
    // by transport. A candidate must carry some observation beyond reset.
    bool observation = false;
    for (const auto& read : needed)
        if (!transport::globalClockOrReset(shown(read.first)) && layout.count(read.first))
            for (auto bit : read.second) observation |= layout.at(read.first).count(bit) != 0;
    if (!observation) return {};
    Record record;
    record.schema = "consflow-symeval/3";
    record.sourceProperty = source.property;
    record.sourceText = source.sourceExpr;
    record.module = edge.module; record.instance = edge.instance;
    record.antecedent.property = source.property;
    record.antecedent.role = source.isAssumption ? "assume" : "assert";
    bool externalAuthored = source.isAssumption;
    for (const auto& atom : source.atomSymbols()) {
        const auto* declaration = index.system.symbol_table.lookup(atom.get_identifier());
        externalAuthored &= declaration && declaration->is_input && !declaration->is_output;
    }
    if (externalAuthored) record.antecedent.role = "authored-root-assume";
    profile::Measure owner("field.owner-scan");
    profile::count("field.owner-rows", transports.size());
    for (const auto& row : transports)
        if (row.property == source.property && row.result == transport::TransportResult::Full &&
            row.placed && !row.isAssumptionHere && edge.instance.compare(0, row.instance.size() + 1,
                                                          row.instance + ".") == 0 &&
            row.instance.size() > record.antecedent.instance.size())
            record.antecedent.instance = row.instance;
    owner.stop();
    record.id = "field:" + evidenceDigest(source.property + "\n" + edge.instance + "\n" + dump(source.sourceProperty));
    record.cells = projection.visited;
    record.reason = "field: incomplete readset or unsupported relation";
    for (const auto& read : needed) {
        record.x.push_back(shown(read.first));
        for (auto bit : read.second)
            if (!layout.count(read.first) || !layout.at(read.first).count(bit)) return record;
    }
    if (!projection.complete) { record.reason = "field: cone cap reached"; return record; }
    auto evaluated = source;
    for (exprt* expression : {&evaluated.init, &evaluated.trans,
                             &evaluated.errorSignal, &evaluated.livenessSignal,
                             &evaluated.sourceProperty, &evaluated.originalProperty})
        { *expression = fixedReads(simplify_expr(*expression, sourceNs));
          if (!rewrite(*expression, layout)) return record; }
    for (auto& abort : evaluated.abortAtoms) {
        exprt e = abort;
        if (!rewrite(e, layout)) return record;
        // The exact abort expression is carried above; symbols are used only
        // to classify its dependencies, so collect the resulting ports.
    }
    evaluated.abortAtoms.clear();
    for (const auto& atom : evaluated.atomSymbols())
        for (const auto& original : source.abortAtoms)
            if (layout.count(original.get_identifier()))
                for (const auto& bit : layout.at(original.get_identifier()))
                    if (bit.second.port.get_identifier() == atom.get_identifier())
                        evaluated.abortAtoms.push_back(atom);
    std::string samplingFailure;
    auto clock = sampling(index.system, source, edge, index, projection, options.clockPort, &samplingFailure);
    if (!clock) { record.reason = "field: " + samplingFailure; return record; }
    namespacet ns(index.system.symbol_table);
    const auto body = transport::renderProperty(bare(evaluated.sourceProperty, edge.instance),
        bare(evaluated.originalProperty, edge.instance), ns);
    if (!body) { record.reason = "field: target is not printable"; return record; }
    record.targetText = *body;
    auto directory = options.evidenceDirectory;
    // Per process, as in SymbolicEvaluator.cpp: a shared directory let
    // concurrent runs overwrite each other's obligations.
    if (directory.empty()) directory = std::filesystem::temp_directory_path() / ("veval-symeval-obligations-" + std::to_string(::getpid()));
    directory /= record.id;
    std::filesystem::create_directories(directory);
    std::optional<automaton::Monitor> printed;
    try { printed = readback(edge, *body, clock->target, directory, index.system); }
    catch (const std::exception& e) {
        record.reason = "field: actual target readback failed: " + std::string(e.what()); return record;
    }
    std::ofstream(directory / "candidate.typed.json") << dump(evaluated.sourceProperty);
    if (printed) std::ofstream(directory / "printed.typed.json") << dump(printed->sourceProperty);
    std::ofstream(directory / "skeletons.txt") << skeleton(source.sourceProperty) << "\n" << skeleton(evaluated.sourceProperty) << "\n" << (printed ? skeleton(printed->sourceProperty) : "missing") << "\n";
    if (!printed || skeleton(printed->sourceProperty) != skeleton(evaluated.sourceProperty) ||
        skeleton(source.sourceProperty) != skeleton(evaluated.sourceProperty)) {
        record.reason = "field: printed temporal/abort skeleton changed"; return record;
    }
    std::vector<Atom> sourceAtoms, candidateAtoms, printedAtoms;
    atoms(source.sourceProperty, "root", "data", sourceAtoms);
    atoms(evaluated.sourceProperty, "root", "data", candidateAtoms);
    atoms(printed->sourceProperty, "root", "data", printedAtoms);
    if (sourceAtoms.empty() || sourceAtoms.size() != printedAtoms.size()) {
        record.reason = "field: actual AP coverage incomplete"; return record;
    }
    std::vector<exprt> relation;
    json_arrayt originalR;
    for (auto i : projection.equations) {
        relation.push_back(index.equations[i]);
        json_objectt one;
        one["invar_conjunct"] = json_numbert(std::to_string(i));
        one["typed_ir"] = json_stringt(dump(index.equations[i]));
        one["sha256"] = json_stringt(evidenceDigest(dump(index.equations[i])));
        originalR.push_back(one);
    }
    std::ofstream(directory / "original-relations.json") << json(originalR) << '\n';
    json_objectt field;
    if (!index.inputIdentityComplete || index.frontendInputs.empty()) {
        record.reason = "field: frontend input identity unavailable"; return record;
    }
    field["frontend_inputs"] = index.frontendInputs;
    field["frontend_configuration"] = index.frontendConfiguration;
    json_objectt frontendIdentity;
    frontendIdentity["inputs"] = index.frontendInputs;
    frontendIdentity["configuration"] = index.frontendConfiguration;
    const auto identityText = json(frontendIdentity);
    const auto identityPath = directory / "frontend-identity.json";
    std::ofstream(identityPath) << identityText;
    field["frontend_identity_ref"] = json_stringt(identityPath.string());
    field["frontend_identity_sha256"] = json_stringt(evidenceDigest(identityText));
    json_arrayt parameters;
    for (const auto& parameter : edge.parameters) {
        json_objectt value;
        value["name"] = json_stringt(parameter.first);
        value["value"] = json_stringt(parameter.second);
        parameters.push_back(value);
    }
    field["target_parameters"] = parameters;
    json_arrayt ports;
    for (const auto& binding : edge.bindings) {
        const auto* declared = index.system.symbol_table.lookup(binding.port.get_identifier());
        if (!declared || (!declared->is_input && !declared->is_output)) continue;
        json_objectt port;
        port["name"] = json_stringt(shown(binding.port.get_identifier()));
        port["type"] = json_stringt(dump(binding.port.type()));
        port["input"] = jsont::json_boolean(declared->is_input);
        port["output"] = jsont::json_boolean(declared->is_output);
        ports.push_back(port);
    }
    field["target_interface"] = ports;
    field["source_boundary"] = json_stringt("source AP design symbols; raw whole ties; stop at state variables");
    field["relation"] = originalR;
    field["relation_sha256"] = json_stringt(evidenceDigest(json(originalR)));
    field["relation_complete"] = jsont::json_boolean(projection.complete);
    field["conditions"] = json_arrayt{};
    field["source_sva"] = json_stringt(clock->text);
    field["source_sva_sha256"] = json_stringt(evidenceDigest(clock->text));
    field["printed_body"] = json_stringt(*body);
    field["printed_body_sha256"] = json_stringt(evidenceDigest(*body));
    field["target_typed_ir"] = json_stringt(dump(printed->sourceProperty));
    field["target_typed_sha256"] = json_stringt(evidenceDigest(dump(printed->sourceProperty)));
    field["source_typed_ir"] = json_stringt(dump(source.sourceProperty));
    field["original_source_typed_ir"] = json_stringt(dump(source.originalProperty));
    field["original_source_typed_sha256"] = json_stringt(evidenceDigest(dump(source.originalProperty)));
    field["candidate_original_typed_ir"] = json_stringt(dump(evaluated.originalProperty));
    field["candidate_original_typed_sha256"] = json_stringt(evidenceDigest(dump(evaluated.originalProperty)));
    field["emission_rule"] = json_stringt("implicit sampling G is supplied by concurrent assertion; explicit source G is retained at abort head");
    field["source_typed_sha256"] = json_stringt(evidenceDigest(dump(source.sourceProperty)));
    field["raw_source_typed_ir"] = json_stringt(dump(originalSource.sourceProperty));
    field["raw_source_typed_sha256"] = json_stringt(evidenceDigest(dump(originalSource.sourceProperty)));
    field["source_adjacent_G_collapses"] = json_numbert(std::to_string(sourceCollapses));
    field["raw_printed_ir_ref"] = json_stringt((directory / "raw-printed.typed.json").string());
    field["normalization_ref"] = json_stringt((directory / "normalization.json").string());
    field["temporal_skeleton"] = json_stringt(skeleton(source.sourceProperty));
    json_objectt sample;
    sample["source_file"] = json_stringt(clock->file);
    sample["source_file_sha256"] = json_stringt(clock->fileHash);
    sample["source_begin"] = json_numbert(std::to_string(clock->begin));
    sample["source_end"] = json_numbert(std::to_string(clock->end));
    sample["source_location_line"] = json_numbert(std::to_string(clock->line));
    sample["actual_target_event"] = json_stringt("@(posedge " + base(clock->target.get_identifier()) + ")");
    sample["source_clock"] = json_stringt(shown(clock->source.get_identifier()));
    sample["target_clock"] = json_stringt(shown(clock->target.get_identifier()));
    sample["source_edge"] = sample["target_edge"] = json_stringt("posedge");
    sample["source_disable_skeleton"] = json_stringt(skeleton(source.sourceProperty));
    sample["target_disable_skeleton"] = json_stringt(skeleton(printed->sourceProperty));
    sample["basis"] = json_stringt("located original source event; original typed invar whole ties; exact writer clock");
    field["sampling"] = sample;
    json_arrayt readset;
    for (const auto& read : needed) {
        json_objectt one;
        one["symbol"] = json_stringt(shown(read.first));
        one["type"] = json_stringt(dump(sourceTypes.at(read.first)));
        json_arrayt bits;
        for (auto bit : read.second) bits.push_back(json_numbert(std::to_string(bit)));
        one["ir_bits"] = bits; readset.push_back(one);
    }
    field["source_readset"] = readset;
    const auto context = query(index.system, relation, {}, directory, "context", options);
    field["context"] = context;
    bool checked = context["status"].value == "sat";
    std::string unsupported;
    json_arrayt pairs, required, covered;
    for (std::size_t i = 0; i < sourceAtoms.size(); ++i) {
        const auto& src = sourceAtoms[i];
        const auto& candidate = candidateAtoms[i];
        const auto& dst = printedAtoms[i];
        const auto identity = source.property + ":" + src.path + ":" + evidenceDigest(dump(src.expression));
        required.push_back(json_stringt(identity));
        json_objectt pair;
        pair["source_atom_id"] = json_stringt(identity);
        pair["source_path"] = json_stringt(src.path);
        pair["target_path"] = json_stringt(dst.path);
        pair["role"] = json_stringt(src.role);
        pair["source_typed_ir"] = json_stringt(dump(src.expression));
        pair["candidate_typed_ir"] = json_stringt(dump(candidate.expression));
        pair["printed_typed_ir"] = json_stringt(dump(dst.expression));
        pair["source_sha256"] = json_stringt(evidenceDigest(dump(src.expression)));
        pair["candidate_sha256"] = json_stringt(evidenceDigest(dump(candidate.expression)));
        pair["printed_sha256"] = json_stringt(evidenceDigest(dump(dst.expression)));
        const auto proof = query(index.system, relation,
            not_exprt{equal_exprt{src.expression, dst.expression}}, directory,
            "ap-" + std::to_string(i), options);
        pair["equivalence"] = proof;
        if (proof["status"].value == "unsupported" && unsupported.empty())
            unsupported = proof["reason"].value;
        const bool ok = proof["status"].value == "unsat" && src.path == dst.path;
        checked &= ok;
        if (ok) covered.push_back(json_stringt(identity));
        pairs.push_back(pair);
    }
    field["ap_pairs"] = pairs;
    json_objectt coverage;
    coverage["required_source_atom_ids"] = required;
    coverage["covered_source_atom_ids"] = covered;
    coverage["required_target_occurrences"] = json_numbert(std::to_string(printedAtoms.size()));
    coverage["complete"] = jsont::json_boolean(checked);
    field["coverage"] = coverage;
    field["candidate_layout_is_assumed"] = jsont::json_boolean(false);
    field["reverse_function"] = json_stringt("not authorized");
    record.fieldEvidence = json(field);
    record.coneSha256 = evidenceDigest(json(originalR));
    record.obligation.status = checked ? "proved" : "unverified";
    record.obligation.timeSeconds = std::stod(context["wall_s"].value);
    for (const auto& pair : pairs)
        record.obligation.timeSeconds += std::stod(to_json_object(pair)["equivalence"]["wall_s"].value);
    record.reason = checked ? "field: actual printed APs equivalent on nonempty original R" : "field: actual AP query or context not checked";
    if (!unsupported.empty()) record.reason += ": " + unsupported;
    if (!checked) return record;
    record.status = "full";
    evaluated.property = "symeval__" + base(source.property) + "__field__" + evidenceDigest(edge.instance).substr(0, 8);
    evaluated.sourceExpr = *body;
    // Identity localization follows the checked transformation, not an
    // invented inverse of the data relation. All actual ports stay scoped.
    InstanceEdge identity = edge;
    for (auto& binding : identity.bindings) {
        binding.parentExpr = binding.port;
        binding.kind = transport::BindingKind::Whole;
    }
    auto row = transport::transportDown(evaluated, identity, {});
    if (row.result != transport::TransportResult::Full || !row.roundTrips) {
        record.status = "failed"; record.reason = "field: localized monitor failed transport"; return record;
    }
    row.edge = std::make_shared<const InstanceEdge>(edge);
    row.isAssumptionHere = true;
    row.mentionsInput = false;
    for (const auto& atom : evaluated.atomSymbols()) {
        const auto* port = index.system.symbol_table.lookup(atom.get_identifier());
        const bool input = port && port->is_input && !port->is_output;
        row.isAssumptionHere &= input;
        row.mentionsInput |= input;
        for (auto& fate : row.fates)
            if (fate.childPort == shown(atom.get_identifier())) fate.driven = !input;
    }
    field["source_role"] = json_stringt(source.isAssumption ? "assume" : "assert");
    field["target_role"] = json_stringt(source.isAssumption || row.isAssumptionHere ? "assume" : "assert");
    field["original_source_entry"] = json_stringt(source.property);
    field["derived_entry"] = json_stringt(evaluated.property);
    record.targetLabel = evaluated.property;
    record.targetRole = source.isAssumption || row.isAssumptionHere ? "assume" : "assert";
    record.targetClock = base(clock->target.get_identifier());
    record.fieldEvidence = json(field);
    record.productProjection = productProjection(field, record.fieldEvidence);
    row.evidenceOrigin = source.property;
    row.flowEdges.push_back({"symeval", record.id, "typed actual-AP equivalence on original invar"});
    for (const auto& atom : evaluated.atomSymbols()) record.y.push_back(shown(atom.get_identifier()));
    transports.push_back(std::move(row));
    return record;
}
}  // namespace

std::vector<Record> lowerFields(
    const transition_systemt& system, const automaton::MonitorSet& set,
    std::vector<Transport>& transports, const std::vector<InstanceEdge>& edges,
    const Options& options) {
    profile::Phase phase("symeval.field");
    const Relations index(system, options);
    std::vector<Record> records;
    // Snapshot rows: appending a checked landing must not invalidate iteration.
    std::set<std::pair<std::string, std::string>> routes;
    for (const auto& row : transports)
        if (row.result != transport::TransportResult::Full || !row.rebasePrintable || !row.placed)
            routes.emplace(row.property, row.instance);
    for (const auto& source : set.monitors) {
        profile::Phase sourcePhase("field.source", source.property);
        profile::count("field.total-edges", edges.size());
        for (const auto& edge : edges) {
            if (routes.count({source.property, edge.instance})) {
                if (auto record = lowerOne(index, source, edge, transports, options))
                    records.push_back(std::move(*record));
                sourcePhase.progress();
            }
        }
    }
    return records;
}
std::string checkPrintedField(
    const transition_systemt& system, const automaton::Monitor& original,
    const InstanceEdge& edge, const std::vector<std::size_t>& indices,
    const std::string& body, const Options& options, bool activeContext) {
    json_objectt result;
    result["status"] = json_stringt("unsupported");
    const Relations index(system, options);
    std::vector<exprt> relation;
    json_arrayt rawRelations;
    std::set<std::size_t> seen;
    for (auto i : indices) {
        if (i >= index.equations.size() || !seen.insert(i).second) {
            result["reason"] = json_stringt("invalid original relation index"); return json(result);
        }
        const auto& equation = index.equations[i];
        if (equation.id() != ID_equal || equation.operands().size() != 2 ||
            equation.operands()[0].id() != ID_symbol) {
            result["reason"] = json_stringt("relation is not an original combinational definition"); return json(result);
        }
        const auto* declaration = system.symbol_table.lookup(
            to_symbol_expr(equation.operands()[0]).get_identifier());
        if (!declaration || declaration->is_property || declaration->is_state_var) {
            result["reason"] = json_stringt("property or state constraint excluded from R"); return json(result);
        }
        relation.push_back(equation);
        json_objectt item;
        item["invar_conjunct"] = json_numbert(std::to_string(i));
        item["typed_ir"] = json_stringt(dump(equation));
        item["sha256"] = json_stringt(evidenceDigest(dump(equation)));
        rawRelations.push_back(item);
    }
    if (relation.empty()) { result["reason"] = json_stringt("empty relation"); return json(result); }
    std::filesystem::create_directories(options.evidenceDirectory);
    std::ofstream(options.evidenceDirectory / "original-relations.json") << json(rawRelations);
    result["relation"] = rawRelations;
    result["candidate_layout_is_assumed"] = jsont::json_boolean(false);
    Projection projection;
    const auto clock = sampling(system, original, edge, index, projection, options.clockPort);
    if (!clock) { result["reason"] = json_stringt("source sampling unavailable"); return json(result); }
    for (auto i : projection.equations)
        if (!seen.count(i)) { result["reason"] = json_stringt("clock relation missing from R"); return json(result); }
    const auto printed = readback(edge, body, clock->target, options.evidenceDirectory, system);
    auto source = original;
    source.sourceProperty = collapseAlways(source.sourceProperty);
    if (!printed || skeleton(source.sourceProperty) != skeleton(printed->sourceProperty)) {
        result["reason"] = json_stringt("printed temporal/abort skeleton changed"); return json(result);
    }
    result["source_typed_ir"] = json_stringt(dump(source.sourceProperty));
    result["printed_typed_ir"] = json_stringt(dump(printed->sourceProperty));
    result["printed_body"] = json_stringt(body);
    json_arrayt conditions;
    if (activeContext) {
        std::vector<Atom> activeAtoms;
        atoms(source.sourceProperty, "root", "predicate", activeAtoms);
        for (const auto& atom : activeAtoms) if (atom.role == "abort") {
            const auto condition = not_exprt{atom.expression};
            relation.push_back(condition);
            conditions.push_back(json_stringt(dump(condition)));
        }
    }
    result["diagnostic_conditions"] = conditions;
    result["diagnostic_scope"] = json_stringt("single-frame original R, not a sequential reachability claim");
    const auto context = query(system, relation, {}, options.evidenceDirectory, "context", options);
    result["context"] = context;
    if (context["status"].value != "sat") {
        result["reason"] = json_stringt("original context not known nonempty"); return json(result);
    }
    std::vector<Atom> src, dst;
    atoms(source.sourceProperty, "root", "predicate", src);
    atoms(printed->sourceProperty, "root", "predicate", dst);
    if (src.size() != dst.size()) { result["reason"] = json_stringt("AP coverage changed"); return json(result); }
    json_arrayt pairs;
    bool equivalent = true, refuted = false;
    for (std::size_t i = 0; i < src.size(); ++i) {
        json_objectt pair;
        pair["source_path"] = json_stringt(src[i].path);
        pair["printed_path"] = json_stringt(dst[i].path);
        pair["source_typed_ir"] = json_stringt(dump(src[i].expression));
        pair["printed_typed_ir"] = json_stringt(dump(dst[i].expression));
        const auto proof = query(system, relation,
            not_exprt{equal_exprt{src[i].expression, dst[i].expression}},
            options.evidenceDirectory, "ap-" + std::to_string(i), options);
        pair["equivalence"] = proof;
        equivalent &= proof["status"].value == "unsat";
        refuted |= proof["status"].value == "sat";
        pairs.push_back(pair);
    }
    result["ap_pairs"] = pairs;
    result["status"] = json_stringt(equivalent ? "equivalent" : refuted ? "refuted" : "unverified");
    return json(result);
}

void writeFieldProductManifest(const std::vector<Record>& records,
                               const std::filesystem::path& products,
                               const std::filesystem::path& log,
                               const std::vector<transport::FieldProductOmission>& omissions) {
    profile::Phase phase("logs.field-products");
    json_objectt manifest;
    manifest["schema"] = json_stringt("consflow-symeval-products/1");
    const auto configPath = std::filesystem::absolute(log / "effective_config.json");
    const auto configText = profile::timed("logs.field-config-read", [&] {
        std::ifstream configFile(configPath);
        return std::string((std::istreambuf_iterator<char>(configFile)), {});
    });
    manifest["effective_config_file"] = json_stringt(configPath.string());
    manifest["effective_config_sha256"] = json_stringt(evidenceDigest(configText));
    manifest["records_file"] = json_stringt(std::filesystem::absolute(log / "symeval.json").string());
    const auto recordText = profile::timed("logs.field-records-serialize", [&] { return writeRecords(records); });
    manifest["records_sha256"] = json_stringt(profile::timed("logs.field-records-hash", [&] { return evidenceDigest(recordText); }));
    json_arrayt targets, omittedTargets;
    std::set<std::string> usedOmissions;
    jsont effective;
    if (!omissions.empty()) {
        std::istringstream input(configText);
        null_message_handlert messages;
        if (parse_json(input, "field omission effective config", messages, effective))
            throw std::runtime_error("field omission config unreadable");
    }
    for (const auto& record : records) {
        if (record.schema != "consflow-symeval/3" || record.status != "full") continue;
        profile::count("logs.field-full-records");
        std::vector<const transport::FieldProductOmission*> omitted;
        for (const auto& item : omissions)
            if (item.recordId == record.id && item.instance == record.instance)
                omitted.push_back(&item);
        if (!omitted.empty()) {
            if (omitted.size() != 1 || record.targetRole != "assume")
                throw std::runtime_error("field omission role or identity ambiguous: " + record.id);
            const auto& item = *omitted.front();
            const auto path = std::filesystem::absolute(item.productFile).lexically_normal();
            if (item.property != record.targetLabel || item.sourceProperty != record.sourceProperty ||
                (item.profile != "isolation" && item.profile != "allowlist") ||
                effective["effective"]["environment_profile"].value != item.profile ||
                !std::filesystem::equivalent(path.parent_path(), products))
                throw std::runtime_error("field omission source/profile/product identity differs: " + record.id +
                    " property=" + item.property + "/" + record.targetLabel +
                    " source=" + item.sourceProperty + "/" + record.sourceProperty +
                    " profile=" + item.profile + "/" + effective["effective"]["environment_profile"].value +
                    " directory=" + path.parent_path().string() + "/" +
                    std::filesystem::absolute(products).lexically_normal().string());
            std::ifstream input(path);
            const std::string text((std::istreambuf_iterator<char>(input)), {});
            std::smatch identity;
            const auto marker = "  // omitted environment assumption from: " + item.property + "\n";
            // Labels generated by the product writer are identifiers. Escape
            // regex metacharacters nonetheless; never match a basename.
            std::string escaped;
            for (char c : record.targetLabel) {
                if (std::string(".^$|()[]{}*+?\\").find(c) != std::string::npos) escaped += '\\';
                escaped += c;
            }
            if (!std::regex_search(text, identity, std::regex("// instance:\\s*(\\S+)")) ||
                identity[1].str() != record.instance || text.find(marker) == std::string::npos ||
                std::regex_search(text, std::regex("(^|\\n)\\s*" + escaped +
                                                 "\\s*:\\s*(assert|assume)\\s+property\\s*\\(")))
                throw std::runtime_error("field omission actual product differs: " + record.id);
            const auto& field = checkedProductProjection(record);
            json_objectt row;
            row["record_id"] = json_stringt(record.id);
            row["source_entry"] = json_stringt(record.sourceProperty);
            row["instance"] = json_stringt(record.instance);
            row["label"] = json_stringt(record.targetLabel);
            row["role"] = json_stringt("assume");
            row["profile"] = json_stringt(item.profile);
            row["disposition"] = json_stringt("omitted-environment-assumption");
            row["reason"] = json_stringt("actual product writer environment-profile decision");
            row["product_file"] = json_stringt(path.string());
            row["product_sha256"] = json_stringt(evidenceDigest(text));
            row["frontend_identity_sha256"] = field["frontend_identity_sha256"];
            omittedTargets.push_back(row);
            usedOmissions.insert(record.id + "\n" + record.instance);
            continue;
        }
        bool found = false;
        if (!std::filesystem::is_directory(products)) continue;
        for (const auto& entry : std::filesystem::directory_iterator(products)) {
            if (entry.path().extension() != ".sv") continue;
            profile::count("logs.field-product-candidates");
            const auto text = profile::timed("logs.field-product-read", [&] {
                std::ifstream in(entry.path());
                return std::string((std::istreambuf_iterator<char>(in)), {});
            });
            profile::count("logs.field-product-read-bytes", text.size());
            std::smatch identity;
            if (!std::regex_search(text, identity, std::regex("// instance:\\s*(\\S+)")) ||
                identity[1].str() != record.instance) continue;
            const auto actual = record.targetLabel + ": " + record.targetRole +
                " property (@(posedge " + record.targetClock + ")\n      " + record.targetText + ");";
            profile::Measure checking("logs.field-sentence-check");
            profile::count("logs.field-sentence-checks");
            if (text.find(actual) == std::string::npos)
                throw std::runtime_error("field checked sentence differs from actual product: " + record.id);
            checking.stop();
            json_objectt target;
            const auto& field = checkedProductProjection(record);
            target["target_parameters"] = field["target_parameters"];
            target["target_interface"] = field["target_interface"];
            target["frontend_identity_sha256"] = field["frontend_identity_sha256"];
            target["record_id"] = json_stringt(record.id);
            target["instance"] = json_stringt(record.instance);
            target["source_entry"] = json_stringt(record.sourceProperty);
            target["label"] = json_stringt(record.targetLabel);
            target["role"] = json_stringt(record.targetRole);
            target["clock"] = json_stringt(record.targetClock);
            target["edge"] = json_stringt("posedge");
            target["body"] = json_stringt(record.targetText);
            target["product_file"] = json_stringt(std::filesystem::absolute(entry.path()).string());
            profile::count("logs.field-product-hashes");
            target["product_sha256"] = json_stringt(profile::timed("logs.field-product-hash", [&] { return evidenceDigest(text); }));
            targets.push_back(target); found = true; break;
        }
        if (!found) throw std::runtime_error("field checked product absent: " + record.id);
    }
    for (const auto& item : omissions)
        if (!usedOmissions.count(item.recordId + "\n" + item.instance))
            throw std::runtime_error("field omission has no matching full record: " + item.recordId);
    manifest["targets"] = targets;
    // Preserve old full-mode manifest bytes when no adoption differs.
    if (!omittedTargets.empty()) manifest["omitted_targets"] = omittedTargets;
    profile::timed("logs.field-manifest-write", [&] {
        util::writeAtomic((log / "symeval-products.json").string(), [&](std::ostream& out) {
            out << json(manifest) << '\n';
        });
    });
}
}  // namespace symbolic
}  // namespace veval
