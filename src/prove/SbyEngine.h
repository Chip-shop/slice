// SbyEngine: SymbiYosys as an ENGINE OF THIS TOOL, behind `--escalate sby'.
//
// PLAN-4 ran this as an external script over a finished ledger. The ruling of
// 2026-08-08 makes it an engine of veval itself, pre-freeze: a landing the
// in-process attempt left `unknown' is handed to stock sby + boolector in the
// same run, and its answer lands in the same verdict record, on the same row,
// under the same retirement rules -- with the engine named.
//
// WHY IT IS A LADDER AND NOT ONE MORE ATTEMPT. The in-process engine does not
// fail these rows on depth. It fails them on a per-attempt whole-chip
// formula-construction floor (~110 s measured) that spends the 60 s budget
// before solving starts; stock sby pays that floor once per cell and then
// gets 600 s of solver. Two coral rows the tool left unknown were DECIDED by
// exactly this flow -- one refuted, one proved by temporal induction at depth
// 5 -- which is the whole evidence for the ruling.
//
// FIVE SOUNDNESS RULES, carried over from the external pass and enforced here
// rather than in the adapter, because a rule that lives in the thing being
// driven is a rule the driver can be talked out of:
//
//   1. NOTHING IS EVER DOWNGRADED. An escalation is attempted only on a row
//      whose status is `unknown', and the row is written only if it still is.
//      A proof cannot become a refutation here, or a bounded-clean an
//      unknown, because the code never looks at a row that is not unknown.
//      The two NON-VERDICT words are out of reach for the same reason and
//      with no rule of their own: `unsupported' (liveness, refused before any
//      engine) and `assume-only' (the property is assumed at that instance,
//      so it was never an obligation) are not `unknown', so this pass never
//      reads them.
//   2. A REFUTATION IS ONLY A REFUTATION IF THE PREMISES HELD ON THE TRACE.
//      Every premise is emitted as a kept 1-bit witness wire and the
//      counterexample VCD is read back; a premise false anywhere on the trace
//      means the engine answered a WEAKER question, and the verdict is
//      withheld. This mirrors the in-process guard exactly.
//   3. A WITNESS-FREE REFUTATION IS NOT TRUSTED. `sby says FAIL' with no
//      trace, or with a trace that carries no witness, is recorded as an
//      unknown with that reason -- never as a refutation. An unaudited
//      refutation is the one failure mode that puts a false bug in a table.
//   4. LIVENESS IS REFUSED, LOUDLY. The encoding below is a safety encoding:
//      it checks an obligation at a bounded offset. Handing it a property
//      with a liveness part would produce a `proof' of something the encoding
//      never expressed -- vacuously, which is the pending in-process defect
//      this must not reproduce. `isSafetyOnly() == false' stops the cell with
//      a stated reason before any file is written.
//   5. THE PREMISE SET IS THE IN-PROCESS ONE OR THE CELL IS REFUSED. The
//      wrapper carries every same-instance assume the product carries, the
//      reset-contract gadget, and the derived-premise lines; an assume the
//      translator cannot encode REFUSES the cell rather than dropping it,
//      because a dropped premise answers a different question (M-09).
//
// WHAT A SBY VERDICT IS WORTH, downstream: exactly what an in-process verdict
// of the same word is worth. `proved' is a proof and licenses the assumes
// discharged against it; `refuted' is a refutation; `bounded-clean' is
// bounded-clean. The discharge machinery and the premise tiers read the
// status field and nothing else, so they treat the two identically without
// knowing the difference exists -- which is the point. The engine is
// recorded, and disclosed in every count, precisely SO THAT nothing else has
// to branch on it.
//
// WHERE THE LINE BETWEEN THIS FILE AND THE ADAPTER FALLS. This file owns
// eligibility, the liveness refusal, the caps, the product the cell is built
// from, and the mapping from the adapter's vocabulary into the tool's four
// words. scripts/sby_engine.py owns the translation into the yosys subset,
// the sby invocation and the VCD read-back -- the proven logic of PLAN-4's
// script, factored rather than reimplemented. The boundary is one exec per
// escalated landing and a flat `key<TAB>value' block on stdout, so neither
// side needs a JSON parser it does not have.

#ifndef VEVAL_PROVE_SBYENGINE_H
#define VEVAL_PROVE_SBYENGINE_H

#include "ProductProof.h"

#include "../transport/ModuleSpec.h"
#include "../transport/PropertyTransport.h"

#include <iosfwd>
#include <map>
#include <string>
#include <vector>

class namespacet;

