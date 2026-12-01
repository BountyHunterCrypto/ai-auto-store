# CLAUDE.md & AI Coding Agent Rules Blueprint


## Core Repository Context & Architecture Block

Copy and populate this block at the top of `CLAUDE.md`, `.cursor/rules/00-core.mdc`, or `.github/copilot-instructions.md`. Replace bracketed tokens with exact repository values; delete unused lines.

```markdown
# Project Context & System Invariants

## Stack & Runtime
- Language/Runtime: [e.g., Node 22 / Python 3.12 / Go 1.23]
- Package Manager: [e.g., pnpm@9 (strict lockfile) / uv / go modules]
- Frameworks & Core Libs: [e.g., Next.js 15 App Router, Fastify, SQLAlchemy 2, pgx]
- Data Stores: [e.g., PostgreSQL 16 (primary), Redis 7 (ephemeral cache/locks)]

## Canonical Commands (Run from Repo Root)
- Install: `[pnpm install --frozen-lockfile]`
- Typecheck: `[pnpm typecheck]`
- Lint/Format: `[pnpm lint]`
- Unit Tests: `[pnpm test:unit -- <path>]`
- Integration Tests: `[pnpm test:int -- <path>]`
- Build: `[pnpm build]`
- DB Migration Generate/Apply: `[pnpm db:migrate]`

## Directory Map & Ownership Boundaries
- `src/domain/` — Pure business logic. ZERO imports from `infra/`, `api/`, or frameworks.
- `src/app/` — Use-cases / orchestration. Depends only on `domain/` and port interfaces.
- `src/infra/` — DB repositories, HTTP clients, queues. Implements interfaces defined in `app/`.
- `src/api/` — Transport layer (HTTP/gRPC/CLI). Validates input, calls `app/`, maps errors to status codes.
- `db/migrations/` — Append-only SQL migrations. NEVER edit applied migrations.

## Data Flow & State Invariants
- Request Lifecycle: `Transport -> Schema Validation -> Auth/Context -> Use Case -> Repository -> DB`
- Multi-tenancy: Every query against tenant-scoped tables MUST include `tenant_id` from verified auth context, never from request body/params.
- Time & IDs: All timestamps stored in UTC (`timestamptz`). IDs generated as [UUIDv7 / ULID] at application boundary.
- Config: Read env vars ONLY in `src/config.ts` (validated at boot). NEVER access `process.env` / `os.environ` in domain or feature modules.

## Protected Paths (Do Not Modify Without Explicit Approval)
- `db/migrations/*` (existing files)
- `infra/terraform/*`, `.github/workflows/*`
- `src/auth/*`, `src/billing/*`
```

### Agent File Placement Matrix

| Tool | Global Repo Rules | Path-Scoped Rules | Personal Overrides (Gitignored) |
| :--- | :--- | :--- | :--- |
| **Claude Code** | `./CLAUDE.md` | `./<subdir>/CLAUDE.md` | `./CLAUDE.local.md` |
| **Cursor** | `.cursor/rules/00-core.mdc` (`alwaysApply: true`) | `.cursor/rules/<domain>.mdc` (`globs: ["src/api/**"]`) | Local uncommitted `.mdc` |
| **GitHub Copilot** | `.github/copilot-instructions.md` | `.github/instructions/*.instructions.md` (`applyTo`) | N/A |

---

## Strict Coding & Error-Handling Constraints

Embed these non-negotiable behavioral rules verbatim to prevent silent failures, type erosion, and unsafe runtime assumptions.

```markdown
## Coding & Error-Handling Rules

### 1. Explicit Failure Handling (Zero Silent Swallowing)
- NEVER write empty `catch` / `except` blocks or ignore returned error values.
- NEVER fall back to default/dummy values on unexpected I/O, parsing, or DB failures unless fallback behavior is an explicit requirement.
- Catch ONLY specific, expected error types at boundaries where recovery, retry, or domain translation occurs. Let unexpected errors propagate.
- Preserve error causality: wrap or chain underlying errors with structured context (`operation`, `entity_id`, `cause`) without duplicating stack logs at multiple layers.

### 2. Validate at Boundaries, Trust Internals
- Parse and validate all untrusted inputs (HTTP payloads, query params, env vars, webhook bodies, queue messages, third-party API responses) at the outer boundary using strict schemas.
- Once validated into domain types, do NOT re-validate defensively inside internal helper functions.
- Reject unknown/extra fields on write endpoints unless explicitly documented as pass-through.

### 3. Immutability, Nullability & State Safety
- Prefer immutable data structures and pure functions for business logic; avoid mutating function arguments in place.
- Model optionality and failure explicitly in types (`Result` / discriminated unions / `T | null`) rather than sentinel values (`-1`, `""`, `undefined` overloaded as "not found").
- Make invalid states unrepresentable: replace boolean flag combinations (`isLoading`, `isError`, `isSuccess`) with discriminated state unions (`status: "idle" | "loading" | "error" | "success"`).

### 4. Resource, Concurrency & I/O Discipline
- Every outbound network call, DB query, and lock acquisition MUST specify an explicit timeout and propagate cancellation context.
- Every mutating endpoint, webhook handler, and queue consumer MUST be idempotent or enforce idempotency keys.
- Acquire resources (file handles, DB connections, locks) via scoped cleanup constructs (`using`, `with`, `defer`, `try/finally`).
- Prevent N+1 queries: batch reads (`IN (...)` / DataLoader) and enforce pagination limits (`max_limit`) on all list queries.

### 5. Security & Observability
- NEVER interpolate variables into SQL, shell commands, or regex patterns constructed from user input; use parameterized queries and arg arrays.
- NEVER log secrets, tokens, passwords, session cookies, or raw PII (`email`, `phone`, `ssn`, full request bodies).
- Emit structured logs (`json`) with `trace_id` / `request_id` and `error.code`; never use `console.log` or `print` for runtime telemetry.
```

---

## Test-First & Verification Guardrails

Prevent agents from writing tautological tests, weakening existing assertions, or claiming success without executing checks.

```markdown
## Test-First & Verification Protocol

### 1. Execution Sequence (Strict Order)
1. **Inspect First**: Read target files, callers, and existing tests before editing. Do not guess symbol names, signatures, or file paths.
2. **Bug Fixes — Reproduce First**: Write a failing test that reproduces the exact bug before modifying production code. Verify the test fails for the expected reason.
3. **Features — Contract First**: Define types/interfaces and write behavior tests against the public contract before implementing internals.
4. **Implement**: Write the minimal code required to pass the failing test(s).
5. **Verify**: Run scoped tests, full relevant test suite, typechecker, and linter after the final edit.

### 2. Test Quality & Anti-Cheat Rules
- NEVER delete, skip (`skip`, `xit`, `pytest.mark.skip`), or weaken existing test assertions to make a suite pass.
- NEVER mock the unit under test. Mock ONLY external I/O boundaries (third-party HTTP, clock, RNG, queues); prefer real ephemeral DBs/containers for repository tests.
- NEVER assert on private methods, internal call counts (unless verifying an explicit side-effect contract like webhook dispatch), or exact log/error prose when error codes exist.
- All tests MUST be deterministic: inject clocks (`now`), random generators, and UUID generators; never use `sleep()` to wait for async state.
- Clean up all test fixtures/state per test case so tests pass in any execution order and under parallel workers.

### 3. Mandatory Verification Gate (Definition of Done)
Before reporting completion, you MUST run and observe passing exit codes (`0`) for:
1. Targeted tests covering changed behavior AND affected callers.
2. Static typechecker (`tsc --noEmit` / `mypy` / `pyright` / `go vet`).
3. Linter & formatter check.
4. Build check (if applicable to changed modules).

### 4. Reporting Honesty Constraint
- NEVER state "tests pass" or "verified" unless you executed the command AFTER your final edit.
- Report exact commands run, pass/fail counts, and any checks that could NOT be run (with the exact reason, e.g., missing Docker/DB env).
- If a check fails after 3 targeted fix attempts, STOP, revert speculative edits if needed, and report the exact failure output and root-cause hypothesis.
```

---

## Diff Hygiene & Anti-Overengineering Rules

Keep diffs minimal, reviewable, and free of speculative abstractions or unrequested churn.

```markdown
## Diff Hygiene & Scope Control

### 1. Minimal Blast Radius
- Modify ONLY files directly required for the task. Do not touch unrelated modules, configs, or formatting.
- NEVER perform opportunistic refactoring ("while I'm here...") on surrounding code. If you spot technical debt outside scope, note it briefly in your final summary instead of editing it.
- NEVER reformat untouched lines or sort imports across unaffected parts of a file.
- Do NOT leave commented-out code, `// removed` tombstones, unused imports, dead variables, or debug `console.log`/`print` statements.

### 2. Anti-Overengineering (YAGNI & Rule of Three)
- Do NOT introduce interfaces, abstract base classes, factories, strategy patterns, or generic wrappers for a single implementation. Abstract ONLY when 3+ concrete implementations exist with proven shared variation.
- Do NOT add configuration flags, environment variables, or feature toggles for behavior that was not requested.
- Do NOT add backwards-compatibility shims, deprecated aliases, or dual-path fallbacks unless migrating an active public API or live schema.
- Prefer direct, flat control flow (early returns / guard clauses) over deeply nested conditionals or multi-layer helper indirection.
- Keep new code proportional: a 10-line fix should not spawn 3 new files.

### 3. Dependency & API Surface Discipline
- NEVER add new third-party dependencies (`package.json`, `pyproject.toml`, `go.mod`) without explicit user approval. Use standard library or existing repo dependencies first.
- Keep visibility minimal: export only symbols required by external callers; default to module-private.
- Do NOT add JSDoc/docstrings/comments to trivial or self-explanatory code. Add comments ONLY to explain *why* (non-obvious invariants, edge-case workarounds, concurrency ordering), never *what*.

### 4. Pre-Finalization Self-Diff Audit
Before finishing, inspect `git diff` and verify:
- [ ] Every changed hunk traces directly to the user's requirement.
- [ ] Zero unrequested changes to lockfiles, configs, or unrelated files.
- [ ] Zero new `any` / `type: ignore` / `nolint` suppressions without inline justification.
- [ ] All new exported functions/endpoints have corresponding test coverage.
```

---

## Language-Specific Rule Blocks (TypeScript, Python, Go)

Append only the block(s) matching your repository's stack.

### TypeScript (`src/**/*.ts`, `src/**/*.tsx`)

```markdown
## TypeScript Rules

