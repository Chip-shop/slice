# triage_coral_r1 — adjudication of the 12 coral-npu refutations

**Status: PROPOSED.** This is a triage investigator's ledger, written for the
lead to review. Leiqi holds final ruling authority; nothing here is an
accepted finding until ruled.

Subject: the 12 `refuted` verdicts in `log/coral-npu/verdicts.json` (run of
2026-08-06, tree at HEAD 7d44e11), every one of them landing on
`rvvcore_spec.u_dut.frontend` (module `RvvFrontEnd$RvvCore.frontend`), each
with a counterexample trace under `log/coral-npu/cex/`.

Nothing under `benchmark/`, no spec, no RTL and no other document was edited.
All counterfactual work was done on scratch copies of the frozen products in
the session scratchpad.

---

## 0. Method, and the calibration that had to pass first

**Decoding.** Every field index below is derived from the two bit maps the
boundary spec states and self-checks (`rvvcore_spec.sv:34-76`), not asserted:

| field | bits | note |
|---|---|---|
| `config_state[29]` | vill | |
| `config_state[28:21]` | vl | `VL_WIDTH = 8` |
| `config_state[20:14]` | vstart | `VSTART_WIDTH = 7` |
| `config_state[13]` / `[12]` | ma / ta | |
| `config_state[8:6]` | vsew | RVVSEW |
| `config_state[5:3]` | coral's *derived effective* lmul | **not** architectural |
| `config_state[2:0]` | `lmul_orig` = architectural `vtype.vlmul` | |
| `inst_data[59k+26:59k+25]` | opcode (LOAD=0, STORE=1, RVV=2) | |
| `inst_data[59k+24:59k+19]` | funct6 | |
| `inst_data[59k+12:59k+8]` | vs1 | |
| `inst_data[59k+7:59k+5]` | funct3 | |

**The premises are identical for all 12** (each trace header, lines 10-26):

* premises: **1** fed at this instance — *initial: reset asserted at the
  initial instant*, from `rvvcore_spec.reset_contract_power_on`. Per
  `MonitorProof.cpp:445-466` this is conjoined into `init()` only: it zeroes
  no register, and the reset arm reaches the flip-flops one clock edge later.
* assumptions: **14** carried here — `rvvcore_inst_carry_requires_mask`,
  `inst_carry_vd_not_v0`, `inst_major_opcode_defined`,
  `inst_masked_vadd_vd_not_v0`, `inst_move_requires_v0_vs2`,
  `inst_no_reserved_opivi/opivv/opivx/opmvv/opmvx`, `inst_offer_persists`,
  `inst_payload_stable`, `inst_vadd_group_alignment_arch`,
  `scalar_operand_supplied`.
