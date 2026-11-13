// PropertyLowering: move a property stated at a parent's boundary down an
// instantiation edge, so the child can be proved on its own.
//
// The two halves this joins are sigma (ConnectionMap) and the monitor
// representation (PropertyMonitor). Its atoms are expressions over the
// parent's signals; sigma says what each of the child's ports is bound to on
// the parent's side. Rewriting the atoms through sigma gives a monitor over
// the child's ports, with the automaton itself untouched.
//
// Direction is the thing to keep straight. Sigma maps child port -> parent
// expression, and transporting downwards needs the inverse. That inverse
// exists when a port is bound to a whole signal: the parent's `sig` is the
// child's `port`, so an atom mentioning `sig` becomes one mentioning `port`.
// It does not exist when the parent computes what it drives -- `.p(a & b)`
// cannot tell you what `a` is from inside the child -- and it exists only
// over some bits when the binding is a slice.
//
// So a transport is not a yes or no. It is:
//
//   Full     every signal the property mentions reaches the child whole. The
//            transported monitor is equivalent on this edge.
//   Partial  some signals reach it only through a slice or concatenation.
//            The transported monitor is about those bits; the rest of the
//            original property is not carried, and `unreachable` says which.
//   Blocked  a signal the property depends on is computed by the parent, or
//            is local to the parent and never reaches this child at all.
//
// Blocked is a normal outcome, not an error. Most properties of a parent have
// nothing to do with most of its children, and saying so precisely is more
// useful than a monitor that quietly refers to signals the child does not
// have.

#ifndef VEVAL_LOWERING_PROPERTYTRANSPORT_H
#define VEVAL_LOWERING_PROPERTYTRANSPORT_H

#include "../sva/PropertyMonitor.h"
#include "ConnectionMap.h"

#include <util/mp_arith.h>

#include <iosfwd>
#include <map>
#include <memory>
#include <set>
#include <string>
#include <vector>
#include <unordered_map>

namespace veval {
namespace lowering {

enum class LoweringCoverage {
    Full,
    Partial,
    Blocked,
};

std::string toString(LoweringCoverage);

// What a landing is worth AS A PREMISE (SPEC-broadcast D6).
//
// The three grades are archive/SPEC-soundness-experiment.md Part A's, and
// the reason they are a separate judgment from `LoweringCoverage' is that a
// transported ASSERTION and a transported ASSUMPTION fail in opposite
// directions. An assertion that arrived only in part claims too much and is
// refused. An assumption that arrived only in part constrains too little,
// which is the safe direction -- but only when what survived is genuinely
// implied by what the author wrote, and that is not free.
//
//   ClaimedSyntactic   everything arrived and the round trip held. The
//                      sentence here is the author's sentence, re-expressed.
//
//   SoundAsConstraint  part arrived, and the part that did is a sound
//                      constraint on this module by itself: the binding
//                      carries SOME BITS of every signal the monitor keeps,
//                      and the monitor is certified over exactly those bits.
//                      Usable as an assumption; never a Tier-1 property,
//                      because it is weaker than what the author wrote.
//
//   Refused            anything else -- and in particular the case that
//                      widening `partial' created: a signal with no binding
//                      at all. Dropping such an atom does not weaken the
//                      sentence, it changes the subject; the surviving text
//                      names a signal this module does not have. A wrong
//                      assumption is the one error that makes proofs pass,
//                      so this is the fail-closed default.
enum class AssumeGrade {
    ClaimedSyntactic,
    SoundAsConstraint,
    Refused,
};

std::string toString(AssumeGrade);

// Why an observation did not carry.
//
// One code per PREMISE of the transport judgment, so that "is the list of
// reasons complete?" has a constructive answer rather than a promise: there
// is a code for every way the judgment can fail and no other way to fail.
//
// Every premise is evaluated -- there is no early exit. An earlier design
// reported only the first failure, and its own worked example killed it: a
// port bound to `f(a[3:0], b)' fails BOTH the aggregate side-condition and
// the binding classification, and with the fallback tested first the
// aggregate code could never be reported by any input at all. Reporting the
// first failure also makes the published distribution a function of the
// order the tests happen to be written in. So: collect them all, and let a
// frozen precedence table pick the label.
enum class ReasonCode {
    // The property reads INTERNALS of a module with no body. A landing on
    // such a module's PORTS is an ordinary landing and may be certified --
    // the interface contract survives even when the body is abstracted.
    BlackboxInterface,
    // The `disable iff' guard itself cannot be carried, so the transported
    // property would abort on a condition the child does not have.
    DisableIffIncompatible,
    // The port is tied to a literal: no parent signal to invert.
    Constant,
    // No evidence that the observation's bits ARE the port's bits in the
    // same cycle.
    //
    // The base timing code, and the phrasing matters. The failure is never
    // "a register was seen": a port bound to a register's OUTPUT is a
    // perfectly good same-cycle landing on that output. What cannot be done
    // is to treat a register's INPUT as a same-cycle rename of its output.
    NoSameCycleWitness,
    // NoSameCycleWitness, upgraded: a sequential path from the observation
    // to a port was found in the transition relation, with the hop list as
    // evidence. Never claims the two correspond k cycles later -- a mux,
    // stall, flush or reset in between breaks that reading and this has not
    // checked for one.
    Registered,
    // NoSameCycleWitness, upgraded: the path crosses clock domains. Emitted
    // only once a validated positive case exists; a detector with no
    // positive case is as unauditable as a name heuristic.
    CrossClock,
    // A non-constant index, so which bits are carried is not decidable
    // statically.
    DynamicSelect,
    // The binding tiles bits from several signals, or pads with constants.
    // A limit of the admitted fragment rather than a semantic impossibility:
    // with per-bit source certificates such a binding could carry.
    MultiSignalAggregate,
    // Zero width, a non-symbol source, or an implicit extension.
    WidthType,
    // The port carries some bits of the signal exactly, but this property
    // reads outside them.
    //
    // A distinct failure from WidthType and the reason it is worth its own
    // code: the binding is entirely legal and the bits are carried cleanly;
    // it is THIS property that reads out of range, and a different property
    // over the same edge would carry. The notice can therefore say which
    // bits the module does have, which is actionable, instead of "the tool
    // does not support this". Pending adjudication of the closed-set
    // extension (讨论.md, 2026-08-01) this renders as `WIDTH-TYPE/read-outside'.
    ReadOutsideSlice,
    // The WHOLE and SLICE rules do not apply to this binding at all.
    //
    // The global fallback, and it is tested strictly LAST so that it cannot
    // mask a more specific premise. The bucket that has to shrink as the
    // other codes are implemented.
    ComputedComb,
};

std::string toString(ReasonCode);

// THE THREE AXES (TODO.md 4).
//
// An observation's outcome answers three questions, from three different
// places, and they were all crammed into one flat `vector<ReasonCode>' plus a
// `vector<string>' of route tags bolted on afterwards:
//
//   what sigma has for it            invar()   -- the port bindings
//   what happens when sigma has      trans()   -- the transition relation
//     nothing usable
//   what the observation IS          the property's own syntax
//
// Flat, every consumer had to re-derive which code came from which question
// by knowing the code names, and "is the list complete" had no constructive
// answer. Separated, each axis is a closed set with its own source, and the
// flat forms below -- reasons() and path() -- are RENDERINGS of the axes.
// Nothing decides anything by reading them, and nothing can push a string
// into the route that no axis accounts for.

// AXIS 1 -- what sigma has for this observation at this edge, from invar().
//
// A fact about port bindings and nothing else. Timing does not appear here:
// a port bound to a register's OUTPUT is `Whole', because it is.
struct EdgeFact {
    enum class Kind {
        // No binding at this edge mentions the signal.
        None,
        // The signal is already named under this instance -- a hierarchical
        // reference in the specification. Neither a refusal nor a mapping:
        // the third destination.
        AlreadyLocal,
        // A port equals it.
        Whole,
        // It arrives through runs, and this property reads inside one.
        SliceCarried,
        // The runs are clean and carry specific bits; THIS property reads
        // outside them. A property over the carried bits would transport
        // across the same edge.
        SliceOutside,
        // asSlice refused the binding itself: several signals tiled, a
        // constant pad, a dynamic index. No property transports across it.
        SliceRefused,
    };
    Kind kind = Kind::None;

