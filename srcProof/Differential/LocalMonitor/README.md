# Captured SVA variables: differential check

This checks the C++ `LocalMonitor` compiler introduced on 2026-11-07. It is
not a Coq proof of that compiler or a complete implementation of IEEE 1800.

Run `bash srcProof/Differential/LocalMonitor/run.sh [BUILD] [OUTPUT]` after
building the project. The default output is under `experiment/`.

`TestLocalMonitors.cpp` enumerates every launch and every eligible antecedent
match in its reference oracle, independently of the generated monitor's
program counter and choice input. For 640 deterministic input traces, a SAT
query asks whether any choice sequence in the actual typed transition relation
raises an error. Its answer must equal the oracle's answer. Cases include
overlapping launches, both branches matching, later matches of an unbounded
antecedent, repeated assignments, partial assignments, declaration initializers,
weak until, and reset interruption. A second query checks the no-violation case.

`sva_language_check.py` compiles through the native measurement helper, then
checks the emitted Verilog with Yosys SAT. Fixed-delay captures are compared
with an independently written `$past` property, including overlapping attempts
and aborts. Other cases exercise branches, unbounded antecedents, signed slices,
pure functions and intermediate truncation. End-to-end fixtures transport both
function and local-variable properties through real module bindings, solve good
and bad hardware, and check the generated root property against the typed source.
Large pure expressions retain lexical sharing and print as automatic functions.
The suite also checks all seven frozen PLENA scalar FP12 operations against
Icarus evaluation of the original functions (512 inputs each). These numerical
checks establish compiler agreement on those inputs, not correctness of PLENA's
numerical design or an exhaustive proof over FP12 inputs.
Three eight-element FP12 operations are checked the same way, including packed
return slices. Two nine-element reduction operations are also compared with the
original functions in Icarus (512 inputs each), without solver queries.
Separate negative cases reject a missing slice and a read before
assignment. Named-property tests use different wrapper and DUT signal names and
check that qualified members are resolved in the DUT's scope.

The monitor stores one selected launch/thread, not all live attempts. Assertion
failure is existential over launches and antecedent matches, so one selected
witness suffices. Choices are unconstrained design-independent monitor inputs;
they do not become environment assumptions. Generated and measured monitors use
the same C++ encoder. Assumptions with locals are explicitly refused because
selecting one attempt would weaken their meaning.

The supported consequent is deterministic: Boolean checks, fixed delays and
Boolean weak-until. A ranged/branching consequent cannot be handled by guessing
one failing branch: all possible successful consequent matches would have to
be excluded. Those shapes, strong eventuality and sampled values of local
variables are refused. An unbounded **antecedent** is supported; an unbounded
eventual consequent is not. Initializers inside nested sequence/property
instances are refused because their sampling point is not the outer launch.
Abort admission keeps the existing one-requirement
restriction. Design-signal `$past` keeps the existing sampling convention.

Not proved here: general correctness of the parser, assignment flow analysis,
epsilon elimination, bit-vector packing, native Verilog printer, function
inliner, or the full SVA language. These are executable differential checks on
finite traces and small hardware. The existing `Automaton/SafetyMonitor.v` and
`AbortMonitor.v` theorems do not automatically cover this new data-register
compiler. No new theorem or completeness claim is inferred from passing tests.
