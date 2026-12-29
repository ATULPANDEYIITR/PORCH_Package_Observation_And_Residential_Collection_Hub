# API reference

Interactive OpenAPI documentation is served at /docs; the schema is served at /openapi.json.

## Authentication

Send Authorization: Bearer <key> on every /api/v1 request. The protected API fails closed if no key is configured. Key-to-role mapping is read at process startup from PORCH_API_TOKEN (administrator) and/or PORCH_API_KEYS_JSON (a JSON object with keys as secrets and values admin, concierge or collector). Rotate keys by replacing environment values and restarting the service.

## Package intake

POST /api/v1/packages

Request fields:
- tracking_code: 3-64 characters; normalized to uppercase.
- carrier: required carrier name.
- sender: optional sender label.
- unit_number: required building/unit reference.
- recipient_name: registered resident name.
- recipient_contact: optional contact value.
- description: optional parcel description.

Duplicate tracking codes return 409. Invalid input returns 422. The response contains a package ID, current status and version. An intake audit event and pending outbox item are committed with the package.

## Collection

First acknowledge that the resident has been informed using POST /api/v1/packages/{id}/notifications/acknowledge. Then submit POST /api/v1/packages/{id}/collections with recipient_name, verification_method and an optional verification_note.

Allowed verification methods are otp, id_check and resident_confirmation. The current API records the selected verification method and checks the submitted resident name against the package record; it does not generate or validate an OTP challenge. Do not put the OTP value, ID number or identity-document image in the request. A name mismatch, invalid lifecycle transition or stale concurrent update returns 409.

## Listing and filtering

GET /api/v1/packages?status=arrived&unit_number=B-204&offset=0&limit=50

status is optional; unit_number is an exact match. Offset must be non-negative; limit is between 1 and 100. Collectors receive recipient_contact: null even when a contact is stored.

## Notification outbox and delivery worker

GET /api/v1/notifications/outbox returns pending notification events. Intake creates durable outbox records, but no provider is contacted until the separately deployed worker is enabled and configured.

The optional worker uses the standard-library HTTPS webhook adapter. Configure both PORCH_NOTIFICATION_WEBHOOK_URL and PORCH_NOTIFICATION_WEBHOOK_TOKEN. The endpoint must be HTTPS and must not include URL credentials, query parameters or fragments. The worker sends JSON containing id, channel, destination, template and payload. It sends the outbox ID in the Idempotency-Key header and a Bearer token in Authorization. The receiver should deduplicate by Idempotency-Key and return a 2xx response only after accepting the event.

Run porch-worker --once for a single batch or porch-worker for continuous polling. The optional Compose worker is enabled with docker compose --profile notifications up -d notification-worker. The worker is not enabled by default. A provider-neutral webhook is a transport adapter, not a claim that email or SMS delivery is configured.

Delivery is at-least-once: a process can crash after receiver acceptance and before the database acknowledgement. Receiver-side idempotency is required to prevent duplicate side effects. Redirects are rejected, request timeouts are bounded, and response bodies are not written to logs or stored in error fields. Retry scheduling and dead-letter state are handled by OutboxDispatcher.

## Analytics and audit

GET /api/v1/analytics/summary returns all-package counts by lifecycle state, collection count and pending outbox count. GET /api/v1/audit?resource_id=<package-id>&offset=0&limit=100 is administrator-only.

## Health

- /health/live: process liveness.
- /health/ready: database connectivity. Returns 503 when the database cannot be reached.

## Status codes

201 package created; 200 successful reads/updates; 401 missing or invalid key; 403 insufficient role; 404 unknown package; 409 duplicate tracking, invalid transition or concurrent modification; 422 invalid request payload; 503 auth is unconfigured or readiness fails.
