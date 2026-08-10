# PLAN-4 — sby escalation pass (pre-freeze)

Ruled by Leiqi 2026-08-07 night. Self-contained task book; the executor
needs nothing from the session that produced it.

## Why (evidence, one paragraph)

Stock SymbiYosys + boolector DECIDED two properties our engine left
unanswered at the whole-chip instance: it refuted
`rvvcore_reset_no_inst_accept` (124 s end-to-end, 8 s solve) and PROVED
`rvvcore_reset_no_async_writeback` by temporal induction (~3-inductive:
`design.v:1164` is one async-reset-cleared flop; depth 5 ⇒ 20 s solve,
3.8 GB; sby prints "Temporal induction successful"). Our in-process
attempts pay a per-attempt whole-chip formula-construction floor
(~110 s measured) that exceeds the 60 s + 30 s budgets before solving
starts. Depth is NOT the wall (BMC K=1..16 all bounded-clean at the
chip, floor-dominated). A row must not ship as `unknown` while an OSS
baseline returns a proof.

## Scope (fixed list, nothing else)

> **AMENDED 2026-08-10 (Leiqi), and the amendment lives in the tool.** The
> scope below excluded a landing on the whole-design instance when the same
> property also lands deeper — the in-process pass records those `unknown (not
> attempted: whole-design instance; monolithic proof is out of scope)`. They
> are now candidates too: the deep landings are proved by us, and the
> chip-level one is exactly where an external monolithic engine is the
> interesting comparison. In-process behaviour is unchanged — no monolithic
> proof is ever attempted there — and every safety property of the escalation
> path is unchanged as well (translator whitelist fail-closed, identical
> premise set, reset gadget, `all-premises-hold` audit before the word
> `refuted`, dotted-name refusal, liveness refusal). The outcome of each such
> cell is recorded with its reason and counted apart in the run summary
> (`sby escalation, whole-design landings: …`).
>
> The same ruling gave an ASSUMED landing its own status word, `assume-only`
> (it used to be `unknown`), which keeps it out of the undecided column and,
> for free, out of this pass: eligibility rule 1 reads `unknown` and nothing
> else.

The properties whose ONLY assert landing is the whole-design instance,
plus the module-level timeout club: coral ~10 sole-landing + backend 9
timeouts; PLENA 92 sole-landing + hbm 36 memcap + instr_mem 4; tiny-tpu
whole-chip sole landing + its 6 module timeouts. Read the exact lists
from each `log/<bench>/verdicts.json` (status unknown with detail
timeout/memory/sole-landing-attempted) at execution time. PLENA caveat:
yosys `formalff -hierarchy` SIGABRTs on the PLENA netlist (drop
`-hierarchy` — workaround verified) and `write_smt2` dies on a
combinational loop in `data_flow_control$plena.data_flow_init`
(R14's self-feeding mux). Expect PLENA rows to report BLOCKED with that
reason unless btor2/aiger routes dodge it — try `write_btor` +
btormc/pono briefly; if blocked, record honestly per row.

## Form: scripted external pass, veval core untouched

A script (scripts/sby_escalate.py, new) that for each listed
(property, instance):
1. Regenerates the instance's product via `veval transport` into a
   scratch dir (products carry all same-instance Tier-1 assumes as real
   SVA; sby honours `assume property` natively).
2. Adds the reset-contract initial premise as the VERIFIED gadget
   (products do not carry it textually):
   ```verilog
   logic veval_started; initial veval_started = 1'b0;
   always @(posedge clk) veval_started <= 1'b1;
   cf_reset_at_time_zero: assume property (@(posedge clk) veval_started || !rstn);
   ```
   (polarity per benchmark: tiny-tpu is active-HIGH `rst` → `... || rst`).
   Derived premises (clamps/tie-offs) from the product's `premise:`
   lines are added as SVA assumes likewise — the premise set must equal
   the in-process run's, else it answers a different question (M-09
   lesson; state the premise list in the result record).
3. Runs sby (OSS CAD Suite at ~/.local/oss-cad-suite/bin; engines
   `smtbmc boolector`): `mode prove` depth 5 first (cheap induction),
   escalate depth 10/25 and `mode bmc` 25 on failure to close; per-cell
   caps 600 s / 32 GB.
4. Verdict mapping, engine-tagged, into a SEPARATE ledger
   `log/<bench>/sby_escalation.json` (never overwriting verdicts.json):
   proved-by-induction / bounded-clean-to-K / refuted(+VCD path) /
   timeout / blocked(reason). Refutations: audit the VCD against the
   premise set (a premise false on the trace ⇒ verdict withheld,
   recorded DROPPED-PREMISE — mirror the in-process guard's rule).
5. A merge report: for each row, in-process verdict vs sby verdict,
   agreement/conflict. CONFLICT (e.g. our refuted vs sby proved) is a
   stop-and-investigate, never auto-resolved.

## Bookkeeping rules

- Engine column mandatory on every escalation verdict; chip tables cite
  them as a separate disclosed engine, never merged silently into the
  in-process counts.
- Pre-register before running (report.md §四 style): expected — coral
  async_writeback proved (evidence above); the other sole-landings
  unknown-in-advance; PLENA rows likely blocked by the yosys crash/loop.
- Fairness note for the paper: this is a flow-level engine addition;
  encoding differs from in-process (three-axis disclosure: encoding /
  algorithm / solver).

## Acceptance

Blind dev + independent review as usual (unit-scale first: run the
script on the two already-decided coral properties and reproduce
refuted/proved before touching the full list). Full-list execution is
part of the final freeze batch, serial, after the spec batch lands.

## Queue links

Post-deadline follow-up (separate): single-encoding multi-engine —
export the spliced transition system (monitor + premises + invar) as
btor2/AIGER so every engine answers the byte-identical formula.

## Amendment (Leiqi, 2026-08-07 night): the batch baseline

Per-property front-end tax is NOT inherent to the monolithic flow —
batching asserts amortizes it. So PLAN-4 gains one mandatory cell: a
BATCH baseline on coral — all chip-top properties in ONE sby wrapper,
one run; measure end-to-end wall, peak RSS, and the failure-peeling
count (each refuted property must be removed and the batch rerun until
induction/bmc closes; count the rounds — with our 12 known refutations
this is the honest cost of batch mode). PLENA batch expected blocked at
model build (record). The paper's efficiency claim is restated on:
scale-feasibility, failure-peeling, and artifact value (per-module
specs/environments/local counterexamples), NOT a naive per-property tax
multiplication.
