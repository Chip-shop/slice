# SVA fragment corpus

One question: **which SystemVerilog assertions become automata?**

`veval` transports a property by converting it to a Buechi monitor and
renaming the monitor's atoms. That conversion runs `SVA -> LTL -> Buechi`, and
the SVA-to-LTL step covers a fragment of the language rather than all of it.
Everything built on top inherits that fragment as its expressiveness ceiling,
so it needs to be a measured table, not an assumption.

Each file takes one family of constructs and asserts a batch of properties
over the same free inputs. Nothing drives the signals: the verdict is not the
point, only whether the property converts. One family per file so that a
parse error in one construct does not hide the rest.

```sh
scripts/sva_coverage.sh              # rebuild the table
```

| file | family |
|---|---|
| `boolean.sv` | plain boolean properties, `always`, `not`, `disable iff` |
| `implication.sv` | `\|->`, `\|=>`, nested and guarded |
| `delay.sv` | `##0`, `##n`, `##[a:b]`, `##[a:$]` |
| `repetition.sv` | `[*n]`, `[*a:b]`, `[->n]`, `[=n]` |
| `sequence_ops.sv` | `and`, `or`, `intersect`, `within`, `throughout`, `first_match` |
| `property_ops.sv` | `until`, `s_until`, `until_with`, `eventually`, `nexttime`, `if/else` |
| `sampled.sv` | `$past`, `$rose`, `$fell`, `$stable`, `$changed`, `$onehot` |
| `named.sv` | named sequences and properties, sequence arguments, local variables |
