# Impact of bug B1 (`disable iff` abort window) on the ConsFlow campaign

Date: 2026-10-27. Read-only check. No solver was run, nothing in
`experiment/`, `benchmark/`, `scripts/` or `src/` was changed, and nothing was
rerun. The only tool executed on formulas was Spot `ltl2tgba` 2.15.1, on
single formulas. Scratch lists are in
`/home/podman-storage/tmp/claude-1000/-home-magna-Projects-research-veval/f665cd21-f522-4b61-8a5d-fc5bd246a023/scratchpad/agentA/`
(`attempts.tsv`, `native_uses.tsv`, `native_dis.tsv`, `targets.tsv`,
`spec_*.tsv`, `product_blocks.tsv`).

## Verdict

B1 changed no campaign result. No campaign refutation is false because of B1,
and no campaign proof rests on an over-constrained `disable iff` assumption.

- The paper data root is `experiment/isca-20261014-01/`. Its products come
  from the `veval transport` generation in `experiment/isca-20261011-01/`.
  Generation ran without `--prove`, and every product `proof:` line says
  `unknown` or `assumed here`.
- Every verdict was produced by SymbiYosys on a wrapper written by
  `scripts/sby_engine.py`. That script has two encoders. The legacy encoder
  handles the abort exactly. The fallback encoder `consflow_sva_monitor`
  (src/frontend/CompileSvaMonitor.cpp) is the one with the B1 pattern.
- Only 98 distinct `disable iff` targets went through the Spot fallback:
  Tiny 5, Coral 4 and PLENA_full 89. Every one was an **assert**. No
  assumption ever went through it.
- Of those 98, 97 are Spot safety monitors. All 97 are **SAFE**: Spot cannot
  detect a failure before the attempt's window ends (criterion below). The
  98th, PLENA `fetch_progress`, uses the response-liveness `pending` monitor,
  which is not the B1 pattern.
- So there are 0 EXPOSED properties, 0 false refutations and 0 suspect proofs.

## 1. Which encoder the campaign used

- Commits. `summary/raw-results.csv` (column `execution_commits`) lists six
  execution commits: 6cac5e1, a2b77c8, a349c8e, cbbb12e, e71f17c and fb65694.
  At every one of them:
  - `scripts/sby_engine.py` tries the legacy `Encoder.encode` first. On
    `Unsupported` it falls back to `native_sva_encode`, which calls
    `build/consflow_sva_monitor` (`code = native_sva_encode(enc` appears once
    at each commit).
  - The fallback for an assume is to refuse the cell (`raise
    Unsupported("assume %s not encodable` at each commit).
  - The legacy abort chain `terms = [abort] + self.delay_chain(...)` is
    present at each commit.
  - The B1 line in SvaMonitor.cpp (`states <= (abort) ? init : next`) is
    present at each commit.
- B1 at fb65694, confirmed in git:
  - `git show fb65694:src/frontend/CompileSvaMonitor.cpp` (compile()):
    `always @(posedge clk) states <= (C) ? init : next;` and
    `ok = (C) || !(next[error states])`.
  - `git show fb65694:src/automaton/BuechiMonitor.cpp` lines 413-425:
    `error_signal && !C` and `trans := C ? next-initial : trans`.
  - BuechiMonitor.cpp was not used to reach any campaign verdict, because
    `veval transport` ran without `--prove`.
- Legacy encoder (sby_engine.py `Encoder.encode`, about lines 455-540 at
  fb65694). It accepts only a single fixed depth k (`always [k:k]`, `|=>`).
  It ORs C at the last cycle of the window and adds one delayed copy of C for
  each earlier cycle, e.g. `(rst) || (veval_d2) || ((veval_d1) || ...)` in
  tpu_learning_rate_stable_while_updating. The check runs at the window's
  last cycle t, and C is read at every cycle of [t-k, t]. This is exactly
  the SVA abort, so B1 does not apply to it.
