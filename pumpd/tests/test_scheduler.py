"""Scheduler job registration."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.config import AppConfig, RulesConfig, WeatherConfig
from app.scheduler import create_scheduler


def test_weather_poll_jobs_use_independent_intervals() -> None:
    config = AppConfig(
        weather=WeatherConfig(poll_minutes=15, current_poll_minutes=5),
        rules=RulesConfig(evaluate_minutes=10),
    )
    service = MagicMock()
    scheduler = create_scheduler(config, service)

    forecast_job = scheduler.get_job("poll_forecasts")
    current_job = scheduler.get_job("poll_current_conditions")
    assert forecast_job is not None
    assert current_job is not None
    assert forecast_job.trigger.interval.total_seconds() == 15 * 60
    assert current_job.trigger.interval.total_seconds() == 5 * 60
    assert scheduler.get_job("poll_weather") is None