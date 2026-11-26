# System regression test guide

This document describes how to run automated regression tests for **RainPumps / pumpd**, with emphasis on **pump control state transitions** documented in [pump-control-state-transitions.md](./pump-control-state-transitions.md).

**Latest run summary:** [system-regression-results.md](./system-regression-results.md) (regenerated on each regression run).

---

## Quick start

From the repository root:

```bash
chmod +x doc/run_system_regression.sh   # once
./doc/run_system_regression.sh
```

The script:

1. Runs the full `pumpd/tests/` suite via `pytest`.
2. Writes a human-readable summary to `doc/system-regression-results.md`.
3. Writes the full console log to `doc/system-regression-last-run.log`.
4. Exits **0** if all tests pass, **non-zero** on any failure.

### Run only state-transition regression (faster)

```bash
cd pumpd
python -m pytest tests/test_state_transitions.py tests/test_engine.py -v
```

---

## State transition test catalog (ST-01 … ST-23)

These tests live in `pumpd/tests/test_state_transitions.py`. Each maps to the phase, safety, and manual transitions in the state diagram.

| ID | Test function | What is tested | Inputs (summary) | Expected output | Pass criteria |
|----|----------------|----------------|------------------|-----------------|---------------|
| **ST-01** | `test_st_01_idle_to_pre_rain_on_preempt` | idle → pre_rain | Pre-emptive forecast (future hour POP+rain sum), not raining now | `turn_on`, phase `pre_rain` | Command ON, phase `pre_rain` |
| **ST-02** | `test_st_02_idle_to_running_on_rain_now` | idle → running | Forecast hour POP ≥ threshold now | `turn_on`, phase `running` | Command ON, phase `running` |
| **ST-03** | `test_st_03_idle_blocked_by_cooldown` | idle → idle (blocked) | Rain signal + `cooldown_until` in future | No start | No `turn_on` command |
| **ST-04** | `test_st_04_pre_rain_to_running` | pre_rain → running | MQTT rain active | Phase `running`, pump stays on | phase `running`, `device_on` |
| **ST-05** | `test_st_05_pre_rain_to_post_rain_drain` | pre_rain → post_rain_drain | Rain ended | Drain phase, timer set | phase `post_rain_drain`, `post_rain_drain_started_at` set |
| **ST-06** | `test_st_06_running_to_post_rain_drain` | running → post_rain_drain | Rain ended (dry forecast) | Drain started | phase `post_rain_drain` |
| **ST-07** | `test_st_07_post_rain_drain_to_running_on_rain_resume` | post_rain_drain → running | Rain resumes | Back to running, drain timer cleared | phase `running`, timer `None` |
| **ST-08** | `test_st_08_post_rain_drain_to_idle_complete` | post_rain_drain → idle | Drain duration elapsed | Pump off | `turn_off`, phase `idle` |
| **ST-09** | `test_st_09_float_water_present_forces_running` | float → running | `water_present=true` | Force run | `turn_on`, phase `running` |
| **ST-10** | `test_st_10_float_dry_early_stop_from_running` | running → idle | Float dry past grace | Early stop | `turn_off`, phase `idle` |
| **ST-11** | `test_st_11_safety_stale_forecast_to_idle` | safety: stale forecast | Stale flag, running on | Hard stop | `turn_off`, phase `idle`, `notify` |
| **ST-12** | `test_st_12_safety_max_dry_run_cooldown` | safety: max dry run | Dry + runtime over limit | Off + cooldown | `turn_off`, `cooldown_until` set |
| **ST-13** | `test_st_13_safety_engine_watchdog` | safety: watchdog | Engine watchdog + manual_on | Off, manual cleared | `turn_off`, mode `auto` |
| **ST-14** | `test_st_14_manual_on_when_dry` | manual_on | Dry, manual_on | Force on | `turn_on` |
| **ST-15** | `test_st_15_manual_off_when_dry` | manual_off | Dry, manual_off, device on | Force off | `turn_off` |
| **ST-16** | `test_st_16_rain_priority_clears_manual_off` | rain priority | MQTT rain + manual_off | Auto mode, on | mode `auto`, `turn_on` |
| **ST-17** | `test_st_17_mqtt_idle_to_running` | idle → running | Confident MQTT rain | Start from idle | `turn_on`, phase `running` |
| **ST-18** | `test_st_18_duty_cycle_in_running` | running duty off-cycle | Duty cycle off portion while raining | Phase stays running, may pulse off | phase `running`, optional `turn_off` |
| **ST-19** | `test_st_19_disabled_pump_no_commands` | disabled pump | Rain + `enabled=false` | No commands | `commands == []` |
| **ST-20** | `test_st_20_stale_exempt_during_post_rain_drain` | stale exempt | Stale forecast during drain | Drain continues | No `turn_off`, phase `post_rain_drain` |
| **ST-21** | `test_st_21_observation_rain_via_effective_raining` | observation rain | `source=observation`, raining | Start | `turn_on`, phase `running` |
| **ST-22** | `test_st_22_max_dry_run_skipped_while_raining` | max dry run exemption | Over limit but raining | No dry-run trip | No `turn_off` |
| **ST-23** | `test_st_23_mqtt_dry_early_stop_from_running` | running → idle (MQTT) | MQTT dry, grace elapsed | Sensor early stop | `turn_off`, phase `idle` |

