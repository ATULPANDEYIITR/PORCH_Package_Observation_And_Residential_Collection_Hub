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

Allowed verification methods are otp, id_check and resident_confirmation. Do not put the OTP value, ID number or identity-document image in the request. A name mismatch, invalid lifecycle transition or stale concurrent update returns 409.

## Listing and filtering

GET /api/v1/packages?status=arrived&unit_number=B-204&offset=0&limit=50

status is optional; unit_number is an exact match. Offset must be non-negative; limit is between 1 and 100. Collectors receive recipient_contact: null even when a contact is stored.

## Notification outbox

GET /api/v1/notifications/outbox returns pending notification events. Delivery is not automatic until a production NotificationGateway adapter and worker are configured. OutboxDispatcher provides claiming, processing leases, retry scheduling, bounded attempts and failed/dead-letter status. Delivery is at-least-once; adapters should pass the outbox ID as an idempotency key to providers that support it.

## Analytics and audit

GET /api/v1/analytics/summary returns all-package counts by lifecycle state, collection count and pending outbox count. GET /api/v1/audit?resource_id=<package-id>&offset=0&limit=100 is administrator-only.

## Health

- /health/live: process liveness.
- /health/ready: database connectivity. Returns 503 when the database cannot be reached.

## Status codes

201 package created; 200 successful reads/updates; 401 missing or invalid key; 403 insufficient role; 404 unknown package; 409 duplicate tracking, invalid transition or concurrent modification; 422 invalid request payload; 503 auth is unconfigured or readiness fails.
