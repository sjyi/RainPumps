# Pump control — state transitions and inputs

This document describes how **pumpd** decides each pump’s **phase**, **mode**, and **ON/OFF** commands on every evaluation cycle (`rules.evaluate_minutes`, default 10 minutes). It reflects the rules engine in `pumpd/app/engine.py` and manual handling in `pumpd/app/manual_control.py`.

---

## 1. State carried per pump

Each pump has orthogonal state dimensions. **Phase** and **mode** together determine behavior; **device_on** is the commanded switch state after a cycle.

| Dimension | Values | Meaning |
|-----------|--------|---------|
| **phase** | `idle`, `pre_rain`, `running`, `post_rain_drain` | Auto rain program step (independent per pump) |
| **mode** | `auto`, `manual_on`, `manual_off` | Operator override when dry (unless cleared by rain or safety) |
| **device_on** | bool | Last commanded outlet state |
| **cooldown_until** | datetime or null | Blocks auto **start** from `idle` until time passes (after max dry run trip) |
| **manual_revert_at** | datetime or null | Scheduled return from manual mode |
| **safety_override_approved** | bool | Manual may bypass safety hard-stops when true |
| **post_rain_drain_started_at** | datetime or null | Timer for post-rain drain phase |
| **sensor_dry_since** | datetime or null | Grace timer for float/MQTT dry early stop |
| **duty_on** / **duty_cycle_started_at** | | Duty-cycle position when `rules.duty_cycle.enabled` |

**Outputs (actions):** each evaluation may emit `turn_on`, `turn_off`, or `no_op` per pump, with a **reason** string and optional **notify** on safety trips.

---

## 2. External and derived inputs

These inputs are computed once per evaluation (fleet-wide) or read per pump.

### 2.1 Rain and environment (`RainState` + forecast window)

| Input | Source | Used for |
|-------|--------|----------|
| `rain.is_raining`, `rain.rate_mm_h`, `rain.confidence`, `rain.source` | MQTT, observation (current conditions), or forecast merge | `effective_raining()`, MQTT branches |
| `rain.water_present` | Float switch (Phase 2) | Force run / dry early stop |
| `forecast_window[]` (`pop_pct`, `rain_mm` per hour) | DB from weather poll | Pre-emptive start, forecast rain now |
| `is_raining_now` | `effective_raining()` | Rain-active program, max dry run exemption |
| `preempt` / `preempt_reason` | `should_preemptive_start()` | Start from `idle` before rain confirmed |
| `mqtt_authoritative` | MQTT confidence ≥ `mqtt.min_confidence` | Sensor dry early stop, idle→running on MQTT rain |
| `rain_active` | `is_raining_now ∨ water_present ∨ preempt` | Clears manual; runs auto program |

**`effective_raining()` priority:** confident MQTT → observation source → `rain.is_raining` → `forecast_is_raining()` (current ±1 h, POP ≥ threshold or rain_mm ≥ 0.1).

**Pre-emptive start:** in `lookahead_hours`, any hour POP ≥ `precip_probability_threshold` **and** sum of `rain_mm` ≥ `precip_amount_threshold_mm`.

### 2.2 Safety (`SafetyFlags`)

| Input | Effect when tripped (unless manual + `safety_override_approved`) |
|-------|---------------------------------------------------------------------|
| `engine_watchdog` | Force OFF, phase → `idle`, notify, clear manual |
| `stale_forecast` (no `mqtt_stale_override`, phase ≠ `post_rain_drain`) | Force OFF, phase → `idle`, notify, clear manual |
| Max dry run (`runtime_continuous_min` ≥ limit, **not** `is_raining_now`, `device_on`) | Force OFF, phase → `idle`, notify, clear manual, **cooldown** |

### 2.3 Manual (`check_manual_expiry()`)

| Input | Action |
|-------|--------|
| `manual_revert_at` passed (`timeout`) | Clear manual; restore `device_on_before`; command to match restored state |
| Rain/preempt/water changed vs `manual_context.env` (`env_preempt`) | Clear manual; continue into normal evaluation |
| API: user sets `manual_on` / `manual_off` | Mode change (service layer); may schedule revert |

### 2.4 Rules configuration (thresholds)

