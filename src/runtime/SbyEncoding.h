#pragma once
#include "Support.h"
#include <functional>
#include <set>

namespace veval::runtime {
struct Unsupported : std::runtime_error { using std::runtime_error::runtime_error; };
size_t balancedEnd(const std::string &, size_t);
std::string stripParens(std::string);
struct SbyProduct {
    fs::path path;
    std::string instance, module, prelude;
    std::map<std::string, unsigned> ports;
    std::set<std::string> signedPorts;
    J blocks = list(), premises = list(), observations = list();
    explicit SbyProduct(const fs::path &);
};
// Read one explicit rising-edge sampling event and validate its declared width.
std::string samplingClock(const SbyProduct&, const std::string& body);
struct Encoding {
    std::vector<std::string> declarations;
    std::set<std::string> generated;
    std::string guard, expr, mode = "safety";
    unsigned delay = 0;
};
using NativeEncoder = std::function<Encoding(const std::string &, const std::string &, size_t)>;
J buildWrapper(const SbyProduct &, const std::set<std::string> &, const NativeEncoder & = {},
               bool multiclock = false);
} // namespace veval::runtime
