"""Config hot-reload mtime tracking."""

from __future__ import annotations

import os
import shutil
from pathlib import Path

from app.config import load_config
from app.db import init_db
from app.service import PumpService


def test_reload_config_if_changed_updates_mtime_once(tmp_path: Path) -> None:
    config_path = tmp_path / "config.yaml"
    shutil.copy("config.example.yaml", config_path)
    session_factory = init_db(f"sqlite:///{tmp_path / 'test.db'}")
    config = load_config(config_path)

    service = PumpService(
        config=config,
        session_factory=session_factory,
        config_path=str(config_path),
    )
    mtime_before = config_path.stat().st_mtime
    assert service._config_mtime == mtime_before

    reload_count = 0
    original_reload = service._reload_config

    def counting_reload() -> None:
        nonlocal reload_count
        reload_count += 1
        original_reload()

    service._reload_config = counting_reload  # type: ignore[method-assign]

    service._reload_config_if_changed()
    assert reload_count == 0

    config_path.write_text(
        config_path.read_text(encoding="utf-8") + "\n# touch\n",
        encoding="utf-8",
    )
    mtime_after_touch = config_path.stat().st_mtime
    if mtime_after_touch == mtime_before:
        # Some filesystems only store mtime at 1s resolution; a quick write may not
        # advance stat().st_mtime. Bump explicitly so we exercise reload detection.
        bumped = mtime_before + 1.0
        os.utime(config_path, (bumped, bumped))
        mtime_after_touch = config_path.stat().st_mtime
    assert mtime_after_touch != mtime_before

    service._reload_config_if_changed()
    assert reload_count == 1
    assert service._config_mtime == mtime_after_touch

    service._reload_config_if_changed()
    assert reload_count == 1, "_note_config_mtime after reload must prevent repeated reloads"