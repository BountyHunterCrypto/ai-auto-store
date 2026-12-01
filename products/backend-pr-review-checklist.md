# Backend & API Pull Request Review Checklist (.md)


## 5-Minute Triage & Scope Check
- [ ] **Blast Radius & PR Hygiene**: Unrelated refactors separated from feature/fix code; dead code, commented-out blocks, and debug statements (`console.log`, `print`, `dbg!`) removed.
- [ ] **Breaking API Contract**: No removed/renamed response fields, altered data types, or changed HTTP status codes on existing endpoints without versioning or deprecation headers.
- [ ] **Deploy & Rollback Compatibility (N-1 Safety)**: New code works with the previous DB schema, and new migrations don't break the currently running app version during rolling deploys.
- [ ] **Config & Secrets**: No hardcoded credentials, API keys, internal IPs, or environment-specific URLs; new env vars documented and validated on app startup.
- [ ] **Feature Flagging**: High-risk changes, heavy migrations, or incomplete workflows gated behind a kill switch/feature flag.
- [ ] **Test Proportionality**: Non-trivial logic includes negative/edge-case tests (4xx/5xx paths, empty states, concurrency), not just happy-path unit mocks.

## Auth, Permissions & Input Validation
- [ ] **Authentication Enforcement**: New endpoints explicitly declare auth middleware/guards; no accidental public exposure via route ordering or wildcard overrides.
- [ ] **Object-Level Authorization (IDOR / BOLA)**: Resource fetches scope by authenticated `user_id` / `tenant_id` (e.g., `WHERE id = $1 AND tenant_id = $2`), not just checking if the user is logged in.
- [ ] **Role & State Checks (BFLA)**: Admin/privileged actions verify role/scopes server-side; state transitions verify current state (e.g., cannot cancel an already shipped order).
- [ ] **Mass Assignment Prevention**: Request payloads are mapped through explicit allowlisted DTOs/schemas—never spread raw `req.body` into ORM `.create()` or `.update()`.
- [ ] **Boundary Input Validation**: Strict type checks, string max lengths, array max items (`limit <= 100`), numeric min/max bounds (reject negative quantities/prices), and enum allowlists enforced at the API boundary.
- [ ] **Injection & SSRF**: Parameterized queries everywhere (no string interpolation in SQL/NoSQL/Shell); user-supplied URLs validated against internal/metadata IP ranges (`169.254.169.254`, `10.0.0.0/8`, `127.0.0.1`); filenames sanitized against path traversal (`../`).
- [ ] **DoS / Abuse Vectors**: Expensive endpoints rate-limited; pagination capped; file uploads size-limited; complex regexes checked against catastrophic backtracking (ReDoS).

## Database Queries, Locks & N+1 Traps
- [ ] **N+1 Queries**: No DB queries inside `for`, `while`, `.map()`, or `Promise.all()` loops; ORM lazy-loading disabled or eager-loaded (`JOIN` / `IN (...)` batching) before serialization.
- [ ] **Index Coverage**: New `WHERE`, `JOIN`, `ORDER BY`, and `GROUP BY` columns are indexed; composite index column order matches equality-first, range-last query predicates.
- [ ] **Unbounded Reads & Memory Bloat**: No `SELECT *` on wide/JSONB tables; list endpoints enforce `LIMIT` / cursor pagination; filtering, sorting, and `COUNT` happen in the DB, not in application memory.
- [ ] **Migration Lock Safety**: `CREATE INDEX` uses `CONCURRENTLY` (Postgres) / online DDL; adding `NOT NULL` columns uses safe multi-step defaults/backfills; no long-holding `ACCESS EXCLUSIVE` locks on hot tables.
- [ ] **Transaction Boundaries**: DB transactions wrap multi-step writes that must succeed/fail together, and **never** contain external HTTP calls, file I/O, or queue publishes that hold connections/row locks open.
- [ ] **Query Plan Traps**: Avoid leading-wildcard `LIKE '%term%'`, functions on indexed columns (`LOWER(email)` without functional index), and `OFFSET` pagination on deep datasets.

