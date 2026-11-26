#!/usr/bin/env bash
# Run full pumpd system regression tests and write a results summary for doc/.
#
# Usage (from anywhere):
#   /path/to/RainPumps/doc/run_system_regression.sh
#
# Or from repo root:
#   ./doc/run_system_regression.sh
#
# Exit code: 0 if all tests pass, non-zero otherwise.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
PUMPD_DIR="${REPO_ROOT}/pumpd"
RESULTS_MD="${SCRIPT_DIR}/system-regression-results.md"
LOG_FILE="${SCRIPT_DIR}/system-regression-last-run.log"
TIMESTAMP="$(date -Iseconds)"

log() { printf '%s\n' "$*"; }

if [[ ! -d "${PUMPD_DIR}" ]]; then
  log "ERROR: pumpd directory not found at ${PUMPD_DIR}"
  exit 2
fi

cd "${PUMPD_DIR}"

if ! command -v python >/dev/null 2>&1; then
  log "ERROR: python not found"
  exit 2
fi

log "Running system regression at ${TIMESTAMP}"
log "Working directory: ${PUMPD_DIR}"

set +e
python -m pytest tests/ \
  --tb=line \
  -q \
  --durations=10 \
  2>&1 | tee "${LOG_FILE}"
PYTEST_EXIT=${PIPESTATUS[0]}
set -e

PASSED_LINE="$(grep -E '[0-9]+ passed' "${LOG_FILE}" | tail -1 || true)"
FAILED_LINE="$(grep -E 'FAILED|failed' "${LOG_FILE}" | tail -1 || true)"

set +e
STATE_LOG="$(mktemp)"
python -m pytest tests/test_state_transitions.py tests/test_engine.py -q >"${STATE_LOG}" 2>&1
STATE_EXIT=$?
STATE_SUMMARY="$(tail -1 "${STATE_LOG}")"
rm -f "${STATE_LOG}"
set -e

if [[ ${PYTEST_EXIT} -eq 0 ]]; then
  STATUS="PASSED"
  STATUS_DETAIL="All tests passed."
else
  STATUS="FAILED"
  STATUS_DETAIL="${FAILED_LINE:-See log for failures.}"
fi

{
  echo "# System regression — last run"
  echo ""
  echo "| Field | Value |"
  echo "|-------|-------|"
  echo "| **Timestamp** | ${TIMESTAMP} |"
  echo "| **Overall result** | **${STATUS}** |"
  echo "| **Full suite summary** | ${PASSED_LINE:-n/a} |"
  echo "| **State transitions (ST + engine)** | **$([[ ${STATE_EXIT} -eq 0 ]] && echo PASSED || echo FAILED)** — ${STATE_SUMMARY} |"
  echo "| **Exit code** | ${PYTEST_EXIT} |"
  echo ""
  echo "## How this file is produced"
  echo ""
  echo "Run \`${SCRIPT_DIR}/run_system_regression.sh\` (or \`./doc/run_system_regression.sh\` from the repo root)."
  echo ""
  echo "Full console output: [system-regression-last-run.log](./system-regression-last-run.log)"
  echo ""
  echo "## Test catalog"
  echo ""
  echo "See [system-regression-test.md](./system-regression-test.md) for each test case, inputs, and expected outcomes."
  echo ""
  if [[ ${PYTEST_EXIT} -ne 0 ]]; then
    echo "## Failure excerpt"
    echo ""
    echo '```'
    grep -E 'FAILED|ERROR' "${LOG_FILE}" | head -40 || true
    echo '```'
    echo ""
  fi
  echo "## Pytest tail (summary line)"
  echo ""
  echo '```'
  tail -20 "${LOG_FILE}"
  echo '```'
} > "${RESULTS_MD}"

log ""
log "Overall: ${STATUS}"
log "Results: ${RESULTS_MD}"
log "Log:     ${LOG_FILE}"
exit "${PYTEST_EXIT}"