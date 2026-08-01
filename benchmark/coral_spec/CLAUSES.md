# The declared subset, and the clauses inside it

For PD2-20260731-003 request 1 / M1. Deliverable one of three: **what we
declare, how many clauses that is, and what the campaign will cost.**

## 1. What is under study, stated so a reader cannot mistake it

CoralNPU ships **three engines**: a matrix engine, a custom SIMD engine
(64 vector registers `v0..v63`, reclaimed C-extension encoding space, its own
`VDOT`/stripmining — the Kelvin-lineage engine its own `doc/overview.md`
documents), and an **RVV backend** under `hdl/verilog/rvv`. Only the third is
under study.

The paper must not say "CoralNPU implements RVV". A reviewer opening page one
of its documentation finds the custom SIMD. The correct form is:

> the RVV backend component of CoralNPU, in its Zve32x, VLEN=128 build, whose
> intended semantics are fixed by an approved external standard

The custom SIMD engine and the matrix engine are outside the declared scope,
and their intent has PLENA-type provenance (design-internal documents only).

**Build configuration**, as `scripts/coral_netlist.sh` elaborates it:

| | |
|---|---|
| `VLEN` | 128 (`rvv_backend_define.svh:135`) |
| `ZVE32F_ON` | off — `EXE_UNIT_e` has no FMA/FCVT/FRDT/FNCMP/FCMP/FDIV/FTBL member at all |
| profile | **Zve32x** (RVV v1.0 §18.2, Table 19): EEW 8/16/32, no FP32, no FP64 |

## 2. Why the subset boundary is not ours to choose

RVV v1.0 **§18.2 defines Zve32x by reference to whole sections of the
standard**, not by an instruction list we assemble. Quoted, in the standard's
own words:

- "All Zve\* extensions support the vector configuration instructions" → §6
- "All Zve\* extensions support all vector load and store instructions" → §7
- "All Zve\* extensions support all vector integer instructions" → §11
- "All Zve\* extensions support all vector fixed-point arithmetic
  instructions" → §12
- "All Zve\* extensions support all vector integer single-width and widening
  reduction operations" → §14.1, §14.2
- "All Zve\* extensions support all vector mask instructions" → §15
- "All Zve\* extensions support all vector permutation instructions, except
  that **Zve32x and Zve64x do not implement the floating-point scalar move
  instructions**" → §16 minus §16.2

This matters for the review defence. The question "why did you pick these
clauses?" has the answer "we did not; the standard names this profile and
these are its sections". That is a different conversation from the one PLENA
has to have.

Excluded **by the profile, not by us**: §13 (vector floating-point
arithmetic), §14.3/§14.4 (floating-point reductions), §16.2 (floating-point
scalar move), EEW=64 anywhere.

## 3. Clause inventory

Normative leaf subsections in the Zve32x-applicable chapters. Sections whose
title begins "Example" are excluded as non-normative and are named here so the
exclusion is visible rather than silent.

| chapter | clauses in scope | excluded, and why |
|---|---|---|
| §6 Configuration-Setting | 6.1, 6.2, 6.3 — **3** | 6.4 "Example of stripmining" (non-normative) |
| §7 Loads and Stores | 7.1–7.7, 7.8.1–7.8.3, 7.9 — **11** | — |
| §11 Integer Arithmetic | 11.1–11.16 — **16** | — |
| §12 Fixed-Point Arithmetic | 12.1–12.5 — **5** | — |
| §14 Reductions | 14.1, 14.2 — **2** | 14.3, 14.4 floating-point (profile) |
| §15 Mask Instructions | 15.1–15.6, 15.8, 15.9 — **8** | 15.7 "Example using vector mask instructions" |
| §16 Permutation | 16.1, 16.3–16.6 — **5** | 16.2 floating-point scalar move (profile, explicit) |
| **total** | **50** | |

Plus the base-model chapters every one of the above depends on — §3 (vector
state, `vtype`, `vill`), §4 (register grouping / LMUL), §5 (instruction
formats, `vm` masking, prestart/active/inactive/body/tail). These are not
instruction clauses; they constrain *every* clause above, and at a decode
boundary they appear as side conditions rather than as roots of their own.

## 4. How many of the 50 can be rooted at a decode boundary

