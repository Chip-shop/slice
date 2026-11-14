// Campaign-result persistence. External engines still exchange JSON;
// report/status consume normalized SQLite rows without reopening those files.
#include "../../src/util/database/Json.h"
#include "../../src/util/files/AtomicOutput.h"
#include <sqlite3.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <stdexcept>
#include <sys/wait.h>

namespace fs = std::filesystem;
using namespace veval::result_validation;
namespace {
const J null;
const J& at(const J& j, const std::string& key) {
    if (!j.is_object()) return null;
    const auto& o = to_json_object(j);
    const auto found = o.find(key);
    return found == o.end() ? null : found->second;
}
std::string txt(const J& j) {
    if (j.is_null()) return {};
    if (!j.is_string()) throw std::runtime_error("expected string scalar");
    return j.value;
}
std::string get(const J& j, const std::string& key) { return txt(at(j, key)); }
J number(const J& j) {
    if (j.is_null()) return j;
    if (!j.is_number()) throw std::runtime_error("expected number scalar");
    double d = std::stod(j.value);
    if (!std::isfinite(d) || d < 0) throw std::runtime_error("invalid negative/nonfinite cost");
    return j;
}
J booleanOrNull(const J& j) {
    if (!j.is_null() && !j.is_boolean()) throw std::runtime_error("expected boolean scalar");
    return j;
}
const json_arrayt& array(const J& j) {
    static const json_arrayt empty;
    if (j.is_null()) return empty;
    if (!j.is_array()) throw std::runtime_error("expected array");
    return to_json_array(j);
}
std::string required(const J& j, const std::string& key) {
    auto s = get(j, key);
    if (s.empty()) throw std::runtime_error("missing required field " + key);
    return s;
}
J load(const fs::path& path) {
    try {
        std::ifstream in(path, std::ios::binary);
        if (!in) throw std::runtime_error("unreadable file");
        // Only control/measurement documents, never netlist snapshots.
        const std::string value{std::istreambuf_iterator<char>(in), {}};
        if (in.bad()) throw std::runtime_error("read failed");
        return parse(value);
    } catch (const std::exception& e) {
        throw std::runtime_error(path.string() + ": " + e.what());
    }
}
bool sameScalar(const J& a,const J& b) {
    if((a.is_number()||a.is_boolean()) && (b.is_number()||b.is_boolean())) {
        auto value=[](const J& j){return j.is_boolean()?(j.is_true()?1.0:0.0):std::stod(j.value);};
        return value(a)==value(b);
    }
    return a==b;
}
void sameRow(const std::vector<J>& a,const std::vector<J>& b,const std::string& description) {
    if(a.size()!=b.size())throw std::runtime_error("row width mismatch: "+description);
    for(size_t i=0;i<a.size();++i)if(!sameScalar(a[i],b[i]))throw std::runtime_error("conflicting existing "+description);
}
class DB {
    sqlite3* db = nullptr;
public:
    explicit DB(const fs::path& path, bool create = false) {
        if (create && !path.parent_path().empty()) fs::create_directories(path.parent_path());
        if (sqlite3_open_v2(path.c_str(), &db, SQLITE_OPEN_READWRITE |
                           (create ? SQLITE_OPEN_CREATE : 0), nullptr) != SQLITE_OK) {
            std::string error = db ? sqlite3_errmsg(db) : "open failed";
            if (db) sqlite3_close(db);
            throw std::runtime_error(path.string() + ": " + error);
        }
        sqlite3_busy_timeout(db, 5000);
        exec("PRAGMA foreign_keys=ON");
    }
    ~DB() { sqlite3_close(db); }
    std::vector<std::vector<J>> rows(const std::string& sql, const std::vector<J>& values = {}) {
        sqlite3_stmt* raw = nullptr;
        if (sqlite3_prepare_v2(db, sql.c_str(), -1, &raw, nullptr) != SQLITE_OK)
            throw std::runtime_error("SQLite prepare: " + std::string(sqlite3_errmsg(db)));
        struct Guard { sqlite3_stmt* p; ~Guard() { sqlite3_finalize(p); } } guard{raw};
        if (sqlite3_bind_parameter_count(raw) != int(values.size())) throw std::runtime_error("SQL argument count");
        for (size_t i = 0; i < values.size(); ++i) {
            const auto& v = values[i]; int rc;
            if (v.is_null()) rc = sqlite3_bind_null(raw, i + 1);
            else if (v.is_boolean()) rc = sqlite3_bind_int(raw, i + 1, v.is_true());
            else if (v.is_number()) rc = sqlite3_bind_double(raw, i + 1, std::stod(v.value));
            else if (v.is_string()) rc = sqlite3_bind_text(raw, i + 1, v.value.data(), v.value.size(), SQLITE_TRANSIENT);
            else throw std::runtime_error("only SQL scalar values allowed");
            if (rc != SQLITE_OK) throw std::runtime_error("SQLite bind failed");
        }
        std::vector<std::vector<J>> out; int status;
        while ((status = sqlite3_step(raw)) == SQLITE_ROW) {
            std::vector<J> row;
            for (int c = 0; c < sqlite3_column_count(raw); ++c) {
                if (sqlite3_column_type(raw, c) == SQLITE_NULL) row.push_back(null);
                else if (sqlite3_column_type(raw, c) == SQLITE_INTEGER)
                    row.push_back(json_numbert(std::to_string(sqlite3_column_int64(raw, c))));
                else if (sqlite3_column_type(raw, c) == SQLITE_FLOAT) row.push_back(num(sqlite3_column_double(raw, c)));
                else row.push_back(str(std::string(reinterpret_cast<const char*>(sqlite3_column_text(raw, c)), sqlite3_column_bytes(raw, c))));
            }
            out.push_back(std::move(row));
        }
        if (status != SQLITE_DONE) throw std::runtime_error("SQLite step: " + std::string(sqlite3_errmsg(db)));
        return out;
    }
    void exec(const std::string& sql, const std::vector<J>& args = {}) { rows(sql, args); }
    J id() { return rows("SELECT last_insert_rowid()")[0][0]; }
};
const char* schema = R"SQL(
CREATE TABLE runs(id INTEGER PRIMARY KEY,name TEXT NOT NULL,origin TEXT NOT NULL CHECK(origin IN('fresh','historical')),commit_id TEXT NOT NULL,manifest_root TEXT NOT NULL,manifest_sha TEXT NOT NULL,UNIQUE(name,origin,manifest_root));
CREATE TABLE jobs(id INTEGER PRIMARY KEY,run_id INTEGER NOT NULL REFERENCES runs,design TEXT NOT NULL,generation TEXT NOT NULL,arm TEXT NOT NULL,work_id TEXT NOT NULL,which_attempt TEXT NOT NULL,job_id TEXT,source_entry TEXT,instance TEXT,label TEXT,depth INTEGER,eligibility TEXT,engine TEXT,method TEXT,solver TEXT,timeout_s REAL,memory_gb REAL,sentence_sha TEXT,job_sha TEXT,UNIQUE(run_id,design,generation,arm,work_id,which_attempt));
CREATE TABLE attempts(id INTEGER PRIMARY KEY,job_fk INTEGER NOT NULL REFERENCES jobs,attempt_id TEXT NOT NULL,outcome TEXT NOT NULL,verdict TEXT,method TEXT,status_token TEXT,reason_code TEXT,reason_text TEXT,bound_value REAL,bound_unit TEXT,elapsed_s REAL,budget_s REAL,started_utc TEXT,finished_utc TEXT,peak_memory_kb REAL,memory_basis TEXT,memory_status TEXT,result_sha TEXT NOT NULL,UNIQUE(job_fk,attempt_id));
CREATE TABLE operations(id INTEGER PRIMARY KEY,run_id INTEGER REFERENCES runs,operation_key TEXT NOT NULL,sequence INTEGER NOT NULL,design TEXT,generation TEXT,arm TEXT,phase TEXT,status TEXT,cleanup_confirmed INTEGER,wall_s REAL,returncode INTEGER,timeout_s REAL,memory_gb REAL,command_sha TEXT,command_relative TEXT,reason TEXT,UNIQUE(run_id,operation_key,sequence));
CREATE UNIQUE INDEX pilot_stage ON operations(operation_key) WHERE run_id IS NULL;
CREATE TABLE assessments(id INTEGER PRIMARY KEY,run_id INTEGER NOT NULL REFERENCES runs,design TEXT NOT NULL,generation TEXT NOT NULL,arm TEXT NOT NULL,kind TEXT NOT NULL,record_key TEXT NOT NULL,source_entry TEXT,instance TEXT,attempt_id TEXT,status TEXT,tier TEXT,eligible INTEGER,highest_refuted TEXT,root_confirmed INTEGER,cost_s REAL,completed INTEGER,source_sha TEXT NOT NULL,UNIQUE(run_id,design,generation,arm,kind,record_key));
CREATE TABLE assessment_details(assessment_fk INTEGER NOT NULL REFERENCES assessments,kind TEXT NOT NULL,ordinal INTEGER NOT NULL,related_id TEXT,reason TEXT,tier TEXT,eligible INTEGER,status TEXT,PRIMARY KEY(assessment_fk,kind,ordinal));
CREATE TABLE artifacts(id INTEGER PRIMARY KEY,run_id INTEGER NOT NULL REFERENCES runs,owner_kind TEXT NOT NULL,owner_id INTEGER NOT NULL,role TEXT NOT NULL,ordinal INTEGER NOT NULL,original_path TEXT NOT NULL,relative_path TEXT,sha256 TEXT,retention TEXT NOT NULL,UNIQUE(run_id,owner_kind,owner_id,role,ordinal));
PRAGMA user_version=1;
)SQL";
// SQL source is a fixed schema, split only on its own statement terminators.
void createSchema(DB& db) {
    std::stringstream input(schema); std::string statement;
    while (std::getline(input, statement, ';')) if (statement.find_first_not_of(" \n\t") != std::string::npos) db.exec(statement);
}
void checkSchema(DB& db) {
    if (db.rows("PRAGMA user_version")[0][0].value != "1") throw std::runtime_error("unsupported experiment-store schema");
    db.exec("CREATE TABLE IF NOT EXISTS execution_versions(owner TEXT,id INTEGER,commit_id TEXT NOT NULL,PRIMARY KEY(owner,id))");
}
using Options = std::map<std::string, std::string>;
std::string option(const Options& args, const std::string& key, bool mandatory = true) {
    auto it = args.find(key);
    if (it == args.end() || it->second.empty()) {
        if (mandatory) throw std::runtime_error("missing --" + key);
        return {};
    }
    return it->second;
}
bool selected(const std::string& actual, const std::string& filter) { return filter.empty() || actual == filter; }
struct Import {
    DB& db; fs::path root, legacy; std::string origin, designFilter, armFilter; J runId;
    J manifest, state;
    std::map<std::string, J> cached;
    fs::path mapped(const std::string& original) const {
        fs::path p(relocatedPath(original));
        if (p.is_relative()) p = root / p;
        auto normal = p.lexically_normal();
        auto rel = normal.lexically_relative(legacy);
        if (!rel.empty() && *rel.begin() != "..") normal = (root / rel).lexically_normal();
        rel = normal.lexically_relative(root);
        if (rel.empty() || rel.is_absolute() || *rel.begin() == "..")
            throw std::runtime_error("artifact outside registered run root: " + original);
        // Do not follow aliases outside the selected root.
        auto real = fs::weakly_canonical(normal).lexically_relative(fs::weakly_canonical(root));
        if (real.empty() || real.is_absolute() || *real.begin() == "..")
            throw std::runtime_error("artifact symlink escapes run: " + original);
        return normal;
    }
    std::string relative(const fs::path& p) const { return p.lexically_relative(root).generic_string(); }
    J read(const fs::path& p) {
        auto key = p.string(); auto it = cached.find(key);
        if (it != cached.end()) return it->second;
        J j = load(p); cached.emplace(key, j); return j;
    }
    void artifact(const std::string& owner, const J& ownerId, const std::string& role,
                  int ordinal, const std::string& original, const std::string& digest,
                  const std::string& retention = "exchange") {
        if (original.empty()) return;
        auto rel = relative(mapped(original));
        auto prior = db.rows("SELECT original_path,relative_path,sha256,retention FROM artifacts WHERE run_id=? AND owner_kind=? AND owner_id=? AND role=? AND ordinal=?",
                             {runId,str(owner),ownerId,str(role),num(ordinal)});
        std::vector<J> row{str(original),str(rel),str(digest),str(retention)};
        if (!prior.empty()) {
            if (prior[0] != row) throw std::runtime_error("conflicting artifact registration: " + original);
            return;
        }
        db.exec("INSERT INTO artifacts(run_id,owner_kind,owner_id,role,ordinal,original_path,relative_path,sha256,retention) VALUES(?,?,?,?,?,?,?,?,?)",
                {runId,str(owner),ownerId,str(role),num(ordinal),str(original),str(rel),str(digest),str(retention)});
    }
    Import(DB& d, const fs::path& p, const Options& args)
        : db(d), root(fs::absolute(p).lexically_normal()), origin(option(args,"origin")),
          designFilter(option(args,"design",false)),armFilter(option(args,"arm",false)) {
        if (origin != "fresh" && origin != "historical") throw std::runtime_error("invalid origin");
        manifest = read(root / "manifest.json"); state = read(root / "state.json");
        const auto pathMap = get(at(manifest,"environment"),"CONSFLOW_PATH_MAP");
        if (!pathMap.empty()) setenv("CONSFLOW_PATH_MAP",pathMap.c_str(),1);
        legacy = fs::path(required(manifest,"output")).lexically_normal();
        if (!legacy.is_absolute()) throw std::runtime_error("manifest output must be absolute");
        auto digest = required(state,"manifest_sha256"); // Recorded provenance, not rehashed.
        std::string name = legacy.filename().string();
        auto prior = db.rows("SELECT id,commit_id,manifest_sha FROM runs WHERE name=? AND origin=? AND manifest_root=?",
                             {str(name),str(origin),str(legacy.string())});
        if (!prior.empty()) {
            if (prior[0][1].value != get(manifest,"commit") || prior[0][2].value != digest)
                throw std::runtime_error("conflicting imported run identity");
            runId = prior[0][0];
        } else {
            db.exec("INSERT INTO runs(name,origin,commit_id,manifest_root,manifest_sha) VALUES(?,?,?,?,?)",
                    {str(name),str(origin),str(get(manifest,"commit")),str(legacy.string()),str(digest)});
            runId = db.id();
        }
        artifact("run",runId,"manifest",0,(root/"manifest.json").string(),digest,"input");
    }
    J job(const std::string& design, const J& row, const std::string& which) {
        const auto arm = required(row,"arm"), work = required(row,"id");
        // Replay re-solves arrive as `replay-<arm>'; they were generated with
        // the arm they replay.
        const auto generation = (arm == "ablation" || arm == "replay-ablation") ? "isolation" : "full";
        const auto& ref = at(row,which == "retry" ? "retry_job" : "job");
        J j; std::string digest, original;
        if (!ref.is_null()) {
            original = required(ref,"path"); auto p = mapped(original);
            digest = get(ref,"sha256");
            j = read(p);
            if (get(j,"schema") != "consflow-job/2") throw std::runtime_error("unsupported Job schema");
        }
        const auto& target = at(j,"target"); const auto& candidate = at(row,"candidate"); const auto& engine = at(j,"engine");
        const std::vector<J> values{runId,str(design),str(generation),str(arm),str(work),str(which),at(j,"job_id"),at(row,"source_entry"),
                 at(target,"instance").is_null()?at(candidate,"instance"):at(target,"instance"),at(target,"label"),
                 number(at(candidate,"relative_depth")),at(row,"status"),at(engine,"name"),at(engine,"method"),at(engine,"solver"),
                 number(at(engine,"timeout_s")),number(at(engine,"memory_gb")),at(target,"sentence_sha256"),str(digest)};
        auto prior=db.rows("SELECT id,run_id,design,generation,arm,work_id,which_attempt,job_id,source_entry,instance,label,depth,eligibility,engine,method,solver,timeout_s,memory_gb,sentence_sha,job_sha FROM jobs WHERE run_id=? AND design=? AND generation=? AND arm=? AND work_id=? AND which_attempt=?",
                           {runId,str(design),str(generation),str(arm),str(work),str(which)});
        if(!prior.empty()) {auto row=prior[0];const auto id=row.front();row.erase(row.begin());sameRow(row,values,"Job: "+work);return id;}
        db.exec("INSERT INTO jobs(run_id,design,generation,arm,work_id,which_attempt,job_id,source_entry,instance,label,depth,eligibility,engine,method,solver,timeout_s,memory_gb,sentence_sha,job_sha) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",values);
        J id = db.id();
        if (!original.empty()) artifact("job",id,"job",0,original,digest,"input");
        return id;
    }
    void version(const std::string& owner, const J& id, const std::string& commit) {
        db.exec("INSERT OR IGNORE INTO execution_versions VALUES(?,?,?)", {str(owner),id,str(commit)});
        sameRow(db.rows("SELECT commit_id FROM execution_versions WHERE owner=? AND id=?",{str(owner),id})[0],
                {str(commit)},"execution version");
    }
    void result(const J& jobId, const J& reference, const std::string& commit) {
        const auto original = required(reference,"path"); const auto path = mapped(original);
        const auto digest = get(reference,"sha256");
        const auto r = read(path);
        if (get(r,"schema") != "consflow-result/2") throw std::runtime_error("unsupported Result schema");
        const auto attempt = required(at(r,"identity"),"attempt_id");
        auto targetJob = db.rows("SELECT job_id FROM jobs WHERE id=?",{jobId})[0][0];
        if (targetJob.is_null() || targetJob.value != required(at(r,"identity"),"job_id")) throw std::runtime_error("Result/Job identity mismatch");
        const auto outcome = required(r,"outcome"), verdict = get(r,"verdict");
        if (outcome != "completed" && outcome != "error" && outcome != "unsupported" && outcome != "not-run") throw std::runtime_error("invalid outcome");
        if (!verdict.empty() && verdict != "proved" && verdict != "refuted" && verdict != "unknown" && verdict != "bounded-clean") throw std::runtime_error("invalid verdict");
        if (outcome != "completed" && !verdict.empty()) throw std::runtime_error("non-completed Result has verdict");
        const auto& timing = at(r,"timing"); const auto& memory = at(at(r,"resources"),"peak_memory");
        const auto& evidence = at(r,"evidence"); const auto& reason = at(r,"reason"); const auto& bound = at(evidence,"bound");
        const std::vector<J> values{jobId,str(attempt),str(outcome),at(r,"verdict"),at(evidence,"method_token"),at(evidence,"status_token"),at(reason,"code"),at(reason,"text"),
                 number(at(bound,"value")),at(bound,"unit"),number(at(timing,"elapsed_s")),number(at(timing,"budget_s")),at(timing,"started_utc"),at(timing,"finished_utc"),
                 number(at(memory,"value_kb")),at(memory,"measure"),at(memory,"status"),str(digest)};
        auto prior=db.rows("SELECT job_fk,attempt_id,outcome,verdict,method,status_token,reason_code,reason_text,bound_value,bound_unit,elapsed_s,budget_s,started_utc,finished_utc,peak_memory_kb,memory_basis,memory_status,result_sha FROM attempts WHERE job_fk=? AND attempt_id=?",{jobId,str(attempt)});
        if(!prior.empty()) {
            // SQLite INTEGER/REAL representations can differ; scalar semantic equality.
            sameRow(prior[0],values,"attempt: "+attempt);
            version("attempt",db.rows("SELECT id FROM attempts WHERE job_fk=? AND attempt_id=?",{jobId,str(attempt)})[0][0],commit);
            return;
        }
        db.exec("INSERT INTO attempts(job_fk,attempt_id,outcome,verdict,method,status_token,reason_code,reason_text,bound_value,bound_unit,elapsed_s,budget_s,started_utc,finished_utc,peak_memory_kb,memory_basis,memory_status,result_sha) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",values);
        const auto id = db.id(); artifact("attempt",id,"result",0,original,digest);
        version("attempt",id,commit);
        // The request is a retained semantic input; check its Job identity. Hashes remain recorded provenance.
        const auto& request = at(r,"request");
        const auto requestPath = mapped(required(request,"path"));
        if (get(read(requestPath),"job_id") != targetJob.value)
            throw std::runtime_error("request identity mismatch");
        artifact("attempt",id,"request",0,required(request,"path"),required(request,"sha256"),"input");
    }
    void queues() {
        if (!at(state,"queues").is_object()) return;
        for (const auto& entry : to_json_object(at(state,"queues"))) {
            if (!selected(entry.first,designFilter)) continue;
            const auto path = mapped(required(entry.second,"path"));
            // Queue digest is provenance; import does not hash files again.
            const auto queue = read(path);
            if (get(queue,"schema") != "consflow-experiment-queue/1") throw std::runtime_error("unsupported queue schema");
            for (const auto& row : array(at(queue,"rows"))) {
                const auto arm = required(row,"arm");
                if (!selected(arm,armFilter)) continue;
                for (const auto& which : {std::string("first"),std::string("retry")}) {
                    const auto& ref = at(row,which=="first"?"job":"retry_job");
                    if (which == "retry" && ref.is_null()) continue;
                    const auto id = job(entry.first,row,which);
                    const auto key = entry.first + '/' + arm + '/' + required(row,"id") + '/' + which;
                    for (const auto& operation : array(at(at(state,"operations"),key))) {
                        // Import every recorded attempt (including non-adopted evidence),
                        // never infer a solver Result from the command status.
                        for (const auto* field : {"outputs","evidence"}) {
                            for (const auto& r : array(at(operation,field))) {
                                if (fs::path(get(r,"path")).filename()=="result.json")
                                    result(id,r,get(operation,"execution_commit").empty()?get(manifest,"commit"):get(operation,"execution_commit"));
                            }
                        }
                    }
                }
            }
        }
    }
    J assessment(const std::string& design, const std::string& arm, const std::string& kind,
                 const std::string& key, const J& row, const std::string& digest) {
        const std::vector<J> values{runId,str(design),str(arm=="ablation"?"isolation":"full"),str(arm),str(kind),str(key),at(row,"source"),at(row,"instance"),at(row,"attempt"),at(row,"status"),at(row,"tier"),booleanOrNull(at(row,"eligible")),at(row,"highest"),booleanOrNull(at(row,"root_confirmed")),number(at(row,"cost_s")),booleanOrNull(at(row,"complete")),str(digest)};
        auto prior=db.rows("SELECT id,run_id,design,generation,arm,kind,record_key,source_entry,instance,attempt_id,status,tier,eligible,highest_refuted,root_confirmed,cost_s,completed,source_sha FROM assessments WHERE run_id=? AND design=? AND generation=? AND arm=? AND kind=? AND record_key=?",
                           {runId,str(design),str(arm=="ablation"?"isolation":"full"),str(arm),str(kind),str(key)});
        if(!prior.empty()) {auto row=prior[0];const auto id=row.front();row.erase(row.begin());sameRow(row,values,"assessment: "+key);return id;}
        db.exec("INSERT INTO assessments(run_id,design,generation,arm,kind,record_key,source_entry,instance,attempt_id,status,tier,eligible,highest_refuted,root_confirmed,cost_s,completed,source_sha) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",values);
        return db.id();
    }
    void detail(const J& assessmentId, const std::string& kind, int ordinal,
                const J& related, const J& reason, const J& tier = null, const J& eligible = null, const J& status = null) {
        const std::vector<J> args{assessmentId,str(kind),num(ordinal),related,reason,tier,booleanOrNull(eligible),status};
        auto prior=db.rows("SELECT assessment_fk,kind,ordinal,related_id,reason,tier,eligible,status FROM assessment_details WHERE assessment_fk=? AND kind=? AND ordinal=?",{assessmentId,str(kind),num(ordinal)});
        if(!prior.empty()) {sameRow(prior[0],args,"assessment detail");return;}
        db.exec("INSERT INTO assessment_details(assessment_fk,kind,ordinal,related_id,reason,tier,eligible,status) VALUES(?,?,?,?,?,?,?,?)",args);
    }
    void qualification(const std::string& design, const std::string& arm, const std::string& operation,
                       const fs::path& path, const std::string& digest, const std::string& original) {
        const auto ledger = read(path);
        if (get(ledger,"schema") != "consflow-lift/1") throw std::runtime_error("unsupported qualification schema");
        for (const auto& proof : array(at(ledger,"proof_nodes"))) {
            const auto& d2 = at(proof,"d2");
            const auto row = object({{"source",at(proof,"source")},{"instance",at(proof,"instance")},{"attempt",at(proof,"attempt_ref")},
                                     {"eligible",at(d2,"eligible")},{"tier",at(d2,"tier")}});
            const auto id = assessment(design,arm,"qualification-proof",operation+':'+required(proof,"proof_id"),row,digest);
            int ordinal=0;
            for (const auto& reason : array(at(d2,"reasons"))) detail(id,"reason",ordinal++,null,reason);
            ordinal=0;
            for (const auto& support : array(at(d2,"support"))) detail(id,"support",ordinal++,support,null);
            ordinal=0;
            for (const auto& support : array(at(d2,"support_qualification")))
                detail(id,"support-qualification",ordinal++,at(support,"proof_id"),at(support,"reason"),at(support,"tier"),at(support,"eligible"),at(support,"status"));
            artifact("assessment",id,"qualification",0,original,digest);
        }
        for (const auto& property : array(at(ledger,"properties"))) {
            for (const auto& a : array(at(property,"arms"))) {
                if (get(a,"arm_id") != arm) continue;
                const auto& source = at(a,"source"); const auto& used = at(source,"used_landing");
                const auto row=object({{"source",at(property,"entry")},{"instance",at(used,"instance")},{"attempt",at(used,"attempt")},
                                       {"status",at(source,"status")},{"tier",at(source,"tier")}});
                const auto id=assessment(design,arm,"qualification-source",operation+':'+required(property,"entry"),row,digest);
                if (!at(source,"reason").is_null()) detail(id,"reason",0,null,at(source,"reason"));
            }
        }
    }
    void replay(const std::string& design,const std::string& arm,const std::string& operation,
                const fs::path& path,const std::string& digest,const std::string& original,
                const std::string& commit) {
        const auto ledger=read(path);
        if (get(ledger,"schema")!="consflow-lift-replay/1") throw std::runtime_error("unsupported replay schema: "+get(ledger,"schema"));
        int index=0;
        for (const auto& chain:array(at(ledger,"chains"))) {
            const auto& candidate=at(chain,"candidate");
            const auto row=object({{"source",at(chain,"entry")},{"instance",at(chain,"instance")},{"attempt",at(candidate,"attempt_id")},
                                   {"status",at(at(chain,"source_effect"),"source_status")},{"highest",at(chain,"highest_refuted")},
                                   {"root_confirmed",at(at(chain,"root_context"),"confirmed")},{"cost_s",at(chain,"cost_s")},{"complete",at(ledger,"complete")}});
            const auto id=assessment(design,arm,"replay-chain",operation+':'+std::to_string(index++),row,digest);
            if (!at(chain,"stop_reason").is_null()) detail(id,"reason",0,null,at(chain,"stop_reason"));
            if (!at(chain,"stop_note").is_null()) detail(id,"stop-note",0,null,at(chain,"stop_note"));
            if (!at(chain,"stopped_at").is_null()) detail(id,"stopped-at",0,at(chain,"stopped_at"),null);
            int step=0;
            for (const auto& rung:array(at(chain,"ladder"))) {
                detail(id,"ancestor",step++,at(rung,"instance"),at(rung,"reason"),at(rung,"tier"),null,at(rung,"verdict"));
                if(get(rung,"job_file").empty() || get(rung,"result_ref").empty()) continue;
                // Replay re-solves are a separate arm; never inflate local coverage.
                const auto jobRef=object({{"path",at(rung,"job_file")}});
                const auto resultRef=object({{"path",at(rung,"result_ref")}});
                const auto metadata=object({{"arm",str("replay-"+arm)},{"id",at(rung,"job_id")},
                    {"source_entry",at(chain,"entry")},{"status",str("ready")},{"job",jobRef},
                    {"candidate",object({{"instance",at(rung,"instance")}})}});
                const auto jobId=job(design,metadata,"ancestor"); result(jobId,resultRef,commit);
                detail(id,"ancestor-result",step-1,at(rung,"attempt_id"),null,null,null,at(rung,"source"));
            }
            artifact("assessment",id,"replay",0,original,digest);
        }
        const auto& sources=at(ledger,"source_states");
        if (sources.is_object()) {
            for (const auto& entry:to_json_object(sources)) {
                J row=object({{"source",str(entry.first)},{"status",entry.second.is_string()?entry.second:at(entry.second,"status")}});
                assessment(design,arm,"replay-source",operation+':'+entry.first,row,digest);
            }
        } else if (sources.is_array()) {
            for (const auto& entry:to_json_array(sources)) {
                const auto source=get(entry,"entry").empty()?get(entry,"source_entry"):get(entry,"entry");
                J row=object({{"source",str(source)},{"status",at(entry,"status")}});
                assessment(design,arm,"replay-source",operation+':'+source,row,digest);
            }
        }
    }
    void operations() {
        const auto& all=at(state,"operations");
        if (!all.is_object()) throw std::runtime_error("state operations must be object");
        for (const auto& entry:to_json_object(all)) {
            std::vector<std::string> parts; std::stringstream words(entry.first); std::string word;
            while(std::getline(words,word,'/')) parts.push_back(word);
            if (parts.size()<2 || !selected(parts[0],designFilter)) continue;
            const auto& arm=parts[1];
            const bool isArm=arm=="local" || arm=="all-depth" || arm=="ablation" || arm=="direct";
            if (!armFilter.empty() && (!isArm || arm!=armFilter)) continue;
            const std::string generation=isArm?(arm=="ablation"?"isolation":"full"):
                ((arm=="ports-only" || arm=="full" || arm=="isolation")?arm:"");
            int sequence=0;
            for(const auto& row:array(entry.second)) {
                const auto directory=mapped(required(row,"directory"));
                const auto commandPath=directory/"command.json";
                // This pilot does not import the legacy command-receipt digest.
                // No fresh per-file hash work is needed for these summary rows.
                J command; std::string digest;
                if(fs::exists(commandPath)) command=read(commandPath);
                auto prior=db.rows("SELECT id,status,cleanup_confirmed,wall_s,returncode,timeout_s,memory_gb,command_sha,command_relative,reason FROM operations WHERE run_id=? AND operation_key=? AND sequence=?",
                                   {runId,str(entry.first),num(sequence)});
                J id;
                if(!prior.empty()) {
                    // A later import may observe the same operation finishing.
                    if(prior[0][1].value=="success") {
                        std::vector<J> stored(prior[0].begin()+1,prior[0].end());
                        const std::vector<J> current{at(row,"status"),booleanOrNull(at(row,"cleanup_confirmed")),number(at(row,"wall_s")),at(command,"returncode"),number(at(command,"timeout_s")),number(at(command,"memory_gb")),str(digest),str(fs::exists(commandPath)?relative(commandPath):""),at(row,"reason")};
                        sameRow(stored,current,"completed operation: "+entry.first);
                    }
                    id=prior[0][0];
                    db.exec("UPDATE operations SET status=?,cleanup_confirmed=?,wall_s=?,returncode=?,command_sha=?,reason=? WHERE id=?",
                            {at(row,"status"),booleanOrNull(at(row,"cleanup_confirmed")),number(at(row,"wall_s")),at(command,"returncode"),str(digest),at(row,"reason"),id});
                } else {
                    db.exec("INSERT INTO operations(run_id,operation_key,sequence,design,generation,arm,phase,status,cleanup_confirmed,wall_s,returncode,timeout_s,memory_gb,command_sha,command_relative,reason) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                            {runId,str(entry.first),num(sequence),str(parts[0]),str(generation),str(isArm?arm:""),str(isArm && parts.size()>3 && (parts.back()=="first" || parts.back()=="retry") ? parts.back() : (parts.size()>2?parts[2]:parts[1])),
                             at(row,"status"),booleanOrNull(at(row,"cleanup_confirmed")),number(at(row,"wall_s")),at(command,"returncode"),number(at(command,"timeout_s")),
                             number(at(command,"memory_gb")),str(digest),str(fs::exists(commandPath)?relative(commandPath):""),at(row,"reason")});
                    id=db.id();
                }
                version("operation",id,get(row,"execution_commit").empty()?get(manifest,"commit"):get(row,"execution_commit"));
                // These labels are deterministic from the immutable operation key,
                // including corrections of an earlier pilot's metadata-only mapping.
                db.exec("UPDATE operations SET generation=?,phase=? WHERE id=?",{str(generation),str(isArm && parts.size()>3 && (parts.back()=="first" || parts.back()=="retry") ? parts.back() : (parts.size()>2?parts[2]:parts[1])),id});
                if(fs::exists(commandPath)) artifact("operation",id,"command",0,commandPath.string(),digest);
                if(get(row,"status")=="success" && parts.size()>2 && (parts[2]=="qualify" || parts[2]=="replay")) {
                    for(const auto& ref:array(at(row,"outputs"))) {
                        const auto original=get(ref,"path"); const auto filename=fs::path(original).filename().string();
                        if(filename!=(parts[2]=="qualify"?"lift.json":"replay.json")) continue;
                        const auto path=mapped(original); const auto digest=get(ref,"sha256");
                        const auto operation=entry.first+'#'+std::to_string(sequence);
                        if(parts[2]=="qualify") qualification(parts[0],arm,operation,path,digest,original);
                        else replay(parts[0],arm,operation,path,digest,original,
                                    get(row,"execution_commit").empty()?get(manifest,"commit"):get(row,"execution_commit"));
                    }
                }
                ++sequence;
            }
        }
    }
    void execute() { queues(); operations(); }
};
std::string csv(const J& value) {
    if (value.is_null()) return {};
    std::string out="\"";
    for(char c:value.value) out+=c=='"'?"\"\"":std::string(1,c);
    return out+'"';
}
void writeQuery(DB& db,const fs::path& out,const std::string& header,const std::string& query) {
    const auto rows=db.rows(query);
    veval::util::writeAtomic(out.string(),[&](std::ostream& stream){
        stream<<header<<'\n';
        for(const auto& row:rows) {
            bool first=true;
            for(const auto& cell:row) { if(!first)stream<<',';stream<<csv(cell);first=false; }
            stream<<'\n';
        }
    });
}
void report(DB& db,const fs::path& out) {
    fs::create_directories(out);
    writeQuery(db,out/"attempts.csv","run,origin,design,generation,arm,work_id,which_attempt,job_id,source_entry,instance,attempt_id,outcome,verdict,method,bound_value,bound_unit,elapsed_s,budget_s,peak_memory_kb,memory_basis,memory_status,reason_code,reason_text,execution_commit",
               "SELECT r.name,r.origin,j.design,j.generation,j.arm,j.work_id,j.which_attempt,j.job_id,j.source_entry,j.instance,a.attempt_id,a.outcome,a.verdict,a.method,a.bound_value,a.bound_unit,a.elapsed_s,a.budget_s,a.peak_memory_kb,a.memory_basis,a.memory_status,a.reason_code,a.reason_text,v.commit_id FROM attempts a JOIN jobs j ON j.id=a.job_fk JOIN runs r ON r.id=j.run_id LEFT JOIN execution_versions v ON v.owner='attempt' AND v.id=a.id ORDER BY r.id,j.design,j.generation,j.arm,j.work_id,j.which_attempt,a.attempt_id");
    writeQuery(db,out/"assessments.csv","run,origin,design,generation,arm,kind,source_entry,instance,attempt_id,status,tier,eligible,highest_refuted,root_confirmed,cost_s,complete",
               "SELECT r.name,r.origin,a.design,a.generation,a.arm,a.kind,a.source_entry,a.instance,a.attempt_id,a.status,a.tier,a.eligible,a.highest_refuted,a.root_confirmed,a.cost_s,a.completed FROM assessments a JOIN runs r ON r.id=a.run_id ORDER BY r.id,a.design,a.arm,a.kind,a.record_key");
    writeQuery(db,out/"operations.csv","run,origin,design,generation,arm,operation_key,sequence,phase,status,cleanup_confirmed,wall_s,returncode,timeout_s,memory_gb,reason,execution_commit",
               "SELECT r.name,r.origin,o.design,o.generation,o.arm,o.operation_key,o.sequence,o.phase,o.status,o.cleanup_confirmed,o.wall_s,o.returncode,o.timeout_s,o.memory_gb,o.reason,v.commit_id FROM operations o LEFT JOIN runs r ON r.id=o.run_id LEFT JOIN execution_versions v ON v.owner='operation' AND v.id=o.id ORDER BY o.id");
    writeQuery(db,out/"jobs.csv","run,origin,design,generation,arm,work_id,which_attempt,job_id,source_entry,instance,depth,eligibility,engine,method,solver,timeout_s,memory_gb",
               "SELECT r.name,r.origin,j.design,j.generation,j.arm,j.work_id,j.which_attempt,j.job_id,j.source_entry,j.instance,j.depth,j.eligibility,j.engine,j.method,j.solver,j.timeout_s,j.memory_gb FROM jobs j JOIN runs r ON r.id=j.run_id ORDER BY j.id");
    writeQuery(db,out/"artifacts.csv","run,origin,owner_kind,owner_id,role,ordinal,original_path,relative_path,sha256,retention",
               "SELECT r.name,r.origin,a.owner_kind,a.owner_id,a.role,a.ordinal,a.original_path,a.relative_path,a.sha256,a.retention FROM artifacts a JOIN runs r ON r.id=a.run_id ORDER BY a.id");
    writeQuery(db,out/"assessment-details.csv","assessment_id,kind,ordinal,related_id,reason,tier,eligible,status",
               "SELECT assessment_fk,kind,ordinal,related_id,reason,tier,eligible,status FROM assessment_details ORDER BY assessment_fk,kind,ordinal");
    veval::util::writeAtomic((out/"report.txt").string(),[&](std::ostream& stream){
        stream<<"ConsFlow SQLite result-storage pilot (not a SQL-aware qualifier)\n";
        for(const auto* table:{"runs","jobs","attempts","operations","assessments","assessment_details","artifacts"})
            stream<<table<<": "<<db.rows(std::string("SELECT count(*) FROM ")+table)[0][0].value<<'\n';
        stream<<"Recorded hashes are imported provenance, not revalidated input identities.\n";
        stream<<"Raw outcomes and verdicts remain separate; no source proof is inferred from a local verdict.\n";
        stream<<"Costs: elapsed_s is whole adapter attempt; operation wall_s includes supervision.\n";
        stream<<"Use execution_commit in attempts/operations exports to separate software versions.\n";
        stream<<"Memory basis is imported verbatim; max-single-process is not a tree peak.\n";
        stream<<"Exchange/pruned artifacts are provenance, not retained result dependencies.\n";
        for(const auto& row:db.rows("SELECT r.origin,v.commit_id,j.design,j.arm,a.outcome,coalesce(a.verdict,'NULL'),count(*) FROM attempts a JOIN jobs j ON j.id=a.job_fk JOIN runs r ON r.id=j.run_id LEFT JOIN execution_versions v ON v.owner='attempt' AND v.id=a.id GROUP BY r.origin,v.commit_id,j.design,j.arm,a.outcome,a.verdict ORDER BY 1,2,3,4,5,6")) {
            for(const auto& cell:row)stream<<cell.value<<' ';stream<<'\n';
        }
    });
}
void usage() {
    std::cout<<"consflow_experiment_store init --db DB --name NAME --origin fresh|historical --commit COMMIT\n"
             <<"  import-run --db DB --run DIR --origin fresh|historical [--design NAME] [--arm NAME]\n"
             <<"  report --db DB --out DIR\n"
             <<"  mark-stage --db DB --stage NAME --status completed|running|failed\n"
             <<"  stage-status --db DB --stage NAME\n"
             <<"  mark-pruned --db DB --path RELATIVE\n";
}
int mainImpl(int argc,char** argv) {
    if(argc<2 || std::string(argv[1])=="--help") { usage();return argc<2?2:0; }
    const std::string command=argv[1]; Options args;
    for(int i=2;i<argc;i+=2) {
        if(i+1==argc || std::string(argv[i]).substr(0,2)!="--" || !args.emplace(argv[i]+2,argv[i+1]).second)
            throw std::runtime_error("options require unique --name value pairs");
    }
    const std::map<std::string,std::set<std::string>> allowed{
        {"init",{"db","name","origin","commit"}}, {"import-run",{"db","run","origin","design","arm"}},
        {"report",{"db","out"}}, {"mark-stage",{"db","stage","status"}}, {"stage-status",{"db","stage"}},
        {"mark-pruned",{"db","path"}}};
    auto permitted=allowed.find(command);
    if(permitted==allowed.end()) throw std::runtime_error("unknown command "+command);
    for(const auto& entry:args)if(!permitted->second.count(entry.first))throw std::runtime_error("unknown option --"+entry.first);
    const fs::path path=option(args,"db");
    DB db(path,command=="init");
    if(command=="init") {
        const auto name=option(args,"name"),origin=option(args,"origin"),commit=option(args,"commit");
        if(origin!="fresh" && origin!="historical")throw std::runtime_error("invalid origin");
        const auto version=db.rows("PRAGMA user_version")[0][0].value;
        db.exec("BEGIN IMMEDIATE");
        try {
            if(version=="0") {
                createSchema(db);
                db.exec("INSERT INTO runs(name,origin,commit_id,manifest_root,manifest_sha) VALUES(?,?,?,'','')",{str(name),str(origin),str(commit)});
            } else {
                checkSchema(db);
                auto prior=db.rows("SELECT name,origin,commit_id FROM runs WHERE manifest_root='' ORDER BY id");
                if(prior.size()!=1 || prior[0]!=std::vector<J>{str(name),str(origin),str(commit)})throw std::runtime_error("conflicting database initialization");
            }
            db.exec("COMMIT");
        } catch(...) { db.exec("ROLLBACK");throw; }
    } else {
        checkSchema(db);
        if(command=="report") report(db,option(args,"out"));
        else if(command=="stage-status") {
            auto row=db.rows("SELECT status FROM operations WHERE run_id IS NULL AND operation_key=?",{str(option(args,"stage"))});
            std::cout<<(row.empty()?"absent":row[0][0].value)<<'\n';
        } else if(command=="mark-stage") {
            const auto status=option(args,"status");
            if(status!="completed" && status!="running" && status!="failed")throw std::runtime_error("invalid stage status");
            db.exec("INSERT INTO operations(run_id,operation_key,sequence,phase,status) VALUES(NULL,?,0,'pilot-stage',?) ON CONFLICT(operation_key) WHERE run_id IS NULL DO UPDATE SET status=excluded.status",
                    {str(option(args,"stage")),str(status)});
        } else if(command=="mark-pruned") {
            auto relative=fs::path(option(args,"path"));
            if(relative.is_absolute() || relative.empty() || relative.lexically_normal()!=relative || *relative.begin()=="..")throw std::runtime_error("pruned artifact path must be a normalized relative path");
            const auto registered=db.rows("SELECT role,retention FROM artifacts WHERE relative_path=?",{str(relative.generic_string())});
            if(relative.filename()=="result.json" && registered.empty())throw std::runtime_error("cannot prune unimported Result artifact");
            for(const auto& row:registered)if(row[1].value=="input")throw std::runtime_error("cannot mark retained input pruned");
            db.exec("UPDATE artifacts SET retention='pruned' WHERE relative_path=?",{str(relative.generic_string())});
        } else {
            db.exec("BEGIN IMMEDIATE");
            try { Import import(db,option(args,"run"),args);import.execute();db.exec("COMMIT"); }
            catch(...) { db.exec("ROLLBACK");throw; }
        }
    }
    return 0;
}
} // namespace
int main(int argc,char** argv) {
    try { veval::util::atomicOutputCreationMode();return mainImpl(argc,argv); }
    catch(const std::exception& error) { std::cerr<<"experiment store: "<<error.what()<<'\n';return 2; }
}
