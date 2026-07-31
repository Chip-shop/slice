// Certificate: everything an OUTSIDE checker needs, and nothing it has to
// take on trust.
//
// `Transport::roundTrips' is not a check of transport, it is a check of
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

#ifndef VEVAL_TRANSPORT_CERTIFICATE_H
#define VEVAL_TRANSPORT_CERTIFICATE_H

#include "PropertyTransport.h"

#include <iosfwd>
#include <vector>

class transition_systemt;

namespace veval {
namespace transport {

// How far the equality closure walks from a property's atoms. Generous
// rather than tight: the cost of a bound that is too small is a landing the
// checker reports as unverified, which is a visible shortfall, and the cost
// of one too large is a bigger file.
constexpr std::size_t defaultEvidenceHops = 8;

void writeCertificates(const std::vector<Transport>& transports,
                       const transition_systemt& system, std::ostream& out,
                       std::size_t hops = defaultEvidenceHops);

}  // namespace transport
}  // namespace veval

#endif
