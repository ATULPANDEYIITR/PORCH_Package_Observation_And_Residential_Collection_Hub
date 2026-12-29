"""Environment-driven application settings with secure defaults."""
from __future__ import annotations

import json
import math
import os
from dataclasses import dataclass


def _int_setting(name: str, default: int, *, minimum: int, maximum: int) -> int:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer") from exc
    if not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


def _float_setting(name: str, default: float, *, minimum: float, maximum: float) -> float:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = float(raw)
    except ValueError as exc:
        raise ValueError(f"{name} must be a number") from exc
    if not math.isfinite(value) or not minimum <= value <= maximum:
        raise ValueError(f"{name} must be between {minimum} and {maximum}")
    return value


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    environment: str
    api_keys: dict[str, str]
    log_level: str
    create_schema: bool
    notification_webhook_url: str | None
    notification_webhook_token: str | None
    notification_webhook_timeout_seconds: float
    notification_poll_interval_seconds: float
    notification_batch_size: int
    notification_max_attempts: int


def load_settings() -> Settings:
    raw_keys = os.getenv("PORCH_API_KEYS_JSON", "{}").strip()
    try:
        api_keys = json.loads(raw_keys)
    except json.JSONDecodeError as exc:
        raise ValueError("PORCH_API_KEYS_JSON must contain valid JSON") from exc
    if not isinstance(api_keys, dict) or any(not isinstance(k, str) or not isinstance(v, str) for k, v in api_keys.items()):
        raise ValueError("PORCH_API_KEYS_JSON must be a JSON object mapping API keys to roles")
    api_keys = dict(api_keys)
    single_token = os.getenv("PORCH_API_TOKEN", "").strip()
    if single_token:
        api_keys[single_token] = "admin"

    webhook_url = os.getenv("PORCH_NOTIFICATION_WEBHOOK_URL", "").strip() or None
    webhook_token = os.getenv("PORCH_NOTIFICATION_WEBHOOK_TOKEN", "").strip() or None
    if bool(webhook_url) != bool(webhook_token):
        raise ValueError(
            "PORCH_NOTIFICATION_WEBHOOK_URL and PORCH_NOTIFICATION_WEBHOOK_TOKEN must be configured together"
        )

    return Settings(
        database_url=os.getenv("PORCH_DATABASE_URL", "sqlite:///./porch.db"),
        environment=os.getenv("PORCH_ENVIRONMENT", "development").lower(),
        api_keys=api_keys,
        log_level=os.getenv("PORCH_LOG_LEVEL", "INFO").upper(),
        create_schema=os.getenv("PORCH_CREATE_SCHEMA", "true").lower() in {"1", "true", "yes"},
        notification_webhook_url=webhook_url,
        notification_webhook_token=webhook_token,
        notification_webhook_timeout_seconds=_float_setting(
            "PORCH_NOTIFICATION_WEBHOOK_TIMEOUT_SECONDS", 10.0, minimum=1.0, maximum=60.0
        ),
        notification_poll_interval_seconds=_float_setting(
            "PORCH_NOTIFICATION_POLL_INTERVAL_SECONDS", 5.0, minimum=0.5, maximum=300.0
        ),
        notification_batch_size=_int_setting(
            "PORCH_NOTIFICATION_BATCH_SIZE", 50, minimum=1, maximum=500
        ),
        notification_max_attempts=_int_setting(
            "PORCH_NOTIFICATION_MAX_ATTEMPTS", 5, minimum=1, maximum=20
        ),
    )
