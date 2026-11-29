"""APScheduler job registration."""

from __future__ import annotations

import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import AppConfig
from app.service import PumpService

logger = logging.getLogger(__name__)


def create_scheduler(config: AppConfig, service: PumpService) -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler()

    weather_poll_minutes = min(
        config.weather.poll_minutes,
        config.weather.current_poll_minutes,
    )
    scheduler.add_job(
        service.poll_weather,
        "interval",
        minutes=weather_poll_minutes,
        id="poll_weather",
        replace_existing=True,
    )
    scheduler.add_job(
        service.run_evaluation,
        "interval",
        minutes=config.rules.evaluate_minutes,
        id="run_evaluation",
        replace_existing=True,
    )
    if config.devices.online_probe_recovery_minutes > 0:
        scheduler.add_job(
            service.recover_offline_pump_status,
            "interval",
            minutes=config.devices.online_probe_recovery_minutes,
            id="recover_offline_pump_status",
            replace_existing=True,
        )

    return scheduler