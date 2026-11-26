#!/usr/bin/env bash
# rebuild_system.sh — stop the Docker stack, rebuild images, and start again
#
# Does not change systemd or cron; use restart_service.sh to cycle the systemd unit.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PUMPD_DIR="${PUMPD_DIR:-${SCRIPT_DIR}/pumpd}"

log() { printf '[rebuild_system] %s\n' "$*"; }
die() { log "ERROR: $*"; exit 1; }

[[ -x "${SCRIPT_DIR}/stop_system.sh" ]] || die "stop_system.sh not found or not executable"
[[ -x "${SCRIPT_DIR}/start_system.sh" ]] || die "start_system.sh not found or not executable"

log "Stopping pumpd stack"
"${SCRIPT_DIR}/stop_system.sh"

log "Rebuilding and starting pumpd stack"
BUILD=1 "${SCRIPT_DIR}/start_system.sh"

log "Rebuild complete"
