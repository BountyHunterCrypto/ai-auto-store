# CI/CD Pipeline & Production Release Safety Checklist (.md)


## Trigger & Branch Protection Hygiene

- [ ] **Restrict Untrusted PR Triggers:** Never combine `pull_request_target` (or equivalent elevated-context triggers) with checking out and executing untrusted fork PR code.
- [ ] **Enforce Default & Release Branch Protections:** Require PR reviews (`>= 1` or `2` for critical services), `CODEOWNERS` approval for sensitive paths (infra, auth, migrations, CI configs), and up-to-date status checks before merge.
- [ ] **Lock Down Release Tags & Branches:** Protect release tags (`v*`) and deployment branches (`main`, `release/*`) against force-pushes, deletions, and direct commits from non-automation actors.
- [ ] **Prevent Bypass & Self-Approval:** Disable admin bypass on branch protections and enforce separation of duties so PR authors cannot approve their own production promotion gates.
- [ ] **Configure Concurrency & Queuing:** Cancel superseded in-progress PR runs automatically, while queuing (never cancelling mid-flight) production deployment jobs using strict concurrency groups.
- [ ] **Scope Path Filters Safely:** Ensure skipped jobs caused by path filters do not leave required status checks permanently pending, or route through a mandatory aggregator check.
- [ ] **Gate Production Deployments:** Require explicit manual environment approval (or signed release tag verification) with a bounded timeout before executing production apply steps.

## Secret Management & Runner Isolation

- [ ] **Eliminate Static Cloud Keys:** Authenticate CI runners to cloud providers and registries via short-lived OIDC / Workload Identity Federation tokens scoped to exact repo, branch, and environment claims.
- [ ] **Apply Principle of Least Privilege:** Set workflow/job token permissions to `{}` or `read` by default; grant write scopes (`packages:write`, `id-token:write`, `deployments:write`) only to the specific job requiring them.
- [ ] **Isolate Secrets by Environment:** Bind staging and production secrets strictly to protected environment contexts; ensure PRs and unprivileged branches cannot read deployment credentials.
- [ ] **Enforce Ephemeral Runners:** Run every job on a fresh, single-use VM or container so filesystem artifacts, `/tmp`, Docker sockets, and environment state never leak across builds.
- [ ] **Quarantine Self-Hosted Runners:** Never execute public or untrusted fork PRs on self-hosted runners with internal VPC, metadata service (IMDSv1/v2), or production network access.
- [ ] **Prevent Secret Exfiltration in Logs & Artifacts:** Mask dynamic secrets in runner output, ban `env`/`printenv` dumps in scripts, and run secret scanners (e.g., Gitleaks, TruffleHog) on diffs and build outputs.
- [ ] **Disable IMDS Access on Runners:** Block container/job access to cloud instance metadata endpoints (`169.254.169.254`) on self-hosted runner hosts to prevent host role assumption.

## Dependency Pinning & Supply-Chain Checks

- [ ] **Pin CI Steps by Full Commit SHA:** Reference third-party Actions, orbs, or reusable templates by immutable 40-character commit SHA (`@<sha>`) rather than mutable version tags (`@v4`, `@main`).
- [ ] **Pin Base Images by Digest:** Reference container base images and CI runner images by immutable SHA256 digest (`image:tag@sha256:...`), updated via automated dependency PRs.
- [ ] **Enforce Strict Lockfile Installs:** Install dependencies using deterministic, lockfile-enforcing commands (`npm ci`, `yarn --immutable`, `pip install --require-hashes`, `cargo build --locked`, `go mod verify`).
- [ ] **Verify Lockfile Integrity on PRs:** Fail builds if dependency manifests (`package.json`, `Cargo.toml`, `pyproject.toml`) change without corresponding lockfile updates.
- [ ] **Scan Code, Dependencies, and Images:** Run SAST, SCA, and container image vulnerability scans in CI; fail the pipeline on exploitable Critical/High CVEs with available fixes (or require time-bound, audited waivers).
- [ ] **Generate Provenance & Sign Artifacts:** Produce an SBOM (SPDX/CycloneDX) and cryptographic signature/SLSA provenance (e.g., Cosign keyless via OIDC) for every release artifact.
- [ ] **Verify Signatures at Deploy Time:** Enforce admission control or pre-deploy verification checks confirming the target artifact digest matches a valid signature from your trusted CI identity.

## Build Determinism & Cache Safety

