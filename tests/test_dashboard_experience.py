from __future__ import annotations

import json

from fastapi.testclient import TestClient


def test_dashboard_serves_the_complete_operator_experience(client: TestClient):
    page = client.get("/")
    assert page.status_code == 200
    assert "The front desk" in page.text
    assert 'id="overview-view"' in page.text
    assert 'id="packages-view"' in page.text
    assert 'id="notifications-view"' in page.text
    assert 'id="detail-dialog"' in page.text
    assert 'id="collection-dialog"' in page.text
    assert 'id="theme-toggle"' in page.text
    assert 'id="package-search"' in page.text
    assert 'id="export-page"' in page.text
    assert 'id="terminal-status-form"' in page.text


def test_dashboard_assets_are_packaged_and_served(client: TestClient):
    assets = [
        "/theme.css",
        "/styles.css",
        "/components.css",
        "/app.js",
        "/manifest.webmanifest",
        "/service-worker.js",
        "/offline.html",
        "/icons/porch-mark.svg",
    ]
    for path in assets:
        response = client.get(path)
        assert response.status_code == 200, path
        assert response.content


def test_web_app_manifest_declares_installable_scope(client: TestClient):
    response = client.get("/manifest.webmanifest")
    assert response.status_code == 200
    manifest = json.loads(response.text)
    assert manifest["start_url"] == "/"
    assert manifest["scope"] == "/"
    assert manifest["display"] == "standalone"
    assert manifest["icons"][0]["src"] == "/icons/porch-mark.svg"


def test_service_worker_never_caches_authenticated_api_responses(client: TestClient):
    response = client.get("/service-worker.js")
    assert response.status_code == 200
    assert 'url.pathname.startsWith("/api/")' in response.text
    assert 'url.pathname.startsWith("/health/")' in response.text
    assert 'request.method !== "GET"' in response.text


def test_dashboard_script_has_real_api_views_without_persisting_keys(client: TestClient):
    script = client.get("/app.js")
    assert script.status_code == 200
    assert '"/api/v1/analytics/summary"' in script.text
    assert '"/api/v1/audit?limit=7"' in script.text
    assert '"/api/v1/notifications/outbox/failed?limit=12"' in script.text
    assert '"/api/v1/notifications/outbox/"' in script.text
    assert "localStorage.setItem(\"porch-api-key\"" not in script.text
    assert "function renderPackages(packages)" in script.text
    assert "function exportCurrentPage()" in script.text
    assert '"/api/v1/packages/" + encodeURIComponent(packageId) + "/status"' in script.text
    assert "recipient_contact" not in script.text[script.text.index("function exportCurrentPage()"):script.text.index("async function loadPackages()")]