### Additional engine coverage (not duplicated in ST-xxx)

The file `pumpd/tests/test_engine.py` covers related paths (manual revert, MQTT dry grace, safety override, multi-pump, per-pump max runtime, etc.). The state-transition suite is the **checklist** against the diagram; `test_engine.py` provides **regression depth** for edge cases.

---

## Full system regression scope

`run_system_regression.sh` executes **all** tests under `pumpd/tests/`, including:

| Area | Example files |
|------|----------------|
| Rules engine / phases | `test_engine.py`, `test_state_transitions.py` |
| Manual control | `test_manual_control.py`, `test_manual_revert.py` |
| Weather / rain signal | `test_forecast_signal.py`, `test_accuweather.py`, `test_weather_config.py` |
| HTTP / UI | `test_system.py`, `test_manual_control_ui.py` |
| Devices / Meross / Tuya | `test_composite.py`, `test_meross_cloud.py`, … |
| History / admin | `test_history_timeline.py`, `test_fleet_sync.py` |

Some tests require **optional credentials** or a **local `config.yaml` pump list** (e.g. `test_manual_revert_all_devices.py` walks every configured pump name). Failures there indicate environment/config mismatches, not necessarily engine bugs.

---

## Interpreting results

Open **[system-regression-results.md](./system-regression-results.md)** after a run:

- **Overall result: PASSED** — all pytest tests succeeded.
- **Overall result: FAILED** — see the failure excerpt and `system-regression-last-run.log`.

**State-transition checklist:** if ST-01…ST-22 pass (fast suite above), pump **control logic** matches the documented state machine. Full-suite failures may still occur in integration tests until config/credentials align.

---

## Files in `doc/`

| File | Purpose |
|------|---------|
| [run_system_regression.sh](./run_system_regression.sh) | Invokes full pytest suite and writes results |
| [system-regression-test.md](./system-regression-test.md) | This guide and ST catalog |
| [system-regression-results.md](./system-regression-results.md) | Last run: pass/fail, timestamp, summary |
| [system-regression-last-run.log](./system-regression-last-run.log) | Full pytest output (gitignored) |
| [pump-control-state-transitions.md](./pump-control-state-transitions.md) | State machine reference |
| [../architecture.md](../architecture.md) | System design, including **weather vs device probe caching** |
| [../operations.md](../operations.md) | Dashboard ops, **Check device connections** vs background refresh |

### Device probe cache (`use_cache_only`)

Not weather. Regression coverage:

- `pumpd/tests/test_online_probe.py` — stale cache + `use_cache_only=True` does not call `probe_connectivity`
- `pumpd/tests/test_meross_ui_cache.py` — `get_pump_cards(refresh_cloud=False)` uses `use_cache_only=True`

---

## Maintaining the suite

When you add a new transition to the engine:

1. Add or update a test in `test_state_transitions.py` with the next **ST-xx** id and docstring.
2. Add a row to the catalog table in this file.
3. Run `./doc/run_system_regression.sh` and commit `system-regression-results.md` if you track results in git (optional).