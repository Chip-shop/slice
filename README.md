# veval — a SystemVerilog property evaluator

An elaborator-backed tool for **transporting formal properties across a
SystemVerilog module hierarchy**.

Given a property stated at one module's boundary, `veval` elaborates the design,
reads the real port bindings of each instantiation, and rewrites the property
into the child's namespace — as a renamed automaton, not as rewritten text. The
result is a property the child can be proved against **in isolation**, without
composing the parent.

This is a standalone project. It is not tied to any particular design,
methodology, or downstream consumer.

## Why an elaborator

Doing this at the level of source text does not work on real RTL. Connections
hide behind macros, parameters, generate loops, package types and interface
ports; a text-level analysis has to classify a large fraction of them as
"opaque" and give up.

After elaboration none of that survives. Every port binding is a typed
word-level expression over resolved symbols, and the whole connection map falls
out of the transition system directly:

```
input_regstore_inst.clk            == parent.clk                       # bare wire
input_regstore_inst.data_in_valid  == parent.v_in_valid                # bare wire
input_regstore_inst.data_in        == { v_in[8], …, v_in[0] }[72:0]    # concat + slice
parent.p1_v_in_valid               == input_regstore_inst.data_out_valid   # output, reversed
```

Bare wires transport whole; slices and concatenations transport partially and
can say exactly which bits; signals generated locally in the parent do not
transport at all. Each case is decidable and recorded — there is no "opaque"
bucket.

## Why an automaton

A property is transported as a **Büchi monitor** whose atomic propositions are
word-level expressions over the module's signals. Moving it across an edge
renames those atomic propositions and leaves the automaton structure untouched,
so the transported property accepts the corresponding language by construction
rather than by argument.

Native safety monitors retain every reachable violating run before they can
be used as assumptions. Already deterministic monitors keep their compact
encoding; others use a bitmap subset construction, capped at 4096 source
states. This covers assertions that become assumptions after transport as
well as authored assumptions. `disable iff` resets the entire active set.
Liveness monitors retain their existing encoding and refusal policy.

## Status

Early. What works today:

- vendored EBMC/CBMC builds, with three local SystemVerilog frontend patches
  (CRLF macro continuations, nested-macro argument substitution, `.name`
  implicit port connections) that raise acceptance on the development benchmark
  from 78% to 94% of files
- the connection map is extracted from the elaborated transition system
- bounded proof of the SVA fragment, and unbounded engines (k-induction, BDD,
  IC3) via the underlying engine

Known gap: **the parser is well ahead of the elaborator.** On the development
benchmark 94% of files parse but only about half of the modules elaborate
end-to-end. The failures are catalogued and mostly systematic — unsized types
such as `integer`, wildcard `.*` port connections, and header re-inclusion
across a compilation unit. Two responses, in order: fix the frontend where the
gap is real and bounded; where it is not, elaborate a hand-written **abstract
Verilog** stand-in that keeps the interface and the behaviour the property
depends on, and record plainly that the proof was against an abstraction.

## Verification boundaries

[`transport/Landing.h`](src/transport/Landing.h) owns admission of transported
obligations and assumptions. `prove`, `evaluate`, and the product proof path
use this check before constructing a child monitor. `Full` describes signal
coverage; admission also requires a built monitor, placement at that instance,
and a round trip through the complete route to the original property.
Initial-state contracts are never admitted as always-assumptions. A certified
partial arrival can supply a weaker constraint, but cannot prove the full
source assertion. Unplaced copies supply neither obligations nor assumptions.
`--placement single-path|split` selects the same policy in `transport`,
`prove`, and `evaluate`. The `transport` settings file can also select it.

SVA export adds its printability checks to the same admission rule. Native
monitor proofs can therefore use an exact monitor even when it has no
printable SVA form. The `evaluate` report records refused attempts separately
as `round_trip_failed` or `incomplete_landings`.
Assumptions are excluded from evaluation targets and reported separately as
`assume_only` source entries or `assume_only_landings`; they never contribute
to the proved count. Single-path placement also excludes derived Partial
reader assumptions while retaining their reach records and stopping reasons.

`evaluate` uses the same assumption admission as `prove`, including explicit
authored assumes over driven signals with the same warning. Its monolithic
baseline receives the selected source assumes; local attempts receive the
admitted transported assumptions and generated environment. Reset contracts
remain initial-state conditions. Each attempt lists `assumptions_requested`
and `environment_requested` (also shown in text). The latter contains only
conditions that survive re-rooting, tagged `initial:` or `always:`;
`environment_rejected` lists out-of-scope candidates. Backend receipts report
`assumptions_in_force`, `assumptions_dropped`, `environment_in_force` and
`environment_dropped` separately. These four fields are null when
`premises_reported` is false: an interrupted or unstarted attempt has no
installation receipt, even though its requested conditions remain visible.
`--entailment` retains its separate `SelfAssumption` policy and excludes the
target's own source property; its monolithic comparison still uses authored
source assumptions, so the two columns can ask different conditional questions.
As in `prove`, `--property` filters the source set, including assumptions.
`--environment-profile full|isolation|allowlist` filters the admitted
assumptions in both evaluation columns, including `--entailment`. An allowlist
matches exact `instance<TAB>property` pairs: the top boundary's instance names
its source premises, while each child has its own entries. It does not remove
derived reset/tie-off/clamp conditions, matching `prove`. The settings-file
option `--config` remains specific to `transport`.

Evaluation classifies known liveness refusals before worker resource admission,
so even a very small `--memory` preserves `unsupported`. Other attempts still
require the inherited parent address space to fit that cap, including local
attempts. A cap below the inherited mappings refuses work explicitly.

