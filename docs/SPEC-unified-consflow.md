# SPEC — Unified ConsFlow: native by-verdict output + semantic-lowering integration

Status: RULED by Leiqi (2026-08-23), authored by postdoc-2 for an implementing
agent. This is a build specification, not a plan sketch: every section states
what to build, what must not change, and how acceptance is checked. English
comments in code; Chinese nowhere in code or generated artifacts.

Read first: `docs/PLAN.md` (laws and queue), `Agent.md` (repo rules),
`/home/magna/Projects/consflowAgentContext.md` (project laws), and the
Papers workspace `engineer.md` (current description of both components).

---

## 0. Scope in one paragraph (RULED: deep fusion, 2026-08-23)

Two deliverables. (A) The tool writes its results ORGANISED BY VERDICT at
generation time (§2). (B) DEEP FUSION of semantic lowering into transport:
today a property moves across module boundaries only along exact port
bindings (ownership transport) and is BLOCKED the moment a needed signal is
computed by logic rather than wired; the fused tool adds a second edge kind
— **through-logic lowering** — that carries the property THROUGH a module's
own combinational computation (the module's input→output relation,
symbolically evaluated) and emits the lowered predicate at the far side,
with the obligation S(x,e) ∧ y=D(x) ⇒ T(y,e) discharged by an engine before
the lowered predicate is allowed to exist. One property flow, two kinds of
step — across boundaries by ownership, inside modules by computation — every
step an evidence-carrying record. Everything already frozen remains
byte-reproducible when no through-logic edge is taken.

## 1. Laws that bind this work (inherited, non-negotiable)

L1. No fabrication; fail closed: anything the tool cannot do soundly is
    refused with a recorded reason, never approximated silently.
L2. Frozen ledgers under `log/{coral-npu,PLENA_full,tiny-tpu}/` are read-only.
    New outputs are additive files or new directories. Verify mtimes in tests.
L3. Transport stays port-binding-only; round-trip check per landing; premise
    audit before any refutation; liveness refused as `unsupported`; the
    premise-tier vocabulary (unconditional / conditional-granted /
    conditional-refuted) and the `assume-only` / `unsupported` non-verdicts
    are unchanged.
L4. Unit-scale tests only during development; no benchmark campaigns without
    the lead's explicit go. All existing suites must stay green: ctest,
    reason_check, product_check, concat_m1_check, liveness_check,
    obligation_check, relabel_check, abort_check, sby_check,
    premise_validation_check. Known-answer files are never edited to match
    new output unless the change is a deliberate, documented schema change
    (then the old→new fold must be licensed in the test, never new→old).
L5. English comments; no Chinese in code, generated files, or tables.
L6. The implementing agent does not commit; it reports, the lead reviews
    and commits. Report format: files+lines, tests verbatim, deviations.

## 2. Deliverable A — native by-verdict output

### 2.1 Target layout (per benchmark, replacing the current flat Result dir)

```
Result/<bench>/
  README.md                       what each subdir is; pointer to log/<bench>/
  manifest.json                   run identity: binary rev, spec/netlist sha256,
                                  budgets, flags, timestamp, counts per verdict
  products/<module>_spec.sv       UNCHANGED content: the per-module artifact
  tier2/…                         UNCHANGED (today's Tier2/)
  by-verdict/
    proved/ refuted/ bounded-clean/ unknown/ assume-only/ unsupported/
      <property>__<instance>.sv   one file per landing (format in 2.2)
    INDEX.md                      counts + table (verdict | property | instance
                                  | file | trace-or-cause)
```

Backward compatibility: keep `Result/<bench>Spec/` as a symlink to
`Result/<bench>/products/` for one release; Makefile targets and
`artifact/motivation/run_ladder.sh` updated to the new paths; document the
move in `docs/report.md`.

### 2.2 Per-landing file format (reference implementation exists)

`scripts/by_verdict_view.py` (commit 3d6d5ce) is the REFERENCE for content:
header block (`property, instance, module, verdict, detail verbatim, premise
tier, premise counts, trace path + existence check` for refuted; `in-process:`
and `escalation:` cause lines for unknown; lowering provenance lines when
present — see 3.5), then the property's block copied verbatim from its product.
The native writer must produce BYTE-IDENTICAL files to the script for the
three frozen ledgers (acceptance test A3). Keep the script as an oracle in
`test/tools/` until A3 passes, then delete it.

### 2.3 Where in the pipeline

