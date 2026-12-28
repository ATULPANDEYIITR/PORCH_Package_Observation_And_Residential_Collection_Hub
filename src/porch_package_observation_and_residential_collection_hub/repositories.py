"""Database query helpers kept separate from business rules."""
from __future__ import annotations

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from .models import AuditEvent, NotificationOutbox, Package


class PackageRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(self, package: Package) -> Package:
        self.session.add(package)
        self.session.flush()
        return package

    def get(self, package_id: str) -> Package | None:
        return self.session.get(Package, package_id)

    def get_by_tracking_code(self, tracking_code: str) -> Package | None:
        return self.session.scalar(select(Package).where(Package.tracking_code == tracking_code))

    def list(self, *, status: str | None = None, unit_number: str | None = None, offset: int = 0, limit: int = 50) -> list[Package]:
        statement: Select = select(Package).order_by(Package.received_at.desc()).offset(offset).limit(limit)
        if status:
            statement = statement.where(Package.status == status)
        if unit_number:
            statement = statement.where(Package.unit_number == unit_number)
        return list(self.session.scalars(statement))


class AuditRepository:
    def __init__(self, session: Session):
        self.session = session

    def record(self, *, actor: str, action: str, resource_type: str, resource_id: str, details: dict | None = None) -> AuditEvent:
        event = AuditEvent(actor=actor, action=action, resource_type=resource_type, resource_id=resource_id, details=details or {})
        self.session.add(event)
        self.session.flush()
        return event


class NotificationRepository:
    def __init__(self, session: Session):
        self.session = session

    def add(self, notification: NotificationOutbox) -> NotificationOutbox:
        self.session.add(notification)
        self.session.flush()
        return notification

    def list_pending(self, *, limit: int = 100) -> list[NotificationOutbox]:
        return list(self.session.scalars(select(NotificationOutbox).where(NotificationOutbox.status == "pending").order_by(NotificationOutbox.created_at).limit(limit)))
