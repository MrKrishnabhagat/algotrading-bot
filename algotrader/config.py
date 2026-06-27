"""Configuration loading: YAML strategy params + .env secrets."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

try:
    from dotenv import load_dotenv
except Exception:  # pragma: no cover - dotenv optional
    def load_dotenv(*_a, **_k):
        return False

PACKAGE_ROOT = Path(__file__).resolve().parent
PROJECT_ROOT = PACKAGE_ROOT.parent
DEFAULT_CONFIG = PROJECT_ROOT / "config" / "config.yaml"


@dataclass
class EmailConfig:
    host: str = "smtp.gmail.com"
    port: int = 587
    user: str = ""
    password: str = ""
    sender: str = ""
    recipients: list[str] = field(default_factory=list)
    dry_run: bool = True
    subject_prefix: str = "[AlgoTrader]"

    @property
    def configured(self) -> bool:
        return bool(self.host and self.user and self.password and self.recipients)


@dataclass
class Config:
    raw: dict[str, Any]
    project_root: Path
    email: EmailConfig

    # convenience accessors -------------------------------------------------
    def section(self, *keys: str, default: Any = None) -> Any:
        node: Any = self.raw
        for key in keys:
            if not isinstance(node, dict) or key not in node:
                return default
            node = node[key]
        return node

    def path(self, relative: str) -> Path:
        p = Path(relative)
        return p if p.is_absolute() else self.project_root / p


def _env_bool(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def load_config(config_path: str | os.PathLike | None = None) -> Config:
    """Load YAML config and overlay environment (.env) for secrets."""
    load_dotenv(PROJECT_ROOT / ".env")
    path = Path(config_path) if config_path else DEFAULT_CONFIG
    raw: dict[str, Any] = {}
    if path.exists():
        with open(path, "r", encoding="utf-8") as fh:
            raw = yaml.safe_load(fh) or {}

    recipients = [r.strip() for r in os.getenv("ALERT_TO", "").split(",") if r.strip()]
    email = EmailConfig(
        host=os.getenv("SMTP_HOST", "smtp.gmail.com"),
        port=int(os.getenv("SMTP_PORT", "587")),
        user=os.getenv("SMTP_USER", ""),
        password=os.getenv("SMTP_PASSWORD", ""),
        sender=os.getenv("ALERT_FROM", os.getenv("SMTP_USER", "")),
        recipients=recipients,
        dry_run=_env_bool("EMAIL_DRY_RUN", True),
        subject_prefix=str(
            (raw.get("alerts", {}).get("email", {}) or {}).get("subject_prefix", "[AlgoTrader]")
        ),
    )
    return Config(raw=raw, project_root=PROJECT_ROOT, email=email)
