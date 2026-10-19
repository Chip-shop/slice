# Experimental fast-refute engine

Status: historical Python mechanism prototype. New development is in the
[C++ bounded kernel](../../src/fast_refute/README.md), following the user's
no-Python instruction. The `[engines] fast_refute` entry documented here still
selects the old implementation. The long-term objective and staged completion
criteria are in [DEVELOPMENT.md](DEVELOPMENT.md); the small-case results below
do not establish tool maturity.

`fast_refute` checks one safety assertion in a hierarchical model. It searches
an over-approximation, validates candidate traces against the full model, and
restores omitted context when a candidate is infeasible. All rounds reuse one
compiled model and one incremental solver session.

## Run a small example

From the veval repository root:

```bash
bash scripts/sby_dev.sh -d experiment/fast-refute/clear test/tools/fast_refute_unit.sby clear
bash scripts/sby_dev.sh -d experiment/fast-refute/stream test/tools/fast_refute_unit.sby stream
```

Use a fresh output directory, or SBY's `-f` when intentionally replacing a
previous example run. `clear` is bounded-clean at depth 8. `stream` produces a
confirmed source counterexample; its task explicitly expects FAIL.

For another single-property model, keep hierarchy during preparation and use:

```ini
[options]
mode bmc
depth 20
timeout 30

[engines]
fast_refute --seed dut/u_pe --strategy core z3

[script]
# Read the design and its single-property monitor here.
prep -top verification_top
```

The seed is an **instance** path, with `/` between cells; `.` selects the
entire model. Instance identity and elaborated parameters come from the same
whole-model SMT export. No leaf is re-elaborated independently. The first
version requires an explicit seed; automatic selection from veval's property
transport results is not connected yet.

The engine streams `FR` events for each query and refinement. Outputs are
`engine_0/result.json` (verdict, trace, timings, restored groups) and, for a
refutation with SBY's `vcd on`, `engine_0/trace.vcd`. `--dumpsmt2` also saves the
solver command stream. Queries have a default 10,000 ms limit; SBY's task
timeout bounds the whole run.

## Choices being compared

| Option | Meaning |
| --- | --- |
| `--strategy core` | Restore omitted groups named by an infeasible candidate's unsat core. Default. |
| `--strategy ancestor` | Expand the selected region to its parent subtree after infeasibility. |
| `--strategy direct` | Enable all groups from the start; bounded baseline in the same driver. |
| `--projection boundary` | Fix the selected module's ports and visible registers along the candidate trace. Default. |
| `--projection active` | Also fix the root, property owner and all active state groups; an experimental comparison. |
| `--encoding lazy` | Emit original SMT declarations/definitions only when required by queries. Default. |
| `--encoding eager` | Load all definitions initially; group activation is still incremental. |
| `--query-timeout N` | Per-query timeout in milliseconds; an inconclusive query returns unknown. |
| `z3` / `cvc5` | Supported solver choices. |

## Meaning of the queries

The default Yosys SMT format supplies each module's `_i`, `_h`, `_t`, `_u`
and assertion predicates. The engine separates the conjuncts of initial,
transition, assumption and hierarchy predicates by **instance**. State
constraints and port connections become guarded groups. Initial-state flag
correspondence and unclassified hierarchy constraints remain unconditional.
Output connections along the selected instance's ancestry are initially kept.
The root and property owner's state/monitor constraints are also retained.

Disabled groups impose no constraint. Therefore every full-model execution
remains possible in every abstraction. Restoring all groups reconstructs the
original predicates. Refinement restores existing constraints; it does not
invent assumptions or change the property.

The importer requires each child's corresponding aggregate predicate to occur
as a positive conjunct in its parent's `_i`, `_h`, `_t` and `_u`. Unsupported
decompositions are rejected before starting a query. This format check is part
of the abstraction's correctness contract.

