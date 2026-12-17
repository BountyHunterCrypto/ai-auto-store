# Dockerfile & Container Hardening Review Checklist (.md)


## Base Image Pinning & Supply Chain Hygiene
- [ ] **Immutable Digest Pinning**: Pin every `FROM` instruction to a SHA256 digest (`FROM gcr.io/distroless/static-debian12:nonroot@sha256:...`), never mutable tags (`latest`, `3.12`, `alpine`).
- [ ] **Minimal Runtime Base**: Use `distroless`, `wolfi`/`chainguard`, `alpine`, or `debian-slim` for the final stage; reserve full OS images (`ubuntu`, `node:20`, `golang:1.22`) for `builder` stages only.
- [ ] **Trusted Registry Sourcing**: Pull base images exclusively from verified publisher namespaces or mirrored internal registries; reject unverified community images.
- [ ] **OS Package Hygiene**: Pin OS package versions where deterministic builds are required, pass `--no-install-recommends` (APT) or `--no-cache` (APK), and remove package indexes in the same layer (`rm -rf /var/lib/apt/lists/*`).
- [ ] **Dependency Lockfiles & Integrity**: Require committed lockfiles (`package-lock.json`, `poetry.lock`, `go.sum`, `Cargo.lock`) and use strict installation modes (`npm ci --ignore-scripts`, `pip install --require-hashes --no-cache-dir`, `go mod verify`).
- [ ] **Attestation & SBOM Generation**: Build with BuildKit provenance and SBOM attestations (`--provenance=true --sbom=true`) and sign production artifacts (e.g., `cosign sign`).

## Multi-Stage Builds & Layer Caching Optimization
- [ ] **Strict Stage Separation**: Compile binaries, bundle assets, and install build toolchains (`gcc`, `make`, `git`, SDKs) in `FROM ... AS builder`; copy only runtime binaries, compiled assets, and production dependencies into the final stage.
- [ ] **Cache-Ordered Instructions**: Order instructions from lowest to highest change frequency: base OS setup -> runtime environment -> dependency manifests -> dependency installation -> application source copy -> build.
- [ ] **Manifest-First Copying**: Copy dependency manifests (`go.mod`/`go.sum`, `package*.json`, `pyproject.toml`) and install dependencies *before* `COPY . .` so source edits do not bust dependency cache layers.
- [ ] **BuildKit Cache Mounts**: Use `RUN --mount=type=cache` for package manager caches (`/root/.cache/pip`, `/root/.npm`, `/go/pkg/mod`, `/var/cache/apt`) to accelerate rebuilds without persisting cache bytes in image layers.
- [ ] **Layer Consolidation & Cleanup**: Chain tightly coupled setup and cleanup commands with `&&` in a single `RUN` so temporary artifacts (`tar`, `unzip`, build caches) are deleted before the layer commits.
- [ ] **Explicit `COPY` Over `ADD`**: Use `COPY` for all local files; avoid `ADD` (which implicitly unpacks archives and fetches remote URLs without checksum verification).
- [ ] **Deterministic `WORKDIR` & `ENV`**: Set an explicit `WORKDIR /app` and avoid `RUN cd ...` across layers.

## Non-Root Execution & Least-Privilege Runtime
- [ ] **Dedicated Non-Root User**: Create a system user/group with fixed numeric IDs (`groupadd -r -g 10001 app && useradd -r -u 10001 -g app -s /sbin/nologin app`) or use `65532:65532` (`nonroot`).
- [ ] **Numeric `USER` Directive**: Declare `USER 10001:10001` before `ENTRYPOINT`/`CMD` so orchestrators (e.g., Kubernetes `runAsNonRoot: true`) can statically verify non-root execution without resolving `/etc/passwd`.
- [ ] **Least-Privilege File Ownership**: Keep application binaries and configs owned by `root:root` with read/execute-only permissions (`chmod 0555` / `0444`) so a compromised app process cannot modify its own code; grant write permissions only to explicit runtime scratch directories.
- [ ] **Strip SUID/SGID & Runtime Shells**: Remove `setuid`/`setgid` bits (`find / -perm /6000 -type f -exec chmod a-s {} + || true`) and omit shells (`/bin/sh`, `bash`), package managers (`apt`, `apk`, `pip`, `npm`), and network tools (`curl`, `wget`, `nc`) from the final image.
- [ ] **Read-Only Root Filesystem Readiness**: Ensure the application runs cleanly with `--read-only` (`readOnlyRootFilesystem: true`), directing ephemeral writes to `/tmp` or explicit `emptyDir`/`tmpfs` mounts.
- [ ] **Capability & Privilege Compatibility**: Verify the service requires no Linux capabilities (`--cap-drop=ALL`, `--security-opt=no-new-privileges:true`) and binds to unprivileged ports (`> 1024`, e.g., `8080`).

