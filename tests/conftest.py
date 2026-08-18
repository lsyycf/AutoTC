from __future__ import annotations

from pathlib import Path

import pytest

from autotc.config import Settings
from autotc.storage import StateStore


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(project_root=tmp_path, data_dir=tmp_path / ".autotc")


@pytest.fixture
def store(settings: Settings) -> StateStore:
    return StateStore(settings.data_dir)