At frame k, a local query asks for a violation of the **original assertion**.
A SAT assignment supplies a partial signal trace. Validation enables the
complete model, constrains that projection, and again requires a violation at
k. SAT supplies a concrete completion. Before accepting it, the engine also
checks the unmodified full-model predicates. UNSAT rejects only that candidate;
the core determines which omitted groups to restore. Candidate matching is
temporary and is popped before the next search.

An UNSAT local query rules out source violations at that frame because the
local model is an over-approximation. Search then adds the next time frame.
After all requested frames are checked, the result is **bounded-clean**, never
an unbounded proof. UNKNOWN during search, validation or final confirmation
does not justify a refutation or a refinement. There is no separate assumption
consistency check; bounded cleanliness may be vacuous under inconsistent
assumptions.

This prototype supports single-clock safety BMC, exactly one elaborated
assertion, default uninterpreted SMT state sorts, and no quantified designs.
SBY rejects `prove`, `cover`, external `.smtc`, skipped steps, multiclock,
trace append and simulation/FST options for this engine. Memory-specific,
multiclock and chip-scale behavior have not been measured. JSON/VCD witnesses
are supplied; Yosys `.yw` and Verilog testbench export are not implemented.

Protocol references: [Yosys SMT export](https://yosyshq.readthedocs.io/projects/yosys/en/latest/cmd/index_backends.html#write-smt2-write-design-to-smt-libv2-file),
[SMT-LIB scopes and unsat cores](https://smt-lib.org/examples.shtml).

## Measured development checks, 2026-10-19

Run the source-based small corpus comparison with:

```bash
python3 -B test/tools/fast_refute_check.py --out experiment/fast-refute/check --repeat 3
```

The check uses `OSS_CAD_BIN`, defaulting to `~/.local/oss-cad-suite/bin`.
Its hardware is extracted from existing PLENA accumulator and Coral clamp
unit corpora; no benchmark run is launched. Existing property files are not
edited. The standalone examples also reuse the original accumulator hardware.

Measured evidence: `experiment/fast-refute-20261019/validated/`.

- Nine sourced cases: four source refutations and five bounded-clean outcomes
  at depth 8, agreeing with stock SBY/SMTBMC and the direct baseline.
- Six configurations per case, three repetitions: 162 measured driver runs,
  including Z3 and cvc5. These are repetitions, not 162 distinct test cases.
- All nine cases pass pointwise equivalence checks between the reconstructed
  full partition and the original initial/hierarchy/assumption/transition
  predicates (initial frame and transition frame).
- All four integrated-engine witnesses are independently reproduced by
  unmodified `yosys-smtbmc` with their source-interface traces fixed.
- Three injected UNKNOWN controls cover local search, validation and final
  confirmation. The streaming case is bounded-clean at depths 1 and 2 and
  refuted at depth 3, matching stock SMTBMC at each bound.
- Shared module types at distinct instances and escaped module names are
  covered by `sby_paths_design.v`.

On the clamp case, the initial query loads 40/116 definitions; core refinement
finishes with 8/35 groups active, versus 28/35 for ancestor expansion. On the
free-capacity case, boundary projection needs no refinement while the active
projection needs nine. Boundary projection is not universally better: the
clear case uses two rounds versus one with active projection.

Across these tiny cases, the default Z3 configuration finds its first candidate
in 9.8–11.3 ms of driver-loop time. Complete driver processes take 52–57 ms,
excluding Yosys compilation and SBY orchestration. Parsing/partitioning happens
before the driver-loop timer; process time includes it. Repeated median loop
times show mixed results versus direct BMC (for example clamp 15.9 vs 18.6 ms,
stream 16.2 vs 13.9 ms). Lazy loading reduces initial definitions, but shows no
consistent runtime advantage at this size. These are feedback/behavior checks,
not evidence of a chip-scale speedup.

The cvc5 comparison exposed multiline unsat-core output that upstream
`smtio.read()` concatenates without separating atoms. The custom core reader
preserves whitespace; the complete two-solver comparison passed afterward.
