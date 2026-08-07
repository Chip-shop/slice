# triage_coral_r2 — consolidated proposal for ruling

**Status: PROPOSED, awaiting Leiqi's ruling.** This file consolidates
`triage_coral_r1.md` (2026-08-06 investigation) with the post-fix
re-decision (`report.md` §二十四/§二十五) so the ruling can be made from one
document. Nothing here is new evidence; every claim cites its source.

## Proposed partition (supersedes r1's 11/1/0/0)

| verdict | count | change vs r1 |
|---|---:|---|
| GENUINE | **12** | +1: `capacity_within_interface` promoted from ARTIFACT |
| ARTIFACT | 0 | the artifact's cause was a tool defect, found and fixed (§二十四) |
| SPEC-ERROR | 0 | — |
| UNDECIDED | 0 | — |

## Root causes: C1–C5 (12 properties; one dual attribution)

| # | mechanism | props | evidence anchor |
|---|---|---:|---|
| C1 | trap logic reads `vill` only; `vstart` gates nothing (`RvvFrontEnd.sv:356-357`; backend trap input tied 0, `RvvCore.sv:231-235`) | 9 | r1 §1.4-1.12; nine live traces |
| C2 | vill path zeroes `vl` alone (`RvvFrontEnd.sv:240-242`) | 1* | r1 §1.2; CF-3 counterfactual witness |
| C3 | `lmul_orig` has no reset arm (`design.v:3687`) | 1* | r1 §1.2; live trace (`30'h20000004`) |
| C4 | `inst_ready` is reset-blind comb logic; instruction claimed then dropped (`RvvFrontEnd.sv:107-111`) | 1 | r1 §1.3; verdict rests on CF-2 (held-in-reset witness) |
| C5 | unguarded 4-bit capacity subtraction underflows (`RvvFrontEnd.sv:101-103`) | 1 | §二十五: live trace, clamp premise fed, in-clamp inputs 0/8/4/2/6 → output 14 |

\* C2 and C3 are two independent mechanisms refuting one property
(`published_vill_zeroes_vtype`): dual attribution, so 5 root causes / 12
properties, and per E5 the vstart family is ONE finding reported by nine
properties.

## C5's history, stated plainly (the honest paragraph for the paper)

The first counterexample used `queue_capacity_i = 9`, impossible in the
chip (the parent clamps to ≤8). That was an artifact of a tool defect: the
clamp recognizer compared the two sides of the clamp at different
resolution depths and refused the real netlist's rendering (§二十四, fixed,
independently reviewed, regression corpus with the netlist's provenance).
With the clamp premise fed, the property still refutes — by the real
mechanism, a borrow-unguarded 4-bit subtraction. Chip-level reachability
remains honestly open: at the whole-RvvCore boundary the property is
bounded-clean to depth 8 (bounded, not proved); whether the backend can
raise `valid_inst_count_q` above `queue_capacity_i` is a stated open
question.

## Rulings requested

1. **Accept the partition 12/0/0/0 and root causes C1–C5?**
2. **C4 exhibit wording**: the archived trace is a weak frame (reset
   released at the consequent cycle); recommendation is to cite CF-2 (a
   held-in-reset witness under identical premises) in the paper, and
   optionally re-run that one entry for a matching archived trace at the
   freeze. Also: whether the `|=>` form's one-cycle-past-reset reach needs
   a wording note (no weakening; per E5).
3. **External confirmation path**: coral is public; issue drafts can be
   prepared from C1–C5 with the traces as reproduction recipes. Timing of
   any filing is Leiqi's call; drafting can start on his word.

## Cross-references

- Investigation: `docs/triage_coral_r1.md` (calibration, per-property
  decode, 8 pre-registered counterfactuals, all confirmed).
- Tool defect and fix: `docs/report.md` §二十四 (commit `4cf4fd3`).
- Post-fix re-decision: `docs/report.md` §二十五 (pre-registered 4/4 hit;
  statuses byte-stable vs the pre-fix run; 12/12 traces; discharge report
  19/19 unconditional).
- Personal verification guide: Papers
  `MyPapers/2027_ASPLOS/reports/coral_bug.md`.
