#pragma once

#include "SExpr.h"

#include <chrono>
#include <functional>
#include <memory>
#include <ostream>
#include <stdexcept>
#include <string>
#include <vector>

namespace veval::fast_refute {

enum class FailureKind { startup, timeout, cancelled, inconclusive, io, protocol, cleanup };
class SolverFailure : public std::runtime_error {
public:
    FailureKind kind;
    bool cleanupConfirmed = false;
    SolverFailure(FailureKind kind, const std::string& message)
        : std::runtime_error(message), kind(kind) {}
};
enum class SatResult { sat, unsat, unknown };

struct SolverOptions {
    std::vector<std::string> command;
    std::chrono::milliseconds timeout{10000};
    std::function<bool()> cancelled;
    std::ostream* dump = nullptr;
};

struct CleanupResult {
    bool complete = false;
    int exitStatus = -1;
    std::string error;
};

// Owns one incremental SMT process and descendants in its private Linux SID.
// No global signal handlers or background threads. Call finish() for success;
// close() aborts/cleans up, is idempotent, and reports incomplete cleanup.
class SolverSession {
public:
    explicit SolverSession(SolverOptions options);
    ~SolverSession();
    SolverSession(const SolverSession&) = delete;
    SolverSession& operator=(const SolverSession&) = delete;

    void write(const std::string& statement);
    Expr request(const std::string& statement);
    SatResult checkSat();
    SatResult checkSatAssuming(const std::vector<Expr>& literals);
    std::vector<Expr> values(const std::vector<Expr>& expressions);
    std::vector<std::string> unsatCore();
    std::vector<Expr> unsatAssumptions();
    void finish();
    CleanupResult close();
    int pid() const;

private:
    struct Impl;
    std::unique_ptr<Impl> impl_;
};

} // namespace veval::fast_refute
