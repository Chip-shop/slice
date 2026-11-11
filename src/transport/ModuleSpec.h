// ModuleSpec: Tier-1 products and optional Tier-2 explanations per module.
// Tier-2 files are off by default (2026-11-11); tier2Notes restores the
// historical two-file layout below without changing any classification/count.
//
// Everything else `veval transport' prints is a log. THIS is what the tool is
// for: a module that received obligations gets a `<module>_spec.sv' it can be
// verified against on its own, in the same shape a hand-written boundary
// specification takes -- a wrapper module that instantiates the DUT and states
// properties over its ports. The properties were written at an ancestor's
// boundary and carried here; none was authored for this module, and the file
// says so.
//
// One pair of files per netlist module. The netlists are fully specialised --
// each module name carries its instance path -- so a module has exactly one
// instance and "per module" and "per instance" are the same partition.
//
// THE SPLIT (PLAN-2d D2). Two files, because they have two readers:
//
//   <module>_spec.sv    Tier-1 properties and the design's own constant
//                       tie-offs, and nothing else. Clean, compilable, fed
//                       to a prover as it stands. A one-line ledger in the
//                       header says how much of the boundary got here.
//   <module>_notes.md   every Tier-2 entry: what did not arrive, or did not
//                       arrive whole, with the signal or the code that
//                       stopped it, and one pointer line per entry back to
//                       the boundary specification. Nothing here is asserted
//                       or assumed, so nothing here belongs in a .sv file.
//
// TWO READERS, TWO DIRECTORIES (ruling, Leiqi, 2026-08-05). The split above
// is a split of files; this is the same split on disk, because the notes were
// burying the specifications in their own directory -- PLENA_full's product is
// 215 `_spec.sv' among 3,940 `_notes.md'.
//
//   <outDir>/<module>_spec.sv          the root holds the Tier-1 files, and
//                                      nothing else
//   <outDir>/Tier2/<module>_notes.md   every notes file, one level down
//
// `Tier2/' is the only subdirectory the writer makes. Each file names the
// other by the path FROM ITSELF -- a specification points at
// `Tier2/<module>_notes.md', a notes file at `../<module>_spec.sv' -- so a
// pointer is followable from where it is read. Nothing else moves: the file
// set, the entries in each file and every count a run prints are what they
// were.
//
// Together they carry exactly what the single file used to: the split moves
// entries between files, it never drops one. test/tools/product_check.py
// reconciles the two against the pre-split bytes, entry by entry.
//
// THE VOCABULARY (PLAN-2d D1). Two strengths, named the way the paper names
// them, and never mixed:
//
//   Tier-1   stated at the boundary, carried here whole, round-trip checked.
//            Proving it of this module alone proves the boundary property on
//            this edge. Written out as a property, and carries a `proof:'
//            line -- what an engine said about it, or `unknown' when none has
//            been asked.
//   Tier-2   did not arrive, or did not arrive whole. Nothing is asserted or
//            assumed; the entry says what stopped it and points at the
//            boundary specification, which remains the place to read it.
//
// The design's own constant tie-offs are a third thing and are not a tier at
// all: they are entailed by the instantiation, not carried intent, and the
// file says so in a plain sentence rather than a label.
//
// Assertion vs assumption is decided by arrival direction (isAssumptionHere),
// not by the keyword the boundary author wrote: a boundary assertion whose
// signals all arrive through this module's inputs is an environment
// constraint here, and it is emitted as `assume'.

#ifndef VEVAL_TRANSPORT_MODULESPEC_H
#define VEVAL_TRANSPORT_MODULESPEC_H

#include "EnvironmentProfile.h"
#include "PropertyTransport.h"

#include <iosfwd>
#include <map>
#include <optional>
#include <string>
#include <vector>

class namespacet;