## Idempotency, Concurrency & Failure Modes
- [ ] **Race Conditions (TOCTOU)**: Check-then-act logic (e.g., checking balance/inventory before deducting) is protected by atomic SQL updates (`WHERE balance >= $1`), `SELECT ... FOR UPDATE`, unique constraints, or optimistic locking (`version` column).
- [ ] **Idempotent Mutations & Webhooks**: `POST` payments, state-mutating webhooks, and retryable jobs handle duplicate deliveries safely using idempotency keys or DB `ON CONFLICT DO NOTHING` / upsert constraints.
- [ ] **Outbox / Post-Commit Firing**: Background jobs or events are only dispatched *after* the DB transaction commits (or via transactional outbox), preventing workers from reading uncommitted/rolled-back rows.
- [ ] **External Call Resilience**: All outbound HTTP/RPC/SDK calls set explicit connect + read timeouts; retries use exponential backoff + jitter only on transient/idempotent errors (never blind retries on 4xx).
- [ ] **Partial Failure Handling**: Multi-service operations handle step-2 failure cleanly (compensating actions, saga state, or clean retryability) without leaving orphaned or corrupted state.
- [ ] **Resource Cleanup**: Streams, file descriptors, locks, and custom DB/Redis connections are closed in `finally`/`defer`/context managers on both success and exception paths.

## Logging, PII & Observability Checks
- [ ] **Zero Secret & PII Leakage**: Passwords, tokens, `Authorization` headers, API keys, SSNs, payment details, and raw request bodies are scrubbed from logs, error trackers, and client-facing error responses (no stack traces in 500s).
- [ ] **Actionable Log Levels**: `ERROR` reserved for unexpected system failures requiring investigation; expected client mistakes (`400`, `401`, `403`, `404`, `422`) logged at `INFO`/`WARN` or debug to prevent alert fatigue.
- [ ] **Log Volume & Cardinality**: No logging inside tight loops or per-item batch processors; Prometheus/metrics labels avoid high-cardinality values (`user_id`, `request_id`, raw URLs with IDs).
- [ ] **Traceability**: Structured JSON logs include `request_id` / `trace_id`, `user_id`/`tenant_id` (internal ID, not email), and latency; outbound calls propagate trace context headers.
- [ ] **Silent Catch Blocks**: `catch`/`except` blocks never swallow errors silently; caught errors either rethrow with context, return a degraded fallback with a metric/log, or handle explicitly.

## Copy-Paste Constructive PR Comment Templates

**IDOR / Missing Tenant Scoping**
```markdown
**[Security / AuthZ]** This query fetches by `id` alone, which allows any authenticated user to access another tenant's/user's record if they guess or enumerate the ID. Can we scope the lookup by `tenant_id`/`user_id` from the auth context (e.g., `WHERE id = $1 AND tenant_id = $2`) and add a negative test for cross-tenant access?
```

**N+1 Query Trap**
```markdown
**[Performance / N+1]** Calling `fetchRelated(...)` inside this loop will trigger 1+N database round-trips as the result set grows. Can we batch-fetch these records upfront with an `IN (...)` query or join/preload them before iterating?
```

**External Call Inside DB Transaction**
```markdown
**[Reliability / Locks]** Performing an external HTTP call inside an open DB transaction holds a connection and row locks until the upstream responds (or times out), which can exhaust the connection pool under load. Let's move the external call outside the transaction, or commit first and handle follow-up work asynchronously.
```

**Race Condition (TOCTOU)**
```markdown
**[Concurrency / Data Integrity]** Checking this condition in application memory and then updating the row creates a race condition under concurrent requests (two requests could both pass the check before either writes). Can we enforce this atomically in the DB using a conditional `UPDATE ... WHERE` / `SELECT ... FOR UPDATE` / unique constraint?
```

**Missing Timeouts / Unbounded Retries**
```markdown
**[Resilience]** This outbound client call doesn't specify an explicit timeout. If the downstream stalls, worker threads/connections will pile up. Please configure explicit connect/request timeouts (and ensure retries use backoff + only run on idempotent/5xx errors).
```

**Unsafe DB Migration Lock**
```markdown
**[Migrations / Zero-Downtime]** Running `CREATE INDEX` / `ALTER TABLE ... NOT NULL` directly on this table will acquire a blocking lock and stall production reads/writes during deploy. Let's switch to `CREATE INDEX CONCURRENTLY` (or split nullable column + backfill + constraint validation into separate migrations).
```

**Unbounded Payload / Pagination**
```markdown
**[Stability / DoS]** This endpoint doesn't enforce an upper bound on `limit` / array size / query results. A caller passing `limit=1000000` (or querying an unfiltered table) could OOM the service. Let's cap the max page size (e.g., `max=100`) and validate at the schema boundary.
```

**PII / Sensitive Data in Logs**
```markdown
**[Security / Privacy]** Logging the full request object/error payload here risks writing PII or auth headers (`Authorization`, tokens, emails) into log storage. Let's log only safe identifiers (`request_id`, `entity_id`, `status_code`) and redact sensitive fields.
```
