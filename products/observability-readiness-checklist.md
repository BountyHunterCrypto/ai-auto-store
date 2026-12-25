# Observability, Logging & Alerting Review Checklist (.md)


## Structured Logging & Correlation IDs
- [ ] **JSON to stdout/stderr only**: Emit single-line, UTF-8, newline-escaped structured logs to `stdout`/`stderr`; no local log files, unescaped multiline strings, or raw `console.log`/`print` concatenation.
- [ ] **Standard envelope present**: Every event includes `timestamp` (UTC RFC3339/ISO-8601), `level`, `service`, `env`, `version`/commit SHA, `logger`, and `message`.
- [ ] **Static messages, typed fields**: Use low-variance event messages (e.g., `"payment_capture_failed"`) with dynamic data in typed fields (`order_id`, `duration_ms`, `http.status_code`). Never change a key's value type across call sites (e.g., `user_id` string vs integer breaks indexers).
- [ ] **Structured errors**: Serialize `error.type`, `error.message`, `error.stack`, and wrapped cause chain as discrete fields; never flatten errors into `message` or catch-and-swallow silently.
- [ ] **Correlation ID lifecycle**: Read inbound `X-Request-ID`/`X-Correlation-ID` (validate charset & max length) or generate one at ingress; bind `correlation_id`, `trace_id`, and `span_id` on every log line via scoped logger/context (MDC, `context.Context`, `AsyncLocalStorage`).
- [ ] **Cross-boundary propagation**: Forward correlation IDs to outbound HTTP/gRPC headers, async queue message attributes, DB outbox/job payloads, scheduled triggers, and child workers/goroutines/threads.
- [ ] **Searchable domain keys**: Attach opaque troubleshooting keys where relevant (`tenant_id`, `order_id`, `job_id`, `queue_name`, `retry_attempt`, `idempotency_key`).
- [ ] **Payload size guards**: Do not log full API responses, raw SQL blobs, binary payloads, or base64 strings; truncate to a hard byte cap or log `payload_bytes` + SHA-256 prefix.
- [ ] **Startup/config safety**: No full environment dumps, startup banners, or duplicate config tables emitted on boot.
- [ ] **Flush on exit**: Logger buffer flushes synchronously with bounded timeout during shutdown/crash hooks so terminal error logs are not dropped.

## PII Scrubbing
- [ ] **Centralized serializer scrubbing**: Enforce case-insensitive deny-list/allow-list redaction in the logging/telemetry pipeline—not ad-hoc `delete` calls inside individual handlers.
- [ ] **Secrets banned**: Redact `Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key`, bearer/JWT tokens, OAuth codes, session IDs, signing keys, webhook secrets, pre-signed URLs, and DSNs/URIs containing credentials.
- [ ] **PII/regulated fields banned**: Never log raw passwords, password hashes, SSNs/tax IDs, full PAN/CVV/account numbers, DOB, physical addresses, emails, phone numbers, government IDs, PHI/biometric data, or raw client IPs (use keyed HMAC or subnet truncation where approved).
- [ ] **URL & query sanitization**: Strip or redact sensitive query parameters (`?token=`, `?api_key=`, `?sig=`, `?email=`, `?code=`) from inbound and outbound URLs before logging or tracing.
- [ ] **Exception & tracker hygiene**: Verify error trackers (Sentry, Datadog, etc.) scrub local variables, request bodies, headers, cookies, and SQL bind parameters before export.
- [ ] **ORM/SQL bind safety**: Disable raw SQL query logging in production or log parameterized query templates only—never bound parameter values.
- [ ] **Third-party SDK audit**: Verify HTTP, AWS, payment, OAuth, and gRPC client debug/retry loggers do not dump raw headers or bodies on failure.
- [ ] **Validation/RPC errors**: Ensure validation messages and GraphQL/gRPC error extensions never echo rejected sensitive inputs (e.g., `"Invalid password: ..."`).
- [ ] **Cross-signal ban**: Confirm zero PII or secrets appear in `message` strings, metric labels, span names/attributes, W3C `baggage`, alert annotations, or raw URL paths.
- [ ] **Opaque identifiers**: Use internal surrogate IDs (`user_id`, `account_id`) or keyed hashes instead of usernames/emails for debugging correlation.
- [ ] **Deterministic redaction marker**: Replace redacted values with a consistent token (e.g., `"[REDACTED]"`) rather than silently deleting keys when key presence aids debugging.
- [ ] **Automated scrub tests**: Unit tests verify redaction across nested objects, arrays, headers, URLs, and wrapped errors using synthetic secrets/PII in mixed case (`apiKey`, `x-api-key`, `Authorization`).
- [ ] **Residency & erasure alignment**: Confirm log/trace sinks meet encryption, data residency, and GDPR/deletion retention requirements.

