# System regression — last run

| Field | Value |
|-------|-------|
| **Timestamp** | 2026-11-26T09:05:44-05:00 |
| **Overall result** | **FAILED** |
| **Full suite summary** | 3 failed, 283 passed, 66 warnings in 76.93s (0:01:16) |
| **State transitions (ST + engine)** | **PASSED** — 49 passed in 0.07s |
| **Exit code** | 1 |

## How this file is produced

Run `/home/sj/work/RainPumps/doc/run_system_regression.sh` (or `./doc/run_system_regression.sh` from the repo root).

Full console output: [system-regression-last-run.log](./system-regression-last-run.log)

## Test catalog

See [system-regression-test.md](./system-regression-test.md) for each test case, inputs, and expected outcomes.

## Failure excerpt

```
FAILED tests/test_manual_revert_all_devices.py::test_every_pump_manual_revert
FAILED tests/test_manual_revert_all_devices.py::test_every_device_group_manual_revert
FAILED tests/test_manual_revert_all_devices.py::test_verify_all_manual_reverts_report
```

## Pytest tail (summary line)

```
  See https://docs.pytest.org/en/stable/how-to/capture-warnings.html#resource-warnings for more info.
    warnings.warn(pytest.PytestUnraisableExceptionWarning(msg))

-- Docs: https://docs.pytest.org/en/stable/how-to/capture-warnings.html
============================= slowest 10 durations =============================
30.18s call     tests/test_manual_control_ui.py::test_set_device_group_mode_accepts_htmx_form_payload
5.02s call     tests/test_command_verify.py::test_command_succeeds_after_send_timeout_via_cloud_verify
2.17s call     tests/test_manual_revert_all_devices.py::test_verify_all_manual_reverts_report
1.60s setup    tests/test_manual_control_ui.py::test_device_group_manual_buttons
1.45s setup    tests/test_manual_control_ui.py::test_admin_device_group_has_edit_pencil_on_header_and_switches
1.31s setup    tests/test_manual_control_ui.py::test_device_group_collapsed_header_shows_circuit_status
1.24s setup    tests/test_manual_control_ui.py::test_set_device_group_mode_accepts_htmx_form_payload
1.17s setup    tests/test_manual_control_ui.py::test_admin_device_group_header_shows_circuit_status
0.60s setup    tests/test_system.py::test_remove_unknown_pump_returns_404
0.57s setup    tests/test_system.py::test_unknown_pump_returns_404
=========================== short test summary info ============================
FAILED tests/test_manual_revert_all_devices.py::test_every_pump_manual_revert
FAILED tests/test_manual_revert_all_devices.py::test_every_device_group_manual_revert
FAILED tests/test_manual_revert_all_devices.py::test_verify_all_manual_reverts_report
3 failed, 283 passed, 66 warnings in 76.93s (0:01:16)
```