namespace veval {
namespace prove {

// One rung of the ladder: what to call it, `prove' or `bmc', and how deep.
struct SbyStage {
    std::string name;
    std::string mode;
    std::size_t depth = 0;
};

// The ruled default ladder: cheap induction first, then a deeper induction,
// then a bounded sweep that at least establishes a bound when neither closes.
// Configurable from the command line so that a run says what it used.
std::vector<SbyStage> defaultSbyLadder();

struct SbyOptions {
    // Off unless `--escalate sby' was given. Everything in this file is
    // unreachable otherwise, which is what makes the default path byte-
    // identical to the run before it existed.
    bool enabled = false;
    // The adapter and the interpreter that runs it. The adapter is resolved
    // by the caller (see resolveSbyAdapter) so that a missing one is a clear
    // error at start-up rather than a failure per landing.
    std::string python = "python3";
    std::string adapter;
    // Where the cells go: one directory per (instance, property), holding the
    // wrapper, the sby configs, the solver output, the traces and cell.json.
    // Beside the log, because it is evidence for what the record says.
    std::string workDir;
    // WHAT THE DESIGN IS, for stock yosys: the run's own input files with the
    // BOUNDARY SPECIFICATION removed. The boundary file states properties in
    // SVA that the OSS yosys front end cannot parse, and it is not part of
    // the design in any case -- the product's own wrapper replaces it.
    std::vector<std::string> designFiles;
    std::vector<std::string> includePaths;
    std::vector<std::string> defines;
    // Mirrors the run's own front-end setting rather than being fixed, so the
    // escalation parses the design the way the in-process attempt did.
    bool systemVerilog = true;
    // The per-stage caps. Defaults are the ruled 600 s and 32 GB -- the same
    // shape of budget as `--prove-timeout' / `--prove-memory' and for the same
    // reason: an uncapped attempt makes the verdict a property of the host.
    double wallLimitSeconds = 600;
    double memoryGb = 32;
    // Where the OSS CAD Suite lives; empty lets the adapter use its default
    // (~/.local/oss-cad-suite/bin).
    std::string ossCadBin;
    std::vector<SbyStage> stages = defaultSbyLadder();
    // The scratch directory the one-instance products are rendered into.
    std::string productDir;
};

// What an escalation pass did, for the per-engine split the run prints.
//
// Every landing considered ends in exactly one of these, and they sum to
// `considered': no outcome is silently absent from the count.
struct SbyStats {
    // What became of one population of cells. Spelt once and used twice --
    // for every landing the pass considered, and for the whole-design
    // landings alone -- so the two can never fall out of step, which two
    // hand-maintained copies of nine counters eventually would.
    struct Outcomes {
        std::size_t considered = 0;
        std::size_t proved = 0;
        std::size_t refuted = 0;
        std::size_t boundedClean = 0;
        // Refused before an engine ran: a liveness property, or a translator
        // that will not encode the shape. Kept apart from `undecided' because
        // a refusal is a statement about this adapter and an undecided is a
        // statement about the question.
        std::size_t refusedLiveness = 0;
        std::size_t refusedTranslator = 0;
        // A refutation the premise audit would not certify, and therefore not
        // a refutation. Counted on its own so it can never hide inside
        // `undecided'.
        std::size_t withheld = 0;
        std::size_t undecided = 0;
        // The adapter itself failed -- missing, crashed, or answered nothing.
        std::size_t adapterFailed = 0;
    };
    // EVERY LANDING THE PASS CONSIDERED, whole-design ones included.
    Outcomes all;
    // THE WHOLE-DESIGN LANDINGS, COUNTED APART. The in-process pass does not
    // attempt these -- a monolithic proof is not this tool's obligation --
    // and since the ruling of 2026-08-10 they are offered to the outside
    // engine anyway, because that is the comparison the paper is about. A
    // SUBSET of `all' and never a second population: whatever the paper says
    // about the chip-level cells, the totals already contain it.
    Outcomes wholeDesign;
};

// Where scripts/sby_engine.py is, given how veval was invoked.
//
// In order: $VEVAL_SBY_ADAPTER, then `<dir of argv[0]>/../scripts/
// sby_engine.py'. Returns empty when neither is a readable file; the caller
// then refuses the run rather than failing one landing at a time.
std::string resolveSbyAdapter(const std::string& argv0);

// Escalate every landing this run left `unknown' that an engine gave up on --
// and every whole-design landing it declined to attempt.
//
// `verdicts' is updated in place. Rows that are not unknown are not read.
// Rows that were never attempted are escalated in ONE case and one only, the
// ruling of 2026-08-10: the landing on the whole-design instance, whose
// in-process line reads `not attempted: whole-design instance; monolithic
// proof is out of scope'. That exclusion is about what THIS tool proves, and
// the chip-level obligation is precisely where stock sby is the comparison
// the paper is measuring; the deeper landings of the same property are
// decided by us in the same run. Every other `not attempted' row stays out of
// scope, because answering more than was asked would change what the pass
// measures.
//
// The one-instance products the cells are built from are rendered here, from
// `transports' and the same ModuleSpecOptions the run's own product uses, so
// the sentence sby is given is the sentence the product prints. One render
// per distinct instance, not per landing.
SbyStats escalate(const std::vector<transport::Transport>& transports,
                  const std::map<irep_idt, irep_idt>& aliases,
                  const namespacet& ns,
                  const transport::ModuleSpecOptions& productTemplate,
                  const SbyOptions& options, VerdictMap& verdicts,
                  std::ostream& progress);

// The per-engine split, in one paragraph on stderr.
//
// NEVER a merged single count (the ruling is explicit): a reader is told how
// many rows this tool's own engine decided and how many stock sby decided
// after an escalation, with the refusals and the withheld refutations named
// rather than folded into `unknown'.
void writeEngineSplit(const VerdictMap& verdicts, const SbyStats& stats,
                      std::ostream& out);

}  // namespace prove
}  // namespace veval

#endif  // VEVAL_PROVE_SBYENGINE_H
