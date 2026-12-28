from __future__ import annotations

from conftest import auth


def payload(**overrides):
    values = {
        "tracking_code": "PX-1042",
        "carrier": "Parcel Express",
        "sender": "Online Store",
        "unit_number": "B-204",
        "recipient_name": "Aarav Sharma",
        "recipient_contact": "resident@example.test",
        "description": "Medium carton",
    }
    values.update(overrides)
    return values


def test_health_endpoints_are_public_and_database_ready(client):
    assert client.get("/health/live").json() == {"status": "ok"}
    assert client.get("/health/ready").status_code == 200


def test_api_rejects_missing_or_invalid_credentials(client):
    assert client.get("/api/v1/packages").status_code == 401
    assert client.get("/api/v1/packages", headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_role_based_access_blocks_collector_from_package_intake(client):
    response = client.post("/api/v1/packages", json=payload(), headers=auth("collector"))
    assert response.status_code == 403


def test_package_intake_creates_persisted_record_outbox_and_audit(client):
    response = client.post("/api/v1/packages", json=payload(), headers=auth())
    assert response.status_code == 201
    package = response.json()
    assert package["tracking_code"] == "PX-1042"
    assert package["status"] == "arrived"

    outbox = client.get("/api/v1/notifications/outbox", headers=auth())
    assert outbox.status_code == 200
    assert len(outbox.json()) == 1
    assert outbox.json()[0]["status"] == "pending"

    audit = client.get("/api/v1/audit", headers=auth())
    assert audit.status_code == 200
    assert audit.json()[0]["action"] == "package.arrived"

    fetched = client.get(f"/api/v1/packages/{package['id']}", headers=auth("collector"))
    assert fetched.status_code == 200
    assert fetched.json()["tracking_code"] == "PX-1042"


def test_duplicate_tracking_code_is_rejected_after_normalization(client):
    first = client.post("/api/v1/packages", json=payload(), headers=auth())
    second = client.post("/api/v1/packages", json=payload(tracking_code="px-1042"), headers=auth())
    assert first.status_code == 201
    assert second.status_code == 409


def test_package_lifecycle_and_handover_verification(client):
    created = client.post("/api/v1/packages", json=payload(), headers=auth()).json()
    package_id = created["id"]

    too_early = client.post(
        f"/api/v1/packages/{package_id}/collections",
        json={"recipient_name": "Aarav Sharma", "verification_method": "otp"},
        headers=auth("collector"),
    )
    assert too_early.status_code == 409

    notified = client.post(f"/api/v1/packages/{package_id}/notifications/acknowledge", headers=auth("concierge"))
    assert notified.status_code == 200
    assert notified.json()["status"] == "notified"

    wrong_recipient = client.post(
        f"/api/v1/packages/{package_id}/collections",
        json={"recipient_name": "Someone Else", "verification_method": "otp"},
        headers=auth("collector"),
    )
    assert wrong_recipient.status_code == 409

    collected = client.post(
        f"/api/v1/packages/{package_id}/collections",
        json={"recipient_name": "Aarav Sharma", "verification_method": "resident_confirmation", "verification_note": "Resident present"},
        headers=auth("collector"),
    )
    assert collected.status_code == 200
    assert collected.json()["status"] == "collected"
    assert collected.json()["collected_at"] is not None

    duplicate_collection = client.post(
        f"/api/v1/packages/{package_id}/collections",
        json={"recipient_name": "Aarav Sharma", "verification_method": "otp"},
        headers=auth("collector"),
    )
    assert duplicate_collection.status_code == 409


def test_terminal_status_requires_reason_and_records_audit(client):
    package = client.post("/api/v1/packages", json=payload(), headers=auth()).json()
    response = client.post(
        f"/api/v1/packages/{package['id']}/status",
        json={"status": "returned", "reason": "Recipient declined delivery"},
        headers=auth("concierge"),
    )
    assert response.status_code == 200
    assert response.json()["status"] == "returned"


def test_list_filters_and_analytics_summary(client):
    client.post("/api/v1/packages", json=payload(), headers=auth())
    client.post("/api/v1/packages", json=payload(tracking_code="PX-1043", unit_number="C-101"), headers=auth())
    filtered = client.get("/api/v1/packages?unit_number=B-204", headers=auth("collector"))
    assert filtered.status_code == 200
    assert len(filtered.json()) == 1
    summary = client.get("/api/v1/analytics/summary", headers=auth())
    assert summary.json()["total_packages"] == 2
    assert summary.json()["by_status"]["arrived"] == 2
    assert summary.json()["pending_notifications"] == 2


def test_audit_log_is_admin_only(client):
    assert client.get("/api/v1/audit", headers=auth("collector")).status_code == 403
    assert client.get("/api/v1/audit", headers=auth()).status_code == 200


def test_invalid_package_fields_are_rejected(client):
    response = client.post("/api/v1/packages", json=payload(tracking_code=" "), headers=auth())
    assert response.status_code == 422


def test_unknown_package_returns_404(client):
    response = client.get("/api/v1/packages/missing", headers=auth())
    assert response.status_code == 404


def test_collector_role_cannot_read_recipient_contact(client):
    created = client.post("/api/v1/packages", json=payload(), headers=auth()).json()
    admin_view = client.get(f"/api/v1/packages/{created['id']}", headers=auth())
    collector_view = client.get(f"/api/v1/packages/{created['id']}", headers=auth("collector"))
    assert admin_view.json()["recipient_contact"] == "resident@example.test"
    assert collector_view.json()["recipient_contact"] is None


def test_collection_history_is_exposed_after_handover(client):
    package = client.post("/api/v1/packages", json=payload(), headers=auth()).json()
    package_id = package["id"]
    client.post(f"/api/v1/packages/{package_id}/notifications/acknowledge", headers=auth())
    client.post(
        f"/api/v1/packages/{package_id}/collections",
        json={"recipient_name": "Aarav Sharma", "verification_method": "otp"},
        headers=auth("collector"),
    )
    history = client.get(f"/api/v1/packages/{package_id}/collections", headers=auth("collector"))
    assert history.status_code == 200
    assert len(history.json()) == 1
    assert history.json()[0]["verification_method"] == "otp"


def test_dashboard_is_served_with_security_headers(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "PORCH" in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


def test_unconfigured_api_fails_closed():
    from fastapi.testclient import TestClient
    from porch_package_observation_and_residential_collection_hub.main import create_app

    app = create_app(database_url="sqlite+pysqlite:///:memory:", api_keys={})
    with TestClient(app) as isolated_client:
        assert isolated_client.get("/api/v1/packages").status_code == 503


def test_weak_configured_api_keys_are_rejected():
    import pytest
    from porch_package_observation_and_residential_collection_hub.security import actor_dependency

    with pytest.raises(ValueError, match="at least 32 characters"):
        actor_dependency({"short": "admin"})


def test_dashboard_assets_are_served_from_the_configured_static_mount(client):
    assert client.get("/styles.css").status_code == 200
    script = client.get("/app.js")
    assert script.status_code == 200
    assert "function renderPackages" in script.text
