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
   judgment's premises**, and `reason_code` of a refused pair is **the first
   premise that failed** in a documented evaluation order.
4. 讨论.md section "对四列主表裁决的回执" (veval-worker, 2026-08-01) — the
   proposed premise order, posted for formal-side review. This spec uses that
   order. If the formal side reorders it, the change is one table here and a
   re-run; the runner's content-hashing regenerates everything downstream.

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
(`benchmark/plena_spec/constraints.tsv`, 157 roots, ten boundaries) this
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

1. The transport judgment restructured as an **ordered list of named
   premises**; the reason code of a refusal is the first premise that failed.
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
- **Tier** (per pair, exactly one):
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

## 3. The judgment as an ordered premise list

Normative order. `reason_code` of a refused pair = the name of the first
premise in this table that fails. Within one premise, atoms are checked in
lexicographic order of their display names; the first failing atom supplies
`first_stop_edge` and the witness. Two runs over the same inputs must
produce byte-identical manifests (this is a CI property, §9).

| # | premise (plain words) | formal-core home | reason_code on failure |
|---|---|---|---|
| 0 | The property converts to a monitor at all | F1 Expressible | *(tier `inapplicable`; conversion reason string; XZ-CONSTRUCT is one of these)* |
| 1 | The target module has a body | target applicability | `BLACKBOX-INTERFACE` |
| 2 | Every non-global observation classifies under an admitted binding | AC3 | in sub-order: `CONSTANT`, `REGISTERED`, `CROSS-CLOCK`, `COMPUTED-COMB` |
| 3 | Every read lies inside the bits the binding carries, exactly | AC2/AC9 | in sub-order: `DYNAMIC-SELECT`, `MULTI-SIGNAL-AGGREGATE`, `WIDTH-TYPE`, `READ-OUTSIDE-SLICE`* |
| 4 | The abort condition (`disable iff` guard) itself carries | AC4 | `DISABLE-IFF-INCOMPATIBLE` |

Notes, each of which is a deliberate decision:

- **Premise 2's sub-order puts the residual last.** `COMPUTED-COMB` is the
  bucket that must shrink; if it were tested before REGISTERED it would
  swallow every registered path and the bucket could never shrink. CONSTANT
  is first because it is the cheapest test and expected to hit ~0 times
  (constant bindings carry no parent signal, so no observation can key to
  one except through an alias to a tied-off net — count it honestly, expect
  zero, say so in the table).
- **`READ-OUTSIDE-SLICE` is an addition to v3's closed set** (the measured
  102 cases; today's second reason string). v3 says extensions need a dated
  note in 讨论.md — writing that note is step one of milestone A, before the
  code lands. Do not bury these cases in `WIDTH-TYPE`; they are the most
  common real refusal and the only one with a frozen-corpus count already.
- **Premise 4 is checked last and specially.** The monitor must know which
  atoms came from the `disable iff` guard. hw-cbmc fuses the guard into the
  normalized formula, so this must be captured at monitor construction:
  extend `automaton::Monitor` with `abortAtoms` (the guard's atom set,
  collected from `original_expr`'s `sva_disable_iff` node before
  normalization erases it). If every non-abort observation maps but an abort
  atom cannot carry, the code is `DISABLE-IFF-INCOMPATIBLE` — the memories
  case, which today surfaces as a misleading "rst does not reach".
- **The order is posted for formal review** (讨论.md 2026-08-01 reply). If
  the formal side reorders premises, update this table and re-run; nothing
  else in this spec depends on the particular order, only on there *being*
  one.

The current implementation scatters these tests across `classify()`
(`ConnectionMap.cpp`) and the fate loop (`PropertyTransport.cpp` around lines
545–570). The restructure gathers the *decision* into one function with one
call site so the order is enforced by construction:

```
// in PropertyTransport.cpp
enum class ReasonCode { None, BlackboxInterface, Constant, Registered,
                        CrossClock, ComputedComb, DynamicSelect,
                        MultiSignalAggregate, WidthType, ReadOutsideSlice,
                        DisableIffIncompatible };

// One observation, one edge: either it carries (reason None, substitution
// filled in) or it does not (first failing premise named). ALL premise
// tests live here; nothing else decides.
Carried attribute(const Observation&, const InstanceEdge&, const Inverse&,
                  const Aliases&, const DelayedDrives&);
```

