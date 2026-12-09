# Application Security & Auth Code Review Checklist (.md)


## Authentication & Session Management Checks
- [ ] **Password Hashing**: Verify passwords use `Argon2id` (preferred), `scrypt`, or `bcrypt` (cost >= 10–12) with per-user CSPRNG salts. Reject `MD5`, `SHA-1`, `SHA-256`, or `HMAC` for password storage.
- [ ] **Constant-Time Verification**: Confirm API keys, HMAC signatures, CSRF tokens, and reset codes are compared using constant-time functions (`crypto.timingSafeEqual`, `hmac.compare_digest`, `subtle.ConstantTimeCompare`), never `==` or `===`.
- [ ] **JWT Validation**: Verify explicit algorithm allowlisting (reject `alg: none` and prevent RS256-to-HS256 key confusion). Require validation of `exp`, `nbf`, `iss`, and `aud` claims; ensure access token TTL is short (e.g., 5–15m) and payloads contain zero secrets or sensitive PII.
- [ ] **Cookie & Session Hardening**: Confirm session cookies set `HttpOnly`, `Secure`, and `SameSite=Lax` (or `Strict`). Verify session IDs use >= 128 bits of CSPRNG entropy and are regenerated on login, MFA completion, and privilege elevation (preventing session fixation).
- [ ] **Revocation & Lifecycle**: Verify logout, password change, email change, and permission downgrade explicitly invalidate active server-side sessions and refresh tokens (refresh token rotation with reuse detection).
- [ ] **OAuth2 / OIDC Flows**: Confirm `state` parameter validation (CSRF), PKCE (`code_challenge` with `S256`) for public/SPA/mobile clients, `nonce` verification on ID tokens, and exact-match server-side `redirect_uri` allowlisting (no wildcards, substring matches, or open redirects).
- [ ] **Brute-Force & Enumeration Resistance**: Verify login, MFA, password reset, and OTP endpoints enforce rate limits (per IP and per account/identifier), return identical HTTP status codes, bodies, and response timing for existing vs. non-existing accounts, and enforce single-use, short-TTL (<= 15m) hashed reset tokens.

## Authorization, RBAC & IDOR Prevention
- [ ] **Default-Deny Enforcement**: Confirm every non-public route/resolver explicitly invokes authentication and authorization middleware. Verify public allowlists are minimal and centralized rather than ad-hoc exclusions inside handlers.
- [ ] **Object-Level Authorization (IDOR / BOLA)**: Verify every read, update, and delete query scopes by the authenticated `user_id` or `tenant_id` extracted from the verified session/JWT—never from request body, query params, path params, or client headers (`X-User-Id`).
- [ ] **Function-Level Authorization (BFLA)**: Confirm admin, internal, and privileged endpoints enforce role/permission checks server-side in middleware/policy layers, not by hiding UI controls or relying on obscure paths.
- [ ] **Mass Assignment / BOPLA**: Verify request payloads bind to explicit allowlisted DTOs/schemas. Reject direct ORM model binding from raw JSON (`Model.create(req.body)`) so attackers cannot overwrite `role`, `is_admin`, `tenant_id`, `subscription_tier`, `verified`, or `balance`.
- [ ] **Multi-Tenancy Isolation**: Confirm DB queries, Redis/cache keys, object storage prefixes (S3/GCS), search indices, and async queue payloads include `tenant_id` and validate tenant ownership before processing.
- [ ] **Batch, GraphQL & Webhook Authz**: Verify GraphQL resolvers and bulk/batch endpoints enforce authorization per individual item/node, not solely at the HTTP gateway. Confirm inbound webhooks validate cryptographic signatures (with timestamp replay checks) before parsing or mutating state.
- [ ] **State Transitions & Race Conditions (TOCTOU)**: Verify balance deductions, coupon redemptions, quota checks, and approval workflows execute inside atomic DB transactions (`SELECT ... FOR UPDATE`, optimistic locking, or atomic conditional `UPDATE ... WHERE balance >= amount`) rather than read-then-write patterns.

