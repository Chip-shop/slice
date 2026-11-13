#include "LoweringDatabaseWriter.h"
#include "LoweringDatabase.h"
#include "frontend/ElaboratedDesign.h"
#include <sstream>
#include <unistd.h>
#include <util/format_expr.h>
#include <util/json_irep.h>

namespace veval::result_validation {
void checkDatabaseDestination(const fs::path &log) {
    const auto path = log / "consflow.sqlite";
    if (!fs::exists(path))
        return;
    Database db(path);
    if (!db.rows("SELECT 1 FROM qualification_runs LIMIT 1").empty() ||
        !db.rows("SELECT 1 FROM attempts LIMIT 1").empty())
        throw std::runtime_error(
            "lowering database contains verification results; choose a fresh log directory: " +
            path.string());
}
void writeDatabase(const fs::path &log, const lowering::DesignGraph &graph,
                   const std::vector<lowering::PropertyLanding> &transports,
                   const lowering::AssumptionDependencyReport &discharge,
                   const std::vector<lowering::InstanceEdge> &edges,
                   const std::vector<symbolic::Record> &relations,
                   const sva::MonitorSet &sources) {
    auto final = fs::absolute(log / "consflow.sqlite");
    checkDatabaseDestination(log);
    auto pending = final.string() + ".pending." + std::to_string(getpid());
    {
        Database db(pending, true);
        db.begin();
        try {
            db.meta("log", fs::absolute(log).string());
            db.meta("origin", "native-producer");
            db.meta("graph_schema", "consflow-graph/1");
            db.meta("untouched_records", std::to_string(graph.untouchedRecords));
            Files files;
            J config = files.json(log / "effective_config.json"), front = object();
            for (auto key : {"top", "file_order", "include_paths", "defines", "system_verilog"})
                put(front, key, config["frontend"][key]);
            db.meta("source_frontend", canonical(front));
            // Every source entry this run selected, including those refused
            // before transport: routes exist only for transported entries.
            auto kind = [](bool assumption, bool reset) { return reset ? "reset-contract" : assumption ? "assume" : "assert"; };
            for (auto &m : sources.monitors)
                db.exec("INSERT OR IGNORE INTO source_properties VALUES(?,?,?,NULL)",
                        {str(m.property), str(kind(m.isAssumption, m.isResetContract)), str("transported")});
            for (auto &u : sources.unsupported)
                db.exec("INSERT OR IGNORE INTO source_properties VALUES(?,?,?,?)",
                        {str(u.property), str(kind(u.isAssumption, u.isResetContract)), str("refused"), str(u.reason)});
            for (auto &n : graph.nodes) {
                J ps = list(), bs = list();
                for (auto &p : n.premises)
                    append(ps, object({{"assume", str(p.assume)},
                                       {"arrival", str(p.arrival)},
                                       {"grade", str(p.grade)}}));
                for (auto &b : n.fixedBindings)
                    append(bs, json_irept(false).convert_from_irep(b));
                db.node(object({{"instance", str(n.instance)},
                                {"module", str(n.module)},
                                {"depth", num(n.depth)},
                                {"parent", str(n.parent)},
                                {"scope", str(n.scope)},
                                {"environment_profile", str(n.environmentProfile)},
                                {"premises", ps},
                                {"fixed_bindings", bs}}));
            }
            for (auto &r : graph.records) {
                J hops = list();
                for (auto &h : r.route)
                    append(hops, object({{"edge", str(h.edge)},
                                         {"kind", str(h.kind)},
                                         {"relation", str(h.relation)},
                                         {"composite", boolean(h.composite)},
                                         {"span", num(h.span)},
                                         {"detail", str(h.detail)}}));
                db.route(object({{"entry", str(r.entry)},
                                 {"instance", str(r.instance)},
                                 {"result", str(r.result)},
                                 {"stop_reason", str(r.stopReason)},
                                 {"route", hops}}));
            }
            for (auto &t : transports) {
                J signals = list();
                for (auto &s : t.arrived())
                    append(signals, str(s));
                db.arrival(object({{"property", str(t.property)},
                                   {"instance", str(t.instance)},
                                   {"arrived", signals}}));
            }
            db.meta("transport_rows", std::to_string(transports.size()));
            for (auto &item : discharge.records) {
                auto &d = item.second;
                J owners = list();
                for (auto &s : d.discharge)
                    append(owners, object({{"instance", str(s.instance)},
                                           {"status", str(s.status)},
                                           {"property", str(s.property)}}));
                db.discharge(object({{"property", str(d.property)},
                                     {"instance", str(d.instance)},
                                     {"classification", str(d.classification)},
                                     {"granted_over_driven", boolean(d.grantedOverDriven)},
                                     {"discharge", owners}}));
            }
            for (auto &item : discharge.premiseTier) {
                auto pos = item.first.find('\t');
                db.history(object(
                    {{"instance", str(item.first.substr(0, pos))},
                     {"property", str(pos == std::string::npos ? "" : item.first.substr(pos + 1))},
                     {"tier", str(item.second)}}));
            }
            for (auto &r : relations) {
                auto &a = r.antecedent;
                db.relation(
                    object({{"id", str(r.id)},
                            {"schema", str(r.schema)},
                            {"status", str(r.status)},
                            {"instance", str(r.instance)},
                            {"module", str(r.module)},
                            {"source_property", str(r.sourceProperty)},
                            {"source_text", str(r.sourceText)},
                            {"target_text", str(r.targetText)},
                            {"obligation", object({{"status", str(r.obligation.status)}})},
                            {"antecedent", object({{"property", str(a.property)},
                                                   {"instance", str(a.instance)},
                                                   {"role", str(a.role)},
                                                   {"status", str(a.status)},
                                                   {"tier", str(a.tier)}})},
                            {"field", r.fieldEvidence.empty() ? J() : parse(r.fieldEvidence)}}));
            }
            for (auto &e : edges) {
                J bindings = list();
                for (auto &b : e.bindings) {
                    std::ostringstream expression;
                    // Computed terms remain in the typed connection map for
                    // lowering; no qualification reader consumes their text.
                    if (b.kind != lowering::BindingKind::Computed)
                        expression << format(b.parentExpr);
                    append(bindings,
                           object({{"port",
                                    str(frontend::displayName(id2string(b.port.get_identifier())))},
                                   {"parent_expr", str(frontend::displayName(expression.str()))},
                                   {"direction", str(b.isOutput ? "out" : "in")},
                                   {"kind", str(lowering::toString(b.kind))}}));
                }
                db.binding(object({{"instance", str(e.instance)},
                                   {"module", str(e.module)},
                                   {"bindings", bindings}}));
            }
            db.meta("source_bindings_complete", "1");
            db.meta("complete", "1");
            db.commit();
        } catch (...) {
            db.rollback();
            throw;
        }
    }
    fs::rename(pending, final);
}
} // namespace veval::result_validation
