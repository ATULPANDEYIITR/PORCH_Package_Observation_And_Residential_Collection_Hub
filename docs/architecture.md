# Architecture

## System boundary

PORCH is designed as a single-community deployment. It is not yet a multi-tenant SaaS platform and does not include resident self-registration, SSO, payment processing or an external messaging provider. A community should operate a dedicated installation and issue scoped operator API keys.

## Component model

Browser dashboard and trusted operator integrations call the versioned FastAPI routes. Authentication checks the operator API key and role. Routes delegate to package application services, which enforce domain lifecycle rules and use SQLAlchemy repositories. PostgreSQL or SQLite stores package records, collection history, audit events and notification outbox work. A configured worker delivers outbox items through an approved provider adapter.

## Layers

1. HTTP boundary: api.py defines versioned endpoints, pagination, response models and HTTP error mapping. main.py creates the FastAPI application, health endpoints, request IDs and browser dashboard mount.
2. Security: security.py authenticates Bearer API keys using constant-time comparison and applies role gates. Key material is provided only through environment configuration.
3. Domain: domain.py owns enumerations and allowed state transitions. services.py enforces business invariants and writes related records in the same SQLAlchemy transaction.
4. Persistence: models.py, repositories.py and db.py define the relational model, query boundary, engine and session lifecycle. Alembic owns production schema evolution.
5. Operational side effects: notifications.py dispatches durable outbox work through a provider protocol; it does not fake delivery. AuditEvent records operator actions without copying recipient contact values into audit details.
6. Presentation: static/ contains a responsive dashboard. API keys are held in tab memory and are not written to local storage.

## Core data model

- packages: tracking code, carrier, resident/unit, lifecycle timestamps and optimistic-lock version.
- collection_records: verified handover events linked to a package.
- notification_outbox: provider-neutral delivery work, attempts, retry schedule and processing lease.
- audit_events: append-only application audit records containing actor fingerprint, action, resource and non-sensitive event details; no edit/delete API is exposed.

Tracking codes are unique. Lookup indexes cover status/arrival time, unit/status, collection history, notification queue status and audit resource history. Foreign keys protect custody references. Package versioning prevents stale concurrent updates from silently overwriting a newer state.

## Package lifecycle

- arrived can become notified, returned or lost.
- notified can become collected, returned or lost.
- collected, returned and lost are terminal states.
- Collection is allowed only after notification acknowledgement and only when the recipient name matches the registered recipient. The operator records an OTP check, ID check or resident confirmation; the OTP or identity number itself must never be stored.

## Transactions and consistency

Package intake, audit insertion and outbox insertion use one database transaction. Collection state and collection history are also committed together. The unique tracking-code constraint is the final defense against concurrent duplicates. SQLAlchemy version columns reject stale writes; the API returns 409 so the operator can reload and retry.

## Backward compatibility

The original framework-neutral ProjectService, create_record and get_record functions remain as a process-local compatibility adapter. New integrations must use the durable package API. The legacy adapter is not a production persistence path.