| Parameter | Role |
|-----------|------|
| `precip_probability_threshold` | Forecast rain now, pre-empt POP |
| `precip_amount_threshold_mm` | Pre-empt rain sum |
| `lookahead_hours` | Pre-empt window |
| `post_rain_drain_minutes` | Drain duration |
| `sensor_dry_minutes` | Float/MQTT dry grace before early stop |
| `duty_cycle` | ON/OFF cycling in `pre_rain` / `running` only |
| `max_runtime_by_pump` | Max **dry** continuous runtime (per switch/device/system) |
| `min_cooldown_minutes` | After max dry run trip |

### 2.5 Pump capability

| Input | Effect |
|-------|--------|
| `enabled == false` | Skip commands; state passed through |

---

## 3. Evaluation pipeline (priority)

Every pump is processed in this order. The first matching block that applies **wins** for that cycle (later steps are skipped when noted).

```mermaid
flowchart TD
  START([Evaluate tick]) --> MAN_EXP{Manual expiry?}
  MAN_EXP -->|timeout| RESTORE[Clear manual, restore prior ON/OFF, emit command, continue next pump]
  MAN_EXP -->|env_preempt| CLR_MAN[Clear manual]
  MAN_EXP -->|none| CLR_MAN
  CLR_MAN --> RAIN_PRI{rain_active AND manual_on/off?}
  RAIN_PRI -->|yes| AUTO_MODE[mode := auto]
  RAIN_PRI -->|no| EN{enabled?}
  AUTO_MODE --> EN
  EN -->|no| SKIP[No commands]
  EN -->|yes| SAFETY{safety trip AND NOT safety_override?}
  SAFETY -->|yes| TRIP[want_on := OFF, phase := idle, notify, clear manual, cooldown if max dry run]
  SAFETY -->|no| BR{rain_active OR mode auto?}
  BR -->|yes| AUTO_PROG[_evaluate_auto_program]
  BR -->|no| MAN{mode}
  MAN -->|manual_on| MON[want_on := ON]
  MAN -->|manual_off| MOFF[want_on := OFF]
  AUTO_PROG --> CMD
  MON --> CMD
  MOFF --> CMD
  TRIP --> CMD
  CMD{want_on vs device_on} -->|differ| HW[turn_on / turn_off command]
  CMD -->|same| NOOP[no_op]
  HW --> END([Updated pump state])
  NOOP --> END
  SKIP --> END
  RESTORE --> END
```

**Rain priority:** when `rain_active`, manual modes are cleared **before** safety/auto so all pumps follow the rain program.

**Manual vs safety:** without `safety_override_approved`, any safety trip forces OFF and clears manual; auto/manual branches are not used that cycle.

---

## 4. Auto phase state machine

Phases apply when the pump is in the **auto program** (`rain_active` or `mode == auto`) and **no** safety trip blocks evaluation.

```mermaid
stateDiagram-v2
  direction LR

  [*] --> idle

  idle --> pre_rain: preempt AND NOT is_raining_now<br/>AND NOT cooldown<br/>ACTION: turn_on
  idle --> running: is_raining_now OR MQTT rain from idle<br/>AND NOT cooldown<br/>ACTION: turn_on
  idle --> idle: cooldown OR no rain signals<br/>ACTION: off / hold

  pre_rain --> running: is_raining_now OR water_present<br/>ACTION: on (duty cycle if enabled)
  pre_rain --> post_rain_drain: rain ended (NOT is_raining_now, no water)<br/>ACTION: turn_on, start drain timer
  pre_rain --> idle: float/MQTT dry early stop<br/>ACTION: turn_off

  running --> running: rain continues<br/>ACTION: on (duty cycle if enabled)
  running --> post_rain_drain: rain ended<br/>ACTION: turn_on, start drain timer
  running --> idle: float/MQTT dry early stop<br/>ACTION: turn_off

  post_rain_drain --> running: is_raining_now resumes<br/>ACTION: turn_on, clear drain timer
  post_rain_drain --> idle: elapsed ≥ post_rain_drain_minutes<br/>ACTION: turn_off
  post_rain_drain --> idle: float/MQTT dry early stop<br/>ACTION: turn_off

  note right of idle
    Float water_present=true
    from any phase can force
    running + ON (via auto program)
  end note
```

