from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from .models import ProjectState, utc_now


class StateStore:
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir.resolve()
        self.state_path = self.data_dir / "state.json"
        self.upload_dir = self.data_dir / "uploads"
        self.outbox_dir = self.data_dir / "outbox"
        self.scraper_dir = self.data_dir / "scrapers"
        self._lock = threading.RLock()
        for path in (self.data_dir, self.upload_dir, self.outbox_dir, self.scraper_dir):
            path.mkdir(parents=True, exist_ok=True)

    def load(self) -> ProjectState:
        with self._lock:
            if not self.state_path.exists():
                return ProjectState()
            return ProjectState.model_validate_json(self.state_path.read_text(encoding="utf-8"))

    def save(self, state: ProjectState) -> ProjectState:
        with self._lock:
            state.updated_at = utc_now()
            temporary = self.state_path.with_suffix(".tmp")
            temporary.write_text(
                json.dumps(state.model_dump(mode="json"), ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
            os.replace(temporary, self.state_path)
            return state
