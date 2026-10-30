#!/usr/bin/env bash
# Shared local container-store selection. Never touches another project's store.
container_engine() {
  local executable=$1 version
  version=$("$executable" --version)
  engine=("$executable")
  is_podman=false
  if [[ ${version,,} == *podman* ]]; then
    is_podman=true
    engine+=(--root "$root/experiment/container-store" --runroot "$root/experiment/container-runroot")
  fi
}
