# Test-only reference solver

CBMC's bit-vector encoder and MiniSat check the semantics of generated SVA
monitors against known-answer traces. Only `test_safety_monitors`,
`test_local_monitors`, `test_local_repetitions` and `consflow_sva_crosscheck`
link this library. No production executable or plugin links it.

CBMC: revision `7483d0de40b2f39850f4f5ba5dd9c6e38f959e31`,
[BSD-4-Clause](LICENSE.cbmc). MiniSat: 2.2.1, [MIT](LICENSE.minisat).
Original author headers are retained. This is reference test infrastructure,
not a Veval verification engine.