- What the saved wrappers show. There are 3842 retained `engine/top.v`
  wrappers under `experiment/isca-20261014-01/`, covering commands,
  replay-work and supplements.
  - 502 of them contain a `veval_sva_*` (Spot) monitor, and each of those has
    a matching `engine/sva/<label>/{input.sv,formula.txt,monitor.hoa,monitor.v}`.
  - `grep "assume (.*veval_sva_"` over all 3842 wrappers finds 0 lines.
    `assert (.*veval_sva_` finds 502.
  - The saved monitor.v files carry the B1 pattern. Example:
    `commands/coral-npu/local/dcc0997e…/…/engine/sva/rvvcore_reserved_vtype_bits_set_vill/monitor.v`
    lines 8-9 read `states <= (!rstn) ? 5'b00001 : next;` and
    `ok = (!rstn) || !(next[3]);`.
  - The supplements (`supplements/coral-local-3600-20261026`,
    `coral-remaining21-20261026`) have 24 wrappers. None contains a Spot
    monitor.
- 168 result.json files have no wrapper. 154 of them are `unsupported` and
  have no verdict. The other 14 are `unknown`. Neither group can carry a
  refutation or a proof.

## 2. `disable iff` properties in the campaign

Campaign specs: `experiment/isca-20261014-01/inputs/*/spec/*.sv`. Each is
byte-identical (sha256 prefix) to `benchmark/<design>/spec/`. Statements were
extracted with comments stripped. The designs are kept separate. PLENA_full
is the only PLENA view in this campaign.

| design | statements | with `disable iff` | assert | assume |
|---|---|---|---|---|
| tiny-tpu (tpu_spec.sv) | 34 | 26 | 17 | 9 |
| coral-npu (rvvcore_spec.sv) | 327 | 104 | 55 | 49 |
| PLENA_full (plena_spec.sv) | 227 | 196 | 178 | 18 |

**Landed copies.** These are `label: assert/assume property` blocks in the 47
product files that campaign jobs actually loaded (full and isolation sides of
`isca-20261011-01`). Blocks with `disable iff`:

| design | assert blocks | assume blocks |
|---|---|---|
| tiny-tpu | 68 | 17 |
| coral-npu | 186 | 98 |
| PLENA_full | 579 | 122 |

**Encoder actually used.** The table below counts distinct source entries
whose target sentence carries `disable iff`, over all arms (local, direct,
all-depth, ablation, replay, supplements).

| design | target asserts | legacy (exact) only | Spot fallback | no wrapper (unsupported) |
|---|---|---|---|---|
| tiny-tpu | 17 | 12 | 5 | 0 |
| coral-npu | 56 (55 + derived xrf field entry) | 52 | 4 | 0 |
| PLENA_full | 178 | 89 (64 of them also have `unsupported` attempts with no wrapper) | 89 (all also have `unsupported` attempts) | 0 entries with no wrapper at all |

`disable iff` assumes: tiny 9, coral 49 and PLENA 18. Every one of them
appears as `// <label> (assume)` in retained wrappers, and **all** were
legacy-encoded. None was ever compiled through Spot.

## 3. Can the bug bite? Criterion and classification

**What the monitor does.** As proved in AbortMonitor.v (`abort_error_iff`),
the monitor flags at cycle F exactly when two things hold: C(F) is false, and
the plain Spot monitor, restarted after the last C, has reached its accepting
sink at F. The sink is reachable only on a prefix u that is a bad prefix of
G(body) at the AP level, meaning no continuation of u satisfies every attempt
together.

**What SVA does.** SVA reports a failure only when some attempt t0 is falsified
inside its own window, with C false throughout. "Falsified inside its own
window" means falsified even when every later cycle is the letter ⊤ (the LRM
abort semantics).

**When they differ.** They differ only when u is bad for G(body) while each
attempt on its own is still not falsified under ⊤. This happens in two ways:
- some future obligation is unsatisfiable at the AP level, as in
  `a |=> 1'b0`;
