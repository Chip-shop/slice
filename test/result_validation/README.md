This is a reader fixture copied from the Tiny TPU experiment, not invented RTL
and not a new solver result. The hardware shape is the existing tiny-tpu
`unified_buffer` instance. The generated wrapper is preserved byte for byte.

Source: `isca-eval-20261004-v1`, run `isca-20261004-01`, local work item
`b83ebab45c7aa4a0b6242b1f`, first attempt `20261004T155739Z-2806604-e69225`.
`saved-result.json` and `saved-job.json` retain that attempt's records. The three
log files contain only original rows for `tpu_spec.u_dut.ub_inst`; transport
rows retain only the property, instance, and arrival fields consumed here.

The test copies these documents to a temporary directory and changes only
runtime paths. Controlled negative cases deliberately change a target,
premise set, clock, reset, or proof method in the copies. Graph fixtures and
the frontend test process are control data, not hardware verification evidence.
No backend is invoked. No saved hashes are recalculated or validated.