## Input Validation, Injection & SSRF Guards
- [ ] **Boundary Schema Validation**: Confirm all external inputs (headers, cookies, path/query params, bodies, uploaded metadata, webhook payloads) are validated for type, length, range, and strict enum/regex (`^...$`, non-backtracking to avoid ReDoS).
- [ ] **SQL / NoSQL Injection**: Verify all queries use parameterized statements or ORM bind variables. For dynamic identifiers (`ORDER BY`, column/table names), enforce strict hardcoded allowlists. For NoSQL (MongoDB), reject nested object operators (`$gt`, `$ne`, `$where`, `$regex`) by enforcing primitive string/number types.
- [ ] **XSS & Unsafe HTML**: Confirm context-aware encoding is active and unsafe sinks (`dangerouslySetInnerHTML`, `v-html`, `innerHTML`, `document.write`) are avoided or wrapped with a strict allowlist sanitizer (e.g., DOMPurify). Validate user-supplied URLs to permit `http:`/`https:` only (block `javascript:`, `data:`, `vbscript:`).
- [ ] **Command, Code & Deserialization Injection**: Reject shell execution with concatenated strings (`exec`, `os.system`, `subprocess(..., shell=True)`). Use argument arrays (`execFile`, `subprocess.run(..., shell=False)`). Ban `eval`, `new Function`, `pickle.loads`, `yaml.load` (require `yaml.safe_load`), and unsafe Java/PHP deserialization on untrusted data.
- [ ] **Path Traversal & File Uploads**: Confirm user-controlled filenames/paths are never passed directly to filesystem APIs. Resolve canonical paths (`path.resolve` / `os.path.realpath`) and assert `resolved.startsWith(baseDir + path.sep)`. For uploads, generate random storage keys, enforce size limits, validate magic bytes/content-type, and serve from a separate domain or with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`.
- [ ] **SSRF Protections**: Confirm server-side HTTP clients fetching user-supplied URLs enforce scheme (`https:`/`http:`) and domain/IP allowlists, block private/loopback/link-local/metadata ranges (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`, `169.254.169.254`, `::1`, `fc00::/7`), resolve DNS once and connect directly to the validated IP (preventing DNS rebinding), and disable automatic HTTP redirects (or re-validate each hop).
- [ ] **XXE, SSTI & CSV Injection**: Disable DTDs and external entity resolution in XML parsers. Never pass user input as template source strings (Server-Side Template Injection). Neutralize leading `=`, `+`, `-`, `@`, `\t`, `\r` characters in exported CSV cells.

## Secrets, Cryptography & Sensitive Logging
- [ ] **Zero Hardcoded Secrets**: Verify no API keys, OAuth client secrets, JWT signing keys, DB passwords, TLS private keys, or auth bypass flags exist in code, tests, fixtures, or config files. If a secret was committed and removed in a subsequent commit, flag for immediate rotation and history purge.
- [ ] **TLS & Certificate Verification**: Confirm outbound TLS uses TLS 1.2+ with full certificate and hostname verification enabled. Reject `rejectUnauthorized: false`, `NODE_TLS_REJECT_UNAUTHORIZED=0`, `verify=False`, or `InsecureSkipVerify: true`.
- [ ] **Authenticated Encryption & CSPRNG**: Verify symmetric encryption uses AEAD ciphers (`AES-256-GCM`, `ChaCha20-Poly1305`)—reject ECB mode and unauthenticated CBC. Confirm nonces/IVs are never reused under the same key. Ensure all tokens, keys, nonces, and IDs use CSPRNG (`crypto.randomBytes`, `secrets`, `crypto/rand`), never `Math.random()` or `random`.
- [ ] **Sensitive Data Scrubbing in Logs & Telemetry**: Confirm passwords, session IDs, `Authorization` headers, cookies, API keys, PII, and payment data are redacted before writing to stdout logs, APM traces, metrics labels, or error trackers (Sentry/Datadog).
- [ ] **Safe Error Responses & Data Minimization**: Verify 4xx/5xx responses return generic messages and opaque correlation IDs—never stack traces, SQL syntax, internal IP/hostnames, or file paths. Confirm API responses use explicit projection/serializer DTOs so `password_hash`, `mfa_secret`, and internal flags never leak.
- [ ] **Client Bundle & Build Exposure**: Confirm no private keys or server secrets are exposed via client-side env prefixes (`NEXT_PUBLIC_`, `VITE_`, `REACT_APP_`) or committed `.env` files, and production builds do not expose source maps publicly if proprietary logic/config is sensitive.

