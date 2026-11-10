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

## PDR on one decode property, size 8

`plena_isa_chip_decode_m.m_mm__decode_operands`.

| Engine | Strategy | engine_verdict | engine_s |
|---|---|---|---|
| k-induction (main experiment) | deepest | no proof (BMC pass) | about 500 |
| k-induction (main experiment) | top | timeout (1 h) | 3600 |
| `abc pdr` | deepest | **proved** (unbounded) | 21 |
| `abc pdr` | top | still running when this file was written | |

## Self-test value

`plena_isa_chip_decode_m.m_tmv__decode_destination`, size 8, deepest, k-induction: `refuted`, engine about 15 s, at instance `u_dut.decoder_init`.
