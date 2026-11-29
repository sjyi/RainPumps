from datetime import UTC, datetime

from app.engine import HourlyForecast
from app.weather.hour_grid import align_forecast_hours, normalize_forecast_hour


def test_normalize_floors_to_local_hour_start_in_utc() -> None:
    # 15:30 America/New_York -> 15:00 local -> stored as UTC
    dt = datetime(2026, 11, 28, 20, 30, tzinfo=UTC)  # 15:30 EST
    out = normalize_forecast_hour(dt, "America/New_York")
    assert out == datetime(2026, 11, 28, 20, 0, tzinfo=UTC)


def test_align_collapses_duplicate_slots_conservatively() -> None:
    hour = datetime(2026, 11, 28, 20, 0, tzinfo=UTC)
    near = datetime(2026, 11, 28, 20, 15, tzinfo=UTC)
    aligned = align_forecast_hours(
        [
            HourlyForecast(hour_ts=hour, pop_pct=30, rain_mm=0.0),
            HourlyForecast(hour_ts=near, pop_pct=80, rain_mm=1.2),
        ],
        "America/New_York",
    )
    assert len(aligned) == 1
    assert aligned[0].pop_pct == 80
    assert aligned[0].rain_mm == 1.2