**Duty cycle:** when enabled, in `pre_rain` and `running` only, `want_on` follows duty timer (may alternate `turn_on` / `turn_off` while phase stays `running` or `pre_rain`). **Not** applied during `post_rain_drain`.

**Stale forecast safety:** does **not** trip during `post_rain_drain` (drain may continue with stale forecast watchdog suppressed for that phase).

---

## 5. Safety transitions (overlay on any phase)

Safety is evaluated **after** manual expiry and rain-priority clearing, **before** auto/manual logic.

```mermaid
stateDiagram-v2
  direction TB

  state "Any phase + ON or OFF" as ANY

  ANY --> idle_off: engine_watchdog<br/>ACTION: turn_off, notify, clear manual
  ANY --> idle_off: stale_forecast (except post_rain_drain phase)<br/>ACTION: turn_off, notify, clear manual
  ANY --> idle_off_cooldown: max dry run (NOT raining, device_on)<br/>ACTION: turn_off, notify, clear manual, cooldown

  state idle_off {
    [*] --> idle
    note right of idle: device_off
  }

  state idle_off_cooldown {
    [*] --> idle
    note right of idle: device_off, cooldown_until set
  }

  idle_off --> [*]
  idle_off_cooldown --> [*]
```

With **`safety_override_approved`** and manual mode, safety trips are **ignored** and manual or auto logic runs instead.

---

## 6. Manual mode (dry conditions)

When **not** `rain_active`, **no** safety trip, and **mode** is manual:

| mode | want_on | phase |
|------|---------|-------|
| `manual_on` | true | unchanged |
| `manual_off` | false | unchanged |

**Rain becomes active:** mode → `auto`, then auto program or safety applies (rain cannot be overridden by manual when `rain_active`).

---

## 7. Command execution (outside the engine)

The engine returns **intended** commands; the service layer:

- Applies **switch stagger** (`devices.switch_stagger_seconds`) for peak-current avoidance on multi-outlet devices.
- Verifies command state after `command_verify_delay_seconds`.
- Logs events and may send notifications when `notify=true`.

Fleet **sync** (admin/service) can align idle pumps to a reference pump’s phase and timers without changing this state machine’s rules.

---

## 8. Quick reference — inputs → typical action

| Situation | Phase change | Command | Mode change |
|-----------|--------------|---------|-------------|
| Pre-emptive forecast window | `idle` → `pre_rain` | ON | — |
| Rain now (observation/MQTT/forecast) | → `running` | ON | Manual cleared if rain_active |
| Rain ends | → `post_rain_drain` | ON (continuous drain) | — |
| Drain timer complete | → `idle` | OFF | — |
| Max dry run exceeded (dry) | → `idle` | OFF | → auto + cooldown |
| Stale forecast / engine watchdog | → `idle` | OFF | → auto |
| Manual ON (dry, no trip) | — | ON | manual_on |
| Manual OFF (dry, no trip) | — | OFF | manual_off |
| Manual timer expired | — | restore prior | → auto |
| Float dry / MQTT dry (grace elapsed) | → `idle` | OFF | — |
| Pump disabled | — | (none) | — |

---

## 9. Automated verification

State transitions **ST-01 … ST-23** are exercised in `pumpd/tests/test_state_transitions.py`. Run the full regression suite:

```bash
./doc/run_system_regression.sh
```

See [system-regression-test.md](./system-regression-test.md) for the test catalog, expected outcomes, and [system-regression-results.md](./system-regression-results.md) for the latest pass/fail summary.

---

## 10. Related code

| Component | Path |
|-----------|------|
| Rules engine | `pumpd/app/engine.py` |
| Manual expiry | `pumpd/app/manual_control.py` |
| Safety flags | `pumpd/app/safety.py` |
| Rain signal (forecast/observation) | `pumpd/app/signals/forecast_signal.py` |
| MQTT rain | `pumpd/app/signals/mqtt_signal.py` |
| Orchestration & commands | `pumpd/app/service.py` |
| Operations narrative | `operations.md` |

**Version note:** Generated to match engine behavior after rain priority, max dry run naming, observation-based rain, and safety trips clearing manual mode.