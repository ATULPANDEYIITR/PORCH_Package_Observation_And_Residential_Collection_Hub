"""Backward-compatible in-memory ProjectService from the original scaffold.

The production HTTP application uses PackageService and SQLAlchemy persistence.
This small adapter remains only for callers of the original library API.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


@dataclass(slots=True)
class ProjectRecord:
    data: dict[str, Any]
    id: str = field(default_factory=lambda: str(uuid4()))
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def __post_init__(self) -> None:
        if not isinstance(self.data, dict) or not self.data:
            raise ValueError("data must be a non-empty dictionary")


class ProjectService:
    """Legacy process-local adapter; use PackageService for durable application data."""

    def __init__(self) -> None:
        self._records: dict[str, ProjectRecord] = {}

    def create(self, payload: dict[str, Any]) -> dict[str, Any]:
        record = ProjectRecord(data=dict(payload))
        self._records[record.id] = record
        return {"id": record.id, **record.data}

    def get(self, record_id: str) -> dict[str, Any]:
        record = self._records.get(record_id)
        if record is None:
            raise KeyError(f"Record not found: {record_id}")
        return {"id": record.id, **record.data}

    def list(self) -> list[dict[str, Any]]:
        return [{"id": record.id, **record.data} for record in self._records.values()]
