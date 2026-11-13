# srcProof conventions

`srcProof/` holds Coq (Rocq 9.3) models of the pure decision logic in `src/`,
with machine-checked proofs of the properties that logic is supposed to have.
The point is twofold: state precisely what the C++ guarantees, and find the
places where it does not (bugs) or does more work than needed (optimizations).

## Layout

| directory | models |
|---|---|
| `Qualify/` | `src/result_validation/` proof graph, tiers, replay rules, ledger status |
| `Verdict/` | engine status → verdict words (`src/artifacts/`, `src/verification/Sby*`) |
| `Check/` | `src/workflow/` (`veval check`: guarantees, reuse, report) |
| `Transport/` | `src/lowering/` packed bits, aliases, reach, landing |
| `Runtime/` | `src/verification/` pool admission, jobs, retry, batch |
| `Automaton/` | `src/automaton/`, `src/yosys/LivenessToSafetyPass.cpp` |
| `Differential/` | differential checks against an independent oracle (no Coq): `Transport/` (rewriting and printing), `Sva/` (SVA to monitor) |
| `Symbolic/`, `Prove/`, `Cli/` | review findings with reproducers (no Coq): symbolic evaluator and Yosys passes; premises and products; command line and runtime plumbing |

Each directory has its `.v` files and one `FINDINGS.md`.

## Rules

1. Build: `make -C srcProof` (coq_makefile, logical root `VevalProof`).
   Imports use `From Stdlib Require Import ...`. Stdlib only, no opam packages.
2. No `Admitted`, `admit`, `Axiom`, `Parameter` in finished files
   (`make -C srcProof check` enforces this). A property that is FALSE of the
   code is stated as its negation and proved with the concrete counterexample.
3. Every model definition carries a comment `(* models src/....cpp:LINE *)`
   naming the C++ it mirrors. Model the code as it is, not as it should be.
   Where the model must abstract (strings → enumerations, JSON → records,
   filesystem/solver → inputs), the comment says what was abstracted.
4. Comments in English. Never modify `src/`. Never commit.
5. `FINDINGS.md` entries are graded:
   - **Bug** — the code violates a property it claims (in a comment, a spec in
     `docs/spec/`, or `docs/agent.md` rule 7), backed by a Coq counterexample
     lemma AND a concrete input; cite `file:line`.
   - **Hazard** — correct today only because of a caller's invariant that
     nothing enforces; name the invariant and the caller.
   - **Optimization** — redundant work or simplification the proof exposed.
   - **Proved** — what is now machine-checked, one line each, theorem name.
   Plain words; no invented jargon.
