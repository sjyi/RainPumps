#!/usr/bin/env bash
# check_service.sh — report Rain Pumps systemd, Docker, and HTTP health status
#
# Exit codes:
#   0 — health OK and pumpd container running (or health OK without compose)
#   1 — health failed or container not running
#   2 — usage / missing dependencies only
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PUMPD_DIR="${PUMPD_DIR:-${SCRIPT_DIR}/pumpd}"
COMPOSE_FILE="${COMPOSE_FILE:-${PUMPD_DIR}/docker-compose.yml}"
SERVICE_NAME="${SERVICE_NAME:-rainpumps}"
HEALTH_URL="${HEALTH_URL:-http://localhost:8080/health}"
STATUS_URL="${STATUS_URL:-http://localhost:8080/api/status}"
LOG_DIR="${LOG_DIR:-${SCRIPT_DIR}/logs}"
WATCHDOG_STAMP="${LOG_DIR}/watchdog.last"

log() { printf '[check_service] %s\n' "$*"; }
ok() { printf '[check_service] OK   %s\n' "$*"; }
warn() { printf '[check_service] WARN %s\n' "$*"; }
fail() { printf '[check_service] FAIL %s\n' "$*"; }

OVERALL=0

print_systemd_unit() {
  local scope="$1"
  local unit="$2"
  if ! systemctl "${scope}" is-enabled "${unit}" >/dev/null 2>&1; then
    warn "systemd (${scope#--}): ${unit} not installed"
    return 1
  fi
  local active enabled
  active="$(systemctl "${scope}" is-active "${unit}" 2>/dev/null || echo unknown)"
  enabled="$(systemctl "${scope}" is-enabled "${unit}" 2>/dev/null || echo unknown)"
  if [[ "${active}" == "active" ]]; then
    ok "systemd (${scope#--}): ${unit} is ${active} (enabled: ${enabled})"
    systemctl "${scope}" status "${unit}" --no-pager -l 2>/dev/null | sed -n '1,4p' | while read -r line; do
      printf '         %s\n' "${line}"
    done
  else
    fail "systemd (${scope#--}): ${unit} is ${active} (enabled: ${enabled})"
    OVERALL=1
  fi
  return 0
}

check_systemd() {
  if ! command -v systemctl >/dev/null 2>&1; then
    warn "systemd not available — skipping unit check"
    return 0
  fi
  local unit="${SERVICE_NAME}.service"
  if systemctl is-enabled "${unit}" >/dev/null 2>&1; then
    print_systemd_unit "" "${unit}"
    return 0
  fi
  if systemctl --user is-enabled "${unit}" >/dev/null 2>&1; then
    print_systemd_unit "--user" "${unit}"
    if command -v loginctl >/dev/null 2>&1; then
      local linger
      linger="$(loginctl show-user "$(id -un)" -p Linger --value 2>/dev/null || echo unknown)"
      ok "user linger: ${linger}"
    fi
    return 0
  fi
  warn "no ${unit} unit (system or user) — stack may be started manually only"
}

check_docker_compose() {
  if ! command -v docker >/dev/null 2>&1; then
    warn "docker not installed — skipping container check"
    return 0
  fi
  if [[ ! -f "${COMPOSE_FILE}" ]]; then
    warn "compose file missing: ${COMPOSE_FILE}"
    return 0
  fi
  if ! docker compose -f "${COMPOSE_FILE}" ps --status running 2>/dev/null | grep -q pumpd; then
    fail "no running pumpd container (docker compose ps)"
    docker compose -f "${COMPOSE_FILE}" ps 2>/dev/null | sed 's/^/         /' || true
    OVERALL=1
    return 0
  fi
  ok "docker compose: pumpd container running"
  docker compose -f "${COMPOSE_FILE}" ps 2>/dev/null | sed 's/^/         /'
}

check_http_health() {
  if ! command -v curl >/dev/null 2>&1; then
    warn "curl not installed — skipping HTTP health"
    return 0
  fi
  local code body
  code="$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 "${HEALTH_URL}" 2>/dev/null || echo 000)"
  if [[ "${code}" == "200" ]]; then
    ok "HTTP health ${HEALTH_URL} → ${code}"
  else
    fail "HTTP health ${HEALTH_URL} → ${code}"
    OVERALL=1
    return 0
  fi

  body="$(curl -sf --max-time 10 "${STATUS_URL}" 2>/dev/null || true)"
  if [[ -n "${body}" ]] && command -v python3 >/dev/null 2>&1; then
    printf '%s' "${body}" | python3 -c "
import json, sys
try:
    d = json.load(sys.stdin)
except Exception:
    sys.exit(0)
rain = d.get('rain') or {}
pumps = d.get('pumps') or []
on = sum(1 for p in pumps if p.get('device_on'))
print(f'         rain: {\"raining\" if rain.get(\"is_raining\") else \"dry\"} '
      f'(source={rain.get(\"source\", \"?\")}, confidence={rain.get(\"confidence\", \"?\")})')
print(f'         pumps: {on}/{len(pumps)} ON')
cur = d.get('current')
if cur:
    print(f'         current: {cur.get(\"description\", \"?\")} '
          f'@ {cur.get(\"fetched_at\", \"?\")[:19]}')
" 2>/dev/null || true
  fi
}

check_watchdog() {
  local found=0
  if [[ -f "/etc/cron.d/${SERVICE_NAME}" ]]; then
    ok "watchdog cron: /etc/cron.d/${SERVICE_NAME}"
    found=1
  fi
  if crontab -l 2>/dev/null | grep -q 'rainpumps_watchdog.sh'; then
    ok "watchdog cron: user crontab entry present"
    found=1
  fi
  if [[ ${found} -eq 0 ]]; then
    warn "watchdog cron not found (optional unless you ran start_service.sh)"
  fi
  if [[ -f "${WATCHDOG_STAMP}" ]]; then
    ok "last successful watchdog check: $(cat "${WATCHDOG_STAMP}" 2>/dev/null)"
  fi
}

main() {
  log "Rain Pumps status check"
  log "Project: ${SCRIPT_DIR}"
  echo ""
  check_systemd
  echo ""
  check_docker_compose
  echo ""
  check_http_health
  echo ""
  check_watchdog
  echo ""
  if [[ ${OVERALL} -eq 0 ]]; then
    log "Summary: healthy"
  else
    log "Summary: problems detected (exit 1)"
  fi
  exit "${OVERALL}"
}

main "$@"