## Log Levels & Noise Control
- [ ] **Strict level contract**:
  - `ERROR`: Actionable failure on user/system path (unhandled exception, exhausted retries, invariant violation, data loss risk).
  - `WARN`: Degraded behavior, fallback activated, retry scheduled/succeeded, quota approaching, or notable client misuse.
  - `INFO`: High-value lifecycle/state transitions (start/stop, migrations, job summary, major domain event); prefer one wide canonical summary log per request/job.
  - `DEBUG`/`TRACE`: Branch/diagnostic detail; off by default in prod and dynamically toggleable via config/flag without redeploy where supported.
- [ ] **Expected 4xx excluded from `ERROR`**: `400`, `401`, `403`, `404`, `409`, and `429` responses log at `INFO`/`WARN` or are tracked strictly via metrics.
- [ ] **Cancellations & disconnects filtered**: Client disconnects, context cancellations, and expected shutdown interruptions do not emit `ERROR`.
- [ ] **Log once at the boundary**: Do not catch-log-rethrow across layers; attach context while wrapping and emit once where handled.
- [ ] **No hot-loop logging**: Zero `INFO`/`WARN`/`ERROR` calls inside tight loops, per-item batch iterations, or high-QPS middleware branches; emit aggregate summaries (`processed=1000 failed=3 duration_ms=420`).
- [ ] **Repeat suppression**: Rate-limit, deduplicate, or sample recurring errors/warnings (downstream outages, poison queue messages, reconnect loops).
- [ ] **Probe & scrape silence**: Exclude `/healthz`, `/livez`, `/readyz`, `/startupz`, and `/metrics` from per-request `INFO` access logs.
- [ ] **Idle worker silence**: Background pollers, queues, and schedulers do not log empty polls (`"0 messages received"`) or routine idle ticks.
- [ ] **Baseline noise verified**: Load/soak test or staging run confirms new code introduces zero unexpected steady-state `WARN`/`ERROR` volume.

## Metrics Design & Cardinality Guardrails
- [ ] **Naming & units**: Follow `<namespace>_<subsystem>_<name>_<unit>` with base SI units (`_seconds`, `_bytes`, `_total` for counters; avoid ms/MB).
- [ ] **Correct instrument type**:
  - `Counter`: Monotonic events (`requests_total`, `retries_total`, `dlq_messages_total`); query with `rate()`/`increase()`.
  - `Gauge`: Point-in-time state (`in_flight_requests`, `queue_depth`, `pool_connections_active`, `cache_items`).
  - `Histogram`: Latency/size distributions aggregatable across pods (native/exponential histograms or explicit buckets aligned to SLO thresholds). Avoid client-side `Summary` for fleet-wide percentiles.
