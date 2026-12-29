from __future__ import annotations

from conftest import auth
from sqlalchemy import select

from porch_package_observation_and_residential_collection_hub.models import (
    AuditEvent,
    NotificationOutbox,
)


def create_package(client):
    payload = {
        "tracking_code": "PX-ADMIN-RETRY",
        "carrier": "Courier",
        "unit_number": "A-101",
        "recipient_name": "Resident",
        "recipient_contact": "resident@example.test",
    }
    response = client.post("/api/v1/packages", json=payload, headers=auth())
    assert response.status_code == 201
    return response.json()


def mark_notification_failed(client, package_id: str) -> str:
    factory = client.app.state.session_factory
    with factory() as session:
        notification = session.scalar(
            select(NotificationOutbox).where(NotificationOutbox.package_id == package_id)
        )
        assert notification is not None
        notification.status = "failed"
        notification.attempts = 5
        notification.last_error = "TimeoutError"
        session.commit()
        return notification.id


def test_failed_queue_is_admin_only_and_supports_pagination(client):
    package = create_package(client)
    mark_notification_failed(client, package["id"])

    admin_view = client.get("/api/v1/notifications/outbox/failed", headers=auth("admin"))
    assert admin_view.status_code == 200
    assert len(admin_view.json()) == 1
    assert admin_view.json()[0]["status"] == "failed"
    assert admin_view.json()[0]["attempts"] == 5
    assert admin_view.json()[0]["last_error"] == "TimeoutError"

    assert client.get(
        "/api/v1/notifications/outbox/failed", headers=auth("concierge")
    ).status_code == 403
    assert client.get(
        "/api/v1/notifications/outbox/failed", headers=auth("collector")
    ).status_code == 403
    assert client.get(
        "/api/v1/notifications/outbox/failed?offset=1", headers=auth("admin")
    ).json() == []


def test_admin_retry_resets_delivery_state_and_audits_previous_attempts(client):
    package = create_package(client)
    notification_id = mark_notification_failed(client, package["id"])

    response = client.post(
        f"/api/v1/notifications/outbox/{notification_id}/retry",
        headers=auth("admin"),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "pending"
    assert response.json()["attempts"] == 0
    assert response.json()["last_error"] is None
    assert response.json()["next_attempt_at"] is None

    factory = client.app.state.session_factory
    with factory() as session:
        audit = session.scalar(
            select(AuditEvent).where(
                AuditEvent.resource_id == notification_id,
                AuditEvent.action == "notification.retry_requested",
            )
        )
        assert audit is not None
        assert audit.details == {
            "previous_attempts": 5,
            "previous_error": "TimeoutError",
        }
        notification = session.get(NotificationOutbox, notification_id)
        assert notification is not None
        assert notification.status == "pending"


def test_retry_rejects_non_failed_and_unknown_notifications(client):
    package = create_package(client)
    factory = client.app.state.session_factory
    with factory() as session:
        notification = session.scalar(
            select(NotificationOutbox).where(NotificationOutbox.package_id == package["id"])
        )
        notification_id = notification.id

    conflict = client.post(
        f"/api/v1/notifications/outbox/{notification_id}/retry",
        headers=auth("admin"),
    )
    missing = client.post(
        "/api/v1/notifications/outbox/not-found/retry",
        headers=auth("admin"),
    )
    forbidden = client.post(
        f"/api/v1/notifications/outbox/{notification_id}/retry",
        headers=auth("concierge"),
    )
    assert conflict.status_code == 409
    assert missing.status_code == 404
    assert forbidden.status_code == 403
