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
    require(!veval::prove::groupEscaped("raw\nnewline") && !veval::prove::groupEscaped("raw\ttab") &&
            !veval::prove::groupEscaped("dangling\\"), "invalid escaped receipt field accepted");
    // The actual seven-field Redemption writer protocol includes two escaped
    // assumption lists, and completed records must belong to this group.
    const auto redemption = parseGroupResultLine("2\tbounded-clean\twhy\nkept\t1.5e-2\t123\ta\\nb\t", true, members, 7);
    require(!redemption, "raw newline in result detail accepted");
    const auto seven = parseGroupResultLine("2\tproved\twhy\\tkept\t1.5e-2\t123\ta\\nb\t", true, members, 7);
    require(seven && seven->index == 2 && seven->seconds == .015 && seven->peakRssKb == 123 &&
            seven->escapedInForce == "a\\nb" && seven->escapedDropped.empty(), "complete Redemption receipt refused");
    for (const char* verdict : {"proved", "refuted", "unknown", "bounded-clean", "unsupported"})
        require(bool(parseGroupResultLine(std::string("0\t") + verdict + "\t\t0\t0\t\t", true, members, 7)), "valid Redemption verdict refused");
    for (const char* bad : {
        "0\tproved", "0\tproved\twhy\t0", "0\tproved\twhy\t0\t0\t",
        "0\tproved\twhy\t0\t0\t\t\textra", "1\tproved\twhy\t0\t0\t\t",
        "0junk\tproved\twhy\t0\t0\t\t", "+0\tproved\twhy\t0\t0\t\t",
        "-0\tproved\twhy\t0\t0\t\t", "184467440737095516160000\tproved\twhy\t0\t0\t\t",
        "0\tPROVED\twhy\t0\t0\t\t", "0\tproved\twhy\tNaN\t0\t\t",
        "0\tproved\twhy\tinf\t0\t\t", "0\tproved\twhy\t-1\t0\t\t",
        "0\tproved\twhy\t1junk\t0\t\t", "0\tproved\twhy\t 1\t0\t\t",
        "0\tproved\twhy\t0x1p0\t0\t\t", "0\tproved\twhy\t0\t-1\t\t",
        "0\tproved\twhy\t0\t1junk\t\t", "0\tproved\twhy\t0\t999999999999999999999999\t\t",
        "0\tproved\twhy\t0\t0\ta\\q\t", "ELAB\tNaN\t0", "ELAB\t0\t-1",
        "ELAB\t0", "ELAB\t0\t0\textra", "DEADLINE\t1", "DEADLINE\t0junk",
        "DEADLINE\t0\textra", "GROUPFAIL\twhy\textra"})
        require(!parseGroupResultLine(bad, true, members, 7), "malformed Redemption receipt admitted");
    require(parseGroupResultLine("ELAB\t.25\t1024", true, members, 7)->elaboration, "ELAB lost");
    require(parseGroupResultLine("DEADLINE\t2", true, members, 7)->deadline, "DEADLINE lost");
    require(parseGroupResultLine("GROUPFAIL\tcontext error", true, members, 7)->groupFailure, "GROUPFAIL lost");
    require(!parseGroupResultLine("2\tproved\twhy\t0\t0\t\t", false, members, 7), "partial seven-field line admitted");
    // Same production incremental buffering rule: a newline commits the full
    // joined line, malformed later records do not discard completed members.
    std::string partial;
    std::set<std::size_t> redemptionDecided;
    auto feed = [&](const std::string& chunk) {
        partial += chunk;
        for (;;) {
            const auto end = partial.find('\n'); if (end == std::string::npos) break;
            const auto line = partial.substr(0, end); partial.erase(0, end + 1);
            const auto parsed = parseGroupResultLine(line, true, members, 7);
            if (parsed && !parsed->groupFailure && !parsed->elaboration && !parsed->deadline)
                redemptionDecided.insert(parsed->index);
        }
    };
    feed("0\tproved\tcomplete\t.25\t100\t");
    require(redemptionDecided.empty(), "in-flight line promoted");
    feed("\t\n1\tproved\toutsider\t0\t0\t\t\n2\tproved\n2\tproved");
    require(redemptionDecided == std::set<std::size_t>{0} && partial == "2\tproved", "completed member lost or invalid/partial member promoted");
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