    // The port is the same net under a different SHAPE -- a packed struct at
    // the boundary, the vector it is laid out as inside. The substitution is
    // sound; the expression around it needed a cast.
    bool retyped = false;

    // The signal is the bitwise complement of the net bound to the port
    // (`assign v = ~s; u(.p(v))'), so it was carried as `~p'. Complement is
    // a bijection on the bits; the round trip undoes it.
    bool complemented = false;

    // The signal's only route into this child is a port tied to a literal.
    // A fact about the binding census rather than about any property: see
    // test/tools/reason_unit.sv, where this is documented as a code no
    // observation can make fire.
    bool tiedOff = false;

    // The parent computes what it drives, so from inside the child there is
    // no way to recover the signal.
    bool parentComputes = false;

    // Which side-conditions the binding violates, when `kind' is
    // SliceRefused. Read off the binding's shape, exhaustively.
    std::vector<ReasonCode> shapeCodes;

    // The instance's module has no body. Strictly a fact about the TARGET
    // rather than about the observation, kept here because a reader looking
    // for why an observation stopped looks at the fate.
    bool blackboxTarget = false;
};

// AXIS 2 -- where the observation falls when axis 1 has no usable edge,
// read from trans().
//
// Consulted ONLY for observations axis 1 could not carry. The transition
// relation says what a signal becomes a cycle later, and that is never
// grounds for rewriting a property about this cycle -- see carry(), which
// cannot see this axis at all.
enum class FallFact {
    // Axis 1 answered; trans() was not consulted.
    NotAsked,
    // Nothing about this instance mentions the signal, this cycle or later.
    // Not a refusal of anything: the property has nothing to say here.
    NoRelation,
    // A sequential path from the observation to a port of this instance
    // exists, with the hop list as evidence.
    Registered,
    // ... and it crosses clock domains, so "a cycle later" is not even a
    // well-formed statement about it.
    CrossClock,
};

// AXIS 3 -- what the observation IS in the property, from its syntax.
enum class RoleFact {
    // An ordinary atomic proposition.
    Observation,
    // A signal of the `disable iff' guard. It fails differently: a guard that
    // cannot be carried does not make the property partly true of the child,
    // it makes the transported property abort on a condition the child does
    // not have.
    AbortAtom,
};

// What happened to one signal the property mentions.
struct SignalFate {
    // The parent's name for it.
    std::string parentSignal;
    // The child port it became, empty when it did not transport.
    std::string childPort;
    // Whole, Partial, Constant or Computed, as sigma classified the binding
    // it went through. Absent from `reached' means it never reached the
    // child.
    BindingKind through = BindingKind::Computed;
    bool reached = false;
    // Why not, when it did not: the prose, kept for the human reader.
    std::string blockedBy;

    EdgeFact edge;
    FallFact fall = FallFact::NotAsked;
    RoleFact role = RoleFact::Observation;

