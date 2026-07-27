# benchmark/

Material to run the tools against. Two kinds, kept apart on purpose.

## Tracked: our own SVA corpus

`sva/` is written for this project and tracked in git under the repository's
BSD 3-clause licence. It exists to answer one question that everything else
depends on: **which SystemVerilog assertions actually become automata?**

The conversion path is `SVA -> LTL -> Buechi`, and the SVA-to-LTL step covers
a fragment, not the whole language. The corpus walks that fragment
construct by construct so the boundary is a measured table rather than an
assumption. It doubles as the regression suite for the frontend and the
automaton lifter.

```sh
scripts/sva_coverage.sh          # build the table
```

## Untracked: third-party designs

Real RTL lives here too, but **is not tracked in git** — see the repository
`.gitignore`. That is a licensing decision, not an oversight:

| design | where it comes from | why it is not tracked |
|---|---|---|
| `plena/` | AICrossSim PLENA, an open ML accelerator. Obtained privately ahead of its public release. | No `LICENSE` anywhere in the tree, no licence statement in its README, and the upstream repository is not public. As of writing only the group's simulator has been open-sourced, so the RTL carries no grant to redistribute. Committing it here would publish someone else's unreleased work. |

Populate it yourself:

```sh
mkdir -p benchmark/plena
cp -r /path/to/PLENA_RTL/src                        benchmark/plena/src
mkdir -p benchmark/plena/include
cp /path/to/PLENA_RTL/artifact/oracle_includes/*.svh \
   /path/to/PLENA_RTL/artifact/oracle_includes/*.vh benchmark/plena/include/
```

Nothing in the build or the test suite requires it. The tests use small
designs written inline, so a checkout without `benchmark/plena` is a normal,
fully working state.

Note that `plena/src/memory/HBM/TileLink_Lib/` and
`plena/src/memory/*_sram/rtl/prim_*` are themselves vendored lowRISC/openip
code carrying `SPDX-License-Identifier: Apache-2.0`. Those files *are*
redistributable, and are the ones that stress the frontend hardest — macro
token pasting, `.*` port connections, package-scoped types. If a tracked
third-party design is wanted later, taking them from lowRISC upstream
directly is the clean route.

## Adding a design

Anything permissively licensed can be tracked: Ibex and OpenTitan
(Apache-2.0), PicoRV32 (ISC), VeeR (Apache-2.0). Copy the licence text in
alongside it and record the upstream URL and commit, the same way
`third_party/hw-cbmc/PROVENANCE.md` does. Anything without a licence goes in
untracked, with a row in the table above saying so.
