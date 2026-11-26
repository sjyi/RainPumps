#!/usr/bin/env bash
# Wait until the Docker daemon accepts commands (user units cannot Requires=docker.service).
set -euo pipefail
max_attempts="${1:-90}"
sleep_sec="${2:-2}"
attempt=0
while [[ ${attempt} -lt ${max_attempts} ]]; do
  if docker info >/dev/null 2>&1; then
    exit 0
  fi
  attempt=$((attempt + 1))
  sleep "${sleep_sec}"
done
echo "Docker not ready after $((max_attempts * sleep_sec))s" >&2
exit 1
