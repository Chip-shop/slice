// Certificate: everything an OUTSIDE checker needs, and nothing it has to
// take on trust.
//
// `PropertyLanding::roundTrips' is not a check of transport, it is a check of
// injectivity. It substitutes sigma back using `substituteAtoms' -- the same
// function that substituted it forward -- so a rewriter that is consistently
// wrong (a segment offset one bit out, applied the same way in both
// directions) passes it every single time. Reporting 796/796 from it and
// calling that a verified transport would be reporting the strength of the
// check as the strength of the result.
//
// What an independent check needs is three things and specifically NOT a
// fourth:
//
//   the two ends       the monitor as it arrived, and the monitor that came
//                      out. Both as expression trees, so the comparison is
//                      structural rather than over printed text.
//   the raw evidence   the elaborated equalities themselves, unparsed and
//                      unclassified, from which the checker builds its OWN
//                      sigma with its own code.
//   the claim          what this code says it did. Present so the checker
//                      can DISAGREE with it -- a rebuilt map that differs
//                      from the claimed one is a finding, and finding that
//                      is most of the point.
//
//   not sigma-as-parsed as the basis of the check. Handing the checker our
//                      reading of the equalities and asking it to apply that
//                      makes it a second consumer of the same possibly-wrong
//                      reading. It would then agree with us about everything
//                      we are wrong about, which is the one thing a checker
//                      must not do.
//
// SCOPE OF THE EVIDENCE. Exporting the whole of `invar()' is exporting the
// entire elaborated design, which for a chip-level run is not affordable. So
// the equalities are exported as the closure from the properties' own atoms,
// forward through equality, to a stated hop bound -- and the bound is written
// into the file. When the closure is too small the checker cannot rebuild a
// mapping, and it must then report that landing UNVERIFIED. That direction is
// deliberate: a shortfall in the evidence shows up as a landing that failed
// to verify, never as one that passed for lack of anything to check.

#ifndef VEVAL_LOWERING_CERTIFICATE_H
#define VEVAL_LOWERING_CERTIFICATE_H

#include "PropertyLowering.h"

#include <iosfwd>
#include <vector>

class transition_systemt;

namespace veval {
namespace lowering {

// How far the equality closure walks from a property's atoms.
//
// Was 8, and "generous rather than tight" was the wrong instinct: eight hops
// reaches about 67,000 conjuncts on PLENA, irep serialization expands each
// node's shared type subtree once per copy, and the chip-level certificate
// passed 189 GB and was still growing when it was killed (TODO.md 6). A
// bound on the SEARCH without a bound on the EXPORT is not a bound.
//
// Three is the disclosed criterion now, and it is a criterion a reader can
// argue with rather than a property of the machine that ran it. Measured on
// the unit corpora, three reaches the same conjunct set eight did -- the
// closure from a property's atoms terminates long before either bound -- so
// the cut costs nothing there and is what makes a chip-level run finite. On a
// design where it does not suffice, the shortfall shows up as `complete:
// false' and every landing is then reported UNVERIFIED, which is the safe
// direction: too little evidence must never look like a pass.
constexpr std::size_t defaultEvidenceHops = 3;

// A hard ceiling on the exported EVIDENCE, in bytes.
//
// The hop bound alone is not enough, because how much a hop reaches is a
// property of the design and not of the specification: one step onto a bus
// into a vector array took the PLENA walk from 594 names to 66,884. So the
// export is also capped by size, and exceeding the cap sets `complete: false'
// rather than writing a file nobody can store.
//
// The cap covers the evidence and NOT the landings, and that asymmetry is
// deliberate. A dropped landing shrinks the denominator invisibly -- the
// checker would report "600 of 600 verified" over a set that used to have
// 796 members -- which is the exact shape of silent shrinkage the manifest
// exists to make impossible. A truncated closure instead leaves every landing
// present and unverifiable, so the shortfall is counted. `landing_bytes' is
// reported so that a run whose landings are themselves the problem says so
// rather than surprising somebody.
constexpr std::size_t defaultEvidenceBytes = 64u * 1024u * 1024u;

void writeCertificates(const std::vector<PropertyLanding>& transports,
                       const transition_systemt& system, std::ostream& out,
                       std::size_t hops = defaultEvidenceHops,
                       std::size_t evidenceBytes = defaultEvidenceBytes);

}  // namespace lowering
}  // namespace veval

#endif
