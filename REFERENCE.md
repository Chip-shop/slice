# Command reference

See [README.md](README.md) for installation and platform requirements, and
[src/README.md](src/README.md) for the purpose of each source file.

## Generate once, check separately

An SBY task identifies the source specification, RTL files and starting module.
Generate a reusable bundle without running a verification engine:

```sh
build/veval lower test/workflow/sby.sby --out /tmp/veval-lowered
```

Add `-j16` (or `-j 16`) to use up to 16 workers during lowering. Independent
modules are synthesized in dependency order; properties are then lowered
independently against the shared design. Dependency analysis, Job construction
and database encoding also use this limit. Query indexes are built after bulk
insertion; SQLite sort helpers share the same worker budget where supported by
the installed SQLite build. Results are merged deterministically.
The default is one worker. The same option works with `transport`.

Preprocessing, parsing, type binding, Yosys environment analysis and SQLite
writes remain serial. Interface designs and external package functions use
serial module synthesis. `-j` does not change solver concurrency or budgets.
Changing the worker count does not invalidate an existing lowering bundle.

Plain generated files without preprocessing syntax can be parsed directly,
avoiding a second token-by-token copy of Verilog. Comment continuations, inline
comments and unusual EOF cases retain preprocessing. For elaborated Yosys
netlists, the environment audit reads only queried subtrees and their ancestors;
adjacent modules are read as interfaces. Other source layouts retain the full
audit. This private audit view does not change the RTL used for proof checks.

The bundle stores the frozen inputs, generated specifications and check
metadata in `inputs/`, `lowering.sqlite` and `manifest.json`. It does not
pre-create one `.sby` file per property. Checks materialize the inputs they
need when they start.

The `.sby` script must specify an existing top module with `prep -top TOP`.
The `lower` and `check` inputs accept module declarations only and reject
SystemVerilog packages with an explicit error.

To check the selected local properties:

```sh
build/veval check test/workflow/sby.sby --lowering /tmp/veval-lowered \
  --out /tmp/veval-checked --strategy deepest --property p_clear_zeroes
```

`--strategy` accepts `auto`, `deepest`, `all-depth` or `top`.
`auto` and `deepest` check the deepest available landing on every generated
branch, even when sibling branches stop at different depths. `auto` also
checks Top-only sources; `deepest` excludes Top. A completed branch does not
skip the other selected checks.
After a counterexample, `auto` runs an independent check at the next available
ancestor, continuing below Top until a proof or an inconclusive check. Each
module keeps its own result; no source verdict is inferred. Use `top` to check
the starting DUT. `deepest` and `all-depth` keep their fixed selections.
`--placement single-path|split` controls the generation policy.
The corresponding SBY options are `veval_strategy` and `veval_placement`;
command-line values take precedence. Repeated `--property`
options select assertions while retaining source assumptions and reset
contracts. `--resume` continues the same output directory.

For independent engine checks on an existing bundle:

```sh
build/consflow_check --bundle /tmp/veval-lowered --out /tmp/veval-kind \
  --select deepest --property p_clear_zeroes --method kind \
  --depths 5,10,20 --timeout 600 --memory 8 --workers 2
```

Use `--method pdr` to select PDR, or `--select top|all-depth|all` to change
the checked locations. On macOS use `--memory 0`; see the README for the
Linux memory-accounting boundary. `--list` shows the selected checks.
`--keep-work` retains the generated SBY files and logs; otherwise scratch
inputs are removed after each check. Outcomes remain in SQLite/CSV.
These are local engine verdicts: a local counterexample alone does not
establish a counterexample to the source property.

Use `veval lower --help`, `veval check --help` and `consflow_check --help`
for the options implemented by the installed build.

## Generator and inspection commands

`transport` is the lower-level generator. It writes module-local properties
and propagation records; it does not perform verification.

```sh
build/veval transport test/tools/computed_unit.sv --top computed_unit \
  --out /tmp/veval-products --log /tmp/veval-log
```

Lowering rewrites symbolic expressions using RTL connections. The separate mapping-inference
and incremental-BMC research prototypes are no longer built or dispatched by Veval.
Legacy configuration keys remain readable for saved runs; enabling inference is rejected.
Ordinary symbolic substitution and simplification remain enabled.

`--log-format sqlite` omits duplicate JSON exports. Tier2 explanation notes are optional;
`--tier2-notes` enables them. See `veval --help` for the current generator
options.

| Command | Purpose |
|---|---|
| `sigma` | Inspect the elaborated port connection map. |
| `reach` | Inspect signal reachability through the hierarchy. |
| `inspect-sva` | Inspect the shared assertion encoding. |
| `contracts` | Export environment facts supplied by constant connections. |
| `freex` | Normalize synthesis don't-care values into independent inputs. |

The shared SVA compiler is in `src/frontend/sva`. It produces monitors used by lowering
and SBY. Its state machines encode assertions; they are not a separate
embedded proof engine.

## Removed commands and retained dependencies

The old embedded EBMC commands `prove`, `evaluate`, `transport --prove`,
`--validate-premises`, `--redeem` and `check --inprocess-prove` are removed
and return a migration message. The historical `automaton` spelling remains
an unadvertised alias for `inspect-sva`.

The patched hw-cbmc RTL/SVA frontend is still required. The separate EBMC
executable can still be selected through the external engine adapter.
Existing `consflow_*` executable names, saved record schemas and reason codes
remain compatibility interfaces. See [scripts/README.md](scripts/README.md)
for the remaining automation and historical result readers.

## Licence and attribution

This project uses **hw-cbmc/EBMC** and **CBMC** by Daniel Kroening and
contributors under the BSD 3-clause licence. Their original notices are kept
under `src/frontend/hw_cbmc/` and `src/util/cbmc/`; pinned revisions and local
patches are described in [the import guide](src/frontend/hw_cbmc/README.md).

The vendored **SymbiYosys** uses the ISC licence, with its notices retained
in [COPYING](third_party/sby/COPYING). Original work in this repository uses
the BSD 3-clause licence; see [LICENSE](LICENSE).
