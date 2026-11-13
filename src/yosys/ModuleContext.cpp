// Module context cut for ConsFlow. One chosen instance subtree is kept whole,
// the verified property keeps its own logic, and every other driver in the
// modules above the kept instance is freed. Only removals and $anyseq drivers
// are introduced, so each behaviour of the original design is still a
// behaviour of the result: a proof or a bounded-clean result on the cut design
// carries over to the original by construction, and a counterexample is only
// a candidate until it is confirmed on the original.
#include "kernel/yosys.h"
#include "kernel/sigtools.h"
#include "libs/json11/json11.hpp"
#include <fstream>
#include <functional>
#include <map>
#include <set>
#include <vector>

USING_YOSYS_NAMESPACE
#include "Compat.h"
PRIVATE_NAMESPACE_BEGIN
using Json = json11::Json;

void need(bool ok, const std::string &why) {
    if (!ok) throw std::runtime_error(why);
}
std::string name(IdString id) { return veval_yosys::unescaped(id); }

// Both the unified $check cell and the classic formal cells.
std::string flavor(Cell *cell) {
    if (cell->type == ID($check)) return cell->getParam(ID(FLAVOR)).decode_string();
    if (cell->type == ID($assert)) return "assert";
    if (cell->type == ID($assume)) return "assume";
    if (cell->type == ID($cover)) return "cover";
    if (cell->type == ID($live)) return "live";
    if (cell->type == ID($fair)) return "fair";
    return "";
}

// Unpacked memories: the read ports have output wires, the write and init
// ports do not. A memory's writers are its drivers, so a kept reader keeps
// every writer of the same memory; removing writers would freeze the memory,
// which is a restriction, not a relaxation.
bool memoryReader(Cell *cell) { return cell->type.in(ID($memrd_v2), ID($memrd)); }
bool memoryWriter(Cell *cell) { return cell->type.in(ID($memwr_v2), ID($memwr), ID($meminit_v2), ID($meminit)); }
std::string memoryOf(Cell *cell) { return cell->getParam(ID(MEMID)).decode_string(); }

struct Drivers {
    SigMap sigmap;
    dict<SigBit, Cell *> driver;
    std::map<std::string, std::vector<Cell *>> memoryWriters;
    explicit Drivers(Module *module) : sigmap(module) {
        for (auto cell : module->cells()) {
            if (memoryWriter(cell)) memoryWriters[memoryOf(cell)].push_back(cell);
            for (auto &conn : cell->connections())
                if (cell->output(conn.first))
                    for (auto bit : sigmap(conn.second))
                        if (bit.wire) driver[bit] = cell;
        }
    }
};

struct Step { Module *parent; Cell *cell; Module *child; };

// Walk the drivers of `start` inside one module. The path cell ends the walk
// because it is kept whole; an instance off the path ends it because that is
// exactly what the cut frees. Everything else reached is kept, and a kept
// memory read port brings the memory's write and init ports with it.
void cone(Design *design, Drivers &drivers, const SigSpec &start, Cell *pathCell,
          pool<Cell *> &kept, std::set<Cell *> &instancesHit) {
    std::vector<SigBit> todo;
    auto enqueue = [&](Cell *cell) {
        for (auto &conn : cell->connections())
            if (cell->input(conn.first))
                for (auto next : drivers.sigmap(conn.second)) todo.push_back(next);
    };
    for (auto bit : drivers.sigmap(start)) todo.push_back(bit);
    pool<SigBit> seen;
    while (!todo.empty()) {
        auto bit = todo.back(); todo.pop_back();
        if (!bit.wire || !seen.insert(bit).second) continue;
        auto found = drivers.driver.find(bit);
        if (found == drivers.driver.end()) continue;
        Cell *cell = found->second;
        if (cell == pathCell) continue;
        if (design->module(cell->type)) { instancesHit.insert(cell); continue; }
        if (!kept.insert(cell).second) continue;
        enqueue(cell);
        if (memoryReader(cell)) {
            auto writers = drivers.memoryWriters.find(memoryOf(cell));
            if (writers != drivers.memoryWriters.end())
                for (auto writer : writers->second)
                    if (kept.insert(writer).second) enqueue(writer);
        }
    }
}