`SignalFate` gains `ReasonCode reason` and a `witness` string. The *head*
lines of the text output (`[full, assert, self]` etc.) do not change — four
analysis scripts parse them. Fate lines gain the code:
`    <signal>  --  [REGISTERED] reaches u_vm.op through 1 registered stage (exe_stage_op_v)`.
JSON output (`--json`) is the machine interface: it gains `reason_code`,
`witness_kind`, `witness`, `first_stop_edge`, and a `certificate` block
(§7). `scripts/manifest.py` consumes JSON only, never the text.

---

## 4. What stays untouched — the soundness boundary

Three things this work must not do, stated as invariants with tests:

1. **The delayed-drive relation never feeds substitution.** It is consulted
   only after a carry has failed, to name the failure. A property about this
   cycle must never be rewritten onto a signal that holds the value one
   cycle later. Test: the frozen corpus's certified landings before and
   after this work are the identical set (same keys, same monitors).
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

## 5. The delayed-drive relation (REGISTERED), precisely

**Step 0 — probe before building (half a day).** The mechanism reads
`trans()`, whose shape on Yosys-emitted netlists has never been inspected in
this project. Dump `trans_expr.trans()` for `benchmark/entailment_unit.sv`
and for a 20-line two-register chain, and record in a comment in the code
what a clocked assignment actually looks like (expected:
`next_symbol(q) == e` conjuncts, with resets and enables appearing as ITEs
in `e`). Every design decision below is conditional on this probe; if the
shape differs, stop and write the actual shape into 讨论.md before coding.

**The relation.** One pass over the conjuncts of `trans()`:

```
DelayedDrives : symbol q  →  set of symbols appearing in e,
                             for each conjunct next(q) == e
```

Guards do not matter for attribution: `q <= rst ? 0 : d` still means "d
reaches q one cycle later on some path", which is exactly what the notice
needs to say. Record alongside each edge whether the drive was guarded, for
the witness text.

**The query.** For a failed observation with net n (alias-class
representative): breadth-first search from n through *forward* delayed
edges (n appears in e for `next(q) == e`), through the alias closure at each
step, up to K = 4 steps. If a reached signal has an entry in the edge's
`inverse` (whole or slice) targeting instance i, the failure is
`REGISTERED`, with witness `delayed-path`: the hop list
`n → q1 → … → port`, hop count, and guardedness. K = 4 is a stated
constant, not a discovered one; report in the manifest how many REGISTERED
hits used each hop count so the constant justifies itself or gets raised.

**What CROSS-CLOCK means here** is deferred to its own milestone (§6):
until the validation design exists, the search does not attempt to
distinguish clock domains, and no CROSS-CLOCK code is ever emitted. A
detection with no validated positive case would violate the same
auditability red line as a name heuristic (postdoc ruling: both are
"不可审计").

**Validation gate (binding, from spec v3 §4).** Re-run the drift pair
(baseline netlist and `plena-drift2` netlist) through the new attribution.
The 25 landings that become blocked must be *measured* against the
REGISTERED detector — **report the actual hit count, whatever it is**. If it
is not 25/25, the misses are findings about the detector and go in the
report as such. Then re-derive the frozen baseline's residual: how many of
the 1,341,076 "does not reach" were in fact REGISTERED all along. That
number replaces every prior "only N fixable" claim; the old figures are
withdrawn and must not be quoted (postdoc ruling, "涟漪二").

---

## 6. CROSS-CLOCK: build the evidence before the detector

Order is fixed by the owner's ruling: construct
`benchmark/crossclock_unit.sv` first —

- two clock inputs; a producer register on `clk_b`; a child whose port binds
  to that register's output; a property on the `clk_a` domain naming the
  producer's input net;
- single-clock controls of the same shape (same topology on one clock),
  so the detector's specificity is tested, not only its sensitivity;
- a comment block stating, per property, the expected code — the same
  known-answer style as `benchmark/entailment_unit.sv` and
  `benchmark/sva/xz_sensitive.sv`.

