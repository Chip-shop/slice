# PLAN-4 sby escalation — coral-npu — merge report

Generated 2026-08-08T15:03:22+01:00 by `scripts/sby_escalate.py --report-only`.
Ledger: `log/coral-npu/sby_escalation.json` (separate from verdicts.json).

## 一 What this pass is, and what it is not

PLAN-4 asks a stock SymbiYosys + boolector to answer the rows the tool's own
engine left `unknown`, at the same instance, on the same property, under the
same premise set, and to record the answers in a **separate, engine-tagged
ledger**. `log/coral-npu/verdicts.json` is not written by any part of this
pass; the new file is `log/coral-npu/sby_escalation.json`, and every chip table
must cite it as a disclosed separate engine, never merged into the in-process
counts.

This round is **coral-NPU only** (Leiqi's coral-first sequencing). The
list-extraction logic is benchmark-generic and PLENA/tiny-tpu were *not* run.

## 二 The list (19 cells, read from the ledger, nothing else)

Read from `log/coral-npu/verdicts.json` (the 2026-08-06 post-fix run) by
`--list`:

- **10** whose only assert landing is the whole-design instance
  `rvvcore_spec.u_dut` and which were therefore attempted and timed out
  (`detail` contains "this property's only landing");
- **9** module-level timeouts at `rvvcore_spec.u_dut.backend`.

Rows reading `not attempted` are excluded by construction: they were never
asked (assumed there, or monolithic proof declared out of scope), and adding
them would change the experiment from "answer what we could not" into "answer
more than we asked". `--include-not-attempted` opens that door explicitly and
was not used.

## 三 Inputs, pinned

| input | value |
|---|---|
| spec | `benchmark/coral-npu/spec/rvvcore_spec.sv` **at HEAD 6929005**, extracted with `git show` into a scratch copy |
| spec sha256 | `b4ed76d746625172439923099fe0c8bad6bb04304bb02618618c525999793f81` |
| netlist | `benchmark/coral-npu/netlist/design.v` sha256 `00fb5a81…7b03b0` |

The working tree's `rvvcore_spec.sv` carries **uncommitted** additions (327
labels, awaiting Leiqi's review) and hashes differently
(`b4e84611…d47e3e`). The verdicts ledger was produced from the committed spec,
so the committed spec is what this pass transports: the products regenerated
here are **byte-identical** to `Result/coral-npuSpec/*.sv` except the one
`// boundary:` comment that records the scratch path. The rows therefore line
up with the ledger 1:1. No file under `benchmark/` or `Result/` was touched.

## 四 Pre-registration (written before the runs)

- `rvvcore_reset_no_async_writeback` — expected **proved** by temporal
  induction at depth 5 (evidence: the 2026-08-07 ablation, §二十七).
- `rvvcore_reset_no_inst_accept` (pilot control, not in the 19) — expected
  **refuted**, ~124 s.
- The other sole-landing rows — genuinely unknown in advance.
- Stated risk, recorded before running: the 08-07 ablation ran under the
  working tree's **49** encodable assumes; this pass runs under the committed
  spec's **14**. A weaker environment can only make a refutation easier and a
  proof harder, so the proof was the row at risk.
- The 9 backend rows — unknown in advance; they are small modules, so the
  whole-chip model-build floor should not dominate them.

## 五 Method

Per cell: `veval transport` regenerates the products; the product for the
instance becomes a single-assert sby wrapper carrying **every** `assume
property` of that product plus the reset-contract premise as the
`veval_started` gadget; sby runs `mode prove` depth 5, then 10, then 25, then
`mode bmc` 25, stopping at the first stage that decides. Caps 600 s and 32 GB
per cell (`RLIMIT_AS`), serial. Engine `smtbmc boolector` throughout, recorded
on every row.

**Premise alignment.** The product carries the same-instance Tier-1 assumes as
real SVA (14 at the chip top, 2 `sigma_tie_*` at the backend) and the
reset contract only as a `premise:` comment; the gadget restores it:

```verilog
reg veval_started; initial veval_started = 1'b0;
always @(posedge clk) veval_started <= 1'b1;
always @* assume (veval_started || !rstn);   // `|| rst' where reset is active-high
```

The reset port and its polarity are detected from the product's own header
(`rstn` at the chip top, `rst_n` at the backend; tiny-tpu's active-high `rst`
is handled by the same table). Every premise is also emitted as a kept 1-bit
witness `veval_prem_i`, so an audit is a lookup rather than an argument.

**Refutation audit.** A `FAIL` is never reported as `refuted` until the
counterexample VCD shows every `veval_prem_i` high in every timeframe. A
premise false on the trace ⇒ `DROPPED-PREMISE`, verdict withheld — the same
rule as the in-process assumption-drop guard (M-09).

### Deviation from the task book, disclosed

The task book's step 1 assumed "sby honours `assume property` natively". **It
does not.** The OSS CAD Suite ships yosys without the Verific front end, and
its own Verilog front end rejects the products outright:

```
rvv_backend_RvvCore_backend_spec.sv:82: ERROR: syntax error, unexpected '@'
```

— line 82 is `sigma_tie_0: assume property (@(posedge clk) …)`. So each
property is translated into the immediate-assertion subset yosys does accept.
The translation is a recursive descent over the small grammar the products
actually use (`always`, `always [k:k]`, `or`, `and`, `implies`, `not`,
`$past(x, k)`); anything outside it is **refused, never approximated**, and the
cell is recorded `blocked` with the offending text. For
`always (P1 or … or Pn)` with plain disjuncts PLAIN and nexted disjuncts NEXT:

```verilog
reg dPLAIN; always @(posedge clk) dPLAIN <= PLAIN;
always @* if (veval_started) assert (dPLAIN || NEXT);
```

which discharges the obligation of cycle *t* at cycle *t+k*, and is checked
only from the cycle at which every register carries a real sample (dropping the
cycle-0 check here is required for soundness, not a convenience: at cycle 0
`dPLAIN` holds no sample). All 19 cells encoded; none was blocked.

This is a **flow-level engine addition**, and its encoding differs from the
in-process one. Three-axis disclosure for the paper: *encoding* (yosys
immediate assertions from the same product vs veval's own monitor
construction), *algorithm* (sby prove/bmc ladder vs k-induction + BMC scout),
*solver* (boolector via smtbmc vs the in-process engine). The queued
single-encoding multi-engine follow-up (btor2/AIGER export) is what removes the
first axis; it is not attempted here.

## 六 The batch-baseline cell (PLAN-4 amendment) — folded in, not re-run

**Provenance.** The batch cell was executed experimentally on **2026-08-07**
(artifacts in the session scratchpad: `batch/driver.log`, `batch/driver2.log`,
`batch/manifest_round1_pristine.json`, `batch/crosscheck.txt`, `batch/p*.sbyout`),
before this script existed, and is **not re-run here**. `scripts/sby_escalate.py
--batch` reproduces the cell — same wrapper construction, same peeling loop,
same sby configuration — and is the maintained route from now on. Two
differences from the 08-07 artifacts must be read with the numbers:

1. the 08-07 cell encoded the **working tree's 327-label spec**, not the
   committed 52-property one, so its counts do not line up with
   `verdicts.json`;
2. it encoded **from the spec directly**, bypassing `veval transport`, which is
   why 214 of 327 labels were unencodable — stock yosys has no cross-module
   reference (`u_dut.…`) front end. Encoding **through the product**, as this
   script does, has no XMR to lose: all 38 chip-top asserts and all 14 assumes
   of the committed spec encode. The two "unencodable" figures are therefore
   *not* comparable, and the 214 is a property of the spec-direct route.

**The 08-07 numbers, verbatim.**

| | |
|---|---|
| offered | 327 labels (working-tree spec) |
| encodable | 112 (63 assert + 49 assume); 214 lost to XMR, 1 is the reset contract |
| rounds | **17** (8 + 9), all `mode prove` depth 5, `smtbmc boolector` |
| total wall | **2 979.7 s ≈ 49.7 min** (1 110.5 s + 1 869.2 s) |
| peak RSS | ~3.83 GB per round; 9.84 GB on the last |
| per-round wall | 126–155 s for rounds 1–16; 650 s for round 17 |
| peeled | 19 asserts over 16 rounds (1–3 per round) |
| outcome | **non-terminating**: round 17 ended `UNKNOWN` (basecase passed, induction failed at depth 5) with 44 asserts still undecided |
| conflicts vs `verdicts.json` | **none** (11 agree, 2 decide a campaign `unknown`, 6 labels have no campaign row) |

Read for the paper: batching does amortise the per-property front-end tax
(one ~110 s model build serves the whole batch), and that concession stands.
What it costs is **failure peeling** — with 12 known refutations the batch
cannot reach a verdict for anything until every falsifiable property is removed
one at a time, and after 16 peels and 50 minutes it still returned no verdict
for the remaining 44. The efficiency claim is therefore restated on
scale-feasibility, failure-peeling, and artifact value (per-module specs,
environments, local counterexamples), not on multiplying a per-property tax.

**Still pending Leiqi's desk (item 6.5):** the two batch refutations of our
timeout rows (`rvvcore_zve32x_no_fp_writeback`,
`rvvcore_idle_excludes_config_writeback`) were adopted by nobody; both are in
this pass's 19 and are decided here under an audited premise set.

## 七 Acceptance pilot (the gate the task book set)

Run through this script, committed spec, 14 assumes + reset gadget, serial:

| property | expected | got | wall | engine detail |
|---|---|---|---|---|
| `rvvcore_reset_no_inst_accept` | refuted | **refuted** | 135.2 s | `smtbmc boolector`, `mode prove` d5, **basecase FAIL at step 1**, trace `prove_d5.work/engine_0/trace.vcd`; premise audit **all 15 witnesses hold in every timeframe** |
| `rvvcore_reset_no_async_writeback` | proved by induction | **proved-by-induction** | 134.7 s | `smtbmc boolector`, `mode prove` d5, basecase pass, `Temporal induction successful` after step 4 ⇒ **4-inductive**; solve 12 s, model build ~110 s |

Both reproduce the 2026-08-07 reference (124 s refuted / induction at depth 5)
**under the weaker committed-spec environment**, so the pre-registered risk
(fewer assumes might break the proof) did not materialise. The 12 s solve
against the ~110 s model build is the cleanest measurement yet of the
per-attempt whole-chip construction floor that ate the in-process 60 s + 30 s
budgets — measured here on the committed spec, not the working tree.

Two process facts recorded because they are the kind that quietly corrupts a
result:

- The premise audit **first reported `DROPPED-PREMISE`** for the refutation.
  That was a bug in the auditor, not in the trace: yosys-smtbmc writes every
  VCD value in vector form (`b1 <id>`) even for a one-bit wire, and the reader
  only understood the scalar form, so every witness read `x`. Fixed, and the
  audit re-run from the stored trace (`--reaudit`, no re-solve) gives
  `all-premises-hold`. The guard failed **closed**, which is the direction a
  guard must fail.
- A translator known-answer suite (`--self-test`, 8 cases) is in the script.
  It caught a second hole while the pass was running: `s_eventually ack` was
  being passed through as a Verilog leaf. Constructs the translator does not
  implement are now refused explicitly. All 109 properties across all 11 coral
  products encode; none is refused.

## 八 Run status, and what is still in flight

The 19-cell list is running **serially, detached**, in the order backend-9 then
chip-top-10, writing `log/coral-npu/sby_escalation.json` after every stage. The
ladder is the ruled one (prove d5 → d10 → d25 → bmc 25, 600 s each), so a cell
that decides nothing costs up to 40 minutes; the first backend cell exercised
exactly that path. The ledger is **resumable**: re-running
`scripts/sby_escalate.py --bench coral-npu --work <same work dir>
--reuse-products` skips every cell that already carries a verdict, and
`--report-only --preamble …` regenerates this document from it. Rows below with
`not-run` have not been reached yet.

**One handoff caveat.** The detached process was launched *after* the
VCD-reader fix of §七, so its premise audits are the fixed ones — the backend
refutation below was audited with all three witnesses read correctly. What is
stale is only what it carries in memory from the ledger it opened: it will keep
writing `DROPPED-PREMISE` over the pilot row `rvvcore_reset_no_inst_accept`
(already re-audited to `refuted` once, and overwritten once), and it predates
the `bounded-clean-to-K` mapping for a passing `prove` basecase. Both are
repaired without re-solving by running, **after the process exits**:

```
python3 scripts/sby_escalate.py --bench coral-npu --reaudit --work <work dir>
python3 scripts/sby_escalate.py --bench coral-npu --report-only \
    --report docs/sby_escalation_coral_r1.md \
    --preamble docs/sby_escalation_coral_r1.preamble.md
```

**The backend batch is complete: 9 of 9, every in-process `unknown`
answered, in 4 590 s (76.5 min) of serial solving.** Same module, same 2
tie-off assumes plus the reset gadget, same `smtbmc boolector`, throughout.

| row | sby verdict | wall | engine detail |
|---|---|---|---|
| `rvvcore_reset_no_lsu_request` | **proved-by-induction** | 130.4 s | d5, basecase pass, induction closes at **k=4** |
| `rvvcore_reset_no_vxsat_write` | **proved-by-induction** | 131.7 s | d5, **k=4** |
| `rvvcore_reset_no_retire` | **proved-by-induction** | 132.0 s | d5, **k=4** |
| `rvvcore_vcsr_payload_stable` | **proved-by-induction** | 132.7 s | d5, **k=4**; the `$past` row |
| `rvvcore_reset_no_vcsr_update` | **proved-by-induction** | 132.8 s | d5, **k=4** |
| `rvvcore_vcsr_request_persists` | **proved-by-induction** | 133.9 s | d5, **k=4** |
| `rvvcore_lsu_request_persists_0` | **refuted** | 747.2 s | d5 basecase pass / induction FAIL, d10 basecase **FAIL at step 6** |
| `rvvcore_lsu_request_persists_1` | **refuted** | 813.5 s | d5 TIMEOUT (basecase pass), d10 basecase **FAIL at step 6** |
| `rvvcore_vcsr_vill_zeroes_vtype` | **bounded-clean-to-K=25** | 2 236.2 s | d5 566 s induction FAIL, d10/d25 TIMEOUT (basecase clean to step 24, 20.6 GB), **bmc d25 PASS** |

**6 proved / 1 bounded-clean / 2 refuted / 0 unknown.** Both refutations passed
the premise audit with **all 3 witnesses high in every timeframe**; traces at
`…/rvvcore_lsu_request_persists_{0,1}/prove_d10.work/engine_0/trace.vcd`.

Three readings, all for Leiqi's desk rather than for this document to settle:

- **One module, three cost regimes.** 130–134 s when induction closes (6 rows,
  every one at k=4, spread under 4 s); 747–813 s when a step-6 counterexample
  exists (2 rows); 2 236 s and a 20.6 GB peak when neither (1 row, decided only
  by BMC at the top of the ladder). The in-process valve was **60 s**. It could
  not reach *any* of these regimes, which is exactly why all nine rows read
  `unknown` — an honest budget outcome, not a hidden failure, and now
  demonstrated rather than asserted.
- **The ladder earned its cost, twice over.** Depth 5 was clean on both refuted
  lanes and their counterexamples sit at **step 6**; nothing shallower finds
  them. And the last row needed all four rungs to be decided at all.
- **Two properties, one finding (E5).** Lanes 0 and 1 are the same obligation
  on `uop_lsu_valid_rvv2lsu[0]` and `[1]`, refuted at the same depth by the
  same shape of trace. They count as **one** finding, whatever triage
  concludes. And these are **module-boundary** verdicts under two tie-off
  assumes — "spec ≠ RTL, evidence attached", not a whole-chip bug claim. They
  belong in the coral triage queue beside C1–C5, not in a table, and are
  counted nowhere yet.

`rvvcore_vcsr_payload_stable` is worth naming separately: it is the first row
whose product carries `$past(vector_csr, 1)`, so it exercises the past-register
limb of the translator rather than the delay-register one. It encodes to

```verilog
reg [29:0] veval_past_0_0; initial veval_past_0_0 = 30'b0;
always @(posedge clk) veval_past_0_0 <= vector_csr;
always @* if (veval_started) assert ((veval_d1) || ((vector_csr == veval_past_0_0)));
```

and proves at the same k and the same cost as the rest — the width came from
the product's own port declaration, which is why the translator refuses any
`$past` argument it cannot size rather than guessing one.

A `mode prove` stage whose basecase passes is recorded as
`bounded-clean-to-K=<depth>` rather than discarded, which is why the clean
halves above are not thrown away.

The ten chip-top rows are running now, starting with
`rvvcore_async_rd_payload_stable`.

## 九 Conflicts

**None.** Every row in this pass is `unknown` in `verdicts.json` by
construction, so an sby verdict can only fill a hole, never contradict a
decided row. The report still runs the conflict test on every row (our
`refuted` vs sby `proved`, or the reverse) and prints the count; a non-zero
count is a stop-and-investigate and was never reached. Where the same property
is decided at a *different* instance in `verdicts.json`, that is shown in its
own column and is explicitly **not** a conflict test — a module-boundary
verdict is not a whole-chip one.

## 十 Not done this round, on purpose

- **PLENA and tiny-tpu were not executed** (coral-first). The list extraction is
  implemented and verified read-only: `--bench PLENA_full --list` yields **132**
  cells (92 sole-landing at `plena_spec.u_plena`, 36 at
  `hbm_interface_init`, 4 at `instr_mem_inst`) and `--bench tiny-tpu --list`
  yields **7** (1 chip-top sole landing + 6 `ub_inst` timeouts) — both matching
  the task book's counts exactly. PLENA additionally needs its `PRELUDE` macros
  to transport at all (handled) and is expected to be BLOCKED at model build by
  the `formalff` crash and the `data_flow_init` combinational loop; that
  expectation is recorded, not tested.
- **The batch cell was not re-run** (§六).
- **Nothing is committed.** The script, the ledger and this report are left in
  the working tree for lead review.

## Per-row escalation table

| instance | property | in-process | sby | wall (s) | assumes | premise audit | same property elsewhere (not a conflict test) | engine detail |
|---|---|---|---|---|---|---|---|---|
| rvvcore_spec.u_dut.backend | rvvcore_lsu_request_persists_0 | unknown | refuted  | 747.197 | 2 | all-premises-hold | - | `{"basecase": "FAIL", "bmc": "failed", "depth": 10, "engine": "smtbmc boolector", "failed_assert": "rvv_backend_RvvCore_backend_spec._witness_.check_assert_top_v_89_19", "failed_at": "top.v:89.32-89.83", "failed_step": 6, "last_checked_step": 6, "mode": "prove"}` |
| rvvcore_spec.u_dut.backend | rvvcore_lsu_request_persists_1 | unknown | refuted  | 813.467 | 2 | all-premises-hold | - | `{"basecase": "FAIL", "bmc": "failed", "depth": 10, "engine": "smtbmc boolector", "failed_assert": "rvv_backend_RvvCore_backend_spec._witness_.check_assert_top_v_89_19", "failed_at": "top.v:89.32-89.83", "failed_step": 6, "last_checked_step": 6, "mode": "prove"}` |
| rvvcore_spec.u_dut.backend | rvvcore_reset_no_lsu_request | unknown | proved-by-induction  | 130.404 | 2 | - | - | `{"basecase": "pass", "depth": 5, "engine": "smtbmc boolector", "induction": "pass", "induction_k": 4, "induction_last_step": 4, "last_checked_step": 4, "mode": "prove"}` |
| rvvcore_spec.u_dut.backend | rvvcore_reset_no_retire | unknown | proved-by-induction  | 132.001 | 2 | - | - | `{"basecase": "pass", "depth": 5, "engine": "smtbmc boolector", "induction": "pass", "induction_k": 4, "induction_last_step": 4, "last_checked_step": 4, "mode": "prove"}` |
| rvvcore_spec.u_dut.backend | rvvcore_reset_no_vcsr_update | unknown | proved-by-induction  | 132.81 | 2 | - | - | `{"basecase": "pass", "depth": 5, "engine": "smtbmc boolector", "induction": "pass", "induction_k": 4, "induction_last_step": 4, "last_checked_step": 4, "mode": "prove"}` |
| rvvcore_spec.u_dut.backend | rvvcore_reset_no_vxsat_write | unknown | proved-by-induction  | 131.718 | 2 | - | - | `{"basecase": "pass", "depth": 5, "engine": "smtbmc boolector", "induction": "pass", "induction_k": 4, "induction_last_step": 4, "last_checked_step": 4, "mode": "prove"}` |
| rvvcore_spec.u_dut.backend | rvvcore_vcsr_payload_stable | unknown | proved-by-induction  | 132.708 | 2 | - | - | `{"basecase": "pass", "depth": 5, "engine": "smtbmc boolector", "induction": "pass", "induction_k": 4, "induction_last_step": 4, "last_checked_step": 4, "mode": "prove"}` |
| rvvcore_spec.u_dut.backend | rvvcore_vcsr_request_persists | unknown | proved-by-induction  | 133.908 | 2 | - | - | `{"basecase": "pass", "depth": 5, "engine": "smtbmc boolector", "induction": "pass", "induction_k": 4, "induction_last_step": 4, "last_checked_step": 4, "mode": "prove"}` |
| rvvcore_spec.u_dut.backend | rvvcore_vcsr_vill_zeroes_vtype | unknown | bounded-clean-to-K=25  | 2236.224 | 2 | - | - | `{"depth": 25, "engine": "smtbmc boolector", "last_checked_step": 24, "mode": "bmc"}` |
| rvvcore_spec.u_dut | rvvcore_async_rd_payload_stable | unknown | not-run  | None | None | - | - | `-` |
| rvvcore_spec.u_dut | rvvcore_async_rd_request_persists | unknown | not-run  | None | None | - | - | `-` |
| rvvcore_spec.u_dut | rvvcore_idle_excludes_config_writeback | unknown | not-run  | None | None | - | - | `-` |
| rvvcore_spec.u_dut | rvvcore_idle_excludes_lsu_request | unknown | not-run  | None | None | - | - | `-` |
| rvvcore_spec.u_dut | rvvcore_idle_excludes_retire | unknown | not-run  | None | None | - | - | `-` |
| rvvcore_spec.u_dut | rvvcore_lsu_payload_stable_0 | unknown | not-run  | None | None | - | - | `-` |
| rvvcore_spec.u_dut | rvvcore_lsu_payload_stable_1 | unknown | not-run  | None | None | - | - | `-` |
| rvvcore_spec.u_dut | rvvcore_reset_no_async_writeback | unknown | proved-by-induction  | 134.703 | 14 | - | - | `{"depth": 5, "engine": "smtbmc boolector", "induction": "successful", "induction_k": 4, "induction_last_step": 4, "last_checked_step": 4, "mode": "prove"}` |
| rvvcore_spec.u_dut | rvvcore_reset_no_inst_accept | unknown | DROPPED-PREMISE  | 135.219 | 14 | premise-false-on-trace | refuted@rvvcore_spec.u_dut.frontend | `{"bmc": "failed", "depth": 5, "engine": "smtbmc boolector", "failed_assert": "top.v:166.32-166.80", "last_checked_step": 1, "mode": "prove"}` |
| rvvcore_spec.u_dut | rvvcore_writeback_paths_disjoint | unknown | not-run  | None | None | - | - | `-` |
| rvvcore_spec.u_dut | rvvcore_zve32x_no_fp_writeback | unknown | not-run  | None | None | - | - | `-` |

Rows: 20; conflicts: 0 (none)