SigSpec formalInputs(Cell *cell) {
    SigSpec all;
    for (auto &conn : cell->connections())
        if (cell->input(conn.first)) all.append(conn.second);
    return all;
}

struct ModuleContext : public Pass {
    ModuleContext() : Pass("consflow_context", "keep one instance subtree and the property's own logic; free the rest") {}
    void help() override {
        log("\n    consflow_context -keep INSTANCE/PATH [-report FILE.json]\n\n");
        log("Runs after `prep -top'. The instance named by the path (cells separated by\n");
        log("`/', `.' for the whole design) is kept whole. The design must hold exactly one\n");
        log("assertion, above or inside the kept instance, and no cover/live/fair. Above the\n");
        log("kept instance the assertion keeps its input cone (a kept memory read port keeps\n");
        log("the memory's write and init ports), each assumption whose cone does not cross\n");
        log("another instance is kept with its cone, and every other cell is removed with\n");
        log("its outputs driven by $anyseq (Yosys `cutpoint'). Modules no longer reachable\n");
        log("from the top are deleted. The report lists every decision.\n\n");
    }
    void execute(std::vector<std::string> args, Design *design) override {
        veval_yosys::Scope scope(design);
        std::string keep, report;
        size_t argidx;
        for (argidx = 1; argidx < args.size(); argidx++) {
            if (args[argidx] == "-keep" && argidx + 1 < args.size()) { keep = args[++argidx]; continue; }
            if (args[argidx] == "-report" && argidx + 1 < args.size()) { report = args[++argidx]; continue; }
            break;
        }
        extra_args(args, argidx, design);
        try {
            need(!keep.empty(), "consflow_context needs -keep INSTANCE/PATH (`.' keeps the whole design)");
            Module *top = design->top_module();
            need(top != nullptr, "no top module; run `prep -top' first");

            // Resolve the path. Every component must be a cell whose type is a
            // module of this design, so parameters stay those of the elaborated instance.
            std::vector<Step> path;
            Module *module = top;
            std::string remaining = keep == "." ? "" : keep;
            while (!remaining.empty()) {
                auto slash = remaining.find('/');
                auto component = remaining.substr(0, slash);
                remaining = slash == std::string::npos ? "" : remaining.substr(slash + 1);
                need(!component.empty(), "empty component in -keep path: " + keep);
                Cell *cell = module->cell(veval_yosys::identifier(component));
                need(cell != nullptr, "no cell `" + component + "' in module " + name(module->name));
                Module *child = design->module(cell->type);
                need(child != nullptr, "cell `" + component + "' is not an instance of a module in this design");
                path.push_back({module, cell, child});
                module = child;
            }
            Module *keptModule = module;

            Json::object out{{"schema", "consflow-context/1"}, {"keep", keep}, {"top", name(top->name)},
                             {"kept_module", name(keptModule->name)}};
            Json::array pathJson;
            for (auto &step : path)
                pathJson.push_back(Json::object{{"module", name(step.parent->name)}, {"cell", name(step.cell->name)},
                                                {"child", name(step.child->name)}});
            out["path"] = pathJson;

            if (path.empty()) {
                out["changed"] = false;
                write(report, out);
                log("consflow_context: `.' keeps the whole design; nothing changed.\n");
                return;
            }

            // A module above the kept instance is edited in place, so it must
            // have exactly one use in the design.
            dict<IdString, int> uses;
            for (auto m : design->modules())
                for (auto cell : m->cells())
                    if (design->module(cell->type)) uses[cell->type]++;
            for (auto &step : path)
                if (step.parent != top)
                    need(uses[step.parent->name] == 1, "module " + name(step.parent->name) +
                         " above the kept instance is used " + std::to_string(uses[step.parent->name]) + " times; not supported");

            // Every formal cell in the whole hierarchy, counted per instance
            // path: a module used twice asserts twice. The cut removes
            // instances off the path together with whatever they assert, so
            // the single-property interface requires exactly one assertion
            // instance in the design and refuses cover, live and fair anywhere.
            struct Found { std::string instance; Module *module; Cell *cell; };
            std::vector<Found> asserts;
            std::set<Module *> keptSubtree;
            std::function<void(Module *, const std::string &, int)> walk = [&](Module *m, const std::string &instance, int depth) {
                need(depth < 256, "hierarchy deeper than 256 levels");
                for (auto cell : m->cells()) {
                    auto kind = flavor(cell);
                    need(kind.empty() || kind == "assert" || kind == "assume",
                         "formal " + kind + " cell is not supported: " + name(m->name) + "/" + name(cell->name));
                    if (kind == "assert") asserts.push_back({instance, m, cell});
                    if (auto child = design->module(cell->type))
                        walk(child, instance.empty() ? name(cell->name) : instance + "/" + name(cell->name), depth + 1);
                }
            };
            walk(top, "", 0);
            {
                std::vector<Module *> todo{keptModule};
                while (!todo.empty()) {
                    Module *m = todo.back(); todo.pop_back();
                    if (!keptSubtree.insert(m).second) continue;
                    for (auto cell : m->cells())
                        if (auto child = design->module(cell->type)) todo.push_back(child);
                }
            }
            std::set<Module *> pathModules;
            std::vector<std::string> pathInstances;  // the instance path of each path module
            {
                std::string instance;
                for (auto &step : path) {
                    pathModules.insert(step.parent);
                    pathInstances.push_back(instance);
                    instance = instance.empty() ? name(step.cell->name) : instance + "/" + name(step.cell->name);
                }
            }
            const std::string keptInstance = keep;
            std::vector<std::pair<Module *, Cell *>> assumes;
            int keptSubtreeAssumes = 0;
            for (auto m : keptSubtree)
                if (!pathModules.count(m))
                    for (auto cell : m->cells())
                        if (flavor(cell) == "assume") keptSubtreeAssumes++;
            for (auto &step : path)
                for (auto cell : step.parent->cells())
                    if (flavor(cell) == "assume") assumes.push_back({step.parent, cell});
            out["kept_subtree_assumes"] = keptSubtreeAssumes;
            out["assertions_in_design"] = static_cast<int>(asserts.size());
            if (asserts.size() != 1) {
                std::string list;
                for (auto &entry : asserts)
                    list += " " + (entry.instance.empty() ? std::string(".") : entry.instance) + ":" + name(entry.module->name) + "/" + name(entry.cell->name);
                need(false, "the design must hold exactly one assertion instance; found " + std::to_string(asserts.size()) + ":" + list);
            }
            Module *targetModule = asserts.front().module; Cell *target = asserts.front().cell;
            const auto &targetInstance = asserts.front().instance;
            bool targetAbove = false;
            for (size_t i = 0; i < path.size(); ++i)
                if (path[i].parent == targetModule && pathInstances[i] == targetInstance) targetAbove = true;
            const bool targetInsideKept = keptSubtree.count(targetModule) &&
                (targetInstance == keptInstance || targetInstance.rfind(keptInstance + "/", 0) == 0);
            need(targetAbove || targetInsideKept, "the assertion " + (targetInstance.empty() ? std::string(".") : targetInstance) + ":" +
                 name(targetModule->name) + "/" + name(target->name) + " sits in an instance the cut would remove");
            out["target"] = Json::object{{"module", name(targetModule->name)}, {"cell", name(target->name)},
                                         {"instance", targetInstance.empty() ? "." : targetInstance},
                                         {"src", target->get_src_attribute()}, {"location", targetAbove ? "above" : "inside-kept"}};

            std::map<Module *, Drivers> drivers;
            std::map<Module *, pool<Cell *>> kept;
            std::map<Module *, Cell *> pathCellOf;
            for (auto &step : path) {
                drivers.emplace(step.parent, Drivers(step.parent));
                pathCellOf[step.parent] = step.cell;
                kept[step.parent].insert(step.cell);
            }
            std::set<Cell *> crossed;
            if (targetAbove) {
                kept[targetModule].insert(target);
                cone(design, drivers.at(targetModule), formalInputs(target), pathCellOf.at(targetModule),
                     kept[targetModule], crossed);
            }
            Json::array crossedJson;
            for (auto cell : crossed) crossedJson.push_back(name(cell->name));
            out["property_cone_cut_instances"] = crossedJson;

            std::map<Module *, Json::array> keptAssumes, droppedAssumes;
            std::vector<std::pair<Module *, Cell *>> dropped;
            for (auto &entry : assumes) {
                pool<Cell *> local;
                std::set<Cell *> hit;
                cone(design, drivers.at(entry.first), formalInputs(entry.second), pathCellOf.at(entry.first), local, hit);
                if (hit.empty()) {
                    kept[entry.first].insert(entry.second);
                    for (auto cell : local) kept[entry.first].insert(cell);
                    keptAssumes[entry.first].push_back(Json::object{{"cell", name(entry.second->name)},
                                                                     {"src", entry.second->get_src_attribute()}});
                } else {
                    std::string why = "depends on cut instance";
                    for (auto cell : hit) why += " " + name(cell->name);
                    dropped.push_back(entry);
                    droppedAssumes[entry.first].push_back(Json::object{{"cell", name(entry.second->name)},
                                                                        {"src", entry.second->get_src_attribute()}, {"reason", why}});
                }
            }

            // Everything else above the kept instance is freed.
            RTLIL::Selection cut(false, false, design);
            Json::array modulesJson;
            for (auto &step : path) {
                Module *m = step.parent;
                Json::array keptJson, cutJson;
                std::vector<Cell *> toCut;
                for (auto cell : m->cells()) {
                    if (cell->type == ID($scopeinfo)) continue;
                    if (kept[m].count(cell)) {
                        keptJson.push_back(Json::object{{"cell", name(cell->name)}, {"type", name(cell->type)}});
                        continue;
                    }
                    if (flavor(cell) == "assume") continue;  // dropped below
                    toCut.push_back(cell);
                }
                for (auto cell : toCut) {
                    cutJson.push_back(Json::object{{"cell", name(cell->name)}, {"type", name(cell->type)}});
                    cut.select(m, cell);
                }
                modulesJson.push_back(Json::object{{"module", name(m->name)}, {"kept_cells", keptJson}, {"cut_cells", cutJson},
                                                   {"kept_assumes", keptAssumes[m]}, {"dropped_assumes", droppedAssumes[m]}});
            }
            for (auto &entry : dropped) entry.first->remove(entry.second);
            if (!cut.empty()) Pass::call_on_selection(design, cut, "cutpoint");

            // Modules no longer reachable from the top leave the design.
            std::set<Module *> stillReachable;
            {
                std::vector<Module *> todo{top};
                while (!todo.empty()) {
                    Module *m = todo.back(); todo.pop_back();
                    if (!stillReachable.insert(m).second) continue;
                    for (auto cell : m->cells())
                        if (auto child = design->module(cell->type)) todo.push_back(child);
                }
            }
            Json::array removedJson;
            std::vector<Module *> removed;
            for (auto m : design->modules())
                if (!stillReachable.count(m)) removed.push_back(m);
            for (auto m : removed) { removedJson.push_back(name(m->name)); design->remove(m); }
            out["modules"] = modulesJson;
            out["removed_modules"] = removedJson;
            out["changed"] = true;
            write(report, out);
            log("consflow_context: kept %s; %zu module(s) above it edited; %zu module(s) removed.\n",
                name(keptModule->name).c_str(), path.size(), removed.size());
        } catch (const std::exception &error) {
            log_cmd_error("consflow_context: %s\n", error.what());
        }
    }
    static void write(const std::string &report, const Json::object &out) {
        if (report.empty()) return;
        std::ofstream file(report);
        need(bool(file), "cannot write report " + report);
        file << Json(out).dump() << '\n';
        need(bool(file), "cannot write report " + report);
    }
} ModuleContextPass;

PRIVATE_NAMESPACE_END