    // Does this instance DRIVE the signal, rather than receive it?
    //
    // The same fact PropertyLanding::isAssumptionHere is the conjunction of -- set
    // at the three places carry() concludes it, and set there so that a
    // reader who has been told a property is an obligation of this module can
    // be told WHICH signal makes it one. Nothing decides anything by it: it
    // is the per-signal record behind a per-property flag that already
    // existed.
    bool driven = false;

    // What can be shown to somebody reading a notice: the computed term, the
    // hop list of a sequential path, or which bits the port does carry.
    std::string witness;
    // Which of the three witness shapes, or empty. See ATTRIBUTION.md 2.
    std::string witnessKind;

    // Every premise that failed, as a set. Empty when the observation
    // carried -- a landing has no premise to have failed.
    //
    // Rendered from the axes rather than accumulated, so that the set is a
    // FUNCTION of what was measured. Accumulated, it depended on the order
    // the tests happened to be written in, which is how the catch-all came
    // to mask MULTI-SIGNAL-AGGREGATE for every input there is.
    std::vector<ReasonCode> reasons() const;

    // Which routing decisions this observation actually took.
    //
    // One tag per branch point that ROUTES a signal. Formatting branches are
    // not tagged -- they change how a thing is printed, never where it went.
    //
    // Exists to answer a question nobody could answer by reading: how many
    // DISTINCT paths do 157 intent entries actually take through this code?
    // The answer is whatever it is; the tags are emitted so it can be counted
    // rather than guessed at. Rendered from the axes for the same reason
    // reasons() is: a route the axes do not account for is not a route, it is
    // a stray string.
    std::vector<std::string> path() const;
};

// The highest-precedence code of a set: the label, where `reasons' is the
// record. Revising the table relabels; it never moves the record.
ReasonCode primaryReason(const std::vector<ReasonCode>&);

// Is this signal, as the design shows it, the global clock or reset?
//
// A DISCLOSED NAME CONVENTION, not a derivation, and the one place it is
// spelt: `clk', `clock', `clk_i', `rst', `reset', `rst_n', `rst_ni',
// `resetn', `rstn'. A design that calls its reset something else is
// misclassified here, and that is a limitation to state rather than a bug to
// hide.
//
// It has two readers and they want the same thing. PropertyLanding asks it to
// decide whether a landing MENTIONS CONTEXT (PropertyLanding::mentionsInput): a
// property guarded by reset is still one somebody could have written for the
// module alone, so reset arriving is not context. The product's notes writer
// asks it to decide whether an observation arriving gives the property any
// RELATION to this instance: clock and reset arrive at every instance of the
// design, so "reset arrived" is a fact about the clock tree and says nothing
// about this property and this module. Exported so the two cannot drift into
// two conventions.
bool globalClockOrReset(const std::string& shownName);

// One run of a parent signal that a child port carries:
// `port[portLo +: width] == sig[sigLo +: width]'. Direction does not matter --
// it is an equality among the state constraints either way.
//
// A binding is a LIST of these, because a port is often a concatenation of
// pieces of one bundle rather than one contiguous slice of it. On PLENA every
// partial binding into a datapath module is such a concatenation, so handling
// only the single-run case carried almost nothing.
//
// A run belongs to ONE signal. A port bound to `{s_1, s_0}' therefore has one
// run per member, each recorded against the member it carries, and the source
// signal of every run is on the record -- see PropertyLanding::ClaimedRebase, which
// is what the certificate exports.
//
// Public because a certificate has to state the arithmetic it claims, so an
// outside checker can redo it rather than believe it.
struct Segment {
    mp_integer portLo;
    mp_integer sigLo;
    mp_integer width;
};

// Manually constructed rows share the same immutable empty connection table.
inline const std::shared_ptr<const InstanceEdge>& emptyTransportEdge() {
    static const auto edge = std::make_shared<const InstanceEdge>();
    return edge;
}

struct PropertyLanding {
    struct FlowEdge {
        std::string kind;
        std::string record;
        std::string detail;
    };

    std::string property;
    // Carried from the monitor: what the specification author wrote.
    bool isAssumption = false;

    // Carried from the monitor: this is a reset-contract entry (PLAN-3a W1),
    // an environment fact stated once at the chip's top boundary and read at
    // the INITIAL INSTANT only. See sva::Monitor::isResetContract.
    //
    // It rides the ordinary transport channel -- that is how `rstn' is
    // re-expressed in each child's own naming -- and then leaves it: it is
    // not an obligation, not a Tier-1 entry, not an intent, and NOT usable as
    // an ordinary always-assumption. artifacts::environment() picks it up from
    // here and turns it into an initial-instant premise.
    bool isResetContract = false;

    // Full transport of a stronger, abort-free assertion body. The body
    // round-trips, but a local counterexample need not violate the source.
    bool abortDropped = false;

    // Every signal this property mentions arrives through an INPUT of the
    // child, so the child cannot violate it: it is a constraint on the
    // child's environment, not an property on the child.
    //
    // Direction decides this, not the keyword the author used. A property
    // asserting that the decoder never issues an undefined opcode is an
    // assertion about PLENA; carried into the matrix machine, which only
    // reads the decoded bundle, it is something that machine may RELY on.
    // Hand-writing such an environment model is where most of the work in
    // modular verification goes, and here it falls out of the same
    // specification as the properties. A strengthened abort-free assertion
    // is an exception: it remains an obligation even over input-only ports,
    // because the guarded source does not grant the stronger body.
    bool isAssumptionHere = false;

    // The property mentions at least one signal that ARRIVES at the child.
    //
    // This is what separates a property somebody could have written for the
    // module in isolation from one they could not. A property over the
    // module's own outputs is visible in its source; a property that
    // constrains what is fed to it is about how the module is USED, and
    // nothing in the module says who uses it or how.
    bool mentionsInput = false;

