# Changelog

## Unreleased - Dashboard and application experience

- Reworked the dashboard into role-aware Overview, Packages and Notifications workspaces.
- Added lifecycle visualisation, KPI cards, audit activity, package search, filters, pagination, record detail and custody history.
- Added audited Returned/Lost actions for administrators and concierges, including required reason capture.
- Added contact-minimised current-page CSV export with spreadsheet-formula neutralisation.
- Added administrator failed-notification recovery and dynamic operator feedback.
- Added responsive design tokens, light/dark themes, keyboard shortcuts, live polling and installable PWA shell.
- Added static-only service-worker caching and an offline shell that never caches authenticated APIs or personal records.
- Added dashboard, manifest and service-worker tests plus JavaScript syntax checks in CI.

## Notification delivery runtime

- Added an HTTPS-only webhook adapter with redirect refusal, bounded timeouts and body-free errors.
- Propagated the outbox identifier as an Idempotency-Key for receiver-side deduplication.
- Added the porch-worker CLI for one-batch and continuous outbox dispatch.
- Added bounded webhook, polling, batch and retry configuration.
- Added an opt-in Docker Compose notification worker profile.
- Added an administrator-only failed-notification queue and audited manual retry.
- Added gateway, worker and notification-operations API tests; expanded API and operations documentation.
- Notification delivery remains opt-in and requires an operator-managed receiver; no email/SMS provider is configured.

## 0.2.0 - Production foundation

- Added FastAPI REST API, API-key authentication and role-based access.
- Added SQLAlchemy package, collection, notification outbox and audit models.
- Added lifecycle enforcement, verified handover and optimistic concurrency control.
- Added notification dispatcher protocol, retries, leases and dead-letter status.
- Added operational analytics and responsive browser dashboard.
- Added Alembic migration, Docker/Compose deployment, backup utilities and CI quality/security checks.
- Preserved the original process-local ProjectService API as a compatibility adapter.
