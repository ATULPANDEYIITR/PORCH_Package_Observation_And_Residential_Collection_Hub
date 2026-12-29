from __future__ import annotations

import json
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

import pytest

from porch_package_observation_and_residential_collection_hub.gateways import (
    NotificationDeliveryError,
    WebhookNotificationGateway,
)
from porch_package_observation_and_residential_collection_hub.notifications import (
    NotificationMessage,
)


def message() -> NotificationMessage:
    return NotificationMessage(
        id="outbox-123",
        channel="email",
        destination="resident@example.test",
        template="package_arrival",
        payload={"tracking_code": "PX-1001"},
    )


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://example.test/hook",
        "https://user:password@example.test/hook",
        "https://example.test/hook?token=inline",
        "https://example.test/hook#fragment",
    ],
)
def test_gateway_rejects_unsafe_endpoint_forms(endpoint):
    with pytest.raises(ValueError):
        WebhookNotificationGateway(endpoint, "long-test-token")


def test_gateway_posts_event_with_bearer_and_idempotency_headers():
    gateway = WebhookNotificationGateway(
        "https://notifications.example.test/porch",
        "opaque-test-token",
        timeout_seconds=8,
    )
    response = MagicMock()
    response.status = 202
    response.__enter__.return_value = response
    opener = MagicMock()
    opener.open.return_value = response

    with patch(
        "porch_package_observation_and_residential_collection_hub.gateways.urlrequest.build_opener",
        return_value=opener,
    ):
        gateway.send(message())

    request = opener.open.call_args.args[0]
    headers = {key.lower(): value for key, value in request.header_items()}
    body = json.loads(request.data.decode("utf-8"))
    assert request.get_method() == "POST"
    assert headers["authorization"] == "Bearer opaque-test-token"
    assert headers["idempotency-key"] == "outbox-123"
    assert headers["content-type"] == "application/json"
    assert body == {
        "id": "outbox-123",
        "channel": "email",
        "destination": "resident@example.test",
        "template": "package_arrival",
        "payload": {"tracking_code": "PX-1001"},
    }
    assert opener.open.call_args.kwargs["timeout"] == 8


def test_gateway_does_not_expose_provider_error_body():
    gateway = WebhookNotificationGateway(
        "https://notifications.example.test/porch",
        "opaque-test-token",
    )
    provider_error = HTTPError(
        "https://notifications.example.test/porch",
        503,
        "Unavailable",
        {},
        BytesIO(b"provider response contains private resident data"),
    )
    opener = MagicMock()
    opener.open.side_effect = provider_error

    with patch(
        "porch_package_observation_and_residential_collection_hub.gateways.urlrequest.build_opener",
        return_value=opener,
    ):
        with pytest.raises(NotificationDeliveryError) as raised:
            gateway.send(message())

    assert "503" in str(raised.value)
    assert "private resident data" not in str(raised.value)
