// Controlled saved-result graphs: these test annotations, not hardware proofs.
#include "lowering/environment/AssumptionDependencies.h"

#include <util/namespace.h>
#include <util/symbol_table.h>

#include <iostream>
#include <sstream>
#include <stdexcept>
#include <utility>

using namespace veval::lowering;

namespace {
void check(bool condition, const char* message) {
    if (!condition) throw std::runtime_error(message);
}

PropertyLanding landing(const char* instance, const char* property, bool assumed = false) {
    PropertyLanding row;
    row.instance = instance;
    row.property = property;
    row.result = LoweringCoverage::Full;
    row.certified = row.roundTrips = true;
    row.isAssumptionHere = assumed;
    row.monitor.sourceProperty = true_exprt{};
    return row;
}

struct Fixture {
    symbol_tablet symbols;
    namespacet ns{symbols};
    std::vector<PropertyLanding> rows;
    std::map<std::string, ProofLine> verdicts;

    explicit Fixture(std::vector<PropertyLanding> inputs) : rows(std::move(inputs)) {
        for (const auto& row : rows) {
            if (usableAsAssumption(row)) continue;
            check(isTier1(row), "fixture must contain printable obligations");
            auto& result = verdicts[proofKey(row.instance, row.property)];
            result.status = "proved";
            result.content = propertyFingerprint(row, ns);
        }
    }

    AssumptionDependencyReport report() const {
        return buildAssumptionDependencies(rows, verdicts, {}, ns);
    }
};

std::string json(const AssumptionDependencyReport& report) {
    std::ostringstream out;
    writeJson(report, out);
    return out.str();
}

void chainsAndCycles() {
    Fixture chain({landing("A", "p"), landing("B", "p", true), landing("B", "q"),
                   landing("C", "q", true), landing("C", "r"), landing("C", "s")});
    chain.verdicts.at(proofKey("C", "s")).status = "refuted";
    const auto baseline = chain.report();
    check(baseline.proved == 2 && baseline.unconditional == 4,
          "an acyclic chain grounds every decided assertion, including a refutation");
    chain.rows.insert(chain.rows.end(), 20, chain.rows[1]);
    chain.rows.insert(chain.rows.end(), 20, chain.rows[4]);
    check(json(chain.report()) == json(baseline), "duplicate routes cannot change records or counts");

    Fixture cycle({landing("A", "p"), landing("A", "q", true), landing("A", "r"),
                   landing("B", "q"), landing("B", "p", true), landing("Z", "p")});
    auto& support = cycle.verdicts.at(proofKey("Z", "p"));
    support.status = "bounded-clean";
    const auto circular = cycle.report();
    check(circular.conditionalUndecided == 3 && circular.unconditional == 1,
          "a bounded check cannot break a cycle; all assertions at A share its tier");
    support.status = "proved";
    const auto grounded = cycle.report();
    check(grounded.conditionalUndecided == 0 && grounded.unconditional == 4,
          "an independent proof breaks the cycle even when visited last");
}

void grantedAndStale() {
    auto grant = landing("A", "q");
    grant.isAssumption = true;
    Fixture fixture({landing("A", "p"), landing("A", "q", true), grant,
                     landing("B", "q")});
    auto& support = fixture.verdicts.at(proofKey("B", "q"));
    for (const auto& [status, tier] : std::map<std::string, std::string>{
             {"proved", "conditional-granted"}, {"refuted", "conditional-refuted"},
             {"bounded-clean", "conditional-undecided"}, {"unknown", "conditional-undecided"}}) {
        support.status = status;
        const auto report = fixture.report();
        check(report.records.size() == 1 && report.grantedHere == 1 && report.drivenElsewhere == 1,
              "a duplicate driving route is disclosed without duplicating the assumption");
        check(report.premiseTier.at(proofKey("A", "p")) == tier,
              "refuted and undecided premises take precedence over a self-granted premise");
        check(report.premiseTier.count(proofKey("B", "q")) == (status == "unknown" ? 0 : 1),
              "only unknown saved results omit the premise tier");
    }
    support.status = "proved";
    support.environment = "outdated environment";
    check(fixture.report().conditionalUndecided == 1,
          "changed environment invalidates the supporting proof");
    support.environment.clear();
    support.content = "outdated property";
    check(fixture.report().conditionalUndecided == 1,
          "changed property invalidates the supporting proof");

    Fixture host({landing("A", "q", true), landing("A", "p")});
    const auto report = host.report();
    check(report.hostPromise == 1 && report.unconditional == 1,
          "an external host promise is disclosed without weakening the tier");
}

void relabelledSource() {
    auto producer = landing("A", "original");
    auto consumer = landing("B", "renamed", true);
    producer.source.sourceProperty = consumer.source.sourceProperty = true_exprt{};
    Fixture fixture({producer, consumer, landing("B", "result")});
    const auto report = fixture.report();
    const auto* record = report.at("B", "renamed");
    check(record && record->classification == "proved" && record->discharge.size() == 1 &&
              record->discharge.front().property == "original" && report.unconditional == 2,
          "equal source sentences pair across labels and keep the producer label");
}
}  // namespace

int main() {
    try {
        chainsAndCycles();
        grantedAndStale();
        relabelledSource();
        std::cout << "PASS: assumption dependency graphs\n";
        return 0;
    } catch (const std::exception& error) {
        std::cerr << "FAIL: " << error.what() << '\n';
        return 1;
    }
}