- [ ] **Build Once, Promote Everywhere:** Compile and package the exact deployable artifact (OCI image or archive) once per commit; never rebuild from source between staging and production.
- [ ] **Externalize Runtime Configuration:** Inject environment-specific endpoints, feature flags, and credentials at runtime via env vars/mounted configs rather than baking them into build artifacts.
- [ ] **Pin Toolchain Versions Explicitly:** Lock compiler, runtime, and build-tool versions in repo-checked files (`.tool-versions`, `rust-toolchain.toml`, `.nvmrc`, `go.mod`) rather than relying on runner image defaults.
- [ ] **Normalize Build Inputs:** Set `SOURCE_DATE_EPOCH` and deterministic compiler/bundler flags where supported so identical source commits yield reproducible artifact hashes.
- [ ] **Partition Caches by Trust Boundary:** Prohibit PRs from writing to shared caches consumed by `main` or release workflows; allow PRs read-only fallback access to protected branch caches only.
- [ ] **Scope Cache Keys Strictly:** Include OS, CPU architecture, toolchain version, job name, and lockfile hash in cache keys to prevent cross-environment corruption or stale binary reuse.
- [ ] **Use Private Registry Mirrors/Proxies:** Route package downloads through an internal pull-through proxy/cache to mitigate upstream deletion, typosquatting, and transient registry outages.

## Database & Stateful Deploy Gates

- [ ] **Enforce Expand-and-Contract Migrations:** Separate additive changes (new nullable columns/tables/indexes) from destructive changes (drops/renames); deploy destructive migrations only after all old app instances are drained.
- [ ] **Decouple Migrations from App Boot:** Run schema migrations in a dedicated pre-deploy gate or single-leader job—never concurrently across N application replicas on container startup.
- [ ] **Lint Migrations for Locking Hazards:** Run automated migration linters (e.g., Squawk, strong_migrations, Atlas) in CI to block unindexed foreign keys, `NOT NULL` additions without defaults, or non-concurrent index builds.
- [ ] **Bound DDL Lock & Statement Timeouts:** Enforce explicit `lock_timeout` and `statement_timeout` (with retry/backoff if needed) on migration sessions so blocked `ACCESS EXCLUSIVE` locks cannot queue all app queries into an outage.
- [ ] **Validate Backward Compatibility (N-1 / N):** Verify that the currently running production version (`N-1`) operates without errors against the post-migration schema (`N`) throughout rolling/canary windows.
- [ ] **Dry-Run Against Production-Like Schema:** Test migrations in CI against an ephemeral database seeded with realistic schema, constraints, and row-volume estimates (or sanitized prod schema dump).
- [ ] **Confirm Backup & Forward-Fix Readiness:** Verify recent automated snapshots/PITR health before stateful changes and define a tested forward-fix or safe rollback plan (avoiding data-loss `down` migrations in production).

## Canary, Rollback & Post-Deploy Verification

- [ ] **Roll Out Progressively:** Shift traffic incrementally (e.g., canary 1% -> 10% -> 50% -> 100% or blue/green switch) with mandatory soak periods between steps to bound blast radius.
- [ ] **Automate Canary Analysis (ACA):** Compare canary vs. baseline metrics (Golden Signals: 5xx rate, p95/p99 latency, CPU/memory saturation, pod restarts/OOMKills) and halt or auto-rollback on threshold breach.
- [ ] **Keep Rollback Path Tested & Immutable:** Retain prior artifact digests and immutable infra/config snapshots; verify rollback executes in `< 5` minutes without requiring a fresh CI build or manual secret editing.
- [ ] **Separate Liveness from Readiness & Drain Gracefully:** Expose lightweight `/healthz` (process alive) separately from `/readyz` (dependencies/pools ready), and pair `preStop` hooks with `terminationGracePeriodSeconds` to drain in-flight requests cleanly.
- [ ] **Run Post-Deploy Synthetic Checks:** Execute read-only or isolated-tenant synthetic smoke tests against the live production endpoint immediately after cutover to verify critical user journeys and auth flows.
- [ ] **Emit Deployment Markers:** Push structured release events (commit SHA, artifact digest, deployer, timestamp, env) to APM, metrics, and log platforms for instant regression correlation.
- [ ] **Monitor Error Budget & Alerting Window:** Watch short-window burn-rate alerts, dead-letter queues, and client-side telemetry for at least 15–30 minutes post-release before closing the deployment window.