Products are written before proving today; verdicts exist only after the
prove/escalate pass. Write `by-verdict/` at the END of `proveProducts()`
(and again after escalation/validation update the map), from the in-memory
verdict map — no re-parsing of JSON. Without `--prove`, write
`by-verdict/unattempted/` with the same file format and `verdict: unattempted`
(new word, non-verdict, never counted as unknown).

### 2.4 Acceptance for A

A1. `make test` green, unchanged known answers except the documented layout.
A2. Counts per verdict directory equal the `verdicts.json` tallies for all
    three frozen benchmarks (coral 654/56/35/432/97; tpu 15/0/0/28/36;
    PLENA 17/116/1/265/207/2 unsupported) — a test reads both.
A3. Byte-identical to the reference script's output on the three frozen
    ledgers (diff -r exit 0), run as a test.
A4. Frozen ledgers and existing products untouched (mtime + sha256 check).
A5. `manifest.json` schema documented in `docs/` and validated by a test.

## 3. Deliverable B — through-logic lowering as a transport edge (deep fusion)

### 3.1 What exists today, on both sides

Transport (`src/transport/`): σ renames a property's atoms along recorded
port-binding equalities (`child_port == parent_net`), constants, and exact
structural slices; round-trip checks each landing; any signal that is
COMPUTED rather than wired makes the landing `blocked` with a reason
(`transport.json` records 892,401 blocked pairs on PLENA, 424,376 on coral —
the population this deliverable addresses). Lowering
(`/home/magna/Projects/research/Consflow`, commit 0962fb6): pyslang-parsed
SystemVerilog decoder/validity functions, symbolic forward/reverse field
mappings, constraint translation (dotted fields and flat vector slices),
SVA collateral emission, and an SMT discharge of S ∧ y=D(x) ⇒ T via cvc5
(sound for combinational logic; negative-control tested; demo 2/2,
self-authored set 7/9 lowered, 7/7 proved).

### 3.2 The fused model

A property flow is a path of EDGES from its authored boundary to each landing.
Edge kinds:

| kind | what it does | soundness basis | record |
|---|---|---|---|
| `binding` (today) | rename along port equality | netlist equality, round-trip checked | transport.json entry, route_depth |
| `constant` / `slice` (today) | as today | as today | as today |
| **`lowered`** (new) | replace the predicate over a module's input-side nets x by a predicate over its output-side nets y, using the module's computation y = D(x) | the obligation S ∧ y=D(x) ⇒ T is PROVED by an engine before the edge exists | lowering record (§3.4) attached to the edge |

Direction/ownership rules are applied to the LOWERED predicate exactly as
to any other: whoever drives y owes the assert; consumers of y receive the
assume; discharge, premise tiers and round-trip apply unchanged downstream.
A lowered edge never changes who owns what — it changes what sentence is
owed at y.

### 3.3 When the tool may take a lowered edge (selection policy, fail-closed)

Attempt lowering ONLY when all hold: (a) the binding route is blocked at a
module M because a needed net is driven by logic inside M; (b) the driving
cone of that net within M is purely COMBINATIONAL (no state between x and y)
— sequential cones stay blocked with reason `lowering: sequential cone`;
(c) the cone is within the evaluator's supported SystemVerilog fragment and
under a size cap (default 2,000 netlist cells; flag `--lower-cone-cap`);
(d) the source predicate S references only nets in x (plus environment e) —
partial coverage is `partial`, not carried; (e) the obligation discharges
`proved` within the lowering budget (default 60 s, flag `--lower-timeout`).
Failure at any step records the reason on the blocked entry
(`blocked: lowering failed — <reason>`) and the route stays blocked. Nothing
is ever carried on an `unchecked` or `refuted` obligation (L1).

### 3.4 The lowering record (per edge; the seam contract)

```
{ "schema": "consflow-lowering/2",
  "module": "<module type>", "instance": "<path>",
  "x": [nets], "y": [nets],
  "cone": {"cells": n, "sha256": …, "kind": "combinational"},
  "source_text": "S(x,e) verbatim", "target_text": "T(y,e) as emitted",
  "mapping": [{"src_bits":[hi,lo],"tgt_bits":[hi,lo],"kind":"forward|reverse"}],
  "obligation": {"engine":"cvc5|in-process","status":"proved|refuted|unchecked",
                 "time_s":…,"witness":<path|null>},
  "status": "full|partial|failed", "reason": "…" }
```
Stored in `log/<bench>/lowering.json` (one array) and referenced by id from
the `transport.json` entry of every landing that used it
(`"edges":[{"kind":"binding",…},{"kind":"lowered","record":"low:<id>"},…]`).
`veval lower` (standalone, decoder-function input, for Trainium-style use
where only the decoder is available) emits the same record schema with
`instance: null`.

