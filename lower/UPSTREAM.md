# ConsFlow vendor note

This directory is vendored from `/home/magna/Projects/research/Consflow` at
commit `0962fb6`.

The requested `git subtree` import could not be used because this checkout's
Git installation has no `subtree` subcommand and this implementation is not
allowed to create a commit. The tracked source was therefore imported with
`git archive 0962fb6` instead. `bin/consflow-lower` is the veval seam: it
keeps the upstream evaluator intact and emits the `consflow-lowering/2`
records consumed by transport.

The upstream unit suite is not part of the seam's pass/fail result. At this
vendor revision, `python3 -m pytest lower/test -q --ignore=lower/test/failure
--ignore=lower/test/old` reports `20 failed, 75 passed, 18 skipped, 58 errors`:
the errors are missing `benchmark/example/decodef.sv` fixtures. `make
lower-test` records this known baseline before running the veval seam tests;
it does not repair or suppress the upstream failures.
