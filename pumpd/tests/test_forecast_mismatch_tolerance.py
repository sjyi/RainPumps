from datetime import UTC, datetime

from app.engine import HourlyForecast
from app.weather.hour_grid import forecast_hour_mismatch


def _hour() -> datetime:
    return datetime(2026, 11, 28, 22, 0, tzinfo=UTC)


def test_one_percent_pop_gap_is_not_mismatch() -> None:
    a = HourlyForecast(hour_ts=_hour(), pop_pct=0.0, rain_mm=0.0)
    b = HourlyForecast(hour_ts=_hour(), pop_pct=1.0, rain_mm=0.0)
    assert forecast_hour_mismatch(a, b) is False


def test_five_percent_pop_gap_is_not_mismatch() -> None:
    a = HourlyForecast(hour_ts=_hour(), pop_pct=40.0, rain_mm=0.0)
    b = HourlyForecast(hour_ts=_hour(), pop_pct=45.0, rain_mm=0.0)
    assert forecast_hour_mismatch(a, b) is False


def test_six_percent_pop_gap_is_mismatch() -> None:
    a = HourlyForecast(hour_ts=_hour(), pop_pct=40.0, rain_mm=0.0)
    b = HourlyForecast(hour_ts=_hour(), pop_pct=46.0, rain_mm=0.0)
    assert forecast_hour_mismatch(a, b) is True


def test_same_pop_different_rain_is_mismatch() -> None:
    a = HourlyForecast(hour_ts=_hour(), pop_pct=80.0, rain_mm=0.0)
    b = HourlyForecast(hour_ts=_hour(), pop_pct=82.0, rain_mm=2.5)
    assert forecast_hour_mismatch(a, b) is True