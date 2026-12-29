# PORCH - Package Observation & Residential Collection Hub

PORCH is a package-intake and custody-tracking application for apartment buildings and gated residential communities. It records arrivals, tracks custody, supports operator handovers and manages a durable notification outbox.

## Current capabilities

- Package intake with normalized, unique tracking codes and resident/unit metadata.
- Durable SQLite development storage and PostgreSQL production storage.
- Package lifecycle: arrived → notified → collected, with controlled returned and lost terminal outcomes.
- Collection records with operator, recipient and recorded verification method.
- Role-based API-key access for administrators, concierges and collectors.
- Collector responses redact recipient contact details; the dashboard adapts its available views to the connected role.
- Transactional audit events and notification outbox records.
- Provider-neutral outbox dispatcher with bounded retries, lease recovery and at-least-once delivery semantics.
- Administrator-only failed-notification queue and audited manual retry operations.
- Optional HTTPS webhook adapter and separately deployable worker CLI.
- Operational analytics, audit activity, package detail and custody history.
- Admin/concierge Returned and Lost transitions with required reasons and audit records.
- Current-page CSV export with contact fields excluded and spreadsheet-formula input neutralised.
- Responsive operations dashboard with quick search, server-side filters, pagination, theme switching, live refresh and notification recovery.
- Installable PWA shell with static-asset caching and a safe offline page. Authenticated API responses and operator keys are never cached.
- Alembic migrations, Docker deployment, automated tests, dependency auditing and GitHub Actions CodeQL.

The optional notification worker is disabled unless an operator configures an HTTPS receiver and bearer token. PORCH does not claim that an email or SMS provider is configured. The receiver must deduplicate requests by the outbox ID in the Idempotency-Key header.

## Technology

Python 3.11+, FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL (production), SQLite (local development), pytest and a dependency-free HTML/CSS/JavaScript dashboard. The dashboard uses native browser APIs without a frontend framework or third-party runtime assets.

## Quick start - Windows PowerShell

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
$env:PORCH_API_TOKEN = python scripts/create_api_key.py
$env:PORCH_DATABASE_URL = "sqlite:///./porch.db"
python -m alembic upgrade head
python -m uvicorn porch_package_observation_and_residential_collection_hub.main:app --reload
~~~

Open http://127.0.0.1:8000/. Paste the generated API key into the dashboard. API documentation is available at http://127.0.0.1:8000/docs.

## Quick start - Linux / macOS

~~~bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
export PORCH_API_TOKEN="$(python scripts/create_api_key.py)"
export PORCH_DATABASE_URL="sqlite:///./porch.db"
python -m alembic upgrade head
uvicorn porch_package_observation_and_residential_collection_hub.main:app --reload
~~~

The API fails closed when no key is configured: protected endpoints return 503 rather than silently allowing unauthenticated access. PORCH_API_TOKEN configures one administrator key. For separate roles, set PORCH_API_KEYS_JSON to a JSON object mapping independently generated secrets to admin, concierge or collector.

## Dashboard

The dashboard presents three role-aware workspaces:

- **Overview:** lifecycle distribution, completion rate, operational totals and recent audit activity (administrator).
- **Packages:** package intake, server-side unit/status filters, current-page quick search, pagination, package detail, custody history, admin/concierge terminal-status actions and contact-minimised CSV export.
- **Notifications:** pending outbox events, failed delivery visibility and administrator-only retry controls.

CSV export contains only the currently loaded and locally filtered page; it is not a full-register export endpoint. The interface refreshes the API-backed workspace every 45 seconds while the page is visible. Use the Refresh control for immediate synchronisation. Keyboard shortcuts: slash focuses package search and R refreshes the workspace when focus is not in an input field. The theme preference is stored locally; API keys remain in tab memory only.

PORCH can be installed as a browser app where the browser supports PWA installation. The service worker caches the static application shell only. It does not cache API or health responses, and the offline page does not display stale package or resident information.

## API overview

