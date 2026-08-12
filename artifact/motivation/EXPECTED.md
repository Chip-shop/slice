# Reference numbers (frozen from our measurement runs, 2026-08-12)

Machine: 250 GB RAM server (the nominal 256 GB is physically unreachable),
swap present but verifiably untouched (SwapFree column of the samplers),
arms strictly serial, cap 200 GB (`min(200, MemAvailable-30)` at launch),
prove timeout 1200 s (depths 0-1) / 600 s (depths 2-4). Binary: commit
`12f9a07`. All verdicts below are for `rvvcore_decode_map_vadd`; the
`vadd_vi`/`vadd_vx` siblings rode along in every run and landed within
~1-2% of the same times.

## Per-depth attempt time and peak RSS

| depth | instance | verdict | attempt wall | peak RSS (whole invocation) |
|---|---|---|---|---|
| 0 (with assumes) | u_dut : RvvCore | proved (k-induction, k=10; 49 environment constraints + 1 derived premise) | 319.1 s | 77477680 kB = 77.5 GB |
| 0 (no assumes) | u_dut : RvvCore | proved (k-induction, k=10; 0 environment constraints) | 324.4 s / 325.3 s (see caveat) | 75787680 kB = 75.8 GB (see caveat) |
| 1 | u_dut.backend | proved (k-induction, k=10; 0 environment constraints + 3 derived premises) | 315.8 s (wrapper run) / 320.0 s (direct run) | 76186576 kB = 76.2 GB (direct run) |
| 2 | ...u_decode_de1 | proved (k-induction, k=10; 0 environment constraints) | 32.28 s / 32.32 s (full-spec runs); 31.84 s (standalone d2 arm) | 4.1 GB (standalone d2 arm) |
| 3 | ...DECODE_UNIT[0].u_decode_unit | proved (k-induction, k=10; 0 environment constraints) | 17.88 s / 18.48 s; 18.43 s (standalone d3 arm) | 3.1 GB (standalone d3 arm) |
| 4 | ...u_ari_decode | proved (k-induction, k=10; 0 environment constraints) | 8.70 s / 8.95 s; 9.50 s (standalone d4 arm) | 2.3 GB (standalone d4 arm) |

Where several times are given, the first is from the depth-0 wrapper
invocation (which re-decides every level on the way down; ledger
`arm5_chip`), the second from the direct spec-top invocation (ledger
`baseline200`), and the third from this artifact's own standalone
per-depth arm (which is where the per-depth peak-RSS column comes from).
All were run serially; treat agreement within a few percent as
reproduction.

Whole-invocation reference records:

- depth-0 wrapper run (`d0_with` shape): total wall 37:22, `/usr/bin/time`
  MaxRSS 77477680 kB (= 77.5 GB; the 1 Hz session sampler peaked at
  81.5 GB, which additionally counts short-lived helper processes).
- direct spec-top run (`d1_backend` reference): total wall 27:08, MaxRSS
  76186576 kB (= 76.2 GB). That invocation also carried a control property
  and an sby escalation attempt (refused in milliseconds), which do not
  move the numbers.

Caveat on the depth-0 no-assumes row: the recording run was accidentally
launched twice in parallel (both copies wrote the same ledger, the second
truncating the first's `/usr/bin/time` block). Both copies proved the
chip landing -- 324.4 s and 325.3 s, i.e. the two racing invocations
replicate each other within 0.3% -- and the surviving MaxRSS block reads
75.8 GB at a 190 GB cap, but treat the row as provisional until a clean
serial rerun confirms it. The qualitative reading is already stable: at
depth 0 dropping all 49 authored assumptions barely moves cost
(319 s / 77.5 GB with, ~325 s / ~76 GB without) -- the model build, not
the premise set, is what depth 0 costs.

## The 32 GiB behaviour (graceful degradation -- also a reference result)

From the frozen 32 GiB-cap ledger (2026-08-10 compose baseline): at
depth 1 the attempt aborts inside the tool's memory cap --
`unknown`, detail "memory cap 32G -- the attempt failed; std::bad_alloc",
after 162-167 s -- while depths 2-4 decide in the same seconds as above.
Depth 0 behaves like depth 1 (its model strictly contains the backend's).
If you run `./run_ladder.sh --cap 32`, this is what a correct reproduction
looks like: the abort is the datum, not a failure of the artifact.

## Flattened lines (netlist subtree method; recomputed by make_table.py)

| instance | lines |
|---|---|
| chip (RvvCore) | 620319 |
| backend | 615235 |
| decode | 88682 |
| decode unit | 44330 |
| ari decode | 14346 |

## Sanity thresholds for a reproducer

- Verdicts must match exactly (`proved`, k-induction, k=10, at every level;
  any refutation anywhere in this ladder is a soundness alarm, not noise --
  the child proofs carry zero environment constraints).
- Times scale with your machine; the SHAPE is the result: depths 0-1 in
  minutes at ~76-78 GB peak, depths 2-4 in seconds at laptop-scale memory,
  and the depth-2 to depth-4 times roughly halving per level.
- Premise counts are structural, not machine-dependent: 49+1 at depth 0
  (with assumes), 0+3 at depth 1, 0 below.
