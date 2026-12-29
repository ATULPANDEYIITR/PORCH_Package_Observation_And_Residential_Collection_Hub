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
| PORCH_NOTIFICATION_WEBHOOK_URL | Fixed HTTPS receiver endpoint | unset (worker disabled) |
| PORCH_NOTIFICATION_WEBHOOK_TOKEN | Bearer credential for receiver | unset (worker disabled) |
| PORCH_NOTIFICATION_WEBHOOK_TIMEOUT_SECONDS | HTTP request timeout | 10 (range 1-60) |
| PORCH_NOTIFICATION_POLL_INTERVAL_SECONDS | Worker idle polling interval | 5 (range 0.5-300) |
| PORCH_NOTIFICATION_BATCH_SIZE | Maximum records claimed per batch | 50 (range 1-500) |
| PORCH_NOTIFICATION_MAX_ATTEMPTS | Attempts before dead-letter state | 5 (range 1-20) |

## Migration and startup

Run alembic upgrade head before starting production application workers. Set PORCH_CREATE_SCHEMA=false in production so schema changes remain an explicit release step. Local developer mode enables automatic create_all by default.

## Container deployment

Copy .env.example to .env and fill the API/database secrets. Run docker compose up --build -d. Check docker compose ps, docker compose logs app and GET /health/ready. The app container runs migrations before Uvicorn. Compose does not configure TLS; use a trusted HTTPS reverse proxy.

## Notification delivery

Outbound delivery is opt-in. Configure a receiver URL and bearer token in the deployment secret store; do not commit the token or put it in a URL. The receiver must accept the PORCH event JSON and deduplicate requests by the Idempotency-Key header. It should return a 2xx only after accepting the event for processing.

For Compose deployments, start the worker only after the receiver and secret are ready:

    docker compose --profile notifications up -d notification-worker

For a one-time operator dispatch or diagnostic batch:

    porch-worker --once

The worker uses a bounded HTTP timeout, rejects redirects and logs only aggregate batch counts. Delivery is at-least-once. A receiver can observe a duplicate if PORCH stops after the receiver accepted a message but before the database commit. Keep receiver-side idempotency enabled.

### Failed delivery recovery

Administrators can inspect failed events through:

    GET /api/v1/notifications/outbox/failed?offset=0&limit=100

After investigating the failure and correcting the receiver or configuration, an administrator can requeue a failed event:

    POST /api/v1/notifications/outbox/{notification_id}/retry

The retry endpoint rejects events that are not in failed state. It returns the event to pending, resets its attempt counter and clears active error/backoff fields so the worker may claim it again. The previous attempt count and exception class are preserved in the audit event notification.retry_requested. The outbox event ID is unchanged; the receiver must continue deduplicating with Idempotency-Key. Do not blindly requeue events while the receiver is unhealthy or without checking whether it already accepted an earlier request.

Monitor worker batch counts, oldest pending outbox record, retries and failed events. Avoid indefinite repeated manual retries without investigating the provider/receiver.

## Backup

SQLite: python scripts/backup_sqlite.py --output-dir backups. PostgreSQL: scripts/backup_postgres.sh with PORCH_DATABASE_URL and protected libpq credentials. Backups are excluded from Git. Encrypt backup objects, apply retention, and test restoration on a separate database before relying on them.

## Monitoring

- Probe /health/live for process liveness and /health/ready for database readiness.
- Track package intake/collection volume using /api/v1/analytics/summary.
- Monitor worker batch counts, oldest pending outbox record, retry counts and failed/dead-letter notifications.
- Monitor database disk usage, connection saturation, error rates and migration results.
- Ensure logs never include Authorization headers, API keys, OTPs, ID numbers or raw provider payloads.

## Recovery

1. Stop writes or place the reverse proxy in maintenance mode.
2. Restore the latest encrypted database backup into an isolated recovery database.
3. Validate Alembic revision, package counts, collection foreign keys and audit continuity.
4. Reconcile notification outbox items carefully; delivery is at-least-once and receiver idempotency keys must be used.
5. Switch traffic only after an operator verifies restored records and health checks.

## Incident response

Revoke/rotate compromised API keys in the secret store, restrict ingress, preserve audit and reverse-proxy logs, assess exposure of recipient information, restore only from a verified clean backup, and document affected records and notifications.
