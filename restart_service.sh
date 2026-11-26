#!/usr/bin/env bash
# restart_service.sh — stop and start Rain Pumps (systemd unit or Docker stack)
#
# If rainpumps.service is installed, uses systemctl restart (ExecStop → ExecStart).
# Otherwise runs stop_system.sh then start_system.sh.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SERVICE_NAME="${SERVICE_NAME:-rainpumps}"
BUILD="${BUILD:-0}"

log() { printf '[restart_service] %s\n' "$*"; }
die() { log "ERROR: $*"; exit 1; }

restart_systemd() {
  local scope=("$@")
  log "Restarting ${SERVICE_NAME}.service (${scope[*]})"
  systemctl "${scope[@]}" restart "${SERVICE_NAME}.service"
  systemctl "${scope[@]}" status "${SERVICE_NAME}.service" --no-pager -l 2>/dev/null | sed -n '1,6p' || true
}

restart_docker_only() {
  [[ -x "${SCRIPT_DIR}/stop_system.sh" ]] || die "stop_system.sh not found"
  [[ -x "${SCRIPT_DIR}/start_system.sh" ]] || die "start_system.sh not found"
  log "No systemd unit — restarting Docker stack directly"
  "${SCRIPT_DIR}/stop_system.sh"
  BUILD="${BUILD}" "${SCRIPT_DIR}/start_system.sh"
}

main() {
  if ! command -v systemctl >/dev/null 2>&1; then
    restart_docker_only
    return 0
  fi

  local unit="${SERVICE_NAME}.service"
  if systemctl is-enabled "${unit}" >/dev/null 2>&1 \
    || systemctl is-active "${unit}" >/dev/null 2>&1; then
    restart_systemd ""
    return 0
  fi
  if systemctl --user is-enabled "${unit}" >/dev/null 2>&1 \
    || systemctl --user is-active "${unit}" >/dev/null 2>&1; then
    restart_systemd --user
    return 0
  fi

  restart_docker_only
}

log "Rain Pumps restart"
main "$@"
log "Done — run ${SCRIPT_DIR}/check_service.sh to verify"
