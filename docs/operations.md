# Operations runbook

## Configuration

| Variable | Purpose | Default |
|---|---|---|
| PORCH_DATABASE_URL | SQLAlchemy database URL | sqlite:///./porch.db |
| PORCH_API_TOKEN | Single administrator API key | unset (protected API fails closed) |
| PORCH_API_KEYS_JSON | JSON map of API keys to roles | {} |
| PORCH_ENVIRONMENT | Deployment environment label | development |
| PORCH_CREATE_SCHEMA | Create ORM schema on startup | true (set false in production) |
| PORCH_LOG_LEVEL | Python logging level | INFO |

## Migration and startup

Run alembic upgrade head before starting production application workers. Set PORCH_CREATE_SCHEMA=false in production so schema changes remain an explicit release step. Local developer mode enables automatic create_all by default.

## Container deployment

Copy .env.example to .env, fill both secret values with independent random values, then run docker compose up --build -d. Check docker compose ps, docker compose logs app and GET /health/ready. The app container runs migrations before Uvicorn. Compose does not configure TLS; use a trusted HTTPS reverse proxy.

## Backup

SQLite: python scripts/backup_sqlite.py --output-dir backups. PostgreSQL: scripts/backup_postgres.sh with PORCH_DATABASE_URL and protected libpq credentials. Backups are excluded from Git. Encrypt backup objects, apply retention, and test restoration on a separate database before relying on them.

## Monitoring

- Probe /health/live for process liveness and /health/ready for database readiness.
- Track package intake/collection volume using /api/v1/analytics/summary.
- Monitor oldest pending outbox record, retry counts and failed/dead-letter notifications when a provider worker is deployed.
- Monitor database disk usage, connection saturation, error rates and migration results.
- Ensure logs never include Authorization headers, API keys, OTPs, ID numbers or raw provider payloads.

## Recovery

1. Stop writes or place the reverse proxy in maintenance mode.
2. Restore the latest encrypted database backup into an isolated recovery database.
3. Validate Alembic revision, package counts, collection foreign keys and audit continuity.
4. Reconcile notification outbox items carefully; delivery is at-least-once and provider idempotency keys should be used.
5. Switch traffic only after an operator verifies restored records and health checks.

## Incident response

Revoke/rotate compromised API keys in the secret store, restrict ingress, preserve audit and reverse-proxy logs, assess exposure of recipient information, restore only from a verified clean backup, and document affected records and notifications.