    // PLACEMENT (see singlePathPlacement). A landing the paper's rule
    // does not check here: the property can be represented at this instance,
    // which is what `result' and the reach report say, but it stays at
    // `stoppedAt' because the path ended there. Products, proofs, discharge
    // and lowering treat an unplaced landing as absent; the manifest keeps
    // it, with the reason, so nothing goes silently missing.
    bool placed = true;
    std::string stoppedAt;
    std::string stopReason;
    // How deep in the hierarchy the property landed. 1 is an immediate
    // child of the top.
    //
    // Depth above 1 is the whole point and it does not come for free. Two
    // things had to be right. A property stated at the top is named in the
    // top's signals, so it matches only the edges leaving the top; reaching a
    // grandchild means transporting the ALREADY TRANSPORTED monitor again,
    // from the child's naming. And a design almost never hands a child's port
    // straight to the boundary, so the renames in between have to be followed
    // too -- see signalAliases. Without either, every deep edge reports "does
    // not reach this instance", truthfully and uselessly.
    std::size_t depth = 1;
    // How many transports were chained to produce this one.
    //
    // Not the same as `depth', which is where the INSTANCE sits in the
    // hierarchy and is identical for every route to it. This is how far the
    // monitor travelled to be evaluated here, and it is what tells two
    // evaluations of the same pair apart: the one that came straight from the
    // boundary names the parent's signals in the boundary's scope, which is
    // the scope the specification a reader will open is written in.
    std::size_t routeDepth = 0;
    // The edge this went down, e.g. "top.u_c0 : child".
    std::string instance;
    std::string module;

    LoweringCoverage result = LoweringCoverage::Blocked;

    // WAS A MONITOR BUILT FOR THIS LANDING AT ALL?
    //
    // True when every observation carried across a binding sigma admits --
    // which is what `result != Blocked' meant before D6 widened `partial'.
    // The substituted monitor, the claims and the round trip exist only for
    // these, and every consumer that reads any of the three has to ask this
    // rather than the result.
    //
    // Without it a part-arrived landing reads as a landing whose ROUND TRIP
    // FAILED -- roundTrips is false either way -- and the product said so, in
    // a sentence about a check that was never attempted.
    bool certified = false;

    // Does substituting sigma back into the property recover the property
    // it came from?
    //
    // This is the only check there is that an property says what it should.
    // Everything else counts properties, and a count is indifferent to
    // whether a bit index was rebased onto the wrong half of a port -- that
    // failure produces an property about the child that is perfectly
    // provable and about the wrong thing.
    //
    // False on a Blocked transport, where there is nothing to check.
    //
    // Checked against the ORIGINAL property, all the way back up the route
    // (Leiqi, 2026-10-22): a landing two edges down is undone twice and
    // compared with what the author wrote at the boundary, not with its
    // parent's version. Before that, a rewriting error at the first edge was
    // invisible from the second: the grandchild recovered its parent's
    // sentence exactly, and that sentence was already wrong. Width-preserving
    // type conversions are ignored in the comparison -- the same bits under
    // another declared shape are the same wires -- and width-changing ones
    // are not, which is what makes a truncating connection fail at every
    // depth below it.
    bool roundTrips = false;
    // The one-edge check against the parent's version, kept for diagnosis.
    bool roundTripsOneHop = false;

    // Did the PRINTABLE form survive the bit-select rebasing?
    //
    // `monitor.sourceProperty' travels alongside the automaton so that the
    // product can be SVA rather than a monitor dump. A SUBSTITUTION carries
    // it for free -- substituteAtoms rewrites both. A REBASE did not: it
    // turns `sig[19:16]' into `port[3:0]', and until this was written it was
    // applied to the automaton and to nothing else. A landing through a slice
    // therefore printed the PARENT's name at the PARENT's bit bounds, under
    // the label `equivalent': not compilable against the module, and wrong
    // about which bits it meant. Measured on a four-lane bundle, the product
    // read `probe.bundle[23:20]' where the certified monitor read
    // `u_lane2.elem[7:4]'.
    //
    // False when the rebase cannot be expressed in the printed form:
    //
    //   more than one run   the binding carries the signal in several
    //                       pieces. The real shape is a sign extension --
    //                       `.exp_a({signed_exp_a[6], signed_exp_a})',
    //                       PLENA's fp comparator, three instances -- where
    //                       bit 6 arrives TWICE, so which select the printed
    //                       property should read is not determined by the
    //                       transport. The automaton is still certified; the
    //                       printed form is withheld.
    //   the read did not    the printed tree holds a read the rebaser could
    //   rewrite             not rewrite.
    //
    // Such a landing is recorded as a comment that says which, rather than
    // printed. True when no rebase happened at all.
    //
    // A whole-member concatenation is printable and prints: each member is one
    // run, so `s_1' bound as `port = {s_1, s_0}' prints as the port's own bit
    // range `port[lo_1 + |s_1| - 1 : lo_1]'. Several members of one property
    // rebase onto the same port independently, and all of them have to print
    // for the sentence to be written.
    bool rebasePrintable = true;

    // The monitor over the child's ports. Only meaningful when the result is
    // Full or Partial.
    sva::Monitor monitor = sva::emptyMonitor();

    // The monitor as it ARRIVED at this edge, before anything here touched
    // it, kept only on a landing.
    //
    // This exists for the independent checker and for nothing else. The
    // round trip above shares `substituteAtoms' with the transport it is
    // checking, so it can only catch a rewriter that is not injective -- a
    // rewriter that is consistently wrong passes it every time. An outside
    // checker needs the two ends and the raw evidence, and this is one end.
    // Blocked transports do not carry it: there is no landing to certify and
    // keeping a monitor copy per refused pair is what would make a chip-wide
    // run unaffordable.
    sva::Monitor source = sva::emptyMonitor();

