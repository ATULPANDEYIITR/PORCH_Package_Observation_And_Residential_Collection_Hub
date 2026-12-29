# Live repository assessment and development roadmap

**Assessment date:** 29 December 2026  
**Repository:** ATULPANDEYIITR/PORCH_Package_Observation_And_Residential_Collection_Hub  
**Default branch:** main  
**Assessment boundary:** public GitHub repository metadata, branch trees, relevant source files, pull request metadata, workflow records and the pushed notification-runtime change.

## 1. Repository state and review boundary

- The repository is public and the connected GitHub identity has administrator, maintain, push and pull permissions.
- The default branch is main at commit c60c4e24a5b30c2505d9ee3506bde23ba5f470a6. It remains the initial scaffold and has not been modified by the work in this development branch.
- Draft PR #1, “PORCH production foundation: persistence, secured API and operations dashboard,” remains open, unmerged and mergeable. It targets main and contains the first production-foundation implementation.
- The foundation branch is development/porch-production-foundation at c69eeeddd1a325515ff06816cc3a55743c16756b. Its PR description reports 13 commits and 25 passing tests with 90% total coverage.
- CI and CodeQL workflow runs for the foundation commit completed successfully. These are GitHub-hosted results for that commit, not a local test execution in this assessment.
- The extension branch development/porch-notification-runtime was created from the foundation branch, preserving PR #1 as the review boundary. Its first feature commit is a7c5a3baf6d7826c74e7a3deec46b6a25812de5a. CI and CodeQL were queued/running when this report was prepared.
- The default branch is reported as unprotected. Required checks and branch-protection enforcement are therefore not established by the metadata inspected.
- A local clone was attempted but this execution environment could not resolve github.com. Repository inspection and Git writes were performed through the connected GitHub integration. No claim is made that local pytest, Ruff, Docker or migration commands were executed here.

## 2. Existing architecture and capabilities

The production-foundation branch uses Python 3.11+, FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL for production and SQLite for local development. The browser dashboard is plain HTML, CSS and JavaScript.

The main application package contains:
- api.py: versioned FastAPI routes and response redaction.
- config.py: environment-driven configuration and API-key loading.
- db.py: SQLAlchemy engine and session construction.
- domain.py: package lifecycle, notification and verification enums/rules.
- models.py: packages, collections, notification outbox and audit events.
- repositories.py: database query helpers.
- services.py and service.py: transactional package use cases and legacy compatibility API.
- notifications.py: provider-neutral outbox dispatcher, retries and lease recovery.
- security.py: Bearer API-key authentication and role checks.
- main.py: application factory, health checks, response security headers and dashboard mount.
- static/: the operator dashboard.
- migrations/: Alembic environment and initial schema migration.
- tests/: API, domain, persistence and notification tests.
- scripts/: API-key generation and SQLite/PostgreSQL backup utilities.
- .github/workflows/: CI and CodeQL; Dependabot configuration is present.

Verified functionality includes package intake, normalized tracking-code uniqueness, state transitions, collection records, role-based API access, collector contact redaction, audit events, a durable notification outbox, bounded retry handling, optimistic concurrency, summary analytics, health/readiness checks, Docker/Compose deployment and CI checks.

The notification-runtime extension adds a configurable HTTPS webhook adapter, an independently runnable porch-worker command, bounded delivery configuration, an opt-in Compose worker profile and focused gateway/worker tests. It uses the Python standard library and adds no runtime dependency.

## 3. Findings and remaining weaknesses

### Architecture and product behaviour

1. The project is a single-community application. There is no building or tenant identifier on core records, so it must not be treated as multi-tenant.
2. Resident self-service accounts, resident authentication and a resident portal are not present.
3. The collection API records the selected verification method and compares a submitted resident name. Selecting otp does not currently issue, expire or validate an OTP challenge.
4. Email/SMS vendor integrations are not present. The webhook is a transport boundary; an operator still needs to run a trusted receiver that integrates with the chosen provider.
5. There is no notification-template registry, locale policy or resident communication preference model.
6. The outbox API exposes pending work, but failed-history inspection, audited manual replay and queue administration are not yet complete.
7. Audit browsing is administrator-only but has limited filtering compared with a production investigation console.
8. Analytics currently provide aggregate counts, not ageing, time-series, SLA or delivery-latency views.

### Security and privacy

9. API keys are configured through environment variables or a JSON environment mapping. The application enforces a 32-character minimum and constant-time comparison, but there is no database-backed key registry, expiry, per-key revocation, rotation workflow or interactive identity provider.
10. SSO/OIDC and MFA are not implemented.
11. Recipient contacts, recipient names, collection details and outbox payloads are personal data. Field-level encryption, retention automation and an anonymisation workflow are not implemented.
12. The application does not provide its own TLS termination. Production HTTPS depends on a separately managed reverse proxy or ingress.
13. There is no application-level rate limiting or authentication lockout policy.
14. No resident-facing consent, notification preference or data-subject request workflow is present.
15. Audit records are operationally useful but are not cryptographically chained or exported to a separate immutable store.

### Reliability, performance and operations

