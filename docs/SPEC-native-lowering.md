# SPEC — Native semantic lowering in veval (C++ in `src/`, fused with transport)

Status: RULED by Leiqi, 2026-08-23. Authored by postdoc-2 for an implementing
agent. Self-contained: supersedes the lowering parts (§3) of
`SPEC-unified-consflow.md`; that document's Deliverable A (native by-verdict
result writer) is DONE and stays authoritative for the result layout.
Build spec, not a sketch: each section says what to build, what must not
change, and how acceptance is checked. English in code, comments, and
generated artifacts; nothing in Chinese.

Read first: `Agent.md`, `docs/PLAN.md` (laws), `docs/report.md` §三十六
(what the interim Python seam built and proved), the current
`src/transport/`, `src/frontend/`, `src/automaton/`, and the vendored Python
oracle under `lower/` (read it to learn the behaviour; you are NOT porting
it file by file).

---

## 0. One paragraph

Transport today moves a property across module boundaries only along exact
port bindings and marks the route BLOCKED when a needed net is computed by
logic inside a module. This spec adds a second edge kind, **through-logic
lowering**: inside a module, the property's predicate over the input-side
nets x is replaced by a predicate over the output-side nets y using the
module's own combinational computation y = D(x); the edge exists only after
the obligation S(x,e) ∧ y = D(x) ⇒ T(y,e) is PROVED. The engine is written
in C++ under `src/lower/`, operates on veval's own elaborated IR (no second
parser, no Python at run time), and the vendored Python tree `lower/`
serves only as a behavioural oracle until parity, then is deleted.

## 1. Laws (inherited, non-negotiable)

L1 No fabrication; fail closed — every refusal carries a recorded reason.
L2 Frozen ledgers `log/{coral-npu,PLENA_full,tiny-tpu}/` read-only; new
   outputs additive. Tests check their mtimes.
L3 Binding-transport semantics, round-trip checks, premise audits, premise
   tiers, `assume-only`/`unsupported` non-verdicts, liveness refusal:
   UNCHANGED. A lowered predicate is subject to all of them downstream.
L4 Unit-scale tests only; no campaigns without the lead's go. All suites
   stay green (ctest, reason/product/concat/liveness/obligation/relabel/
   abort/sby/premise_validation/lowering checks). Known answers are never
   edited to fit; schema changes fold old→new inside the test.
L5 English only. L6 The agent reports; the lead commits.

## 2. The fused model (what an edge is)

| kind | step | basis | record |
|---|---|---|---|
| `binding` | rename along `child_port == parent_net` | netlist equality + round-trip | transport.json (today) |
| `constant` / `slice` | as today | as today | as today |
| **`lowered`** | replace S(x,e) by T(y,e) through y = D(x) inside module M | obligation PROVED by an engine first | lowering record (§5) linked from transport.json |

Ownership is unchanged by lowering: whoever drives y owes the assert on T;
consumers of y receive T as an assume; discharge and tiers apply as usual.

## 3. Selection policy (when a lowered edge may be attempted)

All of: (a) the binding route is blocked at module M because a needed net
y is driven by logic inside M; (b) the driving cone of y within M is purely
combinational (any register, latch, or memory between x and y ⇒ refuse
`sequential cone`); (c) cone size ≤ cap (default 2,000 cells,
`--lower-cone-cap N`); (d) S references only nets in x plus environment
atoms (otherwise `partial`); (e) the obligation proves within budget
(default 60 s, `--lower-timeout S`; memory cap inherited from `--prove-memory`).
Any failure ⇒ the route stays blocked with `blocked: lowering failed — <why>`
and a record (§5) with `status != full`. Nothing is carried on an
`unchecked` or `refuted` obligation.

## 4. Native architecture (`src/lower/`)

