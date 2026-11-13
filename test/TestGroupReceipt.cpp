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
    using namespace veval::prove;
    const std::string crDetail = "error\rwith\tLF\nslash\\r\r";
    require(unescapeGroupReceipt(escapeGroupReceipt(crDetail)) == crDetail,
            "CR receipt codec is not lossless");
    require(groupWallCapReached(false, true, true), "wall-limited watchdog lost wall attribution");
    require(!groupWallCapReached(false, true, false), "ordinary watchdog became wall cap");
    require(!groupWallCapReached(false, false, true), "crash became wall cap without timeout evidence");
    require(groupWallCapReached(true, false, false), "worker DEADLINE lost wall attribution");
    const std::set<std::size_t> members{0, 2};
    GroupReceiptReader crReader(members, 7);
    std::istringstream crStream("GROUPFAIL\t" + escapeGroupReceipt(crDetail) + "\n");
    crReader.read(crStream, true, [](const auto&) {});
    require(crReader.sawGroupFailure && crReader.receiptFailure.empty() &&
            unescapeGroupReceipt(crReader.escapedGroupFailure) == crDetail,
            "production GROUPFAIL reader lost trailing CR");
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
    // Execute the exact production reader component used by PV and Redemption.
    veval::prove::GroupReceiptReader incremental(members, 7);
    std::stringstream stream;
    stream << "0\tproved\tcomplete\t.25\t100\t";
    incremental.read(stream, false, [](const auto&) {});
    require(incremental.completed.empty(), "in-flight production line promoted");
    stream.clear(); stream.seekp(0, std::ios::end);
    stream << "\t\nDEADLINE\t2\n1\tproved\toutsider\t0\t0\t\t\n2\tproved\n2\tproved";
    incremental.read(stream, true, [](const auto&) {});
    require(incremental.completed == std::set<std::size_t>{0} && incremental.sawDeadline &&
            incremental.partial == "2\tproved" && !incremental.receiptFailure.empty(),
            "production incremental reader lost complete member or accepted invalid tail");
    veval::prove::GroupReceiptReader pv(members);
    std::istringstream pvStream("0\tproved\tcomplete\t0\nGROUPFAIL\tactual child error\n2\tproved");
    pv.read(pvStream, true, [](const auto&) {});
    require(pv.completed == std::set<std::size_t>{0} && pv.sawGroupFailure &&
            pv.escapedGroupFailure == "actual child error" && !pv.receiptFailure.empty(),
            "PV production reader lost actual failure/completed member");
    const auto actual = veval::prove::groupReceiptDiagnostic(pv.escapedGroupFailure, "budget exhausted", "ended",
                                                            pv.receiptFailure, "cleanup failed");
    require(actual.rfind("actual child error", 0) == 0 && actual.find("cleanup: cleanup failed") != std::string::npos,
            "actual GROUPFAIL was shadowed by budget or cleanup");
    const auto killed = veval::prove::groupReceiptDiagnostic("", "budget exhausted", "ended", "truncated tail", "wait failed");
    require(killed.rfind("budget exhausted", 0) == 0 && killed.find("receipt: truncated tail") != std::string::npos,
            "budget diagnostic shadowed by truncated tail");
    veval::prove::GroupReceiptReader duplicates(members);
    std::istringstream duplicateStream("0\tproved\tfirst\t0\n0\trefuted\tlater\t0\n");
    unsigned accepted = 0;
    duplicates.read(duplicateStream, true, [&](const auto&) { ++accepted; });
    require(accepted == 1 && !duplicates.receiptFailure.empty(), "production duplicate overwrote first result");
    veval::prove::GroupReceiptReader failedRead(members);
    std::istringstream failedStream; failedStream.setstate(std::ios::badbit);
    failedRead.read(failedStream, true, [](const auto&) {});
    require(!failedRead.receiptFailure.empty() && failedRead.completed.empty(), "failed production stream accepted");
    // Strict real writer ordering: ELAB precedes results; GROUPFAIL/DEADLINE
    // terminate the stream and cannot retroactively invalidate completed rows.
    for (const auto& scenario : {
        std::string("ELAB\t0\t0\nELAB\t1\t1\n0\tproved\tvalid\t0\t0\t\t\n"),
        std::string("0\tproved\tvalid\t0\t0\t\t\nELAB\t0\t0\n"),
        std::string("0\tproved\tvalid\t0\t0\t\t\nDEADLINE\t0\n")}) {
        veval::prove::GroupReceiptReader order(members, 7);
        std::istringstream source(scenario); order.read(source, true, [](const auto&) {});
        require(order.completed == std::set<std::size_t>{0} && !order.receiptFailure.empty() && !order.sawDeadline,
                "ELAB/DEADLINE order accepted or completed result lost");
    }
    for (const char* terminal : {"GROUPFAIL\tactual failure", "DEADLINE\t2"}) {
        veval::prove::GroupReceiptReader order(members, 7);
        std::istringstream source(std::string("0\tproved\tfirst\t0\t0\t\t\n") + terminal +
                                  "\n2\tproved\tafter terminal\t0\t0\t\t\n");
        order.read(source, true, [](const auto&) {});
        require(order.completed == std::set<std::size_t>{0} && order.terminal && !order.receiptFailure.empty(),
                "post-terminal verdict was accepted");
    }
    for (const char* line : {"0\tproved\twhy\t0\t0\t\t\r", "GROUPFAIL\tfailure\r", "ELAB\t0\t0\r", "DEADLINE\t2\r"})
        require(!parseGroupResultLine(line, true, members, 7), "CRLF receipt accepted");
    veval::prove::GroupReceiptReader afterBad(members, 7);
    std::istringstream badThenGood("garbage\n2\tproved\tindependent valid\t0\t0\t\t\n");
    afterBad.read(badThenGood, true, [](const auto&) {});
    require(afterBad.completed == std::set<std::size_t>{2}, "bad nonterminal row blocked independent valid result");
    for (const char* death : {"died on signal 9", "context receipt writer failed: stage.results"}) {
        const auto diagnosed = veval::prove::groupReceiptDiagnostic("", "", death, "truncated receipt: stage.results", "");
        require(diagnosed.rfind("truncated receipt", 0) == 0 && diagnosed.find(death) != std::string::npos,
                "receipt diagnosis erased actual signal/writer exit");
    }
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
#ifdef __APPLE__
    require(!veval::util::applyGroupMemoryLimit(128u * 1024u).empty(),
            "unsupported macOS address-space limit silently accepted");
#else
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
#endif
    std::cout << "group receipt completeness/membership/verdict/time; cap overflow/hard-limit failure: PASS\n";
}
