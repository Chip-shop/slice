// Redemption: re-decide a NAMED set of frozen-unknown landings at a larger
// budget, batched by instance context (ruling, Leiqi, 2026-08-13).
//
// The frozen E4 ledgers left three death-cause classes undecided: landings
// the memory valve killed (32G), landings the clock killed (60s), and the
// whole-design landings the in-process pass declines by policy. The ruling
// asks what fraction of each class a bigger budget redeems -- 200 GiB and
// 600 s -- turning the evaluation chapter's "redeemable" column from
// inference into measurement. The E4 numbers are NOT edited: this pass
// writes its own additive ledger, and the production-budget row stands.
//
// Two structural rules, both paid for elsewhere:
//
// BATCH PER CONTEXT (the premise-validation lesson, 2026-08-12). One forked
// group process per instance context elaborates the context ONCE; each
// obligation is then decided in its own grandchild fork, sharing that
// elaboration copy-on-write. Per-obligation processes would price a chip
// elaboration into every one of hundreds of obligations, which costs weeks.
//
// THE WHOLE-DESIGN INSTANCE IS ATTEMPTED. The production pass declines it by
// policy when the property lands elsewhere too; this pass exists precisely
// to measure what that class costs to decide, so the decline is not applied.
// Every such row says on its line that it was the design entire, attempted
// in-process at the redemption budget.

#ifndef VEVAL_PROVE_REDEMPTION_H
#define VEVAL_PROVE_REDEMPTION_H

#include "ProductProof.h"

#include <iosfwd>
#include <string>
#include <vector>

namespace veval {
namespace prove {

struct RedemptionOptions {
    // Budgets, environment, trace directory, work directory, design --
    // exactly what --prove builds, with --prove-timeout/--prove-memory as
    // the per-obligation valves.
    ProductProofOptions base;
    // The context cap: RLIMIT_AS of the group process AND of every
    // grandchild attempt. 0 or less asks for the ruled default,
    // min(200, MemAvailable - 30) gigabytes, measured at launch.
    double sharedMemoryGb = 0;
    // The target landings, one per line: instance <TAB> property
    // [<TAB> death-cause-class]. Order is priority: groups run in order of
    // their instance's first appearance, and obligations inside a group in
    // file order. The class tag is echoed into the ledger untouched.
    std::string targetsPath;
    // The additive machine-readable ledger, one JSON object per line,
    // appended as each obligation lands so a killed run keeps its rows.
    std::string ledgerPath;
    // Hard wall discipline: a UNIX epoch second. An obligation is only
    // STARTED while now < deadline; everything not reached is recorded
    // "not attempted in redemption: wall cap" -- a disclosed scope cut,
    // never a silent skip. 0 means no deadline.
    double deadlineEpoch = 0;
    // A bounded reachability question for each target's implication
    // antecedent. The normal redemption path is unchanged when false.
    bool coverAntecedent = false;
    std::size_t coverBound = 25;
};

// Decide the targeted landings; returns fresh verdicts by
// transport::proofKey, exactly the shape proveProducts returns, so the
// caller's fingerprint/merge/discharge plumbing is unchanged.
VerdictMap redeemProducts(const std::vector<transport::Transport>& transports,
                          const RedemptionOptions& options,
                          std::ostream& progress);

}  // namespace prove
}  // namespace veval

#endif  // VEVAL_PROVE_REDEMPTION_H
