#include "../../src/check/run/SelectDeepestBranches.h"
#include "../../src/check/run/AncestorRecheck.h"
#include <iostream>
#include <stdexcept>

int main() {
    using namespace veval::verification;
    const std::map<std::string, std::string> parents{
        {"root", ""}, {"a", "root"}, {"aa", "a"}, {"b", "root"},
        {"root.a0", "root"}, {"escaped.name", "root"}};
    auto check = [&](std::set<SourceInstance> input,
                     const std::set<SourceInstance> &expected) {
        if (deepestBranchLandings(input, parents) != expected)
            throw std::runtime_error("wrong branch coverage");
    };
    try {
        check({}, {});
        check({{"p", "root"}}, {{"p", "root"}});
        check({{"p", "root"}, {"p", "a"}, {"p", "b"}},
              {{"p", "a"}, {"p", "b"}});
        check({{"p", "root"}, {"p", "a"}, {"p", "aa"}, {"p", "b"}},
              {{"p", "aa"}, {"p", "b"}});
        check({{"p", "root"}, {"p", "aa"}}, {{"p", "aa"}});
        check({{"p", "root"}, {"p", "a"}, {"q", "root"}, {"q", "b"}},
              {{"p", "a"}, {"q", "b"}});
        check({{"p", "root"}, {"p", "a"}, {"p", "root.a0"}, {"p", "escaped.name"}},
              {{"p", "a"}, {"p", "root.a0"}, {"p", "escaped.name"}});
        const std::map<SourceInstance, std::string> jobs{
            {{"p", "root"}, "top"}, {{"p", "a"}, "parent-p"}, {{"q", "a"}, "parent-q"}};
        auto next = [&](const SourceInstance &current, const std::string &outcome,
                        const std::string &verdict, const std::string &expected) {
            if (ancestorRecheck(current, outcome, verdict, jobs, parents, "root") != expected)
                throw std::runtime_error("wrong ancestor recheck");
        };
        next({"p", "aa"}, "completed", "refuted", "parent-p");
        next({"q", "aa"}, "completed", "refuted", "parent-q");
        for (const auto &verdict : {"proved", "unknown", "bounded-clean", ""})
            next({"p", "aa"}, "completed", verdict, "");
        for (const auto &outcome : {"error", "unsupported", "not-run"})
            next({"p", "aa"}, outcome, "refuted", "");
        next({"p", "a"}, "completed", "refuted", "");
        next({"p", "b"}, "completed", "refuted", "");
        next({"p", "root"}, "completed", "refuted", "");
        next({"missing", "aa"}, "completed", "refuted", "");
        auto extended = parents;
        extended["deep"] = "gap"; extended["gap"] = "a";
        if (ancestorRecheck({"p", "deep"}, "completed", "refuted", jobs, extended, "root") != "parent-p")
            throw std::runtime_error("missing intermediate job lost ancestry");
        std::cout << "PASS: branch coverage; ancestor checks after CE only; no Top, sibling or cross-property jumps\n";
    } catch (const std::exception &e) {
        std::cerr << e.what() << '\n';
        return 1;
    }
}
