#pragma once
#include "Json.h"
#include <sqlite3.h>
#include <unordered_map>

namespace veval::result_validation {
// One database belongs to one lowering invocation. Qualification runs and
// engine attempts retain separate identities within that immutable design.
class Database {
    sqlite3 *db = nullptr;
    std::unordered_map<std::string, sqlite3_stmt *> statements;
    sqlite3_stmt *prepare(const std::string &, const std::vector<J> &);
    Budget *budget = nullptr;

  public:
    fs::path path;
    explicit Database(fs::path path, bool create = false, bool readOnly = false);
    ~Database();
    Database(const Database &) = delete;
    Database &operator=(const Database &) = delete;
    void exec(const std::string &sql, const std::vector<J> &args = {});
    std::vector<J> rows(const std::string &sql, const std::vector<J> &args = {});
    void meta(const std::string &key, const std::string &value);
    std::string meta(const std::string &key);
    void begin();
    void commit();
    void rollback();
    void watch(Budget *);
    void node(const J &);
    void route(const J &);
    void discharge(const J &);
    void history(const J &);
    void arrival(const J &);
    void relation(const J &);
    void binding(const J &edge);
    void attempt(const J &result, const fs::path &path, const std::string &arm);
    void qualification(const J &ledger, const J &audit);
    // Optional S1 driver bookkeeping; existing producers/readers retain schema 1.
    void checkSchema();
    J readNode(const std::string &instance);
    J readRoute(const std::string &entry, const std::string &instance);
    J readArrivals(const std::string &entry, const std::string &instance);
    J field(const std::string &id);
    std::vector<J> readRelations();
    std::vector<J> readDischarge();
    std::vector<J> readBindings();
    J readBinding(const std::string &instance);
    bool clocksEqual(const std::string &a, const std::string &b);
};
void importLog(Database &, const fs::path &log, Budget &);
} // namespace veval::result_validation
