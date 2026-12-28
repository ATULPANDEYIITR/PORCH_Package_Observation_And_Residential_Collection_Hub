"""Transactional package and custody use cases."""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .domain import NotificationChannel, PackageStatus, VerificationMethod, require_transition
from .models import CollectionRecord, NotificationOutbox, Package
from .repositories import AuditRepository, NotificationRepository, PackageRepository

_TRACKING_CODE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{2,63}$")
_UNIT_NUMBER = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 ./-]{0,31}$")


class NotFoundError(LookupError):
    """Requested domain entity does not exist."""


class ConflictError(ValueError):
    """Operation conflicts with existing state or unique data."""


class PackageService:
    def __init__(self, session: Session):
        self.session = session
        self.packages = PackageRepository(session)
        self.audit = AuditRepository(session)
        self.notifications = NotificationRepository(session)

    def create_package(self, data: dict, *, actor: str) -> Package:
        tracking_code = str(data["tracking_code"]).strip().upper()
        unit_number = str(data["unit_number"]).strip()
        if not _TRACKING_CODE.fullmatch(tracking_code):
            raise ValueError("tracking_code must be 3-64 safe letters, numbers or . _ / - characters")
        if not _UNIT_NUMBER.fullmatch(unit_number):
            raise ValueError("unit_number contains unsupported characters or is too long")
        if self.packages.get_by_tracking_code(tracking_code):
            raise ConflictError("A package with this tracking_code already exists")
        package = Package(
            tracking_code=tracking_code,
            carrier=str(data["carrier"]).strip(),
            sender=(str(data["sender"]).strip() or None) if data.get("sender") else None,
            unit_number=unit_number,
            recipient_name=str(data["recipient_name"]).strip(),
            recipient_contact=(str(data["recipient_contact"]).strip() or None) if data.get("recipient_contact") else None,
            description=(str(data["description"]).strip() or None) if data.get("description") else None,
            status=PackageStatus.ARRIVED.value,
            created_by=actor,
        )
        self.packages.add(package)
        self.audit.record(actor=actor, action="package.arrived", resource_type="package", resource_id=package.id, details={"tracking_code": tracking_code, "unit_number": unit_number})
        self.notifications.add(NotificationOutbox(
            package_id=package.id,
            channel=NotificationChannel.IN_APP.value,
            destination=f"unit:{unit_number}",
            template="package_arrival",
            payload={"tracking_code": tracking_code, "unit_number": unit_number, "recipient_name": package.recipient_name},
        ))
        return package

    def get_package(self, package_id: str) -> Package:
        package = self.packages.get(package_id)
        if package is None:
            raise NotFoundError(f"Package {package_id} was not found")
        return package

    def list_packages(self, *, status: str | None = None, unit_number: str | None = None, offset: int = 0, limit: int = 50) -> list[Package]:
        if status is not None:
            PackageStatus(status)
        return self.packages.list(status=status, unit_number=unit_number, offset=offset, limit=limit)

    def mark_notified(self, package_id: str, *, actor: str) -> Package:
        package = self.get_package(package_id)
        require_transition(package.status, PackageStatus.NOTIFIED)
        package.status = PackageStatus.NOTIFIED.value
        package.notified_at = datetime.now(timezone.utc)
        self.audit.record(actor=actor, action="package.notified", resource_type="package", resource_id=package.id)
        return package

    def collect_package(self, package_id: str, *, actor: str, recipient_name: str, verification_method: str, verification_note: str | None = None) -> Package:
        package = self.get_package(package_id)
        require_transition(package.status, PackageStatus.COLLECTED)
        if recipient_name.strip().casefold() != package.recipient_name.casefold():
            raise ValueError("collection recipient does not match the registered package recipient")
        method = VerificationMethod(verification_method)
        package.status = PackageStatus.COLLECTED.value
        package.collected_at = datetime.now(timezone.utc)
        self.session.add(CollectionRecord(
            package_id=package.id,
            collected_by=actor,
            recipient_name=recipient_name.strip(),
            verification_method=method.value,
            verification_note=(verification_note.strip()[:240] if verification_note else None),
        ))
        self.audit.record(actor=actor, action="package.collected", resource_type="package", resource_id=package.id, details={"verification_method": method.value})
        return package

    def change_terminal_status(self, package_id: str, *, target_status: str, actor: str, reason: str) -> Package:
        target = PackageStatus(target_status)
        if target not in {PackageStatus.RETURNED, PackageStatus.LOST}:
            raise ValueError("target_status must be returned or lost")
        package = self.get_package(package_id)
        require_transition(package.status, target)
        package.status = target.value
        self.audit.record(actor=actor, action=f"package.{target.value}", resource_type="package", resource_id=package.id, details={"reason": reason.strip()[:240]})
        return package


def analytics_summary(session: Session) -> dict:
    counts = {str(status): int(count) for status, count in session.execute(select(Package.status, func.count()).group_by(Package.status))}
    for status in PackageStatus:
        counts.setdefault(status.value, 0)
    total = sum(counts.values())
    collection_count = int(session.scalar(select(func.count(CollectionRecord.id))) or 0)
    pending_notifications = int(session.scalar(select(func.count(NotificationOutbox.id)).where(NotificationOutbox.status == "pending")) or 0)
    return {"total_packages": total, "by_status": counts, "collection_records": collection_count, "pending_notifications": pending_notifications}