The scope red line is **ISA-legality only** (PD2-20260731-003): what the
decoder must accept, must reject, and must not silently transform. Not
datapath results — those live behind the execution units and are a different
campaign.

The three decode boundaries, and what each can be held to:

| boundary | module | observable |
|---|---|---|
| arithmetic decode | `rvv_backend_decode_unit_ari` | `lcmd_valid`, `lcmd` |
| load/store decode | `rvv_backend_decode_unit_lsu` | `lcmd_valid`, `lcmd` |
| decode control | `rvv_backend_decode_ctrl` | issue/hazard interface |

The anchor is a single signal. In `rvv_backend_decode_unit_ari.sv:3338`:

```systemverilog
assign lcmd_valid = inst_encoding_correct;
```

The decoder collapses its whole legality judgement into one bit, so an
ISA-legality property has an exact place to attach: *an encoding the standard
defines must raise it; a reserved encoding must not.* The same shape holds at
the LSU boundary.

**This is the estimate that decides the 08-04 checkpoint, and it is an
estimate.** Of the 50 clauses, the ones expressible as decode-boundary
legality obligations are those that constrain the *encoding*: reserved funct6
values, illegal `vm`/`vs1`/`vd` combinations, register-number alignment for
LMUL>1, `vtype`-dependent legality, and the width/addressing-mode encodings of
§7. Clauses that only constrain *results* (what `vadd.vv` computes) are not
decode-boundary properties and would need the execution units, which the red
line puts out of scope. On the section structure above that split is roughly
**30 encoding-constraining against 20 result-constraining**, which lands the
root count inside the 30–60 band PD2-003 set — but the split is by section
title and must be redone clause by clause before any number is published.

## 5. What is not yet checked, and must be before 08-04

1. **Implemented vs. mandated, per clause.** Zve32x *requires* all of §7,
   §11, §12, §14.1–2, §15, §16∖16.2. Where the build does not implement a
   mandated clause that is **a profile violation, not an inapplicable
   clause** — a finding about the design, and exactly the kind of thing the
   PLENA RVV audit turned up (`isa_v_ele_op_defined` admitting two opcodes
   with no implementation). The decoder's `funct6` case structure is nested
   three deep and a naive parse mis-attributes FP mnemonics to `OPMVX`;
   it needs reading, not grepping.
2. **Which of the 50 are already covered by the design's own assertions**, if
   any, so we do not claim as ours what the design already states.
3. **Whether `rvv_backend_decode_ctrl` is a third *specification* boundary or
   only a transport target.** It has no encoding of its own to be legal about.

## 6. Runtime projection for the full F1/F2/F3 campaign

Measured, on this machine, from the runs already in `~/veval-runs`:

| stage | measured | source |
|---|---|---|
| coral netlist (RvvCore) | **7.2 s** | runner key `493c2dc342f8` |
| PLENA netlist | 10 s | key `30681f62cca2` |
| PLENA transport, small boundary | 8–17 s | nine boundaries |
| PLENA transport, chip boundary | **405 s** | 157 roots × 86 modules |
| PLENA tier-2 campaign, ten boundaries | **6 m 53 s** wall | budget 100 GB |
| A6 certificate + independent check, one boundary | ~10 s | fp_alu |

The coral netlist is 21 MB against PLENA's 32 MB, and the campaign is three
boundaries against ten with 30–60 roots against 157. **Projection: the full
coral F1/F2/F3 transport campaign is minutes, not hours** — an order of
magnitude under PLENA, whose own campaign fits in seven minutes.

Runtime is therefore **not** the constraint on closure by 08-23. The constraint
is writing 30–60 clause-derived root properties correctly, and the clause-by-
clause implemented/mandated audit in §5.1. Both are human-judgement work with
no machine to speed them up, and the PLENA experience says the failure mode is
a property that is vacuous or that quotes a clause it does not actually
capture — found six times there, twice by auditing against the standard rather
than by any test.

**Recommendation for the checkpoint:** full closure over the declared subset is
credible on runtime and is at risk on property-authoring throughput. If the
checkpoint needs a lever, the lever the standard gives us is the profile: a
narrower declared subset must be a *named* narrowing (for instance, declaring
only §6+§11+§12 and disclosing that §7 and §15/§16 are out of the declared
scope), never a quiet selection of the clauses that happened to be easy.
