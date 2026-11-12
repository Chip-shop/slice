#include "../util/JsonEscape.h"
#include "ConnectionMap.h"

#include "../frontend/ElaboratedDesign.h"

#include <util/arith_tools.h>
#include <util/bitvector_expr.h>

#include <verilog/verilog_bits.h>
#include <verilog/verilog_types.h>
#include <util/bitvector_types.h>
#include <util/format_expr.h>
#include <util/json_irep.h>
#include <util/mathematical_types.h>
#include <util/std_expr.h>
#include <util/symbol_table.h>

#include <ebmc/transition_system.h>

#include <cstdio>
#include <functional>
#include <algorithm>
#include <map>
#include <set>
#include <unordered_set>
#include <ostream>
#include <sstream>

namespace veval {
namespace transport {

namespace {
std::size_t packedWidth(const typet& t) {
    if (t.id() == ID_bool) return 1;
    return can_cast_type<bitvector_typet>(t) ? to_bitvector_type(t).get_width() : 0;
}

// -1 means unconstrained. Only wiring constructs are inspected: arithmetic
// and arbitrary expressions remain unknown, even if they could be simplified.
std::vector<int> constantBits(const exprt& e) {
    std::vector<int> result(packedWidth(e.type()), -1);
    if (result.empty()) return result;
    if (e.is_constant()) {
        const auto n = numeric_cast<mp_integer>(e);
        if (n) {
            const auto binary = integer2binary(*n, result.size());
            for (std::size_t i=0; i<result.size(); ++i)
                result[i] = binary[result.size()-1-i]-'0';
        }
    } else if (e.id() == ID_typecast && e.operands().size() == 1) {
        const auto& op = e.operands()[0];
        const auto bits = constantBits(op);
        if (bits.empty()) return result;
        // Boolean conversion is nonzero testing, not truncation to bit zero.
        if (e.type().id() == ID_bool && bits.size() > 1) {
            if (std::find(bits.begin(), bits.end(), 1) != bits.end()) result[0]=1;
            else if (std::find(bits.begin(), bits.end(), -1) == bits.end()) result[0]=0;
            return result;
        }
        const int extension = op.type().id() == ID_signedbv ? bits.back() : 0;
        for (std::size_t i=0; i<result.size(); ++i)
            result[i] = i<bits.size() ? bits[i] : extension;
    } else if (e.id() == ID_concatenation) {
        std::size_t offset=0;
        for (auto i=e.operands().rbegin(); i!=e.operands().rend(); ++i) {
            const auto bits = constantBits(*i);
            if (bits.empty()) return std::vector<int>(result.size(), -1);
            for (std::size_t k=0; k<bits.size() && offset+k<result.size(); ++k)
                result[offset+k]=bits[k];
            offset += bits.size();
        }
    } else if (e.id()==ID_replication && e.operands().size()==2) {
        const auto times=numeric_cast<mp_integer>(e.operands()[0]);
        const auto bits=constantBits(e.operands()[1]);
        if (times && *times>0 && !bits.empty() && *times*bits.size()==result.size())
            for (std::size_t i=0; i<result.size(); ++i) result[i]=bits[i%bits.size()];
    } else if ((e.id()==ID_extractbit || e.id()==ID_extractbits) && e.operands().size()==2) {
        const auto at = numeric_cast<mp_integer>(e.operands()[1]);
        const auto bits = constantBits(e.operands()[0]);
        if (at && *at>=0 && *at+result.size()<=bits.size()) {
            const auto low=at->to_ulong();
            std::copy_n(bits.begin()+low, result.size(), result.begin());
        }
    }
    return result;
}
}

exprt ConstantBinding::subject() const {
    if (!slice) return port;
    return extractbits_exprt{port, from_integer(slice->first, integer_typet{}),
                             unsignedbv_typet{slice->second}};
}
exprt ConstantBinding::relation() const { return equal_exprt{subject(), value}; }
std::string ConstantBinding::localName() const {
    auto name=frontend::displayName(id2string(port.get_identifier()));
    name=name.substr(name.find_last_of('.')+1);
    if (slice) name += "["+std::to_string(slice->first+slice->second-1)+":"+
                          std::to_string(slice->first)+"]";
    return name;
}

std::vector<ConstantBinding> constantBindingParts(const PortBinding& binding) {
    if (binding.isOutput) return {};
    // Preserve the original whole-constant expression and printed spelling.
    if (binding.kind == BindingKind::Constant)
        return {{binding.port, binding.parentExpr, {}}};
    const auto width=packedWidth(binding.port.type());
    if (!width) return {};
    const auto value=typecast_exprt::conditional_cast(binding.parentExpr, binding.port.type());
    const auto bits=constantBits(value);
    std::vector<ConstantBinding> result;
    for (std::size_t low=0; low<bits.size();) {
        if (bits[low]<0) { ++low; continue; }
        auto high=low;
        mp_integer number=0, place=1;
        while (high<bits.size() && bits[high]>=0) {
            if (bits[high]) number+=place;
            place*=2; ++high;
        }
        const auto count=high-low;
        result.push_back({binding.port, from_integer(number, unsignedbv_typet{count}),
                          std::make_pair(low,count)});
        low=high;
    }
    return result;
}

namespace {

// Enough of a type to notice a parameter change, and no more.
//
// Names alone are not enough. A generate loop unrolled a different number of
// times changes the names, which is how PLENA's reduction unit gave itself
// away -- but a plain width parameter does not: a five-stage shift register
// and a three-stage one both have exactly one signal called `stages'. The
// width is the difference and it has to be compared.
std::string typeDigest(const typet& type) {
    std::ostringstream out;
    out << type.id();

    if (type.id() == ID_unsignedbv || type.id() == ID_signedbv)
        out << '[' << to_bitvector_type(type).get_width() << ']';
    else if (type.id() == ID_array)
        out << '[' << format(to_array_type(type).size()) << ']'
            << typeDigest(to_array_type(type).element_type());

    return out.str();
}

}  // namespace


std::string toString(BindingKind kind) {
    switch (kind) {
        case BindingKind::Whole:
            return "whole";
        case BindingKind::Partial:
            return "partial";
        case BindingKind::Constant:
            return "constant";
        case BindingKind::Computed:
            return "computed";
    }
    return "?";
}

namespace {

// Is `identifier` a name inside `instance`, and not inside a deeper instance
// below it? Elaboration flattens the hierarchy into one namespace, so this
// prefix test is what "belongs to this instance" means.
bool isDirectMember(const irep_idt& identifier, const irep_idt& instance) {
    const auto& id = id2string(identifier);
    auto prefix = id2string(instance) + ".";
    if (id.compare(0, prefix.size(), prefix) != 0) return false;
    return id.find('.', prefix.size()) == std::string::npos;
}

void collectSymbols(const exprt& expr, const irep_idt& instance,
                    std::vector<symbol_exprt>& dest) {
    // Keep the original occurrence order and multiplicity: callers use both.
    // Only memoize subtrees that contribute nothing after filtering names
    // owned by this instance. Shared internal update chains can otherwise
    // expand exponentially even though the returned vector is empty.
    const auto prefix = id2string(instance) + ".";
    std::unordered_set<const void*> empty;
    struct Frame {
        const exprt* node;
        std::size_t child, firstSymbol;
    };
    std::vector<Frame> pending;
    const auto enter = [&](const exprt& node) {
        if (node.id() == ID_symbol) {
            const auto& symbol = to_symbol_expr(node);
            const auto& name = id2string(symbol.get_identifier());
            if (name.compare(0, prefix.size(), prefix) != 0)
                dest.push_back(symbol);
        } else if (!node.operands().empty() && !empty.count(&node.read())) {
            pending.push_back({&node, 0, dest.size()});
        }
    };
    enter(expr);
    while (!pending.empty()) {
        auto& frame = pending.back();
        const auto& operands = frame.node->operands();
        if (frame.child < operands.size()) {
            const auto& child = operands[frame.child++];
            enter(child);
        } else {
            if (dest.size() == frame.firstSymbol && frame.node->read().ref_count > 1)
                empty.insert(&frame.node->read());
            pending.pop_back();
        }
    }
}

// What does the child port see of the parent's side?
BindingKind classify(const exprt& expr) {
    if (expr.id() == ID_symbol) return BindingKind::Whole;
    if (expr.is_constant()) return BindingKind::Constant;
    if (expr.id() == ID_typecast) return classify(to_typecast_expr(expr).op());

    // A selection of whole signals, or a concatenation of such selections, is
    // a partial view: it transports, but only over the bits it names.
    if (expr.id() == ID_extractbit || expr.id() == ID_extractbits ||
        expr.id() == ID_index || expr.id() == ID_member ||
        expr.id() == ID_concatenation || expr.id() == ID_array ||
        expr.id() == ID_vector || expr.id() == ID_struct) {
        for (const auto& op : expr.operands())
            if (classify(op) == BindingKind::Computed)
                return BindingKind::Computed;
        return BindingKind::Partial;
    }

    return BindingKind::Computed;
}

void forEachConjunct(const exprt& expr,
                     const std::function<void(const exprt&)>& f) {
    if (expr.id() == ID_and) {
        for (const auto& op : expr.operands()) forEachConjunct(op, f);
    } else {
        f(expr);
    }
}

std::string asString(const exprt& expr) {
    std::ostringstream out;
    out << format(expr);
    return frontend::displayName(out.str());
}

std::string escape(const std::string& s) {
    return veval::util::jsonEscape(s);
}

}  // namespace

std::vector<symbol_exprt> PortBinding::parentSymbols() const {
    std::vector<symbol_exprt> result;
    // The instance prefix is the port's name minus its last component.
    const auto& id = id2string(port.get_identifier());
    auto dot = id.rfind('.');
    irep_idt instance =
        dot == std::string::npos ? irep_idt{} : irep_idt{id.substr(0, dot)};
    collectSymbols(parentExpr, instance, result);
    return result;
}

std::vector<irep_idt> PortBinding::parentSymbolNames() const {
    const auto& portName = id2string(port.get_identifier());
    const auto dot = portName.rfind('.');
    const auto prefix = dot == std::string::npos ? "." : portName.substr(0, dot + 1);
    std::vector<irep_idt> result;
    std::unordered_set<irep_idt, irep_id_hash> names;
    std::unordered_set<const void*> seen;
    std::vector<const exprt*> pending{&parentExpr};
    while (!pending.empty()) {
        const auto& node = *pending.back();
        pending.pop_back();
        if (node.id() == ID_symbol) {
            const auto& id = node.get(ID_identifier);
            if (id2string(id).compare(0, prefix.size(), prefix) != 0 && names.insert(id).second)
                result.push_back(id);
        } else if (!node.operands().empty() && seen.insert(&node.read()).second) {
            for (auto child = node.operands().rbegin(); child != node.operands().rend(); ++child)
                pending.push_back(&*child);
        }
    }
    return result;
}

std::vector<InstanceEdge> connectionMap(
    const transition_systemt& transitionSystem) {
    const auto& symbolTable = transitionSystem.symbol_table;
    const irep_idt top = transitionSystem.main_symbol->name;

    // Instances directly below the top module. Synthesis has flattened the
    // hierarchy, so an instance is a symbol whose type says it is one.
    std::vector<irep_idt> instanceIds;
    std::vector<InstanceEdge> result;
    std::map<std::string, std::string> enclosingScopes;

    for (const auto& identifier : symbolTable.sorted_symbol_names()) {
        const auto& symbol = symbolTable.lookup_ref(identifier);
        if (symbol.type.id() != ID_verilog_module_instance) continue;
        if (symbol.module != top) continue;

        // Instantiation makes a per-instance copy of the module, named
        // `<instance>$module`. Report the module the designer wrote.
        auto instanceModule = symbol.value.get(ID_module);

        // `$root` holds an instance of the top module itself. That is the
        // hierarchy's root, not an edge, and it is the one instance whose
        // module was not copied per-instance: every real instantiation
        // elaborates a copy named `<instance>$module`.
        const std::string copySuffix = "$module";
        const auto& instanceModuleId = id2string(instanceModule);
        if (instanceModuleId.size() < copySuffix.size() ||
            instanceModuleId.compare(instanceModuleId.size() -
                                         copySuffix.size(),
                                     copySuffix.size(), copySuffix) != 0)
            continue;
        const auto* moduleSymbol = symbolTable.lookup(instanceModule);
        auto moduleName =
            moduleSymbol != nullptr && !moduleSymbol->pretty_name.empty()
                ? moduleSymbol->pretty_name
                : instanceModule;

        InstanceEdge edge;
        edge.instance = frontend::displayName(id2string(identifier));
        edge.module = frontend::displayName(id2string(moduleName));
        // base_name retains the complete local identifier, including any
        // escaped dots. Strip it as a unit before looking for an enclosing
        // module; generate scopes themselves are not module instances.
        const auto suffix = "." + id2string(symbol.base_name);
        if (edge.instance.size() > suffix.size() &&
            edge.instance.compare(edge.instance.size() - suffix.size(), suffix.size(), suffix) == 0)
            enclosingScopes.emplace(edge.instance, edge.instance.substr(0, edge.instance.size() - suffix.size()));
        if (moduleSymbol != nullptr && moduleSymbol->type.id() == ID_module)
            for (const auto& port : to_module_type(moduleSymbol->type).ports()) {
                const auto name = frontend::displayName(id2string(port.identifier()));
                edge.ports.insert(name.substr(name.rfind('.') + 1));
            }

        instanceIds.push_back(identifier);
        result.push_back(std::move(edge));
    }

    std::map<std::string, std::size_t> instances;
    for (std::size_t i = 0; i < result.size(); ++i)
        instances.emplace(result[i].instance, i);
    // Prefix parents sort before descendants, regardless of symbol-table order.
    for (const auto& [name, index] : instances) {
        auto scope = enclosingScopes.find(name);
        if (scope == enclosingScopes.end()) continue;
        auto parent = scope->second;
        while (!parent.empty() && instances.count(parent) == 0) {
            const auto dot = parent.rfind('.');
            parent = dot == std::string::npos ? std::string() : parent.substr(0, dot);
        }
        result[index].parentInstance = parent;
        result[index].scope = scope->second == parent ? std::string() : scope->second;
        if (!parent.empty()) result[index].depth = result[instances.at(parent)].depth + 1;
    }

    // The parameters each instance was elaborated with. One pass over the
    // symbol table rather than one per instance.
    {
        std::vector<std::string> names;
        names.reserve(symbolTable.symbols.size());
        for (const auto& identifier : symbolTable.sorted_symbol_names()) {
            const auto& symbol = symbolTable.lookup_ref(identifier);
            if (symbol.type.id() == ID_verilog_module_instance) continue;
            // Overridable parameters only: a localparam (marked file-local by
            // the vendored elaborator, as enum names are) may not appear in a
            // #(...) override, and the product restates the instance with one.
            if (!symbol.is_macro || symbol.is_file_local) continue;
            if (!numeric_cast<mp_integer>(symbol.value).has_value()) continue;
            names.push_back(frontend::displayName(id2string(identifier)));
        }
        std::sort(names.begin(), names.end());

        for (auto& edge : result) {
            const auto prefix = edge.instance + '.';
            auto first = std::lower_bound(names.begin(), names.end(), prefix);

            for (auto it = first; it != names.end(); ++it) {
                if (it->compare(0, prefix.size(), prefix) != 0) break;

                auto member = it->substr(prefix.size());
                if (member.find('.') != std::string::npos) continue;

                const auto* symbol =
                    symbolTable.lookup("Verilog::$root." + *it);
                if (symbol == nullptr) continue;

                edge.parameters.emplace_back(
                    member,
                    integer2string(*numeric_cast<mp_integer>(symbol->value)));
            }
        }
    }

    // Each port binding is an equality among the state constraints: synthesis
    // emits `port := value` for an input and `value := port` for an output,
    // and both land there. One side names something inside the instance; the
    // other side is the parent's expression.
    //
    // ONE pass over the invariant, with each equality routed to the instance
    // that owns it. Walking the whole invariant once per instance is the
    // obvious way to write this and is quadratic: PLENA has 12,000 instances
    // and an invariant to match, and that version did not finish on a design
    // the engine itself synthesises in fifty seconds.
    {
        std::map<std::string, std::size_t> byInstance;
        for (std::size_t i = 0; i < result.size(); i++)
            byInstance.emplace(result[i].instance, i);

        forEachConjunct(
            transitionSystem.trans_expr.invar(),
            [&](const exprt& conjunct) {
                if (conjunct.id() != ID_equal) return;

                const auto& equality = to_equal_expr(conjunct);

                // Which side names something inside an instance? Try each;
                // the owner is the instance whose name is the longest prefix
                // of it, and the symbol must be a DIRECT member -- a
                // grandchild's port is not a port of this edge.
                // A port is a DIRECT member of its instance, so the owner is
                // the name with its last component removed -- one exact
                // lookup.
                //
                // Not a search for the nearest key below the symbol: a
                // sibling instance can sort between an instance and its own
                // member. `top.u.regfile.' lies between `top.u.' and
                // `top.u.rst', so the nearest key below `top.u.rst' is the
                // regfile, which is not a prefix of it, and the binding is
                // silently dropped. That cost the whole PLENA transport --
                // 181286 blocked edges and not one arrival, with every
                // diagnostic saying, truthfully, "does not reach this
                // instance".
                auto owner = [&](const exprt& side) -> std::size_t {
                    if (side.id() != ID_symbol) return result.size();

                    auto shown = frontend::displayName(
                        id2string(to_symbol_expr(side).get_identifier()));

                    auto dot = shown.rfind('.');
                    if (dot == std::string::npos) return result.size();

                    auto found = byInstance.find(shown.substr(0, dot));
                    return found == byInstance.end() ? result.size()
                                                     : found->second;
                };

                // BOTH sides are considered, and an equality can contribute
                // to two edges. `child.d == parent_of_child.a' is a binding of
                // the child (its port, driven from outside) and a binding of
                // whatever instance owns the other side. Taking only the
                // first match loses the second, which is exactly the edge a
                // property needs to travel a second level down.
                auto record = [&](exprt port, exprt parentSide,
                                  bool isOutput) {
                    // An output port whose type differs from its net arrives
                    // as `net == (T_net) port'. When the cast only changes
                    // signedness at the same width it is a bijection on the
                    // bits, so the port is `(T_port) net' -- the same shape
                    // an input binding already has. Without this the binding
                    // was dropped on both sides and transport reported "does
                    // not reach this instance" for a port bound to its net.
                    if (port.id() == ID_typecast &&
                        to_typecast_expr(port).op().id() == ID_symbol) {
                        const auto& inner = to_typecast_expr(port).op();
                        auto bits = [](const typet& t) {
                            return t.id() == ID_unsignedbv || t.id() == ID_signedbv;
                        };
                        if (bits(inner.type()) && bits(port.type()) &&
                            to_bitvector_type(inner.type()).get_width() ==
                                to_bitvector_type(port.type()).get_width()) {
                            parentSide = typecast_exprt{parentSide, inner.type()};
                            exprt symbol = inner;
                            port = std::move(symbol);
                        }
                    }
                    auto index = owner(port);
                    if (index == result.size()) return;

                    // A nested instance's own handle is not a port.
                    const auto* portSymbol = symbolTable.lookup(
                        to_symbol_expr(port).get_identifier());
                    if (portSymbol != nullptr &&
                        portSymbol->type.id() == ID_verilog_module_instance)
                        return;

                    result[index].bindings.emplace_back(
                        to_symbol_expr(port), parentSide, isOutput,
                        classify(parentSide));
                };

                record(equality.lhs(), equality.rhs(), false);
                record(equality.rhs(), equality.lhs(), true);
            });
    }

    return result;
}

namespace {

// Every signal at or below `prefix', named relative to it, with a digest of
// its type. "Below" and not "directly under": a standalone elaboration of a
// module produces the whole subtree, so that is what has to be compared.
std::set<std::string> signalsUnder(const transition_systemt& system,
                                   const std::string& prefix) {
    std::set<std::string> result;

    for (const auto& identifier : system.symbol_table.sorted_symbol_names()) {
        const auto& symbol = system.symbol_table.lookup_ref(identifier);
        if (symbol.type.id() == ID_verilog_module_instance) continue;

        auto shown = frontend::displayName(id2string(identifier));
        if (shown.compare(0, prefix.size(), prefix) != 0) continue;
        auto entry = shown.substr(prefix.size()) + '\t' + typeDigest(symbol.type);
        // A parameter's VALUE too: the harness passes only integer
        // parameters, and a dropped `parameter real' that changes only a
        // constant leaves every name and type as it was.
        if (symbol.is_macro) entry += '\t' + asString(symbol.value);
        result.insert(entry);
    }

    return result;
}

}  // namespace

std::map<irep_idt, irep_idt> signalAliases(
    const transition_systemt& transitionSystem) {
    // Union-find over symbol names, with the representative chosen by name so
    // that the answer does not depend on the order the constraints happen to
    // be in.
    std::map<irep_idt, irep_idt> parent;

    std::function<irep_idt(const irep_idt&)> find =
        [&](const irep_idt& name) -> irep_idt {
        auto it = parent.find(name);
        if (it == parent.end() || it->second == name) return name;
        auto root = find(it->second);
        it->second = root;
        return root;
    };

    auto join = [&](const irep_idt& a, const irep_idt& b) {
        auto ra = find(a), rb = find(b);
        if (ra == rb) return;
        // Smaller name wins, so the representative is stable.
        if (id2string(rb) < id2string(ra)) std::swap(ra, rb);
        parent[rb] = ra;
        parent.emplace(ra, ra);
    };

    // `assign a = b' between two signals of the same width but different
    // types -- a packed struct and the bit vector it is laid out as, say --
    // reaches here as an equality with a typecast on one side. It is still
    // one net under two names, so look through the cast. Requiring the types
    // to match exactly costs real transports: PLENA's TileLink A channel
    // crosses the boundary as a vector and is given the channel's struct
    // shape to name its fields, and a property about `opcode' then reached
    // nothing at all.
    // The single signal an expression denotes, bit for bit, or nothing.
    //
    // Three shapes count, and all three are ordinary RTL. A symbol. A
    // typecast of one, which is how `assign a = b' between two same-width
    // types arrives. And an aggregate built out of slices of ONE signal that
    // tile it completely -- which is what reinterpreting a bus as a packed
    // struct becomes:
    //
    //     top.view == '{ hi: top.done[7:4], lo: top.done[3:0] }
    //
    // A specification that names a channel's fields has to go through that
    // last one, and without it such a property reaches nothing at all.
    std::function<const symbol_exprt*(const exprt&)> as_symbol =
        [&](const exprt& side) -> const symbol_exprt* {
        if (side.id() == ID_symbol)
            return &to_symbol_expr(side);

        if (side.id() == ID_typecast) {
            auto& op = to_typecast_expr(side).op();
            auto outer = verilog_bits_opt(side.type());
            auto inner = verilog_bits_opt(op.type());
            if (outer.has_value() && inner.has_value() && *outer == *inner)
                return as_symbol(op);
            return nullptr;
        }

        if (side.id() != ID_struct && side.id() != ID_concatenation)
            return nullptr;
        if (side.operands().empty())
            return nullptr;

        // Every part must be a slice of the same signal, and together they
        // must tile it IN ORDER: most significant first, no gap, no overlap,
        // no permutation. Anything less and the aggregate is a new value.
        //
        // THE ORDER IS THE WHOLE OF IT, and leaving it out was a soundness
        // bug rather than a missed transport. `{instr[3:0], instr[7:4]}' is
        // built from every bit of `instr' exactly once and is NOT `instr':
        // it is `instr' with its halves exchanged. Accepted as a rename, a
        // boundary assumption `instr[3:0] == 5' was planted at the child as
        // `bundle[3:0] == 5' -- a sentence about the wrong four bits, with
        // `path: ["whole"]' and a round trip that passed, because the round
        // trip substitutes the same wrong alias back. A wrong assumption is
        // the one error that makes proofs pass.
        //
        // The shape this exists for is unaffected: reinterpreting a bus as a
        // packed struct lays the fields out in order, which is exactly the
        // case the check admits.
        const symbol_exprt* source = nullptr;
        std::vector<std::pair<mp_integer, mp_integer>> parts;  // (index, width)

        for (const auto& part : side.operands()) {
            if (part.id() != ID_extractbits)
                return nullptr;

            const auto& extract = to_extractbits_expr(part);
            if (extract.src().id() != ID_symbol)
                return nullptr;

            const auto& symbol = to_symbol_expr(extract.src());
            if (source == nullptr)
                source = &symbol;
            else if (source->get_identifier() != symbol.get_identifier())
                return nullptr;

            auto part_width = verilog_bits_opt(part.type());
            if (!part_width.has_value())
                return nullptr;
            // A part whose offset is not a constant cannot be placed, so the
            // aggregate cannot be shown to be the signal.
            const auto index = numeric_cast<mp_integer>(extract.index());
            if (!index.has_value() || *index < 0)
                return nullptr;
            parts.emplace_back(*index, *part_width);
        }

        auto whole = verilog_bits_opt(source->type());
        if (!whole.has_value())
            return nullptr;

        // Operands run most significant first, so the first part must end at
        // the top bit and each next part must start one below the last.
        mp_integer expected = *whole - 1;
        for (const auto& [index, width] : parts) {
            if (index + width - 1 != expected)
                return nullptr;
            expected = index - 1;
        }
        if (expected != -1)
            return nullptr;

        return source;
    };

    // Widths through verilog_bits, not just bitvector_typet: a packed struct
    // is a bit vector underneath, and a specification that names a channel's
    // fields has to go through one. Refuse anything whose width the frontend
    // itself will not state -- an unpacked array, say -- rather than guess.
    auto same_width = [](const typet& a, const typet& b) {
        auto wa = verilog_bits_opt(a), wb = verilog_bits_opt(b);
        return wa.has_value() && wb.has_value() && *wa == *wb && *wa != 0;
    };

    forEachConjunct(
        transitionSystem.trans_expr.invar(), [&](const exprt& conjunct) {
            if (conjunct.id() != ID_equal) return;
            const auto& equality = to_equal_expr(conjunct);

            const auto* lhs = as_symbol(equality.lhs());
            const auto* rhs = as_symbol(equality.rhs());
            if (lhs == nullptr || rhs == nullptr) return;
            if (!same_width(lhs->type(), rhs->type())) return;

            join(lhs->get_identifier(), rhs->get_identifier());
        });

    // A wire's definition is not always among the constraints. The frontend
    // sometimes emits `wire == expression' and sometimes inlines the
    // expression into the wire's uses and emits nothing, and which of the two
    // it does is not something a caller can predict. The definition is in the
    // symbol table either way, so read it from there as well.
    //
    // Without this a specification that goes through an intermediate signal
    // -- which is how it gets to write `a.opcode' rather than count bits --
    // can reach nothing at all, and the diagnostic says "does not reach this
    // instance", which is true and unhelpful.
    for (const auto& identifier :
         transitionSystem.symbol_table.sorted_symbol_names()) {
        const auto& symbol =
            transitionSystem.symbol_table.lookup_ref(identifier);

        if (symbol.is_macro) continue;       // a parameter, not a signal
        if (symbol.is_state_var) continue;   // a register, not a rename
        if (symbol.value.is_nil()) continue;

        const auto* denoted = as_symbol(symbol.value);
        if (denoted == nullptr) continue;

        auto width = verilog_bits_opt(symbol.type);
        auto other = verilog_bits_opt(denoted->type());
        if (!width.has_value() || !other.has_value() || *width != *other)
            continue;

        join(identifier, denoted->get_identifier());
    }

    std::map<irep_idt, irep_idt> result;
    for (const auto& entry : parent) result.emplace(entry.first, find(entry.first));
    return result;
}

std::string elaborationMismatch(const transition_systemt& parent,
                                const InstanceEdge& edge,
                                const transition_systemt& child,
                                const std::string& childTop) {
    auto standalone =
        signalsUnder(child, frontend::displayName(childTop) + '.');
    auto instantiated = signalsUnder(parent, edge.instance + '.');

    if (instantiated == standalone) return {};

    // Name one signal from each side. The counts alone would say "different"
    // without saying how, and the usual cause -- a generate loop unrolled a
    // different number of times -- is obvious from a single name.
    std::string message = "elaborated on its own, `" + edge.module +
                          "' is not the module `" + edge.instance +
                          "' is: it has " + std::to_string(standalone.size()) +
                          " signals against " +
                          std::to_string(instantiated.size()) +
                          ". Almost certainly the standalone elaboration took "
                          "the module's default parameters";

    auto describe = [](const std::string& entry) {
        auto tab = entry.find('\t');
        if (tab == std::string::npos) return entry;
        auto type = entry.substr(tab + 1);
        auto value = type.find('\t');
        if (value != std::string::npos)
            type = type.substr(0, value) + " = " + type.substr(value + 1);
        return entry.substr(0, tab) + "' as " + type + ", `" +
               entry.substr(0, tab);
    };

    for (const auto& signal : instantiated)
        if (standalone.count(signal) == 0) {
            message += "; the instance has `" + describe(signal) +
                       "' and it does not";
            break;
        }

    for (const auto& signal : standalone)
        if (instantiated.count(signal) == 0) {
            message += "; it has `" + describe(signal) +
                       "' and the instance does not";
            break;
        }

    return message;
}

void writeJson(const std::vector<InstanceEdge>& edges, std::ostream& out) {
    out << "{\n \"edges\": [\n";
    for (std::size_t e = 0; e < edges.size(); e++) {
        const auto& edge = edges[e];
        out << "  {\n";
        out << "   \"instance\": \"" << escape(edge.instance) << "\",\n";
        out << "   \"module\": \"" << escape(edge.module) << "\",\n";
        out << "   \"bindings\": [\n";
        for (std::size_t b = 0; b < edge.bindings.size(); b++) {
            const auto& binding = edge.bindings[b];
            out << "    {\"port\": \""
                << escape(frontend::displayName(
                       id2string(binding.port.get_identifier())))
                << "\", \"direction\": \"" << (binding.isOutput ? "out" : "in")
                << "\", \"kind\": \"" << toString(binding.kind)
                << "\", \"parent_expr\": \""
                // Match the native database writer, including SourceReader's
                // sigma fallback. Do not format a computed term just to drop it.
                << (binding.kind == BindingKind::Computed ? std::string{} :
                    escape(asString(binding.parentExpr)))
                << "\", \"parent_symbols\": [";
            auto symbols = binding.parentSymbols();
            for (std::size_t s = 0; s < symbols.size(); s++) {
                if (s != 0) out << ", ";
                out << "\""
                    << escape(frontend::displayName(
                           id2string(symbols[s].get_identifier())))
                    << "\"";
            }
            out << "]";
            if (binding.kind != BindingKind::Constant) {
                const auto facts=constantBindingParts(binding);
                if (!facts.empty()) {
                    out << ", \"constant_facts\": [";
                    for (std::size_t i=0; i<facts.size(); ++i) {
                        if (i) out << ',';
                        out << json_irept(false).convert_from_irep(facts[i].relation());
                    }
                    out << ']';
                }
            }
            out << "}" << (b + 1 == edge.bindings.size() ? "\n" : ",\n");
        }
        out << "   ]\n" << (e + 1 == edges.size() ? "  }\n" : "  },\n");
    }
    out << " ]\n}\n";
}

void writeText(const std::vector<InstanceEdge>& edges, std::ostream& out) {
    std::size_t totals[4] = {0, 0, 0, 0};

    for (const auto& edge : edges) {
        out << edge.instance;
        if (!edge.module.empty()) out << " : " << edge.module;
        out << '\n';

        for (const auto& binding : edge.bindings) {
            totals[static_cast<int>(binding.kind)]++;
            out << "  " << (binding.isOutput ? "out " : "in  ")
                << frontend::displayName(
                       id2string(binding.port.get_identifier()))
                << (binding.isOutput ? "  ->  " : "  <-  ")
                << asString(binding.parentExpr) << "   ["
                << toString(binding.kind) << "]\n";
        }
        out << '\n';
    }

    out << "bindings: " << totals[0] << " whole, " << totals[1] << " partial, "
        << totals[2] << " constant, " << totals[3] << " computed\n";
}

}  // namespace transport
}  // namespace veval