Native safety monitors keep compact deterministic encodings. Nondeterministic
monitors use a subset encoding with a 4096-state input limit; this limit does
not reject already deterministic monitors. Subset encoding preserves reachable
trace semantics, but arbitrary unreachable subsets can weaken induction.
An induction failure remains `unknown`; it is not a counterexample. Encoding
changes intended to improve induction require separate measurements.

Qualification applies source-history checks before resolving proof dependencies
in [`qualify/ProofGraph.cpp`](src/qualify/ProofGraph.cpp). The final node state
is the source of every eligibility decision; [`qualify/Ledger.cpp`](src/qualify/Ledger.cpp)
only renders that state. Run failures revoke eligibility and root confirmation
before rendering. The proof list, property summaries and database records
therefore consume the same decisions. An unfinished qualification has a null
tier; history that was not checked is `not-evaluated`, distinct from a completed
lookup with `no-history`. A later run failure preserves completed tier and
history judgements while revoking eligibility.

The C++ `landing_admission` CTest exercises these public verification entries
on sourced unit corpora, including a rejected narrowing and a valid multi-cycle
assumption. The `qualification` CTest checks dependency refusal, repeatable
rendering, failure handling and database consistency. Both use the build's
actual executable paths; `landing_admission` requires Spot's `ltl2tgba`.

## Command and task structure

`src/main.cpp` initializes the process and dispatches commands. The
[`cli/`](src/cli/) library separates argument/configuration handling from the
command workflows. Parsing retains values and provenance without changing
runtime policy; validation and policy application happen before dispatch.
`TransportCommand` orders transport, checking and discharge. `TransportOutput`
renders the final records and shares product options with SBY escalation, so
engine staging and exported products use the same environment and provenance.

The SBY task runner is a separate C++ library, `fast_refute_tasks`, without an
EBMC dependency. Its configuration, backend receipts, context method, resource
supervision and reports have separate owners; see its
[code boundaries](src/fast_refute/README.md#code-boundaries).
The `cli_invocation` and `fast_refute_task_contracts` tests exercise these
boundaries. The opt-in `fast_refute_task` suite also runs the complete supervised
SBY workflows, including cancellation and timeout cleanup.

## Building

Needs a C++17 compiler, CMake 3.16+, SQLite3 development headers, flex,
bison, GNU make, curl and patch. From the repository root:

```sh
make -C third_party/hw-cbmc/lib/cbmc/src minisat2-download
make -C third_party/hw-cbmc/src -j2
cmake -S . -B build -DCMAKE_BUILD_TYPE=Release
cmake --build build -j2
# binaries: build/veval and third_party/hw-cbmc/src/ebmc/ebmc
```

For the full unit regression, install Spot (`ltl2tgba`) and the OSS CAD Suite
tools, then run `make test` from this directory. The existing CLI regression
scripts require Python 3; task configuration expansion additionally needs
SBY's Python runtime with `click`. `make test` runs CTest and those CLI suites.
It adds `${OSS_CAD_BIN:-$HOME/.local/oss-cad-suite/bin}` to `PATH`; set
`OSS_CAD_BIN` if the suite is installed elsewhere. The complete SBY interface
suite is optional: configure with `-DFAST_REFUTE_TASK_TESTS=ON` when a systemd
user manager is available. Use a conservative build job count while other
experiments run. After editing vendored source, rebuild the affected archive
and EBMC before the root CMake build; CMake rejects stale archives.

Optional: install [Spot](https://spot.lre.epita.fr) for `ltl2tgba`, required by
the automaton path (`--buechi`) and the engines built on it. Spot is GPL-3 and
is invoked as a separate program; it is not part of this repository and nothing
here links against it.

The SBY adapter optionally uses `pyslang` to resolve compilation-unit enum
constants (`$unit::name`) from the recorded original source context. This
bounded subprocess is needed only for that input shape; without the library
the adapter reports it as unsupported. Ordinary properties and `make test`
do not require it. Consumer evidence records the library version and Python
extension hash.

An editable SBY development copy is vendored under `third_party/sby`. Run
`bash scripts/sby_dev.sh --version` to use it with the existing OSS CAD Suite;
edits take effect directly, without installation. Its pinned upstream version,
development commands and initial checks are in
[`third_party/sby/PROVENANCE.md`](third_party/sby/PROVENANCE.md).
The new [C++ fast-refute kernel](src/fast_refute/README.md) implements
single-property hierarchical BMC, candidate completion, context refinement and
fresh-session witness checking. It builds independently of EBMC and consumes
the hierarchical SMT model prepared by SBY/Yosys. Native examples are in
`test/fast_refute/accumulator.sby`. The older
[`fast_refute` SBY engine](third_party/sby/FAST_REFUTE.md) remains the Python
mechanism prototype; that engine name does not invoke the C++ executable.
M1 is active. The path to a dependable tool and its completion criteria are
tracked in [`DEVELOPMENT.md`](third_party/sby/DEVELOPMENT.md).

## Licence and attribution

This project builds on **hw-cbmc/EBMC** and **CBMC** by Daniel Kroening and
contributors, both under the BSD 3-clause licence. They are vendored verbatim
under `third_party/hw-cbmc/`, with the original licence texts and per-file
copyright headers intact. Pinned upstream commits, the exact local patches, and
their measured effect are recorded in
[`third_party/hw-cbmc/PROVENANCE.md`](third_party/hw-cbmc/PROVENANCE.md).

The vendored **SymbiYosys (SBY)** source is under the ISC licence, with its
original notices retained in [`third_party/sby/COPYING`](third_party/sby/COPYING).

Original work in this repository is under the BSD 3-clause licence — see
[`LICENSE`](LICENSE). Vendored components retain their respective licences.