- obligations from different attempts conflict at a shared future cycle, as
  in `a |=> b ##1 !b`.

**SAFE criterion.** The body places every future obligation (antecedent
sequences only trigger obligations) on one boolean condition X. X is required
at a single offset, or at one or more offsets of a range (`##k X`, `|=> X`,
`##[m:n] X`), and X is satisfiable at the AP level.

**Why that is enough.** Take any prefix u in which no attempt is falsified
under ⊤. Making X true at every cycle after u satisfies every pending and
every future attempt. So u is not a bad prefix and the sink is not reached.
Contrapositive: if the monitor flags at F, some attempt t0 is falsified with
its whole deciding window inside [t0, F]. The monitor only tracks attempts
that start after the last C, and C(F) is false, so C is false over that whole
window. That is a genuine SVA failure. The same argument applies to an
assume, because the flagged set is the same.

**Spot controls** (`ltl2tgba --sba --complete`, 2.15.1):
- `!G(a -> X false)`: the initial state goes to the accepting sink on `a`.
  This is detection at the attempt's first cycle, while the window is
  [t0, t0+1], so it is EXPOSED, matching B1 example 1.
- `!G(a -> X(b & X !b))`: the state after one `a` goes to the sink on a
  second `a`. This is the overlap conflict of B1 example 2, so it is EXPOSED.
- `!G((a0&a1)->{1[*1..3] ; a2})`: the sink is entered only from the state
  reached after three consecutive `!a2` following a trigger, that is at
  t0+3, the window end. SAFE.
- `!G(!p | F[1:1]{1[*1] ; a9})`: the sink is entered only on `!a9` two cycles
  after p. SAFE.

**Classification of the 97 Spot safety targets.** Shapes are taken from the
saved `formula.txt` files. There are 19 distinct shapes in all, of which 18
carry `disable iff`.

- tiny-tpu (5), all SAFE. Each has one obligation, at a single offset.
  - tpu_empty_weight_cmd_quiet and tpu_full_weight_cmd_enables_both_columns:
    `!G((a0&a1)&((a2&a3)|(!a2&a4)) -> {1[*2] ; a5})`.
  - tpu_input_cmd_is_accepted and tpu_weight_cmd_is_accepted:
    `!G({a0&a1&a2&a3 ; !a0} |-> {1[*1] ; (a4|a5)})`.
  - tpu_empty_input_cmd_quiet: `!G({(a0&a1)&(a2|a3) ; !a0} |-> {1[*1] ; (!a4&!a5)})`.
- coral-npu (4), all SAFE. Each has the shape `!G(!P | F[1:1]{1[*1] ; X})`,
  that is one obligation at t0+2.
  - rvvcore_reserved_vtype_bits_set_vill, X = a9.
  - rvvcore_supported_vtype_no_vill, X = !a18.
  - rvvcore_unsupported_vtype_sets_vill, X = a17.
  - rvvcore_vtype_and_vl_change_only_on_config, X = a24&a25&a26.
- PLENA_full (88), all SAFE. Each has the shape `!G(trigger -> {1[*1..3] ; X})`,
  that is `|-> ##[1:3] X`, where X is a satisfiable conjunction or
  disjunction of atoms. The families are:
  - isa_comb_*: 29 targets.
  - isa_map_*: 52 targets.
  - isa_undecoded_*: 4 targets.
  - isa_undefined_stalls_*: 3 targets.
  - The full list is in `scratchpad/agentA/plena_native_labels.txt`.
- PLENA_full `fetch_progress` (1) is not a Spot safety monitor. It uses
  `|-> s_eventually`, which SvaMonitor.cpp compiles to
  `pending <= !C && !finish && (pending || launch)`, and is then checked by
  L2S. Here C clears every pending attempt at any cycle of its open window,
  which is `response_monitor_exact` in LiveToSafety.v. This is not B1.

