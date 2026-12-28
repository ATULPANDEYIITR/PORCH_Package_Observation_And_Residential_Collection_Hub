from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from porch_package_observation_and_residential_collection_hub.db import Base
from porch_package_observation_and_residential_collection_hub.models import (
    NotificationOutbox,
    Package,
)
from porch_package_observation_and_residential_collection_hub.notifications import OutboxDispatcher


class SuccessGateway:
    def __init__(self):
        self.sent = []

    def send(self, message):
        self.sent.append(message)


class FailingGateway:
    def send(self, message):
        raise TimeoutError("provider response included sensitive details")


def create_session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    return engine, Session(engine, expire_on_commit=False)


def add_notification(session):
    package = Package(
        tracking_code="PX-9911",
        carrier="Courier",
        unit_number="A-101",
        recipient_name="Resident",
        status="arrived",
        created_by="admin",
    )
    session.add(package)
    session.flush()
    notification = NotificationOutbox(
        package_id=package.id,
        channel="in_app",
        destination="unit:A-101",
        template="package_arrival",
        payload={"tracking_code": "PX-9911"},
    )
    session.add(notification)
    session.commit()
    return notification.id


def test_dispatcher_sends_and_acknowledges_outbox_item():
    engine, session = create_session()
    notification_id = add_notification(session)
    gateway = SuccessGateway()
    result = OutboxDispatcher().dispatch_batch(session, gateway)
    assert result == {"claimed": 1, "sent": 1, "retrying": 0, "failed": 0}
    assert gateway.sent[0].id == notification_id
    notification = session.get(NotificationOutbox, notification_id)
    assert notification.status == "sent"
    assert notification.sent_at is not None
    session.close()
    engine.dispose()


def test_dispatcher_retries_and_dead_letters_without_logging_provider_payload():
    engine, session = create_session()
    notification_id = add_notification(session)
    dispatcher = OutboxDispatcher(max_attempts=2, base_retry_seconds=0)
    first = dispatcher.dispatch_batch(session, FailingGateway())
    assert first["retrying"] == 1
    notification = session.get(NotificationOutbox, notification_id)
    assert notification.status == "pending"
    assert notification.attempts == 1
    second = dispatcher.dispatch_batch(session, FailingGateway())
    assert second["failed"] == 1
    assert notification.status == "failed"
    assert notification.last_error == "TimeoutError"
    assert "sensitive" not in notification.last_error
    session.close()
    engine.dispose()


def test_failed_delivery_is_not_retried_before_backoff_expires():
    engine, session = create_session()
    notification_id = add_notification(session)
    dispatcher = OutboxDispatcher(max_attempts=3, base_retry_seconds=60)
    first = dispatcher.dispatch_batch(session, FailingGateway())
    assert first["retrying"] == 1
    notification = session.get(NotificationOutbox, notification_id)
    assert notification.next_attempt_at is not None
    second = dispatcher.dispatch_batch(session, FailingGateway())
    assert second["claimed"] == 0
    session.close()
    engine.dispose()
