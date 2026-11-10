# Pilot runs on our machine (2026-11-10)

Machine: AMD Ryzen Threadripper 7970X (32 cores). Same scripts as in this directory. Use these numbers only to check that your setup behaves the same way; your times will differ.

## Size sweep, one property

`plena_isa_chip_matrix.m_mm__read_orientation`, k-induction (`ENGINE=kind`).

| Size | Strategy | engine_verdict | status | engine_s | Engine memory | lowering_s | Lowering memory |
|---|---|---|---|---|---|---|---|
| 8 | deepest | proved | verified | 12 | 5.7 GB | 160 | 10.0 GB |
| 8 | top | proved | verified | 504 | 19.4 GB | 257 | 10.0 GB |
| 16 | deepest | proved | verified | 18 | 9.4 GB | 491 | 17.5 GB |
| 16 | top | proved | unknown (see README) | 674 | 31.9 GB | 317 | 17.7 GB |

What we see so far:

- Both Top and Deepest grow from size 8 to 16, Top from 504 s to 674 s and Deepest from 12 s to 18 s. For this property the module that Deepest checks (`data_flow_init`) is not independent of the size.
- Lowering itself grows faster than the check: 160 s to 491 s, and 10 GB to 17.5 GB. Expect size 64 to need on the order of an hour and tens of GB for lowering alone.

Sizes 32 and 64 were not run here.

## PDR on decode properties, size 8

One property with all four combinations, `plena_isa_chip_decode_m.m_mm__decode_operands`:

| Engine | Strategy | engine_verdict | engine_s |
|---|---|---|---|
| k-induction (main experiment) | deepest | no proof (BMC pass) | about 500 |
| k-induction (main experiment) | top | timeout (1 h) | 3600 |
| `abc pdr` | deepest | **proved** (unbounded) | 21 |
| `abc pdr` | top | no result; stopped by the deadline after 4104 s of engine time | 4104 |

Six more properties with `ENGINE=pdr`, deepest, six runs in parallel:

| Property | k-induction (main experiment) | `abc pdr`, engine_verdict | engine_s |
|---|---|---|---|
| `h_prefetch_m__decode_destination` | BMC pass | proved | 33 |
| `m_bmm__decode_modes` | BMC pass | proved | 34 |
| `s_add_int__decode_operands` | BMC pass | proved | 33 |
| `v_add_vv__decode_destination` | BMC pass | proved | 39 |
| `c_break__decode_destination` | BMC pass | no result; the whole command hit its 3600 s deadline after 2569 s of engine time | 2569 |
| `m_tmv__decode_destination` | counterexample | refuted | 33 |

Notes:

- The last row is a property with a known RTL bug. PDR must still refute it, and it does.
- `c_break__decode_destination` did not finish. Expect a few of the 105 to behave like this; report them as they are.
- In `run_all.sh` the Deepest runs get a whole-command deadline of `3 x LIMIT`, so a slow preparation does not cut the engine short as it did in this pilot.

## Self-test value

`plena_isa_chip_decode_m.m_tmv__decode_destination`, size 8, deepest, k-induction: `refuted`, engine about 15 s, at instance `u_dut.decoder_init`.
