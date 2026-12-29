"""Validated API request and response contracts."""
from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .domain import NotificationStatus, PackageStatus, VerificationMethod


class PackageCreate(BaseModel):
    tracking_code: str = Field(min_length=3, max_length=64)
    carrier: str = Field(min_length=1, max_length=80)
    sender: str | None = Field(default=None, max_length=120)
    unit_number: str = Field(min_length=1, max_length=32)
    recipient_name: str = Field(min_length=1, max_length=120)
    recipient_contact: str | None = Field(default=None, max_length=160)
    description: str | None = Field(default=None, max_length=240)

    @field_validator("tracking_code", "carrier", "unit_number", "recipient_name")
    @classmethod
    def non_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("value must not be blank")
        return value.strip()


class CollectionCreate(BaseModel):
    recipient_name: str = Field(min_length=1, max_length=120)
    verification_method: VerificationMethod
    verification_note: str | None = Field(default=None, max_length=240)


class TerminalStatusUpdate(BaseModel):
    status: PackageStatus
    reason: str = Field(min_length=3, max_length=240)


class CollectionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    package_id: str
    collected_by: str
    recipient_name: str
    verification_method: str
    verification_note: str | None
    handed_over_at: datetime


class PackageResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    tracking_code: str
    carrier: str
    sender: str | None
    unit_number: str
    recipient_name: str
    recipient_contact: str | None
    description: str | None
    status: PackageStatus
    version: int
    received_at: datetime
    notified_at: datetime | None
    collected_at: datetime | None
    created_by: str
    created_at: datetime
    updated_at: datetime


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    package_id: str
    channel: str
    destination: str
    template: str
    status: NotificationStatus
    attempts: int
    last_error: str | None
    next_attempt_at: datetime | None
    created_at: datetime
    sent_at: datetime | None


class AuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    actor: str
    action: str
    resource_type: str
    resource_id: str
    details: dict
    created_at: datetime
