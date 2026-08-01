# Fixes to tiny-tpu

Same arrangement as the other benchmarks' `rtl/`: the design is not tracked
here, the edits are. Put a checkout — or just its `src/` subtree, under the
same relative path — at `src/` beside this file, and apply the patch with
`patch -p1` from the checkout root.

| patch | what |
|---|---|
| `0001-pe-async-reset-condition.patch` | `always_ff @(posedge clk or posedge rst)` whose reset arm tests `rst \|\| !pe_enabled`. Only `rst` is in the event list, so `!pe_enabled` cannot be matched to it (1800-2017 9.4.2.3) and slang rejects the block. Split into an asynchronous `rst` arm and a synchronous `!pe_enabled` arm assigning the same constants. Behaviour is identical; the original was relying on a tool that accepts the malformed form. |

No exclusions: all 16 sources elaborate.