16. The dispatcher provides bounded retries and stale-lease recovery. Its delivery semantics are at-least-once, so the receiving webhook must deduplicate by Idempotency-Key.
17. The new worker has a bounded request timeout and rejects redirects. It must be deployed only with a trusted HTTPS receiver and secret-store-managed bearer token.
18. PostgreSQL-specific concurrent worker behaviour should be exercised with a real PostgreSQL service in CI; SQLite tests do not validate PostgreSQL row-lock semantics.
19. No end-to-end live provider test is possible without an operator-supplied endpoint and credentials. No provider delivery is claimed.
20. Backup scripts exist, but encryption, automated retention, restore drills and a measured recovery-time/recovery-point objective remain operator responsibilities.
21. The repository contains health endpoints but no metrics export, distributed tracing, alert rules or central log integration.
22. Database pool sizing, workload profiling, explain-plan review and load testing have not been demonstrated.
23. No production host, HTTPS endpoint, secret manager or deployment environment was inspected or verified.
24. The default main branch is unprotected. A merge policy requiring passing CI, CodeQL and human review is not established.

### Testing and evidence

25. The foundation PR reports 25 tests and 90% coverage; its CI and CodeQL runs are green. The extension commit has its own new tests, but its workflow runs were still queued/in progress at the time of this report.
26. No local test, lint, type-check, Docker build, migration upgrade/downgrade or restore command was executed in this environment because the repository could not be cloned through the available shell network.
27. Dependency auditing is configured in CI. A successful workflow is useful point-in-time evidence, not a permanent guarantee that future dependency versions are free of vulnerabilities.

## 4. Prioritised development roadmap

The roadmap below is based on the current source and deployment boundaries. It deliberately avoids introducing a frontend framework, broker, cloud service or provider SDK without a concrete operational requirement.

| # | Area | Development opportunity | Priority |
|---:|---|---|---|
| 1 | Notifications | Complete the HTTPS webhook gateway and standalone worker runtime | P0 |
| 2 | Notifications | Add an operator-approved email/SMS receiver adapter and delivery contract tests | P1 |
| 3 | Notifications | Add failed/dead-letter queue visibility and audited manual retry | P1 |
| 4 | Notifications | Add message templates, localisation and resident channel preferences | P2 |
| 5 | Security | Implement actual OTP issuance, salted/hashed challenge storage, expiry, attempt limits and replay prevention | P0 |
| 6 | Security | Add API-key registry, hashed key storage, expiry, revocation and rotation | P1 |
| 7 | Security | Add OIDC/SSO and MFA for operator access | P2 |
| 8 | Privacy | Add configurable retention, anonymisation and documented deletion exceptions | P1 |
| 9 | Privacy | Encrypt sensitive fields and define encrypted backup-key handling | P1 |
| 10 | Privacy | Add resident consent and notification preference records | P2 |
| 11 | Domain | Add building/tenant boundaries with enforced record scoping before any multi-community rollout | P1 |
| 12 | Domain | Add resident accounts and a restricted resident self-service workflow | P2 |
| 13 | Audit | Add actor, action, resource and date-range filters with exportable investigation trails | P1 |
| 14 | Audit | Add tamper-evident audit chaining or external immutable archival | P2 |
| 15 | Analytics | Add package ageing, overdue queues, collection throughput and notification delivery trends | P1 |
| 16 | Reporting | Add permission-controlled CSV exports with PII minimisation and audited export events | P1 |
| 17 | Frontend | Add notification queue, failed delivery and package-ageing operator views | P1 |
| 18 | API | Add cursor pagination and consistent filtering/sorting contracts for large datasets | P1 |
| 19 | Database | Review query plans and indexes against representative production-volume data | P1 |
| 20 | Reliability | Add PostgreSQL integration and concurrent worker/optimistic-lock tests | P0 |
| 21 | QA | Add property-based tests for lifecycle transitions and schema validation | P2 |
| 22 | QA | Add API contract snapshots and migration upgrade/downgrade tests | P1 |
| 23 | Observability | Add structured request logs, correlation propagation and Prometheus-compatible metrics | P1 |
| 24 | Observability | Add actionable alerts for worker backlog, dead letters, database saturation and readiness failures | P1 |
| 25 | DevOps | Add staging deployment with reproducible release artefacts and rollback instructions | P1 |
| 26 | DevOps | Add encrypted backup retention and scheduled restore exercises | P1 |
| 27 | DevOps | Add branch rules requiring CI, CodeQL and review before merge | P0 |
| 28 | DevOps | Add SBOM generation, image scanning and release provenance | P2 |
| 29 | Performance | Add load tests for intake, listing, collection and outbox dispatch | P1 |
| 30 | Documentation | Maintain threat model, data-flow map, support runbooks and deployment evidence | P1 |

## 5. Work completed in the extension branch

Commit a7c5a3baf6d7826c74e7a3deec46b6a25812de5a adds:
- A standard-library webhook gateway that requires HTTPS, rejects URL credentials/query/fragment and refuses redirects.
- Bearer authentication and Idempotency-Key propagation to the configured receiver.
- Body-free delivery errors and bounded request timeouts.
- A continuous or one-batch worker with configurable polling, batch size and retry attempts.
- A porch-worker console entry point.
- An opt-in Docker Compose notification-worker profile.
- Gateway and worker tests.
- Updated environment examples, README, API reference and operations runbook.

No schema change is required for this milestone. No actual email/SMS provider or production receiver is configured by this commit.

## 6. Deployment-readiness position

The foundation is a credible development and review candidate, not a verified production deployment. Production use remains conditional on real OTP verification, provider/receiver configuration, TLS ingress, secret management, privacy/retention controls, encrypted backups, restore testing, PostgreSQL concurrency testing, monitoring/alerting and a protected merge/deployment process.

PR #1 remains open and draft. The notification-runtime branch is intentionally stacked on its foundation branch. Review and merge the foundation before treating the extension as deployable from main.
