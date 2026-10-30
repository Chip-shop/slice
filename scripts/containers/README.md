# Native runtime container

The Bash builder packages installed C++ tools, Bash launchers, the OSS CAD Suite,
cvc5, Spot and libraries. It retains upstream SBY's interpreter, with no own
Python runtime or pyslang. It runs no experiments. Binary hashes and source
revision/status are recorded beside the image receipt; a dirty build is disclosed.

```bash
make build
make container-build ARGS='--tag localhost/consflow:native --out experiment/native-image'
```

`--stage-only` prepares the context without building. Podman is the tested
builder; `--engine docker` selects Docker when installed. Images live in
`experiment/container-store`, runtime state in `experiment/container-runroot`.
The temporary context is removed after a successful build.

```bash
make container-run ARGS='--image localhost/consflow:native --run experiment/native-example --memory-gb 8 -- /usr/bin/bash scripts/experiments/evaluate.sh run --run experiment/native-example --arm local'
make container-run ARGS='--image localhost/consflow:native --run experiment/native-example --check'
```

The launcher resolves the image to an immutable ID. Only experiment data is
mounted, leaving image code intact. Root is read-only and networking disabled.
`--memory-gb` is the aggregate hard ceiling, with no swap. For parallel work,
also pass the scheduler's matching pool arguments. `--check` reads the saved
summary without starting work; `--resume` resumes local. Use an explicit command
for other arms.

Native batch execution does not require systemd in the container. The separate
host `veval check` command uses a user systemd manager; this container does not
mount that socket. See [experiment phases](../experiments/README-artifact.md).

Frozen historical images keep their old launcher. Their original packaging
commands are in [README-legacy.md](README-legacy.md); do not substitute the new
runtime into historical measurements.
