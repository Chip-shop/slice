#include "util/database/LoweringDatabase.h"
#include "util/process/ParallelBatches.h"
#include <atomic>
#include <chrono>
#include <iostream>
#include <stdexcept>
#include <unistd.h>

using namespace veval::result_validation;
void need(bool ok, const char *why) { if (!ok) throw std::runtime_error(why); }
bool sameRows(const std::vector<J> &a, const std::vector<J> &b) {
    return a.size() == b.size() && std::equal(a.begin(), a.end(), b.begin(),
        [](const J &x, const J &y) { return equal(x, y); });
}
int main(int argc, char **argv) {
    try {
        need(argc == 2, "output prefix required");
        Database db(std::string(argv[1]) + '-' + std::to_string(getpid()) + ".sqlite", true);
        db.exec("PRAGMA journal_mode=DELETE");
        need(text(db.rows("PRAGMA journal_mode")[0]["journal_mode"]) == "delete", "private export journal mode");
        db.exec("CREATE TABLE payload(id INTEGER PRIMARY KEY,key TEXT NOT NULL,value TEXT NOT NULL,n INTEGER)");
        db.exec("CREATE UNIQUE INDEX payload_key ON payload(key)");
        db.exec("CREATE INDEX payload_value ON payload(value)");
        const auto indexes = db.rows("SELECT name,sql FROM sqlite_master WHERE type='index' ORDER BY name");
        bool failed = false;
        try { db.deferIndexes(); } catch (const std::exception &) { failed = true; }
        need(failed, "index deferral outside transaction accepted");
        db.begin();
        const auto deferred = db.deferIndexes();
        need(!db.rows("SELECT name FROM sqlite_master WHERE name='payload_key'").empty(), "unique constraint dropped");
        need(db.rows("SELECT name FROM sqlite_master WHERE name='payload_value'").empty(), "secondary index not deferred");
        const std::string binary("x\0y", 3);
        need(db.execValues("INSERT INTO payload VALUES(?,?,?,?)",
                           {std::int64_t(1), "first", std::string_view{}, std::int64_t(9007199254740993LL)}) == 1, "first insertion");
        db.execValues("INSERT INTO payload VALUES(?,?,?,?)", {std::int64_t(2), "second", binary, nullptr});
        need(db.execValues("INSERT OR IGNORE INTO payload VALUES(?,?,?,?)",
                           {std::int64_t(3), "first", "wrong", std::int64_t(0)}) == 0, "first-record retention");
        failed = false;
        try { db.execValues("INSERT INTO payload VALUES(?,?,?,?)", {std::int64_t(4)}); }
        catch (const std::exception &) { failed = true; }
        need(failed, "argument mismatch accepted");
        db.execValues("INSERT INTO payload VALUES(?,?,?,?)", {std::int64_t(4), "fourth", "ok", nullptr});
        for (const auto &definition : deferred) db.exec(definition);
        db.commit();
        need(sameRows(indexes, db.rows("SELECT name,sql FROM sqlite_master WHERE type='index' ORDER BY name")), "indexes changed");
        const auto rows = db.rows("SELECT id,hex(value) AS bytes,value IS NULL AS missing,n FROM payload ORDER BY id");
        need(rows.size() == 3 && text(rows[0]["n"]) == "9007199254740993", "integer precision lost");
        need(text(rows[0]["bytes"]).empty() && text(rows[0]["missing"]) == "0", "empty text became NULL");
        need(text(rows[1]["bytes"]) == "780079" && rows[1]["n"].is_null(), "NUL text/null changed");
        db.begin();
        db.deferIndexes();
        db.execValues("DELETE FROM payload WHERE id=?", {std::int64_t(1)});
        db.rollback();
        need(db.rows("SELECT id FROM payload").size() == 3, "rollback lost rows");
        need(sameRows(indexes, db.rows("SELECT name,sql FROM sqlite_master WHERE type='index' ORDER BY name")), "rollback lost indexes");

        for (std::size_t workers : {1, 4, 16}) {
            std::size_t next = 0;
            veval::util::parallelBatches(133, 8, workers,
                [](std::size_t begin, std::size_t end) {
                    std::vector<std::size_t> values;
                    for (auto i = begin; i < end; ++i) values.push_back(i * i);
                    return values;
                }, [&](std::size_t begin, auto values) {
                    need(begin == next, "batch order changed");
                    for (auto value : values) { need(value == next * next, "batch value changed"); ++next; }
                });
            need(next == 133, "batch lost records");
        }
        std::atomic<unsigned> running{0};
        for (bool producerFails : {false, true}) {
            failed = false;
            try {
                veval::util::parallelBatches(32, 1, 4,
                    [&](std::size_t begin, std::size_t) {
                        struct Active { std::atomic<unsigned> &n; Active(std::atomic<unsigned> &n):n(n){++n;} ~Active(){--n;} } active(running);
                        std::this_thread::sleep_for(std::chrono::milliseconds(2));
                        if (producerFails && begin == 1) throw std::runtime_error("producer");
                        return begin;
                    }, [&](std::size_t, std::size_t) {
                        if (!producerFails) throw std::runtime_error("consumer");
                    });
            } catch (const std::exception &) { failed = true; }
            need(failed && running == 0, "workers survived failed export");
        }
        std::cout << "typed values, indexes, rollback and ordered workers passed\n";
        return 0;
    } catch (const std::exception &e) { std::cerr << e.what() << '\n'; return 1; }
}