- **Compiler Strictness**: Assume `strict: true`, `noUncheckedIndexedAccess: true`, `exactOptionalPropertyTypes: true`. Never weaken `tsconfig.json`.
- **Forbidden Types & Casts**:
  - `any` is FORBIDDEN. Use `unknown` and narrow via type guards or schema parsing (`zod` / `valibot`).
  - Type assertions (`as Foo`, non-null `!`) are FORBIDDEN on external data or indexed lookups. Allowed only in tests or with an inline `// SAFETY: <invariant>` comment.
  - `@ts-ignore` is FORBIDDEN. `@ts-expect-error` requires an inline reason and ticket/issue reference.
- **Error Handling**:
  - `catch (err: unknown)` ONLY. Narrow with `err instanceof Error` before reading `.message` or `.stack`.
  - Use discriminated union results (`{ ok: true; data: T } | { ok: false; error: AppError }`) for expected domain/business failures; reserve `throw` for unexpected/infrastructure faults or transport boundary handlers.
- **Idioms & Safety**:
  - Prefer `type` over `interface` unless declaration merging or class `implements` is required.
  - Exhaustive `switch` statements MUST handle `default: { const _exhaustive: never = value; throw new Error(...); }`.
  - Use `import type` for type-only imports (`verbatimModuleSyntax`).
  - Avoid `enum`; use `as const` objects and derived union types (`typeof Status[keyof typeof Status]`).
  - Never leave floating promises; `await` or explicitly handle all promises (`no-floating-promises`).