    // What this code CLAIMS it did: the atom substitution and the bit-select
    // rebases, as data.
    //
    // Deliberately not the basis of any check. The checker rebuilds its own
    // map from the raw elaborated equalities, and then compares -- so a
    // disagreement between the rebuilt map and this one is itself a finding.
    // Handing the checker our parsed map and asking it to apply that would
    // make it a second consumer of the same possibly-wrong reading, which is
    // the failure the review named.
    std::map<irep_idt, exprt> claimedSubstitution;
    struct ClaimedRebase {
        symbol_exprt name;
        symbol_exprt port;
        std::vector<Segment> segments;
        // The fixed layout covers every source bit. A read can use a
        // contiguous field or concatenate several fields, with a deterministic
        // lowest-position choice for duplicated bits. This is coverage, not
        // a bijection or proof that a signed whole expression is printable.
        bool wholeSignal = false;
        // ... and a read of the signal as a whole was in fact rewritten that
        // way, rather than every read of it naming bits explicitly.
        //
        // Coverage above is about the binding; this records whether an
        // actual whole-value read was rebuilt. Exact unsigned contiguous reads
        // are normalized during the inverse check. Signed values/selects are
        // kept distinct, and unsupported signing is refused.
        bool wholeRead = false;
    };
    std::vector<ClaimedRebase> claimedRebases;

    std::vector<SignalFate> fates;

    // The edge this came down, kept so a caller can check that a standalone
    // elaboration of `module' is the same module the instance is. See
    // elaborationMismatch: without that check a proof can be about a
    // differently-parameterised copy and say so nowhere.
    std::shared_ptr<const InstanceEdge> edge = emptyTransportEdge();

    // The binding-only path predates this field and leaves it empty. A
    // through-logic landing carries the checked symbolic-evaluation record(s)
    // that changed its sentence before ordinary ownership transport resumed.
    std::vector<FlowEdge> flowEdges;
    std::string evidenceOrigin;

    // The signals that stopped the transport, for a one-line explanation.
    std::vector<std::string> unreachable() const;

    // D6's two halves of the same list, as the ledger reports them.
    //
    // `arrived' and `dropped' partition the fates: a record is `full' when
    // dropped is empty, `blocked' when arrived is, and `partial' in between.
    // Nothing else in the tool decides those three, so a reader can check
    // the classification against the lists rather than take it.
    std::vector<std::string> arrived() const;

    struct Dropped {
        std::string signal;
        // The reason vocabulary, ruled at checkpoint 1: `toString(ReasonCode)'
        // for anything with a code, and `no-port-binding' for a signal sigma
        // has no entry for at all.
        std::string reason;
        std::vector<std::string> reasons;
    };
    std::vector<Dropped> dropped() const;
};

// The premise grade of one landing. Total, and computed from the record
// alone -- no state of its own, so a ledger row and the tool agree by
// construction.
AssumeGrade assumeGrade(const PropertyLanding&);

// The one name for `no binding at all', shared by the ledger writer, the
// reach report and the notes so the three cannot drift.
extern const char* const kNoPortBinding;

// The RECORD-level reason, from the per-signal ones (checkpoint 1, ruled
// 2026-09-05): the highest code any dropped signal carries, by PRECEDENCE,
// and `no-port-binding' when every dropped signal has no code at all.
//
// One function, so the ledger, the reach report and the Tier-2 notes cannot
// each pick a different signal's reason and call it the record's. Empty on a
// record that dropped nothing.
std::string stopReason(const PropertyLanding&);

// Every code any dropped signal carries, deduplicated, in PRECEDENCE order.
// The paper's bottom-class distribution wants the whole list, not the
// leading one.
std::vector<std::string> stopReasons(const PropertyLanding&);

// Push one property down one edge.
//
// `aliases' maps a signal to the representative of the names that denote the
// same net -- see ConnectionMap::signalAliases. A property is written in the
// names the boundary uses, and a design almost never hands a child's port
// straight to the boundary; without following the renames, a property about
// a chip output does not reach the child that drives it. Pass an empty map to
// consider only direct port bindings.
// Which signals reach a register's input, read from the transition relation.
//
// Sigma comes from invar(), and a register is not there: `always_ff q <= d'
// appears in trans() as `next(q) == d' and nowhere in invar(). So an
// observation naming d, carried towards a child whose port is bound to q,
// finds no entry and is reported as unrelated to that child -- which is
// false. It does reach it; it arrives a cycle later. The drift experiment's
// 25 lost landings are exactly this, and reporting them as unrelated is
// worse than saying nothing, because it denies a real intent in writing.
//
// This map exists ONLY to say that in a refusal. It is an optional argument,
// defaulted to empty, and the code that builds substitutions never receives
// it -- the blindness is structural rather than remembered. A property about
// this cycle must never be rewritten onto a signal holding the value one
// cycle later.
using DelayedDrives = std::map<irep_idt, std::set<irep_idt>>;

DelayedDrives delayedDrives(const transition_systemt&);

// The alias map read the other way: representative -> everything in its class.
//
// `aliases' answers "what is this signal's class"; the sequential search needs
// "what is in this class", and deriving that by scanning the whole map per
// refused signal is quadratic in the design. That is the SAME mistake as the
// original connectionMap walk and as the un-inverted delayed map, now for the
// third time, and it is the reason a whole-chip attributed transport ran past
// an hour and produced nothing. The habit that catches it: any lookup written
// as a loop over a design-sized container, inside a loop over signals, is the
// bug -- build the index once, outside both.
using AliasClasses = std::map<irep_idt, std::vector<irep_idt>>;

AliasClasses aliasClasses(const std::map<irep_idt, irep_idt>& aliases);

// Which net drives each instance's clock, read from sigma.
//
// Needed because CROSS-CLOCK cannot come from the transition relation: probed
// on benchmark/crossclock_unit.sv, trans() contains zero occurrences of
// either clock, since hw-cbmc's word-level flow models one global step. The
// clocks are ordinary port bindings in invar() instead.
// Keyed by instance, valued by the alias-class representative of the driving
// net -- never by the net's name at that level, which differs per level and
// would make every hierarchy look like a domain crossing.
std::map<std::string, std::string> clockNets(
    const std::vector<InstanceEdge>&,
    const std::map<irep_idt, irep_idt>& aliases);

// The SAME-CYCLE edges, from invar().
//
// Needed because the delayed edges alone connect almost nothing. A register
// written from a bare signal gives `next(q) = d', and that is the only shape
// the delayed map can see on its own; a register written from any expression
// at all -- a slice, a concatenation, a mux, which is to say nearly every
// register in a real design -- is elaborated as `next(q) = q_aux' with
// `q_aux = f(d)' over in the invariant. The delayed map then holds an edge
// out of an auxiliary wire that no property ever mentions, and a forward
// search from a property's own signals stops on its first step.
//
// That is why the drift gate measured 0 of 25 while the search looked
// healthy: the golden corpus case (`staged <= wide') happens to be the one
// shape needing no auxiliary, and PLENA's drift
// (`exe_stage_op_v[65:34] <= exe_stage_op[65:34]') is a shape that needs one.
// A unit corpus that only covers the easy shape certifies a detector that
// finds nothing on real RTL.
//
// Keyed like delayedDrives -- target <- sources -- so both inverate the same
// way.
DelayedDrives combinationalDrives(const transition_systemt&);

// What the attribution side may look at, bundled so that the substitution
// side cannot be handed it by accident.
//
// Empty means no attribution: refusals still come back, with no sequential
// reasoning behind them. That is what `--blind' passes, and the CI check is
// that landings are identical with and without it.
// Both maps are held FORWARD -- source -> what it reaches -- because that is
// the direction the search walks. Build them directly, with sorted unique
// destination vectors. This preserves the set's witness tie order without
// allocating a tree node per dependency or holding an inverse graph as well.
using ForwardDrives =
    std::unordered_map<irep_idt, std::vector<irep_idt>, irep_id_hash>;
struct Attribution {
    ForwardDrives delayed;
    ForwardDrives combinational;
    std::map<std::string, std::string> clocks;

