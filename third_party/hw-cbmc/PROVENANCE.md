# Provenance of `third_party/hw-cbmc`

This directory is a **verbatim vendored copy** of third-party source, plus a
small, separately-recorded set of local patches. Nothing here is original
work of this project except the files listed under "Local modifications".

## Upstream

| what | where | pinned commit |
|---|---|---|
| hw-cbmc / EBMC | https://github.com/diffblue/hw-cbmc | `1a4ffdbffae877b7a7c1bf908de82ed07eafc858` |
| CBMC (upstream's `lib/cbmc` submodule) | https://github.com/diffblue/cbmc | `7483d0de40b2f39850f4f5ba5dd9c6e38f959e31` |

Vendored on 2026-07-27. The CBMC tree is placed at `lib/cbmc/`, which is the
path upstream's own build system expects (`src/Makefile` sets
`CPROVER_DIR := ../lib/cbmc/src`), so **no upstream build file was modified**.

## Licence

Both projects are under the **BSD 3-clause licence**. The original licence
texts are kept unmodified at:

- `LICENSE` (hw-cbmc)
- `lib/cbmc/LICENSE` (CBMC)

Every source file retains its original `Module:` / `Author:` copyright header.
Redistribution of this directory must retain those notices, and neither the
names of the copyright holders nor of their contributors may be used to
endorse or promote products derived from this software without specific prior
written permission.

## Local modifications

Three patches to the SystemVerilog frontend, applied to the vendored tree and
also kept as standalone diffs under `patches/` so that what was changed is
visible without a diff against upstream. They are candidates for upstream
submission; nothing else in this directory was touched.

| patch | file | change |
|---|---|---|
| `0001-crlf-macro-line-continuation.patch` | `verilog_preprocessor_tokenizer.cpp` | In `yy_input`, drop a carriage return that immediately precedes a newline, so sources with CRLF line endings behave like sources with Unix line endings. Without this a macro line continuation is a backslash followed by CR and IEEE 1800-2017 22.5.1 does not apply. |
| `0002-preprocessor-macros-and-compilation-unit.patch` | `verilog_preprocessor.{h,cpp}` | Two changes. (a) In `parse_define_arguments`, resolve each captured argument token through `context().define_arguments`: a macro argument may itself be a parameter of the macro being expanded (`` `define OUTER(NAME) `INNER(NAME, _o) ``), and previously the inner macro received the literal parameter name. (b) Carry the macro table across the files of one compilation unit, per 1800-2017 22.5.1. A preprocessor is constructed per file, so without this an include guard cannot work: a header included from two files is expanded twice and whatever it declares -- typically a package -- is declared twice. |
| `0003-name-implicit-port-connection.patch` | `parser.y` | Add a `'.' any_identifier` production to `named_port_connection`, implementing the implicit `.name` port connection of 1800-2017 23.3.2.3 as shorthand for `.name(name)`. Bison reports no new conflicts. |
| `0004-wildcard-port-connection.patch` | `verilog_typecheck.cpp` | Expand `.*` (1800-2017 23.3.2.3) into ordinary named connections at typecheck time, connecting every port not named explicitly to a same-named net or variable in the instantiating scope. Previously it was parsed, ignored by the typechecker, and rejected by synthesis. |
| `0005-integral-types-without-a-width.patch` | `verilog_typecheck_expr.cpp` | Three related fixes for integral types that carry no bit-vector width. (a) `$clog2` is typed 32-bit signed rather than mathematical integer, per 1800-2017 20.8.1; without this `localparam int W = $clog2(N)` cannot be used as a width, because constant folding hands back an untyped constant that overwrites the declared type. (b) A size cast widens an `integer` operand before deciding its result type, so `WIDTH'($clog2(N))` is accepted. (c) A conditional expression whose branches are the same enum keeps that enum type, so `cond ? A : B` remains assignable to a variable of that enum, which 6.19.3 requires. |

Measured effect on the SystemVerilog benchmark used to develop them
(213 non-empty `.sv`/`.v` files, parse + typecheck):

| stage | files accepted (parse + typecheck) |
|---|---|
| upstream, unmodified | 167 / 213 (78%) |
| + `0001`, `0002` | 179 / 213 (84%) |
| + `0003` | 194 / 213 (91%) |
| + package headers in the compilation unit | 200 / 213 (94%) |

Patches `0004` and `0005` are about elaboration rather than parsing, and are
measured on modules instead of files: they take a design whose elaboration
stopped four modules below the top down to one that reaches deep into the
compute core, and they made a hand-written abstraction for one module
unnecessary by fixing the frontend instead.

## Not vendored

**Spot** (https://spot.lre.epita.fr) provides `ltl2tgba`, which EBMC invokes as
an external process to translate LTL into a Büchi automaton. Spot is
**GPL-3.0**. It is deliberately *not* included in this repository: EBMC calls
it as a separate program rather than linking against it, so no GPL obligation
attaches to this source tree. Install it separately if you need the automaton
path (`--buechi`) or the unbounded engines that depend on it; bounded model
checking of the SVA fragment does not require it.
