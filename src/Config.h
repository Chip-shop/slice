// The run's settings file: one place that says how a campaign was configured.
//
// A campaign is reproduced from its settings, and a settings list spread over
// twenty command-line flags is reproduced by copying a shell line -- which is
// how a run ends up differing from the one it claims to repeat in a valve
// nobody wrote down. This file is the alternative: the values that decide
// what transport does live in a file that can be diffed, reviewed and
// committed, and the run records the values it actually used.
//
// Config WINS over the command line. That is deliberate and it is the reverse
// of the usual convention: the file is the campaign's record, and a flag left
// over in a driver script must not silently retune a run whose settings file
// says otherwise. A flag still sets anything the file does not mention, which
// is what keeps every existing invocation working unchanged.
//
// The format is a TOML subset -- comments, `key = value', and one `[engine]'
// table. No arrays, no nesting, no multi-line strings. A key outside the
// table below, or a value of the wrong shape, is an error rather than a
// warning: a setting silently ignored is a setting the reader believes took
// effect.

#ifndef VEVAL_CONFIG_H
#define VEVAL_CONFIG_H

#include <iosfwd>
#include <optional>
#include <string>

namespace veval {

// Only what the file MENTIONED. Absent stays absent all the way through, so
// the effective record can say which values a file decided and which ones
// fell through to the flag or to the tool's own default.
struct Config {
    std::optional<bool> symEval;
    std::optional<unsigned long> symEvalConeCap;
    std::optional<double> symEvalTimeoutSeconds;
    std::optional<std::string> environmentProfile;
    // `single-path' (the paper's placement rule, the default) or `split' (every
    // landing kept, assumptions by direction included; runs before
    // 2026-10-21). See transport::singlePathPlacement.
    std::optional<std::string> placement;

    // Parsed, validated, recorded -- and not used. The engine adapter is a
    // later spec; these exist so a settings file written today does not have
    // to be rewritten when it lands, and so that a file naming an engine is
    // rejected now rather than half-obeyed.
    std::optional<std::string> engineName;
    std::optional<double> engineTimeoutSeconds;
    std::optional<double> engineMemoryGb;
    std::optional<std::string> engineLadder;

    // Where it was read from, for the effective record.
    std::string path;
};

// Throws std::runtime_error naming the file and the line for anything the
// subset does not admit.
Config readConfig(const std::string& path);

}  // namespace veval

#endif  // VEVAL_CONFIG_H