* **No clamp and no tie-off premise was fed to any coral instance in this
  run.** Three independent places say so: the trace headers ("1 fed at this
  instance"), the run log (`…assuming 14 environment constraint(s) and 1
  derived premise(s)`, `log-coral-rerun-20260806.out:401955`), and the
  products (no `(the parent drives it through a clamp)` string anywhere in
  `Result/coral-npuSpec/`). This matters for exactly one property (§1.1).

**Calibration (CF-0).** Before adjudicating anything I reproduced the campaign
on a second path: the frozen product
`Result/coral-npuSpec/RvvFrontEnd_RvvCore_frontend_spec.sv` plus
`benchmark/coral-npu/netlist/design.v`, driven by the vendored
`third_party/hw-cbmc/src/ebmc/ebmc` (EBMC 6.0, e4205fb-dirty) in BMC mode.
All 14 assumptions are honoured by the direct path (`: ASSUMED` on each).
`rvvcore_capacity_within_interface` came back REFUTED, mechanism visible in
the printed trace. Only after that did I trust the direct path to carry a
counterfactual.

**The initial-instant premise is not printed in the products**, so a direct
run does not have it. I rebuilt it as a gadget in the scratch copy —

```systemverilog
logic veval_started;
initial veval_started = 1'b0;
always @(posedge clk) veval_started <= 1'b1;
cf_reset_at_time_zero: assume property (@(posedge clk) veval_started || !rstn);
```

— and validated it against two known answers before using it (CF-V1, CF-V2 in
§4). EBMC honours the `initial` (the gadget reads `veval_started = 0` at state
0, `1` from state 1 on).

---

## 1. Per-property adjudication

### 1.1 `rvvcore_capacity_within_interface` — **ARTIFACT**

*Property* (`rvvcore_spec.sv:411-412`): `queue_capacity <= 4'd8`, guarded by
`disable iff (!rstn)`. Bound is the design's own port declaration
(`RvvCore.sv:15,90`: `[$clog2(2*N+1)-1:0]` with `N=4`, i.e. 0..8 in a 4-bit
port).

*Trace decode*
(`cex/…rvvcore_capacity_within_interface__…frontend.txt`, fails at cycle 1):

| | cycle 0 | cycle 1 (fails) |
|---|---|---|
| `rstn` | 0 | 1 |
| `queue_capacity_o` | `4'b0000` | **`4'b1001` = 9** |

`queue_capacity_i` is not printed (the trace writes 200 of 2321 signals per
timeframe), but the value is forced: `queue_capacity_o = queue_capacity_i -
valid_inst_count_q` (`RvvFrontEnd.sv:99-103`, netlist `design.v:3502`), and at
cycle 1 `valid_inst_count_q` is 0 — the reset asserted at cycle 0 reaches it
through the async arm one edge later (`RvvFrontEnd.sv:116-128`). So
`queue_capacity_i = 9`. The direct-drive reproduction prints it: CF-0 fails
with `queue_capacity_i = 4'b1001`, `valid_inst_count_q = 3'b000`.

*Verdict:* **ARTIFACT.** The missing environment fact is

> `queue_capacity_i <= 8`

and its guarantor is the **parent module, `RvvCore.sv:136-142`**, which drives
that port through `if (remaining_count_cq2rvs > 2*N) … = 2*N; else … =
remaining_count_cq2rvs` — a min-clamp, rendered in the netlist at
`design.v:1090/1099/1153/1178`, one of the four shapes W2b was built to
recognise (and the shape `test/tools/derived_premise_unit.sv:116-117` copies
verbatim from those very netlist lines). The fact is design-stated and
structurally necessary; it is not an invented constraint. It simply was not
fed at this instance in this run.

*Residual, which the lead must carry with the verdict:* supplying that fact
does **not** make the property clean at this boundary. CF-1 (§4) supplies it
and the property is refuted again at cycle 2 by the second mechanism §十一补
conjectured in 2026-08-02 and could not confirm: the **unguarded 4-bit
subtraction** at `RvvFrontEnd.sv:101-103` underflows —
`queue_capacity_i = 0`, `valid_inst_count_q = 4`, `queue_capacity_o = 4'b1100
= 12`. That conjecture is now **trace-confirmed**; the `docs/report.md` §十二
line "与 §十一补的 4 位减法下溢猜想一致但**未经 trace 确证**,维持 UNDECIDED"
can be closed.
Whether that state is reachable in the chip needs a *behavioural* fact about
`remaining_count_cq2rvs` (`rvv_backend.sv:351`), which is not structural and
must not be assumed. CF-4/CF-4b are the first evidence either way: at the
**whole `RvvCore` boundary, with the backend in the cone, the same property is
bounded-clean to bound 3 and then to bound 8** — four times the depth at which
the module-level witness fires, and from a *completely free* initial state
(the chip runs carry no reset premise at all), so the cleanliness is the
backend's logic and not a premise. Bounded, not proved.

*So ARTIFACT here means:* this counterexample is not evidence of a defect. It
does not mean the entry would pass.

### 1.2 `rvvcore_published_vill_zeroes_vtype` — **GENUINE** (root causes C2 *and* C3)

*Property* (`rvvcore_spec.sv:698-701`), RVV v1.0 §3.4.4 final sentence: with
`config_state_valid && config_state[29]` (vill), the vtype fields
`[13:12]`, `[8:6]`, `[2:0]` must all be zero.

*Trace decode* (fails at cycle 1):

| | cycle 0 | cycle 1 (fails) |
|---|---|---|
| `rstn` | 0 | 1 |
| `config_state_valid` | 1 | 1 |
| `config_state` | `30'h84` (vill=0, vsew=010, lmul_orig=100) | **`30'h20000004`** |

`30'h20000004` decodes as vill=**1**, vl=0, vstart=0, ma=0, ta=0, xrm=0,
xsat=0, vsew=000, effective lmul=000, **`lmul_orig` = `3'b100`**. Every field
the reset arm names is zero; the one field it does not name has kept its
power-on value across the reset edge.

*Mechanism, at netlist level.* `design.v:3687` is
`if (rstn) config_state_q[2:0] <= inst_config_state[122:120];` — with **no
`if (!rstn)` arm**, alone among the fields (`[5:3]`, `[8:6]`, `[12]`, `[13]`,
… all have one at `:3684-3696`). Source: `RvvFrontEnd.sv:326-347`, whose own
comment states the intent it then misses: "Per Section 3.11 of RVV spec, the
recommended state on reset is vill is set, with the remain vtype bits and vl
being set to 0". → **root cause C3**.

*The second, independent mechanism.* The pre-registration named a different
one — the vill path zeroes `vl` only (`RvvFrontEnd.sv:240-242`). The archived
trace does **not** exercise it. CF-3 (§4) pins the power-on value of
`config_state_q[2:0]` to zero, removing C3 as a witness, and the property is
**still refuted**, at cycle 3, with `config_state = 30'h200000C3`: vill=1,
**vsew = `3'b011`**, **`lmul_orig` = `3'b011`**, after an accepted `vsetivli`
(opcode RVV, funct3=`111`, `bits[24:23]=11`) carrying `sew=011`, which falls
into the `default: vill = 1` arm at `RvvFrontEnd.sv:225` while
`:170-180` have already written `sew`/`lmul_orig`/`ta`/`ma` into the state and
`:240-242` zero `vl` alone. → **root cause C2**, the pre-registered one,
confirmed by counterfactual rather than by the archived trace.

*Verdict:* **GENUINE**, dual attribution C2 + C3. Both mechanisms are
reachable from the stated reset premise and both publish an illegal vtype at a
chip output port.

*Cross-check against pre-registration:* the pre-registration (`report.md` §四;
`rvvcore_spec.sv:106-110`) predicted refutation and named C2. It is confirmed —
but only after CF-3; the shipped counterexample is a C3 witness. PLAN-3a's W1
note (`PLAN-3a-environment-derivation.md:33-37`) pre-registered C3 as well
("若因此某條 published_* 在 W1 後仍被駁倒,那是真發現"). Both stand.

### 1.3 `rvvcore_reset_no_inst_accept` — **GENUINE** (root cause C4)

*Property* (`rvvcore_spec.sv:331-332`): `!rstn |=> inst_ready == 4'b0000`; no
`disable iff`, by design — a property about reset cannot abort on reset.

*Trace decode* (fails at cycle 1):

| | cycle 0 | cycle 1 (fails) |
|---|---|---|
| `rstn` | 0 | **1** |
| `inst_ready_o` | `4'b0000` | `4'b1111` |

**This archived trace is a weak exhibit and I say so before adjudicating.**
Reset is *released* at the consequent cycle, so what it shows — a core
accepting four instructions on the first cycle after reset release — is
permitted behaviour, not the pre-registered defect. It is the same shape
`report.md` §十九補④ ruled out of the PLENA figures. Taken alone this trace
would push the entry towards SPEC-ERROR (the `|=>` form reaches one cycle past
"held in reset", which is what the section banner claims to be about).

*It does not stand alone.* Under the **identical premise set**, the solver has
witnesses of the intended kind, and they are deterministic:

* CF-V1 (gadget = the same initial-instant premise, nothing else): refuted at
  cycle 1 with **`rstn = 0` at cycles 0 *and* 1**, `queue_capacity_i = 1`,
  `inst_valid_i = 4'b1000`, `inst_ready_o = 4'b1000`.
* CF-2 (reset held low for the whole run, plus the parent's clamp fact so the
  capacity value is chip-legal): refuted at cycle 1, same shape,
  `queue_capacity_i = 1`, `inst_ready_o = 4'b1000`, `valid_inst_count_q = 0`.

So the core does claim an instruction while held in reset, from a
reset-settled state, with chip-legal inputs.

*Mechanism:* `inst_ready_o[i] = inst_accepted[i] = (valid_in_psum[i] <
queue_capacity) && inst_valid_i[i]` — `RvvFrontEnd.sv:107-111`, a pure
`always_comb` with no `rstn` term at all, and `RvvCore.sv:116` wires it
straight to the chip edge. Meanwhile `valid_inst_q` *is* reset
(`:116-128`), so the claimed instruction is dropped rather than deferred. →
**root cause C4**.

*Verdict:* **GENUINE.** *Recommendation to the lead, separable from the
verdict:* the archived trace should not be used as an exhibit; either re-run
this entry to obtain a held-in-reset witness, or cite CF-2. And the
observation that the `|=>` form is one cycle broader than the banner's
sentence is worth a ruling — under E5 the entry is not to be weakened, but the
paper should not claim the archived frame proves what CF-2 proves.

*Cross-check against pre-registration:* `report.md` §四 named this entry with
this mechanism. **Confirmed** — with the disclosure above about which trace
confirms it.

### 1.4-1.12 The non-zero-`vstart` family (9 properties) — **GENUINE**, all one root cause C1

*Properties* (`rvvcore_spec.sv:1115-1188`), all of one shape:
`config_state_valid && config_state[20:14] != 0 && inst_valid[0] &&
inst_ready[0] && <encoding on lane 0> |=> trap_valid_o`.

Every trace was decoded bit-level at its antecedent cycle (the cycle before
the failure) and at the failing cycle. In all nine the antecedent is satisfied
exactly as written and `trap_valid_o` is 0 one cycle later. `rstn = 1` at both
cycles in all nine — none is a weak frame.

| property | fails | vstart at antecedent | lane-0 encoding seen (opcode/funct3/funct6/vs1) | clause |
|---|---:|---:|---|---|
| `vstart_traps_int_reduction` | 8 | 16 | RVV / `010` / `000000` (funct6[5:3]=`000`) / — | §14 preamble, §14.1 |
| `vstart_traps_widening_reduction` | 4 | 2 | RVV / `000` / `110001` / — | §14 preamble, §14.2 |
| `vstart_traps_vcpop` | 9 | 2 | RVV / `010` / `010000` / `10000` | §15.2 |
| `vstart_traps_vfirst` | 9 | 2 | RVV / `010` / `010000` / `10001` | §15.3 |
| `vstart_traps_vmsbf` | 5 | 16 | RVV / `010` / `010100` / `00001` | §15.4 |
| `vstart_traps_vmsif` | 5 | 16 | RVV / `010` / `010100` / `00011` | §15.5 |
| `vstart_traps_vmsof` | 5 | 16 | RVV / `010` / `010100` / `00010` | §15.6 |
| `vstart_traps_viota` | 5 | 16 | RVV / `010` / `010100` / `10000` | §15.8 |
| `vstart_traps_vcompress` | 9 | 8 | RVV / `010` / `010111` / — | §16.5 |

(`vill = 0` in every antecedent state, which is why no trap fires by the one
path that does exist.)

*Mechanism:* `unaligned_trap_valid[i] = valid_inst_q[i] && !is_setvl[i] &&
inst_config_state[i+1].vill` (`RvvFrontEnd.sv:356-357`), reduced into
`trap_occurred` at `:400-414` and out through `trap_valid_o` at `:398`.
`vstart` takes no part. Checked exhaustively rather than by sampling: in the
whole module `vstart` occurs at exactly three lines — the port (`:31`), the
one read `inst_config_state[0].vstart = vstart_i` (`:144`), and the reset arm
(`:332`). It reaches the backend inside `arch_state` and gates nothing.

*The "it might trap later" objection is closed at this boundary:*
`trap_valid_o` at the chip edge is the frontend's port verbatim
(`RvvCore.sv:127`), and the backend's own trap input `trap_valid_rvs2rvv` is
tied to 0 (`RvvCore.sv:231-235`). No later cycle can raise it either. → **root
cause C1**, one mechanism, nine properties, eight RVV clauses.

*Verdict:* **GENUINE** ×9.

*Cross-check against pre-registration:* `rvvcore_spec.sv:1060-1081` and
`report.md` §四 pre-registered exactly this — nine properties refuted by one
fact, `RvvFrontEnd.sv:356`. **Confirmed, no contradiction.** Per ruling E5 and
the family's own accounting rule, this is ONE finding reported by nine
properties, and must never be counted as nine defects.

*Chip-legality of the witnesses:* CF-5 re-runs `vstart_traps_viota` with the
parent's clamp fact supplied and it is still refuted, so the family does not
depend on an out-of-range `queue_capacity_i` to get its instruction accepted.

---

## 2. Root causes

| # | mechanism (file:line) | properties | RVV / design intent broken | architectural visibility |
|---|---|---:|---|---|
| **C1** | `trap_valid_o` is driven by `vill` alone: `unaligned_trap_valid[i] = valid_inst_q[i] && !is_setvl[i] && inst_config_state[i+1].vill` (`RvvFrontEnd.sv:356-357`, out at `:398-414`); `vstart` is read once, at `:144`, and gates nothing | 9 (the vstart family) | RVV v1.0 §14 preamble, §14.1, §14.2, §15.2-15.6, §15.8, §16.5 — mandated for Zve32x by §18.2 | Software may execute a reduction, `vcpop`/`vfirst`, a mask-scan, `viota` or `vcompress` with `vstart != 0` and get **a silently wrong answer instead of an illegal-instruction exception**: these instructions have an accumulator or a prefix meaning, so starting at element `vstart` computes a different value, not a suffix. A trap handler resuming after any earlier trap is exactly the situation that produces it. |
| **C2** | the vill path zeroes `vl` only (`RvvFrontEnd.sv:240-242`); `sew`/`lmul_orig`/`ta`/`ma` written at `:169-196` stay at the rejected instruction's values | 1 (`published_vill_zeroes_vtype`) | RVV v1.0 §3.4.4 ("When the `vill` bit is set, the other XLEN-1 bits in `vtype` shall be zero" — a *shall*) | The host reads `vtype` after a rejected `vsetvli`/`vsetivli`/`vsetvl` and sees `vill=1` **together with** a non-zero `vsew`/`vlmul` — a value the standard says cannot exist. Any host that saves and restores `vtype` (context switch) or that distinguishes configurations by reading it round-trips an illegal encoding. CF-3's witness publishes `vsew = 011` = SEW64, a width this Zve32x build does not implement at all. |
| **C3** | `config_state_q.lmul_orig` has no reset arm: `RvvFrontEnd.sv:326-347` assigns every other field, netlist `design.v:3687` is `if (rstn) config_state_q[2:0] <= …` with no `!rstn` arm | 1 (same property; dual attribution with C2) | the design's own comment at `RvvFrontEnd.sv:328-329` citing RVV §3.11 | Straight after power-on reset the chip broadcasts `config_state` with `vill=1` and `vtype.vlmul` = whatever the flop powered up as — in the archived trace `3'b100`, the encoding §3.4.2 **reserves outright**. An un-reset flop reaches a chip output port. |
| **C4** | `inst_ready_o[i] = (valid_in_psum[i] < queue_capacity) && inst_valid_i[i]`, pure `always_comb`, no `rstn` term (`RvvFrontEnd.sv:107-111`); straight to the edge at `RvvCore.sv:116`, while `valid_inst_q` *is* reset (`:116-128`) | 1 (`reset_no_inst_accept`) | the boundary's reset-behaviour intent (`rvvcore_spec.sv:308-332`); no external document | A scalar core issuing into the coprocessor while reset is asserted sees `inst_ready` high, retires the issue as accepted, and the instruction is **dropped, not deferred** — the queue-side state that would have held it is being held at zero by the same reset. Visible as lost vector instructions across any reset window the host does not itself fence. |

**Dual attribution disclosure:** `rvvcore_published_vill_zeroes_vtype` is one
property with two independent mechanisms (C2, C3). Fixing either one alone
leaves the other refuting it. Root-cause counts and property counts therefore
do not add up to each other here, and must not be presented as if they did:
**4 root causes, 11 GENUINE properties.**

**Downstream proofs conditioned on a broken guarantee: none.**
`log/coral-npu/discharge.json` reports `conditional_refuted: 0` /
`conditional_undecided: 0`, and all 19 decided verdicts carry
`premise_tier: unconditional`. Two adjacencies are worth recording anyway:

* The four `bounded-clean` configuration properties
  (`published_vsew_defined`, `published_vlmul_supported`,
  `zve32x_no_sew64_published`, and — unguarded —
  `published_vl_within_vlmax`) are all guarded by `!config_state[29]`. They
  are silent exactly where C2 and C3 live. In particular
  `published_vlmul_supported` says `lmul_orig != 3'b100 && != 3'b101` **when
  vill is clear**, and C3's witness puts `3'b100` on the port *with vill set*
  — just outside the guard. The k=20 bounded-clean result is not in conflict
  with C3; it does not cover it.
* `rvvcore_vill_traps_vtype_dependent` is `proved` (k-induction, k=10). So
  vill-tagged instructions *do* trap. C1 is not "the trap path is broken", it
  is "one of the two conditions the standard requires was never implemented".

---

## 3. Verdict partition

| verdict | count | properties |
|---|---:|---|
| GENUINE | **11** | the 9 vstart-family entries (C1); `published_vill_zeroes_vtype` (C2+C3); `reset_no_inst_accept` (C4) |
| ARTIFACT | **1** | `capacity_within_interface` (missing fact `queue_capacity_i <= 8`, owner `RvvCore.sv:136-142`) |
| SPEC-ERROR | **0** | — |
| UNDECIDED | **0** | — |
| **total** | **12** | a partition; every refuted entry appears exactly once |

Pre-registration ledger: **11 pre-registered, confirmed 11, denied 0.** The
twelfth entry (`capacity_within_interface`) was never a pre-registered
finding; it has been on the books as a known artifact plus an unconfirmed
second counterexample since `report.md` §十一补, and that second counterexample
is now confirmed (§1.1, CF-1).

---

## 4. Counterfactual register

Every expectation below was written before its run. All runs: vendored EBMC
6.0 (`e4205fb-dirty`) in BMC mode, driving a **scratch copy** of the frozen
product `Result/coral-npuSpec/RvvFrontEnd_RvvCore_frontend_spec.sv` (or
`RvvCore_spec.sv` for CF-4) together with
`benchmark/coral-npu/netlist/design.v`. Scratch files under
`…/scratchpad/cf/`. No `benchmark/` file was touched; no benchmark was re-run
through `make`.

| id | change | pre-registered expectation | actual | reading |
|---|---|---|---|---|
| **CF-0** | none (calibration): base product, no reset premise | reproduce the campaign refutation of `capacity_within_interface` | REFUTED at state 0, `queue_capacity_i = 4'b1001`, `valid_inst_count_q = 0`, `queue_capacity_o = 9` | direct path is faithful; free-input mechanism printed rather than inferred |
| **CF-V1** | + reset gadget only | refuted at cycle 1, reproducing the campaign shape of `reset_no_inst_accept` | REFUTED at cycle 1 — **but with `rstn = 0` at both cycles** (`inst_ready_o = 4'b1000`, `queue_capacity_i = 1`) | gadget works (`veval_started` 0→1); the campaign's `rstn=1` frame is one witness among many, and the held-in-reset witness exists under the *same* premise |
| **CF-V2** | + reset gadget only | refuted at cycle 1 with vill set and a non-zero `lmul_orig` (`published_vill_zeroes_vtype`) | REFUTED at cycle 1, `config_state = 30'h20000003` (vill=1, `lmul_orig=011`) | mechanism-level reproduction of the campaign (which had `…04`); the differing value is the free power-on value, which is the point of C3 |
| **CF-1** | + gadget + `assume queue_capacity_i <= 4'b1000` | the cycle-1 CEX disappears; **predicted**: refuted again, deeper, by the 4-bit underflow | REFUTED at state 2: `queue_capacity_i = 0`, `valid_inst_count_q = 4`, `queue_capacity_o = 4'b1100 = 12` | prediction held; §十一补's underflow conjecture is now trace-confirmed |
| **CF-2** | + `assume !rstn` (held) + clamp fact | refuted at cycle 1 with `rstn = 0` throughout | REFUTED at cycle 1, `rstn=0` at both, `inst_valid_i = 4'b1000`, `inst_ready_o = 4'b1000`, `queue_capacity_i = 1` | C4 is real under held reset with chip-legal inputs |
| **CF-3** | + gadget + `assume` power-on `config_state_q[2:0] == 0` (removes C3 as a witness, touches nothing else) | if C2 is a separate mechanism, still refuted, deeper; if not, bounded-clean | REFUTED at state 3, `config_state = 30'h200000C3` (vill=1, vsew=`011`, `lmul_orig=011`) after an accepted `vsetivli` with `sew=011` | C2 and C3 are independent; the pre-registered mechanism is confirmed |
| **CF-4** | whole-`RvvCore` product, `capacity_within_interface`, bound 3, **no reset premise** (free initial state) | bounded-clean → weak evidence the residual is a cut artifact; timeout → no information; refuted → escalate | **PROVED up to bound 3** (i.e. bounded-clean; the module-level witness fires at depth 2, so the depth is meaningful) | with the backend in the cone the chip does not present the offending `queue_capacity_i`; bounded, not a proof |
| **CF-4b** | the same, bound 8 | pre-registered before CF-4 returned: deeper is better evidence; expect bounded-clean or timeout | **PROVED up to bound 8** | four times the witness depth, from a free initial state |
| **CF-5** | + gadget + clamp fact, property `vstart_traps_viota` | still refuted (the clamp is irrelevant to the trap mechanism) | REFUTED (antecedent at s11, `trap_valid_o = 0` at s12) | the vstart family needs no out-of-range capacity. **Caveat:** this witness has `rstn` low at the consequent cycle — a weak frame; the nine archived traces are the clean exhibits |

Logs: `…/scratchpad/cf/{c0,v1,v2,cf1,cf2,cf3,cf4_chip,cf4b_chip8,cf5}.log`,
scratch specs `…/scratchpad/cf/{base,gadget,cf1,cf2,cf3,chip}.sv`. The
scratchpad is session-scoped; anything the lead wants kept must be copied out.

---

## 5. Self-audit — what I could not verify

1. **I did not verify the 14 assumptions hold in each archived trace.** The
   traces write 200 of ~2321 signals per timeframe, so most of the operands
   are absent. I checked the lane-0 fields that the decoded instructions make
   checkable; for the rest I am relying on the engine's own constraint
   handling. The direct-path runs report each assumption `ASSUMED`, which is
   the same reliance by another route.
2. **`queue_capacity_i` is not printed in the archived capacity trace.** My
   identification of the mechanism there is arithmetic plus the CF-0
   reproduction, not a printed value in the frozen artifact.
3. **The counterfactuals do not use veval's own code path.** They use EBMC
   directly on the frozen product, with a hand-built gadget standing in for
   the initial-instant premise that `MonitorProof::init()` supplies and does
   not print. The gadget was validated on two known answers (CF-V1, CF-V2),
   both of which reproduced the campaign at mechanism level — not bit level
   (CF-V2 gives `…03` where the campaign gives `…04`; both are free power-on
   values of the same un-reset field).
4. **All counterfactual "clean" results are bounded, never inductive.**
   CF-4/CF-4b are not a proof that the chip clamps `queue_capacity`; they are
   an absence of a counterexample to depth 3 and depth 8. The known pitfall (EBMC silently
   dropping `|=>` assumptions under k-induction as UNSUPPORTED) was avoided by
   using only unconditional `always` assumptions and BMC.
5. **Chip-level reachability is not established for C1-C4.** Every verdict is
   at the `RvvFrontEnd` module boundary, where the parent's inputs are free
   except for the premise and the 14 assumptions. What I *can* say: none of
   the GENUINE witnesses needs an input value the chip cannot present —
   `inst_data_i`/`inst_valid_i`/`vstart_i`/`rstn` are chip edge signals, and
   the only internal input in play, `queue_capacity_i`, takes chip-legal
   values (1, 3, 4, 8) in the witnesses I produced, CF-2 and CF-5 having been
   run with the clamp fact in force. The whole-design landings for these
   properties are `unknown` (timeout / out of scope), so no stronger statement
   is available.
6. **Why W2b fed no clamp premise on coral is not adjudicated here.** The fact
   is established three ways (§0); the cause is tool-side. The clamp is
   present in the netlist in a recognised shape (`design.v:1090/1099/1153/
   1178`) and the unit corpus copies those very lines and passes, so "the
   shape is unrecognisable" is not the explanation. Handing this to the lead
   as a separate work item, not as a triage verdict.
7. **The `vsetvl` (register-sourced) arm of C2 was not exercised.** CF-3's
   witness is `vsetivli`. `RvvFrontEnd.sv:191-197` writes the same fields from
   `reg_read_data_i`, so the same mechanism is available there; I did not
   produce a witness for it.
8. **I did not re-derive the RVV clause texts from the standard PDF.** The
   clause numbers and quoted sentences are the spec's own `evidence_locator`
   lines, checked for internal consistency (encoding vs §19 column, sentence
   vs instruction) but not re-read against
   `RelatedWork/riscv-v-spec-1.0.pdf`, which is in another repository.
9. **One recommendation is not a verdict.** §1.3 argues the archived
   `reset_no_inst_accept` trace should not be used as an exhibit and that the
   `|=>` form reaches one cycle past the banner's sentence. I did *not* rule
   SPEC-ERROR on it, because the evidence (CF-V1, CF-2) shows the intended
   violation is available under the same premises. Whether the entry's wording
   should be revisited is a ruling for Leiqi, subject to E5.