Then probe how hw-cbmc represents the two clocks in `trans()` (this is
genuinely unknown — the word-level flow may model one global step with
enables, or reject multi-clock outright). Only after the representation is
in hand, decide the detection rule, write it into this spec by amendment
(dated note in 讨论.md), and implement. If the representation turns out to
make cross-clock designs inexpressible upstream of us, that is the answer:
document that the frontend refuses them, count zero, and say why — a true
"cannot occur here" beats a detector that cannot be validated.

---

## 7. Manifest, notices, and the independent checker

**Manifest** (`scripts/manifest.py`, consumes `--json` outputs of a runner
stage): one row per candidate pair, exactly the columns of spec v3 §5:

```
root_id | instance_path | tier | first_stop_edge | reason_code |
witness_kind | obs_map | run_id
```

plus `manifest_row_hash` per row (sha256 of the canonicalised row, so a
notice can point at its row immutably). Structural checks the generator
enforces (v3 §8.1): every candidate pair appears exactly once; tier
partition sums to the universe; `noticed` implies a reason code and a
witness or mapping; `irrelevant` implies neither; per-code counts printed;
an exclusion ledger for everything not in the universe (roots without
monitors, blackboxed targets) with counts.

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
document the flags as user-facing until the ruling.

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
- Until this lands and passes on the full frozen run, every user-facing
  string and document says **self-inverse audit**, not independent check
  (v3 §7.4). Flip the wording in one place (`MonitorProof`/report text)
  when it lands.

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

1. **`benchmark/reason_unit.sv`** — one child instantiation per reason
   code, each annotated with its expected code, plus *overlap* cases where
   two premises fail at once and the comment states which code wins by the
   documented order (e.g. a port bound to `f(a[3:0], b)` — aggregate AND
   computed — must report `COMPUTED-COMB` per premise 2 before premise 3).
   A script asserts expected == actual for every case.
2. **Determinism**: run `attribute` twice on `reason_unit.sv`; manifests
   must be byte-identical.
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
| A2 | judgment restructure: `ReasonCode`, `attribute()` single site, `Monitor.abortAtoms`, fate/JSON output, blackbox set, codes CONSTANT / DYNAMIC-SELECT / MULTI-SIGNAL-AGGREGATE / WIDTH-TYPE / READ-OUTSIDE-SLICE / DISABLE-IFF-INCOMPATIBLE / BLACKBOX-INTERFACE / COMPUTED-COMB | `reason_unit.sv` golden table green; determinism test green; compatibility test green | 2 d |
| A3 | `trans()` probe; DelayedDrives; REGISTERED + hop histogram | probe findings recorded in code comment; drift gate run and reported; frozen-baseline residual re-derived, old claims withdrawn in mailbox | 2 d |
| A4 | `crossclock_unit.sv` + representation probe; then CROSS-CLOCK detection or documented upstream refusal | known-answer cases green either way; dated note with the decision | 1.5 d |
| A5 | manifest + notices + rejection report + precision-audit export | v3 §8.1 structural checks pass on frozen run; sample of ≥20 exported; isolation tests green | 1.5 d |
| A6 | independent checker + corruption tests; wording flip to "independent certificate check" | 796/796 (or current count) confirmed; 3/3 corruptions caught | 1.5 d |
| A7 | full tier-2 re-run via runner (`attribute` on ten boundaries + drift pair); per-code counts table; certified set identity check (§4.1) | one run id; mailbox report with per-code counts; drift migration table (certified→noticed, same identities) | 0.5 d |

Dependencies: A2 → A3 → A5 → A6 → A7; A4 independent after A2; A1 first.
Total ≈ 9.5 working days — lands mid-August, comfortably before the 08-23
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
| premise reorder after formal review | possible | order lives in one table + one function; runner rehash regenerates |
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
   by the fragment (premises 1–4 pass) → certified (round-trip). Each stage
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
| frozen inventory (7 columns) | `benchmark/plena_spec/constraints.tsv` |
| known-answer corpora to imitate | `benchmark/entailment_unit.sv`, `benchmark/sva/xz_sensitive.sv` |
