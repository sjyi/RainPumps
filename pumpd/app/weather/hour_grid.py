"""Align provider hourly forecasts to top-of-hour in the site timezone."""

from __future__ import annotations

from datetime import UTC
from datetime import datetime
from zoneinfo import ZoneInfo

from app.engine import HourlyForecast, _as_utc


def normalize_forecast_hour(dt: datetime, tz_name: str) -> datetime:
    """Map any instant to the start of that clock hour in ``tz_name``, stored as UTC."""
    tz = ZoneInfo(tz_name)
    local = _as_utc(dt).astimezone(tz)
    floored = local.replace(minute=0, second=0, microsecond=0)
    return floored.astimezone(UTC)


def align_forecast_hours(forecasts: list[HourlyForecast], tz_name: str) -> list[HourlyForecast]:
    """Collapse rows onto the local hour grid (conservative max pop / rain per slot)."""
    by_hour: dict[datetime, HourlyForecast] = {}
    for row in forecasts:
        key = normalize_forecast_hour(row.hour_ts, tz_name)
        existing = by_hour.get(key)
        if existing is None:
            by_hour[key] = HourlyForecast(hour_ts=key, pop_pct=row.pop_pct, rain_mm=row.rain_mm)
        else:
            by_hour[key] = HourlyForecast(
                hour_ts=key,
                pop_pct=max(existing.pop_pct, row.pop_pct),
                rain_mm=max(existing.rain_mm, row.rain_mm),
            )
    return sorted(by_hour.values(), key=lambda item: item.hour_ts)


# POP gap at or below this is treated as agreement (audit / timeline only).
FORECAST_POP_MISMATCH_TOLERANCE_PCT = 5


def forecast_hour_mismatch(
    a: HourlyForecast,
    b: HourlyForecast,
    *,
    pop_tolerance_pct: int = FORECAST_POP_MISMATCH_TOLERANCE_PCT,
) -> bool:
    """True when providers materially disagree on an aligned local hour."""
    pop_a = int(round(a.pop_pct))
    pop_b = int(round(b.pop_pct))
    if abs(pop_a - pop_b) > pop_tolerance_pct:
        return True
    return round(a.rain_mm, 2) != round(b.rain_mm, 2)