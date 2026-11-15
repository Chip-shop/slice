# Unavailable baseline Jobs on gala2

The first launch used frozen kit e6e8ca8, tool 355d529 plus the three frozen patches,
GCC 12.4, and a PLENA N=8 design byte-identical to the frozen design. All input
SHA256 checks passed. All 17 distinct specification IDs completed lowering at
2026-11-15T18:00:43Z (the README estimate said 16).

`prepare_cases.py` then exited 1 on the six matrix `*__read_bases` properties:
`no top Job for plena_isa_chip_matrix.u_dut`. Their lowering log explicitly says
`not converted -- <source_entry>: DISABLE-IFF-WINDOW: ... Refused until the encoding
is ruled on`. The frozen reference already lists these six as not-lowered with
no baseline reference. Neither KI nor PDR has a Job for these properties.

The local harness correction handles only missing baseline Jobs accompanied by an
explicit translator refusal in the original lowering log. Such rows remain in
the 198-row cases/results tables with the original reason, baseline conclusion
`unsupported`, engine codes `-`, and blank times/memory. No solver is launched for
them and no run receipt is fabricated. Any unexplained missing Job, or a Job
missing for only one engine, still fails preparation. Comparison reports no-reference
when craftm has none; an unsupported check is not a proof/counterexample disagreement.

The remaining cases keep their original row numbers, Job paths, CPU scheduling,
engine settings, timeouts and memory limits. Validation against the first
198-row cases table found every pre-existing field unchanged: 188 landing checks,
192 available baseline checks, and exactly six refused baseline checks. Input
hashes and the compiled binary manifest were rechecked after the harness change.

No specification, RTL, frozen patch, reference table or compiled tool source was
changed. The corrected files are the benchmark's Python preparation, scheduling,
collection and comparison scripts; this is separate from the measured tool.
Original failure logs remain under
`/home/leiqi/plena-experiment/full-1115-e6e8ca8/`.
