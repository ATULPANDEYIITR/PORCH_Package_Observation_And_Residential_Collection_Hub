"""Outbound notification adapters.

The webhook adapter sends only to an operator-configured HTTPS endpoint. It
never follows redirects, logs message bodies, or includes provider responses in
raised errors. The outbox ID is propagated as the provider idempotency key.
"""
from __future__ import annotations

import json
from urllib import error as urlerror
from urllib import request as urlrequest
from urllib.parse import urlsplit

from .notifications import NotificationMessage


class NotificationDeliveryError(RuntimeError):
    """A provider rejected or could not receive a notification."""


class _RejectRedirectHandler(urlrequest.HTTPRedirectHandler):
    def redirect_request(self, request, response, code, message, headers, new_url):
        return None


class WebhookNotificationGateway:
    """Deliver a notification to a fixed, operator-configured HTTPS webhook."""

    def __init__(self, endpoint: str, token: str, *, timeout_seconds: float = 10.0):
        parsed = urlsplit(endpoint.strip())
        if (
            parsed.scheme != "https"
            or not parsed.hostname
            or parsed.username is not None
            or parsed.password is not None
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Notification webhook endpoint must be an HTTPS URL without credentials, query or fragment")
        if not token or token != token.strip() or "\r" in token or "\n" in token:
            raise ValueError("Notification webhook token must be a non-empty header-safe value")
        if not 1.0 <= timeout_seconds <= 60.0:
            raise ValueError("timeout_seconds must be between 1 and 60")
        self.endpoint = endpoint.strip()
        self.token = token
        self.timeout_seconds = timeout_seconds

    def send(self, message: NotificationMessage) -> None:
        """POST one event; raise a body-free error so the outbox can retry safely."""
        body = json.dumps(
            {
                "id": message.id,
                "channel": message.channel,
                "destination": message.destination,
                "template": message.template,
                "payload": message.payload,
            },
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        ).encode("utf-8")
        request = urlrequest.Request(
            self.endpoint,
            data=body,
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json",
                "Idempotency-Key": message.id,
                "X-PORCH-Event": f"notification.{message.channel}",
            },
            method="POST",
        )
        opener = urlrequest.build_opener(_RejectRedirectHandler())
        try:
            with opener.open(request, timeout=self.timeout_seconds) as response:
                status_code = getattr(response, "status", None) or response.getcode()
        except urlerror.HTTPError as exc:
            raise NotificationDeliveryError(f"Notification webhook returned HTTP {exc.code}") from None
        except (urlerror.URLError, TimeoutError, OSError):
            raise NotificationDeliveryError("Notification webhook connection failed") from None
        if not 200 <= int(status_code) < 300:
            raise NotificationDeliveryError(f"Notification webhook returned HTTP {status_code}")
