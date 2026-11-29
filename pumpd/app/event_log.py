"""Event log categories for admin history."""

from __future__ import annotations

from typing import Any

from app.models import EventRow

# 1) Weather provider polling / audit
WEATHER_EVENT_TYPES = frozenset(
    {
        "weather_poll",
        "provider_error",
        "provider_disagreement",
    }
)

# 2) Pump hardware on/off (commands with verify; device_on_change for pre-verify history)
PUMP_STATE_EVENT_TYPES = frozenset({"turn_on", "turn_off", "device_on_change"})

# 3) Operational / program / mode
OPERATIONAL_EVENT_TYPES = frozenset(
    {
        "mode_change",
        "phase_change",
        "reconcile",
        "shutdown",
        "manual_revert_all",
        "safety_override",
        "rain_simulation_start",
        "rain_simulation_stop",
        "rain_simulation_error",
    }
)

TIMELINE_PUMP_STATE_TYPES = frozenset(
    {
        "turn_on",
        "turn_off",
        "reconcile",
        "shutdown",
    }
)


def event_category(event_type: str) -> str:
    if event_type in WEATHER_EVENT_TYPES:
        return "weather"
    if event_type in PUMP_STATE_EVENT_TYPES:
        return "pump"
    if event_type in OPERATIONAL_EVENT_TYPES:
        return "operational"
    return "other"


def categorize_events(rows: list[EventRow]) -> dict[str, list[EventRow]]:
    buckets: dict[str, list[EventRow]] = {
        "weather": [],
        "pump": [],
        "operational": [],
        "other": [],
    }
    for row in rows:
        buckets[event_category(row.event_type)].append(row)
    return buckets


def event_type_label(event_type: str) -> str:
    labels = {
        "weather_poll": "Weather poll",
        "provider_error": "Provider error",
        "provider_disagreement": "Forecast mismatch",
        "turn_on": "Turn ON",
        "turn_off": "Turn OFF",
        "device_on_change": "Device state",
        "mode_change": "Mode change",
        "phase_change": "Phase change",
        "reconcile": "Reconcile",
        "shutdown": "Shutdown",
    }
    return labels.get(event_type, event_type.replace("_", " "))