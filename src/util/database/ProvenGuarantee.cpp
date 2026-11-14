#include "ProvenGuarantee.h"
#include "util/Sha256.h"
#include <algorithm>

namespace veval::result_validation {
J designIdentities(const J &job) {
    J result = list();
    for (const auto &input : items(job["inputs"])) if (text(input["role"]) != "product")
        append(result, object({{"role", input["role"]}, {"sha256", input["sha256"]},
            {"include_dir_index", input["include_dir_index"]}}));
    return result;
}
std::vector<std::string> premiseIdentities(const J &premises) {
    std::vector<std::string> result;
    for (const auto &p : items(premises)) {
        J row = object();
        for (const auto key : {"kind", "label", "text", "scope", "source_entry", "clock", "clock_edge"}) put(row, key, p[key]);
        if (text(p["kind"]) != "design-binding")
            put(row, "evidence_ref", truth(p["guarantee"]) ? p["guarantee"] : p["evidence_ref"]);
        result.push_back(canonical(row));
    }
    std::sort(result.begin(), result.end()); return result;
}
bool hasGuarantee(const J &result) {
    for (const auto &p : items(result["premises"]))
        if (text(p["kind"]) == "lifted-guarantee") return true;
    return false;
}
std::string guaranteeId(J record) {
    J body = object();
    for (const auto &v : members(record))
        if (v.first != "id" && v.first != "ready_event" && v.first != "used_by" && v.first != "job_id") put(body, v.first, v.second);
    return "lift:" + veval::sha256(canonical(body));
}
const J &guaranteeSupport(const J &record) {
    if (items(record["support"]).size() != 1) throw std::runtime_error("guarantee requires exactly one support attempt");
    return *items(record["support"]).begin();
}
J guaranteeRecord(Database &db, Files &files, const J &premise,
                  const std::string &entry, const std::string &instance) {
    auto need = [](bool ok, const std::string &why) {
        if (!ok) throw std::runtime_error("guarantee: " + why);
    };
    const auto id = text(premise["evidence_ref"]);
    need(!db.rows("SELECT name FROM sqlite_master WHERE type='table' AND name='guarantees'").empty(),
         "no local guarantee records");
    const auto rows = db.rows("SELECT * FROM guarantees WHERE id=?", {str(id)});
    need(rows.size() == 1, "missing record " + id);
    const auto &row = rows.front();
    need(text(row["to_entry"]) == entry && text(row["to_instance"]) == instance,
         "record targets another property or instance");
    auto record = files.json(text(row["record_path"]));
    need(text(record["id"]) == id && guaranteeId(record) == id, "record digest mismatch");
    need(text(record["to"]["instance"]) == instance &&
         text(record["from"]["entry"]) == text(row["from_entry"]) &&
         text(record["from"]["instance"]) == text(row["from_instance"]), "database/record mismatch");
    need(text(record["from"]["entry"]) != entry, "self support is forbidden");
    const auto parent = db.rows("SELECT parent FROM instances WHERE instance=?", {row["from_instance"]});
    need(parent.size() == 1 && text(parent.front()["parent"]) == instance, "support is not a direct child");
    need(text(row["label"]) == text(premise["label"]), "compiled label mismatch");
    for (auto pair : {std::make_pair("sentence", "text"), {"clock", "clock"}, {"clock_edge", "clock_edge"}})
        need(equal(record["to"][pair.first], premise[pair.second]), std::string("compiled ") + pair.second + " mismatch");
    need(record["context_checks"]["ok"].is_true(), "context was not checked");
    need(text(record["mapping"]["kind"]) == "binding-b2", "symeval-path-not-ported");
    need(items(record["support"]).size() == 1 &&
         text(items(record["support"]).begin()->operator[]("attempt")) == text(row["from_attempt"]),
         "support attempt mismatch");
    return record;
}
}
