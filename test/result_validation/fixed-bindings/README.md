Reader fixture from Coral's saved `rvvcore_reset_no_lsu_request` attempt,
`20261014T210826Z-861743-d21e76`. The Result path is recorded in records.json.
The two premises and typed input equalities are copied from that Result and
its lowering database. Source bindings are copied from source_bindings in
the same database: the real backend ties trap_valid_rvs2rvv low and
wr_vxsat_ready high. The sigma printer emits Boolean cast notation, while
the generated SVA uses one-bit binary literals. No new RTL or property is
invented, and no solver is invoked by this reader test.
