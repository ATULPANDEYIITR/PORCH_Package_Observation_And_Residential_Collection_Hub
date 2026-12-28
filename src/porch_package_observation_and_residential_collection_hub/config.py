"""Environment-driven application settings with secure defaults."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str
    environment: str
    api_keys: dict[str, str]
    log_level: str
    create_schema: bool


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
    return Settings(
        database_url=os.getenv("PORCH_DATABASE_URL", "sqlite:///./porch.db"),
        environment=os.getenv("PORCH_ENVIRONMENT", "development").lower(),
        api_keys=api_keys,
        log_level=os.getenv("PORCH_LOG_LEVEL", "INFO").upper(),
        create_schema=os.getenv("PORCH_CREATE_SCHEMA", "true").lower() in {"1", "true", "yes"},
    )