**Legacy-encoded properties.** All other `disable iff` targets, and all 76
`disable iff` assumes, used the exact delay-chain encoding, so B1 cannot reach
them. Their shapes also fit the SAFE criterion: a fixed single depth, or
depth 0. They would be exposed only if a consequent were unsatisfiable at the
AP level, for example a constant-false consequent at depth ≥ 1. I did not
search for such consequents, because these properties never passed through
Spot.

## 4. Refuted asserts that used the Spot monitor

| design | property | attempts refuted | class |
|---|---|---|---|
| coral-npu | rvvcore_reserved_vtype_bits_set_vill | local 1, direct 1, all-depth 2, ablation 1, replay-local 1 (all-depth also 1 unknown) | SAFE |
| PLENA_full | fetch_progress | local 1, all-depth 2, ablation 1, replay-local 1 (all-depth 3 unknown, replay 1 unknown) | liveness path, not B1 |

Both are SAFE or outside B1, so neither refutation can be a B1 false
counterexample.

The waveforms themselves are not saved. result.json `trace.status` is
`audited-not-retained` ("Backend counterexample checks passed; waveform not
retained"). Over all 4008 result.json files, there are 514
`audited-not-retained`, 3492 `not-retained` and 2 `no-trace`. So the reset in
the window cannot be read back from the traces. Two partial records do exist:
- the local attempt's SBY log shows `BMC failed!` at step 3 (`…/engine/prove_d5.work/engine_0/logfile_basecase.txt`);
- the adapter recorded "counterexample honours every premise".

For the SAFE shape, the error fires only at t0+2. The monitor reset at t0 and
t0+1, and the `(!rstn) ||` term at t0+2, force rstn to stay high over the
whole window. That makes the counterexample a genuine SVA failure even
without the trace.

**False refutations due to B1: 0**, for each of tiny-tpu, coral-npu and
PLENA_full.

## 5. Proofs resting on an exposed assume

No `disable iff` assume, or any other assume, was ever encoded with the Spot
monitor. There are 0 wrapper lines `assume (... veval_sva_ ...)`, and the 9,
49 and 18 assumes were all legacy-encoded. **Suspect proofs: 0** for each
design.

The Spot-monitored asserts that were proved are unaffected even in principle.
On an assert, B1 can only add false failures and never removes a real one.
These proofs are:
- tiny 5: the five listed above, in every arm;
- coral 3: rvvcore_supported_vtype_no_vill, rvvcore_unsupported_vtype_sets_vill
  and rvvcore_vtype_and_vl_change_only_on_config.

## 6. Counts by design (Spot-monitored `disable iff` asserts, attempt level)

These are counts of attempts, not properties. The designs are not summed.

| design | arm | proved | refuted | unknown |
|---|---|---|---|---|
| tiny-tpu | local / direct / all-depth / ablation | 5 / 5 / 8 / 5 | 0 | 0 |
| coral-npu | local / direct / all-depth / ablation / replay | 3 / 3 / 6 / 3 / 0 | 1 / 1 / 2 / 1 / 1 | 1 / 0 / 5 / 0 / 0 |
| PLENA_full | local / all-depth / ablation / replay | 0 | 1 / 2 / 1 / 1 (all fetch_progress) | 176 / 176 / 88 / 1 |

EXPOSED: tiny 0, coral 0, PLENA_full 0.

## What I could not determine

- Counterexample waveforms are not retained, so a direct trace check was not
  possible. For the SAFE shapes it is not needed (§4).
- A wrapper is retained for every attempt that has a verdict. The 168
  attempts without a wrapper are `unsupported` or `unknown`. For those I can
  only say that, by construction, an assume could not have been Spot-encoded,
  because the code refuses the cell.
- I did not check whether any legacy-encoded consequent is constant false
  after typed constant folding. It is irrelevant to this campaign, but it
  would matter for a future run whose runtime routes every property through
  BuechiMonitor.cpp.
