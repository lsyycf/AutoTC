from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class Settings:
    project_root: Path
    data_dir: Path
    host: str = "127.0.0.1"
    port: int = 8765
    api_base: str = ""
    api_key: str = ""
    score_model: str = ""
    draft_model: str = ""
    smtp_host: str = ""
    smtp_port: int = 465
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_ssl: bool = True
    smtp_starttls: bool = False
    send_enabled: bool = False
    send_delay_min: float = 20.0
    send_delay_max: float = 30.0

    @classmethod
    def from_env(cls, project_root: Path | None = None) -> "Settings":
        root = (project_root or Path.cwd()).resolve()
        load_dotenv(root / ".env", override=False)
        raw_data_dir = Path(os.getenv("AUTOTC_DATA_DIR", ".autotc"))
        data_dir = raw_data_dir if raw_data_dir.is_absolute() else root / raw_data_dir
        return cls(
            project_root=root,
            data_dir=data_dir.resolve(),
            host=os.getenv("AUTOTC_HOST", "127.0.0.1"),
            port=int(os.getenv("AUTOTC_PORT", "8765")),
            api_base=os.getenv("AUTOTC_API_BASE", "").strip(),
            api_key=os.getenv("AUTOTC_API_KEY", "").strip(),
            score_model=os.getenv("AUTOTC_SCORE_MODEL", "").strip(),
            draft_model=os.getenv("AUTOTC_DRAFT_MODEL", "").strip(),
            smtp_host=os.getenv("AUTOTC_SMTP_HOST", "").strip(),
            smtp_port=int(os.getenv("AUTOTC_SMTP_PORT", "465")),
            smtp_username=os.getenv("AUTOTC_SMTP_USERNAME", "").strip(),
            smtp_password=os.getenv("AUTOTC_SMTP_PASSWORD", "").strip(),
            smtp_from=os.getenv("AUTOTC_SMTP_FROM", "").strip(),
            smtp_ssl=_as_bool(os.getenv("AUTOTC_SMTP_SSL"), True),
            smtp_starttls=_as_bool(os.getenv("AUTOTC_SMTP_STARTTLS"), False),
            send_enabled=_as_bool(os.getenv("AUTOTC_SEND_ENABLED"), False),
            send_delay_min=float(os.getenv("AUTOTC_SEND_DELAY_MIN", "20")),
            send_delay_max=float(os.getenv("AUTOTC_SEND_DELAY_MAX", "30")),
        )

    @property
    def model_configured(self) -> bool:
        return bool(self.api_base and self.api_key and self.score_model and self.draft_model)

    @property
    def smtp_configured(self) -> bool:
        sender = self.smtp_from or self.smtp_username
        return bool(self.smtp_host and self.smtp_username and self.smtp_password and sender)

    def public_status(self) -> dict[str, object]:
        return {
            "model_configured": self.model_configured,
            "smtp_configured": self.smtp_configured,
            "send_enabled": self.send_enabled,
            "send_delay_seconds": [self.send_delay_min, self.send_delay_max],
            "data_dir": str(self.data_dir),
        }
