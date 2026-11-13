#pragma once
#include "GeneratedProperty.h"
#include <set>
#include <functional>
#include <memory>
#include <unordered_map>

namespace veval::result_validation {
class Database;
struct SourceView {
    std::unordered_map<std::string, J> edges;
    J audit = object();
    bool good = false;
    bool stored = false;
    std::function<bool(const std::string &, const std::string &)> clocksEqual;
};
class SourceReader {
    Files &files;
    Budget &budget;
    fs::path work, executable;
    double cap, memory;
    std::unordered_map<std::string, std::unique_ptr<SourceView>> cache;
    // Frontend configurations whose recorded input identities were checked
    // against the files on disk.
    std::set<std::string> verifiedInputs;
    std::map<std::string, J> rootCache;

  public:
    Database *database = nullptr;
    J reads = list();
    SourceReader(Files &f, Budget &b, fs::path w, fs::path exe, double c, double m)
        : files(f), budget(b), work(std::move(w)), executable(std::move(exe)), cap(c), memory(m) {}
    const SourceView &get(const J &job, const Product &product);
    bool root(const J &job, const std::string &entry, const J &target, const Product &product,
              const SourceView &, std::string &reason);
};
bool legacyRoot(const std::string &entry, const J &target, const Product &product,
                const SourceView &source, Files &files, std::string &reason);
} // namespace veval::result_validation