- **Verification Gates**: `tsc --noEmit` + `eslint` / `biome check` + test runner.
```

### Python (`**/*.py`)

```markdown
## Python Rules

- **Typing & Static Analysis**:
  - Target Python 3.11+ syntax (`str | None`, `list[str]`, `dict[str, Any]`). Every function signature (params + return type) MUST be annotated.
  - Never use bare `dict` / `list` without type parameters, and avoid `Any` outside generic wrappers or boundary deserialization.
  - `# type: ignore` MUST include the specific error code (`# type: ignore[arg-type]`) and an inline justification.
- **Data Modeling & Validation**:
  - Use Pydantic v2 (`BaseModel`, `model_validate`) at I/O boundaries and `@dataclass(frozen=True, slots=True)` for internal domain objects.
  - NEVER use mutable default arguments (`def f(items: list[str] = [])`). Use `None` or `field(default_factory=list)`.
- **Error Handling**:
  - NEVER write bare `except:` or broad `except Exception:` that swallows or returns `None`.
  - Always chain exceptions when translating across layers: `raise DomainError("...") from err`.
  - Always specify `encoding="utf-8"` on `open()` / `Path.read_text()` and use context managers (`with`) for files, locks, and sessions.
- **Async & Concurrency**:
  - NEVER perform blocking I/O (`requests`, `time.sleep`, sync DB calls) inside `async def` functions; use `httpx.AsyncClient`, `asyncio.sleep`, and async drivers.
  - Handle `asyncio.CancelledError` cleanly; never swallow it in broad `except` clauses.
- **Verification Gates**: `ruff check .` + `ruff format --check .` + `mypy` / `pyright` + `pytest -q`.
```

### Go (`**/*.go`)

```markdown
## Go Rules