All application endpoints are versioned under /api/v1 and require Authorization: Bearer key.

| Method | Endpoint | Roles | Purpose |
|---|---|---|---|
| POST | /api/v1/packages | admin, concierge | Register a package arrival |
| GET | /api/v1/packages | admin, concierge, collector | Filter and paginate package records |
| GET | /api/v1/packages/{id} | admin, concierge, collector | Retrieve a package |
| POST | /api/v1/packages/{id}/notifications/acknowledge | admin, concierge | Record that the resident was informed |
| POST | /api/v1/packages/{id}/collections | admin, concierge, collector | Record a handover |
| GET | /api/v1/packages/{id}/collections | admin, concierge, collector | Retrieve custody history |
| POST | /api/v1/packages/{id}/status | admin, concierge | Mark a package returned or lost |
| GET | /api/v1/notifications/outbox | admin, concierge | View pending notification work |
| GET | /api/v1/notifications/outbox/failed | admin | Review failed notification events |
| POST | /api/v1/notifications/outbox/{id}/retry | admin | Requeue a failed event and write an audit record |
| GET | /api/v1/analytics/summary | admin, concierge | Operational counts and pending work |
| GET | /api/v1/audit | admin | Browse audit events |
| GET | /health/live | public | Process liveness |
| GET | /health/ready | public | Database readiness |

See docs/api.md, docs/architecture.md, docs/security.md, docs/operations.md, docs/dashboard-ux.md and docs/assessment-2026-12-29.md.

## Notification worker

Set PORCH_NOTIFICATION_WEBHOOK_URL and PORCH_NOTIFICATION_WEBHOOK_TOKEN in the deployment environment. The webhook URL must use HTTPS and must not contain credentials, query parameters or fragments. Start the worker directly with:

~~~bash
porch-worker --once
porch-worker
~~~

For Docker Compose, enable the optional worker profile:

~~~bash
docker compose --profile notifications up --build -d notification-worker
~~~

The worker is not started by default. Delivery is at-least-once; the receiver must use the Idempotency-Key header to suppress duplicate side effects. Review failed messages with the admin-only failed-notification endpoint. After investigating and correcting the receiver issue, an administrator can requeue an event through the retry endpoint. See docs/operations.md.

## Database and migrations

SQLite is the local default. PostgreSQL is the recommended production database. Apply schema changes with:

~~~bash
python -m alembic upgrade head
~~~

For production, set PORCH_CREATE_SCHEMA=false and let the deployment migration step manage schema changes. Application startup should not be used to mutate production schemas implicitly.

## Testing and quality

~~~bash
python -m pip install -e '.[dev]'
pytest -q
coverage run -m pytest
coverage report
ruff check src tests migrations
node --check src/porch_package_observation_and_residential_collection_hub/static/app.js
node --check src/porch_package_observation_and_residential_collection_hub/static/service-worker.js
~~~

Tests cover API authentication and roles, package state transitions, collection records, persistence/version conflicts, contact redaction, notification retries, webhook request safety, worker delivery, failed queue access, dashboard assets, PWA manifest and offline-cache security. GitHub Actions runs Python 3.11-3.13 tests and coverage, Ruff, JavaScript syntax checks, dependency auditing and a Docker build. CodeQL scans Python code.

## Docker deployment

~~~bash
cp .env.example .env
# Fill the empty secret values with unique generated secrets.
docker compose up --build -d
docker compose ps
~~~

The Compose stack runs PostgreSQL and PORCH. The application container runs migrations before serving requests and runs as a non-root user. Use HTTPS through a trusted reverse proxy, restrict database access to the application network, and configure backups and monitoring before production use.

## Data protection

Recipient contact values, notification payloads and handover records can contain personal information. Restrict database and backup access, encrypt storage and transport at the infrastructure layer, avoid entering OTPs or identity-document numbers into free-text notes, define retention periods, and do not use real resident data in tests. The collector role does not receive recipient contact details in package responses.

## License

MIT. See LICENSE.
