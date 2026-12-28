"""Domain-level values and transition rules for package custody."""
from __future__ import annotations

from enum import StrEnum


class PackageStatus(StrEnum):
    ARRIVED = "arrived"
    NOTIFIED = "notified"
    COLLECTED = "collected"
    RETURNED = "returned"
    LOST = "lost"


class NotificationStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    SENT = "sent"
    FAILED = "failed"


class NotificationChannel(StrEnum):
    IN_APP = "in_app"
    EMAIL = "email"
    SMS = "sms"


class VerificationMethod(StrEnum):
    OTP = "otp"
    ID_CHECK = "id_check"
    RESIDENT_CONFIRMATION = "resident_confirmation"


ALLOWED_TRANSITIONS: dict[PackageStatus, frozenset[PackageStatus]] = {
    PackageStatus.ARRIVED: frozenset({PackageStatus.NOTIFIED, PackageStatus.RETURNED, PackageStatus.LOST}),
    PackageStatus.NOTIFIED: frozenset({PackageStatus.COLLECTED, PackageStatus.RETURNED, PackageStatus.LOST}),
    PackageStatus.COLLECTED: frozenset(),
    PackageStatus.RETURNED: frozenset(),
    PackageStatus.LOST: frozenset(),
}


def can_transition(current: PackageStatus | str, target: PackageStatus | str) -> bool:
    """Return whether a package may move from current to target state."""
    return PackageStatus(target) in ALLOWED_TRANSITIONS[PackageStatus(current)]


def require_transition(current: PackageStatus | str, target: PackageStatus | str) -> None:
    """Raise ValueError when a requested package state change is invalid."""
    current_status, target_status = PackageStatus(current), PackageStatus(target)
    if target_status not in ALLOWED_TRANSITIONS[current_status]:
        raise ValueError(f"Invalid package transition: {current_status.value} -> {target_status.value}")
