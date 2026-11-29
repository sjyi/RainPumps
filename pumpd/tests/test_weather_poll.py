"""Manual weather poll API."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from app.config import load_config


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    db_path = tmp_path / "test.db"
    cfg = load_config("config.example.yaml")
    cfg.database_url = f"sqlite:///{db_path}"

    monkeypatch.setattr("app.main.load_config", lambda _path="config.yaml": cfg)
    monkeypatch.setattr("app.service.PumpService.poll_forecasts", AsyncMock())
    monkeypatch.setattr("app.service.PumpService.reconcile_devices", AsyncMock())
    monkeypatch.setattr("app.service.PumpService.run_evaluation", AsyncMock(return_value=None))

    from app.main import create_app

    app = create_app("config.example.yaml")
    with TestClient(app) as test_client:
        yield test_client


def test_weather_poll_endpoint(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    refresh = AsyncMock(
        return_value={
            "ok": False,
            "message": "Polled 2 provider(s): 1 OK, 1 error(s)",
            "provider_health": [],
            "rain": {"is_raining": False, "source": "forecast", "confidence": 0.7},
            "current": None,
        }
    )
    monkeypatch.setattr(client.app.state.service, "refresh_weather", refresh)  # type: ignore[attr-defined]
    resp = client.post("/api/weather/poll")
    assert resp.status_code == 200
    data = resp.json()
    assert "message" in data
    assert data["ok"] is False
    refresh.assert_awaited_once()