- **Error Handling**:
  - Check EVERY returned error. `_ = fn()` is FORBIDDEN unless closing read-only resources or explicitly justified with an inline comment.
  - Wrap errors with context using `%w`: `fmt.Errorf("fetch user %s: %w", userID, err)`. Do not capitalize error strings or end them with punctuation.
  - Use `errors.Is` and `errors.As` for error inspection; NEVER compare `err.Error()` strings.
  - `panic` is FORBIDDEN in request handlers, background workers, and library packages (allowed only during boot-time invariant failures in `main` or `Must*` compile-time helpers).
- **Context & Concurrency**:
  - Pass `ctx context.Context` as the first parameter of every function performing I/O, RPC, or DB work. NEVER store `context.Context` in structs.
  - Every goroutine MUST have a clear ownership lifecycle, cancellation path (`ctx.Done()`), and wait mechanism (`errgroup.Group` / `sync.WaitGroup`). No fire-and-forget goroutines.
  - Guard shared mutable state with `sync.Mutex` / `sync.RWMutex` or channels; never copy mutexes by value.
- **Interfaces & Struct Design**:
  - Define interfaces on the **consumer** side, not the producer side. Keep interfaces small (1–3 methods); return concrete structs from constructors (`NewService(...) *Service`).
  - Validate zero-value safety; avoid `init()` functions and package-level mutable state.
  - Always `defer rows.Close()` / `defer resp.Body.Close()` immediately after checking the opening error, and check `rows.Err()` after iteration.
- **Verification Gates**: `go vet ./...` + `golangci-lint run` + `go test -race ./...`.
```
