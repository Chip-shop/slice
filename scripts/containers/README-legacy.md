> Historical Python runtime. Use the sibling README for current native commands.

# Fixed experiment image

This packages the installed campaign runtime: the same native executables,
Python 3.9, pyslang, Yosys/plugins, SBY, solvers and their shared libraries.
It does not rebuild the measured binaries or include experiment results in the
image. It is a runtime snapshot, not a from-source dependency installer.

The image includes a small frozen source/Git snapshot for the existing runner's
version queries. Host source, Git metadata and build directories are never
mounted. The source checkout can therefore be edited, committed or switched
without changing the runtime used inside the image.

Build with the campaign's interpreter while the campaign is idle:

```bash
/usr/bin/python3 -B scripts/containers/build_runtime.py \
  --run experiment/isca-20261014-01 \
  --out experiment/container-runtime-20261019 \
  --tag localhost/consflow-eval:a2b77c8-20261019
```

The builder verifies the recorded runtime once, copies its exact bytes, and
builds a Docker-format image using local files only. The temporary image context
is deleted after a successful build. Small build receipts remain under `--out`.
Podman images live in `experiment/container-store/`, with runtime state in
`experiment/container-runroot/`. The helpers select these paths automatically,
including when `docker` is Podman's compatibility wrapper. No redundant image
tar archive is written. Existing global images and containers are not pruned.

To transfer the image to another machine, export it explicitly when needed:

```bash
podman --root "$PWD/experiment/container-store" \
  --runroot "$PWD/experiment/container-runroot" save --format docker-archive \
  --output experiment/consflow-eval.tar localhost/consflow-eval:a2b77c8-20261019
# On a machine with Docker: docker load --input consflow-eval.tar
```

Check the paused campaign without writing it or starting a solver:

```bash
/usr/bin/python3 -B scripts/containers/run_runtime.py \
  --image localhost/consflow-eval:a2b77c8-20261019 \
  --run experiment/isca-20261014-01 --check
```

Explicitly continue, after container acceptance:

```bash
/usr/bin/python3 -B scripts/containers/run_runtime.py \
  --image localhost/consflow-eval:a2b77c8-20261019 \
  --run experiment/isca-20261014-01 --resume
```

`--resume` first checks the existing queue, releases only the gate named in the
scheduled Coral pause receipt, records the image ID and starts the existing
continuation workflow. Completed measurements are skipped; PLENA all-depth,
all-depth qualification and direct remain in the existing order. Use this
command in `cons-exp:astra-eval`; packaging/testing alone does not resume it.

The launcher mounts the current campaign writable (read-only for `--check`) and
the reused generation directory read-only, at their recorded image paths.
The fixed build below the image's `experiment/` is left visible. Never mount the
entire host repository or `experiment/` over the image. Image root files are
read-only, networking is disabled and the process namespace is private.
The cgroup namespace is shared for the existing resource sampler to see ancestor
limits; neither host PID access nor privileged mode is used.

On this host `docker` is a Podman wrapper. The helper uses rootless Podman by
default (`--userns=keep-id`). The builder requires Podman. A real Docker engine
can be selected in the launcher with `--engine docker`, after loading the image
into Docker's own store; this machine tests Podman only.
The image is Linux x86-64 and preserves the campaign's internal absolute paths.

Small sourced validation, with its output separated from the real campaign:

```bash
/usr/bin/python3 -B scripts/containers/run_runtime.py \
  --image localhost/consflow-eval:a2b77c8-20261019 \
  --out experiment/container-runtime-20261019/acceptance -- \
  /usr/bin/python3 -B test/tools/evaluation_remeasure_check.py \
  --out /home/magna/Projects/research/veval/experiment/container-runtime-20261019/acceptance/flow \
  --build /home/magna/Projects/research/veval/experiment/lean-20261014/build
```

Image identity is an execution-environment boundary. Keep the prior runtime
cohorts and container measurements identifiable; identical executable bytes do
not by themselves establish identical wall times. No extra machine-wide memory
cap or altered solver budget is added by the launcher.