namespace veval {
namespace transport {

// The product writer's exact SVA body printer, shared with typed readback.
std::optional<std::string> renderProperty(const exprt&, const namespacet&);
std::optional<std::string> renderProperty(const exprt& expression,
                                          const exprt& original,
                                          const namespacet& ns);
std::string productClockPort(const InstanceEdge&, const std::string& overridePort = {});

struct DischargeReport;

// Receipt of the actual writer branch that omitted a checked field premise.
// This is adoption metadata, not another relation or a compiled target.
struct FieldProductOmission {
    std::string recordId, instance, property, sourceProperty, productFile, profile;
};

struct ModuleSpecStats {
    std::size_t files = 0;         // <module>_spec.sv written
    std::size_t notes = 0;         // Tier2/<module>_notes.md written
    std::size_t tier1 = 0;         // properties written out
    std::size_t designStated = 0;  // sigma tie-offs; separate denominator
    std::size_t tier2Partial = 0;  // arrived, but not whole: pointer entries
    std::size_t tier2Blocked = 0;  // did not arrive and WRITTEN OUT: sigma
                                   // refused the shape of the binding
    // Did not arrive and counted rather than written out: the refusal is a
    // fact about where the property is, not about the admitted fragment.
    // One counted line per (module, class) -- ruling D3.
    //
    // Counts what an earlier run would have written out, so that the two
    // numbers a run prints are comparable with the ones before the filter.
    // Rows nothing at all happened to were never written out by anybody and
    // are not counted here, though they do appear in the per-module
    // breakdown under `no port-binding relation'.
    //
    // Reported alongside tier2Blocked and never instead of it. The headline
    // a run prints stays the RAW number of pairs that did not carry --
    // tier2Blocked + tier2Aggregated -- because that is what the chip tables
    // and report.md's 66,152 count, and a filter that quietly shrank the
    // headline would be a filter that improved a published number.
    std::size_t tier2Aggregated = 0;
    // What the class lines in the notes files add up to, over every file.
    //
    // A THIRD POPULATION, and it is bigger than the second: the breakdown
    // counts every pair that did not carry to a module with a product,
    // including the ones nothing arrived at and no premise fired on, which
    // no run ever wrote out and which tier2Aggregated therefore excludes. On
    // coral tier2Blocked + tier2Aggregated is 66,152 and this is 67,766.
    // Kept apart and printed apart, because one number standing for two
    // populations is how a ledger starts lying.
    std::size_t tier2Counted = 0;
    // Products that print a name from another compilation unit and therefore
    // carry a prerequisite block (ruling 6). Reported so a run says out loud
    // how many of its files a reader cannot hand to a prover on their own.
    std::size_t prerequisite = 0;
    // Files left in the output directory by an EARLIER run that this one did
    // not write, and deleted. A module that used to receive something and no
    // longer does would otherwise keep its stale file, and a stale product is
    // worse than a missing one: it reads exactly like a current one.
    std::size_t stale = 0;
    // THE SPECIFICATION FILES THIS CALL WROTE, in the order it wrote them,
    // spelt as `outDir' was given.
    //
    // A caller that needs to open one cannot rebuild the name: the stem is
    // `sanitize(module)', or `sanitize(module + "__" + instanceKey)' when a
    // module has more than one instance among the transports handed in -- and
    // sanitize() (with a stable suffix for overly long names) turns a specialised netlist name
    // (`rvv_backend$RvvCore.backend') into a filename. A second copy of that
    // rule is a second thing that can be wrong: prove/SbyEngine.cpp carried
    // one, reconstructed `module + "_spec.sv"' with neither step, and blocked
    // 229 of coral's 248 escalation candidates with `no product was written
    // for this instance' while the file sat there under its real name. So the
    // writer says what it wrote, and nobody guesses.
    //
    // Additive: nothing else reads it, no count changes, and a caller that
    // ignores it sees the struct it always saw.
    std::vector<std::string> specFiles;
    std::vector<FieldProductOmission> fieldOmissions;
};

// One engine answer about one landing, in the words the product prints.
//
// Filled by prove::proveProducts (and by log/<bench>/verdicts.json on a
// regeneration); empty when nobody has asked, which is the default and prints
// as `unknown'.
struct ProofLine {
    // FOUR VERDICT values (Leiqi, 2026-08-03), never three and never two:
    //
    //   proved         an UNBOUNDED engine decided it for all executions.
    //                  k-induction only; `proved (k-induction, k=N)'.
    //   refuted        a counterexample exists, and the detail points at it.
    //   bounded-clean  a bounded run reached k=N and found nothing. That is
    //                  something -- no execution of N cycles breaks the
    //                  property -- and it is not a proof. Its own status so
    //                  that neither a reader nor a table can promote it.
    //   unknown        nobody decided it, and the detail says why: a valve
    //                  fired (timeout Ns, memory cap NG), or it was never
    //                  attempted.
    //
    // ... and TWO NON-VERDICTS, each with a word of its own so that neither
    // can be counted as an undecided obligation. A row carrying one of these
    // is a row no engine was ever asked, for a reason that is a property of
    // the question rather than of the budget:
    //
    //   unsupported    the property is not safety-only, so no finite trace
    //                  witnesses a violation and every safety encoding
    //                  "proves" it vacuously. Refused before any engine runs
    //                  (2026-08-08 liveness fail-closed).
    //   assume-only    the property is ASSUMED at this instance and
    //                  discharged where it is asserted -- never a proof
    //                  obligation here (2026-08-10). The same word the
    //                  paper's specification tables print in their fate cell.
    //
    // BOTH ARE INVISIBLE TO THE SBY ESCALATION, and by construction rather
    // than by a second rule: that pass reads rows whose status is `unknown'
    // and reads no others (prove/SbyEngine.cpp rule 1).
    std::string status = "unknown";
    // What to put in the parentheses, or after `refuted -- ': the engine, the
    // bound, the valve that fired, the pointer to the counterexample.
    std::string detail;
    // WHAT THE ENGINE WAS ASKED. A fingerprint of the property text this
    // verdict was decided against (propertyFingerprint below). A verdict is
    // an answer to a question; when the question is edited the answer is no
    // longer about it, and replaying it onto the new text would attach an
    // engine's name to a sentence no engine ever saw. Empty means the record
    // predates this field, which counts as "does not match".
    std::string content;
    // WHAT THE ENGINE WAS ALLOWED TO STAND ON. A fingerprint of the premises
    // and assumptions fed at this instance (prove::InstanceEnvironment).
    //
    // The other half of the same idea, and the half that stood open for a
    // round: a verdict decided with four assumptions in force is not an
    // answer about a module with three, and until this field existed the old
    // answer was replayed onto the new environment without a word. Kept
    // apart from `content' rather than mixed into it so the product can say
    // WHICH of the two changed -- a reader who edited a property and a reader
    // who added a tie-off are looking for different things.
    std::string environment;
    // WHERE THE COUNTEREXAMPLE IS, for a refutation that produced one:
    // `log/<bench>/cex/<property>__<instance>.txt', spelt exactly as the
    // run's `--log' was given. Empty for every other status, and empty for a
    // refutation whose attempt left no file behind.
    //
    // Derived evidence, not verdict content: the file is regenerated by the
    // run that decides the property, and it is deliberately NOT part of
    // either fingerprint above -- see writeVerdicts.
    std::string trace;
    // WHAT THIS VERDICT STOOD ON, in one word: `unconditional',
    // `conditional-refuted' or `conditional-undecided'. Empty on a landing
    // that has no verdict to qualify -- an assumption, or an attempt nobody
    // made.
    //
    // Derived rather than decided: it is recomputed from the run's own
    // discharge report every time (see transport/Discharge.h), so it is a
    // statement about the premises as they stand now and not a value that
    // can go stale in the record. It is NOT part of either fingerprint above
    // and it retires nothing: a proof does not stop being a proof of what it
    // proved because a premise elsewhere was refuted -- it stops being
    // unconditional, which is what this word says.
    std::string premiseTier;
    // WHICH ENGINE ANSWERED, when it was not this tool's own.
    //
    // Empty is the default and means the in-process engine the run asked for
    // -- k-induction, or the BMC scout behind it -- which is what every
    // verdict written before `--escalate' existed came from. A non-empty
    // value names an engine outside this process, currently only
    // `sby-smtbmc-boolector'.
    //
    // ADDITIVE IN EVERY SENSE. It is not part of either fingerprint above and
    // it retires nothing: which engine answered is a fact about how the
    // question was decided, not about the question or its environment. It is
    // written into the record only when it is non-empty, so a run with no
    // escalation writes the file it has always written, byte for byte.
    //
    // It exists because a table that merges two engines into one count is a
    // table that cannot be read: the encodings differ (three-axis disclosure
    // -- encoding / algorithm / solver), and the split has to survive from
    // the verdict all the way to the paper.
    std::string engine;
    // WHAT THIS VERDICT REPLACED, for a verdict an escalation decided:
    // `unknown'. Empty on every verdict the first engine asked decided.
    //
    // Kept beside `engine' rather than folded into `detail' because a reader
    // of the record must be able to select the escalated rows without parsing
    // prose. Not fingerprinted, retires nothing, written only when non-empty.
    std::string escalatedFrom;
    // Provenance for a landing that used a ConsFlow through-logic edge.
    // Empty means the existing binding-only route.
    std::string route;
    std::string symEvalRecord;
    std::string evidenceOrigin;
    // One settled antecedent fragment per symeval edge, rendered as
    // `<status>/<tier> -> tier <landing tier> (record-id)'.
    std::string symEvalAntecedent;
    // Cost of the in-process attempt(s) for this landing. An absent value
    // means no in-process engine was asked; the JSON ledger renders it null.
    std::optional<double> seconds;
    std::optional<long> peakRssKb;
    // Additive N7 audit data for an in-process attempt. These are names, not
    // fingerprints: a minimisation table must name what it removes.
    std::vector<std::string> assumptionsInForce;
    std::vector<std::string> assumptionsDropped;
};

// Key for the verdict map: one landing is one (instance, property) pair.
std::string proofKey(const std::string& instance, const std::string& property);

// Does this landing become a Tier-1 property in the product?
//
// Exported because the prover must decide exactly the entries the product
// prints: a verdict about anything else has no line to land on, and a Tier-1
// line with no verdict is the thing --prove exists to remove. One predicate,
// two readers -- see prove/ProductProof.cpp.
bool isTier1(const Transport&);

// A fingerprint of the property text the product prints for this landing --
// the exact sentence a prover is handed. Empty when the landing has no
// printed spelling, which no Tier-1 landing has.
//
// Exported for the same reason isTier1 is: the verdict record has to store
// what the engine was asked, and the product has to recognise it later. One
// function, so the two can never compute it differently.
std::string propertyFingerprint(const Transport&, const namespacet& ns);

// THE BOUNDARY SENTENCE THIS LANDING IS A COPY OF, in the top's own naming.
//
// propertyFingerprint above is per-LANDING: it hashes the sentence as it
// reads over one instance's ports, which is what a verdict was decided
// against and therefore what the replay gate must compare. This is the other
// end of the same rope -- the sentence the specification AUTHOR wrote, before
// any transport touched it -- and it is the same string for every copy of one
// boundary entry, whatever module the copy landed on and whatever the ports
// there are called.
//
// It exists so that the identity of an obligation can be its SENTENCE rather
// than its label; see transport/Discharge.cpp. Empty when this landing did
// not come straight from the boundary (`routeDepth' above 0 carries an
// intermediate monitor, not the author's), when the landing carries no source
// monitor at all, or when the shape has no SVA spelling -- and an empty
// answer must never be read as "the same as another empty answer".
std::string boundaryPropertyText(const Transport&, const namespacet& ns);

// The design's own whole-port and bit-range tie-offs on declared INPUT ports.
//
// Exported so that the sentence the product prints (`sigma_tie_0: assume
// property (... stall == 1'h0)') and the premise --prove feeds the engine are
// read from one place. Two readers of the edge would be two chances to feed
// an engine something the file does not say.
std::vector<ConstantBinding> constantInputBindings(const InstanceEdge&,
                                                   const namespacet& ns);

// The hash the verdict record's fingerprints are made with (FNV-1a, 64-bit,
// sixteen hex digits). Exported so that everything stored in that record --
// the property text here, the environment digest in prove/Environment.h -- is
// hashed by one function, and so that a value written today still means the
// same thing next month and on another machine.
std::string fingerprintOf(const std::string& text);

struct ModuleSpecOptions {
    // Local sampling input for products carrying properties; empty uses inference.
    std::string clockPort;
    // Clock-event products (see Invocation::multiclock), and each property's
    // source sampling net (`top.clk') by property name.
    bool multiclock = false;
    std::map<std::string, std::string> samplingClocks;
    // Export selection only; the transport graph and source inventory stay whole.
    std::string instanceOnly;
    // Where the `_spec.sv' products go, created if absent.
    std::string outDir;
    // Only the explanation files are optional. Classification, ledgers and
    // all semantic Tier-2 counts are computed regardless of this flag.
    bool tier2Notes = false;
    // The normal product keeps Tier-2 beside the Tier-1 files, under
    // `outDir/Tier2'. The unified result layout keeps it as a sibling
    // `tier2/' directory instead. Empty preserves the established layout.
    std::string tier2Dir;
    // Paths written into the two kinds of product. These are relative to the
    // file that carries them, not necessarily to `outDir'. Empty preserves
    // `Tier2/' from a spec and `../' from a note.
    std::string tier2Reference;
    std::string productReferenceFromTier2;
    // The boundary the obligations were stated at: its top module, and the
    // file that declares it when the invocation makes that discoverable.
    // The Tier-2 pointer lines name the file, because "go and read it" is
    // only useful with a path.
    std::string boundary;
    std::string boundarySpecPath;
    // A nonempty invocation adds a pointer to the command in the run log.
    std::string command;
    // How many properties the boundary states, for the header ledger. Zero
    // means "not supplied", and the ledger then counts what reached this run.
    std::size_t boundaryProperties = 0;
    // Verdicts by proofKey(), from this run's --prove or from a previous
    // run's verdicts.json. Absent keys print as plain `unknown'.
    std::map<std::string, ProofLine> proofs;
    // Per instance: the fingerprint of the premises and assumptions --prove
    // feeds there, and the lines describing them for the reader. Both come
    // from prove::environment(), so the file and the verdict record are
    // talking about the same environment by construction rather than by two
    // computations agreeing.
    std::map<std::string, std::string> environmentFingerprint;
    std::map<std::string, std::vector<std::string>> environmentShown;
    // Applied to emitted environment assumptions as well as to the matching
    // in-process proof attempt.
    EnvironmentProfile environmentProfile;
    // WHAT BECAME OF EVERY ASSUMPTION THIS PRODUCT STATES (transport/
    // Discharge.h). An assumed entry is never proved here -- it is proved
    // where it is asserted -- and this is how its `proof:' line says where
    // that was and what happened there.
    //
    // Computed once for the run and pointed at rather than copied, so the
    // file, log/<bench>/discharge.json and the run's own summary are three
    // readings of one computation. Null is legal and means nobody computed
    // one: the assumed entries then print the sentence the product printed
    // before the report existed, which names no site because none was
    // established. Every path through `veval transport' supplies one.
    const DischargeReport* discharge = nullptr;
    // THE RUN'S OWN INPUTS: the files handed to the frontend, in the order
    // the invocation gave them, and the `-I' directories it searched.
    //
    // Read for ONE purpose (ruling 6, 2026-08-04). A boundary may state a
    // property over a name that belongs to another compilation unit -- a
    // package member, `tl_pkg::Get', or a compilation-unit-scope name,
    // `$unit::C_BREAK' -- and the product then prints that name, because
    // printing the number instead would be a different sentence. Such a file
    // is NOT self-contained, and ruling 6 does not ask it to be: it asks it
    // to SAY SO, and to name the file that must be read before it. That name
    // is derived here, by looking for the declaration among these inputs, so
    // the annotation is a statement about the run that produced the file and
    // never a path compiled into the tool.
    std::vector<std::string> inputFiles;
    std::vector<std::string> includePaths;
};

// Write `<module>_spec.sv' and, if tier2Notes is enabled, Tier-2 explanation
// files. Returns counts independently of whether explanations were written.
// File publication/synchronization failures throw.
ModuleSpecStats writeModuleSpecs(const std::vector<Transport>& transports,
                                 const std::map<irep_idt, irep_idt>& aliases,
                                 const namespacet& ns,
                                 const ModuleSpecOptions& options);

}  // namespace transport
}  // namespace veval

#endif  // VEVAL_TRANSPORT_MODULESPEC_H
