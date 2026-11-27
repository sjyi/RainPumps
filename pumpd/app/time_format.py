"""Format datetimes in the configured local timezone."""

from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo


def ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def format_local(
    dt: datetime | None,
    timezone: str,
    fmt: str = "%Y-%m-%d %H:%M:%S",
) -> str:
    if dt is None:
        return "—"
    return ensure_utc(dt).astimezone(ZoneInfo(timezone)).strftime(fmt)


def format_remaining_hm(total_seconds: float | int | None) -> str:
    """Format a positive duration as H:MM (e.g. 125 minutes → 2:05)."""
    if total_seconds is None:
        return "—"
    secs = max(0, int(total_seconds))
    # Round up partial minutes so a 30s refresh still shows time left.
    minutes = (secs + 59) // 60 if secs > 0 else 0
    hours, mins = divmod(minutes, 60)
    return f"{hours}:{mins:02d}"


def remaining_seconds_until(dt: datetime | None, *, now: datetime | None = None) -> int | None:
    if dt is None:
        return None
    current = now or datetime.now(UTC)
    return max(0, int((ensure_utc(dt) - ensure_utc(current)).total_seconds()))
