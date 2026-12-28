# Security and data-protection guidance

## Implemented controls

- Protected API endpoints require a Bearer API key; the default is fail-closed.
- API key comparison uses secrets.compare_digest; keys are never returned by the API or written to audit details.
- Supported roles are administrator, concierge and collector. Audit reads are administrator-only; package intake and terminal-state changes are administrator/concierge-only; collectors may read packages and record collection.
- Collector responses redact recipient contact values.
- Pydantic validates request bounds and domain rules constrain tracking codes, unit identifiers, verification methods and lifecycle changes.
- Database constraints enforce unique tracking codes, allowed status values, allowed notification channels and foreign-key relationships.
- Optimistic locking prevents stale updates. SQLAlchemy sessions are request-scoped.
- The web UI holds its API key in page memory only. It does not write the key to local storage.
- HTTP responses include X-Content-Type-Options, X-Frame-Options, Referrer-Policy and a restrictive Content Security Policy.
- Audit records avoid storing recipient phone/email values or OTP/identity values. No audit edit/delete API is exposed; immutable storage policies are an infrastructure responsibility.

## Deployment requirements

1. Generate independent, high-entropy secrets for each operator role. Do not use example values or share a single administrator key with collectors.
2. Supply secrets from a secret manager or protected environment, never from source control, Docker build arguments or plain-text deployment manifests.
3. Terminate HTTPS at a trusted reverse proxy; restrict direct access to the application port and PostgreSQL port.
4. Encrypt database volumes and backups at rest, protect backup credentials, and restrict database access to the application network.
5. Set a documented retention policy for recipient contact details, collection history, audit events and backups. Test deletion/retention procedures before handling real resident data.
6. Rotate keys on role changes or suspected compromise. Keep API key configuration out of logs.
7. Monitor failed authentication, repeated invalid state transitions, database availability, outbox age and repeated delivery failures.
8. Perform dependency and container image scans before releases.

## Known limitations

- API keys are deployment-managed shared secrets, not per-user accounts; the audit actor is a role plus a non-reversible key fingerprint. There is no SSO, individual user provisioning, MFA, tenant isolation or self-service credential rotation endpoint.
- Recipient contact data is stored as ordinary database text. Encryption at rest must be provided by PostgreSQL/storage infrastructure; field-level encryption is not implemented.
- CORS is not opened globally. A separately hosted frontend needs an explicit origin allow-list before deployment.
- Notification delivery depends on a real adapter and operational worker. No email/SMS vendor is bundled or falsely marked as integrated.
