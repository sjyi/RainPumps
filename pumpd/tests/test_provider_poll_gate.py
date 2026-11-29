"""Provider poll rate limit and circuit breaker."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.weather.provider_poll import ProviderPollGate


def test_rate_limit_one_per_minute() -> None:
    gate = ProviderPollGate()
    t0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    assert gate.can_poll("accuweather", t0) is True
    gate.mark_polled("accuweather", t0)
    assert gate.can_poll("accuweather", t0 + timedelta(seconds=30)) is False
    assert gate.can_poll("accuweather", t0 + timedelta(minutes=1)) is True


def test_failure_quiet_period() -> None:
    gate = ProviderPollGate()
    t0 = datetime(2026, 1, 1, 12, 3, 0, tzinfo=UTC)
    gate.mark_failure("open_meteo", t0)
    assert gate.can_poll("open_meteo", t0 + timedelta(minutes=2)) is False
    assert gate.skip_reason("open_meteo", t0 + timedelta(minutes=2)) == "quiet_after_failure"


def test_hourly_probe_window() -> None:
    gate = ProviderPollGate()
    t0 = datetime(2026, 1, 1, 12, 10, 0, tzinfo=UTC)
    gate.mark_failure("nws", t0)
    assert gate.can_poll("nws", datetime(2026, 1, 1, 12, 16, 0, tzinfo=UTC)) is False
    probe_start = datetime(2026, 1, 1, 13, 0, 0, tzinfo=UTC)
    assert gate.can_poll("nws", probe_start) is True
    gate.mark_polled("nws", probe_start)
    gate.mark_failure("nws", probe_start)
    assert gate.can_poll("nws", probe_start + timedelta(minutes=2)) is True
    assert gate.can_poll("nws", probe_start + timedelta(minutes=6)) is False


def test_success_clears_circuit() -> None:
    gate = ProviderPollGate()
    t0 = datetime(2026, 1, 1, 12, 0, 0, tzinfo=UTC)
    gate.mark_failure("accuweather", t0)
    gate.mark_success("accuweather", t0 + timedelta(hours=1))
    assert gate.can_poll("accuweather", t0 + timedelta(hours=1, minutes=1)) is True