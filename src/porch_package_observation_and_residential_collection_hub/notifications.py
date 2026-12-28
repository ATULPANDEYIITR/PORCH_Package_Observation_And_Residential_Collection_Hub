"""Provider-neutral notification outbox dispatcher.

A production deployment injects its approved email, SMS or in-app gateway. This
module deliberately does not pretend to deliver messages without one.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Protocol

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from .models import NotificationOutbox


@dataclass(frozen=True, slots=True)
class NotificationMessage:
    id: str
    channel: str
    destination: str
    template: str
    payload: dict


class NotificationGateway(Protocol):
    """Adapter contract implemented by a real messaging provider."""

    def send(self, message: NotificationMessage) -> None:
        """Deliver one message or raise an exception for retry handling."""
        ...


class OutboxDispatcher:
    """Claim and deliver queued events with bounded retries and lease recovery.

    Delivery is at-least-once: a process crash after provider delivery but before
    the database acknowledgement can result in a retry. Gateways should use the
    message ID as their provider idempotency key whenever supported.
    """

    def __init__(self, *, max_attempts: int = 5, lease_minutes: int = 10, base_retry_seconds: int = 30):
        if max_attempts < 1 or lease_minutes < 1 or base_retry_seconds < 0:
            raise ValueError("max_attempts and lease_minutes must be positive; base_retry_seconds cannot be negative")
        self.max_attempts = max_attempts
        self.lease = timedelta(minutes=lease_minutes)
        self.base_retry_seconds = base_retry_seconds

    def dispatch_batch(self, session: Session, gateway: NotificationGateway, *, batch_size: int = 50) -> dict[str, int]:
        if not 1 <= batch_size <= 500:
            raise ValueError("batch_size must be between 1 and 500")
        now = datetime.now(timezone.utc)
        stale_before = now - self.lease
        claim_query = (
            select(NotificationOutbox)
            .where(
                or_(
                    (NotificationOutbox.status == "pending")
                    & (or_(NotificationOutbox.next_attempt_at.is_(None), NotificationOutbox.next_attempt_at <= now)),
                    (NotificationOutbox.status == "processing") & (NotificationOutbox.processing_at < stale_before),
                )
            )
            .order_by(NotificationOutbox.created_at)
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
        claimed = list(session.scalars(claim_query))
        claimed_ids = [item.id for item in claimed]
        for item in claimed:
            item.status = "processing"
            item.processing_at = now
            item.attempts += 1
        session.commit()

        result = {"claimed": len(claimed_ids), "sent": 0, "retrying": 0, "failed": 0}
        for notification_id in claimed_ids:
            item = session.get(NotificationOutbox, notification_id)
            if item is None:
                continue
            message = NotificationMessage(
                id=item.id,
                channel=item.channel,
                destination=item.destination,
                template=item.template,
                payload=item.payload,
            )
            try:
                gateway.send(message)
            except Exception as exc:
                item.last_error = type(exc).__name__[:240]
                item.processing_at = None
                if item.attempts >= self.max_attempts:
                    item.status = "failed"
                    item.next_attempt_at = None
                    result["failed"] += 1
                else:
                    item.status = "pending"
                    delay = min(self.base_retry_seconds * (2 ** (item.attempts - 1)), 3600)
                    item.next_attempt_at = datetime.now(timezone.utc) + timedelta(seconds=delay)
                    result["retrying"] += 1
            else:
                item.status = "sent"
                item.sent_at = datetime.now(timezone.utc)
                item.processing_at = None
                item.next_attempt_at = None
                item.last_error = None
                result["sent"] += 1
            session.commit()
        return result
