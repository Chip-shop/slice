#include "../src/prove/GroupResultLine.h"
#include "../src/util/ProcessGroup.h"
#include <climits>
#include <iostream>
#include <sstream>
#include <stdexcept>

static void require(bool value, const char* detail) {
    if (!value) throw std::runtime_error(detail);
}
int main() {
    using veval::prove::parseGroupResultLine;
    const std::set<std::size_t> members{0, 2};
    auto complete = parseGroupResultLine("0\tproved\tdetail\\tkept\t0.25", true, members);
    require(complete && complete->index == 0 && complete->verdict == "proved" &&
            complete->seconds == .25, "complete member refused");
    for (const char* bad : {
        "0\tproved", "0\tproved\twhy", "0\tproved\twhy\t0\tmore",
        "0x\tproved\twhy\t0", "+0\tproved\twhy\t0", "-0\tproved\twhy\t0",
        "184467440737095516160000\tproved\twhy\t0", "1\tproved\twhy\t0",
        "0\tPROVED\twhy\t0", "0\tproved\twhy\tNaN", "0\tproved\twhy\tinf",
        "0\tproved\twhy\t-1", "0\tproved\twhy\t1junk", "0\tproved\twhy\t",
        "GROUPFAIL\twhy\textra"}) {
        require(!parseGroupResultLine(bad, true, members), "bad record admitted");
    }
    require(!parseGroupResultLine("0\tproved\twhy\t0", false, members),
            "unterminated completed-looking line admitted");
    require(!parseGroupResultLine("0\tproved", false, members),
            "truncated proved line admitted");
    require(parseGroupResultLine("GROUPFAIL\tcontext error", true, members)->groupFailure,
            "group failure not retained");
    // Exercise the same getline EOF distinction as the production consumer.
    std::istringstream receipt("0\tproved\tcomplete\t.25\n2\tproved");
    std::set<std::size_t> decided;
    std::string line;
    while (std::getline(receipt, line)) {
        const auto result = parseGroupResultLine(line, !receipt.eof(), members);
        if (result && !result->groupFailure) decided.insert(result->index);
    }
    require(decided == std::set<std::size_t>{0},
            "completed member lost or truncated member promoted");
    require(veval::util::groupMemoryKb(1.5) == 1572864,
            "valid context cap units changed");
    for (double invalid : {std::numeric_limits<double>::infinity(),
                           std::numeric_limits<double>::quiet_NaN(), 1e100, -1.0}) {
        bool refused = false;
        try { (void)veval::util::groupMemoryKb(invalid); }
        catch (const std::invalid_argument&) { refused = true; }
        require(refused, "invalid cap conversion admitted");
    }
    require(!veval::util::applyGroupMemoryLimit(LONG_MAX).empty(),
            "byte multiplication overflow accepted");
    const pid_t child = ::fork();
    require(child >= 0, "cap test fork failed");
    if (child == 0) {
        const rlimit inherited{64u * 1024u * 1024u, 64u * 1024u * 1024u};
        if (::setrlimit(RLIMIT_AS, &inherited) < 0) ::_exit(10);
        const auto failure = veval::util::applyGroupMemoryLimit(128u * 1024u);
        rlimit after{};
        if (::getrlimit(RLIMIT_AS, &after) < 0) ::_exit(11);
        ::_exit(!failure.empty() && after.rlim_cur == inherited.rlim_cur &&
                after.rlim_max == inherited.rlim_max ? 0 : 12);
    }
    int status;
    require(::waitpid(child, &status, 0) == child && WIFEXITED(status) &&
            WEXITSTATUS(status) == 0, "failed cap installation silently accepted");
    std::cout << "group receipt completeness/membership/verdict/time; cap overflow/hard-limit failure: PASS\n";
}
