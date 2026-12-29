from __future__ import annotations

import pytest

from porch_package_observation_and_residential_collection_hub.db import (
    Base,
    build_engine,
    build_session_factory,
)
from porch_package_observation_and_residential_collection_hub.models import (
    NotificationOutbox,
    Package,
)
from porch_package_observation_and_residential_collection_hub.worker import run_worker


class SuccessGateway:
    def __init__(self):
        self.sent_ids: list[str] = []

    def send(self, message):
        self.sent_ids.append(message.id)


def test_worker_processes_one_batch_and_persists_delivery():
    engine = build_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = build_session_factory(engine)
    gateway = SuccessGateway()

    with factory() as session:
        package = Package(
            tracking_code="PX-2001",
            carrier="Courier",
            unit_number="A-101",
            recipient_name="Resident",
            status="arrived",
            created_by="admin:test",
        )
        session.add(package)
        session.flush()
        notification = NotificationOutbox(
            package_id=package.id,
            channel="in_app",
            destination="unit:A-101",
            template="package_arrival",
            payload={"tracking_code": "PX-2001"},
        )
        session.add(notification)
        session.commit()
        notification_id = notification.id

    try:
        result = run_worker(factory, gateway, once=True)
        assert result == {"claimed": 1, "sent": 1, "retrying": 0, "failed": 0}
        assert gateway.sent_ids == [notification_id]
        with factory() as session:
            saved = session.get(NotificationOutbox, notification_id)
            assert saved is not None
            assert saved.status == "sent"
            assert saved.sent_at is not None
    finally:
        engine.dispose()


def test_worker_rejects_unbounded_polling_configuration():
    engine = build_engine("sqlite+pysqlite:///:memory:")
    factory = build_session_factory(engine)
    try:
        with pytest.raises(ValueError):
            run_worker(factory, SuccessGateway(), poll_interval_seconds=0.01, once=True)
    finally:
        engine.dispose()
