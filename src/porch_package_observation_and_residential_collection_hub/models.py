"""Persistent SQLAlchemy models for packages, custody, notifications and audit."""
from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Package(Base):
    __tablename__ = "packages"
    __table_args__ = (
        UniqueConstraint("tracking_code", name="uq_packages_tracking_code"),
        CheckConstraint("length(tracking_code) BETWEEN 3 AND 64", name="ck_packages_tracking_code_length"),
        CheckConstraint("length(unit_number) BETWEEN 1 AND 32", name="ck_packages_unit_number_length"),
        CheckConstraint("status IN ('arrived', 'notified', 'collected', 'returned', 'lost')", name="ck_packages_status"),
        Index("ix_packages_status_received_at", "status", "received_at"),
        Index("ix_packages_unit_status", "unit_number", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    tracking_code: Mapped[str] = mapped_column(String(64), nullable=False)
    carrier: Mapped[str] = mapped_column(String(80), nullable=False)
    sender: Mapped[str | None] = mapped_column(String(120))
    unit_number: Mapped[str] = mapped_column(String(32), nullable=False)
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    recipient_contact: Mapped[str | None] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(String(240))
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="arrived")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    collected_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str] = mapped_column(String(80), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now)

    collections: Mapped[list[CollectionRecord]] = relationship(back_populates="package", cascade="all, delete-orphan")
    notifications: Mapped[list[NotificationOutbox]] = relationship(back_populates="package", cascade="all, delete-orphan")
    __mapper_args__ = {"version_id_col": version}


class CollectionRecord(Base):
    __tablename__ = "collection_records"
    __table_args__ = (
        Index("ix_collection_records_package_handover", "package_id", "handed_over_at"),
        CheckConstraint("verification_method IN ('otp', 'id_check', 'resident_confirmation')", name="ck_collection_records_verification_method"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    package_id: Mapped[str] = mapped_column(ForeignKey("packages.id", ondelete="RESTRICT"), nullable=False)
    collected_by: Mapped[str] = mapped_column(String(80), nullable=False)
    recipient_name: Mapped[str] = mapped_column(String(120), nullable=False)
    verification_method: Mapped[str] = mapped_column(String(32), nullable=False)
    verification_note: Mapped[str | None] = mapped_column(String(240))
    handed_over_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    package: Mapped[Package] = relationship(back_populates="collections")


class NotificationOutbox(Base):
    __tablename__ = "notification_outbox"
    __table_args__ = (
        Index("ix_notification_outbox_status_created", "status", "created_at"),
        CheckConstraint("attempts >= 0", name="ck_notification_outbox_attempts_nonnegative"),
        CheckConstraint("status IN ('pending', 'processing', 'sent', 'failed')", name="ck_notification_outbox_status"),
        CheckConstraint("channel IN ('in_app', 'email', 'sms')", name="ck_notification_outbox_channel"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    package_id: Mapped[str] = mapped_column(ForeignKey("packages.id", ondelete="RESTRICT"), nullable=False)
    channel: Mapped[str] = mapped_column(String(16), nullable=False)
    destination: Mapped[str] = mapped_column(String(160), nullable=False)
    template: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    processing_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(String(240))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    package: Mapped[Package] = relationship(back_populates="notifications")


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_resource_created", "resource_type", "resource_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    actor: Mapped[str] = mapped_column(String(80), nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(36), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
