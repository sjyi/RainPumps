from datetime import UTC, datetime

from app.event_log import categorize_events, event_category
from app.models import EventRow


def test_event_categories() -> None:
    assert event_category("weather_poll") == "weather"
    assert event_category("turn_on") == "pump"
    assert event_category("device_on_change") == "pump"
    assert event_category("phase_change") == "operational"


def test_categorize_buckets() -> None:
    ts = datetime.now(UTC)
    rows = [
        EventRow(ts=ts, event_type="weather_poll", reason="x"),
        EventRow(ts=ts, event_type="turn_off", pump_name="p1", reason="y"),
        EventRow(ts=ts, event_type="mode_change", pump_name="p1", reason="z"),
    ]
    buckets = categorize_events(rows)
    assert len(buckets["weather"]) == 1
    assert len(buckets["pump"]) == 1
    assert len(buckets["operational"]) == 1