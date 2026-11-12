#include "TransportOutput.h"
#include "CommandSupport.h"
#include "RunMetadata.h"
#include "SymEvalProvenance.h"
#include "profile/GenerationProfile.h"
#include "qualify/Export.h"
#include "symbolic/FieldLowering.h"
#include "transport/ReachReport.h"
#include "transport/GraphExport.h"
#include "prove/ResultWriter.h"
#include "util/AtomicOutput.h"
#include <filesystem>
#include <iostream>

namespace generation = veval::profile;
namespace veval::cli {

transport::ModuleSpecOptions makeProductOptions(
    const Invocation& invocation, const automaton::MonitorSet& set,
    const std::map<std::string, std::string>& environmentFingerprint,
    const std::map<std::string, std::vector<std::string>>& environmentShown,
    const transport::EnvironmentProfile& profile) {
    transport::ModuleSpecOptions options;
    options.boundary = invocation.options.top;
    options.clockPort = invocation.clockPort;
    options.multiclock = invocation.multiclock;
    options.samplingClocks = set.samplingClocks;
    options.instanceOnly = invocation.productInstance;
    options.tier2Notes = invocation.tier2Notes;
    options.boundarySpecPath = boundarySpecPath(invocation.options);
    std::size_t statedHere = 0;
    for (const auto& monitor : set.monitors)
        if (!monitor.isResetContract) statedHere++;
    options.boundaryProperties = statedHere;
    options.environmentFingerprint = environmentFingerprint;
    options.environmentShown = environmentShown;
    options.environmentProfile = profile;
    options.discharge = nullptr;
    options.inputFiles = invocation.options.files;
    options.includePaths = invocation.options.includePaths;
    // The escalation and the main writer use the same command-log pointer.
    for (std::size_t i = 0; i < invocation.argv.size(); ++i)
        options.command += (i ? " " : "") + invocation.argv[i];

    return options;
}

std::vector<transport::FieldProductOmission> writeTransportProducts(
    const Invocation& invocation, const std::vector<transport::Transport>& transports,
    const std::map<irep_idt, irep_idt>& aliases, const namespacet& ns,
    transport::ModuleSpecOptions productOptions, const transport::SymEvalSummary& symEval) {
    std::vector<transport::FieldProductOmission> fieldProductOmissions;
    // Tier-1 specifications, with optional Tier-2 explanation files.
    if (!invocation.outPath.empty()) {
        generation::Phase productPhase("products.export");
        const auto resultRoot = std::filesystem::path(invocation.outPath);
        const auto productsDir = invocation.unifiedResultLayout
                                     ? resultRoot / "products"
                                     : resultRoot;
        productOptions.outDir = productsDir.string();
        if (invocation.unifiedResultLayout) {
            productOptions.tier2Dir = (resultRoot / "tier2").string();
            productOptions.tier2Reference = "../tier2";
            productOptions.productReferenceFromTier2 = "../products";
        }
        auto stats = veval::transport::writeModuleSpecs(transports, aliases, ns,
                                                        productOptions);
        fieldProductOmissions = stats.fieldOmissions;
        // THE HEADLINE STAYS RAW (ruling D3). `Tier-2 not carried' is the
        // number of (property, instance) pairs that did not carry, which is
        // what report.md's 66,152 and every chip table count; the filter
        // decides what a reader of one module is SHOWN, and shrinking the
        // headline to the listed count would silently improve a published
        // number. So the raw total leads and the split follows it, and the
        // split PARTITIONS it: written out plus counted-by-class is exactly
        // the headline, over the same population an earlier run listed.
        const auto notCarried = stats.tier2Blocked + stats.tier2Aggregated;
        std::cerr << "wrote " << stats.files << " module spec(s) and "
                  << stats.notes << " notes file(s) to " << invocation.outPath
                  << " -- " << stats.tier1 << " Tier-1, " << stats.designStated
                  << " design constant(s), " << stats.tier2Partial
                  << " Tier-2 not whole, " << notCarried
                  << " Tier-2 not carried (" << stats.tier2Blocked
                  << (invocation.tier2Notes ? " written out, " : " individually classified, ")
                  << stats.tier2Aggregated
                  << " counted by class)\n";
        // AND THE THIRD NUMBER, whenever it differs. The class lines in the
        // notes files count a LARGER population than the headline: they also
        // count the pairs nothing arrived at and no premise fired on, which
        // no run has ever written out. A reader who adds up the breakdowns
        // and gets more than the headline is right, and is owed the reason
        // here rather than left to work it out.
        if (stats.tier2Counted != stats.tier2Aggregated)
            std::cerr << (invocation.tier2Notes
                              ? "the class lines in those notes files count "
                              : "the Tier-2 class counts cover ")
                      << stats.tier2Counted << " in all -- "
                      << (stats.tier2Counted - stats.tier2Aggregated)
                      << " more pair(s) that nothing arrived at and no "
                         "premise fired on, which no earlier run listed "
                         "either\n";
        // RULING 6, said out loud rather than left in eight headers: a product
        // that names another compilation unit is not a file a reader can hand
        // to a prover on its own, and the run that wrote it is where that is
        // cheapest to learn.
        if (stats.prerequisite != 0)
            std::cerr << stats.prerequisite << " of those module spec(s) name "
                      << "another compilation unit and carry a PREREQUISITE "
                         "block: their header names the file to read first\n";
        if (stats.stale != 0)
            std::cerr << "removed " << stats.stale
                      << " file(s) left by an earlier run\n";

        if (invocation.unifiedResultLayout) {
            veval::prove::VerdictMap viewVerdicts;
            const auto symevalRecords = symEvalRecordIndex(symEval.records);
            for (const auto& transport : transports) {
                if (!veval::transport::isTier1(transport)) continue;
                const auto key = veval::transport::proofKey(
                    transport.instance, transport.property);
                if (invocation.prove) {
                    const auto found = productOptions.proofs.find(key);
                    viewVerdicts[key] = found == productOptions.proofs.end()
                                            ? veval::transport::ProofLine{
                                                  "unknown", "not attempted: no verdict record"}
                                            : found->second;
                } else {
                    viewVerdicts[key] = {"unattempted",
                                         "not attempted: --prove was not requested"};
                }
                attachSymEvalProvenance(transport, viewVerdicts[key],
                                        symevalRecords);
            }
            veval::prove::ResultWriterOptions view;
            view.resultDir = resultRoot.string();
            view.productsDir = productsDir.string();
            view.repositoryRoot = std::filesystem::current_path().string();
            view.benchmark = resultRoot.filename().string();
            view.legacyLayout = false;
            const auto counts = veval::prove::writeByVerdict(viewVerdicts, view);
            writeUnifiedResultMetadata(invocation,
                                       productOptions.boundarySpecPath, counts);
            std::cerr << "wrote native by-verdict view to "
                      << (resultRoot / "by-verdict").string() << "\n";
        }
    }

    return fieldProductOmissions;
}

void writeTransportLogs(const Invocation& invocation, const TransportLogView& records,
                        const std::vector<transport::FieldProductOmission>& fieldProductOmissions) {
    const auto& [transports, edges, set, authoredOverDriven, stoppedAbove, symEval, discharge] = records;
    // The LOG: the machine-readable record the experiment reads. The same
    // execution that wrote the product writes it, so the two can never
    // disagree.
    if (!invocation.logDir.empty()) {
        generation::Phase logPhase("logs.export");
        std::filesystem::create_directories(invocation.logDir);
        generation::timed("logs.config", [&] { writeEffectiveConfig(invocation); });
        if (invocation.symEval) {
            const auto recordsJson =
                veval::symbolic::writeRecords(symEval.records);
            auto symevalPath =
                std::filesystem::path(invocation.logDir) / "symeval.json";
            veval::util::writeAtomic(symevalPath.string(), [&](std::ostream& symevalFile) {
                symevalFile << recordsJson;
            });
            if (!invocation.outPath.empty()) {
                const auto products = std::filesystem::path(invocation.outPath) /
                    (invocation.unifiedResultLayout ? "products" : "");
                veval::symbolic::writeFieldProductManifest(
                    symEval.records, products, invocation.logDir, fieldProductOmissions);
            }
            std::cerr << "wrote symeval record to " << symevalPath.string()
                      << "\n";

            // AND THE RUN'S OWN COUNTS, beside the table (D2). A run that
            // found no edge writes an empty table, and an empty table is
            // indistinguishable from a run that never looked -- which is the
            // one thing a reader of a symeval-enabled campaign most needs
            // told. `zero edges' is a measurement and is reported as one.
            //
            // Beside the table rather than inside it: `symeval.json' is an
            // ARRAY, and `veval explain' plus four scripts read it as one.
            // Wrapping it in an object to carry five integers would be a
            // schema change for every reader and buys nothing this file does
            // not.
            auto summaryPath = std::filesystem::path(invocation.logDir) /
                               "symeval_summary.json";
            veval::util::writeAtomic(summaryPath.string(), [&](std::ostream& summaryFile) {
                summaryFile << "{\n  \"schema\": \"consflow-symeval-run/1\",\n"
                            << "  \"enabled\": true,\n"
                            << "  \"cone_cap\": " << invocation.symEvalConeCap
                            << ",\n  \"timeout_s\": "
                            << invocation.symEvalTimeoutSeconds << ",\n"
                            << "  \"candidate_edges\": " << symEval.candidates
                            << ",\n  \"obligations_proved\": " << symEval.full
                            << ",\n  \"partial\": " << symEval.partial
                            << ",\n  \"failed\": " << symEval.failed
                            << ",\n  \"landings_recovered\": "
                            << symEval.recovered << ",\n  \"records\": "
                            << symEval.records.size() << ",\n  \"reasons\": {";
                bool firstReason = true;
                for (const auto& [reason, count] : symEval.reasons) {
                    summaryFile << (firstReason ? "" : ", ") << "\""
                                << jsonEscape(reason) << "\": " << count;
                    firstReason = false;
                }
                summaryFile << "}\n}\n";
            });
            std::cerr << "wrote symeval summary to " << summaryPath.string()
                      << "\n";
        }
        if (invocation.logFormat == "both") {
            auto path =
                std::filesystem::path(invocation.logDir) / "transport.json";
            generation::timed("logs.transport-json", [&] {
                veval::util::writeAtomic(path.string(), [&](std::ostream& file) {
                    veval::transport::writeJson(transports, file, set.unsupported, authoredOverDriven,
                                                stoppedAbove);
                });
            });
            std::cerr << "wrote log to " << path.string() << "\n";

            // THE SAME RECORDS, PER AUTHORED ENTRY (SPEC-broadcast D3). Written
            // by the same execution that wrote the ledger, so the two can never
            // disagree, and it checks its own identity as it writes: a report
            // whose buckets do not add up throws rather than being read.
            auto reachPath =
                std::filesystem::path(invocation.logDir) / "reach.json";
            generation::timed("logs.reach-json", [&] {
                veval::util::writeAtomic(reachPath.string(), [&](std::ostream& reachFile) {
                    veval::transport::writeJson(
                        veval::transport::reachReport(transports), reachFile);
                });
            });
            std::cerr << "wrote reach report to " << reachPath.string() << "\n";
        }

        // AND THE DESIGN ITSELF (SPEC-broadcast D4). Every question about
        // why an entry stopped where it did is a question about the graph,
        // and the ledger does not contain it: a reader can see that a
        // property stopped at an instance, not that the edge into it binds
        // forty-one ports of which four are of a kind nothing transports
        // across. Later specs -- proof lifting, counterexample lifting --
        // read this rather than the ledger.
        const auto graph = generation::timed("logs.graph-build", [&] {
            return veval::transport::designGraph(edges, transports, invocation.environmentProfile);
        });
        if (invocation.logFormat == "both") {
            auto graphPath =
                std::filesystem::path(invocation.logDir) / "graph.json";
            generation::timed("logs.graph-json", [&] {
                veval::util::writeAtomic(graphPath.string(), [&](std::ostream& graphFile) {
                    veval::transport::writeGraphJson(graph, graphFile);
                });
            });
            std::cerr << "wrote design graph to " << graphPath.string() << "\n";

            // AND THE PAIRING, beside it. The native database below stores the
            // same pairing even when these legacy JSON reports are omitted.
            auto dischargePath =
                std::filesystem::path(invocation.logDir) / "discharge.json";
            generation::timed("logs.discharge-json", [&] {
                veval::util::writeAtomic(dischargePath.string(), [&](std::ostream& dischargeFile) {
                    veval::transport::writeJson(discharge, dischargeFile);
                });
            });
            std::cerr << "wrote discharge report to " << dischargePath.string()
                      << "\n";
        }
        generation::timed("logs.database", [&] {
            veval::qualify::writeDatabase(invocation.logDir, graph, transports,
                                         discharge, edges, symEval.records, set);
        });
        std::cerr << "wrote indexed lowering database to "
                  << (std::filesystem::path(invocation.logDir) / "consflow.sqlite") << "\n";
    }

}

} // namespace veval::cli
