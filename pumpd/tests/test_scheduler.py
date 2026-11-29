"""Scheduler job registration."""

from __future__ import annotations

from unittest.mock import MagicMock

from app.config import AppConfig, RulesConfig, WeatherConfig
from app.scheduler import create_scheduler


def test_weather_poll_uses_single_combined_job() -> None:
    config = AppConfig(
        weather=WeatherConfig(poll_minutes=15, current_poll_minutes=5),
        rules=RulesConfig(evaluate_minutes=10),
    )
    service = MagicMock()
    scheduler = create_scheduler(config, service)

    weather_job = scheduler.get_job("poll_weather")
    assert weather_job is not None
    assert weather_job.trigger.interval.total_seconds() == 5 * 60
    assert scheduler.get_job("poll_forecasts") is None
    assert scheduler.get_job("poll_current_conditions") is None