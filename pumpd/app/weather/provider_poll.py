"""Per-provider poll rate limit and failure circuit breaker."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _next_hour_boundary(after: datetime) -> datetime:
    after = _as_utc(after)
    base = after.replace(minute=0, second=0, microsecond=0)
    if after > base:
        return base + timedelta(hours=1)
    return base


MIN_POLL_INTERVAL = timedelta(minutes=1)
QUIET_AFTER_FAILURE = timedelta(minutes=5)
PROBE_DURATION = timedelta(minutes=5)


@dataclass
class _ProviderPollState:
    last_poll_at: datetime | None = None
    degraded: bool = False
    quiet_until: datetime | None = None
    hourly_retry_at: datetime | None = None
    probe_deadline: datetime | None = None


@dataclass
class ProviderPollGate:
    """At most one poll per minute per provider; backoff after failures."""

    states: dict[str, _ProviderPollState] = field(default_factory=dict)

    def _state(self, provider: str) -> _ProviderPollState:
        return self.states.setdefault(provider, _ProviderPollState())

    def _align_probe_window(self, state: _ProviderPollState, now: datetime) -> None:
        if state.hourly_retry_at is None:
            return
        if now < state.hourly_retry_at:
            return
        if state.probe_deadline is None:
            state.probe_deadline = state.hourly_retry_at + PROBE_DURATION
        if now >= state.probe_deadline:
            state.probe_deadline = None
            state.hourly_retry_at = _next_hour_boundary(now)

    def can_poll(self, provider: str, now: datetime) -> bool:
        now = _as_utc(now)
        state = self._state(provider)
        if state.last_poll_at and now - state.last_poll_at < MIN_POLL_INTERVAL:
            return False

        if not state.degraded:
            return True

        if state.quiet_until and now < state.quiet_until:
            return False

        self._align_probe_window(state, now)
        if state.probe_deadline and now < state.probe_deadline:
            return True
        return False

    def mark_polled(self, provider: str, now: datetime) -> None:
        self._state(provider).last_poll_at = _as_utc(now)

    def mark_success(self, provider: str, now: datetime) -> None:
        state = self._state(provider)
        state.degraded = False
        state.quiet_until = None
        state.hourly_retry_at = None
        state.probe_deadline = None

    def mark_failure(self, provider: str, now: datetime) -> None:
        now = _as_utc(now)
        state = self._state(provider)
        in_probe = state.probe_deadline is not None and now < state.probe_deadline
        if in_probe:
            return
        state.degraded = True
        state.quiet_until = now + QUIET_AFTER_FAILURE
        retry = _next_hour_boundary(now)
        if state.quiet_until > retry:
            retry = _next_hour_boundary(state.quiet_until)
        state.hourly_retry_at = retry
        state.probe_deadline = None

    def skip_reason(self, provider: str, now: datetime) -> str | None:
        now = _as_utc(now)
        state = self._state(provider)
        if state.last_poll_at and now - state.last_poll_at < MIN_POLL_INTERVAL:
            return "rate_limited_1min"
        if not state.degraded:
            return None
        if state.quiet_until and now < state.quiet_until:
            return "quiet_after_failure"
        self._align_probe_window(state, now)
        if state.probe_deadline and now < state.probe_deadline:
            return None
        return "awaiting_hourly_retry"