## Build Secrets, .dockerignore & Credential Leak Prevention
- [ ] **Strict `.dockerignore`**: Exclude `.git`, `.env*`, `*.pem`, `*.key`, `*.p12`, `.aws/`, `.ssh/`, `.npmrc`, `.pypirc`, `node_modules/`, `.venv/`, `__pycache__/`, `dist/`, `coverage/`, and CI/IDE files (`.github/`, `.vscode/`).
- [ ] **Zero Secrets in Layers/Metadata**: Never pass tokens, passwords, or private keys via `ARG`, `ENV`, `LABEL`, or `COPY`; values in `ARG` and `ENV` remain readable via `docker history` and `docker inspect`.
- [ ] **BuildKit Secret & SSH Mounts**: Mount build-time credentials ephemerally (`RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci` or `RUN --mount=type=ssh ...`) so credentials never touch committed image layers.
- [ ] **No Embedded Config/Env Files**: Exclude `.env` and environment-specific secret configs from the image; inject configuration and secrets exclusively at runtime via orchestrator secrets/mounts.
- [ ] **Artifact-Only Final `COPY`**: Never run `COPY . .` in the final runtime stage; explicitly `COPY --from=builder /out/app /app/app` to prevent stray repo secrets or test keys from shipping.
- [ ] **In-Layer Deletion Trap Prevention**: Never copy a secret in one `RUN`/`COPY` step and `rm` it in a subsequent instruction; deleted files remain accessible in prior overlay layers.

## PID 1 Signal Handling, Healthchecks & Graceful Shutdown
- [ ] **Exec Form for `ENTRYPOINT`/`CMD`**: Always use JSON exec syntax (`ENTRYPOINT ["/app/server"]`, `CMD ["--port=8080"]`), never shell syntax (`CMD /app/server`), so the application runs as PID 1 and receives `SIGTERM`/`SIGINT` instead of `/bin/sh -c` swallowing signals.
- [ ] **Init Reaper for Multi-Process/Script Runtimes**: Wrap runtimes that do not reap zombie processes or forward PID 1 signals (e.g., Node.js, Python, shell wrappers) with `tini` or `dumb-init` (`ENTRYPOINT ["/usr/bin/tini", "--", "/app/entrypoint"]`).
- [ ] **Graceful `SIGTERM` Drain**: Verify the application traps `SIGTERM`, stops accepting new connections, drains in-flight requests, closes DB/broker pools, and exits `0` within the orchestrator grace window (default `30s`).
- [ ] **Distroless-Compatible `HEALTHCHECK`**: If `HEALTHCHECK` is defined in the `Dockerfile`, invoke a compiled static probe or runtime native check (`HEALTHCHECK --interval=30s --timeout=3s --start-period=10s --retries=3 CMD ["/app/server", "healthcheck"]`)—never spawn `curl`/`wget` if stripped. (For Kubernetes-only deployments, configure native `livenessProbe`/`readinessProbe` on `/healthz` and `/readyz`.)
- [ ] **Lightweight Probe Semantics**: Ensure readiness/health endpoints verify critical local state without executing expensive downstream queries that trigger cascading restarts.
- [ ] **Stdout/Stderr Structured Logging**: Write structured JSON logs directly to `stdout`/`stderr` rather than container-local files that require logrotate or exhaust ephemeral disk.

## Image Size Audit & Pre-Merge Verification Commands
```bash
# 1. Build with BuildKit, no-cache validation, and attestations
DOCKER_BUILDKIT=1 docker build --no-cache --pull -t app:review -f Dockerfile .

# 2. Check image size and inspect layer bloat / leaked ARG/ENV history
docker image ls app:review
docker history --no-trunc --human app:review

# 3. Deep layer-by-layer waste & size audit (requires dive)
CI=true dive app:review --highestUserWastedPercent=0.05

# 4. Lint Dockerfile against security & best-practice rules (requires hadolint)
hadolint Dockerfile

# 5. Scan for CVEs (HIGH/CRITICAL) and embedded secrets/misconfigurations (requires trivy & dockle)
trivy image --severity HIGH,CRITICAL --exit-code 1 --ignore-unfixed app:review
trivy image --scanners secret --exit-code 1 app:review
dockle --exit-code 1 --exit-level WARN app:review

# 6. Verify non-root numeric UID, entrypoint form, and exposed ports
docker inspect --format='User={{.Config.User}} Entrypoint={{.Config.Entrypoint}} Cmd={{.Config.Cmd}} Ports={{.Config.ExposedPorts}}' app:review

# 7. Runtime hardening smoke test (non-root, read-only rootfs, all caps dropped, no new privs)
docker run -d --name harden-test \
  --read-only \
  --tmpfs /tmp:rw,noexec,nosuid,size=64m \
  --cap-drop=ALL \
  --security-opt=no-new-privileges:true \
  -p 18080:8080 \
  app:review

# 8. Verify PID 1 signal handling & graceful shutdown exit code (expect 0 or 143)
docker exec harden-test ps -ef 2>/dev/null || true
docker stop -t 15 harden-test
docker inspect --format='ExitCode={{.State.ExitCode}} OOMKilled={{.State.OOMKilled}}' harden-test
docker rm -f harden-test
```