## Copy-Paste Security PR Review Comment Snippets

**IDOR / Missing Tenant or Owner Scope**
> **[Security - Blocker] Potential IDOR / Missing Ownership Check**
> This query fetches/mutates the resource solely by client-supplied `id` without scoping to the authenticated `user_id` / `tenant_id`. An authenticated user from another account/tenant could access or modify this record.
> **Fix**: Scope the query predicate with the verified session identity (e.g., `WHERE id = ? AND tenant_id = ?`) and assert ownership before returning or mutating.

**Mass Assignment**
> **[Security - Blocker] Mass Assignment Vulnerability**
> Passing raw request input directly into the ORM/model update allows callers to overwrite protected fields (e.g., `role`, `tenant_id`, `is_verified`, `balance`).
> **Fix**: Destructure or validate against an explicit allowlist DTO containing only user-editable fields before persisting.

**Timing Attack on Token / Signature Check**
> **[Security] Non-Constant-Time Secret Comparison**
> Comparing tokens/signatures with `===` / `==` leaks byte-level timing differences that can allow signature forgery via timing attacks.
> **Fix**: Use a constant-time comparison function (`crypto.timingSafeEqual` / `hmac.compare_digest`), verifying equal buffer lengths first.

**SQL Injection / Unvalidated Dynamic Identifier**
> **[Security - Blocker] SQL Injection Risk**
> String interpolation inside SQL queries (including `ORDER BY`, `LIMIT`, or table/column names) cannot be safely escaped by drivers alone.
> **Fix**: Use parameterized bind variables for all values, and map any dynamic sort/column names through a strict hardcoded allowlist `Map`/`Set`.

**SSRF / Unvalidated Outbound Request**
> **[Security - Blocker] Server-Side Request Forgery (SSRF)**
> Fetching a user-controlled URL without host/IP validation allows attackers to probe internal services or cloud instance metadata (`169.254.169.254`).
> **Fix**: Enforce an explicit `https:` domain allowlist (or validate resolved IPs against private/loopback/link-local CIDR blocks prior to connecting) and disable automatic redirects.

**Race Condition (TOCTOU) on State / Balance Check**
> **[Security - Blocker] TOCTOU Race Condition**
> Checking the balance/quota/state in a separate read before updating allows concurrent requests to bypass the limit.
> **Fix**: Wrap the check and mutation inside a DB transaction using `SELECT ... FOR UPDATE`, or execute a single atomic conditional update (`UPDATE ... SET balance = balance - $1 WHERE id = $2 AND balance >= $1`) and verify `rowsAffected === 1`.

**Weak JWT Verification**
> **[Security - Blocker] Incomplete JWT Validation**
> Decoding or verifying a JWT without pinning allowed algorithms and validating `iss`/`aud`/`exp` opens the door to algorithm confusion (`none` or `HS256`/`RS256` swap) or cross-service token replay.
> **Fix**: Explicitly pass `algorithms: ['RS256']` (or your single expected alg), `issuer`, and `audience` to the verification call, and never use `jwt.decode()` for auth decisions.

**Sensitive Data in Logs / API Response**
> **[Security] Sensitive Data Exposure**
> Logging the full request object/headers/payload or returning the raw DB entity risks leaking `Authorization` tokens, passwords, PII, or internal fields (`password_hash`, `secret`).
> **Fix**: Redact sensitive keys before logging and map DB records through an explicit response serializer/DTO.

**Disabled TLS Verification / Weak Randomness**
> **[Security - Blocker] Weak Cryptography / Disabled TLS Verification**
> Disabling certificate verification (`rejectUnauthorized: false` / `verify=False`) exposes traffic to MITM attacks; using `Math.random()` / `random` makes generated tokens predictable.
> **Fix**: Remove the TLS bypass (configure the proper CA bundle instead) and use a CSPRNG (`crypto.randomBytes` / `secrets.token_urlsafe`) for security-sensitive values.

**Path Traversal**
> **[Security - Blocker] Path Traversal Risk**
> Joining user input directly into a filesystem path lets attackers escape the base directory using `../` sequences.
> **Fix**: Resolve the canonical path (`path.resolve` / `realpath`) and verify it starts with `path.resolve(BASE_DIR) + path.sep` before accessing the filesystem.
