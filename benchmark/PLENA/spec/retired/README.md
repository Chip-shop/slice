# Retired specifications

Kept rather than deleted so the version ledger in the paper can point at
something.

`vector_machine_spec.sv` was a second, earlier specification of
`vector_machine`, which `vmachine_spec.sv` also covers -- two specifications
for one module, written at different times, with disjoint naming schemes
(`p_*` against `vm_*`). Nothing in the corpus caught it; enumerating every
root constraint for the classification table did.

It is retired rather than merged because `vmachine_spec.sv` is the one every
experiment used. Its nine constraints are not in the frozen corpus and must
not be counted in any total.
