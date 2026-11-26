"""System regression: pump control state transitions (see doc/system-regression-test.md).

Each test id (ST-xxx) maps to a transition or decision path in doc/pump-control-state-transitions.md.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.config import DutyCycleConfig, RulesConfig
from app.engine import HourlyForecast, PumpPhase, RainState, SafetyFlags, evaluate

from tests.test_engine import NOW, _forecast, _pump, _rules

# --- Auto phase transitions ---


def test_st_01_idle_to_pre_rain_on_preempt() -> None:
    """ST-01: idle → pre_rain | input: preempt forecast, dry now | output: turn_on, phase pre_rain."""
    window = [
        _forecast(0, 40, 0.0),
        _forecast(1, 40, 0.0),
        _forecast(2, 80, 2.5),
    ]
    rules = _rules(lookahead_hours=3)
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=window,
        pumps=[_pump()],
        rules=rules,
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_on" for c in result.commands)
    assert result.pumps[0].phase == "pre_rain"


def test_st_02_idle_to_running_on_rain_now() -> None:
    """ST-02: idle → running | input: is_raining_now (forecast hour) | output: turn_on, phase running."""
    window = [_forecast(0, 97, 0.1), _forecast(1, 10, 0.0)]
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=window,
        pumps=[_pump()],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_on" for c in result.commands)
    assert result.pumps[0].phase == "running"


def test_st_03_idle_blocked_by_cooldown() -> None:
    """ST-03: idle → idle | input: rain signal + cooldown_until future | output: no turn_on."""
    window = [_forecast(0, 90, 3.0)]
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(cooldown_until=NOW + timedelta(minutes=10))
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=window,
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert not any(c.action == "turn_on" for c in result.commands)
    assert result.pumps[0].phase == "idle"


def test_st_04_pre_rain_to_running() -> None:
    """ST-04: pre_rain → running | input: rain becomes active | output: phase running, stay on."""
    rain = RainState(True, 1.0, 0.9, "mqtt", NOW)
    pump = _pump(phase="pre_rain", device_on=True)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
        mqtt_min_confidence=0.8,
    )
    assert result.pumps[0].phase == "running"
    assert result.pumps[0].device_on is True


def test_st_05_pre_rain_to_post_rain_drain() -> None:
    """ST-05: pre_rain → post_rain_drain | input: rain ends | output: turn_on, drain started."""
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(phase="pre_rain", device_on=True)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert result.pumps[0].phase == "post_rain_drain"
    assert result.pumps[0].post_rain_drain_started_at is not None
    assert result.pumps[0].device_on is True


def test_st_06_running_to_post_rain_drain() -> None:
    """ST-06: running → post_rain_drain | input: rain ended (not raining now) | output: drain phase."""
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(phase="running", device_on=True)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert result.pumps[0].phase == "post_rain_drain"
    assert result.pumps[0].device_on is True


def test_st_07_post_rain_drain_to_running_on_rain_resume() -> None:
    """ST-07: post_rain_drain → running | input: rain resumes | output: turn_on, clear drain timer."""
    rain = RainState(True, 1.0, 0.9, "mqtt", NOW)
    pump = _pump(
        phase="post_rain_drain",
        device_on=True,
        post_rain_drain_started_at=NOW - timedelta(minutes=5),
    )
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert result.pumps[0].phase == "running"
    assert result.pumps[0].post_rain_drain_started_at is None
    assert result.pumps[0].device_on is True


def test_st_08_post_rain_drain_to_idle_complete() -> None:
    """ST-08: post_rain_drain → idle | input: drain duration elapsed | output: turn_off."""
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(
        phase="post_rain_drain",
        device_on=True,
        post_rain_drain_started_at=NOW - timedelta(minutes=31),
    )
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_off" for c in result.commands)
    assert result.pumps[0].phase == "idle"


def test_st_09_float_water_present_forces_running() -> None:
    """ST-09: any → running | input: water_present=true | output: turn_on, phase running."""
    rain = RainState(False, 0, 0.5, "forecast", NOW, water_present=True)
    pump = _pump(phase="idle", device_on=False)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_on" for c in result.commands)
    assert result.pumps[0].phase == "running"


def test_st_10_float_dry_early_stop_from_running() -> None:
    """ST-10: running → idle | input: water_present=false, grace elapsed | output: turn_off."""
    rain = RainState(False, 0, 0.5, "forecast", NOW, water_present=False)
    pump = _pump(
        phase="running",
        device_on=True,
        sensor_dry_since=NOW - timedelta(minutes=11),
    )
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_off" for c in result.commands)
    assert result.pumps[0].phase == "idle"


# --- Safety overlay ---


def test_st_11_safety_stale_forecast_to_idle() -> None:
    """ST-11: any → idle (safety) | input: stale_forecast, running | output: turn_off, notify."""
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(phase="running", device_on=True)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(stale_forecast=True),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_off" for c in result.commands)
    assert result.pumps[0].phase == "idle"
    assert any(c.notify for c in result.commands)


def test_st_12_safety_max_dry_run_cooldown() -> None:
    """ST-12: running → idle+cooldown | input: max dry runtime, not raining | output: turn_off, cooldown."""
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(phase="running", device_on=True, runtime_continuous_min=60)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
        min_cooldown_minutes=15,
    )
    assert any(c.action == "turn_off" for c in result.commands)
    assert result.pumps[0].cooldown_until is not None


def test_st_13_safety_engine_watchdog() -> None:
    """ST-13: any → idle | input: engine_watchdog | output: turn_off, clear manual."""
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(phase="running", device_on=True, mode="manual_on")
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(engine_watchdog=True),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_off" for c in result.commands)
    assert result.pumps[0].mode == "auto"


# --- Manual and rain priority ---


def test_st_14_manual_on_when_dry() -> None:
    """ST-14: manual_on | input: dry, no rain | output: turn_on."""
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(mode="manual_on", device_on=False)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_on" for c in result.commands)


def test_st_15_manual_off_when_dry() -> None:
    """ST-15: manual_off | input: dry, pump on | output: turn_off."""
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(mode="manual_off", device_on=True)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_off" for c in result.commands)


def test_st_16_rain_priority_clears_manual_off() -> None:
    """ST-16: rain priority | input: MQTT rain + manual_off | output: mode auto, turn_on."""
    rain = RainState(True, 1.0, 0.9, "mqtt", NOW)
    pump = _pump(mode="manual_off", device_on=False)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert result.pumps[0].mode == "auto"
    assert any(c.action == "turn_on" for c in result.commands)


def test_st_17_mqtt_idle_to_running() -> None:
    """ST-17: idle → running | input: confident MQTT is_raining | output: turn_on."""
    rain = RainState(True, 1.5, 0.95, "mqtt", NOW)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[_pump()],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
        mqtt_min_confidence=0.8,
    )
    assert any(c.action == "turn_on" for c in result.commands)
    assert result.pumps[0].phase == "running"


def test_st_18_duty_cycle_in_running() -> None:
    """ST-18: running duty off-cycle | input: duty_cycle enabled, off portion | output: turn_off, phase running."""
    rules = _rules(duty_cycle=DutyCycleConfig(enabled=True, on_minutes=10, off_minutes=20))
    rain = RainState(True, 1.0, 0.9, "mqtt", NOW)
    pump = _pump(
        phase="running",
        device_on=True,
        duty_on=True,
        duty_cycle_started_at=NOW - timedelta(minutes=15),
    )
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=rules,
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert result.pumps[0].phase == "running"
    assert any(c.action == "turn_off" for c in result.commands)


def test_st_19_disabled_pump_no_commands() -> None:
    """ST-19: disabled pump | input: rain | output: no commands for disabled pump."""
    rain = RainState(True, 1.0, 0.9, "mqtt", NOW)
    pump = _pump(enabled=False, phase="idle", device_on=False)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert result.commands == []


def test_st_20_stale_exempt_during_post_rain_drain() -> None:
    """ST-20: post_rain_drain exempt | input: stale_forecast during drain | output: no safety off."""
    rain = RainState(False, 0, 0.7, "forecast", NOW)
    pump = _pump(
        phase="post_rain_drain",
        device_on=True,
        post_rain_drain_started_at=NOW - timedelta(minutes=5),
    )
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(stale_forecast=True),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert not any(c.action == "turn_off" for c in result.commands)
    assert result.pumps[0].phase == "post_rain_drain"


def test_st_21_observation_rain_via_effective_raining() -> None:
    """ST-21: observation is_raining | input: RainState is_raining true, forecast dry | output: running."""
    rain = RainState(True, 0.5, 0.95, "observation", NOW)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[_forecast(0, 10, 0.0)],
        pumps=[_pump()],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert any(c.action == "turn_on" for c in result.commands)
    assert result.pumps[0].phase == "running"


def test_st_23_mqtt_dry_early_stop_from_running() -> None:
    """ST-23: running → idle | input: MQTT dry past sensor_dry_minutes | output: turn_off."""
    rain = RainState(False, 0, 0.95, "mqtt", NOW)
    pump = _pump(
        phase="running",
        device_on=True,
        sensor_dry_since=NOW - timedelta(minutes=11),
    )
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
        mqtt_min_confidence=0.8,
    )
    assert any(c.action == "turn_off" for c in result.commands)
    assert result.pumps[0].phase == "idle"


def test_st_22_max_dry_run_skipped_while_raining() -> None:
    """ST-22: max dry run suppressed | input: over limit but is_raining_now | output: no turn_off."""
    rain = RainState(True, 1.0, 0.9, "mqtt", NOW)
    pump = _pump(phase="running", device_on=True, runtime_continuous_min=999)
    result = evaluate(
        now=NOW,
        rain=rain,
        forecast_window=[],
        pumps=[pump],
        rules=_rules(),
        safety=SafetyFlags(),
        max_runtime_by_pump={"north_pump": 60},
    )
    assert not any(c.action == "turn_off" for c in result.commands)