### 3.5 Provenance in the landing record and the by-verdict file

```
route:          binding → lowered(low:17 @ u_decode, cvc5 proved 0.4 s) → binding
evidence_origin: <inherited from the source>; lowered: yes
```
Type vocabulary: a lowered landing inherits its source's type; the
`lowered: yes` flag is separate (do not invent a new type tier). Papers'
type-vocabulary note gains one sentence.

### 3.6 Engine and process boundary

The symbolic evaluator and SMT discharge stay Python (`lower/`, merged by
`git subtree`). `src/transport/` calls it through a thin C++ driver
(`lower/bin/consflow-lower --cone <extracted.sv> --source <S> …`) per
candidate edge, with exit-code + JSON record capture; any driver failure =
edge refused with reason. Batch candidates per module to amortise Python
start-up (one process per module, many edges). `make lower-setup`
(venv, pyslang, cvc5 detection); `lower-test` in `make test` (record the
pre-existing 20 fail / 58 error missing-fixture baseline; never hide it).

### 3.7 Ledger and console additions

`log/<bench>/lowering.json`; console summary `lowering: C candidate edges
(blocked-by-logic) -- F full (obligations proved), P partial, X failed
(top reasons: …); L landings now reachable that were blocked`. The paper's
new measurable is exactly that last number — recovered routes — alongside
the verdicts they yield. `veval explain <property>` prints the complete
chain for one property (source → each edge with its basis/record → role →
premises → verdict → trace); build it, it is the hand-verification tool.

### 3.8 Acceptance for B

B1. Unit corpus `test/tools/lowering_unit.sv`: a wrapper with a
    combinational decoder module and a consumer; a property authored over
    the decoder's INPUTS whose needed net at the consumer is the decoder's
    OUTPUT. Expect: binding route blocked; lowered edge taken; obligation
    proved (cvc5); landing at the consumer PROVED; provenance printed; the
    by-verdict file shows the route. Negative controls in the same corpus:
    (i) a sequential cone → blocked `sequential cone`; (ii) an injected false
    source predicate → obligation `refuted`, route stays blocked; (iii) a
    cone over the size cap → blocked with reason. All pinned by a new
    `lowering_check.py` wired into `make test`.
B2. `veval lower` standalone reproduces the public demo: 2/2 full, 2/2
    proved, byte-stable records across two runs.
B3. Byte-stability: with `--no-lower` (and by default until the lead enables
    it), the three frozen benchmarks' verdicts/transport/discharge JSON are
    unchanged (unit-scale assertion now; campaign-scale when lead-scheduled).
B4. Recovery measurement (lead-scheduled campaign): on the frozen benchmarks
    with lowering enabled, report recovered routes / resulting verdicts /
    per-reason failures; nothing in the frozen dirs is overwritten — new
    ledger dir.
B5. Full suite green; `veval explain` covered by a unit test.

## 4. Milestones (serial; each ends with a report to the lead)

M1  Native by-verdict writer + manifest + layout move (A1-A5).
M2  Repo merge into `lower/`, `make lower-setup`, `veval lower` standalone
    driver (B2).
M3  Through-logic edge: candidate detection on blocked routes, cone
    extraction (combinational only), Python call, obligation discharge,
    route continuation, lowering.json + transport.json edges (B1 with all
    negative controls).
M4  Provenance in landing/by-verdict records, `veval explain`, docs and
    Papers `engineer.md` seam section updated to "fused" (B5).
M5  Lead-scheduled: byte-stability campaign (B3) and recovery measurement
    (B4).

## 5. Non-goals (explicitly out)

Porting the Python evaluator to C++; lowering through SEQUENTIAL logic;
any change to binding-transport semantics or to the premise machinery;
new proof engines beyond cvc5/in-process for the obligation; multi-hop
cumulative certificates; incremental `--prove` and parallel scheduling
(separate queue items); the proprietary 76-row lowering table.

## 6. Risks the implementer must report on, not solve silently

Python/C++ process boundary (exit codes, stderr capture, venv discovery);
pyslang/cvc5 availability on other machines (document, fail closed);
label collisions between lowered and authored intents (namespace lowered
labels with a prefix; test it); determinism of manifest output (sort keys).

## 7. Definition of done

All acceptance items A1-A5, B1-B2, B4-B5 green with verbatim test output in
the report; B3 scheduled; `docs/report.md` ledger entry written by the lead;
Papers `engineer.md` updated to describe the integrated tool and the seam
as implemented.
