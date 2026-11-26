"""Weather configuration helpers."""

from __future__ import annotations

from app.config import WeatherConfig


def test_resolved_current_provider_prefers_display_when_available() -> None:
    weather = WeatherConfig(
        providers=["accuweather", "open_meteo", "nws"],
        display_provider="accuweather",
    )
    assert weather.resolved_current_provider({"accuweather", "open_meteo"}) == "accuweather"


def test_resolved_current_provider_falls_back_to_configured_list() -> None:
    weather = WeatherConfig(
        providers=["open_meteo", "nws"],
        display_provider="accuweather",
    )
    assert weather.resolved_current_provider({"open_meteo", "nws"}) == "open_meteo"


def test_resolved_current_provider_returns_none_when_unavailable() -> None:
    weather = WeatherConfig(
        providers=["accuweather"],
        display_provider="accuweather",
    )
    assert weather.resolved_current_provider(set()) is None
    assert weather.resolved_current_provider({"nws"}) is None