- [ ] **Cardinality math verified**: Estimate `∏(distinct values per label)` before merge; keep per-metric series bounded (typically `< 1,000–5,000` unless explicitly budgeted).
- [ ] **Unbounded labels banned**: Never label metrics with `user_id`, unbounded `tenant_id`, `order_id`, `request_id`, `trace_id`, `session_id`, emails, IPs, raw URLs, raw SQL, exception messages, timestamps, or ephemeral pod IDs inside app labels.
- [ ] **Bounded route & error normalization**: Use route templates (`/orders/:id`, never `/orders/84921`), collapse unknown routes to `"unmatched"`/`"other"` (blocks 404 scanner explosions), and bucket errors to small enums (`status_class="5xx"`, `error_type="timeout"`).
- [ ] **Zero-value initialization**: Pre-initialize critical counter label sets at startup so `increase()`/`rate()` detects the first occurrence after deploy.
- [ ] **Dependency & internal coverage**: Emit latency, error, and timeout metrics for DB, cache, HTTP/gRPC clients, queues (lag + oldest message age), connection pool wait/saturation, retries, DLQs, cache hit/miss, and circuit breakers.
- [ ] **Runtime metrics active**: Process/runtime metrics exported (CPU, RSS/heap, GC pause, goroutines/threads/event-loop lag, open FDs).
- [ ] **Breaking-change safety**: Renaming metrics, changing units/types, or altering labels includes dual-emission migration plus dashboard/alert/recording-rule updates.
- [ ] **Safe scrape/push mechanics**: `/metrics` isolated on internal port/network policy with no heavy DB calls inside scrape handlers; scrape duration stays well below scrape timeout; short-lived jobs flush/push before exit.

## Distributed Tracing & Context Propagation
- [ ] **OpenTelemetry standard**: Instrument new code with OTel APIs and semantic conventions (`http.request.method`, `http.response.status_code`, `url.path`, `db.system`, `db.operation.name`, `messaging.destination.name`, `rpc.system`).
- [ ] **Context propagated everywhere**: Carry W3C Trace Context (`traceparent`, `tracestate`) across inbound/outbound HTTP & gRPC, queue/broker headers, DB outbox/job payloads, and in-process async pools/threads/goroutines.
- [ ] **Baggage egress safety**: Audit `baggage` contents—no PII/secrets, bounded size, and stripped before calling untrusted third-party endpoints.
- [ ] **Low-cardinality span names**: Name spans by operation/template (`GET /orders/:id`, `postgres.query orders.select`, `sqs.process order_created`); never embed IDs, raw paths, or SQL literals.
- [ ] **Accurate `span.kind`**: Set `SERVER`, `CLIENT`, `PRODUCER`, `CONSUMER`, or `INTERNAL` correctly for dependency topology maps.
- [ ] **Async Span Links**: Connect fan-out/batch consumer spans to producer contexts via **Span Links** instead of long-lived single parent traces.
- [ ] **Leak-proof span lifecycle**: Close every span in `finally`/`defer`/`using` blocks to prevent leaks on panics, cancellations, or early returns.
- [ ] **Error status discipline**: Mark `span.status = ERROR` and call `recordException` only on genuine failures (not expected 4xx/not-found unless policy requires).
- [ ] **Signal restraint**: No spans on trivial getters, pure helpers, or tight loops; no oversized payload attributes or unbounded event lists.
- [ ] **Trace-to-log drilldown**: Verified end-to-end that `trace_id`/`span_id` link seamlessly between trace UI and structured log search.
- [ ] **Non-blocking failure mode**: Exporter uses bounded queues/drop policy; collector downtime never blocks requests or exhausts memory. Clean bounded flush runs on `SIGTERM`.

## Health, Readiness & Graceful Shutdown Signals
- [ ] **Split probe semantics**:
  - `Liveness` (`/livez` or `/healthz`): Shallow process health only (event loop/scheduler responsive, no deadlock). **Never** check downstream DBs, caches, or external APIs (prevents restart storms).
  - `Readiness` (`/readyz`): Confirms ability to serve traffic (config/caches loaded, essential dependencies reachable, not draining). Removes pod from LB without restarting.
  - `Startup` (`/startupz`): Protects slow-starting services from premature liveness kills.
- [ ] **Fast, safe probe