4.1 **Cone extraction** — `ConeExtractor`: from the elaborated netlist
    (veval's slang-based frontend — reuse it, no new parser), given (M, y),
    return the combinational driving cone: cells, inputs x, and the
    sequential-boundary check. Deterministic ordering.
4.2 **Symbolic evaluation** — `ConeEvaluator`: evaluate the cone on veval's
    word-level expression trees (the atom language of `src/automaton/`),
    yielding y = D(x) as bit-precise expressions; derive forward mappings
    (which x bits feed which y bits) and, where D restricted to the
    referenced bits is invertible (case-split or bijective slices), reverse
    mappings. Record invertibility per y-bit range.
4.3 **Constraint translation** — `Translator`: T(y,e) := S with x-atoms
    rewritten through reverse mappings; where no sound rewrite exists,
    either a sound STRENGTHENING (record it) or `partial`. Never weaken.
4.4 **Obligation discharge** — `ObligationChecker`: emit
    S ∧ (y = D(x)) ⇒ T as QF_BV; primary engine cvc5 (C++ API if linked at
    build time; else the cvc5 binary on the emitted `.smt2` — both yield
    the same record); secondary cross-check with the in-process engine on a
    combinational model when `--lower-crosscheck` is set; disagreement is an
    ALARM (refuse the edge, record both), never a tie-break.
4.5 **Writer** — the same code path that writes transport.json writes
    `log/<bench>/lowering.json` and the lowered-edge entries; no separate
    post-processor.
4.6 **CLI** — `--lower` (opt-in; default off so frozen numbers are
    byte-stable), `--lower-cone-cap`, `--lower-timeout`,
    `--lower-crosscheck`; `veval lower --top MODULE decoder.sv
    --constraints file` for the standalone decoder-only mode (Trainium-style
    use); `veval explain <property>` prints the full edge chain (must show
    each lowered edge with its record id, engine, time, verdict).

## 5. The lowering record (schema `consflow-lowering/2`, unchanged from the seam)

```
{ "id": "low:<n>", "module": "<type>", "instance": "<path>|null",
  "x": [nets], "y": [nets],
  "cone": {"cells": n, "sha256": "…", "kind": "combinational"},
  "source_text": "S verbatim", "target_text": "T as emitted",
  "mapping": [{"src_bits":[hi,lo],"tgt_bits":[hi,lo],"kind":"forward|reverse",
               "invertible": true|false}],
  "strengthened": [ "…" ] | [],
  "obligation": {"engine":"cvc5|in-process","status":"proved|refuted|unchecked",
                 "time_s": …, "witness": "<path>|null"},
  "status": "full|partial|failed", "reason": "…" }
```
Sorted keys, deterministic ids (hash of module+y+source_text), so two runs
produce byte-identical files.

## 6. Provenance surfaces

verdicts.json entries and by-verdict files gain `route:` (the edge chain,
e.g. `binding → lowered(low:17 @ u_decode, cvc5 proved 0.4 s) → binding`)
and `lowered: yes|no`; a lowered landing inherits its source's
evidence-origin type (no new tier). Console summary line:
`lowering: C candidates -- F full (obligations proved), P partial, X failed
(top reasons: …); L previously blocked landings now reachable`.

## 7. Tests and acceptance

T1 `test/tools/lowering_unit.sv` + `lowering_check.py` (exists for the
   seam; re-target to the native engine): decoder module + consumer in a
   wrapper; property authored over the decoder's inputs; expected: binding
   blocked → lowered edge → obligation proved → consumer landing PROVED with
   `route:` shown. Negative controls: sequential cone refused; injected
   FALSE TARGET predicate ⇒ obligation refuted, route stays blocked (a false
   source antecedent would be vacuous — do not use it as the control);
   over-cap cone refused; `--lower` absent ⇒ byte-identical transport to
   today.
T2 Parity with the Python oracle: `lowering_parity_check.py` runs the
   public demo (2 constraints) and the self-authored set (9) through both
   engines; PASS = identical obligation verdicts and mapping tables, target
   texts equal modulo whitespace, no native-only refusals.
T3 Determinism: two runs of `veval lower` on the demo ⇒ identical
   lowering.json bytes.
T4 `veval explain` output pinned for one lowered and one authored property.
T5 Frozen ledgers untouched (mtime + sha256) by every test.
T6 Full suite green; cvc5 absence ⇒ obligations `unchecked`, edges refused,
   and the test for that path passes (fail-closed).
Acceptance = T1-T6 green; then §8 retirement.

## 8. Retirement of the Python oracle

On T2 parity: delete `lower/` entirely (its non-public `lib/` inputs were
never committed and leave with it); move the public demo assets to
`test/corpora/lowering/`; remove `make lower-setup`; the interim report in
`docs/report.md` §三十六 stays as history. `veval lower` and `--lower`
must already be wired to the native engine before deletion.

## 9. Milestones (serial; report after each)

N1 `src/lower/` skeleton: ConeExtractor + ConeEvaluator on the unit corpus;
   mappings printed; no discharge yet. Tests for extraction/evaluation.
N2 Translator + ObligationChecker (cvc5 path, QF_BV emission) ⇒ T1 green
   with all negative controls.
N3 Writer + provenance + `veval explain` + CLI flags ⇒ T3, T4, T6 green.
N4 Parity (T2) ⇒ retire Python (§8). Suite green.
N5 Lead-scheduled campaigns: byte-stability of the three frozen benchmarks
   with `--lower` off; recovery measurement with `--lower` on into a NEW
   ledger dir (report recovered routes / verdicts / failure reasons).

## 10. Non-goals

Lowering through sequential logic; changing binding semantics or the
premise machinery; new engines beyond cvc5/in-process; multi-hop cumulative
certificates; incremental `--prove` / parallel scheduling (separate queue);
the proprietary 76-row lowering table.

## 11. Risks to report, not to solve silently

cvc5 availability and linking; invertibility coverage (how often reverse
mappings exist on real decoders — measure on the unit corpus and the demo);
cone-cap tuning; expression-tree blow-up on wide datapaths; determinism of
record ids across platforms.
