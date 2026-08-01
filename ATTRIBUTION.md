# Attribution and two-tier delivery — implementation spec and plan

This document is the handoff for the next implementation phase. It is written
so that an agent with no memory of the discussions can implement the work
correctly, and so that every design decision in it can be traced to the
ruling that made it.

**Governing documents, in order of authority:**

1. `Agent/Mailboxes/attachments/postdoc-2/PD2-20260731-008/intent-notice-spec-v3.md`
   — the feature spec ("spec v3"). Its §7 red lines and §8 acceptance are
   binding. Where this document and v3 conflict, v3 wins; log the conflict in
   `Papers/MyPapers/2027_ASPLOS/讨论.md` with a dated note.
2. Mailbox `PD2-20260731-009` — the owner's ruling: **quality first, full
   scope, order fixed**: W4 fix first (done), then REGISTERED + the drift
   misattribution fix + a tier-2 re-run, then the remaining reason codes.
   CROSS-CLOCK is not skipped — its validation design is built first.
   The independent checker is mandatory. Only three dates are fixed:
   experimental numbers land by **2026-08-23**, evaluation evidence
   self-freezes **2026-08-25**, submission **2026-09-09**.
3. 讨论.md section "Method 主表裁决" — reason codes are **the names of the
   judgment's premises** ("code table = premise table").
4. 讨论.md section "三方合流裁定" and mailbox `PD2-20260731-011` (an erratum
   to spec v3) — the current word on reason-code semantics. It **struck
   down** the earlier "reason_code = first failed premise" rule (from
   PD2-010 and the first draft of this document): first-failure is an
   artefact of checker order, and the draft's own example exposed a masking
   bug (§3). The standing rule: evaluate every premise, record
   `all_reason_codes`, and derive `primary_reason_code` from a **frozen
   precedence table**. It also fixed the base timing code
   (`NO-SAME-CYCLE-WITNESS`), approved the delayed-alias design with safety
   additions, unified terminology (**Tier-1** = certified, **Tier-2** =
   noticed; "Tier A/B" is retired), and added three residual acceptance
   items to the W4 fix. All of that is reflected below; where an older
   message says otherwise, this list wins.

**Standing rules that bind the implementer** (from the project owner, not
negotiable): use the terms *property*, *environmental constraint*,
*invariant* — invent no new vocabulary in user-facing text. Long results go
to the mailbox or 讨论.md, not chat. Every run goes through
`scripts/run.py` — never a bare background loop; the machine is shared and
was once driven into swap by unscheduled parallelism. Entailment/proof runs
are tier 3 and are not needed anywhere in this plan.

---

## 1. What exists, what is wrong, what is being added

**What exists.** `veval transport` carries a property stated at a boundary
down the instantiation hierarchy by rewriting its monitor's atoms through the
inverse of the port-binding substitution σ (read from the elaborated design's
`invar()`). A landing is checked by substituting σ back and requiring the
byte-identical original monitor ("round-trip"). On the frozen corpus
(`benchmark/PLENA/spec/constraints.tsv`, 157 roots, ten boundaries) this
yields 796 landings, 796/796 round-trip.

**What is wrong — measured, not suspected.**

- *Attribution has two values.* Across the frozen chip-boundary run (runner
  key `47e7c094cc0c`), every non-carried signal got one of exactly two
  reasons: `does not reach this instance` (1,341,076) and `reaches the child
  only through a slice, and the property reads outside it` (102). Spec v3
  requires ten reason codes. Worse than coarse: on the drift experiment's 25
  lost landings the recorded reason is **wrong** — `exe_stage_op` is reported
  as "does not reach this instance" when it does reach it, through one
  pipeline register. Until this is fixed, the paper may cite drift *counts*
  but no drift *diagnostic strings* (postdoc ruling, "涟漪一").
- *The residual is contaminated.* Because registered paths are misattributed,
  every historical claim of the shape "only N blocked transports failed for a
  fixable reason" is void and must be re-derived after the fix ("涟漪二").
- *The round-trip check audits itself.* It shares `substituteAtoms` with the
  transport it checks. Until an independent checker exists, the paper calls
  it a **self-inverse audit**, not an independent certificate check.

**What is being added.**

1. The transport judgment restructured as a **list of named premises,
   evaluated exhaustively**: a refused pair records every premise that
   failed (`all_reason_codes`); a frozen precedence table names one of them
   `primary_reason_code`.
2. A **delayed-drive relation** read from `trans()` — used only to *explain*
   refusals (REGISTERED, CROSS-CLOCK), never to widen transport.
3. **Two-tier delivery**: certified obligations as today, plus
   non-executable *intent notices* for refused-but-concerned pairs, with a
   unified manifest in which every candidate pair appears exactly once.
4. An **independent round-trip checker** sharing no rewriting code with
   transport.