    bool empty() const { return delayed.empty() && combinational.empty(); }
};

// Optional workers share an immutable IR and copy only already-interned IDs.
// No other thread may mutate the IR or intern names while this call runs;
// all workers join before clock extraction or return. Zero uses the serial path.
Attribution attributionInputs(const transition_systemt&,
                              const std::vector<InstanceEdge>&,
                              const std::map<irep_idt, irep_idt>& aliases,
                              std::size_t workers = 1);

// The instances whose module is an interface with no body (TODO.md 7).
//
// `looksBlackboxed' used to return false unconditionally, and the comment
// where it did records why the obvious implementation is wrong, because it
// was shipped and it was wrong: "an instance with bindings and no output
// among them" cannot fire, since port DIRECTION comes from the module header
// and a blackbox still has one. The blackboxed PLENA instance is 12 in and 2
// out; across that boundary's 508 instances, zero have inputs only.
//
// The criterion that does work is about the BODY. A blackboxed module
// contributes no internal signal and instantiates nothing, so:
//
//   an instance is a blackbox when the elaborated design holds no symbol
//   strictly under its path that is not one of its own ports, AND no other
//   instance sits under it.
//
// The second clause is not decoration: a wrapper that only instantiates
// something, with no wire of its own, has a body -- the instantiation IS the
// body -- and without the clause it would be reported as a blackbox.
//
// DISCLOSED LIMIT. A module whose whole body is a direct port-to-port
// assignment may leave no symbol behind either, and is then indistinguishable
// from a blackbox by this test. test/tools/blackbox_unit.sv carries that case
// as a control and records what was measured for it.
//
// Computed once for the whole run, by walking each SYMBOL up to its nearest
// enclosing instance -- not each instance over every symbol, which is a loop
// over a design-sized container inside another and is the shape that has
// already cost this project three runs.
using BlackboxSet = std::set<std::string>;

BlackboxSet blackboxInstances(const transition_systemt&,
                              const std::vector<InstanceEdge>&);

// How far one signal's value travels forward, and through how many clock
// edges.
//
// Computed once per signal and reused, because it depends on the signal and
// the design and NOT on which instance is being asked about. On the frozen
// drift run there are 1,330,443 refused (property, instance, signal) triples
// over 123 distinct signals: searching per triple repeats the same walk more
// than a million times, and that -- not the size of the graph -- is what made
// the search look unaffordable. Per signal it is a few seconds for the whole
// chip.
//
// `stages[n]' is the fewest clocked stages on some path to `n' within the hop
// bound; only names reachable across AT LEAST ONE clock edge are recorded,
// since a same-cycle route is not a refusal reason -- it is a landing.
struct SequentialReach {
    std::map<irep_idt, std::size_t> stages;
    // The whole route from the observation, kept rather than reconstructed.
    //
    // A predecessor map cannot express this one. Predecessors are recorded
    // only for names reached AFTER a clock edge, so the same-cycle prefix --
    // which is most of the path, since a register's D input is an auxiliary
    // wire -- has no entries; and a register that feeds its own input next
    // cycle makes the remaining chain circular, which is how the first
    // version printed `staged_aux0 -> staged_aux1 -> staged -> staged_aux0'.
    // At four hops and a few hundred names the route is small enough to
    // simply carry.
    std::map<irep_idt, std::vector<irep_idt>> route;
    // The register the route last passed through -- the target of its final
    // delayed edge.
    //
    // The clock domain question is about where the clocked stage HAPPENED,
    // and that is this register, not the name the route ended on. One net has
    // many names (`slow_q' at the top, `u_prod.q' inside the producer), the
    // alias class holds all of them, and reading the domain off whichever name
    // the class happened to yield made CROSS-CLOCK depend on iteration order:
    // it silently became REGISTERED when the top-level name won, because the
    // top has no clock of its own.
    std::map<irep_idt, irep_idt> lastRegister;
    // The same set keyed by alias class, holding the name that got there in
    // the fewest stages. Sigma is keyed by the class representative, so this
    // is the form every per-instance lookup wants, and building it here means
    // it is built once per signal rather than once per pair.
    std::map<irep_idt, irep_idt> byClass;
};

using ReachCache = std::map<irep_idt, SequentialReach>;

// Total hops, not clocked hops.
//
// Measured on PLENA rather than guessed: from `exe_stage_op' -- the signal
// behind 204,491 of the refusals -- the forward reach is 94 names at 2 hops,
// 594 at 4, 66,884 at 6, and 316,461 (71% of the design; 443,338, or 99.3%,
// if the same-cycle edges are followed in both directions) with no bound at
// all. The cliff is the fifth hop, where the walk steps onto a bus into the
// vector array.
//
// So the bound is not there to make the search affordable -- caching made it
// affordable. It is there to make the ANSWER MEAN SOMETHING: an unbounded
// search reaches nearly the whole chip, so "a path exists" would be true of
// almost every pair and REGISTERED would carry no information. Four hops is a
// disclosed criterion a reader can argue with, which a visit budget is not:
// a budget is a property of the machine that ran it.
constexpr std::size_t maxSequentialHops = 4;

// The bound in force. Frozen at maxSequentialHops for every published run;
// raising it is a DIAGNOSTIC, so that "no path within the disclosed bound"
// can be told apart from "no path at all". PD2-20260801-019's second bucket
// -- connected-beyond-bound -- is exactly that difference, and without a way
// to widen the search there is no way to measure it.
extern std::size_t sequentialHops;

// PLACEMENT. The paper checks each property in P at the deepest instance
// that its path reaches, and a path is one chain: from an instance it
// continues into a child only when that child is the ONLY child that
// represents the property completely and can establish it there. Two
// children sharing the property's signals make it a property of their
// parent, and a child that merely reads every signal it names cannot
// establish it. In both cases the path ends at the parent (Leiqi,
// 2026-10-21). Splitting such a property into an assertion at the driver and
// an assumption at the reader is a different method and not this paper's.
// Authored assumptions (entries of A) and reset contracts are restated at
// every instance they reach and are not subject to this rule.
//
// `singlePathPlacement' is the switch: true is the paper's rule and the
// default. False keeps every landing, including the assumption-by-direction
// at the reader of a shared signal, which is what every run before
// 2026-10-21 produced and what the discharge machinery consumes.
extern bool singlePathPlacement;

// A landing the placement rule removed, so the manifest still says where the
// property stopped and why instead of silently having fewer rows.
struct StoppedAbove {
    std::string property;
    std::string instance;   // the removed landing
    std::string stoppedAt;  // where the property stays; "" is the top
    std::string reason;     // shared-by-siblings, not-established-here, off-path
};

// Apply placement to completed reach records without changing their coverage.
void placeSinglePath(std::vector<PropertyLanding>&, std::vector<StoppedAbove>* = nullptr);

SequentialReach sequentialReach(const irep_idt& key,
                                const std::map<irep_idt, irep_idt>& aliases,
                                const AliasClasses&, const Attribution&);

// `classes' and `cache' may be left empty/null, in which case they are built
// here per call; lowerProperties passes ones built once for the whole run, which
// is the only way the chip-wide attributed transport terminates in reasonable
// time.
PropertyLanding transportDown(const sva::Monitor&, const InstanceEdge&,
                        const std::map<irep_idt, irep_idt>& aliases,
                        const Attribution& attribution = {},
                        const AliasClasses& classes = {},
                        ReachCache* cache = nullptr,
                        const BlackboxSet& blackboxes = {});

// May this landing be used as an assumption on the module it landed on?
//
// TWO SOURCES, and both count. The author wrote `assume' at the boundary
// (Monitor::isAssumption, carried into PropertyLanding::isAssumption); or every
// signal the property mentions arrives through an INPUT of this instance, so
// the module cannot violate it whatever keyword was used
// (PropertyLanding::isAssumptionHere). Neither implies the other: an author's
// `assume' over a signal the child drives is not an environment constraint
// here, and a boundary `assert' over signals the child only receives is one.
//
// Round-tripping is required. An assumption is spliced into the child's
// transition system and CONSTRAINS the search; a landing whose substitution
// does not recover the property it came from would constrain it with
// something nobody wrote, and unlike a wrong assertion -- which shows up as a
// refutation -- a wrong assumption makes proofs succeed. It is the one place
// where a silent rewriting error flatters the result, so the check that
// everything else treats as a report is a gate here.
bool usableAsAssumption(const PropertyLanding&);

// The round trip of a landing below the first edge: undo this landing's
// edge, then each ancestor's, and compare with the property as the author
// wrote it at the boundary. `hops' holds the landing first and its ancestors
// in order up to the top; each contributes the substitution and rebases it
// claimed. lowerProperties applies this to every deep landing; it is exposed so
// a test can drive two explicit edges through it.
bool roundTripsToTop(const sva::Monitor& original,
                     const std::vector<const PropertyLanding*>& hops);

// AN AUTHORED `assume' OVER A NET THE DESIGN ITSELF DRIVES.
//
// The two sources of an assumption are not equal. A landing that is an
// assumption BY DIRECTION cannot be anything else: the module receives every
// signal the property names, so it cannot violate it, and nothing inside owes
// it. A landing that is an assumption only because the boundary author wrote
// the keyword is different -- if the same sentence had been written `assert'
// it would have become an obligation of the instance that drives it, and an
// engine would have been asked. Written `assume', it is granted at every
// landing, including at that driver, and nobody is ever asked.
//
// RULED (Leiqi, 2026-08-06): the tool trusts the user's specification. This
// is not an error, nothing is flipped, and the landing stays an assumption
// everywhere it reaches, in this run and in every run. The entry may be a
// deliberate environment model that the design happens to satisfy internally,
// and only its author can say. So this REPORTS, and reports as pure
// information -- what it must not do is stay invisible, because an assumption
// nobody was asked to discharge does not show up in a proof table at all.
//
// The direction machinery decides it and no new analysis is invented: an
// authored assume whose `isAssumptionHere' is false at some landing names a
// signal that landing's instance drives, which is exactly the condition
// `would have been an obligation there if it were an assert'.
struct AuthoredAssumeOverDriven {
    std::string property;
    // The instance that drives it -- the owner the tool is not asking.
    std::string instance;
    std::string module;
    // One signal the property names that this instance drives, as the design
    // shows it. The first, when several do; empty if the per-signal record
    // cannot name one.
    std::string signal;
};

// Every (authored assume, driving instance) pair in a run, sorted by property
// and then by instance so a run's report and its manifest read the same.
std::vector<AuthoredAssumeOverDriven> authoredAssumesOverDriven(
    const std::vector<PropertyLanding>&);

// The warning, one block per pair. Prominent by construction: every line is
// prefixed `warning:' so it survives being interleaved with an engine's own
// output, and it says outright that nothing changed, so nobody reads it as a
// verdict.
//
// `recorded' is whether this run writes a manifest at all. A run given no
// `--log', no `--json' and no `--json-out' writes none, and the block then
// leaves out the line pointing at it rather than sending a reader to a file
// that was never created.
void warnAuthoredAssumesOverDriven(
    const std::vector<AuthoredAssumeOverDriven>&, std::ostream&,
    bool recorded = true);

// Re-root a transported monitor onto a standalone elaboration of the child.
//
// PropertyLanding leaves the monitor's atoms named the way the PARENT's elaboration
// named them, `top.u_c1.v_o'. Elaborated on its own the child calls the same
// signal `child.v_o'. Proving the transported property against the child
// alone -- which is the entire point -- therefore needs one more rename, from
// the instance path to the child's own top scope.
//
// `childTop' is the child design's top identifier, as ElaboratedDesign::top()
// gives it. Atoms outside the instance are left alone; a Full transport has
// none, and a Partial one is not provable against the child regardless.
sva::Monitor rerootToChild(const PropertyLanding&, const std::string& childTop);

// Push every property as deep as it will go.
//
// This is a search, not a single pass. From the top, each edge is tried; a
// transport that arrives is then tried again against the edges below it, and
// so on until nothing new arrives. A property about a signal that passes
// through three levels of wrapper reaches the fourth, which is exactly the
// case a decomposition has to handle to be worth anything -- the module that
// is small enough to verify quickly is rarely a direct child of the module
// whose boundary the specification talks about.
//
// Blocked results are kept for the edges that were tried and failed, because
// knowing a property does not reach a child is part of the answer. They are
// not kept for the whole subtree below a blocked edge: once a property does
// not reach a child it cannot reach that child's children either, and
// listing them would bury the result.
//
// `stopped' receives the landings the placement rule removed (see
// singlePathPlacement); it may be null.
std::vector<PropertyLanding> lowerProperties(const sva::MonitorSet&,
                                    const std::vector<InstanceEdge>&,
                                    const std::map<irep_idt, irep_idt>& aliases,
                                    const Attribution& attribution = {},
                                    const BlackboxSet& blackboxes = {},
                                    std::vector<StoppedAbove>* stopped = nullptr);

void writeText(const std::vector<PropertyLanding>&, std::ostream&);
// `refused' is the exclusion ledger: properties the frontend would not turn
// into a monitor at all.
//
// It has to be in the JSON, not only on stderr, because the manifest's claim
// is that every candidate pair is accounted for -- and a property that never
// became a monitor generates no pair, so on stderr alone it vanishes from the
// accounting entirely. That is the exact shape of silent shrinkage the
// manifest exists to make impossible: the universe would quietly get smaller
// and every ratio computed against it would quietly get better.
// `driven' is the guard's ledger: the authored assumptions this run found
// over nets the design drives. Written into the manifest ONLY when it is
// non-empty -- an absent key is the ordinary case and means none was found,
// and every manifest a run wrote before the guard existed stays byte for byte
// what it was.
void writeJson(const std::vector<PropertyLanding>&, std::ostream&,
               const std::vector<sva::UnsupportedProperty>& refused = {},
               const std::vector<AuthoredAssumeOverDriven>& driven = {},
               const std::vector<StoppedAbove>& stopped = {});

}  // namespace lowering
}  // namespace veval

#endif  // VEVAL_LOWERING_PROPERTYTRANSPORT_H