---

## 2. Definitions

Every term below is used exactly as defined here; the manifest and the paper
use the same words.

- **Root constraint** — one named `assert/assume property` in a boundary
  specification. Identified by its property name (unique across the frozen
  corpus; uniqueness is checked, stability across corpus versions is not
  claimed).
- **Observation** — one typed read a monitor performs: a signal, or a
  contiguous bit-range of a signal. `Obs(M)` is the set of observations of
  monitor M. (This matches the formal core's use of the word.)
- **Global signals** — clock and reset, recognised by the name convention
  already in `PropertyTransport.cpp` (`isGlobal`: clk/clock/clk_i/rst/reset/
  rst_n/rst_ni/resetn/rstn). They arrive everywhere, so they are excluded
  from *counting* (obs_map denominators, concern) but still substituted
  normally. This is a disclosed convention, not a derivation.
- **Candidate pair** — (root constraint r, elaborated instance path i) such
  that r has a monitor and the transitive transport walk evaluated r against
  i. The walk already visits every instance for every root, so the candidate
  universe is |roots with monitors| × |instances|. **The qualification rules
  for this universe must be frozen in 讨论.md before any number is produced
  from them** (PD2-003 request 4); the draft text is Appendix A.
- **Mapped observation** (per pair) — a non-global observation of r that the
  transport carried into i: whole binding, alias, or exact slice rebasing.
  In the fate log these are the `->` lines.
- **Witness** (per pair) — a non-global observation that was *not* carried
  but has an auditable local footprint at i, one of:
  - `computed-term`: the port it feeds is computed from the observation's
    net (the existing `inverse.computed` map already records signal → port);
  - `delayed-path`: the observation's net reaches a σ-known signal of i
    through 1..K delayed-drive steps (§5);
  - `partial-bits`: some bits of the observation's net are carried by a port
    of i, but the property reads outside them.
- **Concerned** (per pair) — at least one mapped observation, or at least
  one witness. This is spec v3's anti-spam boundary: a pair with zero
  witness and zero mapping gets **no notice**, only a line in the global
  rejection report.
- **Tier** (per pair, exactly one). In prose the paper says **Tier-1**
  for certified and **Tier-2** for noticed (ruling: "Tier A/B" is retired);
  the manifest keeps the lowercase values below, per spec v3 §5:
  - `certified` — transport Full or Partial and round-trip passed;
  - `noticed` — not certified, concerned, and r has a monitor;
  - `irrelevant` — not concerned;
  - `inapplicable` — r has no monitor (refused at conversion: XZ-CONSTRUCT
    or outside the SVA fragment). Recorded once per root with the conversion
    reason; pairs of such roots are not enumerated.
- **First stop** (per noticed pair) — the edge nearest the root region, on
  the instance path, at which the decisive observation's carry failed. The
  notice is delivered to the owner of that edge's target ("first-stop
  owner"), per spec v3 §7 red line 1 — no fan-out below it.

---

## 3. The judgment's failure record: every code, one frozen precedence

**A superseded design, kept as a warning.** The first draft of this document
defined `reason_code` as "the first premise that fails" in a documented
evaluation order. The consolidation ruling struck that down, for two reasons
— one of them a bug hiding in this document's own example. With
`COMPUTED-COMB` as the *within-stage* fallback of the binding-classification
premise, a port bound to `f(a[3:0], b)` — an aggregate mixing a slice with a
second signal — dies at that stage, the slice side-conditions never run, and
`MULTI-SIGNAL-AGGREGATE` can never be reported by any input whatsoever. And
in general, "first failure" is a property of checker order: reorder the
checks and the published distribution changes with them.

**The standing rule.** For every candidate pair that is not certified,
*every* premise test runs for every non-carried, non-global observation.

- `all_reason_codes` (per pair) = the union of the codes of every failed
  premise across its observations;
- `primary_reason_code` = the highest-precedence member of that union;
- revising the precedence table later relabels primaries; the recorded sets
  do not move. That stability is the point of the design.

**Frozen precedence v1** (highest first; endorsed in the consolidation
ruling; formal core v2 mirrors this order in its rule presentation):

| rank | code | plain meaning | note |
|---|---|---|---|
| 0 | *(F1 conversion failures, incl. XZ-CONSTRUCT)* | the root never became a monitor | corpus-level: tier `inapplicable`, exclusion ledger, **no per-pair rows** |
| 1 | `BLACKBOX-INTERFACE` | the property reads *internals* of a bodiless module | narrowed by the review: a landing **on the ports** of a blackbox is an ordinary landing and may be certified — this code is only for reads of internals that do not exist |
| 2 | `DISABLE-IFF-INCOMPATIBLE` | the `disable iff` guard itself cannot carry | AC4; needs `Monitor.abortAtoms`, collected from `original_expr` before normalization fuses the guard |
| 3 | `CONSTANT` | the binding carries no parent signal at all | formal home AC6 (the ruling corrected an earlier AC3 attribution); expected ≈ 0 hits — count and say so |
| 4 | `NO-SAME-CYCLE-WITNESS` | no same-cycle bit-source evidence for the observation | the **base** timing code; upgraded to `REGISTERED(k)` / `CROSS-CLOCK` only with auditable evidence (§5, §6) |
| 5 | `DYNAMIC-SELECT` | non-constant index in the binding | slice side-condition |
| 6 | `MULTI-SIGNAL-AGGREGATE` | the binding tiles bits from several signals or constant fill | an *admitted-fragment* limit, not a semantic impossibility: with per-bit source certificates such a property could in principle transport; our fragment does not certify it |
| 7 | `WIDTH-TYPE` | zero width, non-symbol source, implicit extension | slice side-condition |
| 7b | `READ-OUTSIDE-SLICE` | bits are carried, but the property reads outside them | this document's proposed addition to the closed set (the 102 measured cases; dated note in 讨论.md is milestone A1). If the addition is declined, these fold into `WIDTH-TYPE` with a sub-tag — never into the fallback |
| 8 | `COMPUTED-COMB` | the WHOLE/SLICE rules simply do not apply to this binding | **global fallback, strictly last** — that placement is the bug fix; the review also broadened its reading: rule non-applicability, not only combinational logic. The bucket that must shrink |

Parser, elaboration and internal errors are none of these: they get their own
ledger line per root or per run, never a silent drop and never a reason code
(consolidation ruling §5).

**Implementation.** One function, one call site, unchanged in spirit:

```
// in PropertyTransport.cpp
enum class ReasonCode { BlackboxInterface, DisableIffIncompatible, Constant,
                        NoSameCycleWitness, Registered, CrossClock,
                        DynamicSelect, MultiSignalAggregate, WidthType,
                        ReadOutsideSlice, ComputedComb };

// One observation, one edge. Either it carries (substitution filled in) or
// the FULL set of failed premises comes back, each with its witness text.
// No early exit between premises: exhaustiveness is load-bearing.
Attribution attribute(const Observation&, const InstanceEdge&, const Inverse&,
                      const Aliases&, const DelayedDrives&);
```

Attribution runs only on the failure path — certified pairs never pay for
it. Per-edge classification results are memoised; the ~600k-pair universe
makes per-pair recomputation the one real performance risk (§11).

`SignalFate` gains the code set and witness strings. The *head* lines of the
text output (`[full, assert, self]` etc.) do not change — four analysis
scripts parse them. Fate lines carry the primary:
`    <signal>  --  [NO-SAME-CYCLE-WITNESS] no same-cycle bit-source; sequential dependency found via exe_stage_op_v (see witness)`.
JSON is the machine interface: per fate it gains `all_reason_codes`,
`primary_reason_code`, `witness_kind`, `witness`, `first_stop_edge`, and per
landing a `certificate` block (§7). `scripts/manifest.py` consumes JSON
only, never the text.

**Determinism, restated for the new rule.** Two runs over identical inputs
produce byte-identical manifests. And the masking case is now a required
test: `f(a[3:0], b)` must record *both* `MULTI-SIGNAL-AGGREGATE` and
`COMPUTED-COMB` in `all_reason_codes`, with primary `MULTI-SIGNAL-AGGREGATE`
by rank 6 < 8 (§9).

---

## 4. What stays untouched — the soundness boundary

Three things this work must not do, stated as invariants with tests:

1. **The delayed-drive relation never feeds substitution.** It is consulted
   only after a carry has failed, to name the failure. A property about this
   cycle must never be rewritten onto a signal that holds the value one
   cycle later. Enforced structurally and by CI, at the strength the ruling
   demands ("与 notice 不入证明流同级强制"): the substitution-building code
   path takes no `DelayedDrives` parameter at all, and a CI test runs
   transport twice — delayed table forcibly empty, then fully populated —
   and requires byte-identical certified landings and monitors. Separately:
   the frozen corpus's certified set before and after this whole work is
   the identical set (same keys, same monitors).
2. **Notices never enter a proof.** Spec v3 §2: notice files are
   `.intent.md`, non-compilable; the observation names inside are rendered
   with a placeholder prefix (`⟨notice⟩` in text) so that even a
   copy-pasted block does not elaborate. CI test: feed every rendered
   notice to the elaborator; all must fail to parse; feed one to `evaluate
   --entailment` as if it were a spec; the run must refuse it by file
   extension before parsing.
3. **Tier counts never mix.** `certified` counts and `noticed` counts never
   appear summed or side-by-side as a success rate (v3 §2, §7.2). The
   manifest generator asserts this structurally: it emits them in separate
   sections with separate denominators.

---

## 5. NO-SAME-CYCLE-WITNESS, and its upgrade to REGISTERED(k)

**What the failure is — and is not** (the review's correction, adopted by
the ruling). The failure is never "a register was seen". A child port bound
directly to a register's *output* `q` is a perfectly legitimate same-cycle
landing on `q`; what is illegitimate is treating the register's *input* `d`
as a same-cycle rename of `q`. So the base code emitted when premise 4 fails
is `NO-SAME-CYCLE-WITNESS`: *no evidence that the observation's bits are the
port's bits in the same cycle*. `REGISTERED(k)` and `CROSS-CLOCK` are
**upgrades** of that base code, applied only when the tool holds auditable
evidence of the sequential path — never guesses.

**Step 0 — probe before building (half a day, unchanged).** The upgrade
mechanism reads `trans()`, whose shape on Yosys-emitted netlists has never
been inspected in this project. Dump `trans_expr.trans()` for
`benchmark/entailment_unit.sv` and for a 20-line two-register chain, and
record in a code comment what a clocked assignment actually looks like
(expected: `next_symbol(q) == e` conjuncts, resets and enables as ITEs
inside `e`). If the shape differs, stop and write the actual shape into
讨论.md before coding.

**The relation — as built, which is not what this section first said.**
`trans()` alone is half a graph. A register whose input is a bare signal
gives `next(q) = d`, and that is the only shape the delayed edges can carry
on their own; a register written from *any expression* — a slice, a
concatenation, a mux, which is nearly every register in real RTL —
elaborates as `next(q) = q_aux` in `trans()` with `q_aux = f(d)` in
`invar()`. The delayed edge then leaves an auxiliary wire no property ever
mentions, and a forward walk from the property's own signals stops on its
first step. So two relations, one pass each:

```
delayed       q  →  symbols in e,      for each conjunct next(q) == e  (trans)
combinational x  →  symbols in e,      for each conjunct x == e        (invar)
```

and a hit counts only if the route crossed **at least one delayed edge** —
a same-cycle route is not a refusal reason, it is a landing.

Guardedness is recorded per edge (for the witness text), and does not gate
the edge: `q <= rst ? 0 : d` still means d can reach q a cycle later on some
path, which is what the notice reports.

**The query.** For a failed observation with net n: breadth-first search
forward over both relations, seeded from the whole alias class of n, **with
a visited set keyed by (name, has-a-clock-edge-been-crossed) and a total hop
bound K = 4**. The graph has cycles (`next(q) == q + 1` is one conjunct away
in any counter) and the flag belongs in the key because a wire is often
reachable both same-cycle and, by another route, a cycle later. If a reached
signal has an entry in the edge's `inverse` targeting instance i, the base
code upgrades to `REGISTERED(k)` with witness `delayed-path` and the route.

**The search belongs to the SIGNAL, not to the pair, and is cached that
way.** The frozen drift run has 1,330,443 refused (property, instance,
signal) triples over **123 distinct signals**; searching per triple repeats
the same walk a million times over. This is the fourth appearance of the one
mistake this project keeps making — see EXPERIMENTS.md — and the first three
were all "invert the index once, outside both loops".

**Why K = 4, measured rather than argued.** From `exe_stage_op` (the signal
behind 204,491 of the refusals) the forward reach is 94 names at 2 hops, 594
at 4, 66,884 at 6, and 316,461 — **71% of the design** — unbounded; 443,338,
or 99.3%, if the same-cycle edges are followed in both directions. The cliff
is the fifth hop, stepping onto a bus into the vector array. So the bound is
**not** there to make the search affordable; caching did that. It is there to
make the answer mean something: an unbounded search reaches nearly the whole
chip, so "a path exists" would be true of almost every pair and REGISTERED
would carry no information.

A **visit budget was drafted and thrown away** for this reason. A fixed depth
is a disclosed criterion a reader can argue with; a visit cap is a property
of the machine that ran it, and would let the tool report "no dependency"
when it means "I stopped looking" — an error in the direction that flatters
us. Same-cycle edges are followed in the written direction only, and that
trade is stated rather than hidden.

**What the witness may and may not say** (wording fixed by the ruling). The
notice renders:

> a potential sequential dependency was found; this tool cannot produce a
> same-cycle transport certificate

together with the next-state equation, guard/enable, clock/reset context,
and the first-stop path. It must **never** say "corresponds k cycles later"
— a mux, stall, flush or reset between the stages breaks that reading, and
the tool has not checked it.

**CROSS-CLOCK** upgrades are emitted only after §6 produces a validated
positive case; until then the base code stands alone for those pairs.

**Validation gate (binding, spec v3 §4).** Re-run the drift pair (baseline
and `plena-drift2` netlists) through the new attribution. Measure the 25
lost landings against the upgrade detector and **report the actual hit
count, whatever it is** — misses are findings about the detector. Then
re-derive the frozen baseline's residual: how many of the 1,341,076
"does not reach" rows were sequential dependencies all along. That number
replaces every prior "only N fixable" claim; the old figures are withdrawn
and must not be quoted (consolidation ruling, "涟漪二").

---

## 6. CROSS-CLOCK: build the evidence before the detector

Order is fixed by the owner's ruling: construct
`test/tools/crossclock_unit.sv` first —

- two clock inputs; a producer register on `clk_b`; a child whose port binds
  to that register's output; a property on the `clk_a` domain naming the
  producer's input net;
- single-clock controls of the same shape (same topology on one clock),
  so the detector's specificity is tested, not only its sensitivity;
- a comment block stating, per property, the expected code — the same
  known-answer style as `benchmark/entailment_unit.sv` and
  `test/tools/sva/xz_sensitive.sv`.

A validated positive case is what licenses the `CROSS-CLOCK` *upgrade* of
the base code — the same auditability bar as REGISTERED (a detector with no
positive case and a name heuristic violate the same red line).

Then probe how hw-cbmc represents the two clocks in `trans()` (this is
genuinely unknown — the word-level flow may model one global step with
enables, or reject multi-clock outright). Only after the representation is
in hand, decide the detection rule, write it into this spec by amendment
(dated note in 讨论.md), and implement. If the representation turns out to
make cross-clock designs inexpressible upstream of us, that is the answer:
document that the frontend refuses them, count zero, and say why — a true
"cannot occur here" beats a detector that cannot be validated.

**What the probe found, and what it forced.** `trans()` contains **zero**
occurrences of either clock: hw-cbmc's word-level flow models one global
step, so the clocks live in `invar()` as ordinary port bindings and nowhere
else. The domain of an instance is therefore read from σ — which net drives
its clock port — and not from the transition relation.

**And it must be read as the net's ALIAS CLASS, not its name at that
level.** One clock is called `plena_spec.clk` at the boundary and
`plena_spec.u_plena.clk` one level down; comparing names makes every step
down the hierarchy a domain crossing. That bug shipped through
`crossclock_unit.sv` untouched, because both of its modules are children of
the same parent and the names coincide there — a two-module corpus cannot
exercise a claim about depth. It was caught by the drift gate returning 25
of 25 **CROSS-CLOCK on a single-clock design**, which is the kind of number
that is wrong on its face.

**The domain is asked of the register the route crossed**, not of the name
the route ended on. A net has many names, the alias class holds all of them,
and reading the domain off whichever one the class happened to yield made
the code depend on iteration order — it degraded to REGISTERED whenever the
top-level name won, since the top has no clock of its own.

---

## 7. Manifest, notices, and the independent checker

**Manifest** (`scripts/manifest.py`, consumes `--json` outputs of a runner
stage): one row per candidate pair, exactly the columns of spec v3 §5:

```
root_id | instance_path | tier | first_stop_edge | primary_reason_code |
all_reason_codes | witness_kind | obs_map | run_id
```

(`all_reason_codes` was added by the PD2-011 erratum; it is the stable
record, `primary_reason_code` the frozen-precedence label — §3.)

plus `manifest_row_hash` per row (sha256 of the canonicalised row, so a
notice can point at its row immutably). Structural checks the generator
enforces (v3 §8.1): every candidate pair appears exactly once; tier
partition sums to the universe; `noticed` implies a reason code and a
witness or mapping; `irrelevant` implies neither; per-code counts printed;
an exclusion ledger for everything not in the universe (roots without
monitors, blackboxed targets) with counts; and a separate ledger line for
parser/elaboration/internal failures — never a reason code, never a silent
drop.

**Notices** (`scripts/notice_render.py`): one `.intent.md` per first-stop
owner, fields exactly as spec v3 §3 — `notice_id`, `root_constraint_id`,
`root_spec_location` (file:line of the property in the spec — new required
field), `quoted_root_text` (always the *current* text; superseded versions
only in `correction_history`), the five provenance fields from
`constraints.tsv`, `review_status` (default `unadjudicated`),
`observation_map` (per observation: mapped bits or stop edge + code),
`dependency_witness`, `first_stop`, `run_id`, `manifest_row_hash`. The
rendered signal names carry the non-elaboratable placeholder (§4.2). Two
presentation questions are the owner's, not ours (v3 §7.3): sidecar file vs
literal comment block, and first-stop-only vs fan-out. Implement what the
v3 sample shows (sidecar, first-stop-only); keep both as flags; do not
document the flags as user-facing until the ruling. Until the renderer has
landed and run on a frozen run, any Tier-2 example shown anywhere — paper
draft, slide, mail — is labelled **schematic** and never enters a measured
table (consolidation ruling §4).

**Precision audit export.** The renderer emits, alongside the notices, a
random sample of N ≥ 20 (seeded, seed recorded) formatted for human review
— postdoc-2 and laptop-agent audit these against the RTL (v3 §8.5). The
sample is drawn across reason codes proportionally, minimum one per
non-zero code.

**Independent checker** (`scripts/check_roundtrip.py`). The bar (v3 §0.6):
shares no rewriting code with transport — concretely, none of
`substituteAtoms`, `rebase`, `unrebase`, or anything in `src/`. Design:

- veval's `--json` gains a `certificate` block per landing: the original
  monitor and the transported monitor as *expression trees* (hw-cbmc's JSON
  irep serialisation — sharing the serializer is acceptable; sharing the
  rewriter is not), the atom→term map, and the rebase segments.
- The checker, in Python, applies the map *forward* to the original tree —
  its own recursive substitution, its own segment arithmetic — and requires
  structural equality with the transported tree. Byte-for-byte on the
  canonical serialisation, matching the "identical up to certified
  observation relabeling" strength the formal side adopted.
- **Corruption tests are part of done**: three canned mutations (drop one
  map entry; off-by-one a segment offset; swap two atoms) each must make
  the checker fail. A checker that cannot fail has checked nothing.
- **As built** (`--certificate FILE`, `src/transport/Certificate.cpp`): the
  certificate is a separate file, off by default, because it carries whole
  expression trees and is far larger than the report. The raw evidence is
  the elaborated invariant's conjuncts, exported as the equality closure
  from the properties' own atoms to a stated hop bound — exporting all of
  `invar()` is exporting the whole design, which a chip-level run cannot
  afford. The bound is written into the file. **A shortfall in the evidence
  must fail as `unverified`, never as a pass**, and the gate is therefore
  written as *796/796 verified*, not as *no mismatches found*: those two
  differ exactly when the export is too small, which is the one failure the
  checker cannot detect from inside. Three outcomes, never two.
- **Language.** The checker is Python although the repository rule is C++
  for code, and the reason is the bar itself: a C++ checker inside this
  build could link `substituteAtoms` — the function under test — and its
  independence would rest on nobody noticing. A separate language in a
  separate process makes that structural instead of remembered. The
  certificate *export* is C++, like the rest of the tool.
- Until this lands and passes on the full frozen run, every user-facing
  string and document says **self-inverse audit**, not independent check
  (v3 §7.4). When it lands, the wording it licenses — per the review's own
  table — is **theorem-facing transport certificate**; flip it in one place
  (`MonitorProof`/report text). The reviewer's design bar is adopted: the
  checker must rebuild its map from the raw elaborated equalities and
  instance identity, not re-consume the transporter's parsed map — else it
  is a second consumer of the same wrong representation.

---

## 8. Runner integration and run discipline

New stages in `scripts/run.py`, both tier 2:

| stage | inputs hashed | reserve | output |
|---|---|---|---|
| `attribute` | spec, netlist, veval binary, argv | 24 GB | `out.json` (fates + certificates), `out.txt` (human) |
| `drift` | spec, *both* netlists, binary | 24 GB | two attributed outputs + migration table |

`manifest` and `notices` are not runner stages — they are pure functions of
JSON already on disk and run in seconds; keep them as plain scripts so
editing a renderer never re-runs a transport.

Discipline (unchanged from `EXPERIMENTS.md`, restated because it was learned
the hard way): everything through the scheduler; budget 120 GB default; the
machine is shared — if the owner is working, ask before launching a
campaign; tier 3 is not needed for anything in this document.

---

## 9. Tests — each new mechanism gets a known-answer corpus

The pattern is already in the repo three times (`entailment_unit.sv`,
`xz_sensitive.sv`, the sva_crosscheck corpus): a small design whose correct
answers are stated in comments and asserted by CI, so a criterion cannot
drift silently. Additions:

1. **`test/tools/reason_unit.sv`** — one child instantiation per reason
   code, annotated with its expected `all_reason_codes` set AND expected
   primary, including the masking case that killed the first-failure
   design: a port bound to `f(a[3:0], b)` must record *both*
   `MULTI-SIGNAL-AGGREGATE` and `COMPUTED-COMB`, with primary
   `MULTI-SIGNAL-AGGREGATE` (rank 6 beats 8). A script asserts expected ==
   actual for every case.
2. **Determinism**: run `attribute` twice on `reason_unit.sv`; manifests
   must be byte-identical.
2b. **Blindness** (§4.1): transport with `DelayedDrives` forcibly empty vs
   fully populated — certified landings and monitors byte-identical.
2c. **Entry-point rejection enumeration** (W4 residual i): document every
   path a property enters the system — the boundary specification via
   `monitors()`, the design's own assertions when not `--ignore-assertions`,
   assumptions, and the `prove`/`evaluate` ingestion paths — and test all
   four X/Z operators plus `$isunknown` at each entry. A list plus a test
   per (entry × construct), not one spot check.
3. **Drift gate** (§5): measured REGISTERED hits on the 25, reported.
4. **Isolation** (§4.2): every rendered notice fails elaboration; the
   harness path refuses `.intent.md` by extension.
5. **Checker corruption tests** (§7).
6. **Compatibility**: after the fate-line format change, run
   `transport_report.py`, `coverage.py`, `closure_check.py`,
   `entailment.py`, `constraint_table.py` against a fresh output in CI —
   all must still parse (their head-line regexes are untouched by design;
   this test keeps it that way).
7. Existing suites stay green: `ctest`, `sva_coverage.sh` (61/65 with the
   4 XZ refusals expected), `sva_crosscheck.sh` 7/7.

---

## 10. Plan

Track A is code; track B is documents owed to the mailbox. They share
nobody's clock but mine, so B interleaves at natural pauses in A.

**Track A**

| milestone | contents | done when | est. |
|---|---|---|---|
| A1 | 讨论.md dated note adding `READ-OUTSIDE-SLICE`; premise order confirmed or amended by formal side | note posted; no code | 0.5 d |
| A2 | judgment restructure per §3: exhaustive premise evaluation, `all_reason_codes` + frozen precedence, `attribute()` single site, `Monitor.abortAtoms`, fate/JSON output, blackbox set, base code `NO-SAME-CYCLE-WITNESS`, codes CONSTANT / DYNAMIC-SELECT / MULTI-SIGNAL-AGGREGATE / WIDTH-TYPE / READ-OUTSIDE-SLICE / DISABLE-IFF-INCOMPATIBLE / BLACKBOX-INTERFACE / COMPUTED-COMB | `reason_unit.sv` golden table green incl. the masking case; determinism green; compatibility green | 2.5 d |
| A2b | W4 residuals i–ii: entry-point rejection list + per-entry tests; design-side X sources (uninitialised state, backend abstraction) written into the abstraction ledger — the corpus grep only ever covered the property side | list + tests green; ledger section merged | 0.5 d |
| A3 | `trans()` probe; DelayedDrives (visited set, K=4); upgrade NO-SAME-CYCLE-WITNESS → REGISTERED(k); hop histogram; blindness CI | probe findings recorded; drift gate run, **measured** hits reported; frozen-baseline residual re-derived, old claims withdrawn in mailbox | 2 d — **done on the scratchpad pair: 25/25 REGISTERED, k=1, CROSS-CLOCK 0, residual re-derived to 117,652 of 1,330,443. Re-measurement on the runner-built pair is the outstanding gate condition (PD2 red line: only versioned artefacts count).** |
| A4 | `crossclock_unit.sv` + representation probe; then CROSS-CLOCK detection or documented upstream refusal | known-answer cases green either way; dated note with the decision | 1.5 d |
| A5 | manifest + notices + rejection report + precision-audit export | v3 §8.1 structural checks pass on frozen run; sample of ≥20 exported; isolation tests green | 1.5 d — **manifest, notices, exclusion ledger and audit sample done; frozen-run structural check outstanding** |
| A6 | independent checker + corruption tests; wording flip to "independent certificate check" | 796/796 (or current count) confirmed; 3/3 corruptions caught | 1.5 d — **checker + certificate export done; 10/10 on the unit corpus and 22/22 on fp_alu, 3/3 corruptions caught; the remaining boundaries and the flip are outstanding** |
| A7 | full tier-2 re-run via runner (`attribute` on ten boundaries + drift pair); per-code counts table; certified set identity check (§4.1); W4 residual iii: the 0-delta differential evidence for the certified set, submitted even though the expected delta is zero | one run id; mailbox report with per-code counts; drift migration table (certified→noticed, same identities); differential attached | 0.5 d |

Dependencies: A2 → A2b → A3 → A5 → A6 → A7; A4 independent after A2; A1
first. Total ≈ 10.5 working days.

**Evidence tiers for paper claims** (the review's F structure, adopted): P0
= A2, A2b, A3, A6, A7 — nothing in the paper rests on anything outside P0
until it is green; P1 = A5 (manifest/notices); P2 = A4 plus full negative
coverage and accounting closure. Everything can ship as engineering; each
becomes a *claim* only when its tier is complete — lands mid-August, comfortably before the 08-23
numbers deadline, with no compression needed. Quality-first ruling means: if
any gate fails (drift hits unexpectedly low, trans() shape hostile,
cross-clock inexpressible), stop and write the finding to 讨论.md rather
than bending the gate.

**Track B** (documents, target ~08-05, content-ready-first per PD2-009 §5)

- **M1 feasibility memo** → mailbox attachment. The findings already live in
  讨论.md ("Tier B 可行性" section); package them against v3 §6's checklist
  (a)–(g). Items needing fresh content: (d) manifest schema — copy §7 of
  this document; (f) the numeric-format 45-vs-33 membership list both ways
  — twelve rows, mechanical; (g) taxonomy draft — the premise table in §3.
- **Coral scoping** → mailbox, reasoning to 讨论.md. Method: enumerate the
  RVV v1.0 legality clauses applicable to the integer subset the build
  implements (start from the 18 ConsFlow spec files' clause references +
  the `EXE_UNIT_e`/opcode tables in `rvv_backend.svh`); classify each
  clause applicable / inapplicable-by-configuration (ZVE32F off, VLEN_128)
  with the locator; project runtime from measured tier-2 costs (coral
  netlist 21 MB ≈ 2/3 of PLENA's; transport scales with netlist size and
  boundary count — state the projection's basis, not a bare number).
- **Candidate-denominator rules** → 讨论.md for review **before any number
  is produced from them** (Appendix A is the draft).

---

## 11. Risks, stated with their mitigations

| risk | likelihood | mitigation |
|---|---|---|
| `trans()` shape differs from expectation | real; never inspected | A3 step 0 probe gates the design; findings to 讨论.md before code |
| cross-clock inexpressible upstream | possible | that outcome is itself the deliverable (§6); no detector without a positive case |
| REGISTERED hits ≪ 25 on the drift gate | low | report the measured number; investigate misses as detector findings; do not ship a heuristic to close the gap |
| fate-format change breaks a script | certain if unguarded | head lines frozen; CI compatibility test (§9.6) |
| precedence table revised after formal review | possible | only `primary` labels shift; `all_reason_codes` is invariant — that stability is the design |
| exhaustive premise evaluation too slow on the ~600k-pair universe | real | attribution only on the failure path; per-edge classification memoised; measure on the chip boundary before A7 |
| manifest size (universe ≈ 157 × 3941 rows) | certain | ~600k-row CSV ≈ tens of MB — fine as artifact; the paper only ever quotes per-code and per-tier counts |
| checker false-passes (checks nothing) | the classic | corruption tests are part of done (§7) |

---

## Appendix A — draft candidate-denominator qualification rules

*(To be posted to 讨论.md for review before any number is produced. This is
the draft; the posted version is the one that binds.)*

1. **Universe.** Candidate pairs = {(r, i) : r ∈ roots that converted to a
   monitor in the frozen corpus, i ∈ elaborated instance paths of the
   design's instantiation tree, as enumerated by the transitive transport
   walk}. Instances are counted as *elaborated instance paths*, not source
   modules; module-level aggregation is presentation only.
2. **Computed before invertibility.** The universe is fixed by (1) alone —
   before any question of whether σ has an inverse on any edge. The
   structural-opportunity funnel is then: universe → concerned → admitted
   by the fragment (every premise passes) → certified (round-trip). Each stage
   reports its count; each drop is attributed (reason codes for stage 3,
   round-trip failures — historically zero — for stage 4).
3. **Exclusions, each with a ledger line:** roots without monitors (tier
   `inapplicable`, with conversion reason); blackboxed target modules
   (premise 1); the retired specification file's nine properties (not in
   the corpus); global signals never count toward mapping or concern (the
   clk/rst convention, disclosed).
4. **Coral preregistration.** For coral gold roots, the expected-target
   list (which instances a clause should reach) is written *before* the
   first transport run, in the spec file's comments; the run reports
   hits/misses against it. PLENA is exempt — its specs predate this rule —
   and that asymmetry is stated wherever the two are compared.

## Appendix B — pointers into the code as of this writing

| thing | where |
|---|---|
| binding classification (`classify`) | `src/transport/ConnectionMap.cpp` ~line 95 |
| fate loop and today's two reason strings | `src/transport/PropertyTransport.cpp` ~lines 545–570 |
| `isGlobal` convention | `src/transport/PropertyTransport.cpp` ~line 423 |
| alias closure (equalities, typecasts, aggregates, symbol table) | `signalAliases`, `src/transport/ConnectionMap.cpp` |
| round-trip (self-inverse audit) | `Transport::roundTrips`, `src/transport/PropertyTransport.cpp` ~line 609 |
| monitor construction + XZ refusal (patch 0024 consumer) | `src/automaton/BuechiMonitor.cpp` |
| runner, tiers, memory scheduling | `scripts/run.py`, `EXPERIMENTS.md` |
| frozen inventory (7 columns) | `benchmark/PLENA/spec/constraints.tsv` |
| known-answer corpora to imitate | `benchmark/entailment_unit.sv`, `test/tools/sva/xz_sensitive.